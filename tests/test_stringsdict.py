"""Tests for the .stringsdict reader and writer."""

from __future__ import annotations

import plistlib

import pytest

from polyglot.stringsdict import StringsDictError, parse

SAMPLE = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>simple</key>
	<string>Simple value</string>
	<key>plural</key>
	<dict>
		<key>NSString</key>
		<string>%d item</string>
		<key>NSStringPluralRuleKey</key>
		<dict>
			<key>one</key>
			<string>%d item</string>
			<key>other</key>
			<string>%d items</string>
		</dict>
	</dict>
</dict>
</plist>
"""


def test_parse_stringsdict() -> None:
    f = parse(SAMPLE)
    assert f.keys() == ["simple", "plural"]
    assert f.get("simple") == "Simple value"
    plural = f.get("plural")
    assert isinstance(plural, dict)
    assert plural["NSString"] == "%d item"
    assert plural["NSStringPluralRuleKey"]["other"] == "%d items"


def test_round_trip_byte_for_byte() -> None:
    f = parse(SAMPLE)
    assert f.render() == SAMPLE


def test_set_reserializes_and_keeps_data() -> None:
    f = parse(SAMPLE)
    f.set("simple", "Changed")
    out = f.render()
    obj = plistlib.loads(out)
    assert obj["simple"] == "Changed"
    assert obj["plural"]["NSString"] == "%d item"


def test_set_new_key() -> None:
    f = parse(SAMPLE)
    f.set("new", "value")
    obj = plistlib.loads(f.render())
    assert obj["new"] == "value"


def test_parse_rejects_non_dict_top_level() -> None:
    with pytest.raises(StringsDictError):
        parse(b"<!DOCTYPE plist><plist version='1.0'><array/></plist>")


def test_parse_rejects_garbage() -> None:
    with pytest.raises(StringsDictError):
        parse(b"not a plist at all")
