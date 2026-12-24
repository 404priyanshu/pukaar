"""Settings read from the environment."""

import os
from dataclasses import dataclass

STT_MODEL = "saaras:v4"
LLM_MODEL = "sarvam-105b"
DEFAULT_TTS_MODEL = "bulbul:v4-flash"
TTS_VOICE = "aparna_hi_customer"

LLM_BASE_URL = "https://api.sarvam.ai/v2"

CALL_LIMIT_SECONDS = 180
OPERATOR_LINK_MINUTES = 30
MIN_PASSCODE_LENGTH = 8


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str
    tts_model: str
    passcode: str


def load_settings() -> Settings:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("SARVAM_API_KEY is empty. Add it to the .env file.")
    tts_model = os.getenv("SARVAM_TTS_MODEL", "").strip() or DEFAULT_TTS_MODEL
    passcode = os.getenv("APP_PASSCODE", "").strip()
    if len(passcode) < MIN_PASSCODE_LENGTH:
        raise RuntimeError(f"APP_PASSCODE needs at least {MIN_PASSCODE_LENGTH} characters.")
    return Settings(sarvam_api_key=api_key, tts_model=tts_model, passcode=passcode)
