"""Tests for reading and writing JSON, and for flat JSON files."""

from __future__ import annotations

import json

import pytest

from polyglot import flat_json, jsontext
from polyglot.errors import InputError
from polyglot.flat_json import FlatJsonError, parse


def test_round_trip_and_order() -> None:
    data = b'{"b":"1",\n "a": "2"}'
    f = parse(data)
    assert f.keys() == ["b", "a"]
    f.set("a", "2")
    assert f.render() == data


@pytest.mark.parametrize(
    "layout",
    [
        '{\n  "a": "é",\n  "b": "2"\n}\n',
        '{\n    "a": "é",\n    "b": "2"\n}',
        '{\n\t"a" : "é",\n\t"b" : "2"\n}\n',
        '{\r\n  "a": "é",\r\n  "b": "2"\r\n}\r\n',
        '{"a": "é", "b": "2"}\n',
        '{"a":"é","b":"2"}',
        '\ufeff{\n  "a": "é",\n  "b": "2"\n}\n',
        '{\n  "a": "\\u00e9",\n  "b": "2"\n}\n',
        '{\n  "a": "http:\\/\\/example.com",\n  "b": "2"\n}\n',
        '{\n  "a": "http://example.com",\n  "b": "2"\n}\n',
    ],
)
def test_an_edit_keeps_the_layout(layout: str) -> None:
    f = parse(layout.encode())
    f.set("b", "3")
    assert f.render().decode() == layout.replace("2", "3")


def test_new_file() -> None:
    f = flat_json.FlatJson()
    f.set("a", "é")
    assert f.render().decode() == '{\n  "a": "é"\n}\n'


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"[]", "top level"),
        (b'{"a": 1}', "'a' must be a string, not 1"),
        (b'{"a": {"b": "c"}}', "'a' must be a string, not an object"),
        (b"{", "invalid JSON"),
        (b'{"a": "b", "a": "c"}', "duplicate name 'a'"),
        (b'{"a": NaN}', "NaN is not a JSON value"),
        (b'{"a": "\xff"}', "not UTF-8"),
        (b"[" * 200_000, "nested too deeply"),
        (b"9" * 5000, "invalid JSON"),
    ],
)
def test_bad_input_is_refused(data: bytes, message: str) -> None:
    with pytest.raises(InputError, match=message):
        parse(data)
    assert issubclass(FlatJsonError, InputError)


def test_lone_surrogates_survive() -> None:
    data = b'{\n  "a": "\\ud83d",\n  "b": "2"\n}\n'
    f = parse(data)
    f.set("b", "é")
    assert json.loads(f.render()) == {"a": "\ud83d", "b": "é"}


def test_xcode_style_for_empty_objects() -> None:
    style = jsontext.Style(colon=" : ", final_newline=False)
    text = style.dumps({"": {}, "a": {"b": "{}"}}).decode()
    assert text == '{\n  "" : {\n\n  },\n  "a" : {\n    "b" : "{}"\n  }\n}'
