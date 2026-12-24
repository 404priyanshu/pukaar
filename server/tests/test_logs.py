import pytest
from loguru import logger

from config import Settings, Voice
from logs import set_up_logs

SETTINGS = Settings(
    sarvam_api_key="secret-key", passcode="secret-pass", voice=Voice("secret-model", "secret-voice")
)


@pytest.fixture
def lines():
    written: list[str] = []
    set_up_logs(SETTINGS, written.append)
    yield written
    logger.remove()


def test_conversations_are_not_logged(lines):
    logger.debug("Generating LLM response: my address")
    logger.info("Operator connected")
    assert len(lines) == 1
    assert "Operator connected" in lines[0]


def test_secrets_are_hidden_even_in_errors(lines):
    def fail(api_key):
        raise ValueError("Unsupported model 'secret-model'")

    logger.warning("secret-key secret-pass secret-voice")
    try:
        fail(SETTINGS.sarvam_api_key)
    except ValueError:
        logger.exception("Call failed")
    output = "".join(lines)
    assert "ValueError" in output
    assert "secret-" not in output


def test_settings_do_not_print_their_values():
    assert "secret-" not in repr(SETTINGS)
