import time
from dataclasses import replace
from datetime import timedelta
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

import app as server
from brief import SAMPLE_BRIEF
from language_model import BriefDraft, keep_only_written_number
from result import Draft, Turn, build_result

PASSCODE = {"X-Passcode": "test-passcode"}


class FakeModel:
    """Stands in for Sarvam, so tests never use the network or credits."""

    fail = False

    async def read_complaint(self, complaint):
        if self.fail:
            raise RuntimeError("model is down")
        return BriefDraft(problem=complaint)

    async def read_call(self, turns):
        if self.fail:
            raise RuntimeError("model is down")
        return Draft(complaint_number="4572", follow_up_quote="24 घंटे", summary="Ho gaya.")


class FakeWebRTC:
    async def handle_web_request(self, request, start):
        if request.sdp == "broken":
            raise ValueError("bad offer")
        await start(None)
        return {"sdp": "answer", "type": "answer", "pc_id": "1"}

    async def close(self):
        pass


@pytest.fixture
def client(monkeypatch):
    async def fake_run_call(transport, settings, voice, brief, transcript, on_problem):
        transcript += [
            Turn(speaker="operator", text="नंबर 4572 है, 24 घंटे में ठीक होगा"),
            Turn(speaker="agent", text="चार, पाँच, सात, दो। सही है?"),
            Turn(speaker="operator", text="जी हाँ"),
        ]

    monkeypatch.setenv("SARVAM_API_KEY", "fake")
    monkeypatch.setenv("APP_PASSCODE", PASSCODE["X-Passcode"])
    monkeypatch.setenv("SARVAM_TTS_MODEL", "")
    monkeypatch.setenv("SARVAM_TTS_VOICE", "")
    monkeypatch.setattr(server, "run_call", fake_run_call)
    monkeypatch.setattr(server, "SmallWebRTCTransport", lambda *args: None)
    with TestClient(server.app) as client:
        server.app.state.model = FakeModel()
        server.app.state.webrtc = FakeWebRTC()
        yield client


def new_call(client) -> str:
    response = client.post("/api/calls", json=SAMPLE_BRIEF.model_dump(), headers=PASSCODE)
    assert response.status_code == 200
    return response.json()["id"]


def wait_for_result(client, call_id) -> dict:
    for _ in range(100):
        state = client.get(f"/api/calls/{call_id}", headers=PASSCODE).json()
        if state["status"] == "finished":
            return state["result"]
        time.sleep(0.01)
    raise AssertionError("The call never finished")


@pytest.mark.parametrize("headers", [{}, {"X-Passcode": ""}, {"X-Passcode": "wrong"}])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/briefs", {"text": "bijli nahi aa rahi hai"}),
        ("POST", "/api/calls", SAMPLE_BRIEF.model_dump()),
        ("GET", "/api/calls/anything", None),
    ],
)
def test_passcode_is_required(client, monkeypatch, headers, method, path, body):
    async def no_wait(seconds):
        pass

    monkeypatch.setattr(server.asyncio, "sleep", no_wait)
    assert client.request(method, path, json=body, headers=headers).status_code == 401
    assert server.app.state.calls == {}


def test_passcode_may_have_any_character(client):
    server.app.state.settings = replace(server.app.state.settings, passcode="पुकार 100%")
    headers = {"X-Passcode": quote("पुकार 100%")}
    assert client.get("/api/calls/nope", headers=headers).status_code == 404


def test_a_full_call_gives_a_result_card(client):
    call_id = new_call(client)
    assert client.get(f"/api/calls/{call_id}/operator").json()["status"] == "waiting"
    assert client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"}).status_code == 200
    result = wait_for_result(client, call_id)
    assert (result["status"], result["complaint_number"]) == ("Done", "4572")


def test_lines_can_be_read_during_the_call(client):
    call_id = new_call(client)
    assert client.get(f"/api/calls/{call_id}", headers=PASSCODE).json()["transcript"] == []
    call = server.app.state.calls[call_id]
    call.status = "in_call"
    call.transcript.append(Turn(speaker="agent", text="नमस्ते"))
    state = client.get(f"/api/calls/{call_id}", headers=PASSCODE).json()
    assert state["transcript"] == [{"speaker": "agent", "text": "नमस्ते"}]
    assert state["result"] is None


def test_call_time_starts_when_answered_and_stops_at_the_end(client):
    call_id = new_call(client)
    call = server.app.state.calls[call_id]
    assert call.seconds == 0
    call.answered = call.created - timedelta(seconds=90)
    assert client.get(f"/api/calls/{call_id}", headers=PASSCODE).json()["seconds"] >= 90
    call.ended = call.answered + timedelta(seconds=84)
    assert client.get(f"/api/calls/{call_id}", headers=PASSCODE).json()["seconds"] == 84


def test_number_steps_follow_the_call_and_then_the_result(client):
    call_id = new_call(client)
    call = server.app.state.calls[call_id]

    def steps():
        check = client.get(f"/api/calls/{call_id}", headers=PASSCODE).json()["number_check"]
        return check["number"], check["said"], check["read_back"], check["confirmed"]

    assert steps() == (None, False, False, False)
    call.transcript.append(Turn(speaker="operator", text="शिकायत नंबर 4572 है"))
    assert steps() == ("4572", True, False, False)
    call.transcript.append(Turn(speaker="agent", text="चार, पाँच, सात, दो। सही है?"))
    assert steps() == ("4572", True, True, False)
    call.transcript.append(Turn(speaker="operator", text="जी हाँ"))
    assert steps() == ("4572", True, True, True)
    # The final result wins, even over a number that looked confirmed.
    call.result = build_result(call.transcript, None, call.created)
    assert steps() == (None, True, True, False)


def test_operator_link_works_once_and_shows_no_private_details(client):
    call_id = new_call(client)
    client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"})
    assert client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"}).status_code == 409
    assert set(client.get(f"/api/calls/{call_id}/operator").json()) == {
        "status",
        "link_expired",
        "cut_short",
    }


def test_failed_connection_can_be_tried_again(client):
    call_id = new_call(client)
    assert client.post(f"/api/calls/{call_id}/offer", json={"sdp": "broken"}).status_code == 400
    assert server.app.state.calls[call_id].seconds == 0
    assert client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"}).status_code == 200


def test_old_link_stops_working(client):
    call_id = new_call(client)
    server.app.state.calls[call_id].created -= timedelta(minutes=31)
    assert client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"}).status_code == 410


def test_unknown_call(client):
    assert client.get("/api/calls/nope/operator").status_code == 404


def test_result_card_survives_a_model_failure(client):
    server.app.state.model.fail = True
    call_id = new_call(client)
    client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"})
    result = wait_for_result(client, call_id)
    assert result["status"] == "Needs you"
    assert result["complaint_number"] is None
    assert len(result["transcript"]) == 3


def test_brief_failure_is_a_clear_error(client):
    server.app.state.model.fail = True
    response = client.post("/api/briefs", json={"text": "bijli nahi aa rahi hai"}, headers=PASSCODE)
    assert response.status_code == 502


def test_consumer_number_must_be_in_the_complaint():
    draft = BriefDraft(consumer_number="4021778536")
    written = "mera consumer number 4021 7785 36 hai"
    assert keep_only_written_number(written, draft).consumer_number == "4021778536"
    assert keep_only_written_number("bijli nahi hai", draft).consumer_number == ""


def test_a_call_that_breaks_says_so(client, monkeypatch):
    async def broken_call(transport, settings, voice, brief, transcript, on_problem):
        transcript.append(Turn(speaker="operator", text="जी, बताइए।"))
        on_problem()

    monkeypatch.setattr(server, "run_call", broken_call)
    call_id = new_call(client)
    assert client.get(f"/api/calls/{call_id}/operator").json()["cut_short"] is False
    client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"})
    result = wait_for_result(client, call_id)
    assert result["status"] == "Needs you"
    assert result["reasons"][0] == "A technical problem cut the call short."
    assert client.get(f"/api/calls/{call_id}/operator").json()["cut_short"] is True
