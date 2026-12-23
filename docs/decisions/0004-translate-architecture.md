# 0004 — Translate architecture (masking, batching, retries, lint gate)

Partly superseded by [0006](0006-read-files-as-apple-does.md).

## Context

M4 adds `polyglot translate`: it sends source strings to a model endpoint,
restores placeholders, and must never write a string that fails lint. The
endpoint is an OpenAI-style chat completions API reached over HTTP. The tool
must stay dependency-free (standard library only) and tests must never call a
real endpoint.

## Decision

- **HTTP client** (`translate/client.py`): a `Client` built from the
  `POLYGLOT_BASE_URL`, `POLYGLOT_MODEL`, `POLYGLOT_API_KEY` environment
  variables (`Client.from_env`). It POSTs a JSON body to `base_url` using
  `urllib` and reads the JSON response. The model is asked to return a JSON
  array of translations in the same order as the input; a surrounding code
  fence is stripped if present. A wrong array length or unparseable response
  raises `TranslationError`.
- **Batching**: `batch_strings` splits a list into batches of at most
  `MAX_BATCH_STRINGS` (40) and `MAX_BATCH_CHARS` (6000) characters, whichever
  limit is hit first. A single string longer than the character limit gets its
  own batch.
- **Retries**: on HTTP 429 or a connection error the client retries up to
  `MAX_RETRIES` (5) times with a doubling delay (`RETRY_BASE_DELAY * 2**n`).
  The sleep is injectable (`Client._sleep`) so tests run instantly. Other HTTP
  errors are not retried.
- **Masking** (`translate/mask.py`): before sending, every placeholder
  (`%@`, `%1$d`, `%lld`, `{name}`, …) is replaced with an opaque token
  `⟦i⟧` (U+27E6/U+27E7) so the model cannot corrupt it. `unmask` restores the
  original placeholders from the token list. Tokens are numbered in source
  order and align 1:1 with the extracted placeholders.
- **Lint gate** (`translate/orchestrator.py`): `translate_normalized` reuses
  the translation memory first, then masks and batches the rest through the
  client, then runs the full lint over the result. Any key with an
  error-severity issue in a target locale is flagged `needs_review` (it is
  still stored, but reported as needing review rather than treated as clean).

## Consequences

- The model only ever sees masked strings, so placeholders survive
  translation intact; the lint gate is the backstop for anything the model
  still gets wrong.
- `needs_review` is reported per locale/key; the CLI prints it and (with
  `--json`) includes it in the output. It does not change the exit code by
  itself — the translation still succeeds.
- The TM is written with every model result, so a flagged `needs_review`
  string is still cached; a human fix would overwrite it on the next run.
- All endpoint behavior is exercised against a local fake HTTP server in the
  tests; no real model is ever called.
