import base64
import json

import pytest
from websockets.asyncio.server import serve

from config import DEFAULT_VOICE, SPEAKING_PACE, Settings, Voice
from voice import build_tts, makes_sound, pick_voice

OTHER = Voice("some-new-model", "some-voice")
SETTINGS = Settings(sarvam_api_key="fake", passcode="fake-passcode", voice=OTHER)


@pytest.fixture
async def sarvam():
    """A local stand-in for Sarvam's voice service."""

    class Sarvam:
        behaviour = "works"
        configs: list[dict] = []

    fake = Sarvam()
    fake.configs = []

    async def handle(socket):
        async for raw in socket:
            message = json.loads(raw)
            if message["type"] == "config":
                fake.configs.append(message["data"])
            if message["type"] != "text" or fake.behaviour == "silent":
                continue
            if fake.behaviour == "refuses":
                reply = {"type": "error", "data": {"message": "unknown model"}}
            else:
                audio = base64.b64encode(bytes(4800)).decode()
                reply = {"type": "audio", "data": {"audio": audio}}
            await socket.send(json.dumps(reply))

    async with serve(handle, "127.0.0.1", 0) as server:
        fake.url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}/ws"
        yield fake


async def test_a_new_voice_is_used_when_it_works(sarvam):
    assert await pick_voice(SETTINGS, url=sarvam.url) == OTHER
    assert (sarvam.configs[0]["model"], sarvam.configs[0]["speaker"]) == (OTHER.model, OTHER.name)
    assert sarvam.configs[0]["pace"] == SPEAKING_PACE


async def test_a_refused_voice_falls_back(sarvam):
    sarvam.behaviour = "refuses"
    assert await pick_voice(SETTINGS, url=sarvam.url) == DEFAULT_VOICE


async def test_a_silent_voice_falls_back(sarvam):
    sarvam.behaviour = "silent"
    assert not await makes_sound(build_tts("fake", OTHER, url=sarvam.url), seconds=0.5)


async def test_an_unreachable_voice_falls_back():
    assert await pick_voice(SETTINGS, url="ws://127.0.0.1:1/ws") == DEFAULT_VOICE


async def test_the_default_voice_is_not_tested(sarvam):
    settings = Settings(sarvam_api_key="fake", passcode="fake-passcode")
    assert await pick_voice(settings, url=sarvam.url) == DEFAULT_VOICE
    assert sarvam.configs == []
