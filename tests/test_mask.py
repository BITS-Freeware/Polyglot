"""Tests for placeholder masking (translate/mask.py)."""

from __future__ import annotations

from polyglot.translate.mask import mask, unmask


def test_no_placeholders_unchanged() -> None:
    masked, placeholders = mask("plain text")
    assert masked == "plain text"
    assert placeholders == []


def test_single_placeholder() -> None:
    masked, placeholders = mask("Hello %@")
    assert masked == "Hello ⟦0⟧"
    assert placeholders == ["%@"]
    assert unmask(masked, placeholders) == "Hello %@"


def test_multiple_placeholders_in_order() -> None:
    masked, placeholders = mask("a %@ b %@ c %lld d")
    assert masked == "a ⟦0⟧ b ⟦1⟧ c ⟦2⟧ d"
    assert placeholders == ["%@", "%@", "%lld"]
    assert unmask(masked, placeholders) == "a %@ b %@ c %lld d"


def test_named_and_positional() -> None:
    masked, placeholders = mask("100% sure {name} has %1$d items")
    assert "100%" in masked  # literal percent is not masked
    assert placeholders == ["{name}", "%1$d"]
    assert unmask(masked, placeholders) == "100% sure {name} has %1$d items"


def test_unmask_restores_repeated_placeholder() -> None:
    masked, placeholders = mask("x %@ y %@")
    assert unmask(masked, placeholders) == "x %@ y %@"
