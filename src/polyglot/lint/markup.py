"""Markup check: a translation keeps the markup of its source.

It must have as many links and the same tags, or the app shows a link that
leads nowhere or raw markup, so those are errors. Bold and code spans that
were added or dropped are warnings. A marker without its partner is an error
when the source has them all in pairs.

Single ``*`` and ``_`` aren't checked: they are ambiguous with bullets,
products, and names.
"""

from __future__ import annotations

import re
from collections import Counter

from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized

_LINK = re.compile(r"\[[^\[\]]*\]\([^()\s]*(?:\([^()\s]*\)[^()\s]*)*\)")
_LABEL_APART = re.compile(r"\[[^\[\]]*\]\s+\((?=[^()\s]*[/:#@])[^()\s]*\)")
_TAG = re.compile(r"<(/?[A-Za-z][A-Za-z0-9-]*)(?:\s[^<>]*)?/?>")
_PAIRS = {"**": "bold", "`": "code"}


def check_markup(normalized: Normalized) -> list[Issue]:
    """Report translations whose markup differs from the source."""
    issues: list[Issue] = []
    for pair in normalized.pairs():
        for severity, message in _differences(pair.value, pair.source):
            issues.append(
                Issue("markup", severity, pair.key, pair.locale, message, pair.label)
            )
    source = normalized.source_locale
    for key in normalized:
        for label, value in normalized.filled(source, key).items():
            for severity, message in _own_problems(value):
                issues.append(Issue("markup", severity, key, source, message, label))
    return issues


def _has_broken_link(value: str) -> bool:
    is_open = value.rfind("](") > value.rfind(")")
    return is_open or _LABEL_APART.search(value) is not None


def _own_problems(value: str) -> list[tuple[str, str]]:
    found = []
    if value.count("**") % 2:
        found.append(("error", "unbalanced ** (bold)"))
    if _has_broken_link(value):
        found.append(("error", "a link label is apart from its (target)"))
    return found


def _differences(value: str, source: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for mark, name in _PAIRS.items():
        mine, theirs = value.count(mark), source.count(mark)
        if mark == "`" and not theirs:
            continue  # some languages use it as an apostrophe
        if mine % 2 and not theirs % 2:
            found.append(("error", f"unbalanced {mark} ({name})"))
        elif mine // 2 != theirs // 2:
            message = f"{mine // 2} {name} spans, and {theirs // 2} in the source"
            found.append(("warning", message))
    mine, theirs = len(_LINK.findall(value)), len(_LINK.findall(source))
    if mine != theirs:
        found.append(("error", f"{mine} links, and {theirs} in the source"))
    elif _has_broken_link(value) and not _has_broken_link(source):
        found.append(("error", "a link label is apart from its (target)"))
    tags = Counter(_TAG.findall(value))
    wanted = Counter(_TAG.findall(source))
    for tag in sorted((wanted - tags).keys()):
        found.append(("error", f"<{tag}> is missing"))
    for tag in sorted((tags - wanted).keys()):
        found.append(("error", f"<{tag}> is not in the source"))
    return found
