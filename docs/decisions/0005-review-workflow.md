# 0005 — Review workflow: status, diff and report

## Context

M4's `translate` already flags a key `needs_review` when its translation
fails the lint gate (an error-severity issue in a target locale). M5 turns
that into a review workflow: a way to see, per language, how much is
translated and what still needs a human, and a way to see what changed.

The status of a key must be derived the same way the orchestrator derives
`needs_review`, or `report`/`diff` would disagree with `translate`.

## Decision

A single helper (`polyglot.review`) computes the per-key status for any
non-source locale, reusing the lint engine:

- `missing` — the key has no non-empty value in that locale.
- `needs_review` — the key is present but has an error-severity lint issue
  in that locale (exactly the orchestrator's gate).
- `translated` — the key is present and clean.

Two commands are built on it:

- `polyglot report` — per-language coverage: counts of
  `translated` / `needs_review` / `missing`, the total, and a coverage
  percentage (translated / total). The source locale is reported as the
  reference (its keys are the denominator), not as translated.
- `polyglot diff` — per target locale, lists each source key with its
  status, so a reviewer sees what was translated, what needs review and
  what is still missing.

Both take the same `paths` / `--source` / `--config` / `--glossary` /
`--json` arguments as `lint` and `translate`.

## Consequences

- `report` and `diff` are pure (no model calls, no memory), so they run
  offline and are cheap to test.
- Status is re-derived from lint on every run, so it always matches what
  `translate` would flag; there is no stored status to drift out of sync.
- Coverage is defined as `translated / total source keys`; a key that is
  present but failing lint counts as `needs_review`, not coverage.
