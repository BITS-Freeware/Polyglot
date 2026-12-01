"""Lint engine: run all checks over a normalized string set."""

from __future__ import annotations

from polyglot.lint.config import Config
from polyglot.lint.glossary import check_glossary
from polyglot.lint.issue import Issue, has_errors, render_json, render_text, sort_issues
from polyglot.lint.length import check_length
from polyglot.lint.markup import check_markup
from polyglot.lint.missing import check_missing
from polyglot.lint.model import Normalized
from polyglot.lint.placeholders import check_placeholders
from polyglot.lint.plural import check_plural
from polyglot.lint.whitespace import check_whitespace


def run_checks(normalized: Normalized, config: Config) -> list[Issue]:
    """Run every check and return the sorted list of issues."""
    issues: list[Issue] = []
    issues.extend(check_missing(normalized))
    issues.extend(check_placeholders(normalized))
    issues.extend(check_plural(normalized))
    issues.extend(check_markup(normalized))
    issues.extend(check_whitespace(normalized))
    issues.extend(check_length(normalized, config))
    issues.extend(check_glossary(normalized, config))
    return sort_issues(issues)


def lint(normalized: Normalized, config: Config) -> dict:
    """Lint a normalized set and return a result dict.

    The dict has ``issues`` (sorted), ``text`` (human output), ``json``
    (machine output) and ``exit_code`` (0 clean, 1 on errors).
    """
    issues = run_checks(normalized, config)
    return {
        "issues": issues,
        "text": render_text(issues),
        "json": render_json(issues),
        "exit_code": 1 if has_errors(issues) else 0,
    }
