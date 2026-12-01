"""Review workflow (M5): per-key status, coverage and diff.

A key's status in a non-source locale is derived from the lint engine so it
always matches what ``translate`` flags:

- ``missing``      -- the key has no non-empty value in that locale.
- ``needs_review`` -- the key is present but has an error-severity lint issue
  in that locale (the same gate the orchestrator uses).
- ``translated``   -- the key is present and clean.

``report`` summarizes coverage per language; ``diff`` lists, per source key,
its status and the source/target values so a reviewer sees what changed.
Both are pure: no model calls, no memory.
"""

from __future__ import annotations

from polyglot.lint.config import Config
from polyglot.lint.engine import run_checks
from polyglot.lint.model import Normalized

STATUSES = ("translated", "needs_review", "missing")


def _error_set(normalized: Normalized, config: Config | None) -> set[tuple[str, str]]:
    """Set of (locale, key) pairs with an error-severity lint issue."""
    issues = run_checks(normalized, config or Config())
    return {(issue.locale, issue.key) for issue in issues if issue.severity == "error"}


def _present(normalized: Normalized, locale: str, key: str) -> bool:
    """True if the key has at least one non-empty value in the locale."""
    return any(value for value in normalized.variants(locale, key).values())


def key_status(
    normalized: Normalized,
    locale: str,
    key: str,
    config: Config | None = None,
    errors: set[tuple[str, str]] | None = None,
) -> str:
    """Status of one key in one locale: missing / needs_review / translated."""
    if errors is None:
        errors = _error_set(normalized, config)
    if not _present(normalized, locale, key):
        return "missing"
    if (locale, key) in errors:
        return "needs_review"
    return "translated"


def _counts(normalized: Normalized, locale: str, errors: set[tuple[str, str]]) -> dict:
    """Per-status counts plus total and coverage percentage for one locale."""
    counts = {"translated": 0, "needs_review": 0, "missing": 0}
    for key in normalized:
        counts[key_status(normalized, locale, key, errors=errors)] += 1
    total = len(normalized.keys())
    counts["total"] = total
    counts["coverage"] = round(100.0 * counts["translated"] / total) if total else 0
    return counts


def coverage(normalized: Normalized, locale: str, config: Config | None = None) -> dict:
    """Coverage summary for one locale."""
    return _counts(normalized, locale, _error_set(normalized, config))


def report(normalized: Normalized, config: Config | None = None) -> dict:
    """Coverage summary for every non-source locale present in the set."""
    errors = _error_set(normalized, config)
    return {
        locale: _counts(normalized, locale, errors)
        for locale in normalized.locales()
        if locale != normalized.source_locale
    }


def diff(
    normalized: Normalized, locale: str, config: Config | None = None
) -> list[dict]:
    """Per source key: status, source value and target value in one locale."""
    errors = _error_set(normalized, config)
    rows = []
    for key in normalized:
        rows.append(
            {
                "key": key,
                "status": key_status(normalized, locale, key, errors=errors),
                "source": normalized.value(normalized.source_locale, key, "") or "",
                "target": normalized.value(locale, key, "") or "",
            }
        )
    return rows
