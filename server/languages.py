"""Languages a user can write in, and translation to and from the Hindi of the call."""

import asyncio
import re
from collections.abc import Awaitable, Callable

import httpx
from loguru import logger

from config import TRANSLATE_MODEL, TRANSLATE_URL, Settings
from result import NO_SUMMARY, ResultCard, Turn, safe_summary
from spoken_numbers import spoken_stream, to_ascii_digits

HINDI = "hi-IN"
ENGLISH = "en-IN"

# The languages that Mayura translates.
LANGUAGES = {
    HINDI: "Hindi",
    "bn-IN": "Bengali",
    ENGLISH: "English",
    "gu-IN": "Gujarati",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "od-IN": "Odia",
    "pa-IN": "Punjabi",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
}

LOOK_FOR_NEW_LINES_SECONDS = 0.2


def figures(text: str) -> list[str]:
    """All numbers written as figures, in any script, in a fixed order. "8:00" is 8."""
    return sorted(re.findall(r"[0-9]+", to_ascii_digits(text).replace(":00", "")))


def adds_a_number(original: str, translated: str) -> bool:
    """True if the translation has a number that is not in the original, as figures or words."""
    said = f"{' '.join(figures(original))} {spoken_stream(original).replace(' ', '')}"
    return any(number not in said for number in figures(translated))


# Translates a text from one language to another.
Translate = Callable[[str, str, str], Awaitable[str]]


class Mayura:
    """Sarvam's translation model. It is good at written text, so it does the result card."""

    def __init__(self, settings: Settings):
        self._client = httpx.AsyncClient(
            headers={"api-subscription-key": settings.sarvam_api_key}, timeout=10
        )

    async def translate(self, text: str, source: str, target: str) -> str:
        if source == target:
            return text
        response = await self._client.post(
            TRANSLATE_URL,
            json={
                "input": text,
                "source_language_code": source,
                "target_language_code": target,
                "model": TRANSLATE_MODEL,
            },
        )
        response.raise_for_status()
        return response.json()["translated_text"].strip()

    async def close(self) -> None:
        await self._client.aclose()


async def try_translate(translate: Translate, text: str, source: str, target: str) -> str | None:
    """Translate words that the page can also show without a translation."""
    try:
        translated = await translate(text, source, target)
    except Exception as error:
        # The error could contain words from the call, so only its type is logged.
        logger.warning(f"Could not translate a line: {type(error).__name__}")
        return None
    return None if adds_a_number(text, translated) else translated or None


async def _translate_turn(translate: Translate, turn: Turn, language: str) -> None:
    turn.translation = await try_translate(translate, turn.text, HINDI, language)


async def translate_live(translate: Translate, turns: list[Turn], language: str) -> None:
    """Translate each new line of a running call. Runs until it is cancelled."""
    seen = 0
    async with asyncio.TaskGroup() as group:
        while True:
            for turn in turns[seen:]:
                group.create_task(_translate_turn(translate, turn, language))
                seen += 1
            await asyncio.sleep(LOOK_FOR_NEW_LINES_SECONDS)


async def translate_missing(translate: Translate, turns: list[Turn], language: str) -> None:
    """Translate the lines that had no translation yet when the call ended."""
    missing = [turn for turn in turns if turn.translation is None]
    await asyncio.gather(*(_translate_turn(translate, turn, language) for turn in missing))


async def translate_result(
    translate_summary: Translate, translate_reason: Translate, result: ResultCard, language: str
) -> ResultCard:
    """Put the words of the card in the user's language. The number and date do not change."""
    summary_language = ENGLISH if result.summary == NO_SUMMARY else HINDI
    summary, *reasons = await asyncio.gather(
        try_translate(translate_summary, result.summary, summary_language, language),
        *(try_translate(translate_reason, reason, ENGLISH, language) for reason in result.reasons),
    )
    return result.model_copy(
        update={
            "summary": safe_summary(summary or "") or result.summary,
            "reasons": [new or old for new, old in zip(reasons, result.reasons, strict=True)],
        }
    )
