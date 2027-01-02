# What a run really said

The loop and its watcher could take the words of a child, of an example or of an older record for a run's own. All of it
still happened on 25 December 2026 at `7425ba256246868a09ea27913cf6278a4307a337`, and is closed now. Three small changes to
the same file came along.

| Task | Forced case | Before | Now |
| --- | --- | --- | --- |
| 22 | A child says "Child finished." while the parent's call is still out. The client fails after a commit | the cycle ends normally: that is its report, the watcher is asked, the session is compacted | the run stops, as after any failed turn |
| 22 | A child goes on after the parent's summary, then the client fails | the child's last message is the report. If a tool's answer to the child came last, the finished cycle counts as failed | the cycle ends normally, with the parent's summary |
| 22 | Claude Code writes an error message of its own right after a tool's answer | the cycle ends normally, with an empty report | the run stops |
| 27 | A child was compacted in a session of 590,000 tokens | passes for compacted, so nothing is done | 590,000, and compacted first |
| 27 | A Codex record has a damaged total beside 583,000 in and 1,000 out | an older record's 1,200 | 584,000 |
| 30 | A brief shows a stopping point in a code block and has its own below | the watcher reads the example | it reads the brief's own |
| 30 | A brief has only the example, or an empty section | no warning at intake | a warning |
| 30 | The stopping point is the last section of a queued brief | the watcher also reads what the queue added below it | only the author's text |
| 40 | 1,000 expired questions and an open one | 1,001 looks for an answer | one |
| List of runs | A run at work has an open question, an overdue stop and a failed copy of its scratch | name, start and workspace | a line for each of the three |
| `unhang` | It is interrupted after a signal | no record of what was ended | the wait is on record |
| Cost | A run starts again while its last question is assessed | the cycle's cost goes to the new start | it stays with its own |

## Whose message closes a turn

[`turn_end`](../../build/orchestration/runs/session_costs.py) follows the messages between the agent and its own calls. A turn is closed
if the agent spoke last and every call of its own has come back. A child's messages and a client's words about an error of its
own count for nothing. The loop asks this reader when a client reports an error after a commit, and the watcher reports the
same message. Codex passes on no answers to calls, so there a message after a call counts as its end, as before.

## How large a session is

A child's compaction in a Claude Code transcript is passed over like its calls. For Codex a record's own input and output stand
in for a total that is no number above zero. If they can't be used either, the record before it counts. The other clients, the
threshold and the choice of a session are as before.

## What a brief says itself

One small reader, [`headings.py`](../../factory/base/headings.py), finds the headings outside code blocks. The preview, the
warnings at intake, the watcher and the check for a declared stop all use it. For a bounded brief the results page is still read
whole and first.

## Checks

```sh
python3 lib/tools/test_costs.py run --changed --from 7425ba256246868a09ea27913cf6278a4307a337
```

- The real loop ran four turns of a stand-in client, before and after: a child's message, the parent's summary with and without
  a commit, and a client's error after an answer.
- Each of 77 deliberate faults fails a quick test.
- Every stream, transcript, brief and run in these checks is made up.
- A made-up turn of 47 MB now takes 0.10 seconds to read instead of 0.07, since every event has to be looked at.

Not tested: tests that take over 0.2 seconds, and what a real client prints when a child is at work.

## Stopping point

Only the agent's own message closes its turn, and the watcher reports that message. Both handovers act on the parent's newest
usable size. The watcher and intake read the same section of a brief. An expired question costs no look.

Left as it is:

- `turn_sign_in` in [`agent_client.py`](../../build/orchestration/clients/agent_client.py) splits a client's text at U+2028.
- Two callers of `unhang` can still select and signal the same wait.
- The loop's display takes every compaction in a stream for the session's own. Whether a client prints a child's isn't known.
