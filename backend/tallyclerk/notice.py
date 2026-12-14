"""Reads an arrival notice with plain code.

The agent reads the notice with its own eyes. This is the second reading, made without any model, and the
count uses this one. When the two disagree, a wrong date is caught instead of being believed.
"""

import re
from dataclasses import dataclass
from datetime import date

MONTHS = {
    name: number
    for names in (
        "january february march april may june july august september october november december",
        "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    )
    for number, name in enumerate(names.split(), start=1)
}

LABELS = {
    "bl": r"bill of lading|b/l no\.|b/l|connaissement",
    "container": r"container no\.|container|unit|conteneur",
    "eta": r"expected arrival|eta|arrivée prévue le",
    "last_free_day": r"last free day|free until|franchise jusqu'au",
}


class Unreadable(ValueError):
    """The notice does not say what it should. A person has to read it."""


@dataclass(frozen=True)
class Notice:
    bl: str
    container: str
    eta: date
    last_free_day: date

    @property
    def makes_sense(self) -> bool:
        """There is at least one free day after the ship arrives."""
        return self.eta < self.last_free_day


def read_notice(text: str) -> Notice:
    month_first = "mm/dd/yyyy" in text.lower()
    return Notice(
        bl=_field(text, "bl"),
        container=_field(text, "container"),
        eta=_date(_field(text, "eta"), month_first=month_first),
        last_free_day=_date(_field(text, "last_free_day"), month_first=month_first),
    )


def _field(text: str, name: str) -> str:
    found = re.findall(rf"^(?:{LABELS[name]})\s*:?\s+(\S.*?)\s*$", text, re.IGNORECASE | re.MULTILINE)
    if len(found) != 1:
        raise Unreadable(f"expected one {name}, found {len(found)}")
    return str(found[0])


def _date(text: str, *, month_first: bool) -> date:
    try:
        if match := re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text):
            year, month, day = map(int, match.groups())
        elif match := re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", text):
            if not month_first:
                raise Unreadable(f"{text} could be two different days")
            month, day, year = map(int, match.groups())
        elif (match := re.fullmatch(r"(\d{1,2}) (\w+) (\d{4})", text)) and match[2].lower() in MONTHS:
            day, month, year = int(match[1]), MONTHS[match[2].lower()], int(match[3])
        else:
            raise Unreadable(f"{text} is not a date I know")
        return date(year, month, day)
    except ValueError as error:
        raise Unreadable(str(error)) from error
