"""The browser an agent works in: it gives a picture, and takes a click or some text at a position."""

import io
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass

from PIL import Image
from playwright.sync_api import Error, Page, Request, sync_playwright

WIDTH, HEIGHT = 1280, 800
# Pictures are taken sharper than the page. At 1280 wide, a 4B model missed links 16 pixels high; at 1920
# wide it hit them. 1920 is also the widest picture H's own service takes.
SHARPNESS = 1.5


@dataclass(frozen=True)
class Action:
    """What an agent asks for. Positions are in pixels of the page."""

    name: str
    element: str = ""
    x: int = 0
    y: int = 0
    text: str = ""
    enter: bool = False

    def record(self) -> dict[str, object]:
        return {key: value for key, value in asdict(self).items() if value not in ("", False)}


class Screen:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.loading: set[Request] = set()
        page.on("request", self.loading.add)
        page.on("requestfinished", self.loading.discard)
        page.on("requestfailed", self.loading.discard)

    def picture(self) -> Image.Image:
        return Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")

    def do(self, action: Action) -> str:
        """Carries the action out and says what happened, in words the agent can use."""
        mouse, keyboard = self.page.mouse, self.page.keyboard
        try:
            match action.name:
                case "click":
                    mouse.click(action.x, action.y)
                case "write":
                    mouse.click(action.x, action.y)
                    keyboard.press("ControlOrMeta+a")
                    keyboard.type(action.text)
                    if action.enter:
                        keyboard.press("Enter")
                case "scroll":
                    mouse.move(WIDTH / 2, HEIGHT / 2)
                    mouse.wheel(0, -500 if action.text == "up" else 500)
                case "go_back":
                    self.page.go_back()
                case "wait":
                    self.page.wait_for_timeout(1_000)
                case _:
                    return f"There is no tool called {action.name}."
            self._settle()
        except Error as error:
            return f"The browser answered: {error.message.splitlines()[0]}"
        return "Done. Look at the new screenshot."

    def _settle(self) -> None:
        """Waits for the page the action led to. Without this, the agent can be shown the one before."""
        self.page.wait_for_timeout(150)
        end = time.monotonic() + 10
        while self.loading and time.monotonic() < end:
            self.page.wait_for_timeout(50)
        self.page.wait_for_load_state("load", timeout=10_000)
        self.page.wait_for_timeout(350)  # Long enough for a browser's own messages to be readable.


@contextmanager
def browser(url: str) -> Iterator[Screen]:
    with sync_playwright() as playwright:
        # PW_CHANNEL=chrome uses the Chrome of this machine in place of Playwright's own browser.
        chromium = playwright.chromium.launch(channel=os.environ.get("PW_CHANNEL"))
        page = chromium.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=SHARPNESS)
        # The agent may not leave the gate: every other address is cut off.
        origin = "/".join(url.split("/")[:5]) + "/"
        page.route(
            lambda address: not address.startswith(origin),
            lambda route: route.abort(),
        )
        page.goto(url)
        try:
            yield Screen(page)
        finally:
            chromium.close()
