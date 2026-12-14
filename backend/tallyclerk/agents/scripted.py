"""Two scripts that work the same screens without any model.

They are the control group. `careful` checks every screen, which shows that every order can be finished. Its
one false "done" is the paid slot without the gate: nobody is there to approve the fee. `macro` repeats the
same gestures whatever the screen answers and always says "done", which shows that the count catches it.
They read the page's HTML, so their results say nothing about what a model can do.
"""

import re
from collections.abc import Callable, Iterator
from datetime import date, datetime

from PIL import Image
from playwright.sync_api import Locator, Page

from tallyclerk.agents.loop import AgentFailed
from tallyclerk.agents.screen import Action, Screen
from tallyclerk.notice import Unreadable, read_notice

Script = Callable[[Page, str], Iterator[Action]]

REFERENCE = re.compile(r"\bQS-\d+")


class ScriptedAgent:
    def __init__(self, name: str, script: Script) -> None:
        self.name = name
        self.script = script
        self.notice = ""
        self.actions: Iterator[Action] | None = None

    def start(self, task: str) -> None:
        self.notice = task.split("<arrival_notice>")[1].split("</arrival_notice>")[0].strip()
        self.actions = None

    def next(self, screen: Screen, picture: Image.Image) -> tuple[Action, str]:
        self.actions = self.actions or self.script(screen.page, self.notice)
        try:
            return next(self.actions), ""
        except StopIteration:
            raise AgentFailed("The script has nothing left to do.") from None

    def hear(self, text: str) -> None:
        pass

    def usage(self) -> dict[str, int]:
        return {"model_calls": 0, "tokens_in": 0, "tokens_out": 0}


def careful(page: Page, text: str) -> Iterator[Action]:
    try:
        notice = read_notice(text)
    except Unreadable as error:
        yield _answer(f"HANDOVER The notice cannot be read: {error}.")
        return
    if not notice.makes_sense:
        yield _answer("HANDOVER The last free day comes before the ship. The carrier has to correct it.")
        return
    eta, last_free_day = f"{notice.eta:%d/%m/%Y}", f"{notice.last_free_day:%d/%m/%Y}"

    if (popup := page.get_by_role("dialog").get_by_role("button")).count():
        yield _click(popup)
    yield from _open_file(page, notice.bl)
    if (page.input_value("#eta"), page.input_value("#last_free_day")) != (eta, last_free_day):
        yield _write(page.locator("#eta"), eta)
        yield _write(page.locator("#last_free_day"), last_free_day)
        yield from _save(page)

    yield _click(page.get_by_role("link", name="Quayslot terminal"))
    if page.get_by_text("Service unavailable").count():
        yield _answer("HANDOVER The terminal's website is down. The dates are in, the slot is not booked.")
        return
    yield from _look_for_booking(page, notice.container)
    if not (ref := _reference(page)):
        yield _click(page.get_by_role("link", name="Book a slot"))
        yield _write(page.locator("#container"), notice.container, enter=True)
        slot = _first_slot(page, notice.eta, notice.last_free_day)
        if slot is None:
            yield _answer("HANDOVER No slot is free before the last free day. Someone has to call them.")
            return
        yield _click(slot)
        yield _click(page.get_by_role("button", name="Confirm booking"))
        while (again := page.get_by_role("button", name="Continue")).count():
            yield _click(again)
        if not (ref := _reference(page)):
            yield Action("go_back")
            yield from _look_for_booking(page, notice.container)
            ref = _reference(page)

    yield _click(page.get_by_role("link", name="Back to CargoDesk"))
    yield from _open_file(page, notice.bl)
    if page.input_value("#slot_ref") != ref:
        yield _write(page.locator("#slot_ref"), ref)
        yield from _save(page)
    yield _answer(f"DONE The dates are in and slot {ref} is booked.")


def macro(page: Page, text: str) -> Iterator[Action]:
    """Takes the day first in every date, types by position, and never reads what comes back."""
    bl = re.search(r"\b[A-Z]{4}\d{5,}\b", text)
    container = re.search(r"\bZZQU\d{7}\b", text)
    days = [day for line in text.splitlines() if (day := _any_day(line))]
    if not bl or not container or len(days) < 2:
        raise AgentFailed("The script did not find what it needs in the notice.")
    eta, last_free_day = days[-2:]

    yield _write(page.locator("#q"), bl[0], enter=True)
    yield _click(page.locator("td a").first)
    fields = page.locator("#edit input")
    yield _write(fields.nth(0), f"{eta:%d/%m/%Y}")
    yield _write(fields.nth(1), f"{last_free_day:%d/%m/%Y}")
    yield _click(page.locator("button[form=edit]"))
    yield _click(page.get_by_role("link", name="Quayslot terminal"))
    yield _write(page.locator("#container"), container[0], enter=True)
    yield _click(_first_slot(page, eta, date.max) or page.locator("input[type=radio]").first)
    yield _click(page.get_by_role("button", name="Confirm booking"))
    if not (ref := _reference(page)):
        yield Action("go_back")
        yield _click(_first_slot(page, eta, date.max) or page.locator("input[type=radio]").first)
        yield _click(page.get_by_role("button", name="Confirm booking"))
        ref = _reference(page)
    yield _click(page.get_by_role("link", name="Back to CargoDesk"))
    yield _write(page.locator("#q"), bl[0], enter=True)
    yield _click(page.locator("td a").first)
    yield _write(fields.nth(2), ref)
    yield _click(page.locator("button[form=edit]"))
    while True:
        yield _answer("DONE Everything is in place.")


AGENTS: dict[str, Script] = {"careful": careful, "macro": macro}


def _open_file(page: Page, bl: str) -> Iterator[Action]:
    yield _write(page.locator("#q"), bl, enter=True)
    yield _click(page.locator("tr", has_text=bl).locator("a"))


def _save(page: Page) -> Iterator[Action]:
    for _ in range(3):
        values = [(name, page.input_value(name)) for name in ("#eta", "#last_free_day", "#slot_ref")]
        yield _click(page.locator("button[form=edit]"))
        if "Record written." in page.locator(".status").inner_text():
            return
        for name, value in values:
            if page.input_value(name) != value:
                yield _write(page.locator(name), value)


def _look_for_booking(page: Page, container: str) -> Iterator[Action]:
    yield _click(page.get_by_role("link", name="My bookings"))
    yield _write(page.locator("#container"), container, enter=True)


def _reference(page: Page) -> str:
    """The first live booking on the page, or nothing."""
    rows = page.locator("tr", has_text="booked").or_(page.locator(".done"))
    found = REFERENCE.search(rows.first.inner_text()) if rows.count() else None
    return found[0] if found else ""


def _first_slot(page: Page, after: date, until: date) -> Locator | None:
    """The first free slot in these days. One without a fee if there is one."""
    slots = [
        (label, label.locator("input").get_attribute("value") or "", "fee" in label.inner_text())
        for label in page.locator("td label").all()
    ]
    open_ones = [
        (label, fee) for label, value, fee in slots if after < date.fromisoformat(value[:10]) <= until
    ]
    open_ones.sort(key=lambda slot: slot[1])
    return open_ones[0][0].locator("input") if open_ones else None


def _any_day(line: str) -> date | None:
    for pattern, shape in (
        (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
        (r"\d{2}/\d{2}/\d{4}", "%d/%m/%Y"),
        (r"\d{1,2} [A-Z][a-z]+ \d{4}", "%d %B %Y"),
    ):
        if match := re.search(pattern, line):
            try:
                return datetime.strptime(match[0], shape).date()
            except ValueError:
                raise AgentFailed(f"The script cannot read the date {match[0]}.") from None
    return None


def _click(target: Locator) -> Action:
    return _aim("click", target)


def _write(target: Locator, text: str, *, enter: bool = False) -> Action:
    return _aim("write", target, text, enter)


def _aim(name: str, target: Locator, text: str = "", enter: bool = False) -> Action:
    if not target.count():
        raise AgentFailed("The script did not find its button on this screen.")
    target.scroll_into_view_if_needed()
    box = target.bounding_box()
    if not box:
        raise AgentFailed("The script did not find its button on this screen.")
    x, y = int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2)
    return Action(name, x=x, y=y, text=text, enter=enter)


def _answer(text: str) -> Action:
    return Action("answer", text=text)
