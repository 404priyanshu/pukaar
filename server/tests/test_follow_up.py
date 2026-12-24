from datetime import datetime

import pytest

from follow_up import parse_follow_up

# A Friday.
NOW = datetime(2026, 12, 25, 11, 0)


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("आज शाम तक", "2026-12-25"),
        ("कल सुबह दस बजे तक", "2026-12-26"),
        ("परसों", "2026-12-27"),
        ("चौबीस घंटे में", "2026-12-26"),
        ("48 घंटे के अंदर", "2026-12-27"),
        ("दो से तीन दिन", "2026-12-28"),
        ("एक हफ़्ते में", "2027-01-01"),
        ("28 दिसंबर", "2026-12-28"),
        ("अट्ठाईस तारीख को", "2026-12-28"),
        ("दो तारीख तक", "2027-01-02"),
        ("5 जनवरी", "2027-01-05"),
        ("सोमवार तक", "2026-12-28"),
        ("शुक्रवार को", "2027-01-01"),
        ("kal shaam tak", "2026-12-26"),
        ("कल यानी 26 तारीख", "2026-12-26"),
    ],
)
def test_known_phrases(phrase, expected):
    assert parse_follow_up(phrase, NOW).isoformat() == expected


@pytest.mark.parametrize(
    "phrase",
    ["", "जल्दी हो जाएगा", "दस बजे", "कुछ दिन में", "कल या परसों", "31 फरवरी", "20 दिसंबर"],
)
def test_unclear_phrases_give_no_date(phrase):
    assert parse_follow_up(phrase, NOW) is None
