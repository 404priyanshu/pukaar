"""A phone line inside the server. Pukaar and the operator talk on it, and people can listen."""

import asyncio
import time
from collections.abc import Awaitable, Callable

from loguru import logger
from pipecat.frames.frames import (
    Frame,
    InputAudioRawFrame,
    OutputAudioRawFrame,
    StartFrame,
)
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams

from audience import AGENT, OPERATOR, Audience
from config import AGENT_SAMPLE_RATE, OPERATOR_SAMPLE_RATE
from helpline import Operator
from result import Turn

TICK = 0.02
TICK_BYTES = int(OPERATOR_SAMPLE_RATE * TICK) * 2
SILENCE = bytes(TICK_BYTES)
# People leave a short gap before they answer.
ANSWER_AFTER_SECONDS = 0.45
# A reload of the page takes a moment. After this long, nobody is listening any more.
NOBODY_LISTENS_SECONDS = 6


class _Ears(BaseInputTransport):
    def __init__(self, params: TransportParams):
        super().__init__(params)
        self.ready = asyncio.Event()

    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)
        self.ready.set()


class _Mouth(BaseOutputTransport):
    def __init__(self, params: TransportParams, audience: Audience):
        super().__init__(params)
        self._audience = audience
        self._free_at = 0.0

    @property
    def quiet_for(self) -> float:
        return time.monotonic() - self._free_at

    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)

    async def write_frame(self, frame: Frame) -> bool:
        if isinstance(frame, OutputAudioRawFrame):
            self._audience.hear(AGENT, frame.audio)
            # A real line plays sound at normal speed, so this one does too.
            seconds = len(frame.audio) / 2 / frame.sample_rate
            self._free_at = max(self._free_at, time.monotonic()) + seconds
            await asyncio.sleep(max(0, self._free_at - time.monotonic()))
        return True


class StageTransport(BaseTransport):
    def __init__(self, audience: Audience):
        super().__init__()
        params = TransportParams(
            audio_in_enabled=True,
            audio_in_sample_rate=OPERATOR_SAMPLE_RATE,
            audio_out_enabled=True,
            audio_out_sample_rate=AGENT_SAMPLE_RATE,
        )
        self._ears, self.mouth = _Ears(params), _Mouth(params, audience)
        self._register_event_handler("on_client_connected")
        self._register_event_handler("on_client_disconnected")

    def input(self) -> BaseInputTransport:
        return self._ears

    def output(self) -> BaseOutputTransport:
        return self.mouth

    async def connect(self) -> None:
        # Pukaar must be listening before anyone speaks.
        await self._ears.ready.wait()
        await self._call_event_handler("on_client_connected", None)

    async def disconnect(self) -> None:
        await self._call_event_handler("on_client_disconnected", None)

    async def hear(self, sound: bytes) -> None:
        await self._ears.push_audio_frame(
            InputAudioRawFrame(audio=sound, sample_rate=OPERATOR_SAMPLE_RATE, num_channels=1)
        )


async def play_operator(
    stage: StageTransport,
    audience: Audience,
    operator: Operator,
    say: Callable[[str], Awaitable[bytes]],
    transcript: list[Turn],
) -> None:
    """Answer Pukaar until the call ends. Runs until it is cancelled."""
    answered = 0
    speaking = b""
    getting_ready: asyncio.Task[bytes] | None = None
    next_tick = time.monotonic()
    try:
        while True:
            said = [turn.text for turn in transcript if turn.speaker == "agent"]
            if getting_ready is None and not speaking and len(said) > answered:
                if stage.mouth.quiet_for > ANSWER_AFTER_SECONDS:
                    line = operator.answer(" ".join(said[answered:]))
                    answered = len(said)
                    getting_ready = asyncio.create_task(say(line))
            if getting_ready and getting_ready.done():
                speaking = getting_ready.result()
                getting_ready = None
            sound, speaking = speaking[:TICK_BYTES], speaking[TICK_BYTES:]
            if sound:
                audience.hear(OPERATOR, sound)
            # A phone line is never empty. Speech to text needs the silence to notice a pause.
            await stage.hear(sound.ljust(TICK_BYTES, b"\x00") if sound else SILENCE)
            alone = audience.empty_since
            if alone and time.monotonic() - alone > NOBODY_LISTENS_SECONDS:
                logger.info("Nobody is listening any more. Ending the call.")
                await stage.disconnect()
                return
            next_tick = max(next_tick + TICK, time.monotonic() - 5 * TICK)
            await asyncio.sleep(max(0, next_tick - time.monotonic()))
    finally:
        if getting_ready:
            getting_ready.cancel()
