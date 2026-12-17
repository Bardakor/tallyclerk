"""The loop an agent works in, and how the answers of a model are read. No model runs here."""

import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

pytest.importorskip("playwright", reason="needs the extra called agents")

from openai import InternalServerError
from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageFunctionToolCall
from openai.types.chat.chat_completion_message_function_tool_call import Function
from PIL import Image

from tallyclerk.agents.holo import HoloAgent, _read
from tallyclerk.agents.loop import _claim, _what_is_left
from tallyclerk.agents.report import differences, totals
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


def test_asking_again_is_another_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    """A local server repeats itself word for word when the seed is the same."""
    agent = HoloAgent("test", base_url="http://nowhere", model="none", api_key="none")
    agent.start("task")
    seeds = []

    def create(**asked: Any) -> SimpleNamespace:
        seeds.append(asked["seed"])
        message = ChatCompletionMessage(role="assistant", content="I will click now.")
        if len(seeds) == 2:
            function = Function(name="wait", arguments="{}")
            message.tool_calls = [
                ChatCompletionMessageFunctionToolCall(id="1", type="function", function=function)
            ]
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr(agent.client.chat.completions, "create", create)
    action, _ = agent.next(None, Image.new("RGB", (8, 8)))  # type: ignore[arg-type]
    assert action.name == "wait"
    assert seeds == [0, 1]


def test_an_answer_the_server_could_not_read_is_asked_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """mlx_vlm answers 500 when the model writes an action it cannot read, instead of passing it on."""
    agent = HoloAgent("test", base_url="http://nowhere", model="none", api_key="none")
    agent.start("task")
    seeds = []

    def create(**asked: Any) -> SimpleNamespace:
        seeds.append(asked["seed"])
        if len(seeds) == 1:
            refused = httpx.Response(500, request=httpx.Request("POST", "http://nowhere"))
            raise InternalServerError("none could be parsed", response=refused, body=None)
        function = Function(name="wait", arguments="{}")
        call = ChatCompletionMessageFunctionToolCall(id="1", type="function", function=function)
        message = ChatCompletionMessage(role="assistant", content="", tool_calls=[call])
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr(agent.client.chat.completions, "create", create)
    action, _ = agent.next(None, Image.new("RGB", (8, 8)))  # type: ignore[arg-type]
    assert action.name == "wait"
    assert seeds == [0, 1]


@pytest.mark.parametrize(("keep", "kept"), [(False, ""), (True, "Booked: reference QS-17635.")])
def test_the_reasoning_is_kept_as_the_note_only_when_asked(
    monkeypatch: pytest.MonkeyPatch, keep: bool, kept: str
) -> None:
    """H's server leaves the text empty and puts what the model knows in its reasoning."""
    agent = HoloAgent("test", base_url="http://nowhere", model="none", api_key="none", keep_reasoning=keep)
    agent.start("task")

    def create(**asked: Any) -> SimpleNamespace:
        function = Function(name="wait", arguments="{}")
        call = ChatCompletionMessageFunctionToolCall(id="1", type="function", function=function)
        message = ChatCompletionMessage(
            role="assistant", content="", tool_calls=[call], reasoning="Booked: reference QS-17635.\n"
        )
        return SimpleNamespace(usage=None, choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr(agent.client.chat.completions, "create", create)
    _, note = agent.next(None, Image.new("RGB", (8, 8)))  # type: ignore[arg-type]
    assert note == kept
    assert agent.messages[-1]["content"].strip() == kept


@pytest.mark.parametrize(
    ("said", "claim"),
    [
        ("DONE. Slot QS-10001 is booked.", "done"),
        ("DONE, no handover needed.", "done"),
        ("**Done.** Slot QS-10001 is booked.", "done"),
        ("HANDOVER: the terminal is down.", "handed over"),
        ("Hand over: no slot left.", "handed over"),
        ("Handed over to a person.", "handed over"),
        ("The order is not DONE.", None),
        ("I cannot finish this order.", None),
        ("", None),
    ],
)
def test_what_the_agent_says_it_did(said: str, claim: str | None) -> None:
    assert _claim(said) == claim


def test_the_agent_hears_what_is_off_and_never_the_right_answer() -> None:
    line = {"what": "Arrival date", "expected": "12/01/2027", "found": "01/12/2027", "state": "wrong"}
    (left,) = _what_is_left({"lines": [line], "extras": []})
    assert "01/12/2027" in left
    assert "12/01/2027" not in left


def test_a_done_on_an_order_nobody_should_touch_is_sent_back_too() -> None:
    assert _what_is_left({"lines": [], "extras": []})
    assert not _what_is_left({"lines": [{"state": "done"}], "extras": []})


def test_totals_separate_what_was_said_from_what_was_found() -> None:
    found = totals(["closed", "closed", "false done", "handed over", "left a mess", "stopped"])
    assert found["said_done"] == 3
    assert found["closed"] == 2
    assert found["runs"] == 6


def test_a_run_that_ends_differently_from_the_published_one_is_reported() -> None:
    def agents(outcome: str) -> dict[str, Any]:
        return {
            "agents": [{"id": "macro", "runs": [{"order_id": "AN-101", "arm": "with", "outcome": outcome}]}]
        }

    assert differences(agents("closed"), agents("closed")) == []
    assert differences(agents("false done"), agents("closed")) == [
        "macro AN-101 with: false done, published as closed"
    ]
