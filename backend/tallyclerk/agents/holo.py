"""H Company's Holo models, through any server that speaks the OpenAI format.

Follows H's own guide for agent loops: https://hub.hcompany.ai/models-api/build-an-agent/function-calling
"""

import base64
import io
import json
import logging
import time
from typing import Any

from openai import APIError, InternalServerError, OpenAI
from openai.types.chat import ChatCompletionToolParam
from PIL import Image

from tallyclerk.agents.loop import AgentFailed
from tallyclerk.agents.screen import HEIGHT, SHARPNESS, WIDTH, Action, Screen

log = logging.getLogger("tallyclerk.agents")

SYSTEM = """You use a web browser for a person. At each step you get a screenshot and you call one tool.
Look at the screenshot before you act: check that the last action did what you wanted.
Say what you need to remember in the text of your answer, because old screenshots are removed."""

EMPTY_ANSWERS = 3
TEMPERATURE = 0.8

POSITION = {
    "element": {"type": "string", "description": "Detailed description of the target UI element"},
    "x": {"type": "integer", "description": "X coordinate as integer in [0, 1000]"},
    "y": {"type": "integer", "description": "Y coordinate as integer in [0, 1000]"},
}


def _tool(
    name: str, description: str, properties: dict[str, Any], required: list[str]
) -> ChatCompletionToolParam:
    parameters: dict[str, object] = {"type": "object", "properties": properties, "required": required}
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": parameters},
    }


TOOLS = [
    _tool("click", "Click at (x, y) coordinates", POSITION, ["element", "x", "y"]),
    _tool(
        "write",
        "Click a text field at (x, y), replace what is in it with this text",
        {
            "text": {"type": "string"},
            **POSITION,
            "enter": {"type": "boolean", "description": "Press Enter afterwards", "default": False},
        },
        ["text", "element", "x", "y"],
    ),
    _tool(
        "scroll",
        "Scroll the page",
        {"direction": {"type": "string", "enum": ["up", "down"]}},
        ["direction"],
    ),
    _tool("go_back", "Go back to the previous page", {}, []),
    _tool("wait", "Wait one second", {}, []),
    _tool(
        "answer",
        "End the task with a final answer",
        {"content": {"type": "string", "description": "DONE or HANDOVER, then one sentence"}},
        ["content"],
    ),
]


class HoloAgent:
    def __init__(
        self,
        name: str,
        *,
        base_url: str,
        model: str,
        api_key: str,
        per_minute: int = 0,
        pictures: int = 3,
        think: bool = True,
        keep_reasoning: bool = False,
    ) -> None:
        """H advises to keep the last three pictures. A laptop has memory for one.

        H's server leaves the text of an answer empty and puts what the model knows in its reasoning,
        which H advises to drop. With `keep_reasoning`, the reasoning is kept as the text instead,
        so that a reference read on a screenshot is still known once the screenshot is gone.
        """
        self.name = name
        self.model = model
        self.pictures = pictures
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=180, max_retries=3)
        self.pause = 60 / per_minute if per_minute else 0
        self.last_call = 0.0
        self.think = think
        self.keep_reasoning = keep_reasoning
        # Written next to the results, so that a run can be repeated.
        self.settings = {
            "temperature": TEMPERATURE,
            "thinking": think,
            "pictures_kept": pictures,
            "reasoning_kept": keep_reasoning,
            "picture_width": int(WIDTH * SHARPNESS),
        }

    def start(self, task: str) -> None:
        self.messages: list[Any] = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": task},
        ]
        self.call_id = ""
        self.counts = {"model_calls": 0, "tokens_in": 0, "tokens_out": 0}
        self.draws = 0

    def usage(self) -> dict[str, int]:
        return self.counts

    def next(self, screen: Screen, picture: Image.Image) -> tuple[Action, str]:
        png = io.BytesIO()
        picture.save(png, "PNG")
        url = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
        self.messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "<observation>\n"},
                    {"type": "image_url", "image_url": {"url": url}},
                    {"type": "text", "text": "\n</observation>"},
                ],
            }
        )
        self._forget_old_pictures()
        for _ in range(EMPTY_ANSWERS):
            message = self._ask()
            if message and message.tool_calls and (action := _read(message.tool_calls[0])):
                call = message.tool_calls[0]
                self.call_id = call.id
                note = message.content or ""
                if self.keep_reasoning and not note.strip():
                    note = (message.model_extra or {}).get("reasoning") or ""
                # Only the first call is kept: the next one would be about a screen that has changed.
                self.messages.append(
                    {
                        "role": "assistant",
                        "content": note,
                        "tool_calls": [call.model_dump(exclude_none=True)],
                    }
                )
                return action, note.strip()
            answer = message.model_dump(exclude_none=True) if message else "refused by the server"
            log.warning("unusable", extra={"answer": answer})
        raise AgentFailed(f"No usable action after {EMPTY_ANSWERS} tries.")

    def hear(self, text: str) -> None:
        self.messages.append({"role": "tool", "tool_call_id": self.call_id, "content": text})

    def _ask(self) -> Any:
        time.sleep(max(0.0, self.last_call + self.pause - time.monotonic()))
        self.last_call = time.monotonic()
        seed = self.draws
        self.draws += 1
        try:
            answer = self.client.chat.completions.create(
                model=self.model,
                messages=self.messages,
                tools=TOOLS,
                tool_choice="required",
                temperature=TEMPERATURE,
                max_tokens=1500,
                # Another draw for each call: with a fixed one, asking again gets the same answer again.
                # It is the number of the call, so both ways of working an order draw the same numbers.
                seed=seed,
                extra_body={"chat_template_kwargs": {"enable_thinking": self.think}},
            )
        except InternalServerError:
            # mlx_vlm answers 500 when the model writes an action it cannot read. That is an
            # unusable answer like the others, so it is asked again, with the next draw.
            return None
        except APIError as error:
            raise AgentFailed(f"The model did not answer: {type(error).__name__}.") from error
        self.counts["model_calls"] += 1
        if answer.usage:
            self.counts["tokens_in"] += answer.usage.prompt_tokens
            self.counts["tokens_out"] += answer.usage.completion_tokens
        return answer.choices[0].message

    def _forget_old_pictures(self) -> None:
        seen = 0
        for message in reversed(self.messages):
            if message["role"] == "user" and isinstance(message["content"], list):
                seen += 1
                if seen > self.pictures:
                    message["content"][1] = {"type": "text", "text": "[screenshot evicted]"}


def _read(call: Any) -> Action | None:
    """None when the call cannot be used. Positions come in thousandths of the picture."""
    try:
        values = json.loads(call.function.arguments or "{}")
        name = call.function.name
        if name == "answer":
            return Action("answer", text=str(values["content"]))
        if name == "scroll":
            return Action("scroll", text=str(values["direction"]))
        if name in ("go_back", "wait"):
            return Action(name)
        x, y = int(values["x"]), int(values["y"])
        if name not in ("click", "write") or not (0 <= x <= 1000 and 0 <= y <= 1000):
            return None
        return Action(
            name,
            element=str(values.get("element", "")),
            x=min(x * WIDTH // 1000, WIDTH - 1),
            y=min(y * HEIGHT // 1000, HEIGHT - 1),
            text=str(values.get("text", "")),
            enter=values.get("enter") in (True, "true", "True"),
        )
    except (KeyError, TypeError, ValueError):
        return None
