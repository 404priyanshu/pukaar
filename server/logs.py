"""Logs that leave out conversations and secrets."""

import sys

from loguru import logger

from config import DEFAULT_VOICE, Settings


def private_values(settings: Settings) -> list[str]:
    values = [settings.sarvam_api_key, settings.passcode]
    if settings.turn_key_id:
        values += [settings.turn_key_id, settings.turn_key_secret]
    if line := settings.phone:
        values += [line.auth_id, line.auth_token, line.number, *line.contacts.values()]
    if settings.voice.model != DEFAULT_VOICE.model:
        values.append(settings.voice.model)
    if settings.voice.name != DEFAULT_VOICE.name:
        values.append(settings.voice.name)
    return sorted(values, key=len, reverse=True)


def set_up_logs(settings: Settings, write=sys.stderr.write) -> None:
    hidden = private_values(settings)

    def write_safely(message: str) -> None:
        for value in hidden:
            message = message.replace(value, "[hidden]")
        write(message)

    logger.remove()
    # Pipecat's debug logs contain the whole conversation, so they stay off.
    # "diagnose" would print the value of every variable when something fails.
    logger.add(write_safely, level="INFO", diagnose=False, backtrace=False)
