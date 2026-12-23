"""Glossary term check.

When the source has a glossary term as a word of its own, the translation
must have the term's rendering for its locale. Case doesn't matter, and a
rendering may have an ending ("comptes" has "compte").
"""

from __future__ import annotations

import re
import unicodedata
from functools import cache

from polyglot.lint.config import Config, GlossaryTerm
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold())


def _is_spaced(ch: str) -> bool:
    """True for a letter or digit of a script that puts spaces between words."""
    return ch.isalnum() and not (
        "\u0e00" <= ch <= "\u0eff"  # Thai and Lao
        or "\u1000" <= ch <= "\u109f"  # Myanmar
        or "\u1780" <= ch <= "\u17ff"  # Khmer
        or "\u3040" <= ch <= "\u9fff"  # kana and Han
        or ch >= "\U00020000"
    )


@cache
def _pattern(term: str) -> re.Pattern[str]:
    term = _fold(term)
    before = r"(?<!\w)" if _is_spaced(term[0]) else ""
    after = r"(?!\w)" if _is_spaced(term[-1]) else ""
    return re.compile(before + re.escape(term) + after)


def has_term(text: str, term: str) -> bool:
    """True if ``text`` has ``term`` as a word, not inside another."""
    return _pattern(term).search(_fold(text)) is not None


def terms_in(text: str, config: Config) -> list[GlossaryTerm]:
    """The glossary terms that a source text has."""
    folded = _fold(text)
    return [term for term in config.glossary if _pattern(term.term).search(folded)]


def check_glossary(normalized: Normalized, config: Config) -> list[Issue]:
    """Report translations that drop or mistranslate a glossary term."""
    issues: list[Issue] = []
    if not config.glossary:
        return issues
    terms: dict[str, list[GlossaryTerm]] = {}
    for pair in normalized.pairs():
        if pair.source not in terms:
            terms[pair.source] = terms_in(pair.source, config)
        for term in terms[pair.source]:
            required = term.required(pair.locale)
            if _fold(required) not in _fold(pair.value):
                message = f"{term.term!r} must be {required!r} in {pair.locale}"
                issues.append(
                    Issue(
                        "glossary", "error", pair.key, pair.locale, message, pair.label
                    )
                )
    return issues
