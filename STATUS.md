# Status

- **Current milestone:** M2 (done, pending push)
- **Last done:** M2 lint: 7 checks (missing/stale, placeholder, CLDR plural, markup, whitespace, length, glossary) over a normalized per-locale model; `polyglot lint` subcommand with text + JSON output and exit 0/1/2. 87 tests pass.
- **Next step:** push M2, verify CI, then start M3 (translation memory + glossary config).
- **Blocked on:** nothing.

## Needs the Maintainer

- Nothing yet.

## Log

- 2026-11-30: repository set up with README, AGENTS, ROADMAP and STATUS.
- 2026-11-30: M0 skeleton pushed: src/polyglot package, pyproject.toml, scripts/check.sh (ruff + pytest), .github/workflows/ci.yml, 3 passing tests.
- 2026-11-30: M0 done-when verified: `polyglot --version` -> `polyglot 0.1.0`; check.sh -> `3 passed`.
- 2026-11-30: M1 readers pushed (9b085b2) but suite did not import; fixed in 6065f0f (public `render`, `tests/__init__.py`, added untracked xcstrings/formats modules). 44 tests pass, CI green. M1 done-when met.
- 2026-11-30: M2 lint built: normalized model + 7 checks + `lint` CLI (text/JSON, exit 0/1/2). 87 tests pass, check.sh green. Decision 0002 recorded.
