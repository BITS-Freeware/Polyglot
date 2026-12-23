"""Reader and writer for Xcode String Catalog (.xcstrings) files.

A catalog is a JSON document. Each key has the localizations that exist::

    "%lld files" : {
      "comment" : "Shown under the list",
      "extractionState" : "manual",
      "localizations" : {
        "en" : {
          "variations" : {
            "plural" : {
              "one" : { "stringUnit" : { "state" : "...", "value" : "..." } },
              ...

A localization holds a ``stringUnit``, or ``variations`` by plural category
or device, which may nest. It may also have ``substitutions``: variables
that the string names as ``%#@name@``, each with its own variations. A key
without a localization for the source language is its own source string.

Unmodified files round-trip byte for byte. Modified files are written in the
style that they had, which for Xcode's own files changes only the new lines.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from polyglot import jsontext, labels, locales
from polyglot.errors import InputError

# Xcode nests a plural in a device in a substitution, so this is plenty.
_MAX_DEPTH = 16


class XcstringsError(InputError):
    """An .xcstrings file could not be parsed."""


@dataclass
class Unit:
    """One string of a localization."""

    value: str
    state: str


@dataclass
class Xcstrings:
    """A parsed .xcstrings file."""

    data: dict[str, Any]
    raw: bytes = b""
    style: jsontext.Style = jsontext.Style(colon=" : ")
    _modified: bool = field(default=False, repr=False)

    def keys(self) -> list[str]:
        """Every key, in order."""
        return list(self.data["strings"])

    def __iter__(self) -> Iterator[str]:
        return iter(self.keys())

    def source_language(self) -> str:
        """The language that the keys are in."""
        return self.data.get("sourceLanguage", "en")

    def entry(self, key: str) -> dict[str, Any]:
        """Everything the catalog has for a key."""
        return self.data["strings"].get(key, {})

    def comment(self, key: str) -> str:
        """The key's comment for translators."""
        return self.entry(key).get("comment", "")

    def is_translatable(self, key: str) -> bool:
        """False for a key marked "Don't translate"."""
        return self.entry(key).get("shouldTranslate", True) is not False

    def is_stale(self, key: str) -> bool:
        """True for a key that Xcode no longer finds in the code."""
        return self.entry(key).get("extractionState") == "stale"

    def has_string_set(self, key: str) -> bool:
        """True for the phrases of an App Shortcut, which are a list."""
        localizations = self.entry(key).get("localizations", {})
        return any("stringSet" in node for node in localizations.values())

    def localization(self, key: str, locale: str) -> dict[str, Any]:
        """What the catalog has for a key in a locale."""
        return self.entry(key).get("localizations", {}).get(locale, {})

    def units(self, key: str, locale: str) -> dict[str, Unit]:
        """The strings of a key in a locale by label."""
        return dict(_units(self.localization(key, locale), []))

    def variables(self, key: str, locale: str) -> dict[str, tuple[int | None, str]]:
        """The variables of a localization: argument number and specifier."""
        out = {}
        for name, node in (
            self.localization(key, locale).get("substitutions", {}).items()
        ):
            number = node.get("argNum")
            out[name] = (
                number if isinstance(number, int) else None,
                str(node.get("formatSpecifier", "@")),
            )
        return out

    def put(self, key: str, locale: str, variants: dict[str, str]) -> None:
        """Set a key's strings by label, marked as translated."""
        self._modified = True
        entry = self.data["strings"].setdefault(key, {})
        if "localizations" not in entry:
            _insert(entry, "localizations", {})
        localizations = entry["localizations"]
        if locale not in localizations:
            _insert(localizations, locale, {})
        like = self.localization(key, self.source_language())
        for label, value in variants.items():
            _put(localizations[locale], labels.split(label), value, like)

    def render(self) -> bytes:
        """The file's bytes."""
        if self.raw and not self._modified:
            return self.raw
        return self.style.dumps(self.data)


def _units(
    node: dict[str, Any], steps: list[labels.Step]
) -> Iterator[tuple[str, Unit]]:
    unit = node.get("stringUnit")
    if unit is not None:
        state = unit.get("state", "translated")
        yield labels.join(steps), Unit(unit.get("value", ""), state)
    for group, members in node.get("variations", {}).items():
        for name, member in members.items():
            yield from _units(member, [*steps, (group, name)])
    for name, member in node.get("substitutions", {}).items():
        yield from _units(member, [*steps, ("sub", name)])


def _insert(target: dict[str, Any], name: str, value: Any) -> None:
    """Add a name in its sorted place, or last if the names aren't sorted."""
    names = list(target)
    if names != sorted(names):
        target[name] = value
        return
    items = [*target.items(), (name, value)]
    target.clear()
    target.update(sorted(items, key=lambda item: item[0]))


def _child(node: dict[str, Any], name: str) -> dict[str, Any]:
    if name not in node:
        _insert(node, name, {})
    return node[name]


def _put(
    node: dict[str, Any], steps: list[labels.Step], value: str, like: dict[str, Any]
) -> None:
    if not steps:
        node.pop("variations", None)
        node.pop("stringUnit", None)
        _insert(node, "stringUnit", {"state": "translated", "value": value})
        return
    (group, name), rest = steps[0], steps[1:]
    if group == "sub":
        like = like.get("substitutions", {}).get(name, {})
        child = _child(_child(node, "substitutions"), name)
        for detail in ("argNum", "formatSpecifier"):
            if detail in like and detail not in child:
                _insert(child, detail, like[detail])
    else:
        node.pop("stringUnit", None)
        like = like.get("variations", {}).get(group, {}).get(name, {})
        child = _child(_child(_child(node, "variations"), group), name)
    _put(child, rest, value, like)


def parse(data: bytes) -> Xcstrings:
    """Parse .xcstrings bytes into an :class:`Xcstrings`."""
    obj = jsontext.loads(data)
    if not isinstance(obj, dict):
        raise XcstringsError("the top level must be a JSON object")
    if not isinstance(obj.get("strings"), dict):
        raise XcstringsError("the catalog has no 'strings' object")
    if not isinstance(obj.get("sourceLanguage", "en"), str):
        raise XcstringsError("'sourceLanguage' must be a string")
    for key, entry in obj["strings"].items():
        try:
            _check_entry(entry)
        except InputError as exc:
            raise XcstringsError(f"key {key!r}: {exc}") from exc
    return Xcstrings(data=obj, raw=data, style=jsontext.Style.detect(data))


def _check_entry(entry: Any) -> None:
    _expect(entry, dict, "the entry")
    _expect(entry.get("comment", ""), str, "'comment'")
    _expect(entry.get("localizations", {}), dict, "'localizations'")
    for locale, node in entry.get("localizations", {}).items():
        locales.check(locale)
        _check_node(node, locale)


def _check_node(node: Any, where: str, depth: int = 0) -> None:
    if depth > _MAX_DEPTH:
        raise InputError("nested too deeply")
    _expect(node, dict, where)
    unit = node.get("stringUnit", {})
    _expect(unit, dict, f"'stringUnit' in {where}")
    _expect(unit.get("value", ""), str, f"'value' in {where}")
    _expect(unit.get("state", ""), str, f"'state' in {where}")
    groups = node.get("variations", {})
    _expect(groups, dict, f"'variations' in {where}")
    members = [*groups.items(), ("substitutions", node.get("substitutions", {}))]
    for group, nodes in members:
        _expect(nodes, dict, f"{group!r} in {where}")
        for name, child in nodes.items():
            _check_node(child, f"{where}/{name}", depth + 1)


def _expect(value: Any, kind: type, what: str) -> None:
    if not isinstance(value, kind):
        name = "an object" if kind is dict else "a string"
        raise InputError(f"{what} must be {name}")
