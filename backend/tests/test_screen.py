"""What the agent sees. Needs a browser, so it runs where one is installed."""

import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

pytest.importorskip("playwright", reason="needs the extra called agents")

from playwright.sync_api import Error

from tallyclerk.agents.screen import Action, Screen, browser


class Slow(BaseHTTPRequestHandler):
    """Two pages. The second takes most of a second, and gets there through a redirect."""

    def do_GET(self) -> None:
        if self.path == "/desk/one/":
            self.page("<title>first</title><a href='/desk/one/go' style='position:fixed;inset:0'>go</a>")
            return
        time.sleep(0.4)
        if self.path == "/desk/one/go":
            self.send_response(303)
            self.send_header("location", "/desk/one/second")
            self.end_headers()
        else:
            self.page("<title>second</title>")

    def page(self, html: str) -> None:
        self.send_response(200)
        self.send_header("content-type", "text/html")
        self.end_headers()
        self.wfile.write(html.encode())

    def log_message(self, *args: object) -> None: ...


@pytest.fixture
def screen() -> Iterator[Screen]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with browser(f"http://127.0.0.1:{server.server_port}/desk/one/") as screen:
            yield screen
    except Error as error:
        if "Executable doesn't exist" in error.message or "is not found" in error.message:
            pytest.skip("no browser here")
        raise
    finally:
        server.shutdown()


def test_the_next_picture_shows_the_page_the_click_led_to(screen: Screen) -> None:
    screen.do(Action("click", x=600, y=400))
    assert screen.page.title() == "second"
