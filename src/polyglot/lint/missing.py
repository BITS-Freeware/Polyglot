"""Missing and stale translation checks.

A key is *missing* in a locale when the source locale has it but the locale
does not. A key is *stale* when a locale has a value the source no longer
has (an extra key).
"""

from __future__ import annotations

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def check_missing(normalized: Normalized) -> list[Issue]:
    """Report keys missing from non-source locales and stale extras."""
    issues: list[Issue] = []
    source = normalized.source_locale
    source_keys = set(normalized.keys())
    for locale in normalized.locales():
        if locale == source:
            continue
        locale_keys = set(normalized.values.get(locale, {}).keys())
        for key in sorted(source_keys - locale_keys):
            issues.append(
                Issue(
                    check="missing",
                    severity="error",
                    key=key,
                    locale=locale,
                    message=f"key is present in {source} but missing in {locale}",
                )
            )
        for key in sorted(locale_keys - source_keys):
            issues.append(
                Issue(
                    check="stale",
                    severity="warning",
                    key=key,
                    locale=locale,
                    message=f"key is not present in {source} (stale)",
                )
            )
    return issues
