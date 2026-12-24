from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from bot import build_worker
from brief import SAMPLE_BRIEF
from config import DEFAULT_TTS_MODEL, Settings


async def test_the_voice_pipeline_can_be_built():
    """Catches wrong Sarvam or Pipecat settings without calling either service."""
    transport = SmallWebRTCTransport(
        SmallWebRTCConnection(), TransportParams(audio_in_enabled=True, audio_out_enabled=True)
    )
    settings = Settings(
        sarvam_api_key="fake", tts_model=DEFAULT_TTS_MODEL, passcode="fake-passcode"
    )
    assert build_worker(transport, settings, SAMPLE_BRIEF, []) is not None
