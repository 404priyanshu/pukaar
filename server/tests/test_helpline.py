import base64
import io
import wave

import httpx
import pytest

import helpline
from bot import STILL_THERE_LINE
from brief import SAMPLE_BRIEF, spoken_digits
from config import OPERATOR_SAMPLE_RATE, Settings
from helpline import BYE, TIME, YES, Operator, OperatorVoice, new_complaint_numbers
from read_back import TIME_LINE, read_back_line

NUMBER_LINE = f"कंज्यूमर नंबर है {spoken_digits(SAMPLE_BRIEF.consumer_number)}।"


@pytest.fixture
def operator():
    return Operator(SAMPLE_BRIEF.consumer_number, "4572", "4527")


def go_to_number(operator) -> str:
    operator.answer("नमस्ते, मुझे शिकायत दर्ज करानी है।")
    operator.answer("घर में बिजली नहीं है।")
    operator.answer(NUMBER_LINE)
    return operator.answer("फ्लैट बारह, नेहरू नगर।")


def test_the_operator_corrects_the_number_and_ends_the_call(operator):
    assert spoken_digits("4572") in go_to_number(operator)
    assert spoken_digits("4527") in operator.answer(read_back_line("4572"))
    assert operator.answer(read_back_line("4527")) == YES
    assert operator.answer(TIME_LINE) == TIME
    assert operator.answer("ठीक है, बहुत धन्यवाद। नमस्ते।") == BYE


def test_the_operator_does_not_accept_a_wrong_number(operator):
    go_to_number(operator)
    again = operator.answer(read_back_line("9999"))
    assert again.startswith("नहीं") and spoken_digits("4572") in again
    assert operator.answer(read_back_line("4572")) != YES


def test_the_operator_asks_again_for_a_missing_consumer_number(operator):
    operator.answer("नमस्ते।")
    operator.answer("बिजली नहीं है।")
    assert operator.answer("एक मिनट।") == helpline.ASK_CONSUMER_NUMBER_AGAIN
    assert operator.answer(NUMBER_LINE) == helpline.ASK_ADDRESS


def test_the_operator_repeats_a_line_that_was_not_heard(operator):
    line = go_to_number(operator)
    assert operator.answer(STILL_THERE_LINE) == line


def test_the_two_numbers_are_different_and_easy_to_tell_apart():
    for _ in range(50):
        wrong, right = new_complaint_numbers()
        assert wrong != right and sorted(wrong) == sorted(right)
        assert len(set(wrong)) == 4 and "0" not in wrong


def test_all_expected_lines_can_be_made_early(operator):
    lines = operator.lines
    assert go_to_number(operator) in lines
    assert operator.answer(read_back_line("4572")) in lines


async def test_a_fixed_line_is_made_only_once():
    asked = []

    def answer(request):
        asked.append(request)
        file = io.BytesIO()
        with wave.open(file, "wb") as sound:
            sound.setnchannels(1)
            sound.setsampwidth(2)
            sound.setframerate(OPERATOR_SAMPLE_RATE)
            sound.writeframes(b"\x01\x00" * 10)
        return httpx.Response(200, json={"audios": [base64.b64encode(file.getvalue()).decode()]})

    web = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    voice = OperatorVoice(Settings(sarvam_api_key="key", passcode="pass"), web)
    assert await voice.say(YES) == await voice.say(YES) == b"\x01\x00" * 10
    assert len(asked) == 1
    await voice.say("शिकायत नंबर है एक।")
    await voice.say("शिकायत नंबर है एक।")
    assert len(asked) == 3
