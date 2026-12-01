"""Reader and writer for Apple .strings files.

A .strings file holds lines of the form::

    "key" = "value";

with ``//`` line comments and ``/* */`` block comments. Values may use
C-style escapes (``\\n``, ``\\t``, ``\\"``, ``\\\\``, ``\\uXXXX``,
``\\UXXXXXXXX``).

The parser keeps the original lines of the file so that writing an
unmodified file back is byte-for-byte identical to the input. Entries
that are changed are re-rendered with standard escaping.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Escapes understood in .strings keys and values.
_ESCAPES: dict[str, str] = {
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
    '"': '"',
    "'": "'",
    "\\": "\\",
}

_ENTRY = re.compile(
    r'^\s*(?P<key>"(?:[^"\\]|\\.)*")\s*=\s*(?P<value>"(?:[^"\\]|\\.)*")\s*;\s*$'
)


class StringsError(ValueError):
    """A .strings file could not be parsed."""


@dataclass
class Entry:
    """One ``key = value`` pair."""

    key: str
    value: str
    raw: str
    line: int
    original_value: str

    def render(self) -> str:
        return f'"{escape(self.key)}" = "{escape(self.value)}";'

    @property
    def changed(self) -> bool:
        return self.value != self.original_value


@dataclass
class StringsFile:
    """A parsed .strings file, ready for a lossless write-back."""

    entries: list[Entry] = field(default_factory=list)
    # Original lines of the file, in order (no trailing newline marker).
    lines: list[str] = field(default_factory=list)
    # 1-based line number -> entry, for entry lines only.
    entry_at: dict[int, Entry] = field(default_factory=dict)
    encoding: str = "utf-8"
    trailing_newline: bool = True

    def get(self, key: str) -> Entry | None:
        for entry in self.entries:
            if entry.key == key:
                return entry
        return None

    def keys(self) -> list[str]:
        return [entry.key for entry in self.entries]

    def set(self, key: str, value: str) -> Entry:
        """Set an existing entry's value, or append a new entry."""
        existing = self.get(key)
        if existing is not None:
            existing.value = value
            return existing
        line = len(self.lines) + 1
        entry = Entry(
            key=key,
            value=value,
            raw="",
            line=line,
            original_value="",
        )
        self.entries.append(entry)
        self.entry_at[line] = entry
        self.lines.append(entry.render())
        return entry

    def render(self) -> bytes:
        """Serialize this file back to bytes (see module :func:`render`)."""
        return render(self)


def unescape(text: str) -> str:
    """Resolve .strings escapes in a quoted string's inner text."""
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= len(text):
            raise StringsError("dangling backslash in string")
        nxt = text[i + 1]
        if nxt in _ESCAPES:
            out.append(_ESCAPES[nxt])
            i += 2
            continue
        if nxt == "u":
            out.append(_take_unicode(text, i + 2, 4))
            i += 6
            continue
        if nxt == "U":
            out.append(_take_unicode(text, i + 2, 8))
            i += 10
            continue
        raise StringsError(f"unknown escape \\{nxt}")
    return "".join(out)


def _take_unicode(text: str, start: int, digits: int) -> str:
    chunk = text[start : start + digits]
    if len(chunk) != digits or not all(c in "0123456789abcdefABCDEF" for c in chunk):
        raise StringsError(f"bad \\u escape at {start}")
    return chr(int(chunk, 16))


def escape(text: str) -> str:
    """Escape a string for use inside a .strings quoted value."""
    out: list[str] = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif ord(ch) < 0x20:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return "".join(out)


def detect_encoding(data: bytes) -> str:
    """Pick the .strings encoding from the BOM."""
    if data.startswith(b"\xff\xfe"):
        return "utf-16-le"
    if data.startswith(b"\xfe\xff"):
        return "utf-16-be"
    return "utf-8"


def parse(data: bytes) -> StringsFile:
    """Parse .strings bytes into a :class:`StringsFile`."""
    encoding = detect_encoding(data)
    if encoding == "utf-8":
        text = data.decode("utf-8-sig")
    else:
        text = data.decode(encoding)
        if text.startswith("\ufeff"):
            text = text[1:]
    trailing_newline = text.endswith("\n")
    lines = text.split("\n")
    if trailing_newline:
        lines = lines[:-1]

    result = StringsFile(encoding=encoding, trailing_newline=trailing_newline)
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("//"):
            i += 1
            continue
        if stripped.startswith("/*"):
            # Consume the block comment, possibly across lines.
            while "*/" not in lines[i] and i + 1 < len(lines):
                i += 1
            if "*/" not in lines[i]:
                raise StringsError(f"unterminated block comment at line {i + 1}")
            i += 1
            continue
        match = _ENTRY.match(raw)
        if match is None:
            raise StringsError(f"malformed entry at line {i + 1}: {raw!r}")
        entry = Entry(
            key=unescape(match["key"][1:-1]),
            value=unescape(match["value"][1:-1]),
            raw=raw,
            line=i + 1,
            original_value=unescape(match["value"][1:-1]),
        )
        result.entries.append(entry)
        result.entry_at[entry.line] = entry
        i += 1
    result.lines = lines
    return result


def render(file: StringsFile) -> bytes:
    """Write a :class:`StringsFile` back out.

    Unmodified entries and all non-entry lines are written exactly as
    they were read; modified entries are re-rendered.
    """
    out: list[str] = []
    for line_no, raw in enumerate(file.lines, start=1):
        entry = file.entry_at.get(line_no)
        if entry is not None and entry.changed:
            out.append(entry.render())
        else:
            out.append(raw)
    text = "\n".join(out)
    if file.trailing_newline:
        text += "\n"
    if file.encoding == "utf-8":
        return text.encode("utf-8")
    encoded = text.encode(file.encoding)
    if file.encoding == "utf-16-le":
        return b"\xff\xfe" + encoded
    return b"\xfe\xff" + encoded


def render_entry(key: str, value: str) -> str:
    """Render a new entry line for appending to a .strings file."""
    return f'"{escape(key)}" = "{escape(value)}";'
