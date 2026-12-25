"""Settings read from the environment."""

import os
from dataclasses import dataclass, field
from pathlib import Path

STT_MODEL = "saaras:v4"
LLM_MODEL = "sarvam-105b"
DEFAULT_TTS_MODEL = "bulbul:v4-flash"
TRANSLATE_MODEL = "mayura:v1"

LLM_BASE_URL = "https://api.sarvam.ai/v2"
TRANSLATE_URL = "https://api.sarvam.ai/translate"
RELAY_URL = "https://rtc.live.cloudflare.com/v1/turn/keys/{key_id}/credentials/generate-ice-servers"
RELAY_SERVER_URL = "turns:turn.cloudflare.com:443?transport=tcp"

CALL_LIMIT_SECONDS = 180
GREETING_DELAY_SECONDS = 1
# A reply normally starts in about one second. After this long, something is broken.
REPLY_LIMIT_SECONDS = 8
# Time to say sorry before a broken call is closed.
GOODBYE_SECONDS = 8
# 1.0 is the normal speed. In test calls, 1.0 felt too fast and 0.88 too slow.
SPEAKING_PACE = 0.96
OPERATOR_LINK_MINUTES = 30
CALL_KEPT_HOURS = 24
MIN_PASSCODE_LENGTH = 8

# Limits for people without the passcode. The number of calls a day is set in the environment.
VISITOR_CALLS_PER_DAY = 3
PUBLIC_CALLS_AT_ONCE = 2
PUBLIC_BRIEFS_PER_DAY = 200
VISITOR_BRIEFS_PER_DAY = 30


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
    # 0 means that every call needs the passcode.
    public_calls_per_day: int = 0
    usage_file: Path | None = None
    turn_key_id: str = field(default="", repr=False)
    turn_key_secret: str = field(default="", repr=False)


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
    public_calls = os.getenv("PUBLIC_CALLS_PER_DAY", "").strip() or "0"
    if not (public_calls.isascii() and public_calls.isdigit()):
        raise RuntimeError("PUBLIC_CALLS_PER_DAY must be a whole number, such as 15.")
    usage_file = os.getenv("USAGE_FILE", "").strip()
    if int(public_calls) and not usage_file:
        # Without the file, a restart would give everyone a new set of calls.
        raise RuntimeError("Public calls need USAGE_FILE, a file that survives a restart.")
    turn_key_id = os.getenv("TURN_KEY_ID", "").strip()
    turn_key_secret = os.getenv("TURN_KEY_API_TOKEN", "").strip()
    if bool(turn_key_id) != bool(turn_key_secret):
        raise RuntimeError("Set both TURN_KEY_ID and TURN_KEY_API_TOKEN, or neither.")
    return Settings(
        sarvam_api_key=api_key,
        passcode=passcode,
        voice=voice,
        public_calls_per_day=int(public_calls),
        usage_file=Path(usage_file) if usage_file else None,
        turn_key_id=turn_key_id,
        turn_key_secret=turn_key_secret,
    )
