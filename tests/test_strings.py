"""Tests for the .strings reader and writer."""

from __future__ import annotations

import pytest

from polyglot.strings import (
    StringsError,
    detect_encoding,
    escape,
    parse,
    render,
    unescape,
)

BASIC = b"""/* Header comment */
"key1" = "value1";
// line comment
"key2" = "value with \\"quote\\"";
"multi" = "line1\\nline2";
"unicode" = "\\u00e9\\U0001F600";
"""


def test_parse_basic_entries() -> None:
    f = parse(BASIC)
    assert f.keys() == ["key1", "key2", "multi", "unicode"]
    assert f.get("key1").value == "value1"
    assert f.get("key2").value == 'value with "quote"'
    assert f.get("multi").value == "line1\nline2"
    assert f.get("unicode").value == "\u00e9\U0001f600"


def test_round_trip_utf8_byte_for_byte() -> None:
    f = parse(BASIC)
    assert render(f) == BASIC


def test_round_trip_preserves_comments_and_order() -> None:
    f = parse(BASIC)
    out = render(f).decode("utf-8")
    assert out.index("/* Header comment */") < out.index('"key1"')
    assert out.index("// line comment") < out.index('"key2"')


def test_round_trip_utf16_le() -> None:
    data = b"\xff\xfe" + BASIC.decode("utf-8").encode("utf-16-le")
    f = parse(data)
    assert f.encoding == "utf-16-le"
    assert f.get("key1").value == "value1"
    assert render(f) == data


def test_round_trip_utf16_be() -> None:
    data = b"\xfe\xff" + BASIC.decode("utf-8").encode("utf-16-be")
    f = parse(data)
    assert f.encoding == "utf-16-be"
    assert render(f) == data


def test_detect_encoding() -> None:
    assert detect_encoding(b"/* x */") == "utf-8"
    assert detect_encoding(b"\xff\xfe") == "utf-16-le"
    assert detect_encoding(b"\xfe\xff") == "utf-16-be"


def test_no_trailing_newline_round_trip() -> None:
    data = b'"a" = "b";'
    f = parse(data)
    assert f.trailing_newline is False
    assert render(f) == data


def test_set_existing_entry_renders_changed_value() -> None:
    f = parse(b'"a" = "b";\n')
    f.set("a", "c")
    assert render(f) == b'"a" = "c";\n'


def test_set_new_entry_appends() -> None:
    f = parse(b'"a" = "b";\n')
    f.set("new", "v")
    assert render(f) == b'"a" = "b";\n"new" = "v";\n'


def test_escape_round_trip() -> None:
    for s in ['a"b', "back\\slash", "tab\there", "nl\nhere", "\x01\x1f"]:
        assert unescape(escape(s)) == s


def test_unescape_rejects_bad_input() -> None:
    with pytest.raises(StringsError):
        unescape("dangling\\")
    with pytest.raises(StringsError):
        unescape("bad \\q escape")
    with pytest.raises(StringsError):
        unescape("short \\u12")


def test_parse_rejects_malformed_entry() -> None:
    with pytest.raises(StringsError):
        parse(b'"a" = "b"\n')


def test_parse_rejects_unterminated_block_comment() -> None:
    with pytest.raises(StringsError):
        parse(b'/* never closed\n"a" = "b";\n')


def test_multiline_block_comment_round_trip() -> None:
    data = b'/* one\n   two */\n"a" = "b";\n'
    f = parse(data)
    assert render(f) == data
