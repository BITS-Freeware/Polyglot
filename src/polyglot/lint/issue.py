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
    # The variant, such as "plural:one"; empty for the string itself.
    variant: str = ""
    # The file that has the string, or should have it.
    file: str = ""

    def to_dict(self) -> dict:
        """The finding as JSON has it."""
        return asdict(self)


def sort_issues(issues: list[Issue]) -> list[Issue]:
    """Sort by severity, then file, key, locale, variant, and check."""
    return sorted(
        issues,
        key=lambda i: (
            SEVERITY_ORDER.get(i.severity, 99),
            i.file,
            i.key,
            i.locale,
            i.variant,
            i.check,
        ),
    )


def render_text(issues: list[Issue]) -> str:
    """Render issues as human-readable lines, one per issue."""
    if not issues:
        return "No issues found.\n"
    lines = []
    for issue in sort_issues(issues):
        where = f"{issue.file}: " if issue.file else ""
        variant = f" ({issue.variant})" if issue.variant else ""
        # A key can hold line breaks, and each issue is one line.
        key = issue.key.replace("\r", "\\r").replace("\n", "\\n")
        lines.append(
            f"{where}{issue.locale} {key}{variant} "
            f"[{issue.severity}] {issue.check}: {issue.message}\n"
        )
    return "".join(lines)


def render_json(issues: list[Issue]) -> str:
    """Render issues as a JSON array (stable order, 2-space indent)."""
    rows = [issue.to_dict() for issue in sort_issues(issues)]
    return json.dumps(rows, indent=2, ensure_ascii=False) + "\n"


def has_errors(issues: list[Issue]) -> bool:
    """True if any issue is an error (drives the nonzero exit)."""
    return any(issue.severity == "error" for issue in issues)
