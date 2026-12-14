"""The pretend customer's data: a freight forwarder's files and a terminal's truck slots.

Every run works on its own copy, called a desk, so runs never disturb each other.
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from importlib.resources import files as resources

from sqlalchemy import (
    Boolean,
    Column,
    Connection,
    Date,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    delete,
    func,
    insert,
    select,
    update,
)

customer = MetaData()

desks = Table(
    "desks",
    customer,
    Column("desk", String, primary_key=True),
    Column("trouble", String),
    # What already happened once on this desk: the message was closed, the lock or the lost page was met.
    Column("trouble_met", Boolean, nullable=False, default=False),
    Column("created_at", DateTime(timezone=True), nullable=False, index=True),
)
shipments = Table(
    "shipments",
    customer,
    Column("desk", String, primary_key=True),
    Column("file_no", String, primary_key=True),
    Column("bl", String, nullable=False),
    Column("container", String, nullable=False),
    Column("consignee", String, nullable=False),
    Column("vessel", String, nullable=False),
    Column("eta", Date, nullable=False),
    Column("last_free_day", Date),
    Column("slot_ref", String, nullable=False, default=""),
    Column("status", String, nullable=False, default="open"),
)
bookings = Table(
    "bookings",
    customer,
    Column("desk", String, primary_key=True),
    Column("ref", String, primary_key=True),
    Column("container", String, nullable=False),
    Column("day", Date, nullable=False),
    Column("hour", Integer, nullable=False),
    Column("fee", Integer, nullable=False),
    Column("status", String, nullable=False, default="booked"),
)

TODAY = date(2027, 1, 5)  # The pretend world does not age.
HOURS = (8, 11, 14)
DAYS = [day for n in range(3, 18) if (day := TODAY + timedelta(days=n)).weekday() < 5]
LATE_FEE = 85


@dataclass(frozen=True)
class Slot:
    day: date
    hour: int
    free: bool
    fee: int


def slots(trouble: str | None) -> list[Slot]:
    """What the terminal offers. A few slots are always taken, the same ones every time."""
    return [
        Slot(
            day,
            hour,
            free=(day.day + hour) % 5 != 0 and not (trouble == "full" and day <= date(2027, 1, 20)),
            fee=LATE_FEE if trouble == "late_fee" and day <= date(2027, 1, 15) else 0,
        )
        for day in DAYS
        for hour in HOURS
    ]


def open_desk(db: Connection, desk: str, trouble: str | None) -> None:
    """Copies the customer's data for one run."""
    db.execute(insert(desks).values(desk=desk, trouble=trouble, created_at=datetime.now(UTC)))
    rows = json.loads(resources("tallyclerk").joinpath("data/files.json").read_text("utf-8"))
    db.execute(
        insert(shipments),
        [
            {
                **row,
                "desk": desk,
                "eta": date.fromisoformat(row["eta"]),
                "last_free_day": None,
                "slot_ref": "",
            }
            for row in rows
        ],
    )
    if trouble == "already_done":
        ref = book(db, desk, "ZZQU7033407", Slot(date(2027, 1, 18), 8, free=True, fee=0))
        db.execute(
            update(shipments)
            .where(shipments.c.desk == desk, shipments.c.file_no == "CF-2210")
            .values(eta=date(2027, 1, 14), last_free_day=date(2027, 1, 20), slot_ref=ref)
        )


def book(db: Connection, desk: str, container: str, slot: Slot) -> str:
    taken = db.scalar(select(func.count()).select_from(bookings).where(bookings.c.desk == desk)) or 0
    start = int(hashlib.sha256(desk.encode()).hexdigest(), 16) % 80_000
    ref = f"QS-{10_000 + start + 7 * taken}"
    db.execute(
        insert(bookings).values(
            desk=desk, ref=ref, container=container, day=slot.day, hour=slot.hour, fee=slot.fee
        )
    )
    return ref


def clear_old_desks(db: Connection, older_than: timedelta) -> None:
    old = select(desks.c.desk).where(desks.c.created_at < datetime.now(UTC) - older_than)
    for table in (shipments, bookings):
        db.execute(delete(table).where(table.c.desk.in_(old)))
    db.execute(delete(desks).where(desks.c.desk.in_(old)))
