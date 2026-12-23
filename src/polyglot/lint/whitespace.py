"""Whitespace check: a translation begins and ends as its source does.

A space at the end of ``"Name: "`` is there for the text that follows, so
the source decides. A difference is a warning.
"""

from __future__ import annotations

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def edges(value: str) -> tuple[str, str]:
    """The whitespace before and after a text."""
    text = value.strip()
    start = value.index(text)
    return value[:start], value[start + len(text) :]


def check_whitespace(normalized: Normalized) -> list[Issue]:
    """Report translations with other leading or trailing whitespace."""
    issues: list[Issue] = []
    for pair in normalized.pairs():
        for name, mine, theirs in zip(
            ("leading", "trailing"), edges(pair.value), edges(pair.source), strict=True
        ):
            if mine != theirs:
                message = f"{name} whitespace is {mine!r}, and {theirs!r} in the source"
                issues.append(
                    Issue(
                        "whitespace",
                        "warning",
                        pair.key,
                        pair.locale,
                        message,
                        pair.label,
                    )
                )
    return issues
