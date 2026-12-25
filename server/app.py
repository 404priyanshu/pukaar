"""The web API. Run it with: uv run uvicorn app:app --port 8000"""

import asyncio
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import unquote

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from loguru import logger
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pydantic import BaseModel, Field, model_validator

from bot import run_call
from brief import CallBrief
from calls import Call, finish_call, now_in_india
from config import load_settings
from language_model import BriefDraft, LanguageModel
from languages import HINDI, LANGUAGES, Mayura
from live_number import NumberCheck
from logs import set_up_logs
from result import ResultCard, Turn
from voice import pick_voice

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = load_settings()
    set_up_logs(app.state.settings)
    app.state.model = LanguageModel(app.state.settings)
    app.state.mayura = Mayura(app.state.settings)
    app.state.webrtc = SmallWebRTCRequestHandler()
    app.state.calls = {}
    app.state.running = set()
    yield
    await app.state.webrtc.close()
    for task in app.state.running:
        task.cancel()
    await app.state.mayura.close()


app = FastAPI(title="Pukaar", lifespan=lifespan)


async def check_passcode(request: Request, x_passcode: Annotated[str, Header()] = "") -> None:
    # The page encodes the passcode, because headers cannot carry every character.
    expected = request.app.state.settings.passcode
    if not secrets.compare_digest(unquote(x_passcode).encode(), expected.encode()):
        # Slows down guessing without locking the user out.
        await asyncio.sleep(1)
        raise HTTPException(401, "Wrong passcode")


def find_call(call_id: str, request: Request) -> Call:
    call = request.app.state.calls.get(call_id)
    if call is None:
        raise HTTPException(404, "Call not found")
    return call


FoundCall = Annotated[Call, Depends(find_call)]
Passcode = Depends(check_passcode)


class Complaint(BaseModel):
    text: str = Field(min_length=10, max_length=2000)


Language = Literal[*LANGUAGES]


class OtherLanguageBrief(BaseModel):
    brief: CallBrief
    language: Language


class HindiBrief(BaseModel):
    """What the agent will say, and the same words translated back for the user to check."""

    spoken: CallBrief
    check: BriefDraft


class CallRequest(BaseModel):
    brief: CallBrief
    language: Language = HINDI
    spoken: CallBrief | None = None

    @model_validator(mode="after")
    def spoken_brief_fits(self) -> Self:
        if (self.language == HINDI) != (self.spoken is None):
            raise ValueError("Send a Hindi brief for every language except Hindi")
        if self.spoken and self.spoken.consumer_number != self.brief.consumer_number:
            raise ValueError("The consumer number must be the same in both briefs")
        return self


class NewCall(BaseModel):
    id: str


class CallState(BaseModel):
    status: str
    link_expired: bool
    seconds: int
    language: str
    brief: CallBrief
    transcript: list[Turn]
    number_check: NumberCheck
    result: ResultCard | None


class OperatorState(BaseModel):
    status: str
    link_expired: bool
    cut_short: bool


class Offer(BaseModel):
    sdp: str = Field(max_length=100_000)


class Answer(BaseModel):
    sdp: str


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/briefs", dependencies=[Passcode])
async def create_brief(complaint: Complaint, request: Request) -> BriefDraft:
    try:
        return await request.app.state.model.read_complaint(complaint.text)
    except Exception as error:
        logger.exception("Could not read the complaint")
        raise HTTPException(502, "Could not read the complaint. Please try again.") from error


@app.post("/api/briefs/hindi", dependencies=[Passcode])
async def write_hindi_brief(other: OtherLanguageBrief, request: Request) -> HindiBrief:
    state = request.app.state
    try:
        spoken = await state.model.write_in_hindi(other.brief, other.language)
        # Translated back from the Hindi alone, so the user can see a mistake in it.
        name, address, problem = await asyncio.gather(
            *(
                state.model.translate(text, HINDI, other.language)
                for text in (spoken.caller_name, spoken.address, spoken.problem)
            )
        )
    except Exception as error:
        logger.error(f"Could not write the brief in Hindi: {type(error).__name__}")
        raise HTTPException(
            502, "Could not put this in Hindi. Please try again, or use simpler words."
        ) from error
    check = BriefDraft(
        caller_name=name,
        address=address,
        consumer_number=spoken.consumer_number,
        problem=problem,
    )
    return HindiBrief(spoken=spoken, check=check)


@app.post("/api/calls", dependencies=[Passcode])
async def create_call(new: CallRequest, request: Request) -> NewCall:
    call = Call(
        new.brief,
        voice=await pick_voice(request.app.state.settings),
        spoken=new.spoken,
        language=new.language,
    )
    request.app.state.calls[call.id] = call
    return NewCall(id=call.id)


@app.get("/api/calls/{call_id}", dependencies=[Passcode])
async def get_call(call: FoundCall) -> CallState:
    return CallState(
        status=call.status,
        link_expired=call.link_expired,
        seconds=call.seconds,
        language=call.language,
        brief=call.brief,
        transcript=call.transcript,
        number_check=call.number_check,
        result=call.result,
    )


# The operator has no passcode. The link itself is the key, and it works for one call.


@app.get("/api/calls/{call_id}/operator")
async def get_operator_state(call: FoundCall) -> OperatorState:
    return OperatorState(
        status=call.status, link_expired=call.link_expired, cut_short=call.cut_short
    )


@app.post("/api/calls/{call_id}/offer")
async def join_call(call: FoundCall, offer: Offer, request: Request) -> Answer:
    state = request.app.state
    if call.link_expired:
        raise HTTPException(410, "This link has expired")
    if call.status != "waiting":
        raise HTTPException(409, "This call has already been answered")
    call.status = "in_call"
    call.answered = now_in_india()

    async def start(connection: SmallWebRTCConnection) -> None:
        transport = SmallWebRTCTransport(
            connection, TransportParams(audio_in_enabled=True, audio_out_enabled=True)
        )
        task = asyncio.create_task(
            finish_call(
                call,
                lambda: run_call(
                    transport,
                    state.settings,
                    call.voice,
                    call.spoken or call.brief,
                    call.transcript,
                    call.mark_cut_short,
                ),
                state.model.read_call,
                state.model.translate,
                state.mayura.translate,
            )
        )
        state.running.add(task)
        task.add_done_callback(state.running.discard)

    try:
        answer = await state.webrtc.handle_web_request(
            SmallWebRTCRequest(sdp=offer.sdp, type="offer"), start
        )
    except Exception as error:
        call.status = "waiting"
        call.answered = None
        raise HTTPException(400, "Could not connect the call") from error
    return Answer(sdp=answer["sdp"])
