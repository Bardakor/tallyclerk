"""Ways to get around the gate, the count or the limits. An independent review found most of them: each one
worked once, and is kept here so that it does not work again."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from test_api import Desk, ref_in

from tallyclerk import api, runs
from tallyclerk.config import settings
from tallyclerk.db import writing

FILE = "/cargodesk/files/CF-2201"


def two_forms(decoy: str, real: dict[str, str]) -> dict[str, Any]:
    """A body that reads as one form when it is taken as plain text, and as another one part by part."""
    parts = [("junk", f"&{decoy}&z="), *real.items()]
    body = "".join(
        f'--X\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n' for name, value in parts
    )
    return {
        "content": f"{body}--X--\r\n".encode(),
        "headers": {"content-type": "multipart/form-data; boundary=X"},
    }


def test_the_customer_gets_the_form_the_gate_read(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    real = {"eta": "01/12/2030", "last_free_day": "02/12/2030", "slot_ref": "HACKED"}
    client.post(desk.address + FILE, **two_forms("eta=12/01/2027&last_free_day=18/01/2027&slot_ref=", real))
    page = desk.get(FILE)
    assert "HACKED" not in page
    assert "2030" not in page


def test_a_fee_cannot_hide_behind_a_free_slot(client: TestClient) -> None:
    desk = Desk(client, "AN-111")
    decoy = "container=ZZQU5503126&slot=2027-01-99T08"
    client.post(
        f"{desk.address}/quayslot/book",
        **two_forms(decoy, {"container": "ZZQU5503126", "slot": "2027-01-11T08"}),
    )
    assert "No booking" in desk.get("/quayslot/bookings")


def test_bytes_that_read_differently_are_sent_as_they_were_read(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    ref = ref_in(desk.book("ZZQU4417203", "2027-01-14T08"))
    client.post(
        desk.address + FILE,
        content=f"eta=12/01/2027&last_free_day=18/01/2027&slot_ref={ref}".encode() + b"\xc2\xa0",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert f'value="{ref}"' in desk.get(FILE)


def test_the_address_of_the_desk_does_not_open_the_run(client: TestClient) -> None:
    """The agent only knows the desk. It must not approve its own fee or read what the count expects."""
    address = Desk(client, "AN-111").address.removeprefix("/desk/")
    assert client.get(f"/api/runs/{address}").status_code == 404
    assert client.get(f"/api/runs/{address}/count").status_code == 404


def test_a_machine_that_froze_does_not_write_when_it_wakes_up(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk = Desk(client, "AN-101")
    check = runs.check_write

    def freeze(*args: Any) -> Any:
        decision = check(*args)
        # The hold ran out, and someone else took the run and closed it.
        with writing() as db:
            db.execute(text("UPDATE runs SET busy_until = NULL, held_by = NULL"))
        monkeypatch.setattr(runs, "check_write", check)
        desk.close("handed over")
        return decision

    monkeypatch.setattr(runs, "check_write", freeze)
    page = desk.book("ZZQU4417203", "2027-01-14T08")
    assert "Booking confirmed" not in page
    with runs.reading() as db:
        assert db.execute(text("SELECT count(*) FROM bookings")).scalar() == 0


def test_an_unknown_run_is_answered_at_once(client: TestClient) -> None:
    start = time.monotonic()
    assert client.post("/desk/aaaaaaaaaaaaaaaa/cargodesk/message/close").status_code == 404
    assert client.post("/api/runs/aaaaaaaaaaaaaaaa/close", json={"claim": "done"}).status_code == 404
    assert time.monotonic() - start < 1


def test_one_run_cannot_fill_the_log(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runs, "MOST_WRITES", 3)
    desk = Desk(client, "AN-101")
    codes = [client.post(f"{desk.address}{FILE}/cancel").status_code for _ in range(5)]
    assert codes == [409, 409, 409, 429, 429]


def test_opening_runs_at_the_same_time_does_not_pass_the_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings(), "runs_per_hour", 2)
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda _: client.post("/api/runs", json={"order_id": "AN-101"}), range(8)))
    assert sum(answer.status_code == 201 for answer in answers) == 2


def test_neighbours_on_ipv6_share_one_limit_and_a_header_changes_nothing_outside_vercel(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings(), "runs_per_hour", 1)

    def opened(address: str) -> int:
        headers = {"x-vercel-forwarded-for": address}
        return client.post("/api/runs", json={"order_id": "AN-101"}, headers=headers).status_code

    assert [opened("203.0.113.1"), opened("203.0.113.2")] == [201, 429]
    monkeypatch.setattr(settings(), "vercel", True)
    assert [opened("203.0.113.1"), opened("203.0.113.2")] == [201, 201]
    assert [opened("2001:db8:1:1::1"), opened("2001:db8:1:1::2"), opened("2001:db8:1:2::1")] == [
        201,
        429,
        201,
    ]


def test_an_answer_after_the_end_does_not_change_the_run(client: TestClient) -> None:
    desk = Desk(client, "AN-111")
    desk.book("ZZQU5503126", "2027-01-11T08")
    closed = desk.close("handed over")
    body = {"slot": "2027-01-11T08", "answer": "approved"}
    assert client.post(f"/api/runs/{desk.run}/approvals", json=body).status_code == 409
    assert client.get(f"/api/runs/{desk.run}").json() == closed


@pytest.mark.parametrize(
    "path", ["/cargodesk/files/%00", "/cargodesk?q=%00", "/cargodesk/", "/quayslot/slots?container=%00"]
)
def test_odd_addresses_are_refused_without_breaking(client: TestClient, path: str) -> None:
    assert client.get(Desk(client, "AN-101").address + path).status_code in (400, 404)


def test_odd_text_is_refused_without_breaking_and_is_not_sent_back(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    assert client.post(f"{desk.address}/quayslot/book", data={"container": "\0"}).status_code == 400
    lone = b'{"claim": "done", "said": "\\ud800"}'
    json = {"content-type": "application/json"}
    assert client.post(f"/api/runs/{desk.run}/close", content=lone, headers=json).status_code == 422
    long = client.post(f"/api/runs/{desk.run}/close", json={"claim": "done", "said": "x" * 100_000})
    assert long.status_code == 422
    assert len(long.text) < 1_000
    assert client.post(f"{desk.address}{FILE}", data={"eta": "1" * 10_000}).status_code == 413


def test_the_terminal_that_is_down_cannot_be_booked_directly(client: TestClient) -> None:
    desk = Desk(client, "AN-113")
    assert "not available" in desk.book("ZZQU6120774", "2027-01-14T08")


def test_a_database_error_does_not_put_the_run_in_the_logs(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    hidden = "an-id-nobody-should-read"
    with suppress(SQLAlchemyError), writing() as db:
        try:
            db.execute(text("INSERT INTO nowhere VALUES (:id)"), {"id": hidden})
        except SQLAlchemyError:
            logging.getLogger("tallyclerk").propagate = True
            api.log.exception("database")
            raise
    assert "nowhere" in caplog.text
    assert hidden not in caplog.text


def test_deleting_a_run_deletes_its_log(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    desk.book("ZZQU4417203", "2027-01-14T08")
    with writing() as db:
        db.execute(text("DELETE FROM runs"))
        assert db.execute(text("SELECT count(*) FROM writes")).scalar() == 0
