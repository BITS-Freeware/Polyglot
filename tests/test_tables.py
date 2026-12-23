"""Tests for finding the locale of a file, grouping files, and saving."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from polyglot import tables
from polyglot.errors import InputError
from tests.support import catalog, unit, write


def _load(root: Path, files: dict[str, str], source: str | None = None):
    return tables.load(
        [write(root / name, text) for name, text in files.items()], source
    )


@pytest.mark.parametrize(
    ("english", "french"),
    [
        ("en.lproj/A.strings", "fr.lproj/A.strings"),
        ("en.strings", "fr.strings"),
        ("A.en.strings", "A.fr.strings"),
        ("en/A.strings", "fr/A.strings"),
        ("old/en.strings", "new/fr.strings"),
        ("Base.lproj/A.strings", "fr.lproj/A.strings"),
        ("en-GB.lproj/A.strings", "en.lproj/A.strings"),
    ],
)
def test_the_path_names_the_locale(tmp_path, english: str, french: str) -> None:
    [table] = _load(tmp_path, {english: '"a" = "b";', french: '"a" = "c";'})
    assert len(table.normalized.locales()) == 2
    assert table.normalized.source_locale == "en"


def test_files_of_other_tables_stay_apart(tmp_path) -> None:
    files = {
        "x/en.lproj/A.strings": '"a" = "1";',
        "x/fr.lproj/A.strings": '"a" = "2";',
        "x/en.lproj/B.strings": '"a" = "3";',
        "y/en.lproj/A.strings": '"a" = "4";',
        "y/fr.lproj/A.strings": '"a" = "5";',
        "en.json": '{"a": "6"}',
        "c.xcstrings": catalog({"a": {}}).decode(),
    }
    loaded = _load(tmp_path, files)
    texts = [table.normalized.text("en", "a") for table in loaded]
    assert sorted(texts) == ["1", "3", "4", "6", "a"]
    paths = {table.path_for("fr") for table in loaded}
    assert str(tmp_path / "y/fr.lproj/A.strings") in paths


def test_an_explicit_locale(tmp_path) -> None:
    path = write(tmp_path / "strings.json", '{"a": "b"}')
    [table] = tables.load([f"de={path}"])
    assert table.normalized.source_locale == "de"
    with pytest.raises(InputError, match="can't tell where to put fr"):
        table.add_locale("fr")


def test_the_source_locale(tmp_path) -> None:
    files = {"fr.json": '{"a": "b"}', "en.json": '{"a": "c"}'}
    [table] = _load(tmp_path, files)
    assert table.normalized.source_locale == "en"
    [table] = _load(tmp_path, files, "fr")
    assert table.normalized.source_locale == "fr"
    [table] = _load(tmp_path / "x", {"fr.json": '{"a": "b"}'})
    assert table.normalized.source_locale == "fr"


def test_the_source_of_a_catalog(tmp_path) -> None:
    data = catalog({"a": {"localizations": {"fr": unit("b")}}}, "en").decode()
    [table] = _load(tmp_path, {"c.xcstrings": data}, "fr")
    assert table.normalized.keys() == ["a"]
    assert table.normalized.text("fr", "a") == "b"
    with pytest.raises(InputError, match="no strings in the source language de"):
        _load(tmp_path, {"c.xcstrings": data}, "de")


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"app.json": "{}"}, "no locale in this path"),
        ({"en.txt": ""}, "unknown kind of file"),
        ({"en.json": "{"}, "en.json: invalid JSON"),
        ({"fr.json": "{}", "de.json": "{}"}, "no file for the source language en"),
        ({"en.json": "{}", "x/en.json": "{}", "y/en.json": "{}"}, None),
        ({"en.lproj/a.json": "{}", "en/a.json": "{}"}, None),
        ({"pt_BR.json": "{}", "pt-br.json": "{}", "en.json": "{}"}, "two files for"),
    ],
)
def test_unusable_input(tmp_path, files: dict, message: str | None) -> None:
    if message is None:
        assert len(_load(tmp_path, files)) == len(files)
        return
    with pytest.raises(InputError, match=message):
        _load(tmp_path, files)


def test_missing_file_and_folder(tmp_path) -> None:
    with pytest.raises(InputError, match="No such file"):
        tables.load([str(tmp_path / "en.json")])
    (tmp_path / "fr.json").mkdir()
    with pytest.raises(InputError, match="fr.json"):
        tables.load([str(tmp_path / "fr.json")])


def test_a_new_locale_gets_a_file_next_to_the_source(tmp_path) -> None:
    [table] = _load(tmp_path, {"en.lproj/A.strings": '/* C */\n"a" = "b";'})
    assert table.add_locale("fr") == "fr"
    table.put("fr", "a", {"": "c"})
    assert table.save() == [tmp_path / "fr.lproj" / "A.strings"]
    assert (tmp_path / "fr.lproj/A.strings").read_text() == '/* C */\n"a" = "c";\n'
    assert table.save() == []


def test_an_existing_file_that_was_not_listed_is_kept(tmp_path) -> None:
    [table] = _load(tmp_path, {"en.json": '{"a": "b", "c": "d"}'})
    write(tmp_path / "fr.json", '{"a": "keep"}')
    table.add_locale("fr")
    assert table.normalized.text("fr", "a") == "keep"
    table.put("fr", "c", {"": "new"})
    table.save()
    assert (tmp_path / "fr.json").read_text() == '{"a": "keep", "c": "new"}'


def test_a_known_locale_keeps_its_spelling(tmp_path) -> None:
    [table] = _load(tmp_path, {"en.json": "{}", "pt_BR.json": "{}"})
    assert table.add_locale("pt-BR") == "pt_BR"
    with pytest.raises(InputError, match="not a locale"):
        table.add_locale("../fr")


def test_write_file_keeps_links_and_permissions(tmp_path) -> None:
    real = tmp_path / "real.json"
    write(real, "old")
    real.chmod(0o640)
    link = tmp_path / "link.json"
    link.symlink_to(real)
    tables.write_file(link, b"new")
    assert link.is_symlink()
    assert real.read_bytes() == b"new"
    assert real.stat().st_mode & 0o777 == 0o640
    assert sorted(os.listdir(tmp_path)) == ["link.json", "real.json"]
