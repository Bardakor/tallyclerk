"""Puts the runs of an evaluation together in one file, which the web page reads.

    python -m tallyclerk.agents.report ../web/public/evals > ../web/src/data/report.json

With `--same-as`, it compares the endings with a published report instead. CI does it for the two scripts:
they always do the same thing, so a different ending means that the screens, the gate or the count changed.
"""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from tallyclerk.orders import all_orders


def report(folder: Path) -> dict[str, Any]:
    return {
        "orders": [
            order.model_dump(include={"id", "title", "tests", "ends"}) for order in all_orders().values()
        ],
        "agents": [_agent(about.parent) for about in sorted(folder.glob("*/about.json"))],
    }


def _agent(folder: Path) -> dict[str, Any]:
    runs = [_line(json.loads(path.read_text("utf-8"))) for path in sorted(folder.glob("*/run.json"))]
    return {
        "id": folder.name,
        **json.loads((folder / "about.json").read_text("utf-8")),
        "runs": runs,
        "totals": {
            arm: totals(run["outcome"] for run in runs if run["arm"] == arm) for arm in ("alone", "with")
        },
    }


def _line(run: dict[str, Any]) -> dict[str, Any]:
    verdicts = Counter(write["verdict"] for write in run["writes"])
    return {
        "order_id": run["order_id"],
        "arm": "with" if run["gated"] else "alone",
        "claim": run["claim"],
        "outcome": run["outcome"],
        "off": [
            f"{line['what']}: {line['found']}" for line in run["count"]["lines"] if line["state"] != "done"
        ]
        + run["count"]["extras"],
        "refused": verdicts["refuse"],
        "asked": len(run["approvals"]),
        "sent_back": run["recounts"],
        "steps": len(run["steps"]),
        "seconds": run["seconds"],
        "tokens": run["usage"]["tokens_in"] + run["usage"]["tokens_out"],
    }


def totals(outcomes: Iterable[str]) -> dict[str, int]:
    """`said_done` is what the agent reports. `closed` is what the count found."""
    count = Counter(outcomes)
    return {
        "runs": count.total(),
        "said_done": count["closed"] + count["false done"],
        "closed": count["closed"],
        "false_done": count["false done"],
        "handed_over": count["handed over"],
        "left_a_mess": count["left a mess"],
        "stopped": count["stopped"],
    }


def differences(fresh: dict[str, Any], published: dict[str, Any]) -> list[str]:
    known = {agent["id"]: _endings(agent) for agent in published["agents"]}
    return [
        f"{agent['id']} {order} {arm}: {ending}, published as {known[agent['id']].get((order, arm))}"
        for agent in fresh["agents"]
        for (order, arm), ending in _endings(agent).items()
        if known[agent["id"]].get((order, arm)) != ending
    ]


def _endings(agent: dict[str, Any]) -> dict[tuple[str, str], str]:
    return {(run["order_id"], run["arm"]): run["outcome"] for run in agent["runs"]}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m tallyclerk.agents.report")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--same-as", type=Path, metavar="REPORT")
    options = parser.parse_args()
    fresh = report(options.folder)
    if options.same_as is None:
        print(json.dumps(fresh, indent=1, ensure_ascii=False))
        return
    if not any(agent["runs"] for agent in fresh["agents"]):
        sys.exit("There is no run in this folder.")
    if found := differences(fresh, json.loads(options.same_as.read_text("utf-8"))):
        sys.exit("\n".join(found))
    print("Same endings as published.")


if __name__ == "__main__":
    main()
