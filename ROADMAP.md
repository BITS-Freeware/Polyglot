# Roadmap

Goal: Polyglot 0.1.0, a Python 3.12 CLI (`polyglot`) that lints and machine-translates app string files safely enough that a reviewer only checks meaning, never mechanics.

Fixed choices: Python 3.12+, standard library plus `pytest` and `ruff` for development (no runtime dependencies; HTTP through `urllib`); MIT license; `scripts/check.sh` runs `ruff check`, `ruff format --check` and `pytest`, exactly as CI does on `ubuntu-latest`. The model endpoint, model name and key come from environment variables (`POLYGLOT_BASE_URL`, `POLYGLOT_MODEL`, `POLYGLOT_API_KEY`); tests never call a real endpoint (use a fake server in tests).

## M0: Skeleton and CI
Package layout (`src/polyglot/`), `pyproject.toml`, entry point, `scripts/check.sh`, CI.
Done when: check passes locally and on CI.

## M1: Readers and writers
Lossless round-trip for `.xcstrings` (keep key order, comments, states, variations by plural and device), `.strings` (UTF-8 and UTF-16), `.stringsdict`, and flat JSON.
Done when: round-trip tests pass on fixtures for each format, byte-for-byte where the format allows.

## M2: Lint
Checks per target language: missing or stale translations, placeholder mismatches (`%@`, `%1$d`, `%lld`, `{name}`), plural categories required by CLDR for that language, markup and Markdown balance, leading/trailing whitespace, length limits per key, and glossary terms. Output as text and as JSON; nonzero exit on errors.
Done when: each check has tests, including false-positive cases.

## M3: Glossary and translation memory
`glossary.toml` (do-not-translate terms, required renderings per language) and a translation memory file that reuses past approved translations.
Done when: tests cover glossary enforcement and memory reuse.

## M4: Translate
`polyglot translate` sends small batches (by default 40 strings or 6,000 characters, whichever is less) with context (comments, key, neighbors, glossary), masks placeholders before sending and restores them after, retries on rate limits, and never writes a string that fails lint: it marks it `needs_review` instead.
Done when: tests with the fake server cover masking, batching, retries and the lint gate.

## M5: Review workflow
Marks translations `translated` / `needs_review`, `polyglot diff` shows what changed, and `polyglot report` summarizes coverage per language.
Done when: tests cover each command.

## M6: Real-world fixtures
A corpus of string files shaped like real apps (written by hand, fake content) with every tricky case: nested plurals, device variations, RTL text, emoji, long German compounds.
Done when: lint and a fake-server translate pass over the whole corpus.

## M7: Documentation and 0.1.0
README usage guide, `CHANGELOG.md`, tag `v0.1.0`.
Done when: the tag is pushed with CI green. Then list "Move to BITS-Freeware" under Needs the Maintainer.
