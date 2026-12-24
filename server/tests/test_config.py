import pytest

from config import CALL_LIMIT_SECONDS, DEFAULT_VOICE, Voice, load_settings


@pytest.fixture(autouse=True)
def fake_env(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    monkeypatch.setenv("APP_PASSCODE", "test-passcode")
    monkeypatch.delenv("SARVAM_TTS_MODEL", raising=False)
    monkeypatch.delenv("SARVAM_TTS_VOICE", raising=False)


def test_call_limit_is_three_minutes():
    assert CALL_LIMIT_SECONDS == 3 * 60


@pytest.mark.parametrize("value", [None, "", "  "])
def test_missing_voice_model_uses_the_default(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("SARVAM_TTS_MODEL", raising=False)
    else:
        monkeypatch.setenv("SARVAM_TTS_MODEL", value)
    assert load_settings().voice == DEFAULT_VOICE


def test_voice_model_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("SARVAM_TTS_MODEL", "some-model")
    assert load_settings().voice == Voice("some-model", DEFAULT_VOICE.name)
    monkeypatch.setenv("SARVAM_TTS_VOICE", "some-voice")
    assert load_settings().voice == Voice("some-model", "some-voice")


def test_missing_api_key_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "")
    with pytest.raises(RuntimeError, match="SARVAM_API_KEY"):
        load_settings()


@pytest.mark.parametrize("value", ["", "1234"])
def test_missing_or_short_passcode_is_a_clear_error(monkeypatch, value):
    monkeypatch.setenv("APP_PASSCODE", value)
    with pytest.raises(RuntimeError, match="APP_PASSCODE"):
        load_settings()
