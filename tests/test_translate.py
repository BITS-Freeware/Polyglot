"""Tests for translating tables with a fake model."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from polyglot import tables
from polyglot.lint.config import Config, GlossaryTerm
from polyglot.memory import TranslationMemory
from polyglot.translate import prompt
from polyglot.translate.client import Client, TranslationError
from polyglot.translate.orchestrator import Translator
from tests.support import catalog, plural, unit, write


def run(path: str, target: str, memory: TranslationMemory | None = None, **config):
    """Translate one file; return its table and the result."""
    [table] = tables.load([path])
    memory = memory if memory is not None else TranslationMemory()
    translator = Translator(Client.from_env(), memory, Config(**config))
    translator.translate(table, target)
    return table, translator.result


def test_only_what_is_missing_is_sent(model, tmp_path) -> None:
    strings = {
        "": {},
        "Hello %@": {"comment": "Greeting"},
        "Done": {"localizations": {"fr": unit("Terminé")}},
        "New": {"localizations": {"fr": unit("New", "new")}},
        "Check": {"localizations": {"fr": unit("Vérifier", "needs_review")}},
        "Brand": {"shouldTranslate": False},
        "Old": {"extractionState": "stale"},
        "%@": {},
    }
    table, result = run(write(tmp_path / "c.xcstrings", catalog(strings)), "fr")
    assert [row["text"] for row in model.rows] == ["Hello ⟦0⟧", "New"]
    assert model.rows[0]["comment"] == "Greeting"
    assert model.rows[1]["previous"] == "Done"
    assert (result.from_model, result.from_memory) == (2, 1)
    catalog_after = table.catalog
    assert catalog_after is not None
    assert catalog_after.localization("Hello %@", "fr") == unit("«Hello %@»")
    assert catalog_after.localization("New", "fr") == unit("«New»")
    assert catalog_after.localization("Check", "fr") == unit("Vérifier", "needs_review")
    assert catalog_after.localization("%@", "fr") == unit("%@")


def test_the_prompt_has_the_context(model, tmp_path) -> None:
    path = write(tmp_path / "en.json", '{"home.title": "Your account", "x": "Hi"}')
    glossary = [GlossaryTerm("account", {"fr": "compte"})]
    run(path, "fr", limits={"home.title": 20}, glossary=glossary)
    assert model.rows[0] == {
        "id": "1",
        "text": "Your account",
        "key": "home.title",
        "max_length": 20,
        "terms": {"account": "compte"},
    }
    assert model.rows[1]["previous"] == "Your account"
    [body] = model.requests
    assert body["model"] == "test-model"
    assert "from en to fr" in body["messages"][0]["content"]
    assert model.paths == ["/v1/chat/completions"]


def test_plural_forms_are_those_of_the_target(model, tmp_path) -> None:
    source = plural(one="One file", other="%lld files")
    path = write(
        tmp_path / "c.xcstrings", catalog({"k": {"localizations": {"en": source}}})
    )
    model.answer = lambda row: f"{row['form'].split(':')[0]} {row['text']}"
    table, _ = run(path, "ru")
    # Russian "one" is also for 21, so it can't come from "One file".
    assert table.normalized.variants("ru", "k") == {
        "plural:one": "one %lld files",
        "plural:few": "few %lld files",
        "plural:many": "many %lld files",
        "plural:other": "other %lld files",
    }
    assert model.rows[1]["form"] == "few: 2-4, 22-24, 32-34, …"
    table, _ = run(path, "de")
    assert table.normalized.value("de", "k", "plural:one") == "one One file"
    table, _ = run(path, "ja")
    assert list(table.normalized.variants("ja", "k")) == ["plural:other"]


def test_a_missing_form_is_filled_in(model, tmp_path) -> None:
    strings = {
        "k": {
            "localizations": {
                "en": plural(one="%d file", other="%d files"),
                "pl": plural(one="%d plik", few="%d pliki", other="%d pliku"),
            }
        }
    }
    table, _ = run(write(tmp_path / "c.xcstrings", catalog(strings)), "pl")
    assert len(model.rows) == 1
    assert table.normalized.variants("pl", "k") == {
        "plural:one": "%d plik",
        "plural:few": "%d pliki",
        "plural:other": "%d pliku",
        "plural:many": "«%d files»",
    }


@pytest.mark.parametrize(
    ("source", "target", "sent"),
    [
        (
            unit("Tap"),
            {"variations": {"device": {"mac": unit("K"), "other": unit("T")}}},
            0,
        ),
        (
            {"variations": {"device": {"mac": unit("K"), "other": unit("T")}}},
            unit("T"),
            0,
        ),
        (plural(one="%d a", other="%d b"), unit("%d"), 2),
    ],
)
def test_other_variations_are_kept(
    model, tmp_path, source: dict, target: dict, sent: int
) -> None:
    strings = {"k": {"localizations": {"en": source, "fr": target}}}
    path = write(tmp_path / "c.xcstrings", catalog(strings))
    table, _ = run(path, "fr")
    assert len(model.rows) == sent
    assert table.catalog is not None
    if not sent:
        assert table.catalog.localization("k", "fr") == target


def test_a_string_with_errors_is_not_saved(model, tmp_path) -> None:
    path = write(tmp_path / "en.json", '{"a": "Hi %@", "b": "Bye"}')
    memory = TranslationMemory()
    model.answer = lambda row: "Salut" if "Hi" in row["text"] else "Au revoir"
    table, result = run(path, "fr", memory)
    assert table.normalized.values["fr"] == {"b": {"": "Au revoir"}}
    [bad, good] = result.outcomes
    assert (bad.key, bad.status, bad.values) == ("a", "needs_review", {"": "Salut"})
    assert bad.problems == ["argument 1 (an object (%@)) is missing"]
    assert (good.key, good.status) == ("b", "translated")
    assert memory.data == {"en": {"Bye": {"fr": "Au revoir"}}}


def test_reordered_arguments_get_numbers(model, tmp_path) -> None:
    path = write(tmp_path / "en.json", '{"a": "%@ sent %@"}')
    model.answer = lambda row: "⟦1⟧ von ⟦0⟧"
    table, _ = run(path, "de")
    assert table.normalized.text("de", "a") == "%2$@ von %1$@"


def test_the_memory_is_used_and_learns(model, tmp_path) -> None:
    memory = TranslationMemory(
        {"en": {"Hi": {"fr": "Salut"}, "Hi %@": {"fr": "Salut"}}}
    )
    path = write(tmp_path / "en.json", '{"a": "Hi", "b": "Hi %@", "c": "Bye"}')
    write(tmp_path / "fr.json", '{"c": "Ciao"}')
    [table] = tables.load([path, str(tmp_path / "fr.json")])
    translator = Translator(Client.from_env(), memory)
    translator.translate(table, "fr")
    # The memory's text for "b" lost its argument, so the model is asked.
    assert [row["text"] for row in model.rows] == ["Hi ⟦0⟧"]
    assert translator.result.from_memory == 1
    assert table.normalized.text("fr", "a") == "Salut"
    assert memory.lookup("en", "Hi %@", "fr") == "«Hi %@»"
    # A person's translation in the file is an approved one.
    assert memory.lookup("en", "Bye", "fr") == "Ciao"


def test_memory_file(tmp_path) -> None:
    path = tmp_path / "x" / "memory.json"
    memory = TranslationMemory.load(path)
    memory.store("en", "%d files", "ru", "few", "plural:few")
    memory.store("en", "%d files", "ru", "many", "sub:n/plural:many")
    memory.store("en", "%d files", "ru", "plain")
    memory.save(path)
    again = TranslationMemory.load(path)
    assert len(again) == 3
    assert again.lookup("en", "%d files", "ru", "plural:few") == "few"
    assert again.lookup("en", "%d files", "ru", "plural:one") is None
    assert again.lookup("en", "%d files", "ru") == "plain"


@pytest.mark.parametrize(
    "text", ["[]", '{"en": []}', '{"en": {"a": "b"}}', "{", "\x00"]
)
def test_a_bad_memory_file_is_refused(tmp_path, text: str) -> None:
    path = write(tmp_path / "memory.json", text)
    with pytest.raises(ValueError, match="memory.json"):
        TranslationMemory.load(path)


def test_a_batch_with_a_bad_answer_is_split(model, tmp_path) -> None:
    path = write(tmp_path / "en.json", json.dumps({c: f"Text {c}" for c in "abcd"}))
    model.raw = ['{"1": "x"}', "Sorry, no."]
    table, result = run(path, "fr")
    assert [len(json.loads(b["messages"][1]["content"])) for b in model.requests] == [
        4,
        2,
        1,
        1,
        2,
    ]
    assert table.normalized.keys() == list("abcd")
    assert len(table.normalized.values["fr"]) == 4
    assert {o.status for o in result.outcomes} == {"translated"}


def test_a_string_without_an_answer_is_reported(model, tmp_path) -> None:
    path = write(tmp_path / "en.json", '{"a": "A"}')
    model.raw = ["no"]
    _, result = run(path, "fr")
    assert result.outcomes[0].problems == ["the model gave no usable answer"]


def test_a_model_that_never_answers_well_stops_the_run(model, tmp_path) -> None:
    path = write(tmp_path / "en.json", json.dumps({c: c for c in "abcdefgh"}))
    model.raw = ["no"] * 50
    with pytest.raises(TranslationError, match="the model's answers can't be used"):
        run(path, "fr")
    assert len(model.requests) < 10


@pytest.mark.parametrize(
    "answer",
    [
        '{"1": "a", "2": "b"}',
        '```json\n{"1": "a", "2": "b"}\n```',
        '<think>{"1": "x"}</think>\nHere: {"1": "a", "2": "b"}',
        '{"2": "b", "1": "a", "3": "c"}',
    ],
)
def test_reading_an_answer(answer: str) -> None:
    assert prompt.read(answer, 2) == ["a", "b"]


@pytest.mark.parametrize(
    "answer", ["", "[]", '["a", "b"]', '{"1": "a"}', '{"1": 1, "2": 2}']
)
def test_refusing_an_answer(answer: str) -> None:
    with pytest.raises(prompt.BadAnswer):
        prompt.read(answer, 2)


def test_batches() -> None:
    items = [prompt.Item("k", "", "x", "x" * 100) for _ in range(100)]
    assert [len(b) for b in prompt.batches(items, 40, 10**6)] == [40, 40, 20]
    size = items[0].size()
    assert [len(b) for b in prompt.batches(items[:5], 40, 2 * size)] == [2, 2, 1]
    assert [len(b) for b in prompt.batches(items[:2], 40, 1)] == [1, 1]


CORPUS = Path(__file__).parent / "fixtures" / "corpus.xcstrings"


@pytest.mark.parametrize("target", ["es", "pl", "zh-Hans", "cy", "lv"])
def test_the_whole_corpus(model, tmp_path, target: str) -> None:
    path = write(tmp_path / "c.xcstrings", CORPUS.read_bytes())
    table, result = run(path, target)
    assert [o for o in result.outcomes if o.status != "translated"] == []
    table.save()
    before, after = CORPUS.read_text("utf-8"), Path(path).read_text("utf-8")
    # Only new lines, apart from a comma after what used to be the last one.
    old = [line.rstrip(",") for line in before.splitlines()]
    new = iter([line.rstrip(",") for line in after.splitlines()])
    assert all(line in new for line in old)
    # Nothing is left for a second run.
    count = len(model.requests)
    _, second = run(path, target)
    assert second.outcomes == []
    assert len(model.requests) == count


@pytest.mark.parametrize("name", ["en.lproj/F.stringsdict"])
def test_a_stringsdict(model, tmp_path, name: str) -> None:
    from tests.test_stringsdict import SAMPLE

    table, result = run(write(tmp_path / name, SAMPLE), "pl")
    assert [o.problems for o in result.outcomes] == [[], [], [], []]
    [path] = table.save()
    [again] = tables.load([str(tmp_path / name), str(path)])
    assert again.normalized.variants("pl", "files") == {
        "": "«%#@files@ in %@»",
        "sub:files/plural:one": "«%d file»",
        "sub:files/plural:few": "«%d files»",
        "sub:files/plural:many": "«%d files»",
        "sub:files/plural:other": "«%d files»",
    }


def test_a_variable_without_forms_is_not_claimed(model, tmp_path) -> None:
    broken = {
        **unit("%#@files@"),
        "substitutions": {"files": {"argNum": 1, "formatSpecifier": "lld"}},
    }
    path = write(
        tmp_path / "c.xcstrings", catalog({"k": {"localizations": {"en": broken}}})
    )
    _, result = run(path, "fr")
    assert [o.status for o in result.outcomes] == ["needs_review"]
