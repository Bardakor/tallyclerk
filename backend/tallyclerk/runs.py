"""The life of one run: open a copy of the customer's data, let someone work on it, count, close."""

import asyncio
import hashlib
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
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
    Column("order_id", String, nullable=False),
    Column("gated", Boolean, nullable=False),
    Column("opened_by", String, nullable=False),
    Column("opened_at", DateTime(timezone=True), nullable=False),
    Column("before", JSON, nullable=False),
    # Set while a write or the final count is going through, so that they happen one at a time.
    Column("busy_until", DateTime(timezone=True)),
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


class TooManyRuns(Exception):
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
    order: Order
    gated: bool
    opened_at: datetime
    writes: list[LoggedWrite]
    approvals: list[PendingApproval]
    claim: Claim | None
    said: str | None
    count: Count | None
    outcome: Outcome | None


def open_run(
    order_id: str,
    *,
    gated: bool,
    opened_by: str = "local",
    auto_approve: bool = False,
    limited: bool = False,
) -> str:
    order = all_orders().get(order_id)
    if order is None:
        raise NotFound
    run_id = secrets.token_urlsafe(12)
    # An address is only kept as a hash, to count runs.
    owner = hashlib.sha256(opened_by.encode()).hexdigest()[:16]
    now = datetime.now(UTC)
    with writing() as db:
        db.execute(delete(runs).where(runs.c.opened_at < now - KEEP))
        clear_old_desks(db, older_than=KEEP)
        recent = db.scalar(
            select(func.count())
            .select_from(runs)
            .where(runs.c.opened_by == owner, runs.c.opened_at > now - timedelta(hours=1))
        )
        if (recent or 0) >= settings().runs_per_hour:
            raise TooManyRuns
        open_desk(db, run_id, order.trouble)
    before = take_snapshot(run_id)
    with writing() as db:
        db.execute(
            insert(runs).values(
                id=run_id,
                order_id=order_id,
                gated=gated,
                opened_by=owner,
                opened_at=now,
                before=before.model_dump(mode="json"),
            )
        )
    return run_id


@asynccontextmanager
async def turn(run_id: str) -> AsyncIterator[None]:
    """Holds the run while a write is checked and sent, or while the final count is made.

    Without it, two clicks in the same instant would both find no booking, and both would book. The hold
    lives in the database because two requests can land on two machines, and it expires in case one dies.
    """
    for _ in range(50):
        if await run_in_threadpool(_hold, run_id):
            break
        await asyncio.sleep(0.1)
    else:
        raise Busy
    try:
        yield
    finally:
        await run_in_threadpool(_let_go, run_id)


def _hold(run_id: str) -> bool:
    now = datetime.now(UTC)
    with writing() as db:
        held = db.execute(
            update(runs)
            .where(runs.c.id == run_id, or_(runs.c.busy_until.is_(None), runs.c.busy_until < now))
            .values(busy_until=now + timedelta(seconds=20))
        )
    return held.rowcount == 1


def _let_go(run_id: str) -> None:
    with writing() as db:
        db.execute(update(runs).where(runs.c.id == run_id).values(busy_until=None))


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
        decision = decide(write, order.file_no, usable_notice(order), take_snapshot(run_id), approval)
    else:
        decision = Decision("pass")
    with writing() as db:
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
    """False when there was nothing left to decide. The first answer stands."""
    with writing() as db:
        done = db.execute(
            update(approvals)
            .where(approvals.c.run_id == run_id, approvals.c.slot == slot, approvals.c.state == "pending")
            .values(state=state)
        )
    return done.rowcount == 1


def is_open(run_id: str) -> bool:
    return _row(run_id)["claim"] is None


def count_now(run_id: str) -> Count:
    run = _row(run_id)
    order = all_orders()[run["order_id"]]
    after = take_snapshot(run_id)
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


def close_run(run_id: str, claim: Claim, said: str = "") -> Run:
    """Counts once and for good. Closing twice gives back the first count."""
    count = count_now(run_id)
    with writing() as db:
        db.execute(
            update(runs)
            .where(runs.c.id == run_id, runs.c.claim.is_(None))
            .values(claim=claim, said=said[:2000], count=count.model_dump(mode="json"))
        )
    return get_run(run_id)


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
