import pytest

from brief import SAMPLE_BRIEF, opening_line
from goodbye import is_closing, is_goodbye
from result import Turn


@pytest.mark.parametrize(
    "text",
    ["ठीक है, बहुत धन्यवाद। नमस्ते।", "धन्यवाद। नमस्ते।", "जी शुक्रिया, नमस्कार!"],
)
def test_a_goodbye_ends_the_call(text):
    assert is_goodbye(text)


@pytest.mark.parametrize(
    "text",
    [
        opening_line(SAMPLE_BRIEF),
        "नमस्ते।",
        "जी, नमस्ते।",
        "धन्यवाद। शिकायत नंबर क्या है?",
        "नमस्ते, धन्यवाद। यह कब तक ठीक हो जाएगा?",
        "",
    ],
)
def test_other_lines_do_not_end_the_call(text):
    assert not is_goodbye(text)


@pytest.mark.parametrize(
    ("answer", "closing"),
    [
        ("ठीक है।", True),
        ("जी, धन्यवाद। नमस्ते।", True),
        ("ओके बाय", True),
        ("रुकिए, एक और बात।", False),
        ("ठीक है, आपका पता क्या है?", False),
    ],
)
def test_only_a_plain_answer_closes_the_call(answer, closing):
    turns = [
        Turn(speaker="agent", text="ठीक है, बहुत धन्यवाद। नमस्ते।"),
        Turn(speaker="operator", text=answer),
    ]
    assert is_closing(turns) is closing


def test_a_plain_answer_in_the_middle_does_not_close_the_call():
    turns = [Turn(speaker="agent", text="पता है फ्लैट बारह।"), Turn(speaker="operator", text="ठीक है।")]
    assert not is_closing(turns)
