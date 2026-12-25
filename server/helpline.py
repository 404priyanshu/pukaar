"""A helpline operator played by a second Sarvam voice, so that anyone can watch a call.

Pukaar does not know that the operator is not a person. It hears the voice through speech to
text, as on a phone. The operator only follows a few rules and never sees Pukaar's instructions.
"""

import base64
import io
import random
import wave

import httpx

from brief import SAMPLE_BRIEF, STILL_THERE_LINE, CallBrief, spoken_digits
from config import DEFAULT_TTS_MODEL, OPERATOR_SAMPLE_RATE, OPERATOR_VOICE, TTS_URL, Settings
from goodbye import is_goodbye
from spoken_numbers import contains_number

# The same complaint as SAMPLE_BRIEF, for the page.
DEMO_BRIEF = CallBrief(
    caller_name="Amit Verma",
    address="Flat 12, Surya Apartment, Nehru Nagar",
    consumer_number=SAMPLE_BRIEF.consumer_number,
    problem="No power at home since 8 last night. The neighbours have power.",
)

ASK_PROBLEM = "जी, बिजली हेल्पलाइन। बताइए, क्या समस्या है?"
ASK_CONSUMER_NUMBER = "ठीक है। अपना कंज्यूमर नंबर बताइए।"
ASK_CONSUMER_NUMBER_AGAIN = "कंज्यूमर नंबर एक बार फिर बताइए।"
ASK_ADDRESS = "जी, मिल गया। अब पता बता दीजिए।"
YES = "जी, सही है।"
TIME = "चौबीस घंटे में ठीक हो जाएगा।"
BYE = "जी, नमस्ते।"
FIXED_LINES = (ASK_PROBLEM, ASK_CONSUMER_NUMBER, ASK_ADDRESS, YES, TIME, BYE)


def new_complaint_numbers() -> tuple[str, str]:
    """The number that the operator gives by mistake, and the right one."""
    while True:
        digits = random.sample("123456789", 4)
        wrong, right = "".join(digits), "".join([*digits[:2], digits[3], digits[2]])
        if not any(number in SAMPLE_BRIEF.consumer_number for number in (wrong, right)):
            return wrong, right


class Operator:
    def __init__(self, consumer_number: str, wrong: str, right: str):
        self._consumer_number = consumer_number
        self._number = wrong
        self._right = right
        self._step = "problem"
        self._last = ASK_PROBLEM

    @property
    def lines(self) -> list[str]:
        """What the operator will probably say, so that the voice can be made early."""
        return [*FIXED_LINES, self._give_number(), self._correct_number()]

    def answer(self, heard: str) -> str:
        if STILL_THERE_LINE not in heard:
            self._last = self._next(heard)
        return self._last

    def _next(self, heard: str) -> str:
        if is_goodbye(heard):
            return BYE
        if self._step == "problem":
            self._step = "consumer number"
            return ASK_PROBLEM
        if self._step == "consumer number":
            self._step = "address"
            return ASK_CONSUMER_NUMBER
        if self._step == "address":
            if not contains_number(heard, self._consumer_number):
                return ASK_CONSUMER_NUMBER_AGAIN
            self._step = "number"
            return ASK_ADDRESS
        if self._step == "number":
            self._step = "check"
            return self._give_number()
        if self._step == "check":
            if not contains_number(heard, self._number):
                return f"नहीं, शिकायत नंबर है {spoken_digits(self._number)}।"
            if self._number != self._right:
                line = self._correct_number()
                self._number = self._right
                return line
            self._step = "time"
            return YES
        return TIME

    def _give_number(self) -> str:
        return f"आपकी शिकायत दर्ज हो गई है। शिकायत नंबर है {spoken_digits(self._number)}।"

    def _correct_number(self) -> str:
        return f"माफ़ कीजिए, मैंने ग़लत पढ़ दिया। सही नंबर है {spoken_digits(self._right)}।"


class OperatorVoice:
    """Turns the operator's lines into sound. Lines that never change are made only once."""

    def __init__(self, settings: Settings, web: httpx.AsyncClient):
        self._key = settings.sarvam_api_key
        self._web = web
        self._made: dict[str, bytes] = {}

    async def say(self, line: str) -> bytes:
        if line in self._made:
            return self._made[line]
        response = await self._web.post(
            TTS_URL,
            headers={"api-subscription-key": self._key},
            json={
                "text": line,
                "language_code": "hi-IN",
                "model": DEFAULT_TTS_MODEL,
                "speaker": OPERATOR_VOICE,
                "speech_sample_rate": OPERATOR_SAMPLE_RATE,
            },
        )
        response.raise_for_status()
        sound = b"".join(_samples(audio) for audio in response.json()["audios"])
        if line in FIXED_LINES:
            self._made[line] = sound
        return sound


def _samples(audio: str) -> bytes:
    with wave.open(io.BytesIO(base64.b64decode(audio))) as file:
        if (file.getframerate(), file.getnchannels(), file.getsampwidth()) != (
            OPERATOR_SAMPLE_RATE,
            1,
            2,
        ):
            raise ValueError("Unexpected sound format")
        return file.readframes(file.getnframes())
