"""Missing, stale, and duplicate key checks.

A key is *missing* in a locale when the source has a text for it but the
locale does not. A key is *stale* when a locale has it and the source no
longer does, or when a catalog marks it as no longer in the code.
"""

from __future__ import annotations

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def check_missing(normalized: Normalized) -> list[Issue]:
    """Report keys missing from non-source locales, and stale extras."""
    issues: list[Issue] = []
    source = normalized.source_locale
    for locale in normalized.targets():
        for key in normalized:
            if not normalized.filled(locale, key):
                message = f"key is present in {source} but missing in {locale}"
                issues.append(Issue("missing", "error", key, locale, message))
        for key in normalized.values[locale]:
            if key not in normalized.values.get(source, {}):
                message = f"key is not present in {source} (stale)"
                issues.append(Issue("stale", "warning", key, locale, message))
    for key in normalized.unused:
        message = "the code no longer uses this key (stale)"
        issues.append(Issue("stale", "warning", key, source, message))
    for locale, key in normalized.duplicates:
        message = "key has more than one entry; apps use the last"
        issues.append(Issue("duplicate", "warning", key, locale, message))
    return issues
