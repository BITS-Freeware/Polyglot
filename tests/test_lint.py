"""Tests for the lint engine and each check.

Each check is tested for both the case it should flag and a false-positive
case it must not flag.
"""

from __future__ import annotations

import json

from polyglot.lint import Config, lint
from polyglot.lint.cldr import plural_categories
from polyglot.lint.config import from_dict as config_from_dict
from polyglot.lint.glossary import check_glossary
from polyglot.lint.issue import has_errors, sort_issues
from polyglot.lint.length import check_length
from polyglot.lint.markup import check_markup
from polyglot.lint.missing import check_missing
from polyglot.lint.model import Normalized
from polyglot.lint.placeholders import check_placeholders, extract_placeholders
from polyglot.lint.plural import check_plural
from polyglot.lint.whitespace import check_whitespace


def make_norm(source: str, values: dict[str, dict[str, dict[str, str]]]) -> Normalized:
    """Build a Normalized from {locale: {key: {label: value}}}."""
    return Normalized(source_locale=source, values=values)


# ---------------------------------------------------------------------------
# Placeholder extraction
# ---------------------------------------------------------------------------


def test_extract_named_and_positional():
    assert extract_placeholders("Hi {name}, {count} items") == ["{name}", "{count}"]
    assert extract_placeholders("Hello, %1$@") == ["%1$@"]
    assert extract_placeholders("%d items") == ["%d"]
    assert extract_placeholders("%lld unread") == ["%lld"]


def test_extract_preserves_order():
    assert extract_placeholders("%1$d and %2$@") == ["%1$d", "%2$@"]


def test_extract_ignores_literal_percent():
    # "100% sure" and "50% off" are literal percents, not placeholders.
    assert extract_placeholders("100% sure") == []
    assert extract_placeholders("50% off") == []


def test_extract_mixed():
    assert extract_placeholders("%d then 100% done") == ["%d"]


# ---------------------------------------------------------------------------
# Placeholder check
# ---------------------------------------------------------------------------


def test_placeholder_mismatch_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"greeting": {"": "Hello, %1$@"}},
            "fr": {"greeting": {"": "Bonjour"}},  # dropped the placeholder
        },
    )
    issues = check_placeholders(norm)
    assert len(issues) == 1
    assert issues[0].check == "placeholder"
    assert issues[0].severity == "error"
    assert issues[0].locale == "fr"


def test_placeholder_match_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"greeting": {"": "Hello, %1$@"}},
            "fr": {"greeting": {"": "Bonjour, %1$@"}},
        },
    )
    assert check_placeholders(norm) == []


def test_placeholder_reorder_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "%1$d %2$d"}},
            "fr": {"msg": {"": "%2$d %1$d"}},
        },
    )
    assert len(check_placeholders(norm)) == 1


# ---------------------------------------------------------------------------
# Missing / stale
# ---------------------------------------------------------------------------


def test_missing_key_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "A"}, "b": {"": "B"}},
            "fr": {"a": {"": "A"}},  # missing b
        },
    )
    issues = check_missing(norm)
    assert len(issues) == 1
    assert issues[0].check == "missing"
    assert issues[0].severity == "error"
    assert issues[0].key == "b"


def test_stale_key_is_warning():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "A"}},
            "fr": {"a": {"": "A"}, "old": {"": "Vieux"}},  # extra key
        },
    )
    issues = check_missing(norm)
    assert len(issues) == 1
    assert issues[0].check == "stale"
    assert issues[0].severity == "warning"


def test_no_missing_when_complete():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "A"}},
            "fr": {"a": {"": "A"}},
        },
    )
    assert check_missing(norm) == []


# ---------------------------------------------------------------------------
# Plural
# ---------------------------------------------------------------------------


def test_plural_missing_category_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"items": {"plural:one": "1 item", "plural:other": "N items"}},
            "fr": {"items": {"plural:other": "N items"}},  # missing one
        },
    )
    issues = check_plural(norm)
    assert len(issues) == 1
    assert issues[0].check == "plural"
    assert issues[0].severity == "error"
    assert "one" in issues[0].message


def test_plural_complete_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"items": {"plural:one": "1 item", "plural:other": "N items"}},
            "fr": {"items": {"plural:one": "1 article", "plural:other": "N articles"}},
        },
    )
    assert check_plural(norm) == []


def test_plural_extra_category_is_warning():
    norm = make_norm(
        "en",
        {
            "en": {"items": {"plural:one": "1", "plural:other": "N"}},
            "ja": {
                "items": {"plural:one": "1", "plural:other": "N"}
            },  # ja only needs other
        },
    )
    issues = check_plural(norm)
    assert len(issues) == 1
    assert issues[0].severity == "warning"
    assert "one" in issues[0].message


def test_plural_not_applied_to_non_plural_key():
    norm = make_norm(
        "en",
        {
            "en": {"title": {"": "Title"}},
            "fr": {"title": {"": "Titre"}},
        },
    )
    assert check_plural(norm) == []


def test_cldr_categories():
    assert plural_categories("ru") == frozenset({"one", "few", "many", "other"})
    assert plural_categories("ja") == frozenset({"other"})
    # Unknown locale falls back to other.
    assert plural_categories("xx") == frozenset({"other"})


# ---------------------------------------------------------------------------
# Markup
# ---------------------------------------------------------------------------


def test_markup_unbalanced_bold_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Hello"}},
            "fr": {"msg": {"": "**Bonjour"}},  # unbalanced **
        },
    )
    issues = check_markup(norm)
    assert len(issues) == 1
    assert issues[0].check == "markup"
    assert issues[0].severity == "error"


def test_markup_balanced_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "**Hello**"}},
            "fr": {"msg": {"": "**Bonjour**"}},
        },
    )
    assert check_markup(norm) == []


def test_markup_unbalanced_link_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "see [docs](x)"}},
            "fr": {"msg": {"": "voir [docs"}},  # unbalanced [ ]
        },
    )
    assert len(check_markup(norm)) == 1


def test_markup_link_without_target_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "see [docs](x)"}},
            "fr": {"msg": {"": "voir [docs]"}},  # label not followed by (target)
        },
    )
    assert len(check_markup(norm)) == 1


def test_markup_single_asterisk_not_flagged():
    # A single * (bullet) must not be flagged.
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "* item"}},
            "fr": {"msg": {"": "* élément"}},
        },
    )
    assert check_markup(norm) == []


# ---------------------------------------------------------------------------
# Whitespace
# ---------------------------------------------------------------------------


def test_whitespace_leading_is_warning():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Hello"}},
            "fr": {"msg": {"": " Bonjour"}},
        },
    )
    issues = check_whitespace(norm)
    assert len(issues) == 1
    assert issues[0].check == "whitespace"
    assert issues[0].severity == "warning"


def test_whitespace_clean_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Hello"}},
            "fr": {"msg": {"": "Bonjour"}},
        },
    )
    assert check_whitespace(norm) == []


# ---------------------------------------------------------------------------
# Length
# ---------------------------------------------------------------------------


def test_length_exceeded_is_warning():
    norm = make_norm(
        "en",
        {
            "en": {"title": {"": "Title"}},
            "fr": {"title": {"": "Un titre beaucoup trop long"}},
        },
    )
    config = config_from_dict({"limits": {"title": 10}})
    issues = check_length(norm, config)
    assert len(issues) == 1
    assert issues[0].check == "length"
    assert issues[0].severity == "warning"


def test_length_within_limit_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"title": {"": "Title"}},
            "fr": {"title": {"": "Titre"}},
        },
    )
    config = config_from_dict({"limits": {"title": 10}})
    assert check_length(norm, config) == []


def test_length_default_applies():
    norm = make_norm(
        "en",
        {
            "en": {"any": {"": "x" * 50}},
        },
    )
    config = config_from_dict({"limits": {"default": 10}})
    issues = check_length(norm, config)
    assert len(issues) == 1


def test_length_no_limit_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"any": {"": "x" * 50}},
        },
    )
    config = Config()
    assert check_length(norm, config) == []


# ---------------------------------------------------------------------------
# Glossary
# ---------------------------------------------------------------------------


def test_glossary_term_dropped_is_error():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Click Submit to save"}},
            "fr": {
                "msg": {"": "Cliquez Envoyer pour sauvegarder"}
            },  # Submit -> Envoyer
        },
    )
    config = config_from_dict(
        {"glossary": [{"term": "Submit", "renderings": {"fr": "Valider"}}]}
    )
    issues = check_glossary(norm, config)
    assert len(issues) == 1
    assert issues[0].check == "glossary"
    assert issues[0].severity == "error"


def test_glossary_term_present_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Click Submit to save"}},
            "fr": {"msg": {"": "Cliquez Valider pour sauvegarder"}},
        },
    )
    config = config_from_dict(
        {"glossary": [{"term": "Submit", "renderings": {"fr": "Valider"}}]}
    )
    assert check_glossary(norm, config) == []


def test_glossary_term_absent_in_source_is_clean():
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Hello"}},
            "fr": {"msg": {"": "Bonjour"}},
        },
    )
    config = config_from_dict({"glossary": [{"term": "Submit"}]})
    assert check_glossary(norm, config) == []


def test_glossary_default_rendering_is_term():
    # No per-locale rendering: the term itself must appear.
    norm = make_norm(
        "en",
        {
            "en": {"msg": {"": "Press OK now"}},
            "fr": {"msg": {"": "Appuyez sur OK maintenant"}},
        },
    )
    config = config_from_dict({"glossary": [{"term": "OK"}]})
    assert check_glossary(norm, config) == []


# ---------------------------------------------------------------------------
# Engine: combined + output + exit code
# ---------------------------------------------------------------------------


def test_engine_combines_and_sorts():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "Hello %1$@"}, "b": {"": "World"}},
            "fr": {"a": {"": "Bonjour"}},  # missing placeholder + missing b
        },
    )
    result = lint(norm, Config())
    checks = {i.check for i in result["issues"]}
    assert "placeholder" in checks
    assert "missing" in checks
    assert result["exit_code"] == 1


def test_engine_clean_is_zero_exit():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "Hello"}},
            "fr": {"a": {"": "Bonjour"}},
        },
    )
    result = lint(norm, Config())
    assert result["issues"] == []
    assert result["exit_code"] == 0
    assert result["text"] == "No issues found."


def test_engine_warnings_only_is_zero_exit():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "Hello"}},
            "fr": {"a": {"": " Bonjour"}},  # whitespace warning only
        },
    )
    result = lint(norm, Config())
    assert result["exit_code"] == 0
    assert has_errors(result["issues"]) is False


def test_render_json_is_valid():
    norm = make_norm(
        "en",
        {
            "en": {"a": {"": "Hello"}},
            "fr": {"a": {"": " Bonjour"}},
        },
    )
    result = lint(norm, Config())
    parsed = json.loads(result["json"])
    assert isinstance(parsed, list)
    assert parsed[0]["check"] == "whitespace"


def test_sort_issues_orders_by_severity():
    from polyglot.lint.issue import Issue

    issues = [
        Issue("c", "warning", "k", "fr", "m"),
        Issue("c", "error", "k", "fr", "m"),
    ]
    ordered = sort_issues(issues)
    assert ordered[0].severity == "error"


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------


def test_config_from_dict_limits():
    config = config_from_dict({"limits": {"default": 20, "title": 5}})
    assert config.limit_for("title") == 5
    assert config.limit_for("other") == 20


def test_config_from_dict_glossary():
    config = config_from_dict({"glossary": [{"term": "X", "renderings": {"fr": "Y"}}]})
    assert config.glossary[0].required("fr") == "Y"
    assert config.glossary[0].required("de") == "X"


def test_config_empty():
    config = config_from_dict({})
    assert config.limit_for("anything") is None
    assert config.glossary == []
