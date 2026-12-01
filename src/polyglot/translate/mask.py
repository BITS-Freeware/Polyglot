"""Placeholder masking for translation.

Before sending a string to a model, its placeholders are replaced with
unambiguous tokens (``⟦0⟧``, ``⟦1⟧``, ...) so the model cannot drop,
reorder or corrupt them. After the model responds, the tokens are swapped
back for the original placeholders.

The tokens use mathematical white square brackets (U+27E6 / U+27E7), which
do not appear in normal app strings.
"""

from __future__ import annotations

from polyglot.lint.placeholders import _NAMED, _POSITIONAL, extract_placeholders

_OPEN = "⟦"
_CLOSE = "⟧"


def _token(index: int) -> str:
    return f"{_OPEN}{index}{_CLOSE}"


def _spans(text: str) -> list[tuple[int, int]]:
    """(start, end) spans of every placeholder, in source order."""
    spans: list[tuple[int, int]] = []
    for regex in (_NAMED, _POSITIONAL):
        for m in regex.finditer(text):
            spans.append((m.start(), m.end()))
    spans.sort()
    return spans


def mask(text: str) -> tuple[str, list[str]]:
    """Replace each placeholder with a token.

    Returns the masked text and the list of original placeholders in the
    order their tokens appear (index 0, 1, ...).
    """
    spans = _spans(text)
    if not spans:
        return text, []
    placeholders = extract_placeholders(text)
    # spans and placeholders are both in source order, so they align 1:1.
    result = text
    for index, (start, end) in reversed(list(enumerate(spans))):
        result = result[:start] + _token(index) + result[end:]
    return result, placeholders


def unmask(masked: str, placeholders: list[str]) -> str:
    """Swap the tokens back for the original placeholders."""
    result = masked
    for index, placeholder in enumerate(placeholders):
        result = result.replace(_token(index), placeholder)
    return result
