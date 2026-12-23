"""Tests for the .strings reader and writer.

The expected values are what Foundation's own parser gives for the same
bytes (``PropertyListSerialization`` on Linux and macOS).
"""

from __future__ import annotations

import random

import pytest

from polyglot.strings import StringsError, escape, parse, unescape

BASIC = """/* Header comment */
"key1" = "value1";
// line comment
"key2" = "value with \\"quote\\"";
"multi" = "line1\\nline2";
"unicode" = "\\U00e9\\UD83D\\UDE00";
"""


def values(text: str) -> dict[str, str | None]:
    f = parse(text.encode())
    return {entry.key: f.get(entry.key) for entry in f.entries}


def test_parse_basic_entries() -> None:
    assert values(BASIC) == {
        "key1": "value1",
        "key2": 'value with "quote"',
        "multi": "line1\nline2",
        "unicode": "é😀",
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            '"a" = "b"; "c" = "d"; // t\n/* x */ "e"\n=\n"f";',
            {"a": "b", "c": "d", "e": "f"},
        ),
        ('"key";', {"key": "key"}),
        ("key.x-y_/:$1 = val;", {"key.x-y_/:$1": "val"}),
        ('"a" = \'single "q"\';', {"a": 'single "q"'}),
        ('"a" = "line1\nline2\\\nline3";', {"a": "line1\nline2\nline3"}),
        ('"a" = "b"; "a" = "c";', {"a": "c"}),
        ('"a" = "x\\Ue9y";', {"a": "xéy"}),
        ('"a" = "x\\U0001F600y";', {"a": "x\x01F600y"}),
        ('"a" = "x\\101\\q\\\'z";', {"a": "xAq'z"}),
        ('"a" = "\\351\\2010\\8";', {"a": "ØÀ08"}),
        ('"a" = "\\r\\t\\v\\a\\e";', {"a": "\r\t\v\ae"}),
        ('"a" = "/* no */ // no";', {"a": "/* no */ // no"}),
        ("// only", {}),
        ("", {}),
    ],
)
def test_parse_reads_what_foundation_reads(text: str, expected: dict) -> None:
    assert values(text) == expected


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('"a" = "b"\n', "line 2: expected ';'"),
        ('"a" "b";', "line 1: expected ';'"),
        ('\n"a" = ;', "line 2: expected a value"),
        ('"a" = "b;\n', "line 1: this string has no end"),
        ('/* never closed\n"a" = "b";\n', "line 1: this comment has no end"),
        ('"a" = "b";\n= "c";', "line 2: expected a key"),
        ('"a" = "b";\u00a0"c" = "d";', "line 1: expected a key"),
        ("<?xml version='1.0'?><plist/>", "property list"),
        ("bplist00", "property list"),
    ],
)
def test_parse_reports_the_line(text: str, message: str) -> None:
    with pytest.raises(StringsError, match=message):
        parse(text.encode())


def test_c_style_unicode_escape_is_refused() -> None:
    # Foundation drops the backslash and shows "u00e9".
    with pytest.raises(StringsError, match=r"\\u00e9 .* write \\U00e9"):
        parse(b'"a" = "caf\\u00e9";')
    assert values('"a" = "C:\\\\u00e9";') == {"a": "C:\\u00e9"}


def test_parse_rejects_bytes_that_are_not_text() -> None:
    with pytest.raises(StringsError, match="not utf-8"):
        parse(b'"a" = "\xff";')


def test_comments_belong_to_the_next_entry() -> None:
    f = parse(b'/* one */\n"a" = "1"; // own\n"b" = "2";\n// three\n"c" = "3";')
    assert [entry.comment for entry in f.entries] == ["one", "", "three"]


@pytest.mark.parametrize(
    "codec", ["utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"]
)
def test_round_trip_and_edit_in_every_encoding(codec: str) -> None:
    data = BASIC.encode(codec)
    f = parse(data)
    assert f.get("key1") == "value1"
    assert f.render() == data
    f.set("key1", "é")
    expected = BASIC.replace('"value1"', '"é"').encode(codec)
    assert f.render() == expected


def test_set_changes_only_the_value() -> None:
    f = parse(b'a=\'b\' ; /* x */ "c";\r\n"d" = "e";')
    f.set("a", 'q"')
    f.set("c", "new")
    f.set("d", "e")
    assert f.render() == b'a="q\\"" ; /* x */ "c" = "new";\r\n"d" = "e";'


def test_set_new_entries_append() -> None:
    f = parse(b'"a" = "b";')
    f.set("new", "v")
    f.set("other", "w", comment="Why")
    f.set("new", "v2")
    assert f.render() == b'"a" = "b";\n"new" = "v2";\n\n/* Why */\n"other" = "w";\n'


def test_set_changes_the_entry_that_counts() -> None:
    f = parse(b'"a" = "1"; "a" = "2";')
    f.set("a", "3")
    assert f.render() == b'"a" = "1"; "a" = "3";'
    assert f.duplicates() == ["a"]


def test_escape_round_trip() -> None:
    generator = random.Random(1)
    alphabet = "ab\"'\\\n\r\t\x01\x1f/*;=é日😀\ud83dU0"
    for _ in range(500):
        text = "".join(generator.choices(alphabet, k=8))
        assert unescape(escape(text)) == text


def test_any_input_parses_or_is_refused() -> None:
    generator = random.Random(2)
    pieces = ['"a"', "'b'", "c", "=", ";", "\n", "//", "/*", "*/", "\\", '"', " ", "é"]
    for _ in range(3000):
        data = "".join(generator.choices(pieces, k=generator.randint(1, 9))).encode()
        try:
            f = parse(data)
        except StringsError:
            continue
        assert f.render() == data
