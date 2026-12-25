"""Calls and their results, kept in memory while the server runs."""

import asyncio
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from loguru import logger

from brief import CallBrief
from config import DEFAULT_VOICE, OPERATOR_LINK_MINUTES, Voice
from languages import (
    HINDI,
    Translate,
    translate_live,
    translate_missing,
    translate_result,
)
from live_number import NumberCheck, follow_number
from result import Draft, ResultCard, Turn, build_result

INDIA = ZoneInfo("Asia/Kolkata")

Status = Literal["waiting", "in_call", "writing_result", "finished"]


def now_in_india() -> datetime:
    return datetime.now(INDIA)


@dataclass
class Call:
    brief: CallBrief
    voice: Voice = DEFAULT_VOICE
    # The same brief in Hindi, for the agent. Only set if the user wrote in another language.
    spoken: CallBrief | None = None
    language: str = HINDI
    id: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    created: datetime = field(default_factory=now_in_india)
    status: Status = "waiting"
    answered: datetime | None = None
    ended: datetime | None = None
    transcript: list[Turn] = field(default_factory=list)
    cut_short: bool = False
    result: ResultCard | None = None

    def mark_cut_short(self) -> None:
        self.cut_short = True

    @property
    def seconds(self) -> int:
        if self.answered is None:
            return 0
        return int(((self.ended or now_in_india()) - self.answered).total_seconds())

    @property
    def number_check(self) -> NumberCheck:
        check = follow_number(self.transcript, self.brief.consumer_number)
        if self.result is None:
            return check
        # After the call, the result decides. A number that failed is not shown.
        number = self.result.complaint_number
        if number:
            return NumberCheck(number=number, said=True, read_back=True, confirmed=True)
        return check.model_copy(update={"number": None, "confirmed": False})

    @property
    def link_expired(self) -> bool:
        age = now_in_india() - self.created
        return self.status == "waiting" and age > timedelta(minutes=OPERATOR_LINK_MINUTES)


async def finish_call(
    call: Call,
    talk: Callable[[], Awaitable[None]],
    read_call: Callable[[list[Turn]], Awaitable[Draft]],
    translate_speech: Translate,
    translate_text: Translate,
) -> None:
    """Hold the conversation, then always leave a result card behind."""
    live = None
    if call.language != HINDI:
        live = asyncio.create_task(translate_live(translate_speech, call.transcript, call.language))
    try:
        await talk()
    except Exception:
        logger.exception("The call stopped with an error")
        call.mark_cut_short()
    finally:
        if live:
            live.cancel()

    call.ended = now_in_india()
    call.status = "writing_result"
    draft = None
    if any(turn.speaker == "operator" for turn in call.transcript):
        try:
            draft = await read_call(call.transcript)
        except Exception:
            logger.exception("Could not read the call")
    if call.language != HINDI:
        await translate_missing(translate_speech, call.transcript, call.language)
    result = build_result(call.transcript, draft, now_in_india(), call.cut_short)
    if call.language != HINDI:
        result = await translate_result(translate_text, result, call.language)
    call.result = result
    call.status = "finished"
