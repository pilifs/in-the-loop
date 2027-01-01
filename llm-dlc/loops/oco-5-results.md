# Resuming an offline OpenCode or Pi session (oco-5)

On `8bbd2967a178`, a cancellation, a model error and an empty reply all
left the session pending. A stop that arrived after the answer left the
latest checkpoint at `running`. So did an empty OpenCode reply.

The [adapter](../../build/orchestration/clients/README.md#an-interrupted-attempt)
now keeps the caller's result separate from the saved turn. The client
has to confirm the end of this delivery. The host checks the resulting
receipt against the attempt, prompt and private checkpoint before reusing
the same session.

| What happened | Caller sees | Latest checkpoint | Next prompt |
|---|---|---|---|
| Client confirmed the cancellation | Interruption | `cancelled` | Accepted |
| Model failed or returned an empty answer | Error | `failed` | Accepted |
| Stop arrived after the answer settled | Interruption | `settled` | Accepted |
| Stop arrived before the worker began a later request | Interruption | The previous turn's | Accepted |
| The only receipt belongs to an older request | Error | No confirmed end | Blocked |

## Checks

The [transport tests](../tools/test_offline_transcript.py) use made-up
messages and reopen the saved binding for the next prompt. They check
the earlier turn's usage and failure, a stop after settlement, an empty
OpenCode answer with and without an assistant step, and a refused Pi
compaction followed by another try. A stop before Pi saves a summary
leaves the old prefix in place. A compaction that Pi had refused before
the stop stays `failed`. The tests cover both orders of the
compaction and stop replies. A summary already saved by either client
survives a late stop. The [host tests](../tools/test_managed_worker.py)
repeat identical prompt text to check that a stale receipt cannot unlock
the next attempt. The [ITL importer](../../engine/cli/src/events/checkpoints.rs)
keeps unfinished tools in the failed turn when a later turn reuses a call number.

Both scripted clients stopped during two calls, then completed compaction
and a new prompt. In a separate check the host was interrupted after the
client had completed both commands. Both results stayed on record and
the next prompt succeeded.

The [release reports](../../build/orchestration/clients/README.md#checks-with-the-pinned-releases)
added in this round cover command failures on `e45e26a5058f`. The new
turn recovery checks used scripted clients only. Live use and queue
dispatch remain off.

## Checks added during review

Two tests failed on the first handoff, `5ab311b00c27`, and passed with
the reviewer’s fix in `b430e7439c8a`.

- [Stop before sending](../regressions/esc-ea78203e17474a798b19df49d3ccd18b.json).
  The host can recover the previous turn only when the worker still has
  exactly that binding under lock. A first launch has no earlier turn.
  If the preflight links are gone and no receipt proves the outcome, it
  remains pending.
- [Stop during a Pi refusal](../regressions/esc-9d66ef9c7d87491fa16471ba3343b4ce.json).
  The recorded compaction outcome keeps a later stop from replacing a
  failure with a cancellation and opening a gap in every later capture.
