"""Tests for the .xcstrings reader and writer."""

from __future__ import annotations

import json

import pytest

from polyglot.xcstrings import XcstringsError, parse

SAMPLE = b"""{
  "sourceLanguage" : "en",
  "strings" : {
    "greeting" : {
      "extractionState" : "manual",
      "localizations" : {
        "en" : {
          "stringUnit" : {
            "comment" : "Shown on the home screen",
            "state" : "translated",
            "value" : "Hello, %1$@"
          }
        },
        "fr" : {
          "stringUnit" : {
            "state" : "translated",
            "value" : "Bonjour, %1$@"
          }
        }
      }
    },
    "item_count" : {
      "extractionState" : "stale",
      "localizations" : {
        "en" : {
          "stringUnit" : {
            "state" : "needs_review",
            "value" : "%d items",
            "variations" : {
              "plural" : {
                "one" : {
                  "state" : "translated",
                  "value" : "%d item"
                },
                "other" : {
                  "state" : "translated",
                  "value" : "%d items"
                }
              }
            }
          }
        }
      }
    },
    "device_label" : {
      "extractionState" : "manual",
      "localizations" : {
        "en" : {
          "stringUnit" : {
            "state" : "translated",
            "value" : "Device",
            "variations" : {
              "device" : {
                "iphone" : {
                  "state" : "translated",
                  "value" : "Phone"
                },
                "ipad" : {
                  "state" : "translated",
                  "value" : "Tablet"
                }
              }
            }
          }
        }
      }
    }
  },
  "version" : "1.0"
}
"""


def test_parse_keys_and_order() -> None:
    f = parse(SAMPLE)
    assert f.keys() == ["greeting", "item_count", "device_label"]
    assert f.source_language() == "en"


def test_parse_values_comments_states() -> None:
    f = parse(SAMPLE)
    assert f.get("greeting") == "Hello, %1$@"
    assert f.get("greeting", "fr") == "Bonjour, %1$@"
    assert f.comment("greeting") == "Shown on the home screen"
    unit = f.string_unit("item_count")
    assert unit["state"] == "needs_review"
    assert unit["variations"]["plural"]["one"]["value"] == "%d item"
    assert unit["variations"]["plural"]["other"]["value"] == "%d items"


def test_variations_preserved() -> None:
    f = parse(SAMPLE)
    unit = f.string_unit("device_label")
    assert unit["variations"]["device"]["iphone"]["value"] == "Phone"
    assert unit["variations"]["device"]["ipad"]["value"] == "Tablet"


def test_round_trip_byte_for_byte() -> None:
    f = parse(SAMPLE)
    assert f.render() == SAMPLE


def test_set_existing_value() -> None:
    f = parse(SAMPLE)
    f.set("greeting", "Hi, %1$@")
    obj = json.loads(f.render())
    assert obj["strings"]["greeting"]["localizations"]["en"]["stringUnit"]["value"] == (
        "Hi, %1$@"
    )
    # Comment and other locales untouched.
    assert (
        obj["strings"]["greeting"]["localizations"]["en"]["stringUnit"]["comment"]
        == "Shown on the home screen"
    )
    assert obj["strings"]["greeting"]["localizations"]["fr"]["stringUnit"]["value"] == (
        "Bonjour, %1$@"
    )


def test_set_new_key_creates_structure() -> None:
    f = parse(SAMPLE)
    f.set("new_key", "New")
    obj = json.loads(f.render())
    unit = obj["strings"]["new_key"]["localizations"]["en"]["stringUnit"]
    assert unit["value"] == "New"
    assert unit["state"] == "translated"


def test_set_other_locale() -> None:
    f = parse(SAMPLE)
    f.set("greeting", "Hola, %1$@", "es")
    obj = json.loads(f.render())
    assert (
        obj["strings"]["greeting"]["localizations"]["es"]["stringUnit"]["value"]
        == "Hola, %1$@"
    )


def test_set_comment() -> None:
    f = parse(SAMPLE)
    f.set_comment("item_count", "A comment")
    obj = json.loads(f.render())
    assert (
        obj["strings"]["item_count"]["localizations"]["en"]["stringUnit"]["comment"]
        == "A comment"
    )


def test_parse_rejects_missing_strings() -> None:
    with pytest.raises(XcstringsError):
        parse(b'{"sourceLanguage": "en"}')


def test_parse_rejects_non_dict_strings() -> None:
    with pytest.raises(XcstringsError):
        parse(b'{"strings": []}')


def test_parse_rejects_garbage() -> None:
    with pytest.raises(XcstringsError):
        parse(b"nope")
