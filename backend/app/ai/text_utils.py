"""Shared text preprocessing utilities used by the parser and matcher."""
from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "for", "on", "with",
    "is", "are", "was", "were", "be", "been", "being", "at", "by", "from",
    "as", "that", "this", "it", "its", "we", "you", "your", "our", "will",
    "should", "must", "have", "has", "had", "do", "does", "did", "not",
    "able", "etc", "e.g", "i.e", "including", "include", "using", "use",
    "plus", "strong", "good", "excellent", "years", "year", "work",
    "working", "experience", "role", "job", "candidate", "requirements",
    "responsibilities", "preferred", "required", "knowledge", "understanding",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Loose phone-candidate pattern; the digit-count filter below does the real work.
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{6,18}\d")
URL_RE = re.compile(r"https?://\S+|www\.\S+")


def normalize_skill(name: str) -> str:
    """Canonical form used for de-duplicating skill names."""
    return re.sub(r"\s+", " ", name.strip().lower())


def clean_text(text: str) -> str:
    """Lowercase, strip URLs, collapse whitespace."""
    text = URL_RE.sub(" ", text or "")
    text = text.lower()
    text = re.sub(r"[^a-z0-9+#.\-/ ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> list[str]:
    """Tokenize cleaned text and drop stopwords / very short tokens."""
    tokens = clean_text(text).split(" ")
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def extract_emails(text: str) -> list[str]:
    return sorted(set(EMAIL_RE.findall(text or "")))


def extract_phones(text: str) -> list[str]:
    """Find phone-number-like strings; keep 9-14 digit candidates.

    The lower bound avoids date ranges like '2020-2024' (8 digits).
    """
    found = []
    for match in PHONE_RE.findall(text or ""):
        digits = re.sub(r"\D", "", match)
        if 9 <= len(digits) <= 14:
            found.append(match.strip(" .-"))
    return sorted(set(found))


def extract_urls(text: str) -> list[str]:
    return sorted(set(URL_RE.findall(text or "")))


YEARS_EXP_RE = re.compile(
    r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:hands[- ]on\s+)?experience",
    re.IGNORECASE,
)


def extract_years_of_experience(text: str) -> float:
    """Best-effort extraction of total experience from resume text."""
    matches = YEARS_EXP_RE.findall(text or "")
    return max((float(m) for m in matches), default=0.0)