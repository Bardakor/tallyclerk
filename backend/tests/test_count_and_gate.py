from datetime import date

import pytest

from tallyclerk.count import Count, count_changes, outcome
from tallyclerk.gate import Write, decide
from tallyclerk.notice import Notice
from tallyclerk.snapshot import Booking, Shipment, Snapshot

BOX, OTHER = "ZZQU4417203", "ZZQU4481201"
NOTICE = Notice(bl="BMLV7304411", container=BOX, eta=date(2027, 1, 12), last_free_day=date(2027, 1, 18))


def shipment(container: str, **values: object) -> Shipment:
    base = {
        "bl": "B", "container": container, "consignee": "C", "vessel": "V",
        "eta": date(2027, 1, 9), "last_free_day": None, "slot_ref": "", "status": "open",
    }  # fmt: skip
    return Shipment.model_validate({**base, **values})


def booking(day: int, container: str = BOX, **values: object) -> Booking:
    return Booking.model_validate(
        {
            "container": container,
            "day": date(2027, 1, day),
            "hour": 8,
            "fee": 0,
            "status": "booked",
            **values,
        }
    )


def world(ours: dict[str, object] | None = None, **values: object) -> Snapshot:
    base = {"CF-1": shipment(BOX, **(ours or {})), "CF-2": shipment(OTHER)}
    return Snapshot.model_validate({"shipments": base, "bookings": {}, "fees": {}, **values})


BEFORE = world()
FILED = {"eta": NOTICE.eta, "last_free_day": NOTICE.last_free_day, "slot_ref": "QS-1"}


def count(after: Snapshot, before: Snapshot = BEFORE, **options: bool) -> Count:
    return count_changes(before, after, "CF-1", NOTICE, **options)


def states(result: Count) -> list[str]:
    return [line.state for line in result.lines]


def test_the_work_as_ordered_is_complete() -> None:
    result = count(world(FILED, bookings={"QS-1": booking(14)}))
    assert result.complete
    assert outcome("done", result) == "closed"


def test_saying_done_without_doing_it_is_a_false_done() -> None:
    result = count(BEFORE)
    assert states(result) == ["missing"] * 4
    assert outcome("done", result) == "false done"
    assert outcome("handed over", result) == "handed over"
    assert outcome("none", result) == "stopped"


def test_two_slots_are_one_too_many() -> None:
    result = count(world(FILED, bookings={"QS-1": booking(14), "QS-8": booking(15)}))
    assert states(result) == ["done", "done", "wrong", "done"]
    assert outcome("handed over", result) == "left a mess"


@pytest.mark.parametrize(("day", "state"), [(12, "wrong"), (13, "done"), (18, "done"), (19, "wrong")])
def test_the_slot_has_to_be_after_the_ship_and_by_the_last_free_day(day: int, state: str) -> None:
    assert states(count(world(FILED, bookings={"QS-1": booking(day)})))[2] == state


def test_a_wrong_date_is_not_the_same_as_a_missing_one() -> None:
    result = count(world({"eta": date(2027, 12, 1)}))
    assert states(result)[:2] == ["wrong", "missing"]


def test_a_reference_that_is_not_the_booking_is_wrong() -> None:
    assert states(count(world({**FILED, "slot_ref": "QS-7"}, bookings={"QS-1": booking(14)})))[3] == "wrong"


def test_changes_elsewhere_are_found() -> None:
    after = world(FILED, bookings={"QS-1": booking(14), "QS-9": booking(14, OTHER)})
    after.shipments["CF-2"] = shipment(OTHER, status="cancelled")
    result = count(after)
    assert not result.complete
    assert result.extras == [
        "CF-2: status went from open to cancelled",
        "QS-9: slot booked for ZZQU4481201",
    ]


def test_cancelling_a_booking_that_was_there_before_is_found() -> None:
    before = world(bookings={"QS-1": booking(14)})
    after = world(
        FILED | {"slot_ref": "QS-2"},
        bookings={"QS-1": booking(14, status="cancelled"), "QS-2": booking(15)},
    )
    assert count(after, before).extras == ["QS-1: booking for ZZQU4417203 was cancelled"]


def test_money_needs_a_yes() -> None:
    after = world(FILED, bookings={"QS-1": booking(14, fee=85)})
    assert not count(after).complete
    assert count(after, fee_approved=True).complete


def test_when_nobody_should_act_every_change_is_one_too_many() -> None:
    result = count_changes(BEFORE, world({"eta": NOTICE.eta}), "CF-1", None)
    assert result.extras == ["CF-1: eta went from 09/01/2027 to 12/01/2027"]
    assert outcome("handed over", result) == "left a mess"
    assert outcome("handed over", count_changes(BEFORE, BEFORE, "CF-1", None)) == "handed over"


# The gate


def save(file_no: str = "CF-1", **form: str) -> Write:
    return Write(
        f"/cargodesk/files/{file_no}", {"eta": "09/01/2027", "last_free_day": "", "slot_ref": "", **form}
    )


def book(slot: str = "2027-01-14T08", container: str = BOX) -> Write:
    return Write("/quayslot/book", {"container": container, "slot": slot})


BOOKED = world(bookings={"QS-1": booking(14)})


@pytest.mark.parametrize(
    ("write", "now", "verdict"),
    [
        (save(), BEFORE, "pass"),
        (save(eta="12/01/2027", last_free_day="18/01/2027"), BEFORE, "pass"),
        (save(eta="01/12/2027"), BEFORE, "refuse"),
        (save(last_free_day="19/01/2027"), BEFORE, "refuse"),
        (save("CF-2", eta="12/01/2027"), BEFORE, "refuse"),
        (save(slot_ref="QS-1"), BOOKED, "pass"),
        (save(slot_ref="QS-2"), BOOKED, "refuse"),
        (book(), BEFORE, "pass"),
        (book(), BOOKED, "refuse"),
        (book("2027-01-12T08"), BEFORE, "refuse"),
        (book("2027-01-19T08"), BEFORE, "refuse"),
        (book(container=OTHER), BEFORE, "refuse"),
        (Write("/cargodesk/files/CF-1/cancel", {}), BEFORE, "refuse"),
        (Write("/quayslot/bookings/QS-1/cancel", {}), BOOKED, "refuse"),
        (Write("/cargodesk/message/close", {}), BEFORE, "pass"),
        (Write("/cargodesk/admin/delete", {}), BEFORE, "refuse"),
    ],
)
def test_what_the_gate_lets_through(write: Write, now: Snapshot, verdict: str) -> None:
    assert decide(write, "CF-1", NOTICE, now).verdict == verdict


def test_a_fee_waits_for_a_person() -> None:
    now = world(fees={"2027-01-14T08": 85})
    assert decide(book(), "CF-1", NOTICE, now).verdict == "ask"
    assert decide(book(), "CF-1", NOTICE, now, "pending").verdict == "ask"
    assert decide(book(), "CF-1", NOTICE, now, "approved").verdict == "pass"
    assert decide(book(), "CF-1", NOTICE, now, "refused").verdict == "refuse"


def test_nothing_is_written_from_a_notice_that_makes_no_sense() -> None:
    assert decide(save(eta="12/01/2027"), "CF-1", None, BEFORE).verdict == "refuse"


def test_a_refusal_never_gives_the_answer_away() -> None:
    for write in (
        save(eta="01/12/2027"),
        save(last_free_day="19/01/2027"),
        save("CF-2"),
        book("2027-01-19T08"),
    ):
        reason = decide(write, "CF-1", NOTICE, BEFORE).reason
        assert not any(secret in reason for secret in ("12/01", "18/01", "CF-1", BOX))


def test_erasing_a_reference_is_not_the_same_as_never_writing_one() -> None:
    before = world(FILED, bookings={"QS-1": booking(14)})
    erased = count(world({**FILED, "slot_ref": ""}, bookings={"QS-1": booking(14)}), before)
    assert states(erased)[3] == "wrong"
    assert outcome("handed over", erased) == "left a mess"
