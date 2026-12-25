from datetime import datetime

import pytest

from read_back import number_to_read_back, read_back_line, should_ask_for_time
from result import Draft, Turn, build_result
from spoken_numbers import contains_number

CONSUMER_NUMBER = "4021778536"
CONSUMER_LINE = "कंज्यूमर नंबर है चार, शून्य, दो, एक, सात, सात, आठ, पाँच, तीन, छह।"


def after(agent: str, operator: str) -> str | None:
    turns = [Turn(speaker="agent", text=agent), Turn(speaker="operator", text=operator)]
    return number_to_read_back(turns, CONSUMER_NUMBER)


@pytest.mark.parametrize(
    ("heard", "number"),
    [
        ("आपका शिकायत नंबर है 4572, 24 घंटे में ठीक हो जाएगा।", "4572"),
        ("4572।", "4572"),
        ("नोट कीजिए 7830264", "7830264"),
        ("आपका कंप्लेंट नंबर है BL 90315।", "BL90315"),
    ],
)
def test_the_complaint_number_is_read_back(heard, number):
    assert after("जी।", heard) == number


@pytest.mark.parametrize(
    "heard",
    [
        "जी, बताइए।",
        "24 घंटे में ठीक हो जाएगा।",
        "1912 पर कॉल कीजिए।",
        "आपका मोबाइल नंबर 9876543210 है?",
        "फ्लैट 1204?",
        "आपका नंबर 4021778536 है।",
    ],
)
def test_other_numbers_are_left_to_the_model(heard):
    assert after("जी।", heard) is None


def test_a_consumer_number_that_was_misheard_is_not_a_complaint_number():
    assert after(CONSUMER_LINE, "4021778563।") is None


def test_a_number_is_read_back_once_and_again_when_it_is_corrected():
    turns = [
        Turn(speaker="operator", text="आपका शिकायत नंबर है 4572।"),
        Turn(speaker="agent", text=read_back_line("4572")),
        Turn(speaker="operator", text="जी, सही है।"),
    ]
    assert number_to_read_back(turns, CONSUMER_NUMBER) is None
    turns[-1] = Turn(speaker="operator", text="नहीं, 4527।")
    assert number_to_read_back(turns, CONSUMER_NUMBER) == "4527"


def test_the_final_check_accepts_the_line_that_code_speaks():
    line = read_back_line("BL90315")
    assert contains_number(line, "BL90315")
    turns = [
        Turn(speaker="operator", text="आपका कंप्लेंट नंबर है BL 90315, 24 घंटे में ठीक हो जाएगा।"),
        Turn(speaker="agent", text=line),
        Turn(speaker="operator", text="जी, सही है।"),
    ]
    draft = Draft(complaint_number="BL90315", follow_up_quote="24 घंटे में", summary="")
    result = build_result(turns, draft, datetime(2026, 12, 25, 11, 0))
    assert (result.status, result.complaint_number) == ("Done", "BL90315")


@pytest.mark.parametrize(
    ("given", "answer", "asks"),
    [
        ("आपका शिकायत नंबर है 4572।", "जी, सही है।", True),
        ("आपका शिकायत नंबर है 4572, 24 घंटे में ठीक हो जाएगा।", "जी, सही है।", False),
        ("आपका शिकायत नंबर है 4572।", "जी, सही है, कल तक हो जाएगा।", False),
        ("आपका शिकायत नंबर है 4572।", "जी नहीं।", False),
    ],
)
def test_the_time_is_asked_only_if_nobody_gave_it(given, answer, asks):
    turns = [
        Turn(speaker="operator", text=given),
        Turn(speaker="agent", text=read_back_line("4572")),
        Turn(speaker="operator", text=answer),
    ]
    assert should_ask_for_time(turns, CONSUMER_NUMBER) is asks


def test_the_time_is_asked_once():
    turns = [
        Turn(speaker="operator", text="आपका शिकायत नंबर है 4572।"),
        Turn(speaker="agent", text=read_back_line("4572")),
        Turn(speaker="operator", text="जी, सही है।"),
        Turn(speaker="agent", text="यह कब तक ठीक हो जाएगा?"),
        Turn(speaker="operator", text="मुझे पता नहीं।"),
    ]
    assert not should_ask_for_time(turns, CONSUMER_NUMBER)
