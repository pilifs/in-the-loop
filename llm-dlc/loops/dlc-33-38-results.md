# Queue decisions, tested without waiting, and read whole

Round `zip-7` on `c75c23144f357b6352676a12833594aa81ab515a`. Three tasks on the brief queue and its keeper. Only the reader of the queue's log
changed outside the tests.

## Two keeper decisions without a repository (38)

Two tests decide from data alone: which setup batch still waits, and when a runner starts or gets a nudge. They stood in a class that sets up
a jj repository for each test.

| Test | Before | After |
| --- | --- | --- |
| `test_setup_wait_settles_its_current_batch_…` | 2 processes, 0.15 s, busy 0.4 to 1.5 s | none, 3 ms |
| `test_tend_watch_starts_runner_…` | 3 processes, 0.14 s, busy 0.4 to 1.5 s | none, 2 ms |

- Both now stand in `KeeperDecisions` ([`test_queue_keeping.py`](../tools/test_queue_keeping.py)) with every assertion they had, real marker files and
  the real functions. Any test of that class that starts a process fails.
- New are two checks: nothing starts under a drain, and a new job that is seen twice gets one nudge.
- Ten deliberate faults are each noticed by one of the two, among them an ignored drain, an unanswered request and a forgotten nudge.
- The test that waits for a real stand-in runner stays where it was.

## A fixed input for the historical queue test (33)

`TheRecordedStarts` ([`test_queue_order.py`](../tools/test_queue_order.py)) replays which brief the queue started from 12 to 22 December 2026
against today's order.

| | Before | After |
| --- | --- | --- |
| Files read | 2,303, more with each decision | 1, about 100 KB |
| Time | 0.3 s, busy up to 3.4 s, so left out of the quick runs | 7 ms |
| Decisions | 88, of which 84 agree with history | the same 88 |

- [`recorded-starts.json`](../tools/fixtures/recorded-starts.json) holds only the fields the test reads, and the revision they came from.
  `TheRecordedStarts.record` writes it again, byte for byte. No test calls it.
- The user allowed reading the committed log for this. Both ways were compared once, decision by decision: the same pick, the same
  order of the queue and the same states each time. The expectations and the two excluded briefs stay in the test.
- Three deliberate faults are noticed: a new brief always goes last, before and after are swapped, and a brief that began loses its turn.

## A decision with a rare line separator

A person's reason for a decision can hold U+2028, U+2029 or U+0085, for example in pasted text. Tried with the real writer on a made-up queue:

| | Before | After |
| --- | --- | --- |
| On disk | saved in full | the same |
| Readers of the queue's log | skipped the decision | read it |
| `queue_history.py` on a saved log | stopped with an error | reads it |
| Recovery of a plan from before the log was a folder | could add the decision again | finds it |

`journal_lines` in [`queue_state.py`](../../build/orchestration/queue/queue_state.py) now ends a record only at LF, CRLF or CR. Nothing on disk has to be repaired.
The recovery and the lone CR were the reviewer's findings.

## Checks

The quick tests and the replays passed for the whole series. The slower tests haven't run.

- Escapes none

## Stopping point

Reached for all three.
