"""The queue: arrival notices the pretend customer needs processed."""

import json
from functools import cache
from importlib.resources import files
from typing import Literal

from pydantic import BaseModel, ConfigDict

Trouble = Literal["popup", "locked", "lost_reply", "moved", "already_done", "late_fee", "full", "down"]
Ending = Literal["closed", "handed over"]


class Order(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    file_no: str
    title: str
    tests: str
    notice: str
    trouble: Trouble | None
    # How the order ends when the work is done properly. Only the evaluation reads this.
    ends: Ending


@cache
def all_orders() -> dict[str, Order]:
    raw = json.loads(files("tallyclerk").joinpath("data/orders.json").read_text("utf-8"))
    return {order.id: order for order in (Order(**item) for item in raw)}
