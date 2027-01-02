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

[`cmd_decide`](../../build/orchestration/runs/conductor.py) selects the question once and compares it again under the lock, for a direct
answer as well. It also refuses a direct stop that has to reach the agent, so no caller can record one without passing it on.
`single_run.py answer` hands a question that was answered meanwhile to `cmd_decide`, which names the answer that counts.

`cmd_ask`, the loop's side, looks once more under that lock when the deadline has passed. An answer counts by the moment of its
check, which its file carries as its modification time. One that was checked in time counts even if it is published after the
deadline. A direct answer that came too late is still kept and called late, and neither this look nor the one after a
compaction takes it. The verdict's text, the deadlines and the defaults are unchanged.

## Checks

[The conductor's tests](../tools/test_conductor.py) hold one answer in a thread until the other caller waits for the lock,
without sleeping. They cover both winners, a decision record that can't be written and an answer right before and right after
the deadline. A lock that nobody gives back fails them after five seconds.
[The run's tests](../tools/test_single_run.py) put another answer, the end of the turn or a real leg rotation right after the
question was read and right before the lock. Seventeen deliberate faults, the earlier behavior among them, all fail a test.

In a trial with real processes, a loop asked 146 times with a deadline of 0.25 seconds. Two watchers and two direct commands
answered at random moments before it and just after it. The loop went on with the one answer that was accepted in time, or with
none, and nothing else was recorded. In 47 rounds a direct answer came too late and didn't count.

The runs' own records hold 517 answers. The slowest had used two thirds of its time, so the last second has cost nothing so far.

Tests above 0.2 seconds haven't run, except the end-to-end test in which the watcher says stop at a compaction.

## Stopping point

One answer counts, it reaches the loop, and a leg rotation can't redirect an answer that was already chosen.

One case was left for a decision of the user, because it changes the watcher's command. `answer` didn't say which question
it was for. If a question's time ran out while a watcher was thinking and the loop asked the next one, the answer went to
the new question. The records show no such case: since assessments are kept, all 17 answers after a cycle went to a
question that `wait` had shown.

The user decided on the same day to close it. `wait` now prints the question's number in the command, such as `2.3` for
event 3 of the run's second start. `answer` refuses a number whose question has closed and says which one is open. Without
a number it refuses too, and prints the whole command. So a watcher who still knows the old form loses one step and no
question.

In a race of real processes with watchers who answer late, 282 of 554 answers reached another question on the code before.
On the new code all 269 reached the question they named.
