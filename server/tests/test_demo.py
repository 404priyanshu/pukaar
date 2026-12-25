"""Demo calls: an AI plays the operator, and anyone can listen."""

import asyncio

import pytest
from starlette.websockets import WebSocketDisconnect
from test_app import PASSCODE, client  # noqa: F401
from test_public import calls_left, visitor

import app as server
import stage
from audience import AGENT, OPERATOR, Audience
from config import DEMO_CALLS_AT_ONCE, DEMO_CALLS_PER_DAY, VISITOR_DEMOS_PER_DAY
from helpline import Operator
from limits import PublicLimits
from result import Turn
from stage import StageTransport, play_operator


@pytest.fixture
def public(client, tmp_path, monkeypatch):  # noqa: F811
    async def say(line):
        return bytes(640)

    monkeypatch.setattr(server.app.state.operator_voice, "say", say)
    server.app.state.limits = PublicLimits(4, tmp_path / "usage.json")
    return client


def start(client, name="1.1.1.1"):  # noqa: F811
    return client.post("/api/demo", headers=visitor(name))


def test_a_visitor_can_listen_to_a_whole_call(public):
    call = start(public).json()
    key = {"X-Call-Key": call["key"]}
    state = public.get(f"/api/calls/{call['id']}", headers=key).json()
    assert (state["is_demo"], state["status"], state["contacts"]) == (True, "waiting", [])
    with public.websocket_connect(f"/api/calls/{call['id']}/listen") as socket:
        socket.send_text(call["key"])
        with pytest.raises(WebSocketDisconnect):
            while True:
                socket.receive_bytes()
    state = public.get(f"/api/calls/{call['id']}", headers=key).json()
    assert state["status"] in ("writing_result", "finished")


def test_only_the_key_opens_the_sound(public):
    call = start(public).json()
    with public.websocket_connect(f"/api/calls/{call['id']}/listen") as socket:
        socket.send_text("wrong")
        with pytest.raises(WebSocketDisconnect):
            socket.receive_bytes()
    assert server.app.state.calls[call["id"]].status == "waiting"


def test_nobody_can_join_a_demo_call(public):
    call = start(public).json()
    reply = public.post(f"/api/calls/{call['id']}/offer", json={"sdp": "offer"})
    assert reply.status_code == 409


def test_demo_calls_do_not_use_up_the_public_calls(public):
    before = calls_left(public)
    call = start(public).json()
    server.app.state.calls[call["id"]].status = "in_call"
    assert calls_left(public) == before


def test_demo_calls_have_their_own_limits(public):
    for _ in range(VISITOR_DEMOS_PER_DAY):
        assert start(public).status_code == 200
    assert start(public).status_code == 429
    for i in range(DEMO_CALLS_PER_DAY - VISITOR_DEMOS_PER_DAY):
        assert start(public, f"2.2.2.{i}").status_code == 200
    assert start(public, "3.3.3.3").status_code == 429


def test_only_a_few_demo_calls_run_at_once(public):
    for i in range(DEMO_CALLS_AT_ONCE):
        call = start(public, f"2.2.2.{i}").json()
        server.app.state.calls[call["id"]].status = "in_call"
    assert start(public, "3.3.3.3").status_code == 429


def test_without_public_calls_a_demo_needs_the_passcode(client):  # noqa: F811
    assert client.post("/api/demo").status_code == 401
    assert client.post("/api/demo", headers=PASSCODE).status_code == 200


async def test_each_listener_hears_who_is_speaking():
    audience = Audience()
    sounds = audience.join()
    audience.hear(AGENT, b"ab")
    audience.hear(OPERATOR, b"cd")
    audience.close()
    assert [sounds.get_nowait() for _ in range(3)] == [AGENT + b"ab", OPERATOR + b"cd", None]
    assert audience.join().get_nowait() is None


class FakeStage(StageTransport):
    """A line that is already open and quiet."""

    def __init__(self, audience):
        super().__init__(audience)
        self.ended = False
        self.sent = b""

    async def hear(self, sound):
        self.sent += sound

    async def disconnect(self):
        self.ended = True


async def test_the_operator_answers_and_the_line_is_never_empty(monkeypatch):
    monkeypatch.setattr(stage, "ANSWER_AFTER_SECONDS", 0)
    audience = Audience()
    sounds, line = audience.join(), FakeStage(audience)
    transcript = [Turn(speaker="agent", text="नमस्ते, शिकायत दर्ज करानी है।")]
    said = []

    async def say(text):
        said.append(text)
        return b"\x01" * 1000

    operator = Operator("4021778536", "4572", "4527")
    playing = asyncio.create_task(play_operator(line, audience, operator, say, transcript))
    await asyncio.sleep(0.25)
    playing.cancel()
    assert said == [operator.lines[0]]
    assert sounds.get_nowait() == OPERATOR + b"\x01" * 640
    assert b"\x01" * 1000 in line.sent
    assert len(line.sent) >= 640 * 6


async def test_a_demo_call_ends_when_nobody_listens(monkeypatch):
    monkeypatch.setattr(stage, "NOBODY_LISTENS_SECONDS", 0.1)
    audience = Audience()
    line = FakeStage(audience)
    audience.leave(audience.join())
    operator = Operator("4021778536", "4572", "4527")
    await asyncio.wait_for(play_operator(line, audience, operator, None, []), 2)
    assert line.ended


async def test_the_line_opens_before_anyone_speaks():
    line = StageTransport(Audience())
    opened = asyncio.create_task(line.connect())
    await asyncio.sleep(0.05)
    assert not opened.done()
    line.input().ready.set()
    await asyncio.wait_for(opened, 1)
