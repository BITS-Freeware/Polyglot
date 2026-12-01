# Status

- **Current milestone:** M7 (done)
- **Last done:** M7 documentation and 0.1.0: README usage guide (install, formats, lint/translate/report/diff, config, exit codes, dev), `CHANGELOG.md`, tag `v0.1.0` pushed at be840e9 with CI green.
- **Next step:** All milestones done. Polyglot 0.1.0 is complete.
- **Blocked on:** nothing.

## Needs the Maintainer

- Move to BITS-Freeware (per ROADMAP M7: the repository moves there when done).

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
- 2026-12-01: M7 done: README usage guide + `CHANGELOG.md` (be840e9), tag `v0.1.0` pushed with CI green. All milestones complete.
