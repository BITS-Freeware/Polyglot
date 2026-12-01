"""Tests for the ``polyglot report`` and ``polyglot diff`` CLI subcommands.

These are pure (no model calls): they load a string file and summarize
coverage or list per-key status. A fixture with two target locales
exercises all three statuses: translated, needs_review and missing.
"""

from __future__ import annotations

import json

import pytest

from polyglot.cli import main


def _write_xcstrings(tmp_path) -> str:
    path = tmp_path / "Localizable.xcstrings"
    path.write_text(
        '{"sourceLanguage": "en", "strings": {'
        '"greeting": {"localizations": {'
        '"en": {"stringUnit": {"value": "Hello %@, you have %1$d items"}},'
        '"fr": {"stringUnit": {"value": "Bonjour %@, vous avez %1$d articles"}},'
        '"de": {"stringUnit": {"value": "Hallo"}}}},'
        '"plain": {"localizations": {'
        '"en": {"stringUnit": {"value": "Settings"}},'
        '"fr": {"stringUnit": {"value": "Réglages"}},'
        '"de": {"stringUnit": {"value": "Einstellungen"}}}},'
        '"missing_key": {"localizations": {'
        '"en": {"stringUnit": {"value": "Bye"}}}}}}'
    )
    return str(path)


def test_report_text(tmp_path, capsys):
    path = _write_xcstrings(tmp_path)
    code = main(["report", path])
    out = capsys.readouterr().out
    assert code == 0
    assert "fr: 2/3 translated (67%), 0 needs_review, 1 missing" in out
    assert "de: 1/3 translated (33%), 1 needs_review, 1 missing" in out


def test_report_json(tmp_path, capsys):
    path = _write_xcstrings(tmp_path)
    code = main(["report", path, "--json"])
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out)
    assert set(data) == {"fr", "de"}
    assert data["fr"] == {
        "translated": 2,
        "needs_review": 0,
        "missing": 1,
        "total": 3,
        "coverage": 67,
    }
    assert data["de"]["needs_review"] == 1
    assert data["de"]["coverage"] == 33


def test_diff_text(tmp_path, capsys):
    path = _write_xcstrings(tmp_path)
    code = main(["diff", path, "--target", "fr"])
    out = capsys.readouterr().out
    assert code == 0
    assert "translated: greeting" in out
    assert "translated: plain" in out
    assert "missing: missing_key" in out
    assert "Bonjour %@, vous avez %1$d articles" in out


def test_diff_json(tmp_path, capsys):
    path = _write_xcstrings(tmp_path)
    code = main(["diff", path, "--target", "de", "--json"])
    out = capsys.readouterr().out
    assert code == 0
    rows = json.loads(out)
    by_key = {row["key"]: row for row in rows}
    assert by_key["greeting"]["status"] == "needs_review"
    assert by_key["greeting"]["target"] == "Hallo"
    assert by_key["plain"]["status"] == "translated"
    assert by_key["missing_key"]["status"] == "missing"
    assert by_key["missing_key"]["target"] == ""


def test_diff_requires_target(tmp_path):
    path = _write_xcstrings(tmp_path)
    with pytest.raises(SystemExit):
        main(["diff", path])


def test_report_missing_file(tmp_path, capsys):
    code = main(["report", str(tmp_path / "nope.xcstrings")])
    assert code == 2
    assert "polyglot:" in capsys.readouterr().err
