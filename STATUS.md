# Status

- **Current milestone:** none open. M0 to M7 are done, and 0.1.0 is released.
- **Last done:** a full review for 0.2.0 (see Unreleased in `CHANGELOG.md` and `docs/decisions/0006`). The file readers, the checks, and `translate` were rewritten against real file formats.
- **Next step:** release 0.2.0.
- **Blocked on:** nothing.

## Notes

- `tests/fixtures/corpus.xcstrings` is in the layout that Xcode writes; a test checks that the writer gives the same bytes.
- Expected values in `tests/test_strings.py` come from Foundation, not from this parser.
- `src/polyglot/cldr_data.py` is generated; run `tools/update_cldr.py` for a new CLDR version.

## Needs the Maintainer

- Release 0.2.0: approve the version, set it in `src/polyglot/__init__.py`, then tag the commit on `main`. The JSON output and the files that `translate` writes are new.
- Decide whether to publish on PyPI, where the name `polyglot` belongs to another project.

## Log

- 2026-12-23: review for 0.2.0: readers, checks, plural rules, and `translate` rewritten; mypy and Python 3.12 to 3.14 in CI (357 tests). Older entries are in `docs/LOG.md`.
