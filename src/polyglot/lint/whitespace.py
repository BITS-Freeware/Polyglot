"""Leading and trailing whitespace check.

A value that starts or ends with whitespace is usually a mistake in a UI
string, so it is flagged. This is a warning, not an error, because some
strings intentionally carry surrounding space.
"""

from __future__ import annotations

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def check_whitespace(normalized: Normalized) -> list[Issue]:
    """Report values with leading or trailing whitespace."""
    issues: list[Issue] = []
    for locale in normalized.locales():
        for key, variants in normalized.values.get(locale, {}).items():
            for label, value in variants.items():
                if value != value.strip():
                    where = label if label else "base"
                    issues.append(
                        Issue(
                            check="whitespace",
                            severity="warning",
                            key=key,
                            locale=locale,
                            message=f"{where} value has leading or trailing whitespace",
                        )
                    )
    return issues
