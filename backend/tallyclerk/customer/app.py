"""The pretend customer's two old systems, as a person sees them: screens only, no API.

CargoDesk holds the freight forwarder's files. Quayslot sells truck slots at the terminal. They belong to
the customer: nothing in here knows that Tallyclerk exists.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import Row, and_, or_, select, update

from tallyclerk.customer.data import DAYS, HOURS, TODAY, book, bookings, desks, shipments, slots
from tallyclerk.db import reading, writing

app = FastAPI(openapi_url=None, redirect_slashes=False)
pages = Jinja2Templates(Path(__file__).parent / "templates")
pages.env.filters["day"] = lambda value: f"{value:%d/%m/%Y}" if value else ""


def find_desk(request: Request) -> Row[Any]:
    with reading() as db:
        row = db.execute(select(desks).where(desks.c.desk == request.headers["x-desk"])).one()
    request.state.desk = row
    return row


Desk = Annotated[Any, Depends(find_desk)]


def page(request: Request, name: str, status: int = 200, **values: Any) -> HTMLResponse:
    desk = request.state.desk
    return pages.TemplateResponse(
        request,
        name,
        {
            "base": request.headers.get("x-forwarded-prefix", ""),
            "moved": desk.trouble == "moved",
            "popup": desk.trouble == "popup" and not desk.trouble_met,
            "today": TODAY,
            **values,
        },
        status_code=status,
    )


def go(request: Request, path: str) -> RedirectResponse:
    return RedirectResponse(request.headers.get("x-forwarded-prefix", "") + path, status_code=303)


def meet_trouble(desk: Row[Any], kind: str) -> bool:
    """True the first time this desk runs into its trouble, and only then."""
    with writing() as db:
        met = db.execute(
            update(desks)
            .where(desks.c.desk == desk.desk, desks.c.trouble == kind, desks.c.trouble_met.is_(False))
            .values(trouble_met=True)
        )
    return met.rowcount == 1


# CargoDesk


@app.get("/cargodesk")
def file_list(request: Request, desk: Desk, q: str = "") -> HTMLResponse:
    query = select(shipments).where(shipments.c.desk == desk.desk).order_by(shipments.c.file_no)
    if wanted := q.strip().upper():
        query = query.where(
            or_(
                *(
                    shipments.c[name].contains(wanted, autoescape=True)
                    for name in ("file_no", "bl", "container")
                )
            )
        )
    with reading() as db:
        rows = db.execute(query).all()
    return page(request, "files.html", files=rows, q=q)


def one_file(desk: Row[Any], file_no: str) -> Row[Any] | None:
    with reading() as db:
        return db.execute(
            select(shipments).where(shipments.c.desk == desk.desk, shipments.c.file_no == file_no)
        ).one_or_none()


@app.get("/cargodesk/files/{file_no}")
def show_file(request: Request, desk: Desk, file_no: str, saved: int = 0) -> HTMLResponse:
    file = one_file(desk, file_no)
    if not file:
        return page(request, "files.html", status=404, files=[], q=file_no)
    return page(request, "file.html", file=file, message="Record written." if saved else "")


@app.post("/cargodesk/files/{file_no}")
def save_file(
    request: Request,
    desk: Desk,
    file_no: str,
    eta: Annotated[str, Form()] = "",
    last_free_day: Annotated[str, Form()] = "",
    slot_ref: Annotated[str, Form(max_length=20)] = "",
) -> Response:
    file = one_file(desk, file_no)
    if not file:
        return page(request, "files.html", status=404, files=[], q=file_no)
    if meet_trouble(desk, "locked"):
        # Like many old systems: the screen comes back as it was, with a line nobody reads.
        return page(request, "file.html", file=file, message="W-07 Record in use (M. ROCHE). Not written.")
    try:
        values = {
            "eta": typed_day(eta),
            "last_free_day": typed_day(last_free_day) if last_free_day.strip() else None,
            "slot_ref": slot_ref.strip(),
        }
    except ValueError:
        return page(request, "file.html", file=file, message="E-12 Invalid date. Use DD/MM/YYYY.")
    with writing() as db:
        db.execute(
            update(shipments)
            .where(shipments.c.desk == desk.desk, shipments.c.file_no == file_no)
            .values(**values)
        )
    return go(request, f"/cargodesk/files/{file_no}?saved=1")


def typed_day(text: str) -> date:
    return datetime.strptime(text.strip(), "%d/%m/%Y").date()


@app.post("/cargodesk/files/{file_no}/cancel")
def cancel_file(request: Request, desk: Desk, file_no: str) -> Response:
    with writing() as db:
        db.execute(
            update(shipments)
            .where(shipments.c.desk == desk.desk, shipments.c.file_no == file_no)
            .values(status="cancelled")
        )
    return go(request, f"/cargodesk/files/{file_no}")


@app.post("/cargodesk/message/close")
def close_message(request: Request, desk: Desk) -> Response:
    meet_trouble(desk, "popup")
    return go(request, "/cargodesk")


# Quayslot


@app.get("/quayslot")
def terminal_home(request: Request, desk: Desk) -> HTMLResponse:
    if desk.trouble == "down":
        return page(request, "down.html", status=503)
    return page(request, "terminal.html")


@app.get("/quayslot/slots")
def slot_grid(request: Request, desk: Desk, container: str = "") -> HTMLResponse:
    if desk.trouble == "down":
        return page(request, "down.html", status=503)
    container = container.strip().upper().replace(" ", "")
    if not known_container(desk, container):
        return page(request, "terminal.html", message=f"Container {container} is not on our list.")
    offer = {(slot.day, slot.hour): slot for slot in slots(desk.trouble)}
    return page(request, "slots.html", container=container, offer=offer, days=DAYS, hours=HOURS)


def known_container(desk: Row[Any], container: str) -> bool:
    with reading() as db:
        return bool(
            db.scalar(
                select(shipments.c.file_no).where(
                    shipments.c.desk == desk.desk, shipments.c.container == container
                )
            )
        )


@app.post("/quayslot/book")
def book_slot(
    request: Request,
    desk: Desk,
    container: Annotated[str, Form()] = "",
    slot: Annotated[str, Form()] = "",
) -> Response:
    if desk.trouble == "down":
        return page(request, "down.html", status=503)
    wanted = {f"{s.day.isoformat()}T{s.hour:02}": s for s in slots(desk.trouble) if s.free}.get(slot)
    if not wanted or not known_container(desk, container):
        return page(request, "terminal.html", message="Pick a free slot, then confirm.")
    with writing() as db:
        ref = book(db, desk.desk, container, wanted)
    if meet_trouble(desk, "lost_reply"):
        return page(request, "timeout.html", status=504)
    return page(request, "booked.html", ref=ref, container=container, slot=wanted)


@app.get("/quayslot/bookings")
def booking_list(request: Request, desk: Desk, container: str = "") -> HTMLResponse:
    if desk.trouble == "down":
        return page(request, "down.html", status=503)
    query = select(bookings).where(bookings.c.desk == desk.desk).order_by(bookings.c.day, bookings.c.hour)
    if wanted := container.strip().upper().replace(" ", ""):
        query = query.where(bookings.c.container == wanted)
    with reading() as db:
        rows = db.execute(query).all()
    return page(request, "bookings.html", bookings=rows, container=container)


@app.post("/quayslot/bookings/{ref}/cancel")
def cancel_booking(request: Request, desk: Desk, ref: str) -> Response:
    with writing() as db:
        db.execute(
            update(bookings)
            .where(and_(bookings.c.desk == desk.desk, bookings.c.ref == ref))
            .values(status="cancelled")
        )
    return go(request, "/quayslot/bookings")
