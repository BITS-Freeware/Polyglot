"""Tests for the review module (M5): status, coverage, report and diff."""

from __future__ import annotations

import pytest

from polyglot.lint.model import Normalized
from polyglot.review import coverage, diff, key_status, report


@pytest.fixture
def normalized() -> Normalized:
    return Normalized(
        source_locale="en",
        values={
            "en": {
                "greeting": {"": "Hello %@, you have %1$d items"},
                "plain": {"": "Settings"},
                "missing_key": {"": "Bye"},
            },
            "fr": {
                "greeting": {"": "Bonjour %@, vous avez %1$d articles"},
                "plain": {"": "Réglages"},
            },
            "de": {
                "greeting": {"": "Hallo"},
                "plain": {"": "Einstellungen"},
            },
        },
    )


def test_key_status_translated(normalized):
    assert key_status(normalized, "fr", "greeting") == "translated"
    assert key_status(normalized, "fr", "plain") == "translated"


def test_key_status_missing(normalized):
    assert key_status(normalized, "fr", "missing_key") == "missing"
    assert key_status(normalized, "de", "missing_key") == "missing"


def test_key_status_needs_review(normalized):
    # de greeting drops the placeholders -> placeholder error -> needs_review
    assert key_status(normalized, "de", "greeting") == "needs_review"
    # de plain is clean -> translated
    assert key_status(normalized, "de", "plain") == "translated"


def test_coverage_fr(normalized):
    assert coverage(normalized, "fr") == {
        "translated": 2,
        "needs_review": 0,
        "missing": 1,
        "total": 3,
        "coverage": 67,
    }


def test_coverage_de(normalized):
    assert coverage(normalized, "de") == {
        "translated": 1,
        "needs_review": 1,
        "missing": 1,
        "total": 3,
        "coverage": 33,
    }


def test_report_excludes_source(normalized):
    result = report(normalized)
    assert set(result) == {"fr", "de"}
    assert result["fr"]["translated"] == 2
    assert result["de"]["needs_review"] == 1


def test_diff_lists_every_source_key(normalized):
    rows = diff(normalized, "fr")
    assert [row["key"] for row in rows] == ["greeting", "plain", "missing_key"]
    by_key = {row["key"]: row for row in rows}
    assert by_key["greeting"]["status"] == "translated"
    assert by_key["greeting"]["source"] == "Hello %@, you have %1$d items"
    assert by_key["greeting"]["target"] == "Bonjour %@, vous avez %1$d articles"
    assert by_key["missing_key"]["status"] == "missing"
    assert by_key["missing_key"]["target"] == ""


def test_diff_needs_review_row(normalized):
    rows = diff(normalized, "de")
    by_key = {row["key"]: row for row in rows}
    assert by_key["greeting"]["status"] == "needs_review"
    assert by_key["greeting"]["target"] == "Hallo"
