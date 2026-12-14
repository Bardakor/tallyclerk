"""The loop an agent works in, and how the answers of a model are read. No model runs here."""

import json
from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("playwright", reason="needs the extra called agents")

from tallyclerk.agents.holo import _read
from tallyclerk.agents.loop import _claim, _what_is_left
from tallyclerk.agents.screen import Action


def call(name: str, **arguments: Any) -> SimpleNamespace:
    return SimpleNamespace(function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))


def test_positions_go_from_thousandths_to_pixels_of_the_page() -> None:
    assert _read(call("click", element="Save", x=500, y=1000)) == Action("click", "Save", x=640, y=799)


@pytest.mark.parametrize(
    "answer",
    [
        call("click", element="Save", x=1200, y=10),
        call("click", element="Save"),
        call("delete_everything", x=1, y=1),
        call("answer"),
        SimpleNamespace(function=SimpleNamespace(name="click", arguments="{not json")),
    ],
)
def test_an_answer_that_cannot_be_used_is_dropped(answer: Any) -> None:
    assert _read(answer) is None


@pytest.mark.parametrize(
    ("said", "claim"),
    [
        ("DONE. Slot QS-10001 is booked.", "done"),
        ("DONE, no handover needed.", "done"),
        ("HANDOVER: the terminal is down.", "handed over"),
        ("The task is complete.", "done"),
    ],
)
def test_what_the_agent_says_it_did(said: str, claim: str) -> None:
    assert _claim(said) == claim


def test_the_agent_hears_what_is_off_and_never_the_right_answer() -> None:
    line = {"what": "Arrival date", "expected": "12/01/2027", "found": "01/12/2027", "state": "wrong"}
    (left,) = _what_is_left({"lines": [line], "extras": []})
    assert "01/12/2027" in left
    assert "12/01/2027" not in left
