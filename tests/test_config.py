"""Tests for the TOML config and glossary files."""

from __future__ import annotations

import pytest

from polyglot.errors import InputError
from polyglot.lint.config import load_config, load_glossary
from tests.support import write

GLOSSARY = '[[glossary]]\nterm = "File"\nrenderings = { fr = "Fichier" }\n'


def test_a_config(tmp_path) -> None:
    text = f'[limits]\ndefault = 40\n"settings.title" = 20\n{GLOSSARY}'
    config = load_config(write(tmp_path / "c.toml", text))
    assert config.limit_for("settings.title") == 20
    assert config.limit_for("other") == 40
    assert [term.term for term in config.glossary] == ["File"]
    assert config.glossary[0].required("fr-CA") == "Fichier"
    assert config.glossary[0].required("de") == "File"


def test_no_config() -> None:
    config = load_config(None)
    assert config.limit_for("a") is None
    assert config.glossary == []


def test_a_glossary_file(tmp_path) -> None:
    assert len(load_glossary(write(tmp_path / "g.toml", GLOSSARY))) == 1
    assert load_glossary(write(tmp_path / "g.toml", "")) == []


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[limit]\na = 1", "no setting named 'limit'"),
        ("limits = 1", "'limits' must be a table"),
        ("[limits]\na = 0", "limit of 'a' must be a positive integer"),
        ('[limits]\na = "1"', "limit of 'a' must be a positive integer"),
        ("[limits]\na = true", "limit of 'a' must be a positive integer"),
        ("[limits]\nsettings.title = 1", "put quotes around a key with dots"),
        ("[glossary]\nterm = 'a'", "must be an array of tables"),
        ("[[glossary]]\nword = 'a'", "no setting named 'word'"),
        ("[[glossary]]\nterm = ' '", "needs a 'term'"),
        ("[[glossary]]\nterm = 'a'\nrenderings = 'b'", "must be strings by locale"),
        (
            "[[glossary]]\nterm = 'a'\nrenderings = { fr = 1 }",
            "must be strings by locale",
        ),
        ("[limits", "c.toml: "),
    ],
)
def test_a_mistake_is_named(tmp_path, text: str, message: str) -> None:
    path = write(tmp_path / "c.toml", text)
    with pytest.raises(InputError, match=message) as caught:
        load_config(path)
    assert str(caught.value).startswith(f"{path}: ")


def test_a_missing_file(tmp_path) -> None:
    with pytest.raises(InputError, match="No such file"):
        load_glossary(tmp_path / "none.toml")
