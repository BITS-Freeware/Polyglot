"""Glossary term check.

For each glossary term, if the source value contains the term (case
insensitive), then every non-source locale must contain the term's required
rendering for that locale (case insensitive). A translation that drops or
mistranslates a glossary term is flagged.
"""

from __future__ import annotations

from polyglot.lint.config import Config
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def _contains(haystack: str, needle: str) -> bool:
    return needle.lower() in haystack.lower()


def check_glossary(normalized: Normalized, config: Config) -> list[Issue]:
    """Report translations that drop or mistranslate a glossary term."""
    issues: list[Issue] = []
    source = normalized.source_locale
    for key in normalized:
        source_value = normalized.value(source, key)
        if source_value is None:
            continue
        for term in config.glossary:
            if not _contains(source_value, term.term):
                continue  # term not present in source, nothing to enforce
            for locale in normalized.locales():
                if locale == source:
                    continue
                value = normalized.value(locale, key)
                if value is None:
                    continue
                required = term.required(locale)
                if not _contains(value, required):
                    issues.append(
                        Issue(
                            check="glossary",
                            severity="error",
                            key=key,
                            locale=locale,
                            message=(
                                f"glossary term {term.term!r} must render as "
                                f"{required!r} in {locale}"
                            ),
                        )
                    )
    return issues
