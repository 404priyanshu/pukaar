import httpx
import pytest
from aiortc.rtcicetransport import connection_kwargs
from pipecat.transports.smallwebrtc.connection import IceServer
from test_app import client, new_call  # noqa: F401

import app as server
from config import RELAY_SERVER_URL, Settings
from relay import KEY_SECONDS, for_server, get_relay

# The shape of a real reply, from Cloudflare's docs. The names and keys are made up.
REPLY = {
    "iceServers": [
        {"urls": ["stun:stun.cloudflare.com:3478", "stun:stun.cloudflare.com:443"]},
        {
            "urls": [
                "turn:turn.cloudflare.com:3478?transport=udp",
                "turn:turn.cloudflare.com:3478?transport=tcp",
                "turns:turn.cloudflare.com:5349?transport=tcp",
                "turn:turn.cloudflare.com:443?transport=udp",
                "turn:turn.cloudflare.com:80?transport=tcp",
                "turns:turn.cloudflare.com:443?transport=tcp",
            ],
            "username": "made-up-name",
            "credential": "made-up-password",
        },
    ]
}
WITH_RELAY = Settings("key", "passcode", turn_key_id="id", turn_key_secret="secret")


def cloudflare(status=201, reply=REPLY, seen=None):
    def answer(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=reply)

    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


async def test_no_relay_on_one_computer():
    assert await get_relay(Settings("key", "passcode"), cloudflare(500)) == []


async def test_browser_gets_a_few_addresses_and_the_server_gets_https():
    seen = []
    relay = await get_relay(WITH_RELAY, cloudflare(seen=seen))
    assert seen[0].headers["authorization"] == "Bearer secret"
    assert str(KEY_SECONDS).encode() in seen[0].content
    assert [len(entry.urls) for entry in relay] == [1, 2]
    # What the WebRTC library makes of it.
    used = connection_kwargs([IceServer(**entry.model_dump()) for entry in for_server(relay)])
    assert used == {
        "turn_server": ("turn.cloudflare.com", 443),
        "turn_ssl": True,
        "turn_transport": "tcp",
        "turn_username": "made-up-name",
        "turn_password": "made-up-password",
    }


@pytest.mark.parametrize("answer", [{"status": 401}, {"reply": {"iceServers": []}}])
async def test_a_broken_relay_is_an_error(answer):
    with pytest.raises((httpx.HTTPStatusError, ValueError)):
        await get_relay(WITH_RELAY, cloudflare(**answer))


def test_one_relay_key_for_each_call(client):  # noqa: F811
    seen = []
    call_id = new_call(client)
    server.app.state.settings = WITH_RELAY
    server.app.state.web = cloudflare(seen=seen)
    first = client.get(f"/api/calls/{call_id}/relay")
    assert first.json() == client.get(f"/api/calls/{call_id}/relay").json()
    assert first.json()[0] == {"urls": ["stun:stun.cloudflare.com:3478"]}
    assert "secret" not in first.text
    assert len(seen) == 1
    assert client.post(f"/api/calls/{call_id}/offer", json={"sdp": "offer"}).status_code == 200
    assert server.app.state.webrtc.servers[0].urls == [RELAY_SERVER_URL]
    # A used link gives no more keys.
    assert client.get(f"/api/calls/{call_id}/relay").status_code == 409


def test_the_page_hears_when_the_relay_is_down(client):  # noqa: F811
    call_id = new_call(client)
    server.app.state.settings = WITH_RELAY
    server.app.state.web = cloudflare(500)
    reply = client.get(f"/api/calls/{call_id}/relay")
    assert (reply.status_code, "try again" in reply.json()["detail"]) == (502, True)


def test_no_relay_keys_without_a_real_call(client):  # noqa: F811
    assert client.get("/api/calls/nope/relay").status_code == 404
