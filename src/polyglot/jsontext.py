"""Read JSON strictly, and write it back in the style it had."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from polyglot.errors import InputError

_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def loads(data: bytes) -> Any:
    """Parse UTF-8 JSON. A duplicate name or a bare ``NaN`` is an error."""
    try:
        return json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=_object,
            parse_constant=_constant,
        )
    except UnicodeDecodeError as exc:
        raise InputError(f"not UTF-8: {exc.reason} at byte {exc.start}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"invalid JSON: {exc}") from exc
    except RecursionError as exc:
        raise InputError("invalid JSON: nested too deeply") from exc
    except InputError:
        raise
    except ValueError as exc:  # an integer with thousands of digits
        raise InputError(f"invalid JSON: {exc}") from exc


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out = dict(pairs)
    if len(out) != len(pairs):
        seen: set[str] = set()
        for name, _ in pairs:
            if name in seen:
                raise InputError(f"invalid JSON: duplicate name {name!r}")
            seen.add(name)
    return out


def _constant(name: str) -> Any:
    raise InputError(f"invalid JSON: {name} is not a JSON value")


@dataclass(frozen=True)
class Style:
    """How a JSON file is laid out."""

    bom: bool = False
    indent: str | None = "  "
    colon: str = ": "
    escaped_slashes: bool = False
    ascii_only: bool = False
    newline: str = "\n"
    final_newline: bool = True

    @classmethod
    def detect(cls, raw: bytes) -> Style:
        """The style of an existing file."""
        text = raw.decode("utf-8", "replace")
        body = text.removeprefix("\ufeff")
        indented = re.match(r"\s*\{\s*?\n([ \t]+)\"", body)
        flat = "\n" not in body.strip()
        colon = re.match(r'\s*\{\s*"(?:[^"\\]|\\.)*"( ?: ?)', body)
        return cls(
            bom=text != body,
            indent=indented.group(1) if indented else (None if flat else "  "),
            colon=colon.group(1) if colon else ": ",
            escaped_slashes="\\/" in body and not re.search(r"(?<!\\)/", body),
            ascii_only=body.isascii()
            and re.search(r"\\u[0-9a-fA-F]{4}", body) is not None,
            newline="\r\n" if "\r\n" in body else "\n",
            final_newline=body.endswith("\n"),
        )

    def dumps(self, value: Any) -> bytes:
        """``value`` as JSON in this style."""
        comma = "," if self.indent or self.colon == ":" else ", "
        text = json.dumps(
            value,
            indent=self.indent,
            ensure_ascii=self.ascii_only,
            separators=(comma, self.colon),
        )
        if self.colon == " : ":
            # Xcode writes an empty object over three lines.
            text = re.sub(r"^( *)(.*) \{\}(,?)$", r"\1\2 {\n\n\1}\3", text, flags=re.M)
        if self.escaped_slashes:
            text = text.replace("/", "\\/")
        text = _LONE_SURROGATE.sub(lambda m: f"\\u{ord(m.group()):04x}", text)
        if self.final_newline:
            text += "\n"
        text = text.replace("\n", self.newline)
        return (("\ufeff" if self.bom else "") + text).encode("utf-8")
