"""Read the complaint number back with code, not with the language model.

The model also knows the consumer number, and on a real call it read that one back instead.
"""

from pipecat.frames.frames import Frame, LLMContextFrame, TTSSpeakFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from live_number import COMPLAINT, NUMBER, OTHER_NUMBER, follow_number, numbers_in
from result import Turn, words_in
from spoken_numbers import NUMBER_WORDS, contains_number, simplify, spoken_characters

# Words that can stand around a number without changing what it is.
FILLER = {simplify(word) for word in "है हाँ जी नोट कीजिए करिए लिखिए लिख लीजिए".split()}


def read_back_line(number: str) -> str:
    return f"शिकायत नंबर है {spoken_characters(number)}। सही है?"


def number_to_read_back(turns: list[Turn], consumer_number: str) -> str | None:
    """The complaint number that the operator has just given, if it was not read back yet."""
    if not turns or turns[-1].speaker != "operator":
        return None
    heard = turns[-1].text
    check = follow_number(turns, consumer_number)
    if check.read_back:
        return None
    number = check.number or _only_a_number(heard, consumer_number)
    if not number or not contains_number(heard, number):
        return None
    if not words_in(heard) & COMPLAINT:
        # The operator may be checking the consumer number that the agent has just said.
        said_before = next((turn.text for turn in reversed(turns) if turn.speaker == "agent"), "")
        if heard.rstrip().endswith("?") or contains_number(said_before, consumer_number):
            return None
    return number


def _only_a_number(heard: str, consumer_number: str) -> str | None:
    """The number, if the operator said almost nothing else. "1912 पर कॉल कीजिए" does not count."""
    if words_in(heard) - NUMBER_WORDS.keys() - FILLER - NUMBER or words_in(heard) & OTHER_NUMBER:
        return None
    return next(iter(numbers_in(heard, consumer_number)), None)


def turns_in(context: LLMContext) -> list[Turn]:
    speakers = {"user": "operator", "assistant": "agent"}
    return [
        Turn(speaker=speakers[message["role"]], text=message["content"])
        for message in context.get_messages()
        if message.get("role") in speakers and isinstance(message.get("content"), str)
    ]


class NumberReader(FrameProcessor):
    """Sits before the language model, and answers in its place when a number was given."""

    def __init__(self, consumer_number: str):
        super().__init__()
        self._consumer_number = consumer_number

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame) and direction == FrameDirection.DOWNSTREAM:
            number = number_to_read_back(turns_in(frame.context), self._consumer_number)
            if number:
                frame = TTSSpeakFrame(read_back_line(number))
        await self.push_frame(frame, direction)
