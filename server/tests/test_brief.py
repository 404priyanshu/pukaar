import pytest
from pydantic import ValidationError

from brief import SAMPLE_BRIEF, CallBrief, opening_line, spoken_digits, system_prompt


def test_spoken_digits_reads_one_digit_at_a_time():
    assert spoken_digits("402") == "चार, शून्य, दो"


def test_spoken_digits_keeps_leading_zeros_and_repeats():
    assert spoken_digits("00 7-7") == "शून्य, शून्य, सात, सात"


@pytest.mark.parametrize("bad", ["", "12A4", "४०२", "4.2"])
def test_spoken_digits_rejects_anything_else(bad):
    with pytest.raises(ValueError):
        spoken_digits(bad)


def test_prompt_has_the_facts_and_the_safety_rules():
    prompt = system_prompt(SAMPLE_BRIEF)
    assert SAMPLE_BRIEF.caller_name in prompt
    assert SAMPLE_BRIEF.address in prompt
    assert spoken_digits(SAMPLE_BRIEF.consumer_number) in prompt
    assert "Never guess" in prompt
    assert "Never say that the name is not needed" in prompt
    assert "AI assistant" in prompt
    assert "Never mix them up" in prompt


def test_opening_line_names_the_person_we_call_for():
    assert SAMPLE_BRIEF.caller_name in opening_line(SAMPLE_BRIEF)


def test_consumer_number_is_cleaned():
    brief = CallBrief(**{**SAMPLE_BRIEF.model_dump(), "consumer_number": "4021 7785-36"})
    assert brief.consumer_number == "4021778536"


@pytest.mark.parametrize("bad", ["", "12345", "40217785AB", "1" * 16])
def test_bad_consumer_number_is_rejected(bad):
    with pytest.raises(ValidationError):
        CallBrief(**{**SAMPLE_BRIEF.model_dump(), "consumer_number": bad})
