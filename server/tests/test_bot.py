"""Runs the real pipeline against local stand-ins for Sarvam."""

import asyncio
import base64
import json

import pytest
from pipecat.frames.frames import (
    Frame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    ProposedUserStartedSpeakingFrame,
    ProposedUserStoppedSpeakingFrame,
    StartFrame,
    TranscriptionFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.sarvam.llm import SarvamLLMService
from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.workers.runner import WorkerRunner
from websockets.asyncio.server import serve

import bot
from brief import SAMPLE_BRIEF
from config import DEFAULT_VOICE, Settings
from voice import build_tts

SETTINGS = Settings(sarvam_api_key="fake", passcode="fake-passcode")
NOWHERE = "127.0.0.1:1"


class FakeOutput(BaseOutputTransport):
    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)

    async def write_frame(self, frame) -> bool:
        return True


class FakeTransport(BaseTransport):
    def __init__(self):
        super().__init__()
        params = TransportParams(audio_in_enabled=True, audio_out_enabled=True)
        self._in, self._out = BaseInputTransport(params), FakeOutput(params)
        self._register_event_handler("on_client_connected")
        self._register_event_handler("on_client_disconnected")

    def input(self):
        return self._in

    def output(self):
        return self._out

    async def connect(self):
        await self._call_event_handler("on_client_connected", None)


class FakeEars(FrameProcessor):
    """Speech to text that hears whatever the test says."""

    Settings = SarvamRealtimeSTTService.Settings

    def __init__(self, **options):
        super().__init__()

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        await self.push_frame(frame, direction)

    async def hear(self, text: str):
        await self.broadcast_frame(ProposedUserStartedSpeakingFrame)
        await self.push_frame(TranscriptionFrame(text, "operator", "now"))
        await self.broadcast_frame(ProposedUserStoppedSpeakingFrame)


@pytest.fixture
async def call(monkeypatch):
    """A call with a working voice. Each test breaks one part of it."""

    class FakeCall:
        voice_works = True
        problems = 0
        lines: list[str] = []
        transcript: list = []

        def on_problem(self):
            self.problems += 1

        async def start(self):
            transport = FakeTransport()
            self.worker = bot.build_worker(
                transport, SETTINGS, DEFAULT_VOICE, SAMPLE_BRIEF, self.transcript, self.on_problem
            )
            self.runner = WorkerRunner(handle_sigint=False)
            await self.runner.add_workers(self.worker)
            self.running = asyncio.create_task(self.runner.run())
            await asyncio.sleep(0.2)
            await transport.connect()

        async def ends(self, seconds: float = 6):
            await asyncio.wait_for(asyncio.shield(self.running), seconds)

    fake = FakeCall()
    fake.lines, fake.transcript = [], []

    async def speak(socket):
        async for raw in socket:
            message = json.loads(raw)
            if message["type"] == "text":
                fake.lines.append(message["data"]["text"])
                if fake.voice_works:
                    audio = base64.b64encode(bytes(9600)).decode()
                    await socket.send(json.dumps({"type": "audio", "data": {"audio": audio}}))
                    final = {"type": "event", "data": {"event_type": "final"}}
                    await socket.send(json.dumps(final))

    async with serve(speak, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        url = f"ws://127.0.0.1:{port}/ws"
        monkeypatch.setattr(bot, "build_tts", lambda key, voice: build_tts(key, voice, url=url))
        monkeypatch.setattr(bot, "SarvamRealtimeSTTService", FakeEars)
        monkeypatch.setattr(bot, "GREETING_DELAY_SECONDS", 0)
        monkeypatch.setattr(bot, "REPLY_LIMIT_SECONDS", 0.6)
        monkeypatch.setattr(bot, "GOODBYE_SECONDS", 1.5)
        yield fake
        await fake.runner.cancel()
        await fake.running


def use_language_model(monkeypatch, address: str):
    class LocalModel(SarvamLLMService):
        def __init__(self, **options):
            super().__init__(base_url=f"http://{address}/v2", **options)

    monkeypatch.setattr(bot, "SarvamLLMService", LocalModel)


def use_replies(monkeypatch, *replies: str):
    """A language model that says these lines, one after the other."""
    left = list(replies)

    class Brain(FrameProcessor):
        Settings = SarvamLLMService.Settings

        def __init__(self, **options):
            super().__init__()

        async def process_frame(self, frame: Frame, direction: FrameDirection):
            await super().process_frame(frame, direction)
            if isinstance(frame, LLMContextFrame):
                await self.push_frame(LLMFullResponseStartFrame())
                await self.push_frame(LLMTextFrame(left.pop(0)))
                await self.push_frame(LLMFullResponseEndFrame())
            else:
                await self.push_frame(frame, direction)

    monkeypatch.setattr(bot, "SarvamLLMService", Brain)
    return left


def ears(call) -> FakeEars:
    def find(processor):
        if isinstance(processor, FakeEars):
            return processor
        return next(filter(None, map(find, processor.processors)), None)

    return find(call.worker._pipeline)


async def test_a_quiet_operator_does_not_end_the_call(call):
    await call.start()
    await asyncio.sleep(1.5)
    assert call.problems == 0
    assert not call.running.done()


async def test_a_silent_voice_ends_the_call(call):
    call.voice_works = False
    await call.start()
    await call.ends()
    assert call.problems == 1


async def test_a_stuck_language_model_ends_the_call(call, monkeypatch):
    async def never_answer(reader, writer):
        await asyncio.sleep(30)

    server = await asyncio.start_server(never_answer, "127.0.0.1", 0)
    host, port = server.sockets[0].getsockname()
    use_language_model(monkeypatch, f"{host}:{port}")
    await call.start()
    await asyncio.sleep(0.6)
    await ears(call).hear("जी, बताइए।")
    await call.ends()
    server.close()
    assert call.problems == 1
    assert "तकनीकी समस्या" in " ".join(call.lines)
    assert [turn.text for turn in call.transcript if turn.speaker == "operator"] == ["जी, बताइए।"]


async def test_code_reads_the_complaint_number_back(call, monkeypatch):
    # The language model cannot be reached, so this line can only come from code.
    use_language_model(monkeypatch, NOWHERE)
    await call.start()
    await asyncio.sleep(0.4)
    await ears(call).hear("आपका शिकायत नंबर है 4572, 24 घंटे में ठीक हो जाएगा।")
    await asyncio.sleep(0.9)
    assert "चार, पाँच, सात, दो" in " ".join(call.lines)
    assert call.problems == 0


GOODBYE = "ठीक है, बहुत धन्यवाद। नमस्ते।"


async def test_the_call_ends_after_the_goodbye(call, monkeypatch):
    use_replies(monkeypatch, GOODBYE)
    monkeypatch.setattr(bot, "HANG_UP_SECONDS", 0.3)
    await call.start()
    await asyncio.sleep(0.5)
    assert not call.running.done(), "The greeting must not end the call"
    await ears(call).hear("जी, सही है।")
    await call.ends(4)
    assert call.problems == 0
    assert call.transcript[-1].text == GOODBYE
    assert GOODBYE.split("। ")[0] in " ".join(call.lines)


async def test_a_last_question_keeps_the_call_open(call, monkeypatch):
    left = use_replies(monkeypatch, GOODBYE, "पता है फ्लैट बारह।")
    monkeypatch.setattr(bot, "HANG_UP_SECONDS", 1)
    await call.start()
    await asyncio.sleep(0.4)
    await ears(call).hear("जी, सही है।")
    await asyncio.sleep(0.8)
    await ears(call).hear("रुकिए, पता क्या है?")
    await asyncio.sleep(1.4)
    assert left == []
    assert not call.running.done()
    assert call.problems == 0


async def test_an_answer_to_the_goodbye_ends_the_call_at_once(call, monkeypatch):
    left = use_replies(monkeypatch, GOODBYE, "This must not be said.")
    monkeypatch.setattr(bot, "HANG_UP_SECONDS", 30)
    await call.start()
    await asyncio.sleep(0.4)
    await ears(call).hear("जी, सही है।")
    await asyncio.sleep(0.8)
    await ears(call).hear("ठीक है, धन्यवाद।")
    await call.ends(4)
    assert len(left) == 1
    assert call.problems == 0


async def test_lost_speech_to_text_ends_the_call(call, monkeypatch):
    class LostEars(SarvamRealtimeSTTService):
        def __init__(self, **options):
            super().__init__(base_url=f"ws://{NOWHERE}/ws", **options)

    monkeypatch.setattr(bot, "SarvamRealtimeSTTService", LostEars)
    await call.start()
    await call.ends(20)
    assert call.problems == 1
