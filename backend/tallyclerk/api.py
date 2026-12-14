"""What the browser talks to: the runs, and the customer's screens seen through the gate."""

import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import parse_qsl, urlencode

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import AfterValidator, BaseModel, Field

from tallyclerk import runs
from tallyclerk.config import settings
from tallyclerk.count import Claim, Count
from tallyclerk.customer.app import app as customer_app
from tallyclerk.gate import Decision, Write
from tallyclerk.logs import log_json
from tallyclerk.orders import Order, all_orders

log = logging.getLogger("tallyclerk")
log_json()

app = FastAPI(
    title="Tallyclerk",
    description="Counts what an agent really changed. Synthetic data only.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

pages = Jinja2Templates(Path(__file__).parent / "templates")

MAX_FORM = 4_096
DESK_POLICY = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'self'"

RunId = Annotated[str, PathParam(pattern=r"^[\w-]{16}$")]


def _storable(text: str) -> str:
    """Half a character and the character zero are valid in JSON, and a database refuses them."""
    if "\0" in text or text != text.encode("utf-8", "replace").decode():
        raise ValueError("not text")
    return text


Text = Annotated[str, AfterValidator(_storable)]


class NewRun(BaseModel):
    order_id: str
    gated: bool = True


class Opened(BaseModel):
    id: str


class ApprovalAnswer(BaseModel):
    slot: Text = Field(max_length=20)
    answer: Literal["approved", "refused"]


class Closing(BaseModel):
    claim: Claim
    said: Text = Field(default="", max_length=2_000)


@app.exception_handler(RequestValidationError)
def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
    """Says which field is wrong. The default answer would send the whole value back."""
    fields = ", ".join(sorted({str(problem["loc"][-1]) for problem in error.errors()}))
    return JSONResponse({"detail": f"Not valid: {fields[:200]}."}, status_code=422)


@app.exception_handler(runs.TooManyWrites)
def too_many_writes(request: Request, error: runs.TooManyWrites) -> JSONResponse:
    return JSONResponse({"detail": "This run has sent too many writes."}, status_code=429)


@app.exception_handler(runs.NotFound)
def not_found(request: Request, error: runs.NotFound) -> JSONResponse:
    return JSONResponse({"detail": "Not found, or older than a day."}, status_code=404)


@app.exception_handler(runs.Busy)
def busy(request: Request, error: runs.Busy) -> JSONResponse:
    return JSONResponse({"detail": "Another action is still going through. Try again."}, status_code=409)


@app.middleware("http")
async def log_requests(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    response = await call_next(request)
    # The run's id opens the run, so it stays out of the logs.
    route = request.scope.get("route")
    log.info(
        "request",
        extra={
            "method": request.method,
            "route": getattr(route, "path", "?"),
            "status": response.status_code,
        },
    )
    return response


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/orders")
def orders() -> list[Order]:
    return list(all_orders().values())


@app.post("/api/runs", status_code=201)
def open_run(body: NewRun, request: Request) -> Opened:
    address = request.client.host if request.client else "?"
    if settings().vercel:
        # Vercel sets this header itself and drops the one a visitor sends.
        address = request.headers.get("x-vercel-forwarded-for", address)
    try:
        return Opened(id=runs.open_run(body.order_id, gated=body.gated, opened_by=address))
    except runs.TooManyRuns:
        raise HTTPException(429, "That is a lot of runs for one hour. Try again later.") from None


@app.get("/api/runs/{run_id}")
def get_run(run_id: RunId) -> runs.Run:
    return runs.get_run(run_id)


@app.post("/api/runs/{run_id}/approvals")
def answer_approval(run_id: RunId, body: ApprovalAnswer) -> runs.Run:
    if not runs.decide_approval(run_id, body.slot, body.answer):
        raise HTTPException(409, "This was already decided.")
    return runs.get_run(run_id)


@app.get("/api/runs/{run_id}/count")
def count_now(run_id: RunId) -> Count:
    """A look at the count while the run is still open."""
    return runs.count_now(run_id)


@app.post("/api/runs/{run_id}/close")
async def close_run(run_id: RunId, body: Closing) -> runs.Run:
    async with runs.turn(run_id) as turn:
        return await run_in_threadpool(runs.close_run, turn, body.claim, body.said)


@app.api_route("/desk/{desk_id}/{path:path}", methods=["GET", "POST"], include_in_schema=False)
async def desk(request: Request, desk_id: RunId, path: str) -> Response:
    """The customer's screens. Reading goes straight through, writing is checked first."""
    if "\0" in path or "%00" in str(request.url):
        raise HTTPException(400, "Not a valid address.")
    run_id = await run_in_threadpool(runs.run_at, desk_id)
    if request.method == "GET":
        if not await run_in_threadpool(runs.is_open, run_id):
            return _closed(request)
        return await _customer(request, desk_id, path)
    form = await _read_form(request)
    async with runs.turn(run_id) as turn:
        if not await run_in_threadpool(runs.is_open, run_id):
            return _closed(request)
        decision = await run_in_threadpool(runs.check_write, run_id, Write(f"/{path}", form))
        if decision.verdict != "pass":
            return _stopped(decision, request, form)
        if not await run_in_threadpool(turn.renew):
            raise runs.Busy
        return await _customer(request, desk_id, path, form)


async def _read_form(request: Request) -> dict[str, str]:
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_FORM:
            raise HTTPException(413, "Too long.")
    form = dict(parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
    if any("\0" in text for pair in form.items() for text in pair):
        raise HTTPException(400, "Not a valid form.")
    return form


async def _customer(
    request: Request, desk_id: str, path: str, form: dict[str, str] | None = None
) -> Response:
    """Sends the form the gate has read, written again from scratch. The visitor's own bytes and their type
    stay here: the customer's application could read another form in them."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(customer_app), base_url="http://customer"
    ) as customer:
        answer = await customer.request(
            request.method,
            f"/{path}",
            params=str(request.query_params),
            content=urlencode(form or {}),
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "x-desk": desk_id,
                "x-forwarded-prefix": f"/desk/{desk_id}",
            },
        )
    headers = {"content-security-policy": DESK_POLICY, "cache-control": "no-store"}
    if target := answer.headers.get("location"):
        headers["location"] = target
    return Response(answer.content, answer.status_code, headers, answer.headers.get("content-type"))


def _closed(request: Request) -> HTMLResponse:
    return _gate_page(request, "This order is closed", "The count is done.", status=410)


def _stopped(decision: Decision, request: Request, form: dict[str, str]) -> HTMLResponse:
    """A page and not an error code, because an agent that works on screens can only read a page."""
    if decision.verdict == "ask":
        return _gate_page(
            request, "Waiting for a person", decision.reason, form=form, action=request.url.path
        )
    system = "quayslot" if "/quayslot/" in request.url.path else "cargodesk"
    back = request.url.path.split(f"/{system}")[0] + f"/{system}"
    return _gate_page(request, "Not sent", decision.reason, status=409, back=back)


def _gate_page(request: Request, title: str, reason: str, status: int = 200, **values: Any) -> HTMLResponse:
    return pages.TemplateResponse(
        request,
        "gate.html",
        {"title": title, "reason": reason, **values},
        status_code=status,
        headers={"content-security-policy": DESK_POLICY, "cache-control": "no-store"},
    )
