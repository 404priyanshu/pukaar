"""Settings read from the environment."""

import os
from dataclasses import dataclass, field

STT_MODEL = "saaras:v4"
LLM_MODEL = "sarvam-105b"
DEFAULT_TTS_MODEL = "bulbul:v4-flash"
TRANSLATE_MODEL = "mayura:v1"

LLM_BASE_URL = "https://api.sarvam.ai/v2"
TRANSLATE_URL = "https://api.sarvam.ai/translate"

CALL_LIMIT_SECONDS = 180
GREETING_DELAY_SECONDS = 1
# A reply normally starts in about one second. After this long, something is broken.
REPLY_LIMIT_SECONDS = 8
# Time to say sorry before a broken call is closed.
GOODBYE_SECONDS = 8
# 1.0 is the normal speed. In test calls, 1.0 felt too fast and 0.88 too slow.
SPEAKING_PACE = 0.96
OPERATOR_LINK_MINUTES = 30
MIN_PASSCODE_LENGTH = 8


@dataclass(frozen=True)
class Voice:
    model: str = field(repr=False)
    name: str = field(repr=False)


DEFAULT_VOICE = Voice(model=DEFAULT_TTS_MODEL, name="aparna_hi_customer")


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str = field(repr=False)
    passcode: str = field(repr=False)
    voice: Voice = DEFAULT_VOICE


def load_settings() -> Settings:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("SARVAM_API_KEY is empty. Add it to the .env file.")
    voice = Voice(
        model=os.getenv("SARVAM_TTS_MODEL", "").strip() or DEFAULT_VOICE.model,
        name=os.getenv("SARVAM_TTS_VOICE", "").strip() or DEFAULT_VOICE.name,
    )
    passcode = os.getenv("APP_PASSCODE", "").strip()
    if len(passcode) < MIN_PASSCODE_LENGTH:
        raise RuntimeError(f"APP_PASSCODE needs at least {MIN_PASSCODE_LENGTH} characters.")
    return Settings(sarvam_api_key=api_key, passcode=passcode, voice=voice)
