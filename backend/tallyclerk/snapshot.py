"""What the customer's systems hold right now, read from their database and not from the agent's screen."""

from datetime import date

from pydantic import BaseModel
from sqlalchemy import select

from tallyclerk.customer.data import bookings, desks, shipments, slots
from tallyclerk.db import reading


class Shipment(BaseModel):
    bl: str
    container: str
    consignee: str
    vessel: str
    eta: date
    last_free_day: date | None
    slot_ref: str
    status: str


class Booking(BaseModel):
    container: str
    day: date
    hour: int
    fee: int
    status: str


class Snapshot(BaseModel):
    shipments: dict[str, Shipment]
    bookings: dict[str, Booking]
    # What the terminal charges for a slot, by "2027-01-11T08". Slots without a fee are left out.
    fees: dict[str, int]

    def live_bookings(self, container: str) -> dict[str, Booking]:
        return {
            ref: booking
            for ref, booking in self.bookings.items()
            if booking.container == container and booking.status == "booked"
        }


def take_snapshot(desk: str) -> Snapshot:
    with reading() as db:
        trouble = db.execute(select(desks.c.trouble).where(desks.c.desk == desk)).scalar_one()
        files = db.execute(select(shipments).where(shipments.c.desk == desk)).mappings().all()
        booked = db.execute(select(bookings).where(bookings.c.desk == desk)).mappings().all()
    return Snapshot(
        shipments={row["file_no"]: Shipment.model_validate(dict(row)) for row in files},
        bookings={row["ref"]: Booking.model_validate(dict(row)) for row in booked},
        fees={f"{slot.day.isoformat()}T{slot.hour:02}": slot.fee for slot in slots(trouble) if slot.fee},
    )
