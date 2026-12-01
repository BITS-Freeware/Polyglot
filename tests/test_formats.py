"""Tests for format detection and dispatch."""

from __future__ import annotations

import pytest

from polyglot.formats import UnknownFormatError, format_for_name, parse_file

from .test_flat_json import SAMPLE as JSON_SAMPLE
from .test_strings import BASIC as STRINGS_SAMPLE
from .test_stringsdict import SAMPLE as DICT_SAMPLE
from .test_xcstrings import SAMPLE as XCSTRINGS_SAMPLE


def test_format_for_name() -> None:
    assert format_for_name("a.xcstrings") == "xcstrings"
    assert format_for_name("a.strings") == "strings"
    assert format_for_name("a.stringsdict") == "stringsdict"
    assert format_for_name("a.json") == "json"
    assert format_for_name("/x/y/A.JSON") == "json"


def test_format_for_name_rejects_unknown() -> None:
    with pytest.raises(UnknownFormatError):
        format_for_name("a.txt")


def test_parse_file_dispatches(tmp_path) -> None:
    cases = [
        ("a.xcstrings", XCSTRINGS_SAMPLE),
        ("a.strings", STRINGS_SAMPLE),
        ("a.stringsdict", DICT_SAMPLE),
        ("a.json", JSON_SAMPLE),
    ]
    for name, data in cases:
        path = tmp_path / name
        path.write_bytes(data)
        parsed = parse_file(path)
        assert parsed.render() == data
