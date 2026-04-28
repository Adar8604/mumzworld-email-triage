from __future__ import annotations

import re
from .schemas import Language

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
LATIN_RE = re.compile(r"[A-Za-z]")
DIGIT_RE = re.compile(r"\d")


def detect_language(text: str) -> Language:
    """
    Lightweight language detection for:
    EN / AR / MIXED / UNKNOWN

    Improvements:
    - Arabic + numbers stays AR
    - Mixed Arabic + English becomes MIXED
    - Gibberish like 'zzzz qqqq 1234' becomes UNKNOWN
    - Numbers alone become UNKNOWN
    """

    text = (text or "").strip()

    if len(text) < 3:
        return Language.UNKNOWN

    arabic_count = len(ARABIC_RE.findall(text))
    latin_count = len(LATIN_RE.findall(text))
    digit_count = len(DIGIT_RE.findall(text))

    words = text.lower().split()

    # ------------------------------------------------
    # Arabic + English → possible MIXED
    # ------------------------------------------------
    if arabic_count and latin_count:
        if min(arabic_count, latin_count) >= 3:
            return Language.MIXED
        return Language.AR if arabic_count > latin_count else Language.EN

    # ------------------------------------------------
    # Arabic + numbers → still AR
    # Example: "طلبي رقم 7788"
    # ------------------------------------------------
    if arabic_count and not latin_count:
        return Language.AR

    # ------------------------------------------------
    # English-only text
    # Need gibberish detection here
    # Example: "zzzz qqqq 1234" → UNKNOWN
    # ------------------------------------------------
    if latin_count and not arabic_count:
        # Remove pure numeric tokens before gibberish check
        text_words = [word for word in words if not word.isdigit()]

        # Short nonsense text → likely gibberish
        if len(text_words) <= 2 and all(len(word) <= 4 for word in text_words):
            return Language.UNKNOWN

        return Language.EN if len(text) >= 4 else Language.UNKNOWN

    # ------------------------------------------------
    # Only numbers / symbols
    # ------------------------------------------------
    if digit_count and not arabic_count and not latin_count:
        return Language.UNKNOWN

    return Language.UNKNOWN