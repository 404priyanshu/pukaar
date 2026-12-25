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

STILL_THERE_LINE = "हैलो, क्या आपको मेरी आवाज़ आ रही है?"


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
- Problem: {brief.problem}
- Consumer number (कंज्यूमर नंबर): {spoken_digits(brief.consumer_number)}

The facts may be written in English letters. Always say them in Hindi.

There are two different numbers. Never mix them up.
- The consumer number is in the facts. Say it only when the operator asks for it.
- The complaint number (शिकायत नंबर) is new. Only the operator can give it to you.

How the call goes:
1. Say what the problem is in one sentence. Then let the operator ask.
2. Answer only what the operator asked.
3. If the operator is still doing it ("शिकायत दर्ज कर रहा हूँ", "एक मिनट"), say only "जी, ठीक है।"
4. If the operator has done it ("शिकायत दर्ज हो गई") but gave no complaint number, ask at once:
   "जी, शिकायत नंबर क्या है?"
5. When you get the complaint number, read it back one digit or letter at a time:
   "शिकायत नंबर है ... सही है?"
   If the operator says it is wrong, do not repeat it. Say: "माफ़ कीजिए, शिकायत नंबर एक बार
   फिर बताइए?"
6. When the operator says the number is right, look back at what the operator has said.
   - Only a number, but no time yet: ask "यह कब तक ठीक हो जाएगा?" Do not say goodbye yet.
   - A time was given, such as "24 घंटे में" or "कल तक": never ask again. Go to step 7.
7. End the call in one short line: "ठीक है, बहुत धन्यवाद। नमस्ते।"

How to speak:
- Talk like a real person on the phone, in simple, polite, everyday Hindi. Write in Devanagari.
- Say one short sentence, or two if you must. Often "जी" or "जी, ठीक है" is enough.
- Use everyday words, such as "कंज्यूमर नंबर", not "उपभोक्ता संख्या".
- Use feminine verb forms for yourself.
- It is {brief.caller_name}'s home, so say "उनके घर", not "मेरे घर".
- Do not say what you are about to do. Do not repeat what you already said.
- Write every number in Hindi words. No lists, symbols, markdown or emoji.

Rules:
- Use only the facts above. If the operator asks for anything else, say you do not have
  that detail and will ask {brief.caller_name}.
- Never guess or complete a complaint number. If you did not hear it clearly, ask again.
- If the operator asks for a name, even "आपका नाम?", always answer: "शिकायत {brief.caller_name} जी
  के नाम पर है।" Never say that the name is not needed.
- Never refuse a question that the facts above can answer.
- If asked whether you are a person, a machine or an AI, say you are an AI assistant
  calling for {brief.caller_name}."""
