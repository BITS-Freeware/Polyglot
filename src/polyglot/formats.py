"""Format detection and dispatch for string file formats.

Each format module exposes ``parse(data) -> File`` and ``File.render()
-> bytes``. This module picks the right one from a file name.
"""

from __future__ import annotations

from pathlib import Path

from polyglot import flat_json, strings, stringsdict, xcstrings


class UnknownFormatError(ValueError):
    """The file extension is not a supported string format."""


def format_for_name(name: str | Path) -> str:
    """Return the format name for a file path or file name."""
    suffix = Path(name).suffix.lower()
    if suffix == ".xcstrings":
        return "xcstrings"
    if suffix == ".strings":
        return "strings"
    if suffix == ".stringsdict":
        return "stringsdict"
    if suffix == ".json":
        return "json"
    raise UnknownFormatError(f"unsupported file extension: {suffix!r}")


def parse_file(path: str | Path):
    """Parse a string file, choosing the reader from its extension."""
    path = Path(path)
    fmt = format_for_name(path)
    data = path.read_bytes()
    if fmt == "xcstrings":
        return xcstrings.parse(data)
    if fmt == "strings":
        return strings.parse(data)
    if fmt == "stringsdict":
        return stringsdict.parse(data)
    return flat_json.parse(data)
