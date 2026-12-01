"""Placeholder extraction and mismatch checking.

Placeholders are the tokens a translation must preserve: ``%@``, ``%1$d``,
``%lld`` and ``{name}``. A translation is wrong when it drops, adds or
reorders a placeholder relative to the source.
"""

from __future__ import annotations

import re

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized

# Ordered named placeholders: {name}
_NAMED = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
# Ordered positional/width specifiers: %1$d, %1$@, %d, %lld, %1$lld, %@ ...
# A % preceded by a digit is a literal percent sign (e.g. "100% sure"), not a
# placeholder, so it is excluded.
_POSITIONAL = re.compile(
    r"(?<!\d)%(\d+\$)?[-+ 0#]*(\d+)?([hlL]{1,2})?[@dDiuUxXoOfeEgGaAcCsSpPnN]"
)


def extract_placeholders(text: str) -> list[str]:
    """Return the ordered list of placeholders in a string.

    Each placeholder is a canonical token: ``%@``, ``%1$d``, ``%lld`` or
    ``{name}``. Named and positional tokens are both kept, in source order.
    """
    found: list[tuple[int, str]] = []
    for m in _NAMED.finditer(text):
        found.append((m.start(), m.group(0)))
    for m in _POSITIONAL.finditer(text):
        found.append((m.start(), m.group(0)))
    found.sort(key=lambda pair: pair[0])
    return [token for _, token in found]


def check_placeholders(normalized: Normalized) -> list[Issue]:
    """Compare placeholders of each translation against the source."""
    issues: list[Issue] = []
    source = normalized.source_locale
    for key in normalized:
        source_value = normalized.value(source, key)
        if source_value is None:
            continue
        source_ph = extract_placeholders(source_value)
        for locale in normalized.locales():
            if locale == source:
                continue
            value = normalized.value(locale, key)
            if value is None:
                continue
            if extract_placeholders(value) != source_ph:
                issues.append(
                    Issue(
                        check="placeholder",
                        severity="error",
                        key=key,
                        locale=locale,
                        message=(
                            f"placeholders {extract_placeholders(value)!r} do not "
                            f"match source {source_ph!r}"
                        ),
                    )
                )
    return issues
