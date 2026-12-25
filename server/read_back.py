"""Lines that code speaks, because the language model sometimes gets them wrong.

It reads the complaint number back. The model also knows the consumer number, and on a real call
it read that one back instead. It also asks when the problem will be fixed, because the model
sometimes said goodbye without asking.
"""

from pipecat.frames.frames import Frame, LLMContextFrame, TTSSpeakFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from calls import now_in_india
from follow_up import parse_follow_up
from live_number import COMPLAINT, NUMBER, OTHER_NUMBER, follow_number, numbers_in
from result import Turn, words_in
from spoken_numbers import NUMBER_WORDS, contains_number, simplify, spoken_characters

# Words that can stand around a number without changing what it is.
FILLER = {simplify(word) for word in "है हाँ जी नोट कीजिए करिए लिखिए लिख लीजिए".split()}


TIME_LINE = "यह कब तक ठीक हो जाएगा?"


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


def should_ask_for_time(turns: list[Turn], consumer_number: str) -> bool:
    """True right after the operator confirmed the number, if they gave no time yet."""
    if len(turns) < 2 or turns[-1].speaker != "operator" or turns[-2].speaker != "agent":
        return False
    check = follow_number(turns, consumer_number)
    if not check.confirmed or not contains_number(turns[-2].text, check.number):
        return False
    now = now_in_india()
    return not any(turn.speaker == "operator" and parse_follow_up(turn.text, now) for turn in turns)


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


class FixedLines(FrameProcessor):
    """Sits before the language model, and answers in its place when the line is known."""

    def __init__(self, consumer_number: str):
        super().__init__()
        self._consumer_number = consumer_number

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame) and direction == FrameDirection.DOWNSTREAM:
            turns = turns_in(frame.context)
            if number := number_to_read_back(turns, self._consumer_number):
                frame = TTSSpeakFrame(read_back_line(number))
            elif should_ask_for_time(turns, self._consumer_number):
                frame = TTSSpeakFrame(TIME_LINE)
        await self.push_frame(frame, direction)
