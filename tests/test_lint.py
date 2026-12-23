"""Tests for the other checks."""

from __future__ import annotations

import json
import time

import pytest

from polyglot.lint import Config, render_json, render_text, run_checks, sort_issues
from polyglot.lint.config import GlossaryTerm
from polyglot.lint.glossary import has_term
from polyglot.lint.issue import Issue
from polyglot.lint.length import length
from tests.support import found, pair, strings

MISSING = "key is present in en but missing in fr"


def test_missing_and_stale() -> None:
    n = strings(
        {"en": {"a": "A", "b": "B", "c": " "}, "fr": {"b": "", "old": "x"}},
        unused=["gone"],
        duplicates=[("fr", "b")],
    )
    assert [(i.check, i.severity, i.key) for i in run_checks(n, Config())] == [
        ("missing", "error", "a"),
        ("missing", "error", "b"),
        ("duplicate", "warning", "b"),
        ("stale", "warning", "gone"),
        ("stale", "warning", "old"),
    ]


ENGLISH = {"plural:one": "%d file", "plural:other": "%d files"}


def test_plural_categories() -> None:
    n = strings(
        {
            "en": {"k": ENGLISH},
            "de": {"k": ENGLISH},
            "ru": {"k": ENGLISH},
            "ja": {"k": {"plural:other": "%d"}},
            "it": {"k": {**ENGLISH, "plural:many": "%d", "plural:zero": "0"}},
            "tr": {"k": {**ENGLISH, "plural:few": "%d"}},
        }
    )
    assert found(n, "plural") == [
        (
            "error",
            "ru",
            "",
            "missing plural categories for ru: "
            "few (2~4, 22~24, 32~34, …), many (0, 5~19, 100, …)",
        ),
        ("warning", "tr", "", "plural categories that tr doesn't have: few"),
    ]


def test_plural_source_and_empty_forms() -> None:
    n = strings(
        {
            "en": {"k": {"plural:other": "%d files"}},
            "de": {"k": {"plural:one": "", "plural:other": "%d"}},
        }
    )
    assert [(i[0], i[1]) for i in found(n, "plural")] == [
        ("error", "de"),
        ("error", "en"),
    ]


def test_a_single_string_for_a_plural() -> None:
    n = strings({"en": {"k": ENGLISH}, "de": {"k": "%d"}, "ja": {"k": "%d"}})
    assert [i[1] for i in found(n, "plural")] == ["de"]


def test_each_set_of_forms_is_checked() -> None:
    forms = {
        "": "%#@a@ %#@b@",
        "sub:a/plural:one": "x",
        "sub:a/plural:other": "x",
        "sub:b/plural:other": "x",
    }
    assert [i[2] for i in found(strings({"en": {"k": forms}}), "plural")] == ["sub:b"]


@pytest.mark.parametrize(
    ("source", "target"),
    [
        ("**Bold** and `code`", "**Fett** und `Code`"),
        ("[Help](https://a.example)", "[Hilfe](https://a.example/de_(x))"),
        ("Tap [OK]", "[OK] tippen"),
        ("<b>Hi</b><br/>", "<b>Salut</b><br>"),
        ("Milk", "O`zbekcha"),
        ("1 < 2 and 3 > 2", "1 < 2"),
        ("2 ** 3", "2 ** 3"),
        ("* item", "- item"),
    ],
)
def test_the_same_markup_is_fine(source: str, target: str) -> None:
    assert [i for i in pair(source, target, "markup") if "bold" not in i[1]] == []


@pytest.mark.parametrize(
    ("source", "target", "expected"),
    [
        ("**Hi**", "**Salut", ("error", "unbalanced ** (bold)")),
        ("`a`", "`a", ("error", "unbalanced ` (code)")),
        ("**Hi**", "Salut", ("warning", "0 bold spans, and 1 in the source")),
        ("[a](b)", "[a] (b)", ("error", "0 links, and 1 in the source")),
        ("Hi", "[a](b)", ("error", "1 links, and 0 in the source")),
        ("<b>a</b>", "<b>a", ("error", "</b> is missing")),
        ("a", "<i>a", ("error", "<i> is not in the source")),
    ],
)
def test_other_markup(source: str, target: str, expected: tuple) -> None:
    assert expected in pair(source, target, "markup")


def test_markup_of_the_source() -> None:
    n = strings({"en": {"a": "**Hi", "b": "[a] (https://b.example)", "c": "[Beta]"}})
    assert [i[0] for i in found(n, "markup")] == ["error", "error"]


def test_whitespace_follows_the_source() -> None:
    assert pair("Name: ", "Nom : ", "whitespace") == []
    assert pair("Name: ", "Nom :", "whitespace") == [
        ("warning", "trailing whitespace is '', and ' ' in the source")
    ]
    assert pair("a", "\na", "whitespace") == [
        ("warning", "leading whitespace is '\\n', and '' in the source")
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("abc", 3),
        ("e\u0301", 1),
        ("👩‍👩‍👧", 1),
        ("👍🏽", 1),
        ("🇫🇷🇩🇪", 2),
        ("❤️", 1),
        ("한글", 2),
    ],
)
def test_length_counts_what_a_reader_sees(text: str, expected: int) -> None:
    assert length(text) == expected


def test_length_limits() -> None:
    config = Config(limits={"k": 3}, default_limit=4)
    n = strings({"en": {"k": "abc", "x": "abcd"}, "fr": {"k": "abcd", "x": "abcde"}})
    assert found(n, "length", config) == [
        ("warning", "fr", "", "4 characters, and the limit is 3"),
        ("warning", "fr", "", "5 characters, and the limit is 4"),
    ]
    assert found(n, "length") == []


@pytest.mark.parametrize(
    ("text", "term", "expected"),
    [
        ("Open the App.", "app", True),
        ("Be happy", "app", False),
        ("App Store", "app store", True),
        ("C++ code", "C++", True),
        ("設定を開く", "設定", True),
        ("CAFE\u0301", "café", True),
    ],
)
def test_glossary_terms_are_words(text: str, term: str, expected: bool) -> None:
    assert has_term(text, term) is expected


def test_glossary() -> None:
    config = Config(
        glossary=[GlossaryTerm("account", {"fr": "compte", "zh-Hant": "帳號"})]
    )
    n = strings(
        {
            "en": {"a": "Your account", "b": "Accounting"},
            "fr-CA": {"a": "Vos comptes", "b": "x"},
            "zh_Hant_TW": {"a": "帳戶", "b": "x"},
            "de": {"a": "Dein Konto", "b": "x"},
        }
    )
    assert found(n, "glossary", config) == [
        ("error", "de", "", "'account' must be 'account' in de"),
        ("error", "zh_Hant_TW", "", "'account' must be '帳號' in zh_Hant_TW"),
    ]


def test_glossary_checks_every_form() -> None:
    config = Config(glossary=[GlossaryTerm("file", {"fr": "fichier"})])
    source = {"plural:one": "%d file", "plural:other": "%d file(s)"}
    target = {"plural:one": "%d fichier", "plural:other": "%d documents"}
    n = strings({"en": {"k": source}, "fr": {"k": target}})
    assert [i[2] for i in found(n, "glossary", config)] == ["plural:other"]


def test_output() -> None:
    issues = [
        Issue("b", "warning", "k", "fr", "w"),
        Issue("a", "error", "two\nlines", "fr", "e", "plural:one", "f.json"),
    ]
    assert render_text(issues) == (
        "f.json: fr two\\nlines (plural:one) [error] a: e\nfr k [warning] b: w\n"
    )
    assert render_text([]) == "No issues found.\n"
    assert [row["check"] for row in json.loads(render_json(issues))] == ["a", "b"]
    assert [i.severity for i in sort_issues(issues)] == ["error", "warning"]


@pytest.mark.parametrize("piece", ["](", "[a](", "[a] (/", "%d ", "<a ", "{{a ", "/"])
def test_long_strings_take_linear_time(piece: str) -> None:
    value = "[a] (" + piece * 50_000
    start = time.monotonic()
    run_checks(strings({"en": {"k": "a"}, "fr": {"k": value}}), Config())
    # It takes well under a second; the quadratic patterns took minutes.
    assert time.monotonic() - start < 20
