"""Tests for the flat JSON reader and writer."""

from __future__ import annotations

import json

import pytest

from polyglot.flat_json import FlatJsonError, parse

SAMPLE = b'{\n  "greeting": "Hello, %1$@",\n  "farewell": "Goodbye"\n}\n'


def test_parse_flat_json() -> None:
    f = parse(SAMPLE)
    assert f.keys() == ["greeting", "farewell"]
    assert f.get("greeting") == "Hello, %1$@"


def test_round_trip_byte_for_byte() -> None:
    f = parse(SAMPLE)
    assert f.render() == SAMPLE


def test_set_reserializes_and_keeps_data() -> None:
    f = parse(SAMPLE)
    f.set("greeting", "Hi")
    obj = json.loads(f.render())
    assert obj["greeting"] == "Hi"
    assert obj["farewell"] == "Goodbye"


def test_set_new_key() -> None:
    f = parse(SAMPLE)
    f.set("extra", "x")
    obj = json.loads(f.render())
    assert obj["extra"] == "x"


def test_parse_rejects_non_object() -> None:
    with pytest.raises(FlatJsonError):
        parse(b"[1, 2]")


def test_parse_rejects_non_string_value() -> None:
    with pytest.raises(FlatJsonError):
        parse(b'{"a": 1}')


def test_parse_rejects_garbage() -> None:
    with pytest.raises(FlatJsonError):
        parse(b"nope")
