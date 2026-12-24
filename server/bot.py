"""Hindi voice agent that plays the caller. Talk to it from the browser."""

from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from pipecat.frames.frames import TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker, ProcessorUnusablePolicy
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.run import app
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.sarvam.llm import SarvamLLMService
from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.turns.user_start import ExternalUserTurnStartStrategy
from pipecat.turns.user_stop import ExternalUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from brief import SAMPLE_BRIEF, CallBrief, opening_line, system_prompt
from config import CALL_LIMIT_SECONDS, LLM_MODEL, STT_MODEL, TTS_VOICE, Settings, load_settings
from time_limit import run_with_limit

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

STILL_THERE_LINE = "हैलो, क्या आपको मेरी आवाज़ आ रही है?"


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def build_worker(transport: BaseTransport, settings: Settings, brief: CallBrief) -> PipelineWorker:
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
    tts = SarvamTTSService(
        api_key=settings.sarvam_api_key,
        settings=SarvamTTSService.Settings(
            model=settings.tts_model,
            voice=TTS_VOICE,
            language="hi-IN",
            min_buffer_size=30,
        ),
    )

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
                llm,
                tts,
                transport.output(),
                assistant_aggregator,
            ]
        ),
        params=PipelineParams(audio_in_sample_rate=16000, enable_metrics=True),
        processor_unusable_policy=ProcessorUnusablePolicy.END,
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Operator connected")
        await worker.queue_frames([TTSSpeakFrame(opening_line(brief))])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Operator disconnected")
        await worker.cancel()

    @user_aggregator.event_handler("on_user_turn_idle")
    async def on_user_turn_idle(aggregator):
        await worker.queue_frames([TTSSpeakFrame(STILL_THERE_LINE)])

    return worker


async def run_call(transport: BaseTransport, settings: Settings, brief: CallBrief) -> None:
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(build_worker(transport, settings, brief))
    if await run_with_limit(runner.run, runner.cancel, CALL_LIMIT_SECONDS):
        logger.info("Call ended at the time limit")


async def bot(runner_args: RunnerArguments) -> None:
    """Entry point that Pipecat's runner calls for each new connection."""
    settings = load_settings()
    transport = await create_transport(
        runner_args,
        {"webrtc": lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True)},
    )
    await run_call(transport, settings, SAMPLE_BRIEF)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
