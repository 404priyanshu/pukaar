"""The web API. Run it with: uv run uvicorn app:app --port 8000"""

import asyncio
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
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
from pydantic import BaseModel, Field

from bot import run_call
from brief import CallBrief
from calls import Call, finish_call, now_in_india
from config import load_settings
from language_model import BriefDraft, LanguageModel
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
    app.state.webrtc = SmallWebRTCRequestHandler()
    app.state.calls = {}
    app.state.running = set()
    yield
    await app.state.webrtc.close()
    for task in app.state.running:
        task.cancel()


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


class NewCall(BaseModel):
    id: str


class CallState(BaseModel):
    status: str
    link_expired: bool
    seconds: int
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


@app.post("/api/calls", dependencies=[Passcode])
async def create_call(brief: CallBrief, request: Request) -> NewCall:
    call = Call(brief, voice=await pick_voice(request.app.state.settings))
    request.app.state.calls[call.id] = call
    return NewCall(id=call.id)


@app.get("/api/calls/{call_id}", dependencies=[Passcode])
async def get_call(call: FoundCall) -> CallState:
    return CallState(
        status=call.status,
        link_expired=call.link_expired,
        seconds=call.seconds,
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
                    call.brief,
                    call.transcript,
                    call.mark_cut_short,
                ),
                state.model.read_call,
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
