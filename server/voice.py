"""Choose the voice for a call, and fall back to the default if it does not work."""

import asyncio

from loguru import logger
from pipecat.frames.frames import Frame, TTSAudioRawFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.sarvam.tts import TTS_MODEL_CONFIGS, SarvamTTSService
from pipecat.workers.runner import WorkerRunner

from config import DEFAULT_TTS_MODEL, DEFAULT_VOICE, SPEAKING_PACE, Settings, Voice

TEST_WORD = "नमस्ते"
TEST_SECONDS = 5


def build_tts(api_key: str, voice: Voice, **options) -> SarvamTTSService:
    # Pipecat refuses model names it does not know. Treat them like the default model.
    TTS_MODEL_CONFIGS.setdefault(voice.model, TTS_MODEL_CONFIGS[DEFAULT_TTS_MODEL])
    return SarvamTTSService(
        api_key=api_key,
        settings=SarvamTTSService.Settings(
            model=voice.model,
            voice=voice.name,
            language="hi-IN",
            pace=SPEAKING_PACE,
            # Smaller pieces start sooner but sound choppy.
            min_buffer_size=50,
        ),
        **options,
    )


class _Listener(FrameProcessor):
    """Notes when the voice makes a sound."""

    def __init__(self, heard: asyncio.Future):
        super().__init__()
        self._heard = heard

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSAudioRawFrame) and not self._heard.done():
            self._heard.set_result(True)
        await self.push_frame(frame, direction)


async def makes_sound(tts: SarvamTTSService, seconds: float = TEST_SECONDS) -> bool:
    """Say one word and wait for audio, an error or the time limit."""
    heard: asyncio.Future = asyncio.get_running_loop().create_future()
    worker = PipelineWorker(Pipeline([tts, _Listener(heard)]))

    @worker.event_handler("on_pipeline_error")
    async def on_pipeline_error(worker, frame):
        if not heard.done():
            heard.set_result(False)

    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    running = asyncio.create_task(runner.run())
    try:
        await worker.queue_frames([TTSSpeakFrame(TEST_WORD)])
        return await asyncio.wait_for(heard, seconds)
    except TimeoutError:
        return False
    finally:
        await runner.cancel()
        await running


async def pick_voice(settings: Settings, **options) -> Voice:
    """Return the voice from the environment if it works, or else the default."""
    if settings.voice == DEFAULT_VOICE:
        return DEFAULT_VOICE
    try:
        works = await makes_sound(build_tts(settings.sarvam_api_key, settings.voice, **options))
    except Exception:
        logger.exception("The voice test failed")
        works = False
    if works:
        logger.info("Using the voice set in .env")
        return settings.voice
    logger.warning("The voice set in .env did not work. Using the default voice.")
    return DEFAULT_VOICE
