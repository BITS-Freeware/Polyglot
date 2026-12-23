"""Tests for locale names, plural categories, and variant labels."""

from __future__ import annotations

import pytest

from polyglot import labels, locales
from polyglot.cldr import plurals
from polyglot.errors import InputError


def test_canonical_and_fallbacks() -> None:
    assert locales.canonical("zh_hant_tw") == "zh-Hant-TW"
    assert locales.canonical("PT-br") == "pt-BR"
    assert locales.canonical("es-419") == "es-419"
    assert list(locales.fallbacks("zh_Hant_TW")) == ["zh-Hant-TW", "zh-Hant", "zh"]


def test_match_keeps_the_existing_spelling() -> None:
    assert locales.match("pt-BR", ["en", "pt_BR"]) == "pt_BR"
    assert locales.match("pt", ["en", "pt_BR"]) is None


@pytest.mark.parametrize("bad", ["", "../fr", "fr/x", "f", "french", "fr-", "fr.json"])
def test_check_refuses_what_is_not_a_locale(bad: str) -> None:
    with pytest.raises(InputError):
        locales.check(bad)


def test_is_known() -> None:
    assert locales.is_known("fr")
    assert locales.is_known("zh-Hans")
    assert not locales.is_known("app")
    assert not locales.is_known("Localizable")


@pytest.mark.parametrize(
    ("locale", "required"),
    [
        ("en", "one other"),
        ("de-AT", "one other"),
        ("fr", "one other"),  # "many" only from a million
        ("pt-BR", "one other"),
        ("ja", "other"),
        ("zh-Hans", "other"),
        ("ru", "one few many other"),
        ("pl", "one few many other"),
        ("cs", "one few other"),  # "many" only for fractions
        ("hr", "one few other"),
        ("lt", "one few other"),
        ("lv", "zero one other"),
        ("he", "one two other"),
        ("tr", "one other"),
        ("ar", "zero one two few many other"),
        ("xx", "other"),
    ],
)
def test_required_categories(locale: str, required: str) -> None:
    assert plurals(locale).required == required.split()


def test_allowed_categories() -> None:
    assert plurals("fr").allows("many")
    assert plurals("en").allows("zero")
    assert not plurals("en").allows("few")
    assert plurals("xx").allows("few")


def test_categories_of_one_number() -> None:
    assert plurals("en").is_one_number("one")
    assert not plurals("fr").is_one_number("one")  # 0 and 1
    assert not plurals("ru").is_one_number("one")  # 1, 21, 31
    assert plurals("ar").is_one_number("two")


def test_labels_round_trip() -> None:
    steps = [("sub", "a/b~c:d"), ("plural", "one")]
    assert labels.split(labels.join(steps)) == steps
    assert labels.split("") == []


@pytest.mark.parametrize(
    ("label", "source", "expected"),
    [
        ("", ["", "plural:one"], ""),
        ("plural:few", ["plural:one", "plural:other"], "plural:other"),
        ("plural:few", [""], ""),
        ("", ["device:mac", "device:other"], "device:other"),
        ("device:mac", [""], ""),
        ("device:mac/plural:few", ["plural:one", "plural:other"], "plural:other"),
        ("device:mac/plural:few", ["device:mac"], "device:mac"),
        ("device:ipad", ["device:mac"], "device:mac"),
        ("sub:n/plural:few", ["", "sub:n/plural:other"], "sub:n/plural:other"),
        ("sub:n/plural:few", ["", "sub:n/plural:one"], "sub:n/plural:one"),
        ("sub:n/plural:few", ["", "sub:m/plural:few"], None),
        ("sub:n/plural:few", [""], None),
        ("", [], None),
    ],
)
def test_counterpart(label: str, source: list[str], expected: str | None) -> None:
    assert labels.counterpart(label, dict.fromkeys(source, "x")) == expected
