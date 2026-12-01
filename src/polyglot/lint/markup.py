"""Markup and Markdown balance check.

A translation must keep the same markup as the source. We check that the
Markdown emphasis and link delimiters are *balanced* in each value:

- an even number of ``**`` (bold pairs),
- an even number of backticks (inline code spans),
- a balanced number of ``[`` and ``]`` (link labels), and every ``[label]``
  is followed by ``(target)``.

Single ``*`` is deliberately not checked: it is ambiguous with a bullet
point and would produce false positives.
"""

from __future__ import annotations

import re

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized

_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")


def _markdown_issues(value: str) -> list[str]:
    """Return a list of balance problems in a single value (empty if clean)."""
    problems: list[str] = []
    if value.count("**") % 2 != 0:
        problems.append("unbalanced ** bold markers")
    if value.count("`") % 2 != 0:
        problems.append("unbalanced ` code markers")
    open_count = value.count("[")
    close_count = value.count("]")
    if open_count != close_count:
        problems.append("unbalanced [ ] link markers")
    else:
        # Every [label] must be followed by (target).
        for m in re.finditer(r"\[([^\]]*)\]", value):
            end = m.end()
            if not value.startswith("(", end):
                problems.append(
                    f"link label {m.group(1)!r} is not followed by (target)"
                )
                break
    return problems


def check_markup(normalized: Normalized) -> list[Issue]:
    """Report values whose Markdown markup is unbalanced."""
    issues: list[Issue] = []
    for locale in normalized.locales():
        for key, variants in normalized.values.get(locale, {}).items():
            for label, value in variants.items():
                problems = _markdown_issues(value)
                if problems:
                    where = label if label else "base"
                    issues.append(
                        Issue(
                            check="markup",
                            severity="error",
                            key=key,
                            locale=locale,
                            message=f"{where} value has {problems[0]}",
                        )
                    )
    return issues
