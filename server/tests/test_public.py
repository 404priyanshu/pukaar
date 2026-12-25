"""People without the passcode: what they can do, and where they are stopped."""

import asyncio
import json
from datetime import timedelta

import httpx
import pytest
from test_app import PASSCODE, TAMIL_BRIEF, client, new_call, wait_for_result  # noqa: F401

import app as server
import limits
from brief import SAMPLE_BRIEF
from calls import now_in_india
from limits import DayCount, PublicLimits

BODY = {"brief": SAMPLE_BRIEF.model_dump()}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    # A wrong passcode waits for a second.
    monkeypatch.setattr(server.asyncio, "sleep", _nothing)


async def _nothing(seconds):
    pass


@pytest.fixture
def public(client, tmp_path):  # noqa: F811
    server.app.state.limits = PublicLimits(4, tmp_path / "usage.json")
    return client


def visitor(name="1.1.1.1", **headers):
    return {"X-Real-IP": name, **headers}


def set_up(client, name="1.1.1.1"):  # noqa: F811
    return client.post("/api/calls", json=BODY, headers=visitor(name))


def join(client, call_id):  # noqa: F811
    return client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"})


def finish(client, name):  # noqa: F811
    reply = set_up(client, name)
    assert reply.status_code == 200, reply.json()
    call = reply.json()
    assert join(client, call["id"]).status_code == 200
    server.app.state.calls[call["id"]].status = "finished"
    return call


def calls_left(client):  # noqa: F811
    return client.get("/api/access").json()["calls_left"]


def test_closed_without_the_setting(client):  # noqa: F811
    assert client.get("/api/access").json() == {"is_public": False, "calls_left": 0}
    assert set_up(client).status_code == 401


def test_a_wrong_passcode_is_refused_even_when_public(public):
    headers = visitor(**{"X-Passcode": "wrong"})
    assert public.post("/api/calls", json=BODY, headers=headers).status_code == 401


def test_a_visitor_can_make_a_whole_call(public):
    text = {"text": "bijli nahi aa rahi hai"}
    assert public.post("/api/briefs", json=text, headers=visitor()).status_code == 200
    other = {"brief": TAMIL_BRIEF, "language": "ta-IN"}
    assert public.post("/api/briefs/hindi", json=other, headers=visitor()).status_code == 200
    call = set_up(public).json()
    assert join(public, call["id"]).status_code == 200
    state = public.get(f"/api/calls/{call['id']}", headers={"X-Call-Key": call["key"]})
    assert state.json()["brief"] == SAMPLE_BRIEF.model_dump()


def test_the_operator_link_does_not_open_the_call_page(public):
    call = set_up(public).json()
    other = set_up(public).json()
    path = f"/api/calls/{call['id']}"
    for headers in ({}, {"X-Call-Key": ""}, {"X-Call-Key": call["id"]}):
        assert public.get(path, headers=headers).status_code == 401
    assert public.get(path, headers={"X-Call-Key": other["key"]}).status_code == 401
    assert public.get(path, headers=PASSCODE).status_code == 200
    assert call["key"] not in public.get(f"{path}/operator").text


def test_the_day_ends_when_all_calls_are_used(public):
    for name in "abcd":
        finish(public, name)
    assert calls_left(public) == 0
    refused = set_up(public, "e")
    assert refused.status_code == 429
    assert "tomorrow" in refused.json()["detail"]


def test_waiting_calls_hold_a_place_until_the_link_expires(public):
    waiting = [set_up(public, name).json()["id"] for name in "abcd"]
    assert calls_left(public) == 0
    assert set_up(public, "e").status_code == 429
    server.app.state.calls[waiting[0]].created -= timedelta(minutes=31)
    assert calls_left(public) == 1
    assert set_up(public, "e").status_code == 200


def test_one_visitor_cannot_use_all_the_calls(public):
    finish(public, "a")
    finish(public, "a")
    assert set_up(public, "a").status_code == 200
    assert set_up(public, "a").status_code == 429
    assert set_up(public, "b").status_code == 200


async def test_many_requests_at_once_cannot_pass_the_limit(public, monkeypatch):
    async def slow_voice(settings):
        # Lets the other requests run before this one ends.
        await asyncio.to_thread(lambda: None)
        return settings.voice

    monkeypatch.setattr(server, "pick_voice", slow_voice)
    transport = httpx.ASGITransport(server.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as web:

        async def ask(name):
            reply = await web.post("/api/calls", json=BODY, headers=visitor(name))
            return reply.status_code

        assert (await asyncio.gather(*(ask("a") for _ in range(10)))).count(200) == 3
        assert (await asyncio.gather(*(ask(name) for name in "bcdefg"))).count(200) == 1


def test_a_failed_connection_does_not_count(public):
    call_id = set_up(public).json()["id"]
    broken = public.post(f"/api/calls/{call_id}/offer", json={"sdp": "broken"})
    assert broken.status_code == 400
    assert calls_left(public) == 3
    assert join(public, call_id).status_code == 200
    assert calls_left(public) == 3


def test_only_two_public_calls_at_once(public):
    first, second, third = (set_up(public, name).json()["id"] for name in "abc")
    for call_id in (first, second):
        assert join(public, call_id).status_code == 200
        server.app.state.calls[call_id].status = "in_call"
    busy = join(public, third)
    assert (busy.status_code, "busy" in busy.json()["detail"]) == (429, True)
    server.app.state.calls[first].status = "finished"
    assert join(public, third).status_code == 200


def test_the_passcode_has_no_daily_limit(public):
    for name in "abcd":
        finish(public, name)
    for _ in range(5):
        call_id = new_call(public)
        assert join(public, call_id).status_code == 200
        wait_for_result(public, call_id)
    assert calls_left(public) == 0


def test_briefs_are_limited_for_each_visitor_and_for_everyone(public, monkeypatch):
    monkeypatch.setattr(limits, "VISITOR_BRIEFS_PER_DAY", 2)
    monkeypatch.setattr(limits, "PUBLIC_BRIEFS_PER_DAY", 3)

    def write(name):
        body = {"text": "bijli nahi aa rahi hai"}
        return public.post("/api/briefs", json=body, headers=visitor(name)).status_code

    assert [write("a"), write("a"), write("a")] == [200, 200, 429]
    assert [write("b"), write("b")] == [200, 429]


def test_the_limit_survives_a_restart(public, tmp_path):
    finish(public, "9.9.9.9")
    file = tmp_path / "usage.json"
    assert PublicLimits(4, file).calls_left([]) == 3
    # Only times are saved, never who called.
    assert "9.9.9.9" not in file.read_text()
    assert set(json.loads(file.read_text())) == {"calls"}


def test_the_count_forgets_after_a_day(tmp_path):
    file = tmp_path / "usage.json"
    old, new = now_in_india() - timedelta(hours=25), now_in_india() - timedelta(hours=23)
    file.write_text(json.dumps({"calls": [old.isoformat(), new.isoformat()]}))
    assert DayCount(file).count("calls") == 1


def test_a_usage_file_that_cannot_be_written_stops_the_start(tmp_path):
    with pytest.raises(OSError):
        DayCount(tmp_path / "missing" / "usage.json")


def test_old_calls_are_deleted(public):
    call = set_up(public).json()
    server.app.state.calls[call["id"]].created -= timedelta(hours=25)
    headers = {"X-Call-Key": call["key"]}
    assert public.get(f"/api/calls/{call['id']}", headers=headers).status_code == 404
    assert server.app.state.calls == {}
