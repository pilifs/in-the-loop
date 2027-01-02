# Timing B · unanswered cycles and mid-turn compaction

25 December 2026 · MAT and ma-r · base `7425ba256246868a09ea27913cf6278a4307a337`

Land in a pause of the run loop. The base includes SPY's `b1b9eaa0890d` and its numbered
questions. I checked the three remaining timing probes after syncing. All still depended on
elapsed verdict waits. The compaction replay stopped at asking a question.
[Timing A](itl-test-strategy-timing-a-results.md) covers the inventory screen, the other two
timing probes and the settlement test outside that tier.

## Coverage by test

| Original timing probe | Decision now checked | Real boundary kept | What could still escape |
|---|---|---|---|
| [SingleRunTest, idle cycle](../tools/test_single_run.py) | **Extract for replay** and **Replay** [idle silence](../../replays/cycles/made-up-idle.json) and [failed ask](../../replays/cycles/made-up-unavailable.json). Stop for attention before compaction even at the streak limit. Record timeout and unavailable separately. | **Deterministic test** runs the production shell function against a temporary zero-wait conductor with stand-ins for client effects. The decision and observation precede exit 1. Context stays intact, no compact or summary runs, and the numbered late answer is refused. | A real watcher racing the deadline, state persisted by the full controller and timing of process exit. |
| [SingleRunTest, successive committed cycles](../tools/test_single_run.py) | [Watcher reset](../../replays/cycles/made-up-watcher-reset.json), [watcher stop](../../replays/cycles/made-up-stop.json), [exhausted count](../../replays/cycles/made-up-count.json) and [stop command](../../replays/cycles/made-up-command.json). Each step checks decision, basis, unanswered count and disposition. | **Real boundary** scripts conductor responses and runs the real shell and rule. Two committed timeouts lead to continuation then a normal stop with compaction and summary. Separate cases exercise watcher answers, command and count stops, failed questions, compaction errors and rule errors. | Actual jj changes, count updates arriving during compaction, a missing client, and a whole background run. |
| [TheLoop, mid-turn silence](../tools/test_feature_loop.py) | [Final observation](../../replays/compactions/made-up-final-look.json) checks the recorded answer and the effect. Silence continues a live turn and withdraws a finished turn's unanswered question. Stop tells a capable client or ends the turn. | [Compactions](../tools/test_conductor.py) enforces the last locked read, deadline equality and withdrawal under the lock. The display test keeps stdin open until continuation, sends another invented message and checks its display and the saved note. | Delivery to a real client, OS signal effects on a process tree and elapsed polling under load. |

## Checks and failing controls

- `2e8f4e82b5a7` moves the choice to [cycle_decision.decide](../../build/orchestration/runs/cycle_decision.py).
  The [loop](../tools/feature-loop.sh) calls [finish_cycle](../tools/loop-common.sh) once after a
  successful cycle. The conductor owns the entire wait. The decision event still precedes the
  optional observation and any compaction. Dropping the idle stop or ignoring the normal stop
  at the limit failed the shell checks on exit status. Quick run `9a84f51f8cb741cab79d196fdc4e6a5e`
  passed 28 targets and 205 saved cases.
- `a174816d6466` uses [settlement](../../build/orchestration/runs/compaction_watch.py) inside the final
  command lock. A simulated stop published just after the first read counts at timestamp 99
  for deadline 100. At 100 it is late. Removing the lock, last read, deadline, withdrawal or
  continuation note each failed its check. The first experiment exposed a blocking second
  acquisition in the test itself and hit the scope limit. The fixture now publishes once using
  a nonblocking acquisition. Only the completed controls count. All 12 quick targets passed.
- `0c1a54814b6c` is ma-r's fix for the run changing checkouts underneath its own rule.
  The shell reads the rule once at startup, like the copy of the loop. A missing file prevents
  startup. A failed decision now records a reason and exits 1 before compaction. A further
  control showed that an empty program or one printing just 42 exited zero and let the shell
  compact with no usable decision. The shell now requires a complete four-field reply.
  Both malformed results produced the recorded stop and left context intact.
- Changed-code experiments used [experiment.py](../../lib/tools/experiment.py) with one minute,
  1 GiB and no swap. The saved cases detected 53 of 56 generated cycle changes and 27 of 27
  compaction changes. Three surviving changes concerned rejection of invalid reply words.
  No tests were retired or retiered. The mutation runner skips timing probes and cannot edit
  Bash, so this evidence cannot establish parity with those probes.

## Measurement

On the same 32 invented cases I compared the previous and new shell paths with scripted answers,
counts, stop commands, post-compaction extensions and starting streaks. All question arguments,
decision and observation sequences, summary text and exit statuses matched. Median time including
Bash startup went from 3.13 to 11.53 ms with the pinned rule. The extra isolated Python command runs once per
successful cycle, with no extra process per poll. Seven batches of 100 replay calls took a median
59 µs for all six cycle cases and 20 µs for the settlement case, excluding interpreter startup.

The base had 199 saved examples in 22 components. The new selection has 206 in 23 components,
one additional unit test and five additional tool tests. Quick series
`f9d6a65f3aca4d3884d6157260cd3415` passed 276 tests in 28 targets and all 206 saved cases.
The idle check with a real zero-wait conductor took 118 ms. The committed silence, watcher
and failure checks took 86, 101 and 173 ms. The committed test previously started the real
conductor twice and took 489 ms on a different load. Scripted replies save those two starts.
The display handoff took 170 ms without polling sleeps. Edited tests enter the quick selection
even when later cost observations can leave them out. The saved checks stay in the quick run.

Run `python3 lib/tools/replay.py run cycles compactions` for the nine cases in these two components.
The seven new inputs and expected answers are synthetic. The event stream alone cannot recover
every command and configured limit, or whether a turn was over at the final read. The prior
examples still check asking. No historical answer was changed.

## Remaining work in priority order

1. **Live proof** remains open for the three original probes. At the user's chosen time, check
   controller exit, context retention and actual client continuation through a deadline.
   No timing tier, slow tests, extended history, live trial or promotion ran here. The old
   probes' wall times were not measured.
2. Check command changes during a real compaction if that ordering changes. The fixture
   demonstrates the recheck with an invented command stream.
3. If the conductor gains more answers, add their contract and rejection cases before accepting them.
