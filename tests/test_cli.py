"""Tests for the command line."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from polyglot import __version__
from polyglot.cli import main
from tests.support import catalog, plural, unit, write

CORPUS = Path(__file__).parent / "fixtures" / "corpus.xcstrings"


@pytest.fixture
def files(tmp_path) -> list[str]:
    """English and French .strings files with one error and one gap."""
    return [
        write(
            tmp_path / "en.lproj/A.strings", '"a" = "Hi %@"; "b" = "Bye"; "c" = "OK";'
        ),
        write(tmp_path / "fr.lproj/A.strings", '"a" = "Salut"; "c" = "OK";'),
    ]


def test_version_and_module() -> None:
    out = subprocess.run(
        [sys.executable, "-m", "polyglot", "--version"], capture_output=True, text=True
    )
    assert out.stdout == f"polyglot {__version__}\n"


@pytest.mark.parametrize(
    "arguments",
    [[], ["lint"], ["translate", "en.json"], ["diff", "en.json"], ["nothing"]],
)
def test_a_missing_argument_exits_two(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        main(arguments)
    assert caught.value.code == 2


@pytest.mark.parametrize(
    "arguments",
    [
        ["lint", "none.json"],
        ["lint", str(CORPUS), "--config", "none.toml"],
        ["report", str(CORPUS), "--glossary", "none.toml"],
        ["report", str(CORPUS), "--source", "xx"],
        ["diff", str(CORPUS), "--target", "../x"],
        ["translate", str(CORPUS), "--target", "fr"],  # no endpoint
    ],
)
def test_bad_input_exits_two(arguments: list[str], capsys, monkeypatch) -> None:
    monkeypatch.delenv("POLYGLOT_BASE_URL", raising=False)
    assert main(arguments) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("polyglot: ")
    assert captured.err.count("\n") == 1


def test_lint(files, capsys) -> None:
    assert main(["lint", *files]) == 1
    fr = files[1]
    assert capsys.readouterr().out == (
        f"{fr}: fr a [error] placeholder: argument 1 (an object (%@)) is missing\n"
        f"{fr}: fr b [error] missing: key is present in en but missing in fr\n"
    )


def test_lint_json(files, capsys) -> None:
    assert main(["lint", "--json", *files]) == 1
    rows = json.loads(capsys.readouterr().out)
    assert [(row["check"], row["key"], row["file"]) for row in rows] == [
        ("placeholder", "a", files[1]),
        ("missing", "b", files[1]),
    ]


def test_lint_clean(capsys) -> None:
    assert main(["lint", str(CORPUS)]) == 0
    assert "[error]" not in capsys.readouterr().out


def test_lint_with_a_config_and_a_glossary(tmp_path, capsys) -> None:
    en = write(tmp_path / "en.json", '{"a": "Open file"}')
    fr = write(tmp_path / "fr.json", '{"a": "Ouvrir"}')
    config = write(
        tmp_path / "c.toml", '[limits]\ndefault = 3\n[[glossary]]\nterm="Open"'
    )
    glossary = write(tmp_path / "g.toml", '[[glossary]]\nterm = "file"')
    main(["lint", en, fr, "--config", config, "--glossary", glossary, "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert [row["check"] for row in rows] == [
        "glossary",
        "glossary",
        "length",
        "length",
    ]


def test_report(files, capsys) -> None:
    assert main(["report", *files]) == 0
    out = capsys.readouterr().out
    assert out == "fr: 1/3 translated (33%), 1 needs_review, 1 missing\n"
    main(["report", "--json", *files])
    assert json.loads(capsys.readouterr().out) == [
        {
            "file": files[1],
            "locale": "fr",
            "translated": 1,
            "needs_review": 1,
            "missing": 1,
            "total": 3,
            "coverage": 33,
        }
    ]


def test_report_counts_what_a_person_marked(tmp_path, capsys) -> None:
    strings = {
        "a": {"localizations": {"fr": unit("b", "needs_review")}},
        **{f"k{i}": {"localizations": {"fr": unit("x")}} for i in range(999)},
    }
    main(["report", write(tmp_path / "c.xcstrings", catalog(strings))])
    out = capsys.readouterr().out
    assert out == "fr: 999/1000 translated (99%), 1 needs_review, 0 missing\n"


def test_report_without_targets(tmp_path, capsys) -> None:
    assert main(["report", write(tmp_path / "en.json", "{}")]) == 0
    assert capsys.readouterr().out == "no target locales found\n"


def test_diff(tmp_path, capsys) -> None:
    strings = {
        "Hi": {"localizations": {"fr": unit("Salut")}},
        "k": {
            "localizations": {
                "en": plural(one="%d a", other="%d b"),
                "fr": plural(one="%d c", other="%d d"),
            }
        },
        "Bye": {},
    }
    path = write(tmp_path / "c.xcstrings", catalog(strings))
    assert main(["diff", path, "--target", "FR"]) == 0
    assert capsys.readouterr().out == (
        "translated: Hi\n  en: Hi\n  fr: Salut\n"
        "translated: k\n"
        "  en (plural:one): %d a\n  fr (plural:one): %d c\n"
        "  en (plural:other): %d b\n  fr (plural:other): %d d\n"
        "missing: Bye\n  en: Bye\n  fr: \n"
    )
    main(["diff", path, "--target", "de", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert {row["status"] for row in rows} == {"missing"}


def test_translate_writes_the_files(model, files, tmp_path, capsys) -> None:
    memory = str(tmp_path / "memory.json")
    arguments = ["translate", *files, "--target", "fr", "--target", "de"]
    assert main([*arguments, "--memory", memory]) == 0
    de = str(tmp_path / "de.lproj/A.strings")
    assert capsys.readouterr().out == (
        f"fr: 1 translated\nde: 3 translated\nwrote {files[1]}\nwrote {de}\n"
    )
    assert Path(files[1]).read_text() == (
        '"a" = "Salut"; "c" = "OK";\n"b" = "«Bye»";\n'
    )
    assert Path(de).read_text() == '"a" = "«Hi %@»";\n"b" = "«Bye»";\n"c" = "«OK»";\n'
    assert json.loads(Path(memory).read_text())["en"]["Bye"] == {
        "de": "«Bye»",
        "fr": "«Bye»",
    }
    assert main(arguments) == 0
    assert capsys.readouterr().out == "Nothing to translate.\n"


def test_translate_dry_run(model, files, tmp_path, capsys) -> None:
    before = Path(files[1]).read_bytes()
    memory = tmp_path / "memory.json"
    arguments = ["--target", "fr", "--dry-run", "--json", "--memory", str(memory)]
    assert main(["translate", *files, *arguments]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["written"] == []
    assert result["from_model"] == 1
    assert result["outcomes"][0]["values"] == {"": "«Bye»"}
    assert Path(files[1]).read_bytes() == before
    assert not memory.exists()


def test_translate_reports_what_it_did_not_save(model, tmp_path, capsys) -> None:
    path = write(tmp_path / "en.json", '{"a": "Hi %@"}')
    model.answer = lambda row: "Salut"
    assert main(["translate", path, "--target", "fr"]) == 0
    assert capsys.readouterr().out == (
        "fr: 0 translated, 1 needs_review\n"
        "  needs_review: a\n"
        "    not saved: Salut\n"
        "    problem: argument 1 (an object (%@)) is missing\n"
    )
    assert not (tmp_path / "fr.json").exists()


def test_translate_keeps_what_is_done_when_the_endpoint_fails(
    model, tmp_path, capsys
) -> None:
    path = write(
        tmp_path / "en.json", json.dumps({f"k{i}": f"T{i}" for i in range(50)})
    )
    answer = model.reply

    def reply(body: dict) -> bytes:
        model.failures = [(401, {})]
        return answer(body)

    model.reply = reply
    assert main(["translate", path, "--target", "fr"]) == 1
    captured = capsys.readouterr()
    assert captured.err == 'polyglot: HTTP 401: {"error": "no"}\n'
    assert "fr: 40 translated" in captured.out
    assert len(json.loads((tmp_path / "fr.json").read_text())) == 40


def test_text_that_the_terminal_cannot_show(tmp_path) -> None:
    path = write(tmp_path / "en.json", '{"a": "\\ud83d é"}')
    write(tmp_path / "fr.json", '{"a": "b"}')
    out = subprocess.run(
        [sys.executable, "-m", "polyglot", "diff", path, str(tmp_path / "fr.json")]
        + ["--target", "fr"],
        capture_output=True,
    )
    assert out.returncode == 0
    assert b"\\ud83d" in out.stdout
