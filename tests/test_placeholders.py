"""Tests for finding, comparing, and masking placeholders."""

from __future__ import annotations

import pytest

from polyglot.lint.placeholders import extract_placeholders
from polyglot.translate.mask import mask, unmask
from tests.support import found, pair, strings


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Hello, %@!", ["%@"]),
        ("%1$@ of %2$lld", ["%1$@", "%2$lld"]),
        ("%.2f %5.1lf %-10s %+d %08x", ["%.2f", "%5.1lf", "%-10s", "%+d", "%08x"]),
        ("%*d %.*f", ["%*d", "%.*f"]),
        ("%lu %zd %hhx %qi", ["%lu", "%zd", "%hhx", "%qi"]),
        ("%#@files@ in %2$#@folders@", ["%#@files@", "%2$#@folders@"]),
        ("%arg files", ["%arg"]),
        ("%d%%", ["%d", "%%"]),
        ("{name} {0} {{ user.name }} ${total} %{count}", None),
        ("%(count)d", ["%(count)d"]),
        ("{ not one } {} {a b}", []),
        ("%1$@%2$@", ["%1$@", "%2$@"]),
        # Percentages, not placeholders.
        ("100% sure", []),
        ("50 % der", []),
        ("100%ige Garantie", []),
        ("100%", []),
        ("10%@", ["%@"]),
    ],
)
def test_extract(text: str, expected: list[str] | None) -> None:
    if expected is None:
        expected = ["{name}", "{0}", "{{ user.name }}", "${total}", "%{count}"]
    assert extract_placeholders(text) == expected


@pytest.mark.parametrize(
    ("source", "target"),
    [
        ("%@ sent %@", "%2$@ von %1$@"),
        ("%1$@ sent %2$@", "%@ hat %@"),
        ("%d files", "%i Dateien"),
        ("%.2f km", "%.1f km"),
        ("{a} and {b}", "{b} und {a}"),
        ("{{ a }}", "{{a}}"),
        ("Save 50%", "50 % sparen"),
        ("%d%% off", "%d %% Rabatt"),
        ("100% of %@", "100 % von %@"),
        ("%*d", "%*d"),
    ],
)
def test_the_same_arguments_are_fine(source: str, target: str) -> None:
    assert pair(source, target, "placeholder") == []


@pytest.mark.parametrize(
    ("source", "target", "expected"),
    [
        (
            "%@ sent %d",
            "%d von %@",
            "argument 1 is a 32-bit integer, not an object (%@)",
        ),
        ("Hi %@", "Hallo", "argument 1 (an object (%@)) is missing"),
        ("Hi", "Hallo %@", "argument 1 is not in the source"),
        ("%@ and %@", "%@", "argument 2 (an object (%@)) is missing"),
        ("%*d", "%d", "argument 2 (a 32-bit integer) is missing"),
        ("{a} {b}", "{a}", "{b} is missing"),
        ("{a}", "{b}", "{a} is missing"),
        ("%d%% off", "%d% Rabatt", "a percent sign must be written %% here"),
        ("%f", "%d", "argument 1 is a 32-bit integer, not a floating-point number"),
    ],
)
def test_other_arguments_are_errors(source: str, target: str, expected: str) -> None:
    assert ("error", expected) in pair(source, target, "placeholder")


def test_another_integer_width_is_a_warning() -> None:
    message = "argument 1 is a 32-bit integer, not a 64-bit integer"
    assert pair("%lld", "%d", "placeholder") == [("warning", message)]


FORMS = {"plural:one": "One file in %2$@", "plural:other": "%1$lld files in %2$@"}


def test_a_form_for_one_number_may_spell_it_out() -> None:
    fine = {"plural:one": "Eine Datei in %2$@", "plural:other": "%1$lld in %2$@"}
    assert pair(FORMS, fine, "placeholder", "de") == []
    lost = {"plural:one": "Eine Datei", "plural:other": "%1$lld in %2$@"}
    assert pair(FORMS, lost, "placeholder", "de") == [
        ("error", "argument 2 (an object (%@)) is missing")
    ]


def test_a_form_for_several_numbers_needs_the_number() -> None:
    russian = {
        "plural:one": "Один файл в %2$@",  # also for 21
        "plural:few": "%1$lld файла в %2$@",
        "plural:many": "%1$lld файлов в %2$@",
        "plural:other": "%1$lld файла в %2$@",
    }
    [(severity, message)] = pair(FORMS, russian, "placeholder", "ru")
    assert severity == "error"
    assert "'one' is also for 1, 21, 31" in message
    french = {"plural:one": "Un fichier : %2$@", "plural:other": "%1$lld : %2$@"}
    [(severity, message)] = pair(FORMS, french, "placeholder", "fr")
    assert severity == "warning"
    assert "'one' is also for 0, 1" in message


def test_every_variant_is_compared() -> None:
    source = {"device:iphone": "Tap %@", "device:other": "Click %@"}
    target = {"device:iphone": "Tippe %@", "device:other": "Klicke"}
    assert [variant for _, _, variant, _ in _issues(source, target)] == ["device:other"]


def _issues(source: dict, target: dict) -> list[tuple]:
    return found(strings({"en": {"k": source}, "de": {"k": target}}), "placeholder")


def test_variables_count_as_their_arguments() -> None:
    n = strings(
        {"en": {"k": "%lld of %@"}, "de": {"k": "%#@n@ von %@"}, "fr": {"k": "%#@n@"}},
        variables={"de": {"k": {"n": (1, "lld")}}, "fr": {"k": {"n": (None, "lld")}}},
    )
    assert [(i[1], i[3]) for i in found(n, "placeholder")] == [
        ("fr", "argument 2 (an object (%@)) is missing")
    ]


def test_an_undeclared_variable_is_an_error() -> None:
    assert ("error", "%#@n@ is not in the source") in pair("Hi", "%#@n@", "placeholder")


@pytest.mark.parametrize(
    "text", ["Plain", "%@", "%1$@ {b} %d%%", "⟦0⟧ %@ ⟦7⟧", "%#@a@ %arg", "a%@b%@c"]
)
def test_unmask_undoes_mask(text: str) -> None:
    masked, placeholders = mask(text)
    assert "%" not in masked
    assert unmask(masked, placeholders) == text


def test_a_new_order_gets_numbers() -> None:
    masked, placeholders = mask("%@ sent %.1f to {who}")
    assert masked == "⟦0⟧ sent ⟦1⟧ to ⟦2⟧"
    assert unmask("⟦2⟧: ⟦1⟧, ⟦0⟧", placeholders) == "{who}: %2$.1f, %1$@"
    # Without the first one, the second must still say that it's the second.
    assert unmask("⟦1⟧", placeholders) == "%2$.1f"
    assert unmask("⟦0⟧ ⟦ 0 ⟧", placeholders) == "%1$@ %1$@"
    assert unmask("⟦0⟧ ⟦1⟧", placeholders) == "%@ %.1f"


def test_an_unknown_token_stays() -> None:
    assert unmask("⟦5⟧", []) == "⟦5⟧"
