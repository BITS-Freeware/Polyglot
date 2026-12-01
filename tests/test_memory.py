"""Tests for M3: glossary file loading and translation memory."""

from __future__ import annotations

import json

from polyglot.lint.config import load_glossary
from polyglot.memory import TranslationMemory

# --- glossary.toml -------------------------------------------------------


def test_load_glossary_bare_array(tmp_path) -> None:
    p = tmp_path / "glossary.toml"
    p.write_text(
        """
[[glossary]]
term = "do not translate"
renderings = { fr = "ne pas traduire" }

[[glossary]]
term = "brand name"
""",
        encoding="utf-8",
    )
    terms = load_glossary(p)
    assert [t.term for t in terms] == ["do not translate", "brand name"]
    assert terms[0].required("fr") == "ne pas traduire"
    # no rendering for fr -> falls back to the term itself
    assert terms[1].required("fr") == "brand name"


def test_load_glossary_empty(tmp_path) -> None:
    p = tmp_path / "glossary.toml"
    p.write_text("", encoding="utf-8")
    assert load_glossary(p) == []


def test_glossary_enforcement_flags_missing_rendering() -> None:
    from polyglot.lint.config import Config, GlossaryTerm
    from polyglot.lint.glossary import check_glossary
    from polyglot.lint.model import Normalized

    normalized = Normalized(
        source_locale="en",
        values={
            "en": {"k": {"": "use the widget"}},
            "de": {"k": {"": "nutze das Teil"}},
        },
    )
    cfg = Config(glossary=[GlossaryTerm(term="widget", renderings={"de": "Widget"})])
    issues = check_glossary(normalized, cfg)
    assert any(i.check == "glossary" and i.locale == "de" for i in issues)


def test_glossary_enforcement_passes_when_rendering_present() -> None:
    from polyglot.lint.config import Config, GlossaryTerm
    from polyglot.lint.glossary import check_glossary
    from polyglot.lint.model import Normalized

    normalized = Normalized(
        source_locale="en",
        values={
            "en": {"k": {"": "use the widget"}},
            "de": {"k": {"": "nutze das Widget"}},
        },
    )
    cfg = Config(glossary=[GlossaryTerm(term="widget", renderings={"de": "Widget"})])
    assert check_glossary(normalized, cfg) == []


# --- translation memory --------------------------------------------------


def test_memory_lookup_miss_then_hit(tmp_path) -> None:
    tm = TranslationMemory()
    assert tm.lookup("en", "Hello", "fr") is None
    tm.store("en", "Hello", "fr", "Bonjour")
    assert tm.lookup("en", "Hello", "fr") == "Bonjour"
    # a different target locale is still a miss
    assert tm.lookup("en", "Hello", "de") is None


def test_memory_round_trip_file(tmp_path) -> None:
    path = tmp_path / "tm.json"
    tm = TranslationMemory()
    tm.store("en", "Hello, %1$@", "fr", "Bonjour, %1$@")
    tm.store("en", "%d item", "fr", "%d article")
    tm.save(path)

    reloaded = TranslationMemory.load(path)
    assert reloaded.lookup("en", "Hello, %1$@", "fr") == "Bonjour, %1$@"
    assert reloaded.lookup("en", "%d item", "fr") == "%d article"
    assert len(reloaded) == 2


def test_memory_load_missing_file_is_empty(tmp_path) -> None:
    tm = TranslationMemory.load(tmp_path / "does-not-exist.json")
    assert len(tm) == 0
    assert tm.lookup("en", "x", "fr") is None


def test_memory_reuse_preserves_placeholders(tmp_path) -> None:
    """A reused translation must keep the source placeholders intact."""
    path = tmp_path / "tm.json"
    tm = TranslationMemory()
    tm.store("en", "Hello, %1$@", "fr", "Bonjour, %1$@")
    tm.save(path)

    reloaded = TranslationMemory.load(path)
    reused = reloaded.lookup("en", "Hello, %1$@", "fr")
    assert reused == "Bonjour, %1$@"
    assert "%1$@" in reused


def test_memory_file_is_valid_json(tmp_path) -> None:
    path = tmp_path / "tm.json"
    tm = TranslationMemory()
    tm.store("en", "a", "fr", "b")
    tm.save(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"en": {"a": {"fr": "b"}}}
