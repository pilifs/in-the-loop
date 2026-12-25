# One answer counts

On 25 December 2026 the line already closed the race this task describes. Commit “Give an answer to a run's question whole
or not at all” checks and publishes a watcher's answer under the run's command lock, which the leg rotation takes too.
Three gaps next to it were still open at `5371bed262c7b31c3247464428a5a7c30510ab3c` and are closed now.

| Forced case | `f3f8def6` | `5371bed2` | Now |
| --- | --- | --- | --- |
| Two answers, the first held after its check | both accepted, the later one overwrites | one accepted, the other is told | same |
| Two answers, the first held before it publishes | one accepted, the other crashes on the shared temporary file | one accepted, the other is told | same |
| `conductor.py decide` read event 1, then the next leg asks its own event 1 | answers the new question | answers the new question | refused |
| An answer in the last second before the deadline | accepted, but the loop reads none | accepted, but the loop reads none | the loop takes it |
| A second watcher answers after the first | hears that the deadline passed without an answer | same | hears which answer counts |

[`cmd_decide`](../../factory/briefs/conductor.py) now compares the event again under the lock for a direct answer as well.
A direct answer to the same question after its deadline is still kept and called late. `cmd_ask`, the loop's side, looks
once more under that lock when the deadline has passed. `single_run.py answer` hands a question that was answered
meanwhile to `cmd_decide`, which names the answer that counts. The verdict's file, the deadlines and the defaults
are unchanged.

## Checks

[The conductor's tests](../tools/test_conductor.py) hold one answer in a thread until the other caller waits for the lock,
without sleeping. They cover both winners, a decision record that can't be written and the look after the deadline.
[The run's tests](../tools/test_single_run.py) put another answer, the end of the turn or a real leg rotation between the
question and the lock. Thirteen deliberate faults, the earlier behavior among them, all fail a test.

In a trial with real processes, a loop asked 160 times with a deadline of 0.25 seconds, and four watchers answered at random
moments before it and just after it. At most one answer was accepted each time. The loop took exactly that one, and it alone
was recorded.

The runs' own records hold 517 answers. The slowest had used two thirds of its time, so the last second has cost nothing so far.

Tests above 0.2 seconds haven't run, among them the end-to-end tests of the loop.

## Stopping point

One answer counts, it reaches the loop, and a leg rotation can't redirect an answer that was already chosen.

One case stays open. `answer` doesn't say which question it is for. If a question's time runs out while a watcher thinks
and the loop asks the next one, the answer goes to the new question. The records show no such case: since assessments are
kept, all 17 answers after a cycle went to a question that `wait` had shown. A fix would let `wait` print the event's
number in the command it suggests, and `answer` check it. That changes the watcher's interface, so it is left for a
decision of its own.
