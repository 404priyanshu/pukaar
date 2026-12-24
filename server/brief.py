"""The facts the agent may use on a call, and the words it uses to say them."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

HINDI_DIGITS = {
    "0": "शून्य",
    "1": "एक",
    "2": "दो",
    "3": "तीन",
    "4": "चार",
    "5": "पाँच",
    "6": "छह",
    "7": "सात",
    "8": "आठ",
    "9": "नौ",
}


def spoken_digits(number: str) -> str:
    """Turn "402" into "चार, शून्य, दो" so the voice reads one digit at a time."""
    digits = number.replace(" ", "").replace("-", "")
    if not (digits.isascii() and digits.isdigit()):
        raise ValueError("Expected only digits, spaces and hyphens")
    return ", ".join(HINDI_DIGITS[digit] for digit in digits)


class CallBrief(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    caller_name: str = Field(min_length=2, max_length=80)
    address: str = Field(min_length=5, max_length=200)
    consumer_number: str
    problem: str = Field(min_length=5, max_length=600)

    @field_validator("consumer_number")
    @classmethod
    def only_digits(cls, value: str) -> str:
        digits = value.replace(" ", "").replace("-", "")
        if not (digits.isascii() and digits.isdigit() and 6 <= len(digits) <= 15):
            raise ValueError("Consumer number must be 6 to 15 digits")
        return digits


# Every detail here is made up.
SAMPLE_BRIEF = CallBrief(
    caller_name="अमित वर्मा",
    address="फ्लैट बारह, सूर्य अपार्टमेंट, नेहरू नगर",
    consumer_number="4021778536",
    problem="कल रात आठ बजे से घर में बिजली नहीं है। पड़ोस के घरों में बिजली आ रही है।",
)


def opening_line(brief: CallBrief) -> str:
    return f"नमस्ते, मैं {brief.caller_name} जी की तरफ़ से बोल रही हूँ। मुझे बिजली की एक शिकायत दर्ज करानी है।"


def system_prompt(brief: CallBrief) -> str:
    return f"""You are on a phone call with an electricity helpline operator.
You are the caller. You are calling for {brief.caller_name} to register a complaint.
The person you hear is the operator. You are never the operator.

Facts you may use:
- Name: {brief.caller_name}
- Address: {brief.address}
- Consumer number, digit by digit: {spoken_digits(brief.consumer_number)}
- Problem: {brief.problem}

The facts may be written in English letters. Always say them in Hindi.

Goal, in this order:
1. Say only what the problem is. Then stop and let the operator ask.
2. Answer one question at a time. Give the address or the consumer number only when the
   operator asks for it, or if the operator is about to finish without it.
3. Get the complaint number.
4. Read it back in this form: "मैं नंबर दोहराती हूँ: ... क्या यह सही है?"
   Say one digit or letter at a time. If the operator corrects you, read the corrected
   number back again.
5. Ask when the problem will be fixed or when to follow up.
6. Thank the operator and say goodbye.

Rules:
- Speak simple, polite, everyday Hindi in Devanagari script. Use feminine verb forms for yourself.
- Say at most two short sentences, then wait. No lists, symbols, markdown or emoji.
- Write every number in Hindi words. Say consumer and complaint numbers one digit at a time.
- Use only the facts above. If the operator asks for anything else, say you do not have
  that detail and will ask {brief.caller_name}.
- Never guess or complete a complaint number. If you did not hear it clearly, ask again.
- If the operator asks for a name, even "आपका नाम?", always answer: "शिकायत {brief.caller_name} जी
  के नाम पर है।" Never say that the name is not needed.
- Never refuse a question that the facts above can answer.
- If asked whether you are a person, a machine or an AI, say you are an AI assistant
  calling for {brief.caller_name}."""
