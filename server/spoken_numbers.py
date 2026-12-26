"""Read numbers out of spoken Hindi, Hinglish and English text.

A complaint number is only trusted if it can be found in what the operator said,
so this module turns speech into plain digits and letters that can be compared.
"""

import re
import unicodedata

from brief import HINDI_DIGITS

NUKTA = "\u093c"
BREAK = " "

# 0 to 99, in order. Alternatives for the same number are separated by "/".
_HINDI = """
शून्य/जीरो/सिफर एक दो तीन चार पांच/पाँच छह/छः/छै/छे सात आठ नौ
दस ग्यारह बारह तेरह चौदह पंद्रह/पन्द्रह सोलह सत्रह अठारह/अट्ठारह उन्नीस
बीस इक्कीस बाईस/बाइस तेईस/तेइस चौबीस पच्चीस छब्बीस सत्ताईस/सत्ताइस अट्ठाईस/अठ्ठाईस/अट्ठाइस उनतीस/उन्तीस
तीस इकतीस/इकत्तीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस/उन्तालीस
चालीस इकतालीस बयालीस तैंतालीस चौवालीस/चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास/उन्चास
पचास इक्यावन बावन तिरपन/तिरेपन चौवन/चौअन पचपन छप्पन सत्तावन अट्ठावन/अठ्ठावन उनसठ
साठ इकसठ बासठ तिरसठ/तिरेसठ चौंसठ/चौसठ पैंसठ छियासठ सड़सठ/सरसठ अड़सठ उनहत्तर
सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी/उनासी
अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी/अठासी नवासी
नब्बे इक्यानवे/इक्यानबे बानवे/बानबे तिरानवे/तिरानबे चौरानवे/चौरानबे पचानवे/पंचानवे/पचानबे छियानवे/छियानबे
सत्तानवे/सत्तानबे अट्ठानवे/अट्ठानबे निन्यानवे/निन्यानबे
"""

_ENGLISH_DIGITS = {
    "0": "zero जीरो",
    "1": "one वन",
    "2": "two टू",
    "3": "three थ्री",
    "4": "four फोर",
    "5": "five फाइव",
    "6": "six सिक्स",
    "7": "seven सेवन",
    "8": "eight एट",
    "9": "nine नाइन",
}

_ROMAN_HINDI = {
    "0": "shunya shoonya",
    "1": "ek",
    "2": "do",
    "3": "teen",
    "4": "char chaar",
    "5": "paanch panch",
    "6": "chhah chhe cheh",
    "7": "saat",
    "8": "aath",
    "9": "nau",
}

_LETTER_NAMES = {
    "A": "ए",
    "B": "बी",
    "C": "सी",
    "D": "डी",
    "E": "ई",
    "F": "एफ",
    "G": "जी",
    "H": "एच",
    "I": "आई",
    "J": "जे",
    "K": "के",
    "L": "एल",
    "M": "एम",
    "N": "एन",
    "O": "ओ",
    "P": "पी",
    "Q": "क्यू",
    "R": "आर",
    "S": "एस",
    "T": "टी",
    "U": "यू",
    "V": "वी",
    "W": "डब्ल्यू",
    "X": "एक्स",
    "Y": "वाई",
    "Z": "जेड",
}

# These letter names are also everyday words, such as "जी" for "yes" and "के" for "of".
EVERYDAY_LETTERS = {"G", "K", "A", "E"}

_REPEATS = {"डबल": 2, "double": 2, "ट्रिपल": 3, "triple": 3}

_D = r"[0-9]"
# Clock times, such as "4:30-5:00" or "10-11 बजे". They are never part of a complaint number.
_CLOCK_TIME = re.compile(
    rf"(?<!{_D}){_D}{{1,2}}:{_D}{{2}}(?!{_D})"
    rf"|(?<!{_D}){_D}{{1,2}}(\s*[-–]\s*{_D}{{1,2}})?(?=\s*(बजे|baje|am|pm)(?!\w))"
)


def _simple_words(words: str) -> str:
    return "|".join(sorted({simplify(word) for word in words.split()}, key=len, reverse=True))


def simplify(text: str) -> str:
    """Remove spelling differences that do not change the word."""
    text = unicodedata.normalize("NFD", text).replace(NUKTA, "")
    return unicodedata.normalize("NFC", text).replace("ँ", "ं").lower()


def _word_table() -> dict[str, str]:
    table: dict[str, str] = {}
    for value, names in enumerate(_HINDI.split()):
        for name in names.split("/"):
            table[simplify(name)] = str(value)
    for source in (_ENGLISH_DIGITS, _ROMAN_HINDI, _LETTER_NAMES):
        for value, names in source.items():
            for name in names.split():
                table[simplify(name)] = value
    return table


NUMBER_WORDS = _word_table()
# Words in the other Indian scripts are only breaks between numbers.
_TOKEN = re.compile(r"[0-9]+|[a-z]+|[\u0900-\u0963\u0970-\u097f]+|[\u0980-\u0d7f]+|[।.?!]")

# Here "एक" means "a" or "once", not the digit 1.
_NOT_A_DIGIT = re.compile(r"\b(एक|ek) (बार|मिनट|सेकंड|और|baar|bar|minute|min|second|aur)(?!\w)")


# A length of time, such as "24 घंटे" or "दो से तीन दिन". Said right after a complaint number,
# it would look like the end of that number.
_UNITS = _simple_words(
    "घंटे घंटों घंटा घण्टे घण्टों दिन दिनों हफ्ते हफ़्ते सप्ताह महीने मिनट "
    "ghante ghanton ghanta din dino hafte hours hour days day weeks week minutes minute"
)
_COUNT = rf"(?:[0-9]{{1,3}}|{'|'.join(sorted(NUMBER_WORDS, key=len, reverse=True))})"
_TIME_SPAN = re.compile(
    rf"(?<![\w\u0900-\u0963])(?:{_COUNT}\s*(?:से|या|to|se|-|–)\s*)?{_COUNT}\s*(?:{_UNITS})"
    rf"(?![\w\u0900-\u0963])"
)


def to_ascii_digits(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)


def without_time_spans(text: str) -> str:
    """Drop "24 घंटे", so that "4572, 24 घंटे में" is not read as 457224."""
    return _TIME_SPAN.sub(".", to_ascii_digits(simplify(text)))


def spoken_stream(text: str) -> str:
    """Turn speech into digits and letters. Any other word becomes a break.

    "नंबर है चार पाँच डबल सात" becomes " 4577".
    """
    out: list[str] = []
    repeat = 1
    text = to_ascii_digits(simplify(text))
    text = _CLOCK_TIME.sub(".", _NOT_A_DIGIT.sub(".", text))
    for token in _TOKEN.findall(text):
        if token in _REPEATS:
            repeat = _REPEATS[token]
            continue
        if token[0].isdigit():
            value = token
        elif token in NUMBER_WORDS:
            value = NUMBER_WORDS[token]
        elif token.isascii() and token.isalpha() and len(token) <= 4 and token not in _COMMON_ROMAN:
            value = token.upper()
        else:
            value = BREAK
        if repeat > 1 and value != BREAK:
            value = value[0] * repeat + value[1:]
        repeat = 1
        out.append(value)
    return re.sub(r" +", BREAK, "".join(out))


# Short Hinglish and English words that are not spelled-out letters.
_COMMON_ROMAN = set(
    "hai haan han ha ji nahi nhi aap ka ki ke ko se me mein aur to toh ye yeh wo woh is it the "
    "a an and no yes ok okay your my for of in on sir so hoga hogi kal aaj tak note kar lo den "
    "id ref tha thi the bhi hi main mera meri".split()
)


def spoken_characters(number: str) -> str:
    """Turn "BL45" into "बी, एल, चार, पाँच" so the voice reads one character at a time."""
    return ", ".join(_LETTER_NAMES.get(c) or HINDI_DIGITS[c] for c in clean_number(number))


def clean_number(number: str) -> str:
    """Drop spaces and punctuation from a written complaint number."""
    return re.sub(r"[^0-9A-Z]", "", to_ascii_digits(number).upper())


def contains_number(text: str, number: str) -> bool:
    """True if the whole number was said, not just a piece of a longer one."""
    wanted = clean_number(number)
    if not wanted:
        return False
    stream = spoken_stream(without_time_spans(text))
    start = stream.find(wanted)
    while start != -1:
        before = stream[start - 1] if start else BREAK
        end = start + len(wanted)
        after = stream[end] if end < len(stream) else BREAK
        if _is_edge(before) and _is_edge(after):
            return True
        start = stream.find(wanted, start + 1)
    return False


def contains_typed_number(text: str, number: str) -> bool:
    """True if the user typed these digits as one whole number.

    Speech needs the strict check above, because letters can be spelled out. In typed text,
    the words around a number, as in "Amit 4021778536, Flat 12", are not part of it.
    """
    digits = clean_number(number)
    if not digits.isdigit():
        return False
    typed = r"[ -]?".join(digits)
    whole = rf"(?<![0-9A-Za-z])(?<![0-9][ -]){typed}(?![ -]?[0-9])(?![A-Za-z])"
    return re.search(whole, to_ascii_digits(text)) is not None


def _is_edge(character: str) -> bool:
    return character == BREAK or character in EVERYDAY_LETTERS
