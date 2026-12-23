"""Reader and writer for .stringsdict files.

A .stringsdict is a property list. Each key maps to a string, or to a
dictionary with one of Foundation's rules::

    NSStringLocalizedFormatKey      "%#@files@", and for each variable
        files                       its plural forms (zero, one, ...)
    NSStringVariableWidthRuleType   a string for each width
    NSStringDeviceSpecificRuleType  a string or rule for each device

Unmodified files round-trip byte for byte. A modified file is written again
with :mod:`plistlib`, in the same order, but without XML comments.
"""

from __future__ import annotations

import plistlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from xml.parsers.expat import ExpatError

from polyglot import labels
from polyglot.errors import InputError

FORMAT = "NSStringLocalizedFormatKey"
SPEC_TYPE = "NSStringFormatSpecTypeKey"
VALUE_TYPE = "NSStringFormatValueTypeKey"
PLURAL = "NSStringPluralRuleType"
# Rules whose entries are variants, and the group each makes in a label.
RULES = {
    "NSStringVariableWidthRuleType": "width",
    "NSStringDeviceSpecificRuleType": "device",
}
_CATEGORIES = ("zero", "one", "two", "few", "many", "other")


class StringsDictError(InputError):
    """A .stringsdict file could not be parsed."""


@dataclass
class StringsDict:
    """A parsed .stringsdict file."""

    data: dict[str, Any] = field(default_factory=dict)
    raw: bytes = b""
    _modified: bool = field(default=False, repr=False)

    def get(self, key: str) -> Any:
        """The string or dictionary of a key."""
        return self.data.get(key)

    def keys(self) -> list[str]:
        """Every key, in order."""
        return list(self.data)

    def variants(self, key: str) -> dict[str, str]:
        """The strings of a key by label (see :mod:`polyglot.labels`)."""
        return dict(_variants(self.data[key], []))

    def variables(self, key: str) -> dict[str, tuple[int | None, str]]:
        """The variables of a key's format: position and value type."""
        found: dict[str, tuple[int | None, str]] = {}
        _find_variables(self.data[key], found)
        return found

    def set(self, key: str, value: str) -> None:
        """Set a key to a plain string."""
        self.data[key] = value
        self._modified = True

    def put(self, key: str, variants: dict[str, str], template: Any) -> None:
        """Set a key's strings by label, with the rules of ``template``."""
        self._modified = True
        if set(variants) == {""} and not isinstance(self.data.get(key), dict):
            self.data[key] = variants[""]
            return
        entry = self.data.get(key)
        if not isinstance(entry, dict):
            entry = self.data[key] = {}
        for label, value in variants.items():
            _put(entry, labels.split(label), value, template)

    def render(self) -> bytes:
        """The file's bytes."""
        if self.raw and not self._modified:
            return self.raw
        binary = self.raw.startswith(b"bplist")
        fmt = plistlib.FMT_BINARY if binary else plistlib.FMT_XML
        return plistlib.dumps(self.data, fmt=fmt, sort_keys=False)


def _variants(node: Any, steps: list[labels.Step]) -> Iterator[tuple[str, str]]:
    if isinstance(node, str):
        yield labels.join(steps), node
        return
    if not isinstance(node, dict):
        return
    for name, value in node.items():
        if name == FORMAT and isinstance(value, str):
            yield labels.join(steps), value
        elif name in RULES and isinstance(value, dict):
            for case, inner in value.items():
                yield from _variants(inner, [*steps, (RULES[name], case)])
        elif isinstance(value, dict):
            for case, inner in value.items():
                if case in _CATEGORIES and isinstance(inner, str):
                    yield labels.join([*steps, ("sub", name), ("plural", case)]), inner


def _find_variables(node: Any, found: dict[str, tuple[int | None, str]]) -> None:
    if not isinstance(node, dict):
        return
    for name, value in node.items():
        if name in RULES and isinstance(value, dict):
            for inner in value.values():
                _find_variables(inner, found)
        elif isinstance(value, dict) and name not in found:
            found[name] = (None, str(value.get(VALUE_TYPE, "@")))


def _put(node: dict, steps: list[labels.Step], value: str, template: Any) -> None:
    if not isinstance(template, dict):
        template = {}
    if not steps:
        node[FORMAT] = value
        return
    (group, name), rest = steps[0], steps[1:]
    if group == "sub":
        like = template.get(name)
        like = like if isinstance(like, dict) else {}
        variable = node.setdefault(name, {})
        variable.setdefault(SPEC_TYPE, like.get(SPEC_TYPE, PLURAL))
        if VALUE_TYPE in like:
            variable.setdefault(VALUE_TYPE, like[VALUE_TYPE])
        variable[rest[0][1]] = value
        return
    rule = next(rule for rule, short in RULES.items() if short == group)
    cases = node.setdefault(rule, {})
    like_cases = template.get(rule)
    like = like_cases.get(name) if isinstance(like_cases, dict) else None
    if rest or isinstance(like, dict):
        inner = cases.get(name)
        if not isinstance(inner, dict):
            inner = cases[name] = {}
        _put(inner, rest, value, like)
    else:
        cases[name] = value


def parse(data: bytes) -> StringsDict:
    """Parse .stringsdict bytes into a :class:`StringsDict`."""
    try:
        obj = plistlib.loads(data)
    except (
        ValueError,
        ExpatError,
        LookupError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ) as exc:  # plistlib has no one error for a bad property list
        raise StringsDictError(f"invalid property list: {exc}") from exc
    if not isinstance(obj, dict):
        raise StringsDictError("the top level must be a dictionary")
    for key, value in obj.items():
        if not isinstance(value, str | dict):
            raise StringsDictError(f"{key!r} must be a string or a dictionary")
    return StringsDict(data=obj, raw=data)
