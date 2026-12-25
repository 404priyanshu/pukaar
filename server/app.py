"""The web API. Run it with: uv run uvicorn app:app --port 8000"""

import asyncio
import secrets
from collections.abc import Callable
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import unquote

import httpx
from dotenv import load_dotenv
from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse
from loguru import logger
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.smallwebrtc.connection import IceServer, SmallWebRTCConnection
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pydantic import BaseModel, Field, model_validator
from starlette.datastructures import State

from audience import Audience
from bot import run_call
from brief import SAMPLE_BRIEF, CallBrief
from calls import NOBODY_ANSWERED, Call, drop_old_calls, finish_call, now_in_india
from config import PhoneLine, load_settings
from helpline import DEMO_BRIEF, Operator, OperatorVoice, new_complaint_numbers
from language_model import BriefDraft, LanguageModel
from languages import ENGLISH, HINDI, LANGUAGES, Mayura
from limits import LimitReached, PublicLimits
from live_number import NumberCheck
from logs import set_up_logs
from phone import PhoneError, answer_xml, dial, open_audio
from relay import RelayServer, for_server, get_relay
from result import ResultCard, Turn
from stage import StageTransport, play_operator
from voice import pick_voice

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = load_settings()
    set_up_logs(app.state.settings)
    app.state.model = LanguageModel(app.state.settings)
    app.state.mayura = Mayura(app.state.settings)
    app.state.webrtc = SmallWebRTCRequestHandler()
    app.state.web = httpx.AsyncClient(timeout=10)
    app.state.limits = PublicLimits(
        app.state.settings.public_calls_per_day, app.state.settings.usage_file
    )
    app.state.operator_voice = OperatorVoice(app.state.settings, app.state.web)
    app.state.calls = {}
    app.state.running = set()
    yield
    await app.state.webrtc.close()
    for task in app.state.running:
        task.cancel()
    await app.state.mayura.close()
    await app.state.web.aclose()


app = FastAPI(title="Pukaar", lifespan=lifespan)


@app.exception_handler(LimitReached)
async def limit_reached(request: Request, error: LimitReached) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=429)


PasscodeHeader = Annotated[str, Header(alias="X-Passcode")]


async def check_passcode(request: Request, passcode: PasscodeHeader = "") -> None:
    # The page encodes the passcode, because headers cannot carry every character.
    expected = request.app.state.settings.passcode
    if not secrets.compare_digest(unquote(passcode).encode(), expected.encode()):
        # Slows down guessing without locking the user out.
        await asyncio.sleep(1)
        raise HTTPException(401, "Wrong passcode")


async def find_visitor(request: Request, passcode: PasscodeHeader = "") -> str | None:
    """Who is asking. None means the right passcode, which has no daily limits."""
    if not passcode and request.app.state.limits.is_open:
        # The host sets this header. A faked one gets past the limit for one visitor, but not
        # past the limit for everyone.
        return request.headers.get("x-real-ip") or "unknown"
    await check_passcode(request, passcode)
    return None


def find_call(call_id: str, request: Request) -> Call:
    drop_old_calls(request.app.state.calls)
    call = request.app.state.calls.get(call_id)
    if call is None:
        raise HTTPException(404, "Call not found")
    return call


FoundCall = Annotated[Call, Depends(find_call)]
Visitor = Annotated[str | None, Depends(find_visitor)]


async def find_own_call(
    call: FoundCall,
    request: Request,
    passcode: PasscodeHeader = "",
    key: Annotated[str, Header(alias="X-Call-Key")] = "",
) -> Call:
    if not secrets.compare_digest(key.encode(), call.key.encode()):
        await check_passcode(request, passcode)
    return call


OwnCall = Annotated[Call, Depends(find_own_call)]


class Access(BaseModel):
    is_public: bool
    calls_left: int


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
    key: str


class CallState(BaseModel):
    status: str
    link_expired: bool
    seconds: int
    language: str
    brief: CallBrief
    transcript: list[Turn]
    number_check: NumberCheck
    result: ResultCard | None
    # Who Pukaar may phone for this call. Empty when it has no phone line.
    contacts: list[str]
    contact: str | None
    phone_problem: str | None
    # An AI plays the operator, and the page can play the sound of the call.
    is_demo: bool


class OperatorState(BaseModel):
    status: str
    link_expired: bool
    cut_short: bool


class PhoneRequest(BaseModel):
    contact: str = Field(max_length=80)


class Offer(BaseModel):
    sdp: str = Field(max_length=100_000)


class Answer(BaseModel):
    sdp: str


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/access")
async def get_access(request: Request) -> Access:
    limits = request.app.state.limits
    return Access(
        is_public=limits.is_open, calls_left=limits.calls_left(request.app.state.calls.values())
    )


@app.post("/api/briefs")
async def create_brief(complaint: Complaint, visitor: Visitor, request: Request) -> BriefDraft:
    if visitor is not None:
        request.app.state.limits.count_brief(visitor)
    try:
        return await request.app.state.model.read_complaint(complaint.text)
    except Exception as error:
        logger.exception("Could not read the complaint")
        raise HTTPException(502, "Could not read the complaint. Please try again.") from error


@app.post("/api/briefs/hindi")
async def write_hindi_brief(
    other: OtherLanguageBrief, visitor: Visitor, request: Request
) -> HindiBrief:
    state = request.app.state
    if visitor is not None:
        state.limits.count_brief(visitor)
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


@app.post("/api/calls")
async def create_call(new: CallRequest, visitor: Visitor, request: Request) -> NewCall:
    state = request.app.state
    drop_old_calls(state.calls)
    call = Call(new.brief, spoken=new.spoken, language=new.language, visitor=visitor)
    if visitor is not None:
        state.limits.check_new_call(visitor, state.calls.values())
    # Holds the place in the limit while the voice is tested.
    state.calls[call.id] = call
    call.voice = await pick_voice(state.settings)
    return NewCall(id=call.id, key=call.key)


@app.post("/api/demo")
async def create_demo(visitor: Visitor, request: Request) -> NewCall:
    """A call that an AI operator answers. It starts when someone listens."""
    state = request.app.state
    drop_old_calls(state.calls)
    state.limits.count_demo(visitor, state.calls.values())
    call = Call(DEMO_BRIEF, spoken=SAMPLE_BRIEF, language=ENGLISH, visitor=visitor)
    call.audience = Audience()
    state.calls[call.id] = call
    return NewCall(id=call.id, key=call.key)


async def run_demo(state: State, call: Call) -> None:
    operator = Operator(call.brief.consumer_number, *new_complaint_numbers())
    voice = state.operator_voice
    stage = StageTransport(call.audience)
    # Made early, so that the operator answers without a wait.
    lines = {line: asyncio.create_task(voice.say(line)) for line in operator.lines}

    async def say(line: str) -> bytes:
        return await (lines.get(line) or voice.say(line))

    async def answer() -> None:
        try:
            await say(operator.lines[0])
            await stage.connect()
            await play_operator(stage, call.audience, operator, say, call.transcript)
        except Exception as error:
            logger.error(f"The AI operator stopped: {type(error).__name__}")
            call.mark_cut_short()
            await stage.disconnect()

    answering = asyncio.create_task(answer())

    def end() -> None:
        answering.cancel()
        for line in lines.values():
            line.cancel()
        call.audience.close()

    await talk(state, call, stage, end)


@app.websocket("/api/calls/{call_id}/listen")
async def listen(socket: WebSocket, call_id: str) -> None:
    """Sends the sound of a demo call. The first message must be the key of the call."""
    await socket.accept()
    state = socket.app.state
    call = state.calls.get(call_id)
    try:
        async with asyncio.timeout(10):
            key = await socket.receive_text()
    except Exception:
        return
    if not call or not call.audience or not secrets.compare_digest(key.encode(), call.key.encode()):
        await socket.close()
        return
    sounds = call.audience.join()
    if call.status == "waiting":
        call.status = "in_call"
        call.answered = now_in_india()
        task = asyncio.create_task(run_demo(state, call))
        state.running.add(task)
        task.add_done_callback(state.running.discard)
    try:
        while (sound := await sounds.get()) is not None:
            await socket.send_bytes(sound)
        await socket.close()
    except (RuntimeError, WebSocketDisconnect):
        pass
    finally:
        call.audience.leave(sounds)


@app.get("/api/calls/{call_id}")
async def get_call(call: OwnCall, request: Request) -> CallState:
    call.check_ringing()
    return CallState(
        status=call.status,
        link_expired=call.link_expired,
        seconds=call.seconds,
        language=call.language,
        brief=call.brief,
        transcript=call.transcript,
        number_check=call.number_check,
        result=call.result,
        contacts=list(phone_contacts(call, request)),
        contact=call.contact,
        phone_problem=call.phone_problem,
        is_demo=call.audience is not None,
    )


def phone_contacts(call: Call, request: Request) -> dict[str, str]:
    """Nobody without the passcode can make Pukaar call a real phone."""
    line = request.app.state.settings.phone
    return line.contacts if line and call.visitor is None and call.audience is None else {}


def phone_path(call: Call) -> str:
    return f"/api/phone/{call.id}/{call.phone_key}"


@app.post("/api/calls/{call_id}/phone")
async def call_phone(call: OwnCall, wanted: PhoneRequest, request: Request) -> None:
    state = request.app.state
    number = phone_contacts(call, request).get(wanted.contact)
    if number is None:
        raise HTTPException(403, "Pukaar is not allowed to call this contact")
    check_can_join(call, request)
    state.limits.check_phone_call(state.calls.values())
    call.start_ringing(wanted.contact)
    try:
        await dial(state.settings.phone, state.web, number, phone_path(call))
    except PhoneError as error:
        call.stop_ringing(str(error))
        raise HTTPException(502, str(error)) from error
    state.limits.count_phone_call()


# Only the phone service knows these addresses. The key in them is new for each call.


def find_phone_call(call_id: str, key: str, app: FastAPI) -> tuple[Call, PhoneLine]:
    call = app.state.calls.get(call_id)
    line = app.state.settings.phone
    if not call or not line or not secrets.compare_digest(key.encode(), call.phone_key.encode()):
        raise HTTPException(404, "Call not found")
    return call, line


@app.post("/api/phone/{call_id}/{key}/answer")
async def phone_answered(call_id: str, key: str, request: Request) -> Response:
    call, line = find_phone_call(call_id, key, request.app)
    if call.status != "ringing":
        return Response("<Response><Hangup/></Response>", media_type="application/xml")
    return Response(answer_xml(line, phone_path(call)), media_type="application/xml")


@app.post("/api/phone/{call_id}/{key}/hangup")
async def phone_ended(call_id: str, key: str, request: Request) -> None:
    call, _ = find_phone_call(call_id, key, request.app)
    call.stop_ringing(NOBODY_ANSWERED)


@app.websocket("/api/phone/{call_id}/{key}/audio")
async def phone_audio(socket: WebSocket, call_id: str, key: str) -> None:
    try:
        call, line = find_phone_call(call_id, key, socket.app)
    except HTTPException:
        await socket.close()
        return
    if call.status != "ringing":
        await socket.close()
        return
    # Taken before the first wait, so that a second connection cannot join the same call.
    call.status = "in_call"
    call.answered = now_in_india()
    state = socket.app.state
    try:
        await socket.accept()
        async with asyncio.timeout(10):
            transport = await open_audio(socket, line, state.web)
    except Exception as error:
        logger.error(f"Could not open the audio of a phone call: {type(error).__name__}")
        call.status = "ringing"
        call.answered = None
        call.stop_ringing("The phone was answered, but the sound did not connect.")
        with suppress(Exception):
            await socket.close()
        return
    await talk(state, call, transport)


# The operator has no passcode. The link itself is the key, and it works for one call.


@app.get("/api/calls/{call_id}/operator")
async def get_operator_state(call: FoundCall) -> OperatorState:
    return OperatorState(
        status=call.status, link_expired=call.link_expired, cut_short=call.cut_short
    )


def check_can_join(call: Call, request: Request) -> None:
    if call.audience is not None:
        raise HTTPException(409, "An AI answers this call")
    if call.link_expired:
        raise HTTPException(410, "This link has expired")
    if call.status != "waiting":
        raise HTTPException(409, "This call has already been answered")
    if call.visitor is not None:
        request.app.state.limits.check_line_is_free(request.app.state.calls.values())


async def talk(
    state: State, call: Call, transport: BaseTransport, on_end: Callable[[], None] | None = None
) -> None:
    async def hold() -> None:
        try:
            await run_call(
                transport,
                state.settings,
                call.voice,
                call.spoken or call.brief,
                call.transcript,
                call.mark_cut_short,
            )
        finally:
            if on_end:
                on_end()

    await finish_call(
        call,
        hold,
        state.model.read_call,
        state.model.translate,
        state.mayura.translate,
    )


@app.get("/api/calls/{call_id}/relay", response_model_exclude_none=True)
async def get_call_relay(call: FoundCall, request: Request) -> list[RelayServer]:
    state = request.app.state
    check_can_join(call, request)
    if call.relay is None:
        try:
            call.relay = await get_relay(state.settings, state.web)
        except Exception as error:
            # The error text could hold the key's address, so only its type is logged.
            logger.error(f"Could not get the audio relay: {type(error).__name__}")
            raise HTTPException(502, "Could not connect the call. Please try again.") from error
    return call.relay


@app.post("/api/calls/{call_id}/offer")
async def join_call(call: FoundCall, offer: Offer, request: Request) -> Answer:
    state = request.app.state
    check_can_join(call, request)
    call.status = "in_call"
    call.answered = now_in_india()
    state.webrtc.update_ice_servers(
        [IceServer(**server.model_dump()) for server in for_server(call.relay or [])]
    )

    async def start(connection: SmallWebRTCConnection) -> None:
        transport = SmallWebRTCTransport(
            connection, TransportParams(audio_in_enabled=True, audio_out_enabled=True)
        )
        task = asyncio.create_task(talk(state, call, transport))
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
    state.limits.count_call(call)
    return Answer(sdp=answer["sdp"])
