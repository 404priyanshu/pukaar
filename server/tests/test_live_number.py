import pytest

from live_number import NumberCheck, follow_number
from result import check_complaint_number
from tests.test_result import GOOD_CALL, call

CONSUMER = "4021778536"
NOTHING = NumberCheck()


def steps(*lines: str) -> tuple:
    check = follow_number(call(*lines), CONSUMER)
    return check.number, check.said, check.read_back, check.confirmed


SAID = "O: नंबर 4572 है, 24 घंटे में ठीक होगा"
READ_BACK = "A: मैं नंबर दोहराती हूँ: चार, पाँच, सात, दो। क्या यह सही है?"


def test_each_step_appears_only_after_it_happens():
    assert steps("A: शिकायत नंबर क्या है?") == (None, False, False, False)
    assert steps(SAID) == ("4572", True, False, False)
    assert steps(SAID, READ_BACK) == ("4572", True, True, False)
    assert steps(SAID, READ_BACK, "O: जी हाँ") == ("4572", True, True, True)


@pytest.mark.parametrize("answer", ["नहीं, गलत है", "और कुछ काम है?", "रुकिए", "हाँ, नहीं नहीं"])
def test_anything_but_a_clear_yes_is_not_confirmed(answer):
    assert steps(SAID, READ_BACK, f"O: {answer}") == ("4572", True, True, False)


@pytest.mark.parametrize(
    "line",
    [
        "O: आपका कंज्यूमर नंबर 4021778536 है?",
        "O: 4021778536, ठीक है?",
        "O: नंबर 8536 वाला कनेक्शन?",
        "O: आपका कंज्यूमर नंबर 4021778563 है?",
        "O: अपना मोबाइल नंबर 9876501234 दे दीजिए",
        "O: हेल्पलाइन नंबर 1912 पर कॉल कीजिए",
        "O: कल शाम 4:30-5:00 बजे तक ठीक होगा",
        "O: 26 दिसंबर 2026 तक ठीक होगा",
        "O: 24 घंटे में ठीक होगा",
        "O: फ्लैट 402 है ना?",
        "O: शिकायत दर्ज कर रहा हूँ, नंबर अभी देता हूँ",
        "A: मेरा नंबर है चार, शून्य, दो, एक, सात, सात, आठ, पाँच, तीन, छह। सही है?",
    ],
)
def test_other_numbers_are_ignored(line):
    assert follow_number(call(line), CONSUMER) == NOTHING


def test_a_bare_number_counts_when_the_agent_asked_for_it():
    assert steps("O: 4572") == (None, False, False, False)
    assert steps("A: शिकायत नंबर बता दीजिए।", "O: 4572") == ("4572", True, False, False)


def test_a_misheard_consumer_number_is_not_a_complaint_number():
    lines = ("A: मेरा कंज्यूमर नंबर है चार, शून्य, दो, एक।", "O: 4021778563, ठीक है?")
    assert steps(*lines) == (None, False, False, False)


def test_number_in_pieces_is_whole_after_the_read_back():
    pieces = ("O: नोट कीजिए चार पाँच", "A: जी।", "O: सात दो")
    assert steps(*pieces) == (None, False, False, False)
    assert steps(*pieces, READ_BACK) == ("4572", True, True, False)


def test_a_wrong_read_back_gets_no_tick():
    wrong = "A: मैं नंबर दोहराती हूँ: चार, पाँच, सात, तीन। क्या यह सही है?"
    assert steps(SAID, wrong) == ("4572", True, False, False)
    assert steps(SAID, wrong, "O: हाँ") == ("4572", True, False, False)


def test_a_corrected_number_starts_again():
    first = ("O: नंबर 4527 है", "A: चार, पाँच, दो, सात। सही है?")
    assert steps(*first, "O: नहीं, 4572") == ("4572", True, False, False)
    assert steps(*first, "O: नहीं, 4572", READ_BACK, "O: हाँ") == ("4572", True, True, True)


def test_a_change_after_the_yes_takes_the_last_tick_away():
    lines = (SAID, READ_BACK, "O: जी हाँ")
    assert steps(*lines, "O: रुकिए, 4579 है") == ("4579", True, False, False)


def test_a_later_phone_number_does_not_replace_a_confirmed_number():
    lines = (SAID, READ_BACK, "O: जी हाँ", "O: कुछ हो तो मोबाइल 9876501234 पर बताइए")
    assert steps(*lines) == ("4572", True, True, True)


def test_the_last_tick_never_disagrees_with_the_final_check():
    for end in range(len(GOOD_CALL) + 1):
        check = follow_number(GOOD_CALL[:end], CONSUMER)
        if check.confirmed:
            assert check_complaint_number(GOOD_CALL[:end], check.number) == (check.number, None)
    assert check.confirmed
