"""Reader and writer for flat JSON string files.

A flat JSON string file is a JSON object mapping keys to string values.

Unmodified files round-trip byte-for-byte; modified files are
re-serialized with :mod:`json` (2-space indent, sorted keys off).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field


class FlatJsonError(ValueError):
    """A flat JSON string file could not be parsed."""


@dataclass
class FlatJson:
    """A parsed flat JSON string file."""

    data: dict
    raw: bytes
    _modified: bool = field(default=False, repr=False)

    def get(self, key: str) -> str | None:
        return self.data.get(key)

    def keys(self) -> list[str]:
        return list(self.data.keys())

    def set(self, key: str, value: str) -> None:
        self.data[key] = value
        self._modified = True

    def render(self) -> bytes:
        if not self._modified:
            return self.raw
        return (json.dumps(self.data, indent=2, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )


def parse(data: bytes) -> FlatJson:
    """Parse flat JSON bytes into a :class:`FlatJson`."""
    try:
        obj = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FlatJsonError(f"invalid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise FlatJsonError("top level must be a JSON object")
    for key, value in obj.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise FlatJsonError(f"entry {key!r} must map to a string")
    return FlatJson(data=obj, raw=data)
