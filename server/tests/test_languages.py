import asyncio

import pytest

from brief import SAMPLE_BRIEF
from config import Settings
from language_model import LanguageModel
from languages import adds_a_number, figures, translate_live, translate_result
from result import NO_SUMMARY, ResultCard, Turn


async def fake(text, source, target):
    return f"{source}>{target} {text}"


def card(summary, reasons=()):
    return ResultCard(
        status="Needs you",
        reasons=list(reasons),
        complaint_number="4572",
        follow_up_date="2026-12-26",
        summary=summary,
        transcript=[],
    )


def test_figures_are_read_in_any_script():
    assert figures("ফ্ল্যাট ১২, রাত ৮টা") == figures("फ्लैट 12, रात 8 बजे") == ["12", "8"]


@pytest.mark.parametrize(
    ("original", "translated", "added"),
    [
        ("नंबर 4572 है, 24 घंटे में", "Number 4572, in 24 hours", False),
        ("चार, पाँच, सात, दो। सही है?", "4, 5, 7, 2. அது சரியா?", False),
        ("नंबर 4572 है", "எண் 4752", True),
        ("कल शाम तक लाइनमैन आएगा", "The lineman will come by 5 PM", True),
        ("रात 8 बजे से, चौबीस घंटे", "Since 8:00 PM, 24 hours", False),
    ],
)
def test_a_wrong_number_in_a_translation_is_noticed(original, translated, added):
    assert adds_a_number(original, translated) is added


async def test_new_lines_are_translated_during_the_call():
    turns = [Turn(speaker="agent", text="नमस्ते")]
    live = asyncio.create_task(translate_live(fake, turns, "ta-IN"))
    await asyncio.sleep(0.05)
    turns.append(Turn(speaker="operator", text="नंबर 4572 है"))
    await asyncio.sleep(0.3)
    live.cancel()
    assert [turn.translation for turn in turns] == [
        "hi-IN>ta-IN नमस्ते",
        "hi-IN>ta-IN नंबर 4572 है",
    ]


async def test_only_the_words_of_the_card_change():
    translated = await translate_result(fake, fake, card("Ho gaya.", ["Not clear."]), "ta-IN")
    assert translated.summary == "hi-IN>ta-IN Ho gaya."
    assert translated.reasons == ["en-IN>ta-IN Not clear."]
    assert (translated.complaint_number, translated.follow_up_date) == ("4572", "2026-12-26")


async def test_the_two_translators_have_their_own_jobs():
    async def other(text, source, target):
        return f"other {text}"

    translated = await translate_result(fake, other, card("Ho gaya.", ["Not clear."]), "ta-IN")
    assert translated.summary.startswith("hi-IN>ta-IN")
    assert translated.reasons == ["other Not clear."]


async def test_a_number_that_a_translation_adds_never_reaches_the_card():
    async def wrong(text, source, target):
        return "Done, number 4752."

    assert (await translate_result(wrong, wrong, card("Ho gaya."), "en-IN")).summary == "Ho gaya."


async def test_our_own_words_are_translated_from_english():
    translated = await translate_result(fake, fake, card(NO_SUMMARY), "ta-IN")
    assert translated.summary.startswith("en-IN>ta-IN")


@pytest.mark.parametrize(("address", "works"), [("फ्लैट 12", True), ("फ्लैट 21", False)])
async def test_hindi_brief_must_keep_every_number(monkeypatch, address, works):
    async def reply(self, text, source, target):
        return address if "12" in text else "बिजली नहीं है"

    monkeypatch.setattr(LanguageModel, "translate", reply)
    model = LanguageModel(Settings(sarvam_api_key="fake", passcode="test-passcode"))
    brief = SAMPLE_BRIEF.model_copy(update={"address": "பிளாட் 12", "problem": "மின்சாரம் இல்லை"})
    if works:
        hindi = await model.write_in_hindi(brief, "ta-IN")
        assert (hindi.address, hindi.consumer_number) == (address, brief.consumer_number)
    else:
        with pytest.raises(ValueError):
            await model.write_in_hindi(brief, "ta-IN")
