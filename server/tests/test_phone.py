"""Real phone calls, with a stand-in for the phone service."""

import json
from datetime import timedelta

import httpx
import pytest
from starlette.websockets import WebSocketDisconnect
from test_app import PASSCODE, client, new_call, wait_for_result  # noqa: F401
from test_public import BODY, no_wait, visitor  # noqa: F401

import app as server
import phone
from calls import NOBODY_ANSWERED, now_in_india
from config import PHONE_CALLS_PER_DAY, PhoneLine
from limits import PublicLimits

LINE = PhoneLine(
    auth_id="MA_TEST",
    auth_token="secret-token",
    number="+918000000000",
    public_url="https://pukaar.test",
    contacts={"Me": "+919800000000", "Riya": "+919811111111"},
)
HEADERS = PASSCODE


class PhoneService:
    """Remembers what it was asked, and answers with the given status."""

    def __init__(self):
        self.status, self.text = 200, "{}"
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status, text=self.text)

    @property
    def dialed(self) -> dict:
        return json.loads(self.requests[-1].content)


@pytest.fixture
def service(client, monkeypatch):  # noqa: F811
    fake = PhoneService()
    state = server.app.state
    settings = state.settings
    monkeypatch.setattr(
        state, "settings", type(settings)(**{**vars(settings), "phone": LINE}), raising=False
    )
    monkeypatch.setattr(
        state, "web", httpx.AsyncClient(transport=httpx.MockTransport(fake)), raising=False
    )
    return fake


def call_phone(client, call_id, contact="Me", headers=HEADERS):  # noqa: F811
    return client.post(f"/api/calls/{call_id}/phone", json={"contact": contact}, headers=headers)


def state_of(client, call_id):  # noqa: F811
    return client.get(f"/api/calls/{call_id}", headers=HEADERS).json()


def path_of(service, name="answer"):
    return service.dialed[f"{name}_url"].removeprefix(LINE.public_url)


def test_a_phone_rings_and_the_page_sees_only_names(client, service):  # noqa: F811
    call_id = new_call(client)
    assert state_of(client, call_id)["contacts"] == ["Me", "Riya"]
    assert call_phone(client, call_id, "Riya").status_code == 200
    assert service.dialed["to"] == LINE.contacts["Riya"]
    assert service.dialed["from"] == LINE.number
    assert service.requests[-1].headers["X-Auth-Token"] == LINE.auth_token
    state = state_of(client, call_id)
    assert (state["status"], state["contact"]) == ("ringing", "Riya")
    assert "+91" not in json.dumps(state)


def test_only_contacts_from_the_settings_can_be_called(client, service):  # noqa: F811
    call_id = new_call(client)
    for wanted in ("Stranger", "+919999999999", ""):
        assert call_phone(client, call_id, wanted).status_code == 403
    assert service.requests == []


def test_a_visitor_cannot_call_a_phone(client, service, tmp_path):  # noqa: F811
    server.app.state.limits = PublicLimits(4, tmp_path / "usage.json")
    call = client.post("/api/calls", json=BODY, headers=visitor()).json()
    key = {"X-Call-Key": call["key"]}
    state = client.get(f"/api/calls/{call['id']}", headers=key).json()
    assert state["contacts"] == []
    assert call_phone(client, call["id"], headers=key).status_code == 403
    assert service.requests == []


def test_nobody_else_can_start_the_phone_call(client, service):  # noqa: F811
    call_id = new_call(client)
    assert call_phone(client, call_id, headers={}).status_code == 401
    assert service.requests == []


def test_without_a_phone_line_there_is_nobody_to_call(client):  # noqa: F811
    call_id = new_call(client)
    assert state_of(client, call_id)["contacts"] == []
    assert call_phone(client, call_id).status_code == 403


def test_one_phone_call_at_a_time_and_a_daily_limit(client, service):  # noqa: F811
    first, second = new_call(client), new_call(client)
    assert call_phone(client, first).status_code == 200
    assert call_phone(client, first).status_code == 409
    assert call_phone(client, second).status_code == 429
    client.post(path_of(service, "hangup"))
    for _ in range(PHONE_CALLS_PER_DAY - 1):
        assert call_phone(client, second).status_code == 200
        client.post(path_of(service, "hangup"))
    assert call_phone(client, second).status_code == 429
    assert len(service.requests) == PHONE_CALLS_PER_DAY


@pytest.mark.parametrize(
    ("status", "text", "message"),
    [
        (401, "", "keys"),
        (402, "", "credit"),
        (400, "From number not owned by account", "number in the settings"),
        (500, "MA_TEST", "try again"),
    ],
)
def test_a_refused_call_can_be_tried_again(client, service, status, text, message):  # noqa: F811
    service.status, service.text = status, text
    call_id = new_call(client)
    reply = call_phone(client, call_id)
    assert reply.status_code == 502
    assert message in reply.json()["detail"]
    assert "MA_TEST" not in reply.text
    assert state_of(client, call_id)["status"] == "waiting"


def test_refused_calls_do_not_use_up_the_day(client, service):  # noqa: F811
    call_id = new_call(client)
    service.status = 402
    for _ in range(PHONE_CALLS_PER_DAY + 1):
        assert call_phone(client, call_id).status_code == 502
    service.status = 200
    assert call_phone(client, call_id).status_code == 200


def test_an_unanswered_phone_can_be_called_again(client, service):  # noqa: F811
    call_id = new_call(client)
    call_phone(client, call_id)
    assert client.post(path_of(service, "hangup")).status_code == 200
    state = state_of(client, call_id)
    assert (state["status"], state["phone_problem"]) == ("waiting", NOBODY_ANSWERED)
    assert call_phone(client, call_id).status_code == 200
    # This time the phone service never says that the call ended.
    server.app.state.calls[call_id].dialed = now_in_india() - timedelta(minutes=2)
    assert state_of(client, call_id)["status"] == "waiting"


def test_an_answered_phone_is_connected_to_the_agent(client, service, monkeypatch):  # noqa: F811
    built = []

    async def open_audio(socket, line, web):
        built.append(await socket.receive_text())
        return "transport"

    monkeypatch.setattr(server, "open_audio", open_audio)
    call_id = new_call(client)
    call_phone(client, call_id)
    answer = client.post(path_of(service))
    assert answer.headers["content-type"].startswith("application/xml")
    audio = path_of(service).replace("/answer", "/audio")
    assert f"wss://pukaar.test{audio}</Stream>" in answer.text
    with client.websocket_connect(audio) as socket:
        socket.send_text("start")
        wait_for_result(client, call_id)
    assert built == ["start"]
    # The same address does not open a second call.
    assert "Hangup" in client.post(path_of(service)).text
    with pytest.raises(WebSocketDisconnect), client.websocket_connect(audio) as socket:
        socket.receive_text()


def test_broken_audio_puts_the_call_back(client, service):  # noqa: F811
    call_id = new_call(client)
    call_phone(client, call_id)
    with client.websocket_connect(path_of(service).replace("/answer", "/audio")) as socket:
        socket.send_text("not json")
        with pytest.raises(WebSocketDisconnect):
            socket.receive_text()
    state = state_of(client, call_id)
    assert state["status"] == "waiting"
    assert "sound did not connect" in state["phone_problem"]


def test_a_connection_that_fails_at_once_puts_the_call_back(client, service, monkeypatch):  # noqa: F811
    async def fail(self, *args, **kwargs):
        raise RuntimeError("The phone service is gone")

    call_id = new_call(client)
    call_phone(client, call_id)
    audio = path_of(service).replace("/answer", "/audio")
    monkeypatch.setattr(server.WebSocket, "accept", fail)
    with pytest.raises(WebSocketDisconnect), client.websocket_connect(audio):
        pass
    assert state_of(client, call_id)["status"] == "waiting"


def test_a_wrong_key_reaches_nothing(client, service):  # noqa: F811
    call_id = new_call(client)
    call_phone(client, call_id)
    for name in ("answer", "hangup"):
        assert client.post(f"/api/phone/{call_id}/wrong/{name}").status_code == 404
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(f"/api/phone/{call_id}/wrong/audio") as socket,
    ):
        socket.receive_text()
    assert state_of(client, call_id)["status"] == "ringing"


async def test_hanging_up_uses_the_phone_service():
    service = PhoneService()
    web = httpx.AsyncClient(transport=httpx.MockTransport(service))
    await phone.VobizSerializer("stream", "call-7", LINE, web)._hang_up_call()
    request = service.requests[0]
    assert request.method == "DELETE"
    assert request.url.path.endswith("/Account/MA_TEST/Call/call-7/")
