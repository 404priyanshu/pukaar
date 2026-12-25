"""Real phone calls through Vobiz.

Vobiz dials the number. When someone answers, it asks our server what to do, and we tell it to
open a WebSocket that carries the audio both ways.
"""

import json
from xml.sax.saxutils import escape

import httpx
from fastapi import WebSocket
from loguru import logger
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)

from config import CALL_LIMIT_SECONDS, GOODBYE_SECONDS, RING_SECONDS, VOBIZ_URL, PhoneLine


class PhoneError(Exception):
    """The message is shown to the user."""


def _headers(line: PhoneLine) -> dict[str, str]:
    return {"X-Auth-ID": line.auth_id, "X-Auth-Token": line.auth_token}


async def dial(line: PhoneLine, web: httpx.AsyncClient, number: str, path: str) -> None:
    """Start ringing a number. Vobiz then calls the addresses under `path` on our server."""
    try:
        response = await web.post(
            f"{VOBIZ_URL}/Account/{line.auth_id}/Call/",
            headers=_headers(line),
            json={
                "from": line.number,
                "to": number,
                "answer_url": f"{line.public_url}{path}/answer",
                "answer_method": "POST",
                "hangup_url": f"{line.public_url}{path}/hangup",
                "hangup_method": "POST",
                "ring_timeout": RING_SECONDS,
                # Ends the call even if our server stops working.
                "time_limit": CALL_LIMIT_SECONDS + 2 * GOODBYE_SECONDS,
            },
        )
    except httpx.HTTPError as error:
        # The error text holds the account id, so only its type is logged.
        logger.error(f"Could not reach the phone service: {type(error).__name__}")
        raise PhoneError("Could not reach the phone service. Please try again.") from error
    if response.is_success:
        return
    logger.error(f"The phone service refused the call: {response.status_code}")
    if response.status_code in (401, 404):
        raise PhoneError("The phone service did not accept the keys.")
    if response.status_code == 402:
        raise PhoneError("The phone account has no credit left.")
    if "not owned" in response.text:
        raise PhoneError("The phone number in the settings does not belong to this account.")
    raise PhoneError("The phone service refused the call. Please try again.")


def answer_xml(line: PhoneLine, path: str) -> str:
    """Tells Vobiz to connect the audio of the answered call to our server."""
    address = f"{line.public_url.replace('https://', 'wss://', 1)}{path}/audio"
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        '<Stream bidirectional="true" audioTrack="inbound" keepCallAlive="true" '
        f'contentType="audio/x-mulaw;rate=8000">{escape(address)}</Stream></Response>'
    )


class VobizSerializer(PlivoFrameSerializer):
    """Vobiz sends the same audio messages as Plivo. Only hanging up is different."""

    def __init__(self, stream_id: str, call_id: str, line: PhoneLine, web: httpx.AsyncClient):
        super().__init__(stream_id, call_id, line.auth_id, line.auth_token)
        self._line = line
        self._web = web

    async def _hang_up_call(self) -> None:
        try:
            response = await self._web.delete(
                f"{VOBIZ_URL}/Account/{self._line.auth_id}/Call/{self._call_id}/",
                headers=_headers(self._line),
            )
        except httpx.HTTPError as error:
            logger.error(f"Could not hang up the phone: {type(error).__name__}")
            return
        # 404 means that the call is already over.
        if not response.is_success and response.status_code != 404:
            logger.error(f"Could not hang up the phone: {response.status_code}")


async def open_audio(
    socket: WebSocket, line: PhoneLine, web: httpx.AsyncClient
) -> FastAPIWebsocketTransport:
    """Wait for the first message, which has the ids of the call. Then build the transport."""
    start = json.loads(await socket.receive_text())["start"]
    encoding = start.get("mediaFormat", {}).get("encoding", "audio/x-mulaw")
    if encoding != "audio/x-mulaw":
        raise ValueError(f"Unexpected audio format: {encoding}")
    return FastAPIWebsocketTransport(
        socket,
        FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            serializer=VobizSerializer(start["streamId"], start["callId"], line, web),
        ),
    )
