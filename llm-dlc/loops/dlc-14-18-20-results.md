# Stops and scratch copies in `run show`, transfer peaks, and the report on one brief

Three separate tasks on `98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c`, one commit each.

## Overdue stops and failed scratch copies (18)

`python3 factory run show NAME` had the facts about a stop and the copies of the scratch, but its text was the same with and without them.
[`runs.said`](../../factory/commands/runs.py) now adds a line for each. The data (`--json`), the exit code and all other lines are the same.

| Made-up run | New line |
| --- | --- |
| Stop asked a minute ago | `stop, asked 19:24Z: the agent is not told, its turn is under way` |
| An hour ago, agent told | `overdue stop, asked 18:25Z: the agent was told 19:25Z, its turn is under way` |
| The turn has ended | `stop, asked 18:25Z: the agent was told 19:25Z, its turn is over` |
| The last copy failed, an earlier one found work | `scratch: the last copy failed, an earlier copy has work newer than the last commit (3 file(s) in 1 folder(s))` |
| The comparison wasn't possible | `scratch: the last copy was not compared with the last commit` |
| Newer work in the last copy | `scratch: the last copy has work newer than the last commit (6 file(s) in 2 folder(s))` |
| No stop, and a copy without newer work | none |

- "Overdue" comes from the run's own state (30 minutes with the turn still under way).
- Reasons, folder names and paths stay in the data. A made-up run with a private word in each of them shows none of it in the text.
- A copy whose workspace has no last commit to compare with has neither a comparison nor a reason on record. It counts as not compared.
- The record keeps the 20 folders with the most new lines, so with 20 the text says "at least".

## Transfer peaks in any time zone (20)

[`transfers.peak`](../tools/transfers.py) counts how many requests held a slot at the same moment. The times are written in UTC, but it read
them as local time. It now compares them as they are written.

| Made-up writes | Peak before, UTC | Peak before, New York's rule | After, both |
| --- | --- | --- | --- |
| 02:15 and 03:15 UTC on 8 March 2026, one second each | 1 | **2** | 1 |
| 01:15 for an hour and a millisecond, and 02:15, on 1 November 2026 | 2 | **1** | 2 |
| One ends in the microsecond in which the next begins | **2** | **2** | 1 |

This machine runs in UTC, so only the last row can change its own numbers. There a sum of decimal fractions ended a hair late. The old and the new code
agree on 3,000 random sets of 12 requests in UTC. The zone is written out as a rule in [the test](../tools/test_transfers.py), so it needs no
time zone data. Old rows without `held_ms` and an empty list give the same as before.

## The report on one brief opens its own runs (14)

`brief_queue.py report NAME` opened the records of all runs and then kept one brief's. The queue already says which runs belong to a brief,
so [`session_record.worked`](../../build/orchestration/runs/session_record.py) now filters before it opens any. The reports with `--session` and
`--sessions` are as before.

The old and the new code were compared on a made-up queue with 409 runs, 400 of them started by hand. The full output is the same for:

- a run that two entries name, and one that an entry and the log give to different briefs
- a restarted run, a removed brief and one that was set aside
- a run without a record, and one known only from the log or from the sessions record
- a brief that is only in the log, an unknown name, and each of these with two values of `--since`

| | Before | After |
| --- | --- | --- |
| Run records opened | 409 | 0 to 3 |
| Time without the start of Python | 13 to 26 ms | up to 1 ms |

A damaged record of another brief's run can't disturb the report any more. How much a real report gains wasn't measured.

## Checks and stopping point

All data is made up and lies in temporary folders. No real run, queue or account was used. The new tests are in
[the command tests](../../factory/test_commands.py), [the transfer tests](../tools/test_transfers.py) and
[the session record tests](../tools/test_session_record.py). Those of the behaviour that changed fail on the old code.

The implementation is "Show overdue stops and failed scratch copies in run show", "Repeat nothing but times in the stop line of run show",
"Compare transfer times as the UTC times they are" and "Open only a brief's own runs for its report", with any review corrections after
them. The quick tests that they reach pass (`python3 lib/tools/test_costs.py run --changed`), and so do the replays, lint and guide links.
The slower tests that this selection leaves out haven't been judged.

One of those is known to fail on the base already: `Parity.test_every_action_on_the_list_names_a_function_that_exists` in the command tests.
`f4ab2b6279` listed a function in [`actions.md`](../../factory/actions.md) that is declared `pub(super) fn`, which the test doesn't recognize.
