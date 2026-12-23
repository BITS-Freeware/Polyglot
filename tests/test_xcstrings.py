"""Tests for the String Catalog reader and writer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from polyglot.jsontext import Style
from polyglot.lint.model import from_xcstrings
from polyglot.xcstrings import XcstringsError, parse
from tests.support import catalog, plural, unit

CORPUS = (Path(__file__).parent / "fixtures" / "corpus.xcstrings").read_bytes()


def test_corpus_round_trips_through_the_writer() -> None:
    f = parse(CORPUS)
    assert f.render() == CORPUS
    # Writing the document again gives the same bytes, so an edit changes
    # only its own lines.
    assert f.style.dumps(f.data) == CORPUS
    assert f.style == Style(colon=" : ", final_newline=False)


def test_units_by_label() -> None:
    f = parse(CORPUS)
    counts = f.units("items.count", "en")
    assert {k: u.value for k, u in counts.items()} == {
        "plural:one": "{count} item",
        "plural:other": "{count} items",
    }
    assert list(f.units("device.greeting", "en")) == [
        "device:ipad",
        "device:iphone",
        "device:other",
    ]
    assert list(f.units("files.in.folders", "en")) == [
        "",
        "sub:files/plural:one",
        "sub:files/plural:other",
        "sub:folders/plural:one",
        "sub:folders/plural:other",
    ]
    assert f.variables("files.in.folders", "ja") == {
        "files": (1, "lld"),
        "folders": (2, "lld"),
    }


def test_nested_variations() -> None:
    node = {"variations": {"device": {"iphone": plural(one="a", other="b")}}}
    f = parse(catalog({"k": {"localizations": {"en": node}}}))
    assert list(f.units("k", "en")) == [
        "device:iphone/plural:one",
        "device:iphone/plural:other",
    ]


def test_normalized_view() -> None:
    n = from_xcstrings(
        parse(
            catalog(
                {
                    "": {},
                    "Hello": {
                        "comment": "Greeting",
                        "localizations": {"fr": unit("Salut", "needs_review")},
                    },
                    "Bye": {"localizations": {"fr": unit("Bye", "new")}},
                    "Brand": {"shouldTranslate": False},
                    "Gone": {"extractionState": "stale"},
                    "Phrases": {"localizations": {"en": {"stringSet": {}}}},
                }
            )
        )
    )
    # A key without a source string is its own source string.
    assert n.keys() == ["Hello", "Bye"]
    assert n.value("en", "Hello") == "Hello"
    assert n.comments == {"Hello": "Greeting"}
    assert n.marked == {("fr", "Hello")}
    assert n.values["fr"] == {"Hello": {"": "Salut"}}
    assert n.unused == ["Gone"]


def test_put_keeps_names_sorted_and_the_rest_as_it_was() -> None:
    entry = {"comment": "c", "localizations": {"de": unit("Hallo"), "it": unit("Ciao")}}
    before = catalog({"Hello": entry})
    f = parse(before)
    f.put("Hello", "fr", {"": "Salut"})
    entry["localizations"] = {
        "de": unit("Hallo"),
        "fr": unit("Salut"),
        "it": unit("Ciao"),
    }
    assert f.render() == catalog({"Hello": entry})


def test_put_creates_localizations_in_place() -> None:
    f = parse(catalog({"Hello": {"comment": "c", "shouldTranslate": True}}))
    f.put("Hello", "fr", {"": "Salut"})
    assert list(f.entry("Hello")) == ["comment", "localizations", "shouldTranslate"]


def test_put_variations_replaces_a_single_string_and_back() -> None:
    f = parse(catalog({"k": {"localizations": {"fr": unit("x", "new")}}}))
    f.put("k", "fr", {"plural:one": "a", "plural:other": "b"})
    assert f.localization("k", "fr") == plural(one="a", other="b")
    f.put("k", "fr", {"": "c"})
    assert f.localization("k", "fr") == unit("c")


def test_put_substitutions_copies_their_details() -> None:
    f = parse(CORPUS)
    f.put(
        "files.in.folders",
        "ko",
        {"": "%#@files@", "sub:files/plural:other": "파일 %arg개"},
    )
    assert f.localization("files.in.folders", "ko") == {
        "stringUnit": {"state": "translated", "value": "%#@files@"},
        "substitutions": {
            "files": {
                "argNum": 1,
                "formatSpecifier": "lld",
                "variations": plural(other="파일 %arg개")["variations"],
            }
        },
    }


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"not json", "invalid JSON"),
        (b"[]", "top level"),
        (b"{}", "no 'strings' object"),
        (b'{"strings": []}', "no 'strings' object"),
        (b'{"strings": {}, "sourceLanguage": 1}', "'sourceLanguage'"),
        (b'{"strings": {"a": []}}', "key 'a': the entry must be an object"),
        (catalog({"a": {"comment": 1}}), "'comment' must be a string"),
        (catalog({"a": {"localizations": []}}), "'localizations' must be an object"),
        (catalog({"a": {"localizations": {"../x": {}}}}), "not a locale"),
        (
            catalog({"a": {"localizations": {"fr": {"stringUnit": ""}}}}),
            "'stringUnit' in fr",
        ),
        (catalog({"a": {"localizations": {"fr": unit(1)}}}), "'value' in fr"),  # type: ignore[arg-type]
        (
            catalog({"a": {"localizations": {"fr": {"variations": {"plural": 1}}}}}),
            "'plural' in fr must be an object",
        ),
        (
            catalog({"a": {"localizations": {"fr": {"substitutions": {"x": 1}}}}}),
            "fr/x must be an object",
        ),
    ],
)
def test_bad_catalogs_are_refused(data: bytes, message: str) -> None:
    with pytest.raises((XcstringsError, ValueError), match=message):
        parse(data)


def test_deep_nesting_is_refused() -> None:
    deep = '{"variations":{"plural":{"one":' * 900 + "{}" + "}}}" * 900
    data = f'{{"strings":{{"a":{{"localizations":{{"fr":{deep}}}}}}}}}'
    with pytest.raises(ValueError, match="nested too deeply"):
        parse(data.encode())


def test_json_is_unchanged_by_reading() -> None:
    assert parse(CORPUS).data == json.loads(CORPUS)
