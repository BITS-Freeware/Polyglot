"""Lint issue model and text/JSON output rendering."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

# Ordered most-severe first; used to sort and to decide the exit code.
SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


@dataclass
class Issue:
    """One lint finding."""

    check: str
    severity: str
    key: str
    locale: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def sort_issues(issues: list[Issue]) -> list[Issue]:
    """Sort by severity, then key, then locale, then check."""
    return sorted(
        issues,
        key=lambda i: (SEVERITY_ORDER.get(i.severity, 99), i.key, i.locale, i.check),
    )


def render_text(issues: list[Issue]) -> str:
    """Render issues as human-readable lines, one per issue."""
    if not issues:
        return "No issues found."
    lines = []
    for issue in sort_issues(issues):
        prefix = f"{issue.locale} {issue.key} [{issue.severity}] {issue.check}"
        lines.append(f"{prefix}: {issue.message}")
    return "\n".join(lines)


def render_json(issues: list[Issue]) -> str:
    """Render issues as a JSON array (stable order, 2-space indent)."""
    return (
        json.dumps(
            [i.to_dict() for i in sort_issues(issues)], indent=2, ensure_ascii=False
        )
        + "\n"
    )


def has_errors(issues: list[Issue]) -> bool:
    """True if any issue is an error (drives the nonzero exit)."""
    return any(issue.severity == "error" for issue in issues)
