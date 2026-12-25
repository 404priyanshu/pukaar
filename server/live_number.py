"""Follow the complaint number while the call is still going on.

This only drives the boxes and ticks on the caller's page. The final result is built
after the call. If this is unsure, it shows nothing, because a wrong tick is worse
than a late one.
"""

from pydantic import BaseModel

from result import MIN_NUMBER_LENGTH, Turn, check_complaint_number, operator_said, words_in
from spoken_numbers import (
    EVERYDAY_LETTERS,
    contains_number,
    simplify,
    spoken_stream,
    without_time_spans,
)

# With letters mixed in, short runs are more often a house number than a complaint number.
MIN_DIGITS = 3


def _words(text: str) -> set[str]:
    return {simplify(word) for word in text.split()}


NUMBER = _words("नंबर नम्बर नं संख्या number no")
COMPLAINT = _words("शिकायत कंप्लेंट कम्प्लेंट कंप्लेन कम्प्लेन टिकट रेफरेंस complaint complain ticket reference")
OTHER_NUMBER = _words(
    "कंज्यूमर कंज़्यूमर उपभोक्ता खाता अकाउंट मीटर मोबाइल फोन हेल्पलाइन पिन "
    "consumer account meter mobile phone helpline pin"
)
CHECKING = _words("सही ठीक दोहराती दोहरा दोहराऊं sahi theek")


class NumberCheck(BaseModel):
    """How far the complaint number has got. Each step is something that was really said."""

    number: str | None = None
    said: bool = False
    read_back: bool = False
    confirmed: bool = False


def numbers_in(text: str, consumer_number: str) -> list[str]:
    found = []
    for run in spoken_stream(without_time_spans(text)).split():
        number = run.strip("".join(EVERYDAY_LETTERS))
        long_enough = len(number) >= MIN_NUMBER_LENGTH
        if long_enough and sum(c.isdigit() for c in number) >= MIN_DIGITS:
            if number not in consumer_number:
                found.append(number)
    return found


def _is_about_complaint_number(text: str, asked: str) -> bool:
    words = words_in(text)
    if words & OTHER_NUMBER:
        return False
    if words & (NUMBER | COMPLAINT):
        return True
    question = words_in(asked)
    return bool(question & NUMBER and question & COMPLAINT and not question & OTHER_NUMBER)


def follow_number(turns: list[Turn], consumer_number: str) -> NumberCheck:
    number: str | None = None
    asked = ""
    for i, turn in enumerate(turns):
        found = numbers_in(turn.text, consumer_number)
        if turn.speaker == "agent":
            asked = turn.text
            # A number given in pieces is only whole once the agent reads it back.
            if words_in(turn.text) & CHECKING:
                number = next((n for n in found if operator_said(turns[:i], n)), number)
        elif found:
            corrected = [n for n in found if number and len(n) == len(number)]
            if _is_about_complaint_number(turn.text, asked):
                number = found[0]
            elif corrected and not words_in(turn.text) & OTHER_NUMBER:
                number = corrected[-1]
    if number is None:
        return NumberCheck()
    return NumberCheck(
        number=number,
        said=True,
        read_back=any(
            turn.speaker == "agent"
            and contains_number(turn.text, number)
            and operator_said(turns[:i], number)
            for i, turn in enumerate(turns)
        ),
        confirmed=check_complaint_number(turns, number)[0] is not None,
    )
