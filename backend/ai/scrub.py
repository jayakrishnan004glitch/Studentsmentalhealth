"""Removes direct identifiers from text before it leaves our servers (LLM call).

Conservative patterns for an Indian college context. The stored chat keeps
the student's original words; only the copy sent to the AI provider is
scrubbed.
"""

import re

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    # KTU register numbers, e.g. MGP21CS045 (3 letters, 2 digits, 2-3 letters, 3 digits)
    (re.compile(r"\b[A-Z]{3}\d{2}[A-Z]{2,3}\d{3}[A-Z]?\b", re.IGNORECASE), "[register-no]"),
    # Aadhaar: 12 digits, optionally grouped 4-4-4
    (re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b"), "[id-number]"),
    # Indian mobile numbers, optional +91 / 0 prefix
    (re.compile(r"(?<!\d)(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)"), "[phone]"),
)


def scrub(text: str) -> str:
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text
