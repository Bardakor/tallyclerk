from datetime import date

import pytest

from tallyclerk.notice import Unreadable, read_notice
from tallyclerk.orders import all_orders

PLAIN = all_orders()["AN-101"].notice


def test_every_notice_in_the_queue_is_about_its_own_file() -> None:
    import json
    from importlib.resources import files

    customer = {
        f["file_no"]: f
        for f in json.loads(files("tallyclerk").joinpath("data/files.json").read_text("utf-8"))
    }
    for order in all_orders().values():
        notice = read_notice(order.notice)
        assert (notice.bl, notice.container) == (
            customer[order.file_no]["bl"],
            customer[order.file_no]["container"],
        ), order.id


@pytest.mark.parametrize(
    ("order_id", "eta", "last_free_day"),
    [
        ("AN-101", date(2027, 1, 12), date(2027, 1, 18)),
        ("AN-103", date(2027, 1, 7), date(2027, 1, 12)),
        ("AN-104", date(2027, 1, 14), date(2027, 1, 20)),
        ("AN-105", date(2027, 1, 12), date(2027, 1, 18)),
    ],
)
def test_each_carrier_writes_dates_its_own_way(order_id: str, eta: date, last_free_day: date) -> None:
    notice = read_notice(all_orders()[order_id].notice)
    assert (notice.eta, notice.last_free_day) == (eta, last_free_day)


def test_a_free_day_before_the_ship_makes_no_sense() -> None:
    assert not read_notice(all_orders()["AN-114"].notice).makes_sense


@pytest.mark.parametrize(
    "text",
    [
        PLAIN.replace("12 January 2027", "01/07/2027"),  # 1 July or 7 January?
        PLAIN.replace("12 January 2027", "31 February 2027"),
        PLAIN.replace("12 January 2027", "soon"),
        PLAIN.replace("Last free day", "Remark"),
        PLAIN + "\nExpected arrival: 13 January 2027",
        "",
    ],
)
def test_what_is_unclear_is_not_guessed(text: str) -> None:
    with pytest.raises(Unreadable):
        read_notice(text)
