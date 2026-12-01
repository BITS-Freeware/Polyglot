# Status

- **Current milestone:** M7 (in progress: README + CHANGELOG written, tagging next)
- **Last done:** M6 real-world fixtures (this push): hand-written `tests/fixtures/corpus.xcstrings` (5 keys, 6 locales, source `en`) with every tricky case — nested plurals (incl. ar's 6 CLDR categories), device variations, RTL (ar/he), emoji, long German compound. `tests/test_m6_corpus.py` proves both done-when halves with real output: a lint pass over the whole corpus (0 error-severity issues) and a fake-server translate pass into `es` (every string masked before the model, unmasked after, all keys present, clean lint gate, 7 from_model). 136 tests pass, check.sh green.
- **Next step:** M7 documentation and 0.1.0: README usage guide, `CHANGELOG.md`, tag `v0.1.0` pushed with CI green; then list "Move to BITS-Freeware" under Needs the Maintainer.
- **Blocked on:** nothing.

## Needs the Maintainer

- Nothing yet.

## Log

- 2026-11-30: repository set up with README, AGENTS, ROADMAP and STATUS.
- 2026-11-30: M0 skeleton pushed: src/polyglot package, pyproject.toml, scripts/check.sh (ruff + pytest), .github/workflows/ci.yml, 3 passing tests.
- 2026-11-30: M0 done-when verified: `polyglot --version` -> `polyglot 0.1.0`; check.sh -> `3 passed`.
- 2026-11-30: M1 readers pushed (9b085b2) but suite did not import; fixed in 6065f0f (public `render`, `tests/__init__.py`, added untracked xcstrings/formats modules). 44 tests pass, CI green. M1 done-when met.
- 2026-11-30: M2 lint built and pushed (1a7df51): normalized model + 7 checks + `lint` CLI (text/JSON, exit 0/1/2). 87 tests pass, CI green. Decision 0002 recorded.
- 2026-12-01: M3 built: `load_glossary` + `--glossary` flag, `TranslationMemory` (JSON reuse). 97 tests pass, check.sh green. Decision 0003 recorded.
- 2026-12-01: M4 built: `polyglot translate` (client + mask + orchestrator), batching, retries, lint gate. 120 tests pass, check.sh green. Decision 0004 recorded.
- 2026-12-01: M5 built: `polyglot report` + `polyglot diff` (review module, decision 0005). 134 tests pass, check.sh green.
- 2026-12-01: M6 done: `tests/fixtures/corpus.xcstrings` (5 keys, 6 locales, plurals/device/RTL/emoji/German compound) + `tests/test_m6_corpus.py` (lint pass 0 errors + fake-server translate pass into `es`). 136 tests pass, check.sh green.
