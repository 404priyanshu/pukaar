import pytest

from spoken_numbers import (
    NUMBER_WORDS,
    clean_number,
    contains_number,
    spoken_characters,
    spoken_stream,
)


@pytest.mark.parametrize(
    "text",
    [
        "आपका कंप्लेंट नंबर है 4572",
        "नंबर ४५७२ है",
        "चार पाँच सात दो",
        "चार, पांच, सात, दो।",
        "पैंतालीस बहत्तर",
        "number hai char paanch saat do",
        "four five seven two",
        "फोर फाइव सेवन टू",
        "45 72",
        "जी 4572 नोट कर लीजिए",
        "4572 एक बार दोहराइए",
        "4572. एक शिकायत दर्ज है",
    ],
)
def test_finds_the_number_however_it_is_said(text):
    assert contains_number(text, "4572")


@pytest.mark.parametrize(
    "text",
    [
        "चार पाँच सात",
        "45721",
        "14572",
        "चार पाँच दो सात",
        "बी 4572",
        "4572 एक",
        "चार हज़ार पाँच सौ बहत्तर",
        "नंबर बाद में मिलेगा",
        "",
    ],
)
def test_does_not_find_a_different_or_partial_number(text):
    assert not contains_number(text, "4572")


def test_repeats_and_letters():
    assert contains_number("डबल सात तीन एक", "7731")
    assert contains_number("बी आर चार पाँच शून्य नौ", "BR4509")
    assert contains_number("BR 4509", "br-4509")
    assert not contains_number("बी आर चार पाँच शून्य नौ", "4509")


def test_empty_number_is_never_found():
    assert not contains_number("4572", "")


def test_clean_number():
    assert clean_number(" br-45 72/१ ") == "BR45721"


def test_every_number_up_to_99_is_known():
    assert {str(n) for n in range(100)} <= set(NUMBER_WORDS.values())


@pytest.mark.parametrize(
    "text", ["कल शाम 4:30-5:00 बजे तक", "10:30 बजे", "सुबह 10-11 बजे", "४:३० तक", "kal 10-11 baje"]
)
def test_clock_times_are_not_numbers(text):
    assert not any(c.isdigit() for c in spoken_stream(text))


def test_a_number_next_to_a_time_is_still_found():
    assert contains_number("नंबर 126547, कल 4:30-5:00 बजे", "126547")


@pytest.mark.parametrize(
    "text",
    [
        "आपका शिकायत नंबर है 4572, 24 घंटे में ठीक हो जाएगा।",
        "चार पाँच सात दो, चौबीस घंटे में",
        "4572, 24 से 48 घंटे में",
        "4572 24-48 hours",
        "चार पाँच सात दो, दो दिन में",
    ],
)
def test_a_length_of_time_is_not_the_end_of_the_number(text):
    assert contains_number(text, "4572")
    assert not contains_number(text, "457224")


def test_letters_and_digits_can_be_read_aloud_and_heard_again():
    assert spoken_characters("BL-45") == "बी, एल, चार, पाँच"
    assert contains_number(spoken_characters("GKA90315"), "GKA90315")
