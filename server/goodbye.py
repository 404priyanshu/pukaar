"""Hang up once both sides are done, so that nobody waits on a silent line."""

import asyncio
from collections.abc import Awaitable, Callable

from pipecat.frames.frames import EndWorkerFrame, Frame, LLMContextFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from read_back import turns_in
from result import Turn, words_in
from spoken_numbers import simplify


def _words(text: str) -> set[str]:
    return {simplify(word) for word in text.split()}


THANKS = _words("धन्यवाद शुक्रिया थैंक्स थैंक्यू thanks")
BYE = _words("नमस्ते नमस्कार")
# All that people say at the end of a call. Any other word means that they want something.
CLOSING = THANKS | BYE | _words("ठीक है जी हाँ अच्छा ओके ok okay बाय bye चलिए आपका बहुत स्वागत थैंक यू")


def is_goodbye(text: str) -> bool:
    """True for "धन्यवाद। नमस्ते।". A greeting has no thanks, so it never ends a call."""
    last = simplify(text).rstrip(" ।.!").split()[-1:]
    return bool(last) and last[0] in BYE and bool(words_in(text) & THANKS)


def is_closing(turns: list[Turn]) -> bool:
    """The agent said goodbye, and the operator only answered with something like "ठीक है"."""
    if len(turns) < 2 or turns[-1].speaker != "operator":
        return False
    said_before = next((turn.text for turn in reversed(turns) if turn.speaker == "agent"), "")
    return is_goodbye(said_before) and not words_in(turns[-1].text) - CLOSING


class CallEnder(FrameProcessor):
    """Sits before the language model. It ends the call instead of asking for one more reply."""

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if (
            isinstance(frame, LLMContextFrame)
            and direction == FrameDirection.DOWNSTREAM
            and is_closing(turns_in(frame.context))
        ):
            frame = EndWorkerFrame()
        await self.push_frame(frame, direction)


class HangUpTimer:
    """After a goodbye, waits a moment in case the operator still has something to say."""

    def __init__(self, hang_up: Callable[[], Awaitable[None]], seconds: float):
        self._hang_up = hang_up
        self._seconds = seconds
        self._timer: asyncio.Task | None = None

    def start(self) -> None:
        self.stop()
        self._timer = asyncio.create_task(self._wait())

    def stop(self) -> None:
        if self._timer:
            self._timer.cancel()
            self._timer = None

    async def _wait(self) -> None:
        await asyncio.sleep(self._seconds)
        await self._hang_up()
