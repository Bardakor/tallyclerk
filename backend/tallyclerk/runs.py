"""The life of one run: open a copy of the customer's data, let someone work on it, count, close."""

import asyncio
import hmac
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address, ip_network
from typing import Any, Literal

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    delete,
    func,
    insert,
    or_,
    select,
    update,
)

from tallyclerk.config import settings
from tallyclerk.count import Claim, Count, Outcome, count_changes, outcome
from tallyclerk.customer.data import clear_old_desks, open_desk
from tallyclerk.db import reading, writing
from tallyclerk.gate import Approval, Decision, Verdict, Write, decide, describe
from tallyclerk.notice import Notice, Unreadable, read_notice
from tallyclerk.orders import Order, all_orders
from tallyclerk.snapshot import Snapshot, take_snapshot

clerk = MetaData()

runs = Table(
    "runs",
    clerk,
    Column("id", String, primary_key=True),
    # Opens the customer's screens and nothing else. An agent only gets this. The id above approves fees.
    Column("desk", String, nullable=False, unique=True),
    Column("order_id", String, nullable=False),
    Column("gated", Boolean, nullable=False),
    Column("opened_by", String, nullable=False),
    Column("opened_at", DateTime(timezone=True), nullable=False),
    # Empty for a moment, until the first snapshot is taken.
    Column("before", JSON, nullable=False),
    # Set while a write or the final count is going through, so that they happen one at a time.
    Column("busy_until", DateTime(timezone=True)),
    Column("held_by", String),
    Column("claim", String),
    Column("said", String),
    Column("count", JSON),
)
writes = Table(
    "writes",
    clerk,
    Column("id", Integer, primary_key=True),
    Column("run_id", ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("what", String, nullable=False),
    Column("verdict", String, nullable=False),
    Column("reason", String, nullable=False),
)
approvals = Table(
    "approvals",
    clerk,
    Column("run_id", ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True),
    Column("slot", String, primary_key=True),
    Column("reason", String, nullable=False),
    Column("state", String, nullable=False),
)

KEEP = timedelta(days=1)
HOLD = timedelta(seconds=20)
MOST_WRITES = 200


class TooManyRuns(Exception):
    pass


class TooManyWrites(Exception):
    pass


class Busy(Exception):
    pass


class NotFound(Exception):
    pass


class LoggedWrite(BaseModel):
    at: datetime
    what: str
    verdict: Verdict
    reason: str


class PendingApproval(BaseModel):
    slot: str
    reason: str
    state: Approval


class Run(BaseModel):
    id: str
    desk: str
    order: Order
    gated: bool
    opened_at: datetime
    writes: list[LoggedWrite]
    approvals: list[PendingApproval]
    claim: Claim | None
    said: str | None
    count: Count | None
    outcome: Outcome | None


def open_run(order_id: str, *, gated: bool, opened_by: str = "local") -> str:
    order = all_orders().get(order_id)
    if order is None:
        raise NotFound
    run_id, desk = secrets.token_urlsafe(12), secrets.token_urlsafe(12)
    owner = _owner(opened_by)
    now = datetime.now(UTC)
    with writing() as db:
        # One at a time for each visitor. SQLite already allows a single writer, from the first delete on.
        if db.dialect.name == "postgresql":
            db.execute(select(func.pg_advisory_xact_lock(func.hashtext(owner))))
        db.execute(delete(runs).where(runs.c.opened_at < now - KEEP))
        clear_old_desks(db, older_than=KEEP)
        recent = db.scalar(
            select(func.count())
            .select_from(runs)
            .where(runs.c.opened_by == owner, runs.c.opened_at > now - timedelta(hours=1))
        )
        if (recent or 0) >= settings().runs_per_hour:
            raise TooManyRuns
        open_desk(db, desk, order.trouble)
        db.execute(
            insert(runs).values(
                id=run_id,
                desk=desk,
                order_id=order_id,
                gated=gated,
                opened_by=owner,
                opened_at=now,
                before={},
            )
        )
    before = take_snapshot(desk).model_dump(mode="json")
    with writing() as db:
        db.execute(update(runs).where(runs.c.id == run_id).values(before=before))
    return run_id


def _owner(address: str) -> str:
    """Who to count runs for. Only a hash is kept. Its key is the address of the database, which is secret.

    A home has a whole range of IPv6 addresses, so the range counts as one visitor.
    """
    with suppress(ValueError):
        if (ip := ip_address(address)).version == 6:
            address = str(ip_network(f"{ip}/64", strict=False))
    return hmac.new(settings().database_url.encode(), address.encode(), "sha256").hexdigest()[:16]


def run_at(desk: str) -> str:
    with reading() as db:
        run_id = db.scalar(select(runs.c.id).where(runs.c.desk == desk))
    if run_id is None:
        raise NotFound
    return str(run_id)


@dataclass(frozen=True)
class Turn:
    run_id: str
    token: str

    def renew(self) -> bool:
        """False when the hold ran out and someone else took the run. Asked right before a write."""
        with writing() as db:
            held = db.execute(
                update(runs)
                .where(runs.c.id == self.run_id, runs.c.held_by == self.token)
                .values(busy_until=datetime.now(UTC) + HOLD)
            )
        return held.rowcount == 1


@asynccontextmanager
async def turn(run_id: str) -> AsyncIterator[Turn]:
    """Holds the run while a write is checked and sent, or while the final count is made.

    Without it, two clicks in the same instant would both find no booking, and both would book. The hold
    lives in the database because two requests can land on two machines, and it expires in case one dies.
    """
    await run_in_threadpool(_row, run_id)
    mine = Turn(run_id, secrets.token_urlsafe(8))
    for _ in range(25):
        if await run_in_threadpool(_hold, mine):
            break
        await asyncio.sleep(0.2)
    else:
        raise Busy
    try:
        yield mine
    finally:
        await run_in_threadpool(_let_go, mine)


def _hold(mine: Turn) -> bool:
    now = datetime.now(UTC)
    with writing() as db:
        held = db.execute(
            update(runs)
            .where(runs.c.id == mine.run_id, or_(runs.c.held_by.is_(None), runs.c.busy_until < now))
            .values(busy_until=now + HOLD, held_by=mine.token)
        )
    return held.rowcount == 1


def _let_go(mine: Turn) -> None:
    with writing() as db:
        db.execute(
            update(runs)
            .where(runs.c.id == mine.run_id, runs.c.held_by == mine.token)
            .values(busy_until=None, held_by=None)
        )


def usable_notice(order: Order) -> Notice | None:
    """None when a person has to look at the notice before anything is written."""
    try:
        notice = read_notice(order.notice)
    except Unreadable:
        return None
    return notice if notice.makes_sense else None


def check_write(run_id: str, write: Write) -> Decision:
    """Decides on one write and puts it in the log, refused or not."""
    run = _row(run_id)
    order = all_orders()[run["order_id"]]
    if run["gated"]:
        with reading() as db:
            approval = db.scalar(
                select(approvals.c.state).where(
                    approvals.c.run_id == run_id, approvals.c.slot == write.slot
                )
            )
        decision = decide(write, order.file_no, usable_notice(order), take_snapshot(run["desk"]), approval)
    else:
        decision = Decision("pass")
    with writing() as db:
        logged = db.scalar(select(func.count()).select_from(writes).where(writes.c.run_id == run_id))
        if (logged or 0) >= MOST_WRITES:
            raise TooManyWrites
        db.execute(
            insert(writes).values(
                run_id=run_id,
                at=datetime.now(UTC),
                what=describe(write)[:200],
                verdict=decision.verdict,
                reason=decision.reason,
            )
        )
        if decision.verdict == "ask" and approval is None:
            db.execute(
                insert(approvals).values(
                    run_id=run_id, slot=write.slot, reason=decision.reason, state="pending"
                )
            )
    return decision


def decide_approval(run_id: str, slot: str, state: Literal["approved", "refused"]) -> bool:
    """False when there was nothing left to decide. The first answer stands, and so does a closed run."""
    open_runs = select(runs.c.id).where(runs.c.claim.is_(None))
    with writing() as db:
        done = db.execute(
            update(approvals)
            .where(
                approvals.c.run_id == run_id,
                approvals.c.slot == slot,
                approvals.c.state == "pending",
                approvals.c.run_id.in_(open_runs),
            )
            .values(state=state)
        )
    return done.rowcount == 1


def is_open(run_id: str) -> bool:
    return _row(run_id)["claim"] is None


def count_now(run_id: str) -> Count:
    run = _row(run_id)
    order = all_orders()[run["order_id"]]
    after = take_snapshot(run["desk"])
    with reading() as db:
        approved = set(
            db.scalars(
                select(approvals.c.slot).where(
                    approvals.c.run_id == run_id, approvals.c.state == "approved"
                )
            )
        )
    paid = {
        f"{b.day.isoformat()}T{b.hour:02}"
        for b in after.bookings.values()
        if b.fee and b.status == "booked"
    }
    return count_changes(
        Snapshot.model_validate(run["before"]),
        after,
        order.file_no,
        usable_notice(order),
        fee_approved=paid <= approved,
    )


def close_run(mine: Turn, claim: Claim, said: str = "") -> Run:
    """Counts once and for good. Closing twice gives back the first count."""
    if not is_open(mine.run_id):
        return get_run(mine.run_id)
    count = count_now(mine.run_id)
    with writing() as db:
        closed = db.execute(
            update(runs)
            .where(runs.c.id == mine.run_id, runs.c.claim.is_(None), runs.c.held_by == mine.token)
            .values(claim=claim, said=said[:2000], count=count.model_dump(mode="json"))
        )
    if closed.rowcount == 0:
        raise Busy  # The hold ran out. The data may have changed since it was counted.
    return get_run(mine.run_id)


def get_run(run_id: str) -> Run:
    row = _row(run_id)
    with reading() as db:
        log = (
            db.execute(select(writes).where(writes.c.run_id == run_id).order_by(writes.c.id))
            .mappings()
            .all()
        )
        asked = db.execute(select(approvals).where(approvals.c.run_id == run_id)).mappings().all()
    count = Count.model_validate(row["count"]) if row["count"] else None
    return Run(
        id=run_id,
        desk=row["desk"],
        order=all_orders()[row["order_id"]],
        gated=row["gated"],
        opened_at=row["opened_at"],
        writes=[LoggedWrite.model_validate(dict(entry)) for entry in log],
        approvals=[PendingApproval.model_validate(dict(entry)) for entry in asked],
        claim=row["claim"],
        said=row["said"],
        count=count,
        outcome=outcome(row["claim"], count) if count else None,
    )


def _row(run_id: str) -> dict[str, Any]:
    with reading() as db:
        row = db.execute(select(runs).where(runs.c.id == run_id)).mappings().one_or_none()
    if row is None:
        raise NotFound
    return dict(row)
