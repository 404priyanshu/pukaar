"""Turn the operator's words about timing into a date."""

import re
from datetime import date, datetime, timedelta

from spoken_numbers import NUMBER_WORDS, simplify

_MONTHS = [
    "जनवरी january jan",
    "फरवरी february feb",
    "मार्च march mar",
    "अप्रैल april apr",
    "मई may",
    "जून june jun",
    "जुलाई july jul",
    "अगस्त august aug",
    "सितंबर सितम्बर september sep",
    "अक्टूबर अक्तूबर october oct",
    "नवंबर नवम्बर november nov",
    "दिसंबर दिसम्बर december dec",
]
_WEEKDAYS = [
    "सोमवार monday somvar",
    "मंगलवार tuesday mangalvar",
    "बुधवार wednesday budhvar",
    "गुरुवार बृहस्पतिवार वीरवार thursday guruvar",
    "शुक्रवार friday shukravar",
    "शनिवार saturday shanivar",
    "रविवार इतवार संडे sunday ravivar",
]
_HOURS = "घंटे घंटा घंटों hour hours ghante ghanta".split()
_DAYS = "दिन दिनों day days din".split()
_WEEKS = "हफ्ते हफ्ता सप्ताह week weeks hafte hafta".split()
_DAY_WORDS = {
    "आज": 0,
    "aaj": 0,
    "today": 0,
    "कल": 1,
    "kal": 1,
    "tomorrow": 1,
    "परसों": 2,
    "parso": 2,
    "parson": 2,
}
_LATEST_SENSIBLE = timedelta(days=180)


def _lookup(rows: list[str]) -> dict[str, int]:
    return {simplify(word): i for i, row in enumerate(rows) for word in row.split()}


MONTHS = _lookup(_MONTHS)
WEEKDAYS = _lookup(_WEEKDAYS)


def _number(token: str) -> int | None:
    value = NUMBER_WORDS.get(token, token)
    return int(value) if value.isdigit() else None


def _next_day_of_month(day: int, today: date) -> date | None:
    for months_ahead in (0, 1):
        month = today.month + months_ahead
        year, month = today.year + (month - 1) // 12, (month - 1) % 12 + 1
        try:
            found = date(year, month, day)
        except ValueError:
            continue
        if found >= today:
            return found
    return None


def _day_and_month(day: int, month: int, today: date) -> date | None:
    for year in (today.year, today.year + 1):
        try:
            found = date(year, month, day)
        except ValueError:
            continue
        if found >= today:
            return found
    return None


def parse_follow_up(phrase: str, now: datetime) -> date | None:
    """Return the date, or None if the phrase has no date or has two different ones."""
    today = now.date()
    tokens = re.findall(r"[^\W_]+(?:[\u0900-\u097f]|[^\W_])*", simplify(phrase))
    dates: set[date | None] = set()

    for i, token in enumerate(tokens):
        previous = _number(tokens[i - 1]) if i else None
        following = _number(tokens[i + 1]) if i + 1 < len(tokens) else None
        if token in _DAY_WORDS:
            dates.add(today + timedelta(days=_DAY_WORDS[token]))
        elif token in WEEKDAYS:
            dates.add(today + timedelta(days=(WEEKDAYS[token] - today.weekday() - 1) % 7 + 1))
        elif token in MONTHS and (day := previous or following):
            dates.add(_day_and_month(day, MONTHS[token] + 1, today))
        elif previous is None:
            continue
        elif token in _HOURS:
            dates.add((now + timedelta(hours=previous)).date())
        elif token in _DAYS:
            dates.add(today + timedelta(days=previous))
        elif token in _WEEKS:
            dates.add(today + timedelta(weeks=previous))
        elif token in ("तारीख", "tarikh", "tareekh"):
            dates.add(_next_day_of_month(previous, today))

    if len(dates) != 1:
        return None
    found = dates.pop()
    if found is None or found - today > _LATEST_SENSIBLE:
        return None
    return found
