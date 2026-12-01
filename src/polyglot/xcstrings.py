"""Reader and writer for Xcode String Catalog (.xcstrings) files.

An .xcstrings file is a JSON document::

    {
      "sourceLanguage": "en",
      "strings": {
        "key": {
          "extractionState": "manual",
          "localizations": {
            "en": {
              "stringUnit": {
                "state": "translated",
                "value": "..."
              }
            }
          }
        }
      }
    }

``stringUnit`` may carry a ``comment`` and ``variations`` (by ``plural``
and ``device``). Parsing keeps the document in key order; an unmodified
file round-trips byte-for-byte, and modified files are re-serialized in
Xcode's style (2-space indent, trailing newline).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field


class XcstringsError(ValueError):
    """An .xcstrings file could not be parsed."""


@dataclass
class Xcstrings:
    """A parsed .xcstrings file."""

    data: dict
    raw: bytes
    _modified: bool = field(default=False, repr=False)

    def keys(self) -> list[str]:
        return list(self.data.get("strings", {}).keys())

    def __iter__(self) -> Iterator[str]:
        return iter(self.keys())

    def source_language(self) -> str:
        return self.data.get("sourceLanguage", "en")

    def string_unit(self, key: str, locale: str | None = None) -> dict | None:
        """Return the stringUnit dict for a key and locale."""
        locale = locale or self.source_language()
        entry = self.data.get("strings", {}).get(key)
        if entry is None:
            return None
        return entry.get("localizations", {}).get(locale, {}).get("stringUnit")

    def get(self, key: str, locale: str | None = None) -> str | None:
        unit = self.string_unit(key, locale)
        if unit is None:
            return None
        return unit.get("value")

    def comment(self, key: str, locale: str | None = None) -> str | None:
        unit = self.string_unit(key, locale)
        if unit is None:
            return None
        return unit.get("comment")

    def set(self, key: str, value: str, locale: str | None = None) -> None:
        """Set a key's value, creating the structure if needed."""
        locale = locale or self.source_language()
        strings = self.data.setdefault("strings", {})
        entry = strings.setdefault(key, {})
        localizations = entry.setdefault("localizations", {})
        loc = localizations.setdefault(locale, {})
        unit = loc.setdefault("stringUnit", {"state": "translated", "value": value})
        unit["value"] = value
        if "state" not in unit:
            unit["state"] = "translated"
        self._modified = True

    def set_comment(self, key: str, comment: str, locale: str | None = None) -> None:
        """Set a key's comment, creating the structure if needed."""
        locale = locale or self.source_language()
        strings = self.data.setdefault("strings", {})
        entry = strings.setdefault(key, {})
        localizations = entry.setdefault("localizations", {})
        loc = localizations.setdefault(locale, {})
        unit = loc.setdefault("stringUnit", {"state": "translated", "value": ""})
        unit["comment"] = comment
        self._modified = True

    def render(self) -> bytes:
        if not self._modified:
            return self.raw
        return (json.dumps(self.data, indent=2, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )


def parse(data: bytes) -> Xcstrings:
    """Parse .xcstrings bytes into an :class:`Xcstrings`."""
    try:
        obj = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise XcstringsError(f"invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise XcstringsError("top level must be a JSON object")
    if "strings" not in obj:
        raise XcstringsError("missing 'strings' key")
    if not isinstance(obj["strings"], dict):
        raise XcstringsError("'strings' must be an object")
    return Xcstrings(data=obj, raw=data)
