# What is really stuck, in the status views

`python3 factory now`, `queue list` and `store open` put facts into words that their readers already collect. At
`d9a104f2d4e4d7759a46e234478a46a27ad40a4f` some of these words hid what was stuck. Only the wording changes here. The data (`--json`),
exit codes, order and pages are the same.

## Parked briefs and pending intake (17)

[`queue.said`](../../factory/commands/queue.py) called every brief that had begun "at work", also one that was moved back in the queue
(`parked`). A brief whose intake isn't finished was next, with `domain-start` as its step, although no phase of it can start.

A made-up queue shows it: `pend` with an unfinished intake, `park` moved back, `act` at work in a second workspace, and an ordinary `plain`.

| View | Before | After |
| --- | --- | --- |
| `factory now` | `at work: park, act. Waiting: 2, first pend` | `at work: act. Waiting: 3 (1 pending intake, 1 parked), first pend (pending intake, has the turn)` |
| `queue list`, `pend` | `queued, next domain-start` | `queued, has the turn, pending intake: brief_queue.py intake resume pend` |
| `queue list`, `park` | under "at work": `domain, next domain-land` | under "waiting": `domain, parked, waits for its turn, next domain-land` |

- Both views use the same count, and each open brief is in it once. One that is parked and pending at once is `1 parked with pending intake`.
- "Has the turn" comes from `current` and `turns`. The short view names every stuck brief that keeps its workspace's turn, so a later one
  doesn't look as if it could go first.
- A parked brief that has its turn back still waits until its run is continued. Once that run is running it's at work, even if the mark
  `parked` is still there.
- Rows without the later fields work. Then nothing is said about a turn or a hint.
- A queue without parked or pending briefs reads as before.

`python3 factory brief show NAME` gives the hint of a pending intake but doesn't say that a brief is parked. It wasn't part of this task.

## The failed prerequisite first (16)

`python3 factory store open` listed the first three prerequisites of a job in their given order. With three finished ones and a failed
fourth, the failed one was missing. [`open_jobs.answer`](../../factory/commands/open_jobs.py) now sorts a copy: failed, unknown, waiting,
satisfied, and the given order within each group.

| Made-up job | Before | After |
| --- | --- | --- |
| Three satisfied, a failed fourth | `need-1`, `need-2`, `need-3`, all satisfied | `need-4 · failed`, `need-1 · satisfied`, `need-2 · satisfied`, `1 more not shown` |
| 250, of which the reader returns 100 | the first three | the first three by outcome, then `247 more not shown, and the outcome of 150 of them is not known here` |
| Three or fewer | all | all, sorted by outcome |

While live holds apply, the reader removes `needs` and `dependencies`. The text still said "a prerequisite failed or is unknown", or even
"a prerequisite is held". la-r noticed it. The five reasons of this kind now read "not ready to start" there. Other reasons stay.

Two limits:

- A job can be blocked or held because of a prerequisite that itself can't run or is held. The data gives such a prerequisite the outcome
  `waiting`, so it isn't put before others that wait. The job's own reason says it, but not which one it is.
- `--json` is unchanged as asked, so its reason code still says `dependency-held` or `blocked` while holds apply.

## Checks and stopping point

All data is made up, and the one queue file was in a temporary folder. The store isn't set up on this machine, so its view was tested
through [made-up rows](../../factory/operational/test_open_jobs.py) and the reader's own `_restrict`. The queue's views are in
[the command tests](../../factory/test_commands.py). Each new test fails on the code before it.

The implementation is "Say which briefs are parked or wait for their intake" and "Show what stops a job before what doesn't", with any
review corrections after them. The quick tests that both reach pass (`python3 lib/tools/test_costs.py run --changed`), and so do the
replays, lint and guide links. The slower tests that this selection leaves out haven't run.

Task 18, overdue stops and failed scratch copies in `run show`, isn't part of this revision. It waits for a change to the same file
(`57794b576243`), which wasn't on the line yet. It followed in [the next round](dlc-14-18-20-results.md).
