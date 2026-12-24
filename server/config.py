"""Settings read from the environment."""

import os
from dataclasses import dataclass

STT_MODEL = "saaras:v4"
LLM_MODEL = "sarvam-105b"
DEFAULT_TTS_MODEL = "bulbul:v4-flash"
TTS_VOICE = "aparna_hi_customer"

CALL_LIMIT_SECONDS = 180


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str
    tts_model: str


def load_settings() -> Settings:
    api_key = os.getenv("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("SARVAM_API_KEY is empty. Add it to the .env file.")
    tts_model = os.getenv("SARVAM_TTS_MODEL", "").strip() or DEFAULT_TTS_MODEL
    return Settings(sarvam_api_key=api_key, tts_model=tts_model)
