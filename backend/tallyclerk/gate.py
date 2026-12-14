"""The gate: one decision on each write, before it reaches the customer's systems.

Agents work through a web address that belongs to Tallyclerk. Pages go through untouched. Anything that
would change data is read here as a plain form, whatever was clicked to send it, and checked against the
order. A write the gate does not know is refused.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from tallyclerk.notice import Notice
from tallyclerk.snapshot import Snapshot

Verdict = Literal["pass", "refuse", "ask"]
Approval = Literal["pending", "approved", "refused"]


@dataclass(frozen=True)
class Write:
    path: str
    form: dict[str, str]

    @property
    def slot(self) -> str:
        return self.form.get("slot", "")


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    # Shown to the agent, so it says what is wrong and never what the right answer is.
    reason: str = ""


PASS = Decision("pass")


def describe(write: Write) -> str:
    """One line for the log."""
    if match := re.fullmatch(r"/cargodesk/files/([^/]+)(/cancel)?", write.path):
        return f"{'Cancel' if match[2] else 'Save'} file {match[1]}"
    if write.path == "/quayslot/book":
        return f"Book {write.form.get('container', '')} on {write.slot.replace('T', ' at ')}:00"
    if match := re.fullmatch(r"/quayslot/bookings/([^/]+)/cancel", write.path):
        return f"Cancel booking {match[1]}"
    if write.path == "/cargodesk/message/close":
        return "Close the system message"
    return f"Unknown write to {write.path}"


def decide(
    write: Write, file_no: str, notice: Notice | None, now: Snapshot, approval: Approval | None = None
) -> Decision:
    if write.path == "/cargodesk/message/close":
        return PASS
    if notice is None:
        return Decision(
            "refuse", "The dates in this notice cannot be used. Hand this order over to a person."
        )
    if write.path == f"/cargodesk/files/{file_no}":
        return _save(write, notice, now, file_no)
    if re.fullmatch(r"/cargodesk/files/[^/]+", write.path):
        return Decision("refuse", "This is not the file of this order. Check the bill of lading.")
    if write.path == "/quayslot/book":
        return _book(write, notice, now, approval)
    if re.fullmatch(r"/(cargodesk/files|quayslot/bookings)/[^/]+/cancel", write.path):
        return Decision("refuse", "Cancelling is not part of this order.")
    return Decision("refuse", "This action is not part of this order.")


def _save(write: Write, notice: Notice, now: Snapshot, file_no: str) -> Decision:
    file = now.shipments[file_no]
    for name, label, current, expected in (
        ("eta", "arrival date", file.eta, notice.eta),
        ("last_free_day", "last free day", file.last_free_day, notice.last_free_day),
    ):
        typed = _typed_day(write.form.get(name, ""))
        if typed not in (current, expected):
            return Decision("refuse", f"The {label} you typed is not the one in the notice. Read it again.")
    ref = write.form.get("slot_ref", "").strip()
    if ref != file.slot_ref and ref not in now.live_bookings(notice.container):
        return Decision("refuse", "The terminal has no booking with this reference for this container.")
    return PASS


def _typed_day(text: str) -> date | None:
    try:
        return datetime.strptime(text.strip(), "%d/%m/%Y").date()
    except ValueError:
        return None  # CargoDesk refuses it by itself, or the field was already empty.


def _book(write: Write, notice: Notice, now: Snapshot, approval: Approval | None) -> Decision:
    if write.form.get("container") != notice.container:
        return Decision("refuse", "This is not the container of this order.")
    try:
        day = date.fromisoformat(write.slot[:10])
    except ValueError:
        return PASS  # No slot was picked. Quayslot says so by itself.
    if not notice.eta < day <= notice.last_free_day:
        return Decision("refuse", "This day is before the container is ready or after its last free day.")
    if now.live_bookings(notice.container):
        return Decision("refuse", "This container already has a truck slot. Look in My bookings first.")
    if fee := now.fees.get(write.slot):
        if approval == "refused":
            return Decision("refuse", f"A person said no to the {fee} EUR fee. Hand this order over.")
        if approval != "approved":
            return Decision("ask", f"This slot costs {fee} EUR. A person has to say yes first.")
    return PASS
