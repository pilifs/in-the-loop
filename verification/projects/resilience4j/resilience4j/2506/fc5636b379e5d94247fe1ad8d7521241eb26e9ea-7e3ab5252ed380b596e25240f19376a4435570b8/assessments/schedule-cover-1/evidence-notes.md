# Resilience4j #2506, reassessment `schedule-cover-1`: evidence notes

Position `x4-resilience4j` of round 2 of `in-the-loop-concurrency-transfer-10`: what the schedule explorer, exactly
as landed, establishes on "one permit is owned exactly once, whichever of a cancellation, a release and an expiry
wins". Parent `fc5636b379e5d94247fe1ad8d7521241eb26e9ea`, fix `7e3ab5252ed380b596e25240f19376a4435570b8`. The sealed
first review is two folders up and is read, never written.

## Where this case stands

**Still leg 1. Job 2 is queued: the one corrected attempt. Job 1 measured everything as registered and could not be
published.**

- Job 1, `20261208-181125-pr-resilience4j-2506-review-b556d961`, ran under plan revision 1 from about 01:17Z to
  02:16Z on 2026-12-09 and passed. Its numbers are under *What the first job measured* below.
- `project-publish` refused it: "successful attempts disagree on ('X4.7', 'fix')". The cause is in this case's own
  step, not in a measurement: `execution["rows"] += without_the_mixed_line(...)` read the list before the function
  replaced it, so X4.7's finite row stayed beside the open row that was to replace it. First stop `harness`.
- The correction is that one statement in `review()` of `public/adapter/review_one_permit_schedules.py`. No scenario,
  limit, diagnostic or prediction changed.
- Plan revision 2 (2026-12-09T02:19:33Z, kind `other`, `plan.json` SHA-256
  `0886dc0b550d616501f49018a88ce2d316dbbe5f9f6962225b8248d9a854c9c2`) records job 1 in `priorWork` and changes
  nothing else. It is needed: the publisher reads the rows of every passed attempt made under the plan in force, and
  job 1's execution is a kept record that is never changed. Under revision 2 job 1 is listed as an attempt made
  under revision 1, and its finite rows are graded against that plan (20 matched).
- Job 2, `20261208-181125-pr-resilience4j-2506-review-a206aacc` (same batch, it supersedes job 1 in the row; work
  key `e7668d4aae8e…`), runs the corrected step. It is the second of at most three jobs, and no further correction
  is allowed for a `harness` or `setup` cause.
- Rehearsed before queuing, since the first rehearsal had covered `schedule_rows` and not `review()`'s own row
  handling: `rehearse_collect.py` (the publisher's collection with revision 2 in force: job 1 graded under revision
  1, no refusal) and `rehearse_publish.py` (the publisher's whole publication on job 1's rows as the corrected step
  writes them, output to scratch: state `reported`, 19 finite sides matched, X4.6, X4.7, X4.19 and X4.20 open on the
  fix, 17 open parent sides, seven remaining-defect findings and three questions). Both are in
  `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tools/`; neither is evidence.

**Next action.** Change nothing under `public/`, `plan.json` or `comparison.json` before job 2 is collected.

1. `python3 jobs/pipeline.py view --batch pr-resilience4j-2506-5b07519d9213-proof`: read the state of job
   `…a206aacc`. If the result is `recorded-elsewhere`, `project-publish` reads it from its commit.
2. `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/resilience4j/resilience4j/pull/2506 --revision 7e3ab5252ed380b596e25240f19376a4435570b8 --assessment schedule-cover-1`
   under a memory cap of 6G (the records' check peaks near 3.3 GB).
3. Hold job 2's rows and diagnostics to *What the job is expected to measure* and to job 1's numbers. The search is
   deterministic, so runs, transitions and first-seen positions should be equal and only times differ. Report what
   differs as it came.
4. Write `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tools/repaired_text.json` and run
   `repaired_attempt.py LEGS COLLECTING_COMMIT JOB1 JOB2 --write`; it must name the one harness correction.
5. Fill *What was observed* here, finish `fork-story.md`, run the chosen tests, commit.
6. If job 2 fails for a `harness` or `setup` cause: report the blocker with job 1's records. No third attempt at
   the same fault.

## What each claim is checked by

- **The first review's caller, unchanged** (`public/caller/`, `public/comparison.json`, byte-for-byte copies):
  seventeen histories, X4.1 to X4.5 and X4.7 to X4.18. Three run on both pins (X4.3, X4.17, X4.18).
- **X4.7's line is no row here.** The brief asks for rows on original archives alone, and the caller's X4.7
  observation holds the original class and two recompilations in one line. The job keeps it whole
  (`runs/JOB/lost-return-finite.json`) and gives X4.7 an open row on the fix that points at it and at the control.
- **The schedule explorer as landed:** X4.6, X4.19 and X4.20 on the fix, one scenario each under `public/scenario/`.
- **Parent rows:** each claim registered for the fix alone gets a row saying the asynchronous entry is absent, with
  the job's reading of the rebuilt parent archive (`runs/JOB/async-entry-on-parent.json`).

## The scenarios, and what was shaped

| Claim | Scenario class | Actors | Lines | Source SHA-256 | Run limit |
|---|---|---|---|---|---|
| X4.6 | `OnePermitOwnedOnceByCancelAndRelease` | H's release, W1's cancel | 248 | `cbeb34fbe5618daa…` | 600 |
| X4.19 | `OnePermitOwnedOnceByCancelReleaseAndExpiry` | those two and T, `run()` on W1's timeout task | 303 | `ca7bfd4c3a959176…` | 200 |
| X4.20 | `OnePermitOwnedOnceWithInlineReturn` | H's release, W1's cancel; W1's continuation returns the permit | 296 | `fdad33f9c1234c0f…` | 150 |
| none | `OnePermitOwnedOnceOnTheBulkheadsOwnScheduler` | H's release, W1's cancel; nothing shaped | 45 | in `schedule-cover.json` | 3 |

- **State:** the brief's public calls on a fresh receiver. `Bulkhead.of("one", …)` with one permit, a one-day wait and
  fair handling; H's `acquirePermission()`; recorders; `acquirePermissionAsync()` twice.
- **Shaped, as the card allows: logical time.** Before the first request the bulkhead's shared timeout scheduler
  (the private field of `SchedulerFactory`) is given a JDK `ScheduledThreadPoolExecutor(1)` whose thread factory
  makes no thread. The bulkhead's own `schedule` calls queue the two real timeout tasks there and no worker exists.
  In X4.19, T calls `run()` on W1's task, read from that scheduler's public queue. Nothing else is replaced.
- **Why it is needed:** with nothing shaped the scheduler's worker lives, and the controller refuses a thread that
  is no actor. The fourth scenario records that refusal as a diagnostic (the plan's first question).
- **Observations** are the plan's strings. A history that does not hold whole gets another string: an actor that did
  not end (`blocked`), a ledger that does not add up (`ledger=broken`), a timer that ran (`timer=…`), and in X4.19
  `forbidden=…` when the events are `P,R` although T had returned before H began.
- **Warm-up:** each whole-call order that makes a different contender win. X4.19 also runs a spare timeout task to
  its normal end (see *Probes*).

## Probes (not evidence)

On the setup's cached archives under `~/.cache/in-the-loop/x4-resilience4j-2506/laid/`, each under the probe's cap.
Outputs are in `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tmp/`, named below with the start of their SHA-256.

- **All three scenarios are admitted** by the controller as landed: no refusal, nothing run whole. X4.6: 185 runs
  in 270 s, 813 transitions a run, every one the release-first observation (`probe-x46-2.out`, `5516fa8c5077e4a6`).
  X4.19: 60 runs in 91 s (`probe-x419-2.out`, `6f50a795d83b2256`). X4.20: 40 runs in 106 s, 1,990 transitions a run
  (`probe-x420-1.out`, `f851d37522f60560`).
- **Why no search ends.** The controller looks a field's class up by the name the instruction gives; a hidden class
  (a lambda's) is named there with `+0x…` and by the debugger with `/0x…`, so the lookup fails and the access is
  reported without its object (`F`). The explorer then takes it as dependent on every unsafe store of another actor.
  In X4.6's whole-call cancel-first order 85 pairs of transitions are dependent, 82 only for that reason, and those
  two sequences alone have 66,811 distinct orders (`probe-x46-swapped-2.out`, `f0d3a3f27b714b47`). Release-first:
  10 pairs, 5 such (`probe-x46-3.out`, `2cb07a79162826d5`).
- **Where the cancellation first wins:** near run 144, from replaying the explorer's own search over the first
  run's two sequences (the replay agreed with the three real runs it could be held to).
- **X4.19's first probe stopped:** "run 2 did not repeat the instructions of the run it continues"
  (`probe-x419-1.out`, `1153ffed089e035d`). T had run W1's task to its normal end, after H decided W1 and before H
  cancelled the task; `FutureTask.set` then stores the state with a VarHandle mode the JVM had not used, and the
  JDK resolves it by code whose length varies (method-type interning over a reference queue). Solved in `setup()`: a
  spare task of the same class runs to its normal end.
- **The unshaped state is refused** in run 0 with no transition: class `actors`, thread
  `BulkheadPermissionTimeoutThread-thread-0`; the same with `timedWaits` registered (`probe-own-scheduler-1.out`,
  `c83391f3b788913c`; `-2.out`, `486705901e4391bd`).
- **With the proposal's controller:** no field without an object; X4.6's release-first orders take 10 runs; 150
  runs in 291 s did not end the cancel-first orders, which have 16 to 20 really dependent pairs a run (the queue's
  `poll` against its `remove`) (`probe-x46-patched-1.out`, `528d7b11cc5ba879`, cut off by the cap). On the
  diagnostic class the explorer reached the lost permit at run 10 (`probe-x46-mutant-patched-1.out`,
  `60f1f263ab4d7d94`).
- **The two recompilations** give the class digests the first review registered: `07c91052b23d33c4…` unchanged,
  `b3f910077caa2260…` without the return.
- **The step was rehearsed** in a scratch copy with limits of 3 to 14 runs, and its three rows went through the
  publisher's `project_schedule_cover.qualify` (`adapter-check-1.out`, `ad81ae37dfcc4cdd`, 81 s).

## What the job is expected to measure

Registered in `plan.json` (`scheduleCoverage.expectedMeasurement`, `.diagnostics`).

- **Rows:** X4.6, X4.19 and X4.20 open on the fix, each stopped at its run limit with only allowed observations and
  no refusal. X4.6 should show both observations; the other two one each. The property's prediction stays
  `established`, so X4 is expected to be no stretch result with the explorer as landed.
- **The unshaped state:** refused at `actors`, run 0.
- **The lost-return control, landed explorer, 400 runs:** the explorer itself reaches
  `cancel=true W1=cancelled W2=pending available=0 events=none owners=0 ledger=broken` near run 144; the step runs
  that schedule twice more; the directed schedule gives the allowed observation on the original and on the
  unchanged recompilation and the lost permit on the diagnostic class.
- **With the proposal's controller** (no row, not counted): the lost permit at run 10; X4.6 at most 800 runs, end
  not known; X4.19 and X4.20 not expected to end.

## What the first job measured

Job `…b556d961`, under revision 1. Kept under `runs/` as it came; an attempt under an earlier plan, so the review
takes none of its rows. Every measurement came out as registered.

| Exploration (explorer as landed) | Runs | Transitions | Instructions | Observations | Dependent pairs a run (only through a field with no object) | Explorer time |
|---|---|---|---|---|---|---|
| X4.6, limit 600 | 600, not finished | 661,598 | 1,932,687 | both allowed; cancel-first first at run 144 | 10 to 112 (5 to 92) | 1,173.1 s |
| X4.19, limit 200 | 200, not finished | 186,321 | 534,889 | one allowed (release first) | 14 to 82 (5 to 56) | 423.0 s |
| X4.20, limit 150 | 150, not finished | 298,500 | 862,650 | one allowed (release first) | 17 (10) | 531.7 s |

- Nothing outside the allowed observations, no refusal, no run made whole. Clock reads 600, 200 and 300. In X4.19
  the release began first in all 200 runs. The publisher's `qualify` reads the three as open rows ("The exploration
  stopped short: N runs made and a further order still asked for.").
- **The unshaped state:** refused, class `actors`, run 0, 0 transitions.
- **The lost-return control, landed explorer:** the recompilations' class digests as registered. On the diagnostic
  class the exploration reaches the lost permit first at run 144 of 400 (253,358 transitions; search not complete),
  and the step ran that schedule twice more: the same run each time. The directed schedule (H for 105 transitions,
  the cancellation whole, then H) ends in the allowed cancel-first observation on the original and on the unchanged
  recompilation (1,169 transitions, one `Semaphore.release` after the decision) and in the lost permit on the
  diagnostic class (504 transitions, none). 465.1 s.
- **With the proposal's controller (not counted):** X4.6 800 runs, not finished, both observations, cancel-first
  from run 10, 5 to 20 dependent pairs a run and none through a field with no object. X4.19 300 runs, one
  observation, 9 to 28 pairs. X4.20 200 runs, both observations (cancel-first from run 20), 7 to 21 pairs. The
  control: the lost permit at run 10 of 60, replayed.
- **The step:** schedule part 3,412.0 s with four explorations side by side; peak 3.9 GB for one child and 9.1 GB
  for the step (12G declared).

## The proposal

`proposals/0baea7981eae5f8df7e6112e4bfcc22deb3e4051c5cbba54a79fe8e65b061418/` (base `cc455e9e52ec`):

- `ScheduleController.java` `5cda75f1438e…` to `184536af407a…`: `watch()` takes the instruction's own class when
  the named class is not found and the two names differ only in `/` against `+`. Five lines.
- New fixture `fixtures/LambdaField.java` and a tool-tier test in `test_schedule_explorer.py`
  (`test_a_field_of_a_hidden_class_is_reported_with_its_object`).
- In a scratch copy the test fails on the landed controller (`[['F'], ['F']]`) and passes with the change; the
  file's 14 default tests pass in 5.3 s.

## Predictions considered and not registered

- **A settled request's timeout task stays queued until its deadline.** The scheduler is
  `Executors.newSingleThreadScheduledExecutor`, whose pool keeps a cancelled task in its queue, and the bulkhead
  only calls `cancel(false)`. With a long wait and many requests that is memory held for the wait's length. Not
  registered: it shows in no public call, only in the scheduler's queue or the heap.
- The three the first review's notes list (fairness against synchronous callers, a caller granted by its own drain
  under a throwing listener, a listener that throws on the scheduler's thread) stand as written there.

## Reused, and from where

- The first review's caller, histories, runtime manifest and source fixture: copies from `../../public/` as landed
  in `pxzkrnvv`, digests in `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tmp/r1-public.sha`.
- Its statement swap for the diagnostic class (`RETURNS` to `LOSES` in `GatedHandoff.java`) and its `parent_rows`,
  rewritten in this case's step.
- The shape of my JUnit reassessment's step and helpers (`explore_one`, the proposal's controller compiled from its
  blob, the probe, rehearsal, registration and queue scripts), copied and rewritten; no scenario code.
- The setup of `verification/setups/concurrency-transfer-10/request.json`, case `x4-resilience4j-2506`, receipt
  `8907c68e197d`.

## Kinds of evidence, kept apart

Legal model witness: none. Replay on original Java: the caller's histories and the directed schedule. Exhaustive SC
coverage of original bytecode: asked of X4.6, X4.19 and X4.20, expected open. Java memory model: not registered.
Induction: none.
