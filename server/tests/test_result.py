from datetime import datetime

import pytest

from result import Draft, Turn, build_result

NOW = datetime(2026, 12, 25, 11, 0)
GOOD = Draft(
    complaint_number="4572", follow_up_quote="कल शाम तक", summary="Bijli ki shikayat darj ho gayi."
)


def call(*lines: str) -> list[Turn]:
    """Lines start with "O:" for the operator or "A:" for the agent."""
    speakers = {"O": "operator", "A": "agent"}
    return [Turn(speaker=speakers[line[0]], text=line[2:].strip()) for line in lines]


GOOD_CALL = call(
    "A: नमस्ते, मुझे बिजली की शिकायत दर्ज करानी है।",
    "O: आपका कंप्लेंट नंबर है 4572।",
    "A: चार, पाँच, सात, दो। क्या यह सही है?",
    "O: जी हाँ, सही है। कल शाम तक ठीक हो जाएगा।",
    "A: धन्यवाद।",
)


def test_confirmed_call_is_done():
    card = build_result(GOOD_CALL, GOOD, NOW)
    assert card.status == "Done"
    assert card.reasons == []
    assert card.complaint_number == "4572"
    assert card.follow_up_date == "2026-12-26"
    assert card.transcript == GOOD_CALL


def test_number_given_in_pieces():
    turns = call(
        "O: नोट कीजिए चार पाँच",
        "A: जी।",
        "O: सात दो",
        "A: चार, पाँच, सात, दो। सही है?",
        "O: हाँ, कल शाम तक।",
    )
    assert build_result(turns, GOOD, NOW).complaint_number == "4572"


def test_corrected_number_is_used():
    turns = call(
        "O: नंबर है 4527",
        "A: चार, पाँच, दो, सात। सही है?",
        "O: नहीं, 4572",
        "A: चार, पाँच, सात, दो। सही है?",
        "O: हाँ सही है। कल शाम तक।",
    )
    assert build_result(turns, GOOD, NOW).complaint_number == "4572"
    old = GOOD.model_copy(update={"complaint_number": "4527"})
    assert build_result(turns, old, NOW).complaint_number is None


@pytest.mark.parametrize(
    "turns",
    [
        call("O: नंबर है 4572। कल शाम तक।"),
        call("O: नंबर है 4572। कल शाम तक।", "A: चार, पाँच, सात, दो। सही है?"),
        call("O: नंबर 4572। कल शाम तक।", "A: चार, पाँच, सात, दो।", "O: नहीं, गलत है।"),
        call("O: नंबर 4572। कल शाम तक।", "A: चार, पाँच, सात, दो।", "O: और कुछ काम है?"),
        call("O: नंबर 4573। कल शाम तक।", "A: चार, पाँच, सात, दो।", "O: हाँ।"),
        call("O: नंबर 4572। कल शाम तक।", "A: चार, पाँच, सात, तीन।", "O: हाँ।"),
        call("O: नंबर 4572। कल शाम तक।", "A: चार, पाँच, सात, दो।", "O: हाँ।", "O: रुकिए, 4579 है।"),
    ],
    ids=[
        "never read back",
        "call dropped before the answer",
        "operator says no",
        "operator does not answer",
        "agent misheard",
        "agent read a different number",
        "number changed later",
    ],
)
def test_unproven_number_is_left_out(turns):
    card = build_result(turns, GOOD, NOW)
    assert card.status == "Needs you"
    assert card.complaint_number is None
    assert card.reasons


def test_made_up_number_is_left_out():
    card = build_result(GOOD_CALL, GOOD.model_copy(update={"complaint_number": "9999"}), NOW)
    assert (card.status, card.complaint_number) == ("Needs you", None)


def test_missing_number_needs_you():
    card = build_result(GOOD_CALL, GOOD.model_copy(update={"complaint_number": ""}), NOW)
    assert (card.status, card.complaint_number) == ("Needs you", None)


@pytest.mark.parametrize("quote", ["", "परसों", "जी हाँ"])
def test_missing_or_made_up_date_needs_you(quote):
    card = build_result(GOOD_CALL, GOOD.model_copy(update={"follow_up_quote": quote}), NOW)
    assert (card.status, card.follow_up_date) == ("Needs you", None)
    assert card.complaint_number == "4572"


def test_summary_cannot_bring_in_a_number():
    draft = GOOD.model_copy(update={"summary": "Complaint number 9981 mila."})
    assert "9981" not in build_result(GOOD_CALL, draft, NOW).summary


def test_failed_reading_and_silent_operator_need_you():
    assert build_result(GOOD_CALL, None, NOW).status == "Needs you"
    assert build_result(call("A: नमस्ते"), GOOD, NOW).status == "Needs you"


@pytest.mark.parametrize(
    ("number", "spoken", "time"),
    [
        ("12654", "एक, दो, छह, पाँच, चार", "4:30-5:00"),
        ("126547", "एक, दो, छह, पाँच, चार, सात", "4:30-5:00"),
        ("1265", "एक, दो, छह, पाँच", "10-11"),
    ],
)
def test_a_time_does_not_block_a_confirmed_number(number, spoken, time):
    """Taken from the first real test call."""
    turns = call(
        f"O: शिकायत नंबर है आपका {number}।",
        f"A: मैं नंबर दोहराती हूँ: {spoken}। क्या यह सही है?",
        "O: जी सही है जी।",
        "A: यह समस्या कब तक ठीक हो जाएगी?",
        f"O: हो सकता है कि कल शाम {time} बजे तक ठीक हो जानी चाहिए।",
    )
    draft = Draft(complaint_number=number, follow_up_quote=f"कल शाम {time} बजे तक", summary="Ok.")
    card = build_result(turns, draft, NOW)
    assert (card.status, card.complaint_number) == ("Done", number)
    assert card.follow_up_date == "2026-12-26"


def test_a_confirmed_complaint_is_done_even_if_the_call_breaks_later():
    turns = call(
        "O: नंबर 4572 है, 24 घंटे में ठीक होगा",
        "A: चार, पाँच, सात, दो। क्या यह सही है?",
        "O: जी हाँ",
    )
    draft = Draft(complaint_number="4572", follow_up_quote="24 घंटे", summary="Ok.")
    assert build_result(turns, draft, NOW, cut_short=True).status == "Done"


def test_a_call_that_breaks_at_the_start_does_not_blame_the_operator():
    card = build_result([], None, NOW, cut_short=True)
    assert card.status == "Needs you"
    assert card.reasons == ["A technical problem cut the call short."]
