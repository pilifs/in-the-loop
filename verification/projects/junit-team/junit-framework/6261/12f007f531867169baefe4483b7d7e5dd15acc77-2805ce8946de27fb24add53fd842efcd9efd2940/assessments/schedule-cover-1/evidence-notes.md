# JUnit #6261, reassessment `schedule-cover-1`: evidence notes

Position `t6-junit` of round 2 of `in-the-loop-concurrency-transfer-10`. Parent
`12f007f531867169baefe4483b7d7e5dd15acc77`, fix `2805ce8946de27fb24add53fd842efcd9efd2940`. The claims are in
`plan.json` (revision 1), the scenarios under `public/scenario/`, the question in `schedule-cover.json`. The first
review, sealed, is the folder two levels up; its notes describe the change and the caller.

## Where this case stands

**The first job measured what the plan expected, and its review page could not be rendered. A second job, the one
corrected attempt, is queued.**

- **Job 1, `20261208-181053-pr-junit-framework-6-review-e8fa692f`: passed** (10m11s, peak 6.1 GiB, source
  `f4b726c123fc`, plan revision 1). 26 of 26 caller observations as registered; T6.8 and T6.15 open on both
  revisions at one first stop; the diagnostic as the probes said. See *What the first job observed*.
- **The publisher wrote `review.json` from it and then failed in its page renderer, a `harness` stop:**
  `project_review.render` appends the review's `priorWork` as a line of text, and the generated plan of this
  assessment held it as a record (`TypeError: sequence item 296: expected str instance, dict found`; the
  publisher's output is `~/.cache/in-the-loop/t6-junit-6261-sc1/tmp/publish-1.out`, SHA-256 `f4b1d413…`). That
  first report is kept as `review-under-revision-1.json`.
- **Plan revision 2** (2026-12-08T23:53:55Z, after the first job's evidence) writes `priorWork` as one paragraph
  with the same content. No claim, prediction, allowed observation, scenario, route or environment changed, and
  the revision registers nothing. A revised plan has another digest, so the publisher grades the first job
  against revision 1 and takes no row from it.
- **Job 2, `20261208-181053-pr-junit-framework-6-review-d8901165`** (same step, same batch, supersedes job 1) is
  job 2 of at most 3 and the one corrected attempt the round allows.

**Next action, on resuming** (reopen these notes, `plan.json` and the job's receipt first; change nothing under
`public/` before the result is collected):

1. `python3 jobs/pipeline.py view --batch pr-junit-framework-6261-f0a17aca1ea5-proof` and read job 2's state. A
   result recorded on another line is read by the publisher from its commit.
2. `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/junit-team/junit-framework/pull/6261
   --revision 2805ce8946de27fb24add53fd842efcd9efd2940 --assessment schedule-cover-1`.
3. Hold job 2 against job 1 and the plan (`scheduleCoverage.predictedStops`, `withProposedEffect`). Report what
   differs as it came.
4. `python3 -B ~/.cache/in-the-loop/t6-junit-6261-sc1/tools/repaired_attempt.py LEGS JOB --write` after writing
   its text fields (`repaired_text.json` beside it); bring these notes and `fork-story.md` up to the result; run
   `python3 lib/tools/test_costs.py run --changed`; commit.
5. If job 2 fails or the publisher stops again: no further corrected attempt is allowed. Record the stop; the
   first job's `review.json` stands as kept.

## What each claim is checked by

| Claim | Checked by | Kind of evidence |
|---|---|---|
| T6.1 to T6.7, T6.9 to T6.14 | the first review's caller, unchanged: thirteen histories on each pin (`public/comparison.json`) | finite original-JVM observations |
| T6.8 | `OwnValueRequestRejectedBeforeWaiting`, one actor, allowed `inner=PVE outer=same fallback=0` | schedule cover, counterexample or open row |
| T6.15 (new in this assessment's plan) | `SecondRequesterReceivesTheCreatedValue`, two actors, allowed `A=V B=V get=V creators=1 fallback=0` | the same |

The three `Remaining defect` claims (T6.7, T6.12, T6.13) and the maintainer question on `put` are the first
review's and are measured again by the same histories. I registered no further `Remaining defect` claim: reading
the supplier's two reads and their callers again gave no prediction beyond the first review's, whose notes list the
three it considered and left (a `remove` for the pending key, a creator that closes its store, the typed overloads).

## The scenarios, and what was shaped

Both are one source for both revisions, written from the round's driver `PoolLink.java` and the fixture
`SelfWait.java`, with the key and value conventions of the first review's caller (keys equal by label, hash code
42; values compared by reference).

- **An actor's method is one call of a helper.** The controller holds whatever thread enters `actorN()`, so a
  warm-up that called it from the starting thread would end the run as a harness refusal.
- **Warm-up, on throwaway stores, only on paths that end:** an unequal key with the same hash code computed inside
  a creator; a completed key asked for again; a creator that throws (T6.8); both actors' calls one after the other
  (T6.15); and a second thread, started and joined inside `setup()`, that asks for a key while its creator stands
  in it. That last one runs the store's own wait and wake-up once. Both probes' receipts list nothing under
  `ranWhole`.
- **T6.8 warms the measured request itself only where it ends.** `setup()` looks for the field `runner` on the
  supplier class. On the landed revision it runs the request once on a throwaway store and requires the allowed
  observation. On the parent the request never ends, so it is left to the actor.
- **T6.15's gate is the scenario's own.** A's creator sets a volatile flag and unparks the thread published in a
  volatile field, if any; B publishes itself and parks until the flag is set. A never waits there. A park at the
  gate says nothing about the store.
- **`observe()` reads the scenario's fields.** It asks the store for K only when both calls of T6.15 have ended,
  and never in T6.8: at the parent's terminal state the entry is pending and a read would park the observer.
- **`inner=PVE` is three checks:** the exception's class, its first three frames (`Preconditions.condition` under
  `DeferredSupplier.rejectSimpleDeadlock` under `DeferredSupplier.get`), and a message that names the actor's
  thread by number and name, the namespace and the key. The thread's whole display is not compared: it loses its
  group once the thread has ended, which the first probe showed as `PVE(another message)`.
- **The order of T6.15's two returns is not in the observation.** The job step reads it from each run's record,
  where a return is an instruction of the store's own method.

## The first stop

All four explorations are expected to end in run 0 with the controller's refusal `jdk-summary` at
`java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Object,Object,Object)I`, index 11: "the call to
`java.lang.invoke.MethodHandle.linkToSpecial` … ran no Java frame and has no registered effect".

- **What the actor was doing.** The second lookup of the key: `ConcurrentHashMap.get` (index 73) finds the pending
  entry's node and calls `CompositeKey.equals` (index 2) with the new composite key. `CompositeKey` is a record on
  both revisions. The `equals` the compiler gives a record is a call site bound to method handles whose first test
  is `Class.isInstance`, a native method, and a direct method handle reaches it through the linker
  `MethodHandle.linkToSpecial` with no Java frame of its own.
- **Why the controller refuses it.** It registers the effect of a native method by the method an instruction
  names. Here the instruction names the linker. `java.lang.Class` is among the owners registered as having no
  effect on what actors share; the linker is not.
- **Why no scenario avoids it.** The card's request is a second lookup of the same namespace and key, and every
  lookup makes a composite key of its own. T6.8's actor reaches it inside its creator (the last instruction of the
  scenario is index 17 of the creator's lambda), T6.15's requester in its one call.
- **It is not particular to JUnit.** A 25-line fixture with one actor comparing two equal records is refused the
  same way after 53 transitions.

### The proposal

`proposals/6145e5bbbf53a5f266a5f9e2d3b8e4ea37dd671ff58513e0f69ae0fcf393194b/` (base `e8e5d75e0ceb`): three files.

- `ScheduleController.java` (`5cda75f1…` to `3d0400aa…`): when a call of `MethodHandle.linkTo*` ran no Java
  frame, and the actor stands in the form of a direct method handle whose first argument is that handle, the
  controller reads the handle's member. If every method of that name in the member's class is native, the call is
  recorded as `native CLASS.METHOD… linked by java.lang.invoke.MethodHandle.linkTo…` and gets the effect
  registered for that method, when it is one of those registered as having none. Anything else is refused as
  before, or by the member's name.
- `fixtures/RecordEquals.java` (new) and a tool-tier test in `test_schedule_explorer.py`: one run of the fixture
  ends `equal=true`, its one call without a frame is named `java.lang.Class.isInstance`, and the independent
  checker takes the effect from that name and still refuses a bare linker call. The checker needs no change.
- **Tested** in a scratch copy outside the checkout (`~/.cache/in-the-loop/t6-junit-6261-sc1/patch/repo`): the new
  test, the existing tool-tier test and the twelve unit tests of the file pass (14 tests, 5.8 s); the controller as
  landed refuses the fixture. The file's proof-tier test was not run.

## Probes (not evidence)

On the first review's laid copies of the setup's cached archives, under the probe's cap, one at a time. The job
rebuilds its own archives.

| Scenario, side | Controller | Result |
|---|---|---|
| T6.8, fix | as landed | refused in run 0 after 600 transitions (1,864 instructions) |
| T6.8, parent | as landed | refused in run 0 after 597 transitions (1,855 instructions) |
| T6.15, fix | as landed | refused in run 0 after 920 transitions (2,769 instructions), in B's call |
| T6.15, parent | as landed | refused in run 0 after 870 transitions (2,648 instructions), in B's call |
| T6.8, fix | proposal's | complete, 1 run, 2,559 transitions, 9,034 instructions, `inner=PVE outer=same fallback=0`, repeated by the explorer; the checker says established |
| T6.8, parent | proposal's | complete, 1 run, 862 transitions, 2,728 instructions, blocked terminal `inner=incomplete outer=incomplete fallback=0`, repeated; the checker says refuted |
| T6.15, fix | proposal's | 60 runs (the probe's limit) in 102 s, 67,256 transitions, every run in the allowed observation; not finished |

- **T6.8 on the landed archive, with the proposal's controller:** the guard is entered at transition 784 and
  throws at 2,220 (the message is formatted between); the first instruction of `FutureTask.get` is at 2,322, after
  the throw; no instruction of `FutureTask.awaitDone` and no park.
- **T6.8 on the parent, with the proposal's controller:** the actor is parked in `LockSupport.park(Object)` on a
  `FutureTask` that is the receiver of its `awaitDone` frame and of the `FutureTask.run` frame further down its own
  stack, under `DeferredSupplier.run`.
- **T6.15 with the proposal's controller is large.** After 60 runs the search had only reordered the creator's
  last fifteen transitions (its runs leave run 0 between positions 727 and 738 of the creator's 741). Six of run
  0's nine requests are at `DirectMethodHandle$Holder.fieldAccess`: a record accessor's unsafe read, whose
  footprint names no object and so conflicts with every store of the other actor. The size of the whole search was
  not established. The diagnostic is registered with 60 runs a side as its time bound.
- **One directed schedule of T6.15** (rehearsal): the requester stands at `LockSupport.park` after reading the
  state of the task the creator runs; the creator then stores the outcome, unparks it from `finishCompletion` and
  returns; the requester's park ends and it returns V. 1,316 transitions on the landed archive, 1,220 on the
  parent's; a second run repeated each.
- **The job step was rehearsed** in a scratch copy with the diagnostic limited to 6 runs, and its four rows given
  to the publisher's `project_schedule_cover.qualify`: four open rows with the first stop. 60 s, peak child
  process 159,440 KiB.

A further limit I expect past this stop and did not reach: `FutureTask.awaitDone` yields in a loop while the
task's state is `COMPLETING`. A schedule that puts the requester's read between the creator's two state writes and
then lets the requester go on would spin until the run's transition budget, which the controller reports as a
`budget` refusal.

## What the first job observed

On its own rebuild of both pins. Numbers are from `runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/`:
`schedule-cover-summary.json`, `with-proposed-effect.json` and the `check.json` beside each receipt.

**The thirteen caller histories:** 26 of 26 observations as registered, the first review's lines again.

**The four rows, with the explorer as landed:**

| Claim, side | Predicted | Verdict | Runs | Transitions | Instructions | First stop |
|---|---|---|---|---|---|---|
| T6.8, fix | established | open | 1 | 600 | 1,864 | `jdk-summary`, run 0 |
| T6.8, parent | refuted | open | 1 | 597 | 1,855 | `jdk-summary`, run 0 |
| T6.15, fix | established | open | 1 | 920 | 2,769 | `jdk-summary`, run 0, in B's call |
| T6.15, parent | established | open | 1 | 870 | 2,648 | `jdk-summary`, run 0, in B's call |

- **One stop in all four:** `java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Object,Object,Object)I`,
  index 11, "the call to `java.lang.invoke.MethodHandle.linkToSpecial` … ran no Java frame and has no registered
  effect". The last instruction of the store before it is `CompositeKey.equals`, index 2; of the map,
  `ConcurrentHashMap.get`, index 73; of the scenario, index 17 of the creator's lambda (T6.8) and index 31 of
  `requestValue` (T6.15).
- No terminal observation, nothing run whole, no clock read. 11.4 s for the four explorations.

**The diagnostic, with the proposal's controller (no row, not counted):**

| Claim, side | Checker | Runs | Transitions | Instructions | Terminal | Repeated by the explorer |
|---|---|---|---|---|---|---|
| T6.8, fix | established, complete | 1 | 2,559 | 9,034 | `inner=PVE outer=same fallback=0` | yes |
| T6.8, parent | refuted, complete | 1 | 862 | 2,728 | blocked, `inner=incomplete outer=incomplete fallback=0` | yes |
| T6.15, fix | open at its 60 runs | 60 | 67,256 | 206,848 | `A=V B=V get=V creators=1 fallback=0` in all 60 | no (not complete) |
| T6.15, parent | open at its 60 runs | 60 | 63,909 | 198,777 | the same in all 60 | no (not complete) |

- **T6.8, fix:** the guard is entered at transition 784 and throws at 2,220; `FutureTask.get` is first entered at
  2,322; no instruction of `FutureTask.awaitDone`, no park.
- **T6.8, parent:** the actor is parked in `LockSupport.park(Object)`; the object it is parked on is the receiver
  of its `FutureTask.awaitDone` frame and of a `FutureTask.run` frame on its own stack. The schedule's lines are
  `runs/…/with-proposed-effect/T6.8/parent/witness.txt`.
- **T6.15, return order in the 60 runs:** A before B in 54 and B before A in 6 on the landed archive, 51 and 9 on
  the parent's; the task's outcome was stored before both returns in every run.
- **T6.15, the directed schedule** (1,316 transitions on the landed archive, 1,220 on the parent's, each repeated
  by a second run): B stands at `LockSupport.park` after its transition 892 (866 on the parent), having read the
  state of the task A runs; for A's next 116 transitions the record says B cannot move; A stores the outcome at
  932 (906) and unparks B from `finishCompletion` at 1,008 (982); A returns at 1,250 (1,177); B's park ends at
  1,254 (1,181) and B returns at 1,312 (1,216). On the landed archive B reads the supplier's `runner` at 789,
  between A's two writes of it (368, 1,019), and again after.
- 230 s for the diagnostic; peak child process 227,732 KiB.

**Job:** started 2026-12-08T23:39:26Z, finished 23:49:51Z; step 611.1 s, 1,691 CPU-seconds, peak 6,571,941,888
bytes; about 370 s of the step are the rebuild and the caller histories, 242 s the explorations. Recorded in commit `fd942acb766a` (jj change
`tqxppkupulvv`) on the collecting line; the publisher laid its 39 files here by digest.

## What was done before the job, in order

1. Read the brief in full, the card, the round's page, the fork record, the plan, and the first review's notes.
2. Read the store's two sources again (the lookup, both compute methods, the supplier), and the controller's
   refusals, natives and blocked-terminal report.
3. Wrote both scenarios and probed each on both cached archives: four refusals at one instruction.
4. Read the refused run's record to place the stop, and confirmed it on a small fixture.
5. Wrote the controller change in a scratch copy, probed T6.8 on both sides and T6.15 on the landed side with it,
   fixed the scenario's message check, tested the change and laid it under `proposals/`.
6. Wrote the job step, copied the first review's caller files byte for byte (digests checked), rehearsed the step.
7. Registered plan revision 1, ran `project-job` last, described and submitted the job.

## Reused, and from where

- The first review's caller, histories and runtime manifest (`../../public/`, at this line's revision): byte-for-byte
  copies under `public/`, digests in `~/.cache/in-the-loop/t6-junit-6261-sc1/tmp/r1-public.sha`. Its laid class
  path and sources under `~/.cache/in-the-loop/t6-junit-6261/` for the probes.
- The shape of the job step from this fork's Pulsar reassessment
  (`…/pulsar/25988/…/assessments/schedule-cover-1/public/adapter/review_one_eviction_schedules.py`): `one_row`,
  `explore_one`, `Controller`, the summary file. The readings are this case's.
- The scenario's form from `verification/experiments/concurrency-transfer-10/driver/PoolLink.java` and
  `examples/tools/targets/java/schedules/fixtures/SelfWait.java`. No scenario code of another case.
- The setup: receipt `1a72b5b98efb`, its bundle and class path. No earlier JUnit example or review touches this
  class.

## Open beside the claims

- Whether a diagnostic run with a proposed controller should be part of a round 2 job at all. It is labelled, lies
  in its own folder and no row points to it; the parent decides what to make of it.
- Whether the controller should take the proposal, and whether an unsafe read through a method handle's field
  accessor can be given its object (T6.15's search depends on it).
- The `COMPLETING` loop above.

## Kinds of evidence, kept apart

Finite original-JVM observations (the thirteen histories a side); a replay on original Java of the parent's wait by
its edge (T6.1, from the first review's observer); exhaustive SC coverage of original bytecode: none expected from
the explorer as landed; Java memory-model evidence: none; induction: none.

## Raw listings

Under `~/.cache/in-the-loop/t6-junit-6261-sc1/` (not in the repository):

- `tmp/probe-own-fix.out` (SHA-256 `863ab1b1…`), `tmp/probe-own-parent.out` (`42821182…`),
  `tmp/probe-second-fix.out` (`7faee718…`), `tmp/probe-second-parent.out` (`b5277d0f…`): the four refusals with
  the controller as landed.
- `tmp/probe-own-fix-patched.out` (`5afb18a3…`), `tmp/probe-own-parent-patched.out` (`486d268a…`, with the parked
  actor's twenty frames), `tmp/probe-second-fix-patched.out` (`c3090e33…`): the same with the proposal's controller.
- `tmp/adapter-check-2.out` (`c56be0a1…`): the rehearsal of the job step, with the publisher's sentence for each
  row.
- `probe/`: each probe's receipt and run records. `patch/repo/`: the scratch copy the proposal was tested in.

The first review's disassemblies of the store's classes are named in its own notes.
