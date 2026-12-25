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
