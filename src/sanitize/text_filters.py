"""Review text filters: emoji strip, min word count, English-only keep."""

from __future__ import annotations

import re
import unicodedata

# Broad emoji / pictograph coverage (no third-party emoji package).
_EMOJI_RE = re.compile(
    "["
    "\U0001F1E0-\U0001F1FF"  # flags
    "\U0001F300-\U0001F5FF"  # symbols & pictographs
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F680-\U0001F6FF"  # transport
    "\U0001F700-\U0001F77F"  # alchemical
    "\U0001F780-\U0001F7FF"  # geometric
    "\U0001F800-\U0001F8FF"  # arrows
    "\U0001F900-\U0001F9FF"  # supplemental
    "\U0001FA00-\U0001FAFF"  # extended-A
    "\U00002700-\U000027BF"  # dingbats
    "\U00002600-\U000026FF"  # misc symbols
    "\U00002300-\U000023FF"  # misc technical (incl. some emoji)
    "\U00002B00-\U00002BFF"  # misc symbols and arrows
    "\U0000200D"  # ZWJ
    "\U0000FE0E-\U0000FE0F"  # variation selectors
    "\U000020E3"  # combining enclosing keycap
    "]+",
    flags=re.UNICODE,
)

_WORD_RE = re.compile(r"\b\w+\b", flags=re.UNICODE)

# Common English cues (function words + review vernacular).
_ENGLISH_CUES = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "to",
        "of",
        "in",
        "on",
        "for",
        "with",
        "as",
        "at",
        "by",
        "from",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "am",
        "i",
        "my",
        "me",
        "we",
        "our",
        "you",
        "your",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "not",
        "no",
        "yes",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "can",
        "could",
        "will",
        "would",
        "should",
        "very",
        "so",
        "too",
        "just",
        "only",
        "also",
        "than",
        "then",
        "when",
        "after",
        "before",
        "about",
        "into",
        "over",
        "again",
        "app",
        "good",
        "bad",
        "best",
        "worst",
        "please",
        "thanks",
        "thank",
        "issue",
        "problem",
        "support",
        "update",
        "still",
        "never",
        "always",
        "time",
        "money",
        "account",
        "working",
        "works",
        "doesnt",
        "don't",
        "cant",
        "can't",
    }
)

# Scripts that indicate a non-English primary language for Groww reviews.
_NON_LATIN_LETTER_RE = re.compile(
    "["
    "\u0900-\u097F"  # Devanagari (Hindi/Marathi)
    "\u0980-\u09FF"  # Bengali
    "\u0A00-\u0A7F"  # Gurmukhi
    "\u0A80-\u0AFF"  # Gujarati
    "\u0B00-\u0B7F"  # Oriya
    "\u0B80-\u0BFF"  # Tamil
    "\u0C00-\u0C7F"  # Telugu
    "\u0C80-\u0CFF"  # Kannada
    "\u0D00-\u0D7F"  # Malayalam
    "\u0600-\u06FF"  # Arabic
    "\u0750-\u077F"
    "\u4E00-\u9FFF"  # CJK
    "\u3040-\u30FF"  # Hiragana/Katakana
    "\uAC00-\uD7AF"  # Hangul
    "\u0400-\u04FF"  # Cyrillic
    "]+",
    flags=re.UNICODE,
)


def strip_emojis(value: str | None) -> tuple[str, bool]:
    """Remove emoji / pictographs; return (cleaned_text, removed_any)."""
    if not value:
        return "", False

    removed = False
    text, n = _EMOJI_RE.subn(" ", value)
    if n:
        removed = True

    cleaned_chars: list[str] = []
    for ch in text:
        # Drop leftover symbol-like chars (So) that are emoji-adjacent.
        if unicodedata.category(ch) == "So" and ord(ch) > 0x2122:
            removed = True
            continue
        cleaned_chars.append(ch)
    text = "".join(cleaned_chars)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r" *\n *", "\n", text).strip()
    return text, removed


def count_words(text: str) -> int:
    """Count whitespace/unicode word tokens."""
    if not text:
        return 0
    return len(_WORD_RE.findall(text))


def is_too_short(text: str, min_words: int = 8) -> bool:
    return count_words(text) < min_words


def is_english(text: str) -> bool:
    """Heuristic English keep-check (no external language model).

    - Rejects reviews with substantial non-Latin script (Hindi, Tamil, etc.).
    - Keeps Latin-script reviews that look like English / Hinglish usable for theming.
    """
    if not text or not text.strip():
        return False

    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False

    non_latin = _NON_LATIN_LETTER_RE.findall(text)
    non_latin_chars = sum(len(chunk) for chunk in non_latin)
    if non_latin_chars / max(len(letters), 1) > 0.08:
        return False

    latin_letters = sum(1 for ch in letters if "a" <= ch.lower() <= "z")
    if latin_letters / len(letters) < 0.85:
        return False

    tokens = [t.casefold() for t in _WORD_RE.findall(text)]
    if not tokens:
        return False

    cue_hits = sum(1 for t in tokens if t in _ENGLISH_CUES)
    # Short Latin spam with no English cues → drop; normal reviews usually hit cues.
    if cue_hits >= 1:
        return True
    # Longer product jargon (KYC, UPI, SIP) without stopwords — allow if mostly Latin.
    return len(tokens) >= 8 and latin_letters / len(letters) >= 0.95
