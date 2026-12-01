# Status

- **Current milestone:** M5 (next)
- **Last done:** M4 translate (this push): `polyglot translate` with batching (40 strings / 6,000 chars), placeholder masking, retries on 429, and a lint gate that flags `needs_review`. 120 tests pass, check.sh green. Decision 0004 recorded.
- **Next step:** M5 review workflow: mark translations `translated` / `needs_review`, `polyglot diff` shows what changed, `polyglot report` summarizes coverage per language.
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
