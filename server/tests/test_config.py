import pytest

from config import CALL_LIMIT_SECONDS, DEFAULT_TTS_MODEL, load_settings


def test_call_limit_is_three_minutes():
    assert CALL_LIMIT_SECONDS == 3 * 60


@pytest.mark.parametrize("value", [None, "", "  "])
def test_missing_voice_model_uses_the_default(monkeypatch, value):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    if value is None:
        monkeypatch.delenv("SARVAM_TTS_MODEL", raising=False)
    else:
        monkeypatch.setenv("SARVAM_TTS_MODEL", value)
    assert load_settings().tts_model == DEFAULT_TTS_MODEL


def test_voice_model_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    monkeypatch.setenv("SARVAM_TTS_MODEL", "some-model")
    assert load_settings().tts_model == "some-model"


def test_missing_api_key_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "")
    with pytest.raises(RuntimeError, match="SARVAM_API_KEY"):
        load_settings()
