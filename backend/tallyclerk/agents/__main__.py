"""Runs an agent on the orders and writes down what the count found.

python -m tallyclerk.agents careful --out ../evals/careful
python -m tallyclerk.agents holo --out ../evals/holo          (needs HAI_API_KEY)
python -m tallyclerk.agents holo --keep-reasoning --out ../evals/holo-notes
python -m tallyclerk.agents local --model NAME --base-url URL --out ../evals/local
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from playwright.sync_api import Error as PlaywrightError

from tallyclerk.agents.holo import HoloAgent
from tallyclerk.agents.loop import MAX_STEPS, RECOUNTS, Agent, work
from tallyclerk.agents.scripted import AGENTS, ScriptedAgent
from tallyclerk.config import settings
from tallyclerk.logs import log_json
from tallyclerk.orders import all_orders

ARMS = {"alone": False, "with": True}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m tallyclerk.agents")
    parser.add_argument("agent", choices=[*AGENTS, "holo", "local"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--orders", nargs="*", default=list(all_orders()), metavar="AN-101")
    parser.add_argument("--arms", nargs="*", choices=ARMS, default=list(ARMS))
    parser.add_argument("--model", default="holo3-1-35b-a3b")
    parser.add_argument("--base-url", default="https://api.hcompany.ai/v1")
    parser.add_argument("--label", help="name shown in the report")
    parser.add_argument(
        "--keep-reasoning", action="store_true", help="keep what the model reasoned as its note (holo only)"
    )
    options = parser.parse_args()
    log_json()

    agent = _agent(options)
    options.out.mkdir(parents=True, exist_ok=True)
    about: dict[str, Any] = {
        "agent": options.label or agent.name,
        "is_model": options.agent not in AGENTS,
        "model": options.model if options.agent not in AGENTS else None,
        "started": f"{datetime.now(UTC):%Y-%m-%d}",
        "max_steps": MAX_STEPS,
        "recounts": RECOUNTS,
        "settings": agent.settings if isinstance(agent, HoloAgent) else {},
    }
    _same_evaluation(options.out / "about.json", about)
    with _clerk() as api:
        for order_id in options.orders:
            for arm in options.arms:
                folder = options.out / f"{order_id}-{arm}"
                if (folder / "run.json").exists():
                    continue  # Already done: a long evaluation can be stopped and taken up again.
                for attempt in (1, 2):
                    try:
                        result = work(agent, order_id, gated=ARMS[arm], api=api, folder=folder)
                    except PlaywrightError as error:
                        # The browser itself went away. Nothing the agent did, so the run is not kept.
                        shutil.rmtree(folder)
                        print(f"{order_id} {arm:5} browser failed ({error.message[:80]}), try {attempt}")
                        continue
                    print(
                        f"{order_id} {arm:5} said {result['claim']:11} -> {result['outcome']}", flush=True
                    )
                    break


def _same_evaluation(file: Path, about: dict[str, Any]) -> None:
    """An evaluation can be taken up again, but never with another model or other settings."""
    if file.exists():
        before = json.loads(file.read_text("utf-8"))
        if {**before, "started": ""} != {**about, "started": ""}:
            sys.exit(f"{file.parent} holds the runs of another evaluation. Choose another folder.")
        return
    file.write_text(json.dumps(about, indent=1) + "\n", "utf-8")


def _agent(options: argparse.Namespace) -> Agent:
    if options.agent in AGENTS:
        return ScriptedAgent(options.agent, AGENTS[options.agent])
    if options.agent == "local":
        # One picture and no separate thinking: on a laptop, a step takes 20 seconds that way.
        return HoloAgent(
            "local",
            base_url=options.base_url,
            model=options.model,
            api_key="local",
            pictures=1,
            think=False,
        )
    if not (key := settings().hai_api_key) or not key.get_secret_value():
        sys.exit("HAI_API_KEY is empty. See .env.example.")
    # 10 calls a minute is the limit of H's free plan.
    return HoloAgent(
        "holo",
        base_url=options.base_url,
        model=options.model,
        api_key=key.get_secret_value(),
        per_minute=10,
        keep_reasoning=options.keep_reasoning,
    )


@contextmanager
def _clerk() -> Iterator[str]:
    """A Tallyclerk of its own for this evaluation, on an empty database."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = str(free.getsockname()[1])
    api = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as folder:
        env: dict[str, Any] = {
            **os.environ,
            "DATABASE_URL": f"sqlite:///{folder}/evaluation.sqlite",
            "RUNS_PER_HOUR": "10000",
        }
        python = [sys.executable, "-m"]
        subprocess.run([*python, "alembic", "upgrade", "head"], env=env, check=True)  # noqa: S603
        server = subprocess.Popen(  # noqa: S603
            [*python, "uvicorn", "tallyclerk.api:app", "--port", port, "--log-level", "warning"],
            env=env,
            stdout=subprocess.DEVNULL,
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    sys.exit("Tallyclerk stopped at once. Its error is above.")
                try:
                    httpx.get(f"{api}/api/health").raise_for_status()
                    break
                except httpx.HTTPError:
                    time.sleep(0.1)
            else:
                sys.exit("Tallyclerk did not start.")
            yield api
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()
