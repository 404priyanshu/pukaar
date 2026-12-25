"""Build the result card. A detail that cannot be checked is left out, never guessed."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from follow_up import parse_follow_up
from spoken_numbers import (
    clean_number,
    contains_number,
    simplify,
    spoken_stream,
    without_time_spans,
)

MIN_NUMBER_LENGTH = 4
MAX_TURNS_FOR_ONE_NUMBER = 4

_YES = set(
    "हां हाँ जी सही ठीक बिल्कुल बिलकुल यस ओके करेक्ट राइट yes yeah ok okay correct right "
    "haan han ha ji sahi theek thik bilkul".split()
)
_NO = set("नहीं नही ना गलत नो रॉन्ग no not nahi nahin nhi galat wrong incorrect".split())
YES = {simplify(word) for word in _YES}
NO = {simplify(word) for word in _NO}


class Turn(BaseModel):
    speaker: Literal["agent", "operator"]
    text: str
    # In the user's language. Only the page shows it. The checks always read the text.
    translation: str | None = None


class Draft(BaseModel):
    """What the language model thinks happened. Nothing here is trusted yet."""

    complaint_number: str = ""
    follow_up_quote: str = ""
    summary: str = ""


class ResultCard(BaseModel):
    status: Literal["Done", "Needs you"]
    reasons: list[str]
    complaint_number: str | None
    follow_up_date: str | None
    summary: str
    transcript: list[Turn]


def words_in(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+|[\u0900-\u0963]+", simplify(text)))


def _is_yes(text: str) -> bool:
    words = words_in(text)
    if words & NO:
        return False
    if text.rstrip().endswith("?") and not words & {simplify("सही"), "sahi", "correct"}:
        return False
    return bool(words & YES)


def operator_said(turns: list[Turn], number: str) -> bool:
    """The operator may give a long number in pieces, over a few turns."""
    texts = [turn.text for turn in turns if turn.speaker == "operator"]
    return any(
        contains_number(" ".join(texts[start : start + size]), number)
        for size in range(1, MAX_TURNS_FOR_ONE_NUMBER + 1)
        for start in range(len(texts) - size + 1)
    )


def _operator_changed_it(turns: list[Turn], number: str) -> bool:
    """True if a different number of the same length comes up later."""
    for turn in turns:
        if turn.speaker == "operator":
            for run in spoken_stream(without_time_spans(turn.text)).split():
                if len(run) == len(number) and run != number and any(c.isdigit() for c in run):
                    return True
    return False


def check_complaint_number(turns: list[Turn], proposed: str) -> tuple[str | None, str | None]:
    """Return the number if the call proves it, or the reason it cannot be trusted."""
    number = clean_number(proposed)
    if not number:
        return None, "The operator did not give a complaint number."
    if len(number) < MIN_NUMBER_LENGTH or not any(c.isdigit() for c in number):
        return None, "The complaint number was not clear."

    read_back = [
        i
        for i, turn in enumerate(turns)
        if turn.speaker == "agent" and contains_number(turn.text, number)
    ]
    if not read_back:
        return None, "The complaint number was not read back, so it is not confirmed."
    last = read_back[-1]
    if not operator_said(turns[:last], number):
        return None, "The number read back does not match what the operator said."

    answer = next((turn for turn in turns[last + 1 :] if turn.speaker == "operator"), None)
    if answer is None or not _is_yes(answer.text):
        return None, "The operator did not confirm the complaint number."
    if _operator_changed_it(turns[last + 1 :], number):
        return None, "The operator gave a different number later in the call."
    return number, None


def check_follow_up(turns: list[Turn], quote: str, now: datetime) -> tuple[str | None, str | None]:
    """Return an ISO date if the operator said it, or the reason there is none."""
    wanted = " ".join(re.findall(r"[^\s,।.?!]+", simplify(quote)))
    if not wanted:
        return None, "The operator did not give a follow-up date."
    said = any(
        f" {wanted} " in f" {' '.join(re.findall(r'[^\s,।.?!]+', simplify(turn.text)))} "
        for turn in turns
        if turn.speaker == "operator"
    )
    found = parse_follow_up(quote, now) if said else None
    if found is None:
        return None, "The follow-up date was not clear."
    return found.isoformat(), None


def safe_summary(summary: str) -> str:
    """The summary must not bring in a number that was not checked."""
    summary = summary.strip()
    if any(sum(c.isdigit() for c in run) >= 3 for run in spoken_stream(summary).split()):
        return ""
    return summary


CUT_SHORT = "A technical problem cut the call short."
NO_SUMMARY = "No summary. Please read the transcript."


def build_result(
    turns: list[Turn], draft: Draft | None, now: datetime, cut_short: bool = False
) -> ResultCard:
    if not any(turn.speaker == "operator" for turn in turns):
        reasons = [] if cut_short else ["The operator did not say anything."]
        number = date = None
        summary = ""
    elif draft is None:
        reasons = ["The call could not be read automatically. Please check the transcript."]
        number = date = None
        summary = ""
    else:
        number, number_problem = check_complaint_number(turns, draft.complaint_number)
        date, date_problem = check_follow_up(turns, draft.follow_up_quote, now)
        reasons = [problem for problem in (number_problem, date_problem) if problem]
        summary = safe_summary(draft.summary)
    # If everything was confirmed before the problem, the complaint is still done.
    if cut_short and (reasons or number is None):
        reasons.insert(0, CUT_SHORT)
    return ResultCard(
        status="Needs you" if reasons else "Done",
        reasons=reasons,
        complaint_number=number,
        follow_up_date=date,
        summary=summary or NO_SUMMARY,
        transcript=turns,
    )
