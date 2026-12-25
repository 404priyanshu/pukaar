import pytest

from config import CALL_LIMIT_SECONDS, DEFAULT_VOICE, Voice, load_settings


@pytest.fixture(autouse=True)
def fake_env(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test")
    monkeypatch.setenv("APP_PASSCODE", "test-passcode")
    monkeypatch.delenv("SARVAM_TTS_MODEL", raising=False)
    monkeypatch.delenv("SARVAM_TTS_VOICE", raising=False)
    for name in ("PUBLIC_CALLS_PER_DAY", "USAGE_FILE", "TURN_KEY_ID", "TURN_KEY_API_TOKEN", *PHONE):
        monkeypatch.delenv(name, raising=False)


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


def test_public_calls_are_off_unless_set(monkeypatch):
    assert load_settings().public_calls_per_day == 0
    monkeypatch.setenv("PUBLIC_CALLS_PER_DAY", "15")
    with pytest.raises(RuntimeError, match="USAGE_FILE"):
        load_settings()
    monkeypatch.setenv("USAGE_FILE", "/data/usage.json")
    assert load_settings().public_calls_per_day == 15


@pytest.mark.parametrize("value", ["-1", "many", "1.5", "²"])
def test_a_wrong_number_of_public_calls_is_a_clear_error(monkeypatch, value):
    monkeypatch.setenv("PUBLIC_CALLS_PER_DAY", value)
    with pytest.raises(RuntimeError, match="PUBLIC_CALLS_PER_DAY"):
        load_settings()


@pytest.mark.parametrize("name", ["TURN_KEY_ID", "TURN_KEY_API_TOKEN"])
def test_half_a_relay_key_is_a_clear_error(monkeypatch, name):
    monkeypatch.setenv(name, "something")
    with pytest.raises(RuntimeError, match="TURN_KEY_ID"):
        load_settings()


PHONE = {
    "VOBIZ_AUTH_ID": "MA_TEST",
    "VOBIZ_AUTH_TOKEN": "secret-token",
    "VOBIZ_PHONE_NUMBER": "+91 80000 00000",
    "PUBLIC_URL": "https://pukaar.test/",
    "PHONE_CONTACTS": "Me:+91 98000-00000, Riya:+919811111111",
}


def test_real_phone_calls_are_off_unless_set(monkeypatch):
    assert load_settings().phone is None
    for name, value in PHONE.items():
        monkeypatch.setenv(name, value)
    line = load_settings().phone
    assert line.number == "+918000000000"
    assert line.public_url == "https://pukaar.test"
    assert line.contacts == {"Me": "+919800000000", "Riya": "+919811111111"}
    assert "secret-token" not in repr(line) and "+91" not in repr(line)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("VOBIZ_AUTH_TOKEN", ""),
        ("PUBLIC_URL", "http://pukaar.test"),
        ("VOBIZ_PHONE_NUMBER", "8000000000"),
        ("PHONE_CONTACTS", "+919800000000"),
        ("PHONE_CONTACTS", "Me:98000"),
    ],
)
def test_a_wrong_phone_setting_is_a_clear_error(monkeypatch, name, value):
    for known, good in PHONE.items():
        monkeypatch.setenv(known, good)
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=name) as error:
        load_settings()
    assert "98000" not in str(error.value).replace("+919800000000", "")
