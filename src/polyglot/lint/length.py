"""Per-key length limit check.

A value longer than its configured limit is a warning: a long translation
is not wrong, but the UI will usually clip it.
"""

from __future__ import annotations

import unicodedata

from polyglot.lint.config import Config
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized

_JOINER = "\u200d"


def length(text: str) -> int:
    """How many characters a reader sees.

    Combining marks, joined emoji, skin tones, and the second half of a flag
    belong to the character before them.
    """
    count = 0
    previous = ""
    half_flag = False
    for ch in text:
        is_flag = "\U0001f1e6" <= ch <= "\U0001f1ff"
        joins = (
            unicodedata.category(ch) in ("Mn", "Me", "Cf")
            or "\U0001f3fb" <= ch <= "\U0001f3ff"
            or previous == _JOINER
            or (is_flag and half_flag)
        )
        half_flag = is_flag and not half_flag
        previous = ch
        count += not joins
    return count


def check_length(normalized: Normalized, config: Config) -> list[Issue]:
    """Report values that exceed their configured length limit."""
    issues: list[Issue] = []
    for locale in normalized.locales():
        for key, variants in normalized.values[locale].items():
            limit = config.limit_for(key)
            if limit is None:
                continue
            for label, value in variants.items():
                size = length(value)
                if size > limit:
                    message = f"{size} characters, and the limit is {limit}"
                    issues.append(
                        Issue("length", "warning", key, locale, message, label)
                    )
    return issues
