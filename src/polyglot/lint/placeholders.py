"""Placeholder extraction and mismatch checking.

A translation must take the same arguments as its source: a missing one
loses information, and one of another type can crash the app. The order may
change when the placeholders have numbers (``%2$@ %1$@``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from polyglot import labels
from polyglot.cldr import plurals
from polyglot.lint.issue import Issue
from polyglot.lint.model import Normalized, Pair, Variables

_TOKEN = re.compile(
    r"""
    (?P<name> \{\{\s*[\w.-]+\s*\}\} | [$%]?\{[\w.-]+\} | %\([\w.-]+\)[sdifr]
            | %arg(?![A-Za-z]) )
    | (?P<percent> %% )
    | % (?: (?P<number>\d+) \$ )?
      (?: \#@ (?P<variable>[^@\s]+) @
        | (?P<flags>[-+0\#']*) (?P<width>\d+|\*)? (?:\.(?P<precision>\d+|\*)?)?
          (?P<length>hh|h|ll|l|q|L|z|t|j)? (?P<conversion>[@dDiuUxXoOfFeEgGaAcCsSp])
      )
    """,
    re.VERBOSE,
)
_NAMES = {
    "int32": "a 32-bit integer",
    "int64": "a 64-bit integer",
    "float": "a floating-point number",
    "object": "an object (%@)",
}


@dataclass(frozen=True)
class Placeholder:
    """One placeholder in a string."""

    text: str
    start: int
    end: int
    # "name" ({count}, %arg), "percent" (%%), "variable" (%#@files@),
    # or "argument" (%d)
    kind: str
    number: int | None = None
    # The variable's name, or the argument's type.
    detail: str = ""
    # How many "*" take an argument of their own before this one.
    stars: int = 0


def scan(text: str) -> list[Placeholder]:
    """Every placeholder in a string, in order."""
    found = []
    for m in _TOKEN.finditer(text):
        number = int(m["number"]) if m["number"] else None
        if m["name"]:
            kind, detail = "name", re.sub(r"\s", "", m["name"])
        elif m["percent"]:
            kind, detail = "percent", ""
        elif m["variable"]:
            kind, detail = "variable", m["variable"]
        elif _is_literal(text, m):
            continue
        else:
            kind = "argument"
            detail = _argument_type(m["length"] or "", m["conversion"])
        stars = (m["width"] == "*") + (m["precision"] == "*")
        found.append(Placeholder(m.group(), *m.span(), kind, number, detail, stars))
    return found


def _is_literal(text: str, m: re.Match[str]) -> bool:
    """True for a percent sign after a number, as in German "100%ig"."""
    return (
        text[max(m.start() - 1, 0) : m.start()].isdigit()
        and not m["number"]
        and not m["length"]
        and m["conversion"] != "@"
    )


def _argument_type(length: str, conversion: str) -> str:
    if conversion == "@":
        return "object"
    if conversion in "fFeEgGaA":
        return "long double" if length == "L" else "float"
    if conversion in "cC":
        return "a character"
    if conversion in "sSp":
        return "a pointer"
    if conversion in "DUO" or length in ("l", "ll", "q", "z", "t", "j"):
        return "int64"
    return "int32"


def extract_placeholders(text: str) -> list[str]:
    """The text of every placeholder in a string, in order."""
    return [found.text for found in scan(text)]


@dataclass
class Signature:
    """What a string takes."""

    # argument number -> type
    arguments: dict[int, str]
    names: set[str]
    # A percent sign that belongs to nothing, in a string with arguments.
    has_bare_percent: bool


def signature(text: str, variables: Variables) -> Signature:
    """The arguments and names that a string uses."""
    found = scan(text)
    arguments: dict[int, str] = {}
    names: set[str] = set()
    position = 1
    for item in found:
        if item.kind == "name":
            names.add(item.detail)
        if item.kind not in ("argument", "variable"):
            continue
        number, kind = item.number, item.detail
        if item.kind == "variable":
            declared, conversion = variables.get(item.detail, (None, None))
            if conversion is None:
                names.add(f"%#@{item.detail}@")
            if number is None and declared is not None:
                number, position = declared, declared + 1
            kind = _type_of(conversion)
        for _ in range(item.stars):
            arguments[position] = "int32"
            position += 1
        if number is None:
            number = position
            position += 1
        arguments[number] = kind
    covered = sum(item.text.count("%") for item in found)
    bare = bool(arguments) and text.count("%") > covered
    return Signature(arguments, names, bare)


def _type_of(conversion: str | None) -> str:
    """The type of a variable's specifier, such as ``lld``."""
    m = _TOKEN.fullmatch(f"%{(conversion or '').lstrip('%')}")
    return (
        _argument_type(m["length"] or "", m["conversion"])
        if m and m["conversion"]
        else ""
    )


def check_placeholders(normalized: Normalized) -> list[Issue]:
    """Compare what each translation takes with what its source takes."""
    issues: list[Issue] = []
    source_locale = normalized.source_locale
    for pair in normalized.pairs():
        # "One file" may leave the number out, so "other" says what there is.
        full = labels.with_category(pair.source_label, "other")
        source = normalized.value(source_locale, pair.key, full) or pair.source
        mine = signature(pair.value, normalized.variables_of(pair.locale, pair.key))
        theirs = signature(source, normalized.variables_of(source_locale, pair.key))
        for severity, message in _differences(pair, mine, theirs):
            issues.append(
                Issue(
                    "placeholder", severity, pair.key, pair.locale, message, pair.label
                )
            )
    return issues


def _differences(
    pair: Pair, mine: Signature, theirs: Signature
) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    category = labels.category(pair.label)
    rules = plurals(pair.locale)
    spells_out = category is not None and rules.is_one_number(category)

    for number in sorted(theirs.arguments.keys() - mine.arguments.keys()):
        kind = theirs.arguments[number]
        is_count = kind in ("int32", "int64", "float", "")
        if spells_out and (is_count or len(theirs.arguments) == 1):
            continue
        message = f"argument {number} ({_NAMES.get(kind, kind)}) is missing"
        if category in ("one", "two") and not spells_out:
            message += f"; {category!r} is also for {rules.integers.get(category, '')}"
            # "un article" for 0 and 1 reads well enough; 21 as "one" doesn't.
            several = "…" in rules.integers.get(category, "")
            found.append(("error" if several else "warning", message))
        else:
            found.append(("error", message))
    for number in sorted(mine.arguments.keys() - theirs.arguments.keys()):
        found.append(("error", f"argument {number} is not in the source"))
    for number in sorted(mine.arguments.keys() & theirs.arguments.keys()):
        a, b = mine.arguments[number], theirs.arguments[number]
        if a == b or not a or not b:
            continue
        severity = "warning" if {a, b} == {"int32", "int64"} else "error"
        message = f"argument {number} is {_NAMES.get(a, a)}, not {_NAMES.get(b, b)}"
        found.append((severity, message))
    if not spells_out:
        for name in sorted(theirs.names - mine.names):
            found.append(("error", f"{name} is missing"))
    for name in sorted(mine.names - theirs.names):
        found.append(("error", f"{name} is not in the source"))
    if mine.has_bare_percent and not theirs.has_bare_percent:
        found.append(("error", "a percent sign must be written %% here"))
    return found
