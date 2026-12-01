# Status

- **Current milestone:** M6 (next)
- **Last done:** M5 review workflow (this push): `polyglot report` (per-language coverage) and `polyglot diff --target` (what changed per key/locale); statuses `translated` / `needs_review` / `missing` reuse the lint engine's error rule so they match `translate`'s gate. 134 tests pass, check.sh green. Decision 0005 recorded.
- **Next step:** M6 real-world fixtures: a hand-written corpus of string files shaped like real apps (nested plurals, device variations, RTL, emoji, long German compounds); lint and a fake-server translate must pass over the whole corpus.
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
