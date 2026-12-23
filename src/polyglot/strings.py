"""Reader and writer for Apple .strings files.

A .strings file is a list of ``"key" = "value";`` entries, with ``//`` and
``/* */`` comments. This follows Foundation's own parser: an entry may span
lines or share one, quotes may be single, a key or value made of letters,
digits, and ``_$/:.-`` needs none, and ``"key";`` stands for a key that is
its own value.

Writing a file back changes only the values that were set.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from polyglot.errors import InputError

# What Foundation reads after a backslash. Any other character is itself.
_ESCAPES = {"a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}
# Octal escapes from \200 are in the NeXTSTEP encoding.
_NEXTSTEP = (
    "\xa0ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖÙÚÛÜÝÞµ×÷©¡¢£⁄¥ƒ§¤’“«‹›ﬁﬂ®–†‡·¦¶•‚„”»…‰¬¿"
    "¹ˋ´ˆ˜¯˘˙¨²˚¸³˝˛ˇ—±¼½¾àáâãäåçèéêëìÆíªîïðñŁØŒºòóôõöæùúûıüýłøœßþÿ\0\0"
)
_ESCAPE = re.compile(
    r"\\(?:U(?P<unicode>[0-9a-fA-F]{1,4})|(?P<octal>[0-7]{1,3})|(?P<char>.))",
    re.DOTALL,
)
_SPACE = re.compile("[\t-\r \u2028\u2029]+")
_COMMENT = re.compile(
    r"//(?P<line>[^\n\r\u2028\u2029]*)|/\*(?P<block>.*?)\*/", re.DOTALL
)
_SAME_LINE = re.compile(r"[ \t]*(?://[^\n\r]*|/\*[^\n]*?\*/(?=[ \t]*[\r\n]))")
_BARE = re.compile(r"[A-Za-z0-9_$/:.\-]+")
_QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"|' + r"'((?:[^'\\]|\\.)*)'", re.DOTALL)


class StringsError(InputError):
    """A .strings file could not be parsed."""


@dataclass
class Entry:
    """One ``key = value`` pair and where its value is in the file."""

    key: str
    value: str
    line: int
    comment: str = ""
    # The value's place in the text; None for an entry that was added, and
    # an empty range for a key without a value.
    span: tuple[int, int] | None = None
    changed: bool = False


@dataclass
class StringsFile:
    """A parsed .strings file, ready for a lossless write-back."""

    text: str = ""
    entries: list[Entry] = field(default_factory=list)
    encoding: str = "utf-8"
    bom: bool = False
    # The last entry of each key, which is the one that Foundation uses.
    _last: dict[str, Entry] = field(default_factory=dict, repr=False)

    def get(self, key: str) -> str | None:
        """The value of a key."""
        entry = self._last.get(key)
        return entry.value if entry else None

    def keys(self) -> list[str]:
        """Every key once, in order."""
        return list(dict.fromkeys(entry.key for entry in self.entries))

    def duplicates(self) -> list[str]:
        """The keys that have more than one entry."""
        seen: set[str] = set()
        twice: dict[str, None] = {}
        for entry in self.entries:
            if entry.key in seen:
                twice[entry.key] = None
            seen.add(entry.key)
        return list(twice)

    def add(self, entry: Entry) -> None:
        """Append an entry."""
        self.entries.append(entry)
        self._last[entry.key] = entry

    def set(self, key: str, value: str, comment: str = "") -> None:
        """Set a key's value, or append a new entry."""
        entry = self._last.get(key)
        if entry is None:
            self.add(Entry(key, value, line=0, comment=comment, changed=True))
        elif entry.value != value:
            entry.value = value
            entry.changed = True

    def render(self) -> bytes:
        """The file's bytes, with the changed values in place."""
        newline = "\r\n" if "\r\n" in self.text else "\n"
        out: list[str] = []
        end = 0
        for entry in self.entries:
            if entry.span is None or not entry.changed:
                continue
            start, stop = entry.span
            out += [self.text[end:start], " = " if start == stop else ""]
            out.append(f'"{escape(entry.value)}"')
            end = stop
        out.append(self.text[end:])
        added = [entry for entry in self.entries if entry.span is None]
        if added and self.text and not self.text.endswith("\n"):
            out.append(newline)
        for entry in added:
            if entry.comment and "*/" not in entry.comment:
                blank = newline if any(out) else ""
                out.append(f"{blank}/* {entry.comment} */{newline}")
            out.append(f'"{escape(entry.key)}" = "{escape(entry.value)}";{newline}')
        text = ("\ufeff" if self.bom else "") + "".join(out)
        return text.encode(self.encoding)


def unescape(text: str) -> str:
    """Resolve the escapes in a quoted string's inner text."""
    if "\\" not in text:
        return text
    # \U escapes are UTF-16, so join the pairs of surrogates.
    units = _ESCAPE.sub(_unescape_one, text).encode("utf-16-le", "surrogatepass")
    return units.decode("utf-16-le", "surrogatepass")


def _unescape_one(match: re.Match[str]) -> str:
    if match["unicode"]:
        return chr(int(match["unicode"], 16))
    if match["octal"]:
        code = int(match["octal"], 8) & 0xFF
        return chr(code) if code < 0x80 else _NEXTSTEP[code - 0x80]
    return _ESCAPES.get(match["char"], match["char"])


def escape(text: str) -> str:
    """Escape a string for use inside double quotes."""
    out: list[str] = []
    for ch in text:
        if ch in '\\"':
            out.append("\\" + ch)
        elif ch in "\n\r\t":
            out.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[ch])
        elif ch < " " or "\ud800" <= ch <= "\udfff":
            out.append(f"\\U{ord(ch):04x}")
        else:
            out.append(ch)
    return "".join(out)


def decode(data: bytes) -> tuple[str, str, bool]:
    """The text, its encoding, and whether it began with a byte order mark."""
    if data.startswith(b"bplist") or data.lstrip()[:2] in (b"<?", b"<!"):
        raise StringsError(
            "this is a property list; convert it with "
            "`plutil -convert strings` or use the source file"
        )
    encoding = "utf-8"
    if data.startswith(b"\xff\xfe") or data[1:2] == b"\0":
        encoding = "utf-16-le"
    elif data.startswith(b"\xfe\xff") or data[:1] == b"\0":
        encoding = "utf-16-be"
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError as exc:
        raise StringsError(f"not {encoding}: {exc.reason} at byte {exc.start}") from exc
    return text.removeprefix("\ufeff"), encoding, text.startswith("\ufeff")


def parse(data: bytes) -> StringsFile:
    """Parse .strings bytes into a :class:`StringsFile`."""
    text, encoding, bom = decode(data)
    return _Parser(text).parse(StringsFile(text=text, encoding=encoding, bom=bom))


class _Parser:
    """A cursor over the text of a file."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.comment = ""
        self._line = 1
        self._line_pos = 0

    def parse(self, file: StringsFile) -> StringsFile:
        while self.skip():
            line, comment = self.line(), self.comment
            key, _ = self.string("a key")
            after_key = self.pos
            self.skip()
            if self.take("="):
                self.skip()
                value, span = self.string("a value")
                self.skip()
            else:
                value, span = key, (after_key, after_key)
            if not self.take(";"):
                raise self.error("expected ';'")
            file.add(Entry(key, value, line, comment, span))
            self.comment = ""
            if own := _SAME_LINE.match(self.text, self.pos):
                self.pos = own.end()  # about this entry, not the next one
        return file

    def skip(self) -> bool:
        """Pass spaces and comments; False at the end of the text."""
        while self.pos < len(self.text):
            if space := _SPACE.match(self.text, self.pos):
                self.pos = space.end()
            elif comment := _COMMENT.match(self.text, self.pos):
                self.comment = (comment["line"] or comment["block"] or "").strip()
                self.pos = comment.end()
            elif self.text.startswith("/*", self.pos):
                raise self.error("this comment has no end")
            else:
                return True
        return False

    def take(self, char: str) -> bool:
        if self.text.startswith(char, self.pos):
            self.pos += 1
            return True
        return False

    def string(self, what: str) -> tuple[str, tuple[int, int]]:
        start = self.pos
        if quoted := _QUOTED.match(self.text, start):
            inner = quoted[1] if quoted[1] is not None else quoted[2]
            if bad := re.search(r"(?<!\\)(?:\\\\)*\\u[0-9a-fA-F]{4}", inner):
                raise self.error(
                    f"{bad.group()[-6:]} reads as {bad.group()[-5:]!r} on Apple "
                    f"systems; write \\U{bad.group()[-4:]}"
                )
            self.pos = quoted.end()
            return unescape(inner), (start, self.pos)
        if bare := _BARE.match(self.text, start):
            self.pos = bare.end()
            return bare.group(), (start, self.pos)
        if self.text[start : start + 1] in ('"', "'"):
            raise self.error("this string has no end")
        raise self.error(f"expected {what}")

    def line(self) -> int:
        self._line += self.text.count("\n", self._line_pos, self.pos)
        self._line_pos = self.pos
        return self._line

    def error(self, message: str) -> StringsError:
        return StringsError(f"line {self.line()}: {message}")
