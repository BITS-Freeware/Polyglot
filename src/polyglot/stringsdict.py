"""Reader and writer for .stringsdict files.

A .stringsdict is an XML property list: a top-level dict mapping keys to
either a plain string or a dict with an ``NSString`` entry (plus optional
``NSStringPluralRuleKey`` / ``NSStringVariantKey`` sub-dicts).

Unmodified files round-trip byte-for-byte; modified files are
re-serialized with :mod:`plistlib`.
"""

from __future__ import annotations

import plistlib
from dataclasses import dataclass, field


class StringsDictError(ValueError):
    """A .stringsdict file could not be parsed."""


@dataclass
class StringsDict:
    """A parsed .stringsdict file."""

    data: dict
    raw: bytes
    _modified: bool = field(default=False, repr=False)

    def get(self, key: str) -> str | dict | None:
        return self.data.get(key)

    def keys(self) -> list[str]:
        return list(self.data.keys())

    def set(self, key: str, value: str) -> None:
        self.data[key] = value
        self._modified = True

    def render(self) -> bytes:
        if not self._modified:
            return self.raw
        return plistlib.dumps(self.data, fmt=plistlib.FMT_XML)


def parse(data: bytes) -> StringsDict:
    """Parse .stringsdict bytes into a :class:`StringsDict`."""
    try:
        obj = plistlib.loads(data)
    except (ValueError, plistlib.InvalidFileException) as exc:
        raise StringsDictError(f"invalid plist: {exc}") from exc
    if not isinstance(obj, dict):
        raise StringsDictError("top level must be a dict")
    return StringsDict(data=obj, raw=data)
