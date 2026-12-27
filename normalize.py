"""Pronunciation normalizer for Lestramenni Piper speech.

Transforms only the text sent to Piper. The on-screen document is never changed.
"""

from __future__ import annotations

import re

_IS_NOM_ONES = {
    1: "fyrsti",
    2: "annar",
    3: "þriðji",
    4: "fjórði",
    5: "fimmti",
    6: "sjötti",
    7: "sjöundi",
    8: "áttundi",
    9: "níundi",
    10: "tíundi",
    11: "ellefti",
    12: "tólfti",
    13: "þrettándi",
    14: "fjórtándi",
    15: "fimmtándi",
    16: "sextándi",
    17: "sautjándi",
    18: "átjándi",
    19: "nítjándi",
}

_IS_OBL_ONES = {
    1: "fyrsta",
    2: "annan",
    3: "þriðja",
    4: "fjórða",
    5: "fimmta",
    6: "sjötta",
    7: "sjöunda",
    8: "áttunda",
    9: "níunda",
    10: "tíunda",
    11: "ellefta",
    12: "tólfta",
    13: "þrettánda",
    14: "fjórtánda",
    15: "fimmtánda",
    16: "sextánda",
    17: "sautjánda",
    18: "átjánda",
    19: "nítjánda",
}

_IS_TENS_NOM = {
    20: "tuttugasti",
    30: "þrítugasti",
    40: "fertugasti",
    50: "fimmtugasti",
    60: "sextugasti",
    70: "sjötugasti",
    80: "áttugasti",
    90: "nítugasti",
}
_IS_TENS_OBL = {
    20: "tuttugasta",
    30: "þrítugasta",
    40: "fertugasta",
    50: "fimmtugasta",
    60: "sextugasta",
    70: "sjötugasta",
    80: "áttugasta",
    90: "nítugasta",
}


def icelandic_ordinal(n: int, case: str = "oblique") -> str | None:
    """Return a masculine Icelandic ordinal. case is 'nominative' or 'oblique'."""
    if n < 1 or n > 99:
        return None
    nom = case == "nominative"
    if n <= 19:
        return (_IS_NOM_ONES if nom else _IS_OBL_ONES)[n]
    tens = (n // 10) * 10
    ones = n % 10
    tens_word = (_IS_TENS_NOM if nom else _IS_TENS_OBL)[tens]
    if ones == 0:
        return tens_word
    ones_word = (_IS_NOM_ONES if nom else _IS_OBL_ONES)[ones]
    return f"{tens_word} og {ones_word}"


_EN_ONES = {
    1: "first",
    2: "second",
    3: "third",
    4: "fourth",
    5: "fifth",
    6: "sixth",
    7: "seventh",
    8: "eighth",
    9: "ninth",
    10: "tenth",
    11: "eleventh",
    12: "twelfth",
    13: "thirteenth",
    14: "fourteenth",
    15: "fifteenth",
    16: "sixteenth",
    17: "seventeenth",
    18: "eighteenth",
    19: "nineteenth",
}
_EN_TENS = {20: "twenty", 30: "thirty"}
_EN_TENS_ORD = {20: "twentieth", 30: "thirtieth"}


def english_ordinal(n: int) -> str | None:
    if n < 1 or n > 31:
        return None
    if n <= 19:
        return _EN_ONES[n]
    tens = (n // 10) * 10
    ones = n % 10
    if ones == 0:
        return _EN_TENS_ORD[tens]
    return f"{_EN_TENS[tens]}-{_EN_ONES[ones]}"


_IS_MONTHS = (
    "janúar|febrúar|mars|apríl|maí|júní|júlí|ágúst|september|október|nóvember|desember"
    "|jan\\.|feb\\.|mar\\.|apr\\.|ágú\\.|sept\\.|okt\\.|nóv\\.|des\\."
)

_IS_DATE = re.compile(
    rf"(?<![\d.])(?P<day>[1-9]|[12]\d|3[01])(?P<dot>\.)?(?!\d)\s+(?P<month>{_IS_MONTHS})(?!\w)",
    re.IGNORECASE,
)

_ACC_BEFORE = re.compile(
    r"(?:"
    r"\w*daginn|\w*dagin|"
    r"þann|hinn|þ\.|"
    r"frá|til|á|í|um|við|fyrir|eftir|með"
    r")\s*$",
    re.IGNORECASE,
)

_NOM_BEFORE = re.compile(
    r"(?:er|var|verður|dagurinn)\s*$",
    re.IGNORECASE,
)

_THOUSANDS = re.compile(r"(?<!\d)(\d{1,3}(?:\.\d{3})+)(?!\d)")

_GENERAL_ORD = re.compile(
    r"(?<![\d.])(?P<num>[1-9]\d?)\.(?!\d)\s+(?P<noun>[a-záðéíóúýþæö][\wáðéíóúýþæö-]*)",
)

_TIME = re.compile(
    r"\bkl\.\s*(?P<h>\d{1,2})(?:[:.](?P<m>\d{2}))?\b",
    re.IGNORECASE,
)

_ABBREV = [
    (re.compile(r"\bo\.s\.frv\.", re.IGNORECASE), "og svo framvegis"),
    (re.compile(r"\bt\.d\.", re.IGNORECASE), "til dæmis"),
    (re.compile(r"\bm\.a\.", re.IGNORECASE), "meðal annars"),
    (re.compile(r"\bo\.fl\.", re.IGNORECASE), "og fleira"),
    (re.compile(r"\bþ\.e\.", re.IGNORECASE), "það er"),
    (re.compile(r"\bkr\.", re.IGNORECASE), "krónur"),
]


def _strip_thousands(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        return m.group(1).replace(".", "")

    return _THOUSANDS.sub(repl, text)


def _expand_icelandic_abbrev(text: str) -> str:
    def time_repl(m: re.Match[str]) -> str:
        hour = str(int(m.group("h")))
        minute = m.group("m")
        if minute is None or int(minute) == 0:
            return f"klukkan {hour}"
        return f"klukkan {hour} {int(minute)}"

    text = _TIME.sub(time_repl, text)
    text = re.sub(r"\bkl\.", "klukkan", text, flags=re.IGNORECASE)
    for pattern, repl in _ABBREV:
        text = pattern.sub(repl, text)
    return text


def _date_case(text: str, start: int) -> str:
    before = text[:start]
    if _ACC_BEFORE.search(before):
        return "oblique"
    if _NOM_BEFORE.search(before):
        return "nominative"
    line_before = before.rsplit("\n", 1)[-1]
    if line_before.strip() == "":
        return "nominative"
    return "oblique"


def _replace_icelandic_dates(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        day = int(m.group("day"))
        case = _date_case(text, m.start())
        word = icelandic_ordinal(day, case)
        if not word:
            return m.group(0)
        return f"{word} {m.group('month')}"

    return _IS_DATE.sub(repl, text)


def _replace_general_ordinals(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        n = int(m.group("num"))
        word = icelandic_ordinal(n, "oblique")
        if not word:
            return m.group(0)
        return f"{word} {m.group('noun')}"

    return _GENERAL_ORD.sub(repl, text)


def normalize_icelandic(text: str) -> str:
    text = _expand_icelandic_abbrev(text)
    text = _strip_thousands(text)
    text = _replace_icelandic_dates(text)
    text = _replace_general_ordinals(text)
    return text


_EN_MONTH = (
    r"January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?"
)

_EN_MONTH_DAY = re.compile(
    rf"\b(?P<month>{_EN_MONTH})\s+(?P<day>[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\b(?!\d)",
    re.IGNORECASE,
)

_EN_DAY_MONTH = re.compile(
    rf"(?<![\d$])\b(?P<day>[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<month>{_EN_MONTH})\b",
    re.IGNORECASE,
)


def normalize_english(text: str) -> str:
    def month_day(m: re.Match[str]) -> str:
        word = english_ordinal(int(m.group("day")))
        if not word:
            return m.group(0)
        return f"{m.group('month')} {word}"

    def day_month(m: re.Match[str]) -> str:
        word = english_ordinal(int(m.group("day")))
        if not word:
            return m.group(0)
        return f"{word} of {m.group('month')}"

    text = _EN_MONTH_DAY.sub(month_day, text)
    text = _EN_DAY_MONTH.sub(day_month, text)
    return text


def normalize_for_speech(text: str, lang: str) -> str:
    if not text:
        return text
    if lang == "en" or str(lang).lower().startswith("en"):
        return normalize_english(text)
    return normalize_icelandic(text)
