"""The relay that carries the audio when the server is online.

Most hosts only let web traffic in, so the browser cannot send audio straight to the server.
Both sides connect out to Cloudflare's TURN relay instead.
"""

import httpx
from pydantic import BaseModel

from config import (
    CALL_LIMIT_SECONDS,
    OPERATOR_LINK_MINUTES,
    RELAY_SERVER_URL,
    RELAY_URL,
    Settings,
)

# Long enough for a link that is opened at once but answered at the last minute.
KEY_SECONDS = OPERATOR_LINK_MINUTES * 60 + CALL_LIMIT_SECONDS + 5 * 60
# Browsers get slow when they have to try many addresses. These work on almost every network.
BROWSER_URLS = {
    "stun:stun.cloudflare.com:3478",
    "turn:turn.cloudflare.com:3478?transport=udp",
    RELAY_SERVER_URL,
}


class RelayServer(BaseModel):
    urls: list[str]
    username: str | None = None
    credential: str | None = None


async def get_relay(settings: Settings, client: httpx.AsyncClient) -> list[RelayServer]:
    """Short-lived relay keys for one call. Empty when no relay is set up, as on one computer."""
    if not settings.turn_key_id:
        return []
    response = await client.post(
        RELAY_URL.format(key_id=settings.turn_key_id),
        headers={"Authorization": f"Bearer {settings.turn_key_secret}"},
        json={"ttl": KEY_SECONDS},
    )
    response.raise_for_status()
    servers = [RelayServer.model_validate(server) for server in response.json()["iceServers"]]
    for server in servers:
        server.urls = [url for url in server.urls if url in BROWSER_URLS]
    servers = [server for server in servers if server.urls]
    if not any(RELAY_SERVER_URL in server.urls for server in servers):
        raise ValueError("The relay did not offer the address that the server needs")
    return servers


def for_server(relay: list[RelayServer]) -> list[RelayServer]:
    """The server uses the relay on the normal HTTPS port, which every host lets out."""
    return [
        server.model_copy(update={"urls": [RELAY_SERVER_URL]})
        for server in relay
        if RELAY_SERVER_URL in server.urls
    ]
