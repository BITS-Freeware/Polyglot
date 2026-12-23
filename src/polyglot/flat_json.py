"""Reader and writer for flat JSON string files.

A flat JSON string file is a JSON object mapping keys to string values.
Unmodified files round-trip byte for byte; modified ones keep the layout
they had.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from polyglot import jsontext
from polyglot.errors import InputError


class FlatJsonError(InputError):
    """A flat JSON string file could not be parsed."""


@dataclass
class FlatJson:
    """A parsed flat JSON string file."""

    data: dict[str, str] = field(default_factory=dict)
    raw: bytes = b""
    style: jsontext.Style = jsontext.Style()
    _modified: bool = field(default=False, repr=False)

    def get(self, key: str) -> str | None:
        """The value of a key."""
        return self.data.get(key)

    def keys(self) -> list[str]:
        """Every key, in order."""
        return list(self.data)

    def set(self, key: str, value: str) -> None:
        """Set a key's value; a new key goes last."""
        if self.data.get(key) != value:
            self.data[key] = value
            self._modified = True

    def render(self) -> bytes:
        """The file's bytes."""
        if self.raw and not self._modified:
            return self.raw
        return self.style.dumps(self.data)


def parse(data: bytes) -> FlatJson:
    """Parse flat JSON bytes into a :class:`FlatJson`."""
    obj = jsontext.loads(data)
    if not isinstance(obj, dict):
        raise FlatJsonError("the top level must be a JSON object")
    for key, value in obj.items():
        if not isinstance(value, str):
            kind = "an object" if isinstance(value, dict) else repr(value)
            raise FlatJsonError(f"{key!r} must be a string, not {kind}")
    return FlatJson(data=obj, raw=data, style=jsontext.Style.detect(data))
