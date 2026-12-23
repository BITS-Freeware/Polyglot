"""Review workflow: per-key status, coverage, and diff.

A key's status in a target locale comes from the checks, so it always
matches what ``translate`` accepts:

- ``missing``      -- the key has no text in that locale.
- ``needs_review`` -- it has one with an error, or that a person marked for
  review in the catalog.
- ``translated``   -- it has one without errors.
"""

from __future__ import annotations

from typing import Any

from polyglot import labels
from polyglot.lint.config import Config
from polyglot.lint.engine import run_checks
from polyglot.lint.model import Normalized

STATUSES = ("translated", "needs_review", "missing")


def statuses(normalized: Normalized, config: Config) -> dict[str, dict[str, str]]:
    """locale -> key -> status, for every target locale."""
    flagged = set(normalized.marked)
    for issue in run_checks(normalized, config):
        if issue.severity == "error":
            flagged.add((issue.locale, issue.key))
    out: dict[str, dict[str, str]] = {}
    for locale in normalized.targets():
        out[locale] = {}
        for key in normalized:
            if not normalized.filled(locale, key):
                out[locale][key] = "missing"
            elif (locale, key) in flagged:
                out[locale][key] = "needs_review"
            else:
                out[locale][key] = "translated"
    return out


def report(normalized: Normalized, config: Config) -> dict[str, dict[str, int]]:
    """Counts per status, the total, and the coverage of each target locale."""
    out = {}
    for locale, by_key in statuses(normalized, config).items():
        counts = {name: 0 for name in STATUSES}
        for status in by_key.values():
            counts[status] += 1
        total = len(by_key)
        # Round down: 100% means that nothing is left.
        coverage = 100 * counts["translated"] // total if total else 100
        out[locale] = {**counts, "total": total, "coverage": coverage}
    return out


def diff(normalized: Normalized, locale: str, config: Config) -> list[dict[str, Any]]:
    """Per source key: its status, and the texts to compare by label."""
    rows = []
    source = normalized.source_locale
    status = statuses(normalized, config).get(locale, {})
    for key in normalized:
        mine = normalized.filled(source, key)
        theirs = normalized.filled(locale, key)
        variants = []
        for label in theirs or mine:
            like = labels.counterpart(label, mine)
            variants.append(
                {
                    "variant": label,
                    "source": mine[like] if like is not None else "",
                    "target": theirs.get(label, ""),
                }
            )
        rows.append(
            {
                "key": key,
                "status": status.get(key, "missing"),
                "source": normalized.text(source, key),
                "target": normalized.text(locale, key),
                "variants": variants if any(v["variant"] for v in variants) else [],
            }
        )
    return rows
