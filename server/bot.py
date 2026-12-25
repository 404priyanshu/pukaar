"""Hindi voice agent that plays the caller."""

import asyncio
from collections.abc import Callable

from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    EndFrame,
    InterruptionFrame,
    TTSSpeakFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.services.sarvam.llm import SarvamLLMService
from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
from pipecat.transports.base_transport import BaseTransport
from pipecat.turns.user_start import ExternalUserTurnStartStrategy
from pipecat.turns.user_stop import ExternalUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from brief import CallBrief, opening_line, system_prompt
from config import (
    CALL_LIMIT_SECONDS,
    GOODBYE_SECONDS,
    GREETING_DELAY_SECONDS,
    HANG_UP_SECONDS,
    LLM_MODEL,
    REPLY_LIMIT_SECONDS,
    STT_MODEL,
    Settings,
    Voice,
)
from goodbye import CallEnder, HangUpTimer, is_goodbye
from guard import CallGuard
from read_back import FixedLines
from result import Turn
from time_limit import run_with_limit
from voice import build_tts

STILL_THERE_LINE = "हैलो, क्या आपको मेरी आवाज़ आ रही है?"
PROBLEM_LINE = "माफ़ कीजिए, तकनीकी समस्या की वजह से मुझे कॉल ख़त्म करनी होगी। नमस्ते।"


def build_worker(
    transport: BaseTransport,
    settings: Settings,
    voice: Voice,
    brief: CallBrief,
    transcript: list[Turn],
    on_problem: Callable[[], None],
) -> PipelineWorker:
    stt = SarvamRealtimeSTTService(
        api_key=settings.sarvam_api_key,
        sample_rate=16000,
        settings=SarvamRealtimeSTTService.Settings(
            model=STT_MODEL,
            language="hi-IN",
            mode="transcribe",
            stream_type="fast",
        ),
    )
    llm = SarvamLLMService(
        api_key=settings.sarvam_api_key,
        settings=SarvamLLMService.Settings(
            model=LLM_MODEL,
            # Reasoning adds seconds of silence before each reply.
            reasoning_effort="none",
            temperature=0.3,
            max_tokens=300,
            system_instruction=system_prompt(brief),
        ),
    )
    tts = build_tts(settings.sarvam_api_key, voice)

    # Sarvam detects when the operator starts and stops speaking.
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        LLMContext(),
        user_params=LLMUserAggregatorParams(
            user_turn_strategies=UserTurnStrategies(
                start=[ExternalUserTurnStartStrategy()],
                stop=[ExternalUserTurnStopStrategy(timeout=0.2, wait_for_transcript=True)],
            ),
            user_idle_timeout=12.0,
            user_turn_stop_timeout=3.0,
        ),
    )

    worker = PipelineWorker(
        Pipeline(
            [
                transport.input(),
                stt,
                user_aggregator,
                CallEnder(),
                FixedLines(brief.consumer_number),
                llm,
                tts,
                transport.output(),
                assistant_aggregator,
            ]
        ),
        params=PipelineParams(audio_in_sample_rate=16000, enable_metrics=True),
    )

    async def end_broken_call():
        logger.error("The agent stopped working. Ending the call.")
        on_problem()
        # The interruption drops a reply that is stuck.
        await worker.queue_frames([InterruptionFrame(), TTSSpeakFrame(PROBLEM_LINE), EndFrame()])
        await asyncio.sleep(GOODBYE_SECONDS)
        await worker.cancel()

    guard = CallGuard(end_broken_call, REPLY_LIMIT_SECONDS)

    async def hang_up():
        logger.info("Both sides are done. Hanging up.")
        # Waits its turn behind the words that are still being spoken.
        await worker.queue_frames([EndFrame()])

    hang_up_timer = HangUpTimer(hang_up, HANG_UP_SECONDS)
    worker.add_reached_upstream_filter((BotStartedSpeakingFrame,))

    @worker.event_handler("on_frame_reached_upstream")
    async def on_frame_reached_upstream(worker, frame):
        guard.relax()

    @worker.event_handler("on_pipeline_error")
    async def on_pipeline_error(worker, frame):
        if frame.processor and not frame.processor.is_usable:
            guard.fail()

    @worker.event_handler("on_pipeline_finished")
    async def on_pipeline_finished(worker, frame):
        guard.close()
        hang_up_timer.stop()

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Operator connected")
        # Give the operator a moment to be ready.
        await asyncio.sleep(GREETING_DELAY_SECONDS)
        guard.expect_voice()
        await worker.queue_frames([TTSSpeakFrame(opening_line(brief))])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Operator disconnected")
        await worker.cancel()

    @user_aggregator.event_handler("on_user_turn_idle")
    async def on_user_turn_idle(aggregator):
        guard.expect_voice()
        await worker.queue_frames([TTSSpeakFrame(STILL_THERE_LINE)])

    @user_aggregator.event_handler("on_user_turn_started")
    async def on_user_turn_started(aggregator, strategy):
        guard.relax()
        hang_up_timer.stop()

    @user_aggregator.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(aggregator, strategy, message):
        if message.content:
            guard.expect_voice()
            transcript.append(Turn(speaker="operator", text=message.content))

    @assistant_aggregator.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(aggregator, message):
        if message.content:
            transcript.append(Turn(speaker="agent", text=message.content))
            if is_goodbye(message.content):
                hang_up_timer.start()

    return worker


async def run_call(
    transport: BaseTransport,
    settings: Settings,
    voice: Voice,
    brief: CallBrief,
    transcript: list[Turn],
    on_problem: Callable[[], None],
) -> None:
    """Run one call to its end. Turns are added to the transcript as they happen."""
    runner = WorkerRunner(handle_sigint=False)
    worker = build_worker(transport, settings, voice, brief, transcript, on_problem)
    await runner.add_workers(worker)
    if await run_with_limit(runner.run, runner.cancel, CALL_LIMIT_SECONDS):
        logger.info("Call ended at the time limit")
