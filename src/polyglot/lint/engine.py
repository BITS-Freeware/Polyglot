"""Lint engine: run all checks over a normalized string set."""

from __future__ import annotations

from polyglot.lint.config import Config
from polyglot.lint.glossary import check_glossary
from polyglot.lint.issue import Issue, sort_issues
from polyglot.lint.length import check_length
from polyglot.lint.markup import check_markup
from polyglot.lint.missing import check_missing
from polyglot.lint.model import Normalized
from polyglot.lint.placeholders import check_placeholders
from polyglot.lint.plural import check_plural
from polyglot.lint.whitespace import check_whitespace


def run_checks(normalized: Normalized, config: Config) -> list[Issue]:
    """Run every check and return the sorted list of issues."""
    return sort_issues(
        [
            *check_missing(normalized),
            *check_placeholders(normalized),
            *check_plural(normalized),
            *check_markup(normalized),
            *check_whitespace(normalized),
            *check_length(normalized, config),
            *check_glossary(normalized, config),
        ]
    )
