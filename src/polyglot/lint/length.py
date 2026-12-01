"""Per-key length limit check.

A value longer than its configured limit is flagged. This is a warning,
because a long translation is not necessarily wrong, but it usually means
the UI will clip it.
"""

from __future__ import annotations

from polyglot.lint.config import Config
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def check_length(normalized: Normalized, config: Config) -> list[Issue]:
    """Report values that exceed their configured length limit."""
    issues: list[Issue] = []
    for locale in normalized.locales():
        for key, variants in normalized.values.get(locale, {}).items():
            limit = config.limit_for(key)
            if limit is None:
                continue
            for label, value in variants.items():
                if len(value) > limit:
                    where = label if label else "base"
                    issues.append(
                        Issue(
                            check="length",
                            severity="warning",
                            key=key,
                            locale=locale,
                            message=(
                                f"{where} value is {len(value)} chars, limit is {limit}"
                            ),
                        )
                    )
    return issues
