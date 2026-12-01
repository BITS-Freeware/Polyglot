"""Tests for the polyglot CLI."""

from polyglot import __version__
from polyglot.cli import build_parser, main


def test_version_matches_package() -> None:
    assert __version__ == "0.1.0"


def test_main_with_no_arguments_returns_zero() -> None:
    assert main([]) == 0


def test_parser_reports_version() -> None:
    parser = build_parser()
    try:
        parser.parse_args(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    else:
        raise AssertionError("--version should exit")


# ---------------------------------------------------------------------------
# lint subcommand
# ---------------------------------------------------------------------------


def test_lint_clean_xcstrings_exits_zero(tmp_path, capsys) -> None:
    path = tmp_path / "Localizable.xcstrings"
    path.write_text(
        '{"sourceLanguage": "en", "strings": {'
        '"hello": {"localizations": {'
        '"en": {"stringUnit": {"value": "Hello"}},'
        '"fr": {"stringUnit": {"value": "Bonjour"}}}}}}'
    )
    assert main(["lint", str(path)]) == 0
    out = capsys.readouterr().out
    assert "No issues found." in out


def test_lint_missing_translation_exits_one(tmp_path, capsys) -> None:
    path = tmp_path / "Localizable.xcstrings"
    path.write_text(
        '{"sourceLanguage": "en", "strings": {'
        '"hello": {"localizations": {'
        '"en": {"stringUnit": {"value": "Hello"}},'
        '"fr": {"stringUnit": {"value": "Bonjour"}}}},'
        '"bye": {"localizations": {'
        '"en": {"stringUnit": {"value": "Bye"}}}}}}'
    )
    assert main(["lint", str(path)]) == 1
    out = capsys.readouterr().out
    assert "missing" in out


def test_lint_json_output_is_valid(tmp_path, capsys) -> None:
    import json

    path = tmp_path / "Localizable.xcstrings"
    path.write_text(
        '{"sourceLanguage": "en", "strings": {'
        '"hello": {"localizations": {'
        '"en": {"stringUnit": {"value": "Hello %1$@"}},'
        '"fr": {"stringUnit": {"value": "Bonjour"}}}}}}'
    )
    assert main(["lint", "--json", str(path)]) == 1
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert any(i["check"] == "placeholder" for i in parsed)


def test_lint_missing_file_exits_two(tmp_path, capsys) -> None:
    assert main(["lint", str(tmp_path / "nope.strings")]) == 2
    err = capsys.readouterr().err
    assert "no such file" in err


def test_lint_strings_files_by_locale(tmp_path, capsys) -> None:
    en = tmp_path / "en.strings"
    en.write_text('"hello" = "Hello";\n')
    fr = tmp_path / "fr.strings"
    fr.write_text('"hello" = "Bonjour";\n')
    assert main(["lint", str(en), str(fr), "--source", "en"]) == 0
    assert "No issues found." in capsys.readouterr().out


def test_lint_glossary_flag_enforces_term(tmp_path, capsys) -> None:
    path = tmp_path / "Localizable.xcstrings"
    path.write_text(
        '{"sourceLanguage": "en", "strings": {'
        '"k": {"localizations": {'
        '"en": {"stringUnit": {"value": "use the widget"}},'
        '"fr": {"stringUnit": {"value": "utilise la piece"}}}}}}'
    )
    glossary = tmp_path / "glossary.toml"
    glossary.write_text(
        '[[glossary]]\nterm = "widget"\nrenderings = { fr = "widget" }\n',
        encoding="utf-8",
    )
    assert main(["lint", "--glossary", str(glossary), str(path)]) == 1
    out = capsys.readouterr().out
    assert "glossary" in out
