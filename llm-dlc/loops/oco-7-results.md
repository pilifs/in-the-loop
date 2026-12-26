# Interrupted offline work and recovery (oco-7)

The [transcript tests](../tools/test_offline_transcript.py) use invented
messages and temporary files. The comparisons below ran under
[`experiment.py`](../../lib/tools/experiment.py) with no client process.
Historical comparisons used the same test against each revision's Python
sources. Reconstructions changed one behavior in memory.

Each ordinary prompt in this fixture has two model calls, with 19 and 38
tokens. A saved summary accounts for 57 tokens in a single call. The tests
check the outcome and the counters separately.

## Stop before send

The two [withdrawal checks](../regressions/esc-ea78203e17474a798b19df49d3ccd18b.json)
interrupt the write after the intent reaches disk and before delivery.
`5ab311b00c27` lacked both the send flag and the withdrawal method. To
test the effect of losing the earlier binding, each reconstruction on
`a9502fa5cfe7` suppressed withdrawal for just one transport.

| Method in `Conversation` | OpenCode withdrawal suppressed | Pi withdrawal suppressed | Unchanged |
|---|---|---|---|
| `test_opencode_takes_back_an_intent_that_was_never_sent` | Binding still pending | Passed | Passed |
| `test_pi_takes_back_an_intent_that_was_never_sent` | Passed | Binding still pending | Passed |

Both tests require byte-for-byte restoration and an unchanged transcript
report. Reopening the session and sending the next prompt adds exactly
two checkpoints and takes the total from 57 to 114 tokens. A first launch
has no prior binding. The [managed test](../tools/test_managed_worker.py)
separately checks the call to withdraw and the point after which delivery
is uncertain.

## Stop while compacting

The original `test_pi_compact_response_can_follow_abort_or_precede_it`
passed with the faulty `Pi.cancel`. Changing reply order never supplied
the missing fact, Pi's own refusal. The extended table puts a refusal
event before the abort acknowledgement and the compact response after it.
On `5ab311b00c27` the phase was `cancelled` instead of `failed`.
On `b430e7439c8a` the refusal stayed failed. Without a refusal, both
reply orders produced a cancellation. Only a saved summary added usage.
The prompt after it brought the total to 171 tokens.

A stop alone proves no end. In
`test_pi_compaction_without_a_proven_end_stays_pending` Pi either never
confirmed the stop, or reported a summary that its history lacks. Both
times the binding kept its pending bytes. The program already behaved
this way, only the check was missing. Two reconstructions on
`57d8abc9e7d9` changed the condition in `Pi.cancel`.

| Condition left out | New test | The other four Pi checks here |
|---|---|---|
| Pi confirmed the stop | Failed, the session became ready | Passed |
| Pi had not reported success | Failed, the session became ready | Passed |
| None | Passed | Passed |

## Stop after a saved refusal

In `test_a_stop_does_not_rename_a_compaction_that_pi_had_refused` the
worker already saved the [failure](../regressions/esc-9d66ef9c7d87491fa16471ba3343b4ce.json)
when the stop arrived. On `5ab311b00c27` a second outcome opened a gap.
On `b430e7439c8a` the binding was ready, there was one failed checkpoint
and the earlier prefix and totals were intact. A new prompt then took
the total from 57 to 114 tokens.

## OpenCode continuation notices

The [existing reader test](../tools/test_client_continuity.py) called
`observe` 16 times and never called `project`. Its ownership checks reject
an unrelated response, an unexpected notice and a notice after a complete
reply. The [companion test](../regressions/esc-7cdd9a4125c14f88adbe77a7c7e4a98e.json)
starts at the projection of already checked messages.

| Earlier function used in isolation | Reader test | Projection test |
|---|---|---|
| `observe` from `5182c5f01ba5` | Refused an owned step | Passed |
| `project` from `5182c5f01ba5` | Passed | Rejected both synthetic notices |
| Both current functions | Passed | Passed |

Against the Python modules from `5182c5f01ba5`, the new
`test_opencode_projection_keeps_replies_across_continuation_notices`
failed on an unsupported message. It passed on `821bcc8c6522`.
The initial reply and the following answer remain two linked rows with
separate usage even when the first is empty or cut by the output limit.
The notice contributes no row.
The test also failed when a reconstruction dropped the matching user text,
lost the cut marker or silently skipped an unknown kind.

These checks leave the [release trial gaps](oco-6-results.md#one-run-with-each-real-client)
open.
