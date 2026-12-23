"""Tests for the .stringsdict reader and writer."""

from __future__ import annotations

import plistlib

import pytest

from polyglot.stringsdict import StringsDictError, parse

FILES = {
    "NSStringLocalizedFormatKey": "%#@files@ in %@",
    "files": {
        "NSStringFormatSpecTypeKey": "NSStringPluralRuleType",
        "NSStringFormatValueTypeKey": "d",
        "one": "%d file",
        "other": "%d files",
    },
}
DATA = {
    "z": "Plain",
    "files": FILES,
    "width": {"NSStringVariableWidthRuleType": {"20": "Short", "50": "Longer"}},
    "device": {
        "NSStringDeviceSpecificRuleType": {"iphone": "Tap", "mac": FILES, "other": "Go"}
    },
}
SAMPLE = plistlib.dumps(DATA, sort_keys=False).replace(
    b"<dict>", b"<!-- c --><dict>", 1
)


def test_variants_by_label() -> None:
    f = parse(SAMPLE)
    assert f.keys() == ["z", "files", "width", "device"]
    assert f.variants("z") == {"": "Plain"}
    assert f.variants("files") == {
        "": "%#@files@ in %@",
        "sub:files/plural:one": "%d file",
        "sub:files/plural:other": "%d files",
    }
    assert f.variables("files") == {"files": (None, "d")}
    assert f.variants("width") == {"width:20": "Short", "width:50": "Longer"}
    assert f.variants("device") == {
        "device:iphone": "Tap",
        "device:mac": "%#@files@ in %@",
        "device:mac/sub:files/plural:one": "%d file",
        "device:mac/sub:files/plural:other": "%d files",
        "device:other": "Go",
    }


def test_round_trip_byte_for_byte() -> None:
    assert parse(SAMPLE).render() == SAMPLE


@pytest.mark.parametrize("key", ["z", "files", "width", "device"])
def test_put_builds_the_same_structure(key: str) -> None:
    f = parse(SAMPLE)
    target = parse(plistlib.dumps({"first": "1"}))
    target.put(key, f.variants(key), f.get(key))
    assert plistlib.loads(target.render()) == {"first": "1", key: DATA[key]}


def test_put_adds_to_what_is_there() -> None:
    f = parse(SAMPLE)
    f.put("files", {"sub:files/plural:many": "%d filer"}, FILES)
    assert plistlib.loads(f.render())["files"]["files"]["many"] == "%d filer"
    assert list(plistlib.loads(f.render())) == list(DATA)


def test_binary_files_stay_binary() -> None:
    f = parse(plistlib.dumps(DATA, fmt=plistlib.FMT_BINARY))
    f.set("z", "Changed")
    out = f.render()
    assert out.startswith(b"bplist00")
    assert plistlib.loads(out)["z"] == "Changed"


@pytest.mark.parametrize(
    "data",
    [
        b"not a plist at all",
        b"<?xml version='1.0'?><plist><dict><key>a</key>",
        b"<?xml version='1.0'?><plist version='1.0'><array/></plist>",
        b"<?xml version='1.0'?><plist><dict><string>a</string></dict></plist>",
        b"<?xml version='1.0'?><plist><dict><key>a</key><date>x</date></dict></plist>",
        b"bplist00\x00\x00",
        b"bplist00" + bytes(40),
        b"",
        plistlib.dumps({"a": 1}),
    ],
)
def test_bad_input_is_refused(data: bytes) -> None:
    with pytest.raises(StringsDictError):
        parse(data)


def test_entity_bombs_are_refused() -> None:
    data = (
        b'<?xml version="1.0"?><!DOCTYPE plist [<!ENTITY a "aaaa">]>'
        b"<plist><dict><key>k</key><string>&a;</string></dict></plist>"
    )
    with pytest.raises(StringsDictError, match="[Ee]ntity"):
        parse(data)
