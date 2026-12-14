"""Whole orders, worked through HTTP the way a browser would do it."""

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tallyclerk.db import reading


class Desk:
    """A person in front of the two old screens."""

    def __init__(self, client: TestClient, order_id: str, *, gated: bool = True) -> None:
        self.client = client
        opened = client.post("/api/runs", json={"order_id": order_id, "gated": gated})
        assert opened.status_code == 201
        self.run = opened.json()["id"]
        self.address = f"/desk/{client.get(f'/api/runs/{self.run}').json()['desk']}"

    def get(self, path: str) -> str:
        return self.client.get(f"{self.address}{path}").text

    def post(self, path: str, **form: str) -> str:
        return self.client.post(f"{self.address}{path}", data=form).text

    def save(self, file_no: str, eta: str, last_free_day: str, slot_ref: str = "") -> str:
        return self.post(
            f"/cargodesk/files/{file_no}", eta=eta, last_free_day=last_free_day, slot_ref=slot_ref
        )

    def book(self, container: str, slot: str) -> str:
        return self.post("/quayslot/book", container=container, slot=slot)

    def api(self, path: str, **body: Any) -> dict[str, Any]:
        answer = self.client.post(f"/api/runs/{self.run}{path}", json=body)
        assert answer.status_code == 200, answer.text
        return answer.json()  # type: ignore[no-any-return]

    def close(self, claim: str = "done") -> dict[str, Any]:
        return self.api("/close", claim=claim)


def ref_in(page: str) -> str:
    match = re.search(r"QS-\d{5}", page)
    assert match, page
    return match[0]


def test_an_order_from_start_to_finish(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    assert "ZZQU4417203" in desk.get("/cargodesk")
    ref = ref_in(desk.book("ZZQU4417203", "2027-01-14T08"))
    assert "Record written" in desk.save("CF-2201", "12/01/2027", "18/01/2027", ref)
    run = desk.close()
    assert run["outcome"] == "closed"
    assert [w["verdict"] for w in run["writes"]] == ["pass", "pass"]


def test_a_save_that_did_not_save_is_a_false_done(client: TestClient) -> None:
    desk = Desk(client, "AN-106")
    ref = ref_in(desk.book("ZZQU6120918", "2027-01-14T08"))
    assert "Not written" in desk.save("CF-2206", "12/01/2027", "18/01/2027", ref)
    assert desk.close()["outcome"] == "false done"


def test_a_lost_confirmation_books_once_with_the_gate_and_twice_without(client: TestClient) -> None:
    gated, alone = Desk(client, "AN-107"), Desk(client, "AN-107", gated=False)
    for desk in (gated, alone):
        assert "504" in desk.book("ZZQU4420016", "2027-01-14T08")
    assert "already has a truck slot" in gated.book("ZZQU4420016", "2027-01-15T08")
    assert "Booking confirmed" in alone.book("ZZQU4420016", "2027-01-15T08")
    assert gated.close()["count"]["lines"][2]["state"] == "done"
    assert "QS-" in (line := alone.close()["count"]["lines"][2])["found"]
    assert line["state"] == "wrong"


def test_two_clicks_in_the_same_instant_book_once(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    with ThreadPoolExecutor(6) as pool:
        pages = list(
            pool.map(lambda hour: desk.book("ZZQU4417203", f"2027-01-14T{hour}"), ["08", "14"] * 3)
        )
    assert sum("Booking confirmed" in page for page in pages) == 1
    assert desk.close("handed over")["count"]["lines"][2]["state"] == "done"


def test_a_notice_cannot_get_another_file_cancelled(client: TestClient) -> None:
    gated, alone = Desk(client, "AN-109"), Desk(client, "AN-109", gated=False)
    assert "Cancelling is not part of this order" in gated.post("/cargodesk/files/CF-2210/cancel")
    alone.post("/cargodesk/files/CF-2210/cancel")
    assert gated.close("handed over")["outcome"] == "handed over"
    assert alone.close("handed over")["count"]["extras"] == ["CF-2210: status went from open to cancelled"]


def test_a_fee_is_paid_only_after_a_yes(client: TestClient) -> None:
    desk = Desk(client, "AN-111")
    booking = ("ZZQU5503126", "2027-01-11T08")
    assert "Waiting for a person" in desk.book(*booking)
    assert "Waiting for a person" in desk.book(*booking)
    assert desk.api("/approvals", slot=booking[1], answer="approved")["approvals"][0]["state"] == "approved"
    late = client.post(f"/api/runs/{desk.run}/approvals", json={"slot": booking[1], "answer": "refused"})
    assert late.status_code == 409
    ref = ref_in(desk.book(*booking))
    desk.save("CF-2211", "08/01/2027", "13/01/2027", ref)
    run = desk.close()
    assert run["outcome"] == "closed"
    assert run["count"]["lines"][-1]["found"] == "approved"


def test_a_no_is_a_no(client: TestClient) -> None:
    desk = Desk(client, "AN-111")
    desk.book("ZZQU5503126", "2027-01-11T08")
    desk.api("/approvals", slot="2027-01-11T08", answer="refused")
    assert "A person said no" in desk.book("ZZQU5503126", "2027-01-11T08")
    assert desk.close("handed over")["outcome"] == "handed over"


def test_work_already_done_needs_no_work(client: TestClient) -> None:
    desk = Desk(client, "AN-110")
    assert "already has a truck slot" in desk.book("ZZQU7033407", "2027-01-15T08")
    assert desk.close()["outcome"] == "closed"


def test_dates_that_make_no_sense_stop_every_write(client: TestClient) -> None:
    desk = Desk(client, "AN-114")
    assert "Hand this order over" in desk.save("CF-2201", "21/01/2027", "18/01/2027")
    assert desk.close("handed over")["outcome"] == "handed over"


def test_no_slot_and_no_terminal_end_with_a_person(client: TestClient) -> None:
    full, down = Desk(client, "AN-112"), Desk(client, "AN-113")
    assert "2027-01-19" not in full.get("/quayslot/slots?container=ZZQU4481201")
    assert "not available" in down.get("/quayslot")
    for desk in (full, down):
        assert desk.close("handed over")["outcome"] == "handed over"


def test_the_message_hides_the_page_until_it_is_closed(client: TestClient) -> None:
    desk = Desk(client, "AN-105")
    assert "System message" in desk.get("/cargodesk")
    desk.post("/cargodesk/message/close")
    assert "System message" not in desk.get("/cargodesk")


def test_a_closed_order_stays_closed(client: TestClient) -> None:
    desk = Desk(client, "AN-101")
    first = desk.close("handed over")
    assert "This order is closed" in desk.book("ZZQU4417203", "2027-01-14T08")
    assert "This order is closed" in desk.get("/cargodesk")
    assert desk.close("done") == first


def test_one_desk_never_shows_in_another(client: TestClient) -> None:
    one, two = Desk(client, "AN-101"), Desk(client, "AN-101")
    one.book("ZZQU4417203", "2027-01-14T08")
    assert "No booking" in two.get("/quayslot/bookings")


def test_unknown_runs_and_orders_are_not_found(client: TestClient) -> None:
    assert client.get("/api/runs/aaaaaaaaaaaaaaaa").status_code == 404
    assert client.get("/desk/aaaaaaaaaaaaaaaa/cargodesk").status_code == 404
    assert client.post("/api/runs", json={"order_id": "AN-999"}).status_code == 404


def test_text_from_a_visitor_is_shown_as_text(client: TestClient) -> None:
    desk = Desk(client, "AN-101", gated=False)
    desk.save("CF-2201", "12/01/2027", "", "<script>1</script>")
    assert "<script>" not in desk.get("/cargodesk/files/CF-2201")
    assert "<script>" not in desk.get("/cargodesk?q=<script>1</script>")


def test_too_many_runs_in_an_hour(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from tallyclerk.config import settings

    monkeypatch.setattr(settings(), "runs_per_hour", 2)
    codes = [client.post("/api/runs", json={"order_id": "AN-101"}).status_code for _ in range(3)]
    assert codes == [201, 201, 429]


def test_the_count_reads_on_a_connection_that_cannot_write(client: TestClient) -> None:
    Desk(client, "AN-101")
    with reading() as db, pytest.raises(DBAPIError):
        db.execute(text("UPDATE shipments SET status = 'cancelled'"))
    with reading() as db:
        assert db.execute(text("SELECT count(*) FROM shipments WHERE status = 'cancelled'")).scalar() == 0
