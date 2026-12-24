"""Calls and their results, kept in memory while the server runs."""

import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from loguru import logger

from brief import CallBrief
from config import DEFAULT_VOICE, OPERATOR_LINK_MINUTES, Voice
from result import Draft, ResultCard, Turn, build_result

INDIA = ZoneInfo("Asia/Kolkata")

Status = Literal["waiting", "in_call", "writing_result", "finished"]


def now_in_india() -> datetime:
    return datetime.now(INDIA)


@dataclass
class Call:
    brief: CallBrief
    voice: Voice = DEFAULT_VOICE
    id: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    created: datetime = field(default_factory=now_in_india)
    status: Status = "waiting"
    transcript: list[Turn] = field(default_factory=list)
    cut_short: bool = False
    result: ResultCard | None = None

    def mark_cut_short(self) -> None:
        self.cut_short = True

    @property
    def link_expired(self) -> bool:
        age = now_in_india() - self.created
        return self.status == "waiting" and age > timedelta(minutes=OPERATOR_LINK_MINUTES)


async def finish_call(
    call: Call,
    talk: Callable[[], Awaitable[None]],
    read_call: Callable[[list[Turn]], Awaitable[Draft]],
) -> None:
    """Hold the conversation, then always leave a result card behind."""
    try:
        await talk()
    except Exception:
        logger.exception("The call stopped with an error")
        call.mark_cut_short()

    call.status = "writing_result"
    draft = None
    if any(turn.speaker == "operator" for turn in call.transcript):
        try:
            draft = await read_call(call.transcript)
        except Exception:
            logger.exception("Could not read the call")
    call.result = build_result(call.transcript, draft, now_in_india(), call.cut_short)
    call.status = "finished"
