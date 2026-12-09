# JUnit #6261, reassessment `schedule-cover-1`: evidence notes

Position `t6-junit` of round 2 of `in-the-loop-concurrency-transfer-10`. Parent
`12f007f531867169baefe4483b7d7e5dd15acc77`, fix `2805ce8946de27fb24add53fd842efcd9efd2940`. The claims are in
`plan.json` (revision 2), the scenarios under `public/scenario/`, the question in `schedule-cover.json`. The first
review, sealed, is the folder two levels up; its notes describe the change and the caller.

## Where this case stands

**Done in one leg: the review is published from the second job.** The explorer as landed establishes nothing on
this card. All four explorations are refused in their first run at one instruction, so T6.8 and T6.15 are open on
both revisions and T6 is no repaired core transfer in round 2. The 26 caller observations are as registered.
`repaired-attempt.json` is the round's row; `review.md` (SHA-256 `118ce2bd…`) is the page.

- **Job 1, `20261208-181053-pr-junit-framework-6-review-e8fa692f`: passed** (10m11s, peak 6.1 GiB, plan
  revision 1). It measured everything below.
- **The publisher then stopped in its page renderer, a `harness` stop.** `project_review.render` appends the
  review's `priorWork` as a line of text, and this assessment's generated plan held it as a record (`TypeError:
  sequence item 296: expected str instance, dict found`; the publisher's output is
  `~/.cache/in-the-loop/t6-junit-6261-sc1/tmp/publish-1.out`, SHA-256 `f4b1d413…`). The report it had already
  written is kept as `review-under-revision-1.json`.
- **Plan revision 2** (2026-12-08T23:53:55Z, after the first job's evidence) writes `priorWork` as one paragraph
  with the same content. No claim, prediction, allowed observation, scenario, route or environment changed, and
  the revision registers nothing.
- **Job 2, `20261208-181053-pr-junit-framework-6-review-d8901165`: passed** (10m13s step, peak 5.9 GiB, plan
  revision 2). The one corrected attempt the round allows. Its schedule summary and diagnostic equal job 1's apart
  from times and sizes, and its 26 observed lines are job 1's. The review reports this job and lists job 1 as an
  attempt under revision 1, graded against it.
- **Two proposals** for shared code are kept under `proposals/` and applied nowhere: the controller's registered
  effect behind a method handle's linker (`6145e5bb…`), and the renderer's reading of a `priorWork` record
  (`7b004a76…`).

Nothing is queued and no further leg is asked for.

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

All four explorations ended in run 0, in both jobs as in the probes, with the controller's refusal `jdk-summary` at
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

A second proposal came from the publisher's stop: `proposals/7b004a76a29dc94adbacbcb5cab56a2584270296967058db3ce4b84d7113d119/`
(base `7d60c208905a`). `project_review.render` prints a `priorWork` that is a record field by field, in place of
failing, with one unit test. Tested in `~/.cache/in-the-loop/t6-junit-6261-sc1/patch2/repo`: the 21 tests of
`test_review_findings.py` pass; without the change the new one fails with the publisher's `TypeError`.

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

## What was observed

Each job on its own rebuild of both pins. The two jobs gave the same numbers; they are quoted from the second,
`runs/20261208-181053-pr-junit-framework-6-review-d8901165/`: `schedule-cover-summary.json`,
`with-proposed-effect.json` and the `check.json` beside each receipt.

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
- No terminal observation, nothing run whole, no clock read. 12 s for the four explorations.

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
  `runs/…-d8901165/with-proposed-effect/T6.8/parent/witness.txt` (172 lines, SHA-256 `7bb36f68…`): the
  transitions of the scenario, the store, `Preconditions`, `FutureTask` and `LockSupport` up to the park.
- **T6.15, return order in the 60 runs:** A before B in 54 and B before A in 6 on the landed archive, 51 and 9 on
  the parent's; the task's outcome was stored before both returns in every run.
- **T6.15, the directed schedule** (1,316 transitions on the landed archive, 1,220 on the parent's, each repeated
  by a second run): B stands at `LockSupport.park` after its transition 892 (866 on the parent), having read the
  state of the task A runs; for A's next 116 transitions the record says B cannot move; A stores the outcome at
  932 (906) and unparks B from `finishCompletion` at 1,008 (982); A returns at 1,250 (1,177); B's park ends at
  1,254 (1,181) and B returns at 1,312 (1,216). On the landed archive B reads the supplier's `runner` at 789,
  between A's two writes of it (368, 1,019), and again after.
- 232 s for the diagnostic; peak child process 227,444 KiB.

| Job | Source | Plan | Started, finished (UTC) | Step | CPU | Peak |
|---|---|---|---|---|---|---|
| `…-e8fa692f` | `f4b726c123fc` | revision 1 | 2026-12-08 23:39:26, 23:49:51 | 611.1 s | 1,691 s | 6,571,941,888 bytes |
| `…-d8901165` | `7d60c208905a` | revision 2 | 2026-12-08 23:56:41, 2026-12-09 00:07:08 | 613.1 s | 1,692 s | 6,383,017,984 bytes |

About 370 s of a step are the rebuild and the caller histories, 244 s the explorations. Both results are recorded
in commit `04b5925287b5` (jj change `tqxppkupulvv`) on the collecting line; the publisher laid each job's 39 files
here by digest. Source ids are as the jobs recorded them: the line's commits have since been given other ids for
the same changes (`tmwpqqplwnks`, `uvozrowtzqkw`).

## Open claims, with the first stop of each

- **T6.8, both revisions.** Open. First stop `jdk-summary`: `MethodHandle.linkToSpecial` at index 11 of
  `DirectMethodHandle$Holder.invokeSpecial` ran no Java frame and has no registered effect; run 0, after 600
  transitions (landing) and 597 (parent), under `CompositeKey.equals` in the creator's own request. Receipts:
  `runs/…-d8901165/schedule-cover/T6.8/{fix,parent}/receipt.json`. What would close it: the controller registering
  the effect of the method a linker reaches (proposal `6145e5bb…`), then the same registered exploration. The
  diagnostic says what that exploration then gives; it is not a result.
- **T6.15, both revisions.** Open at the same stop, after 920 transitions (landing) and 870 (parent), in B's call.
  Its part "a schedule that shows B waiting for A's task" is open with it. Beyond the stop the diagnostic's search
  did not finish in 60 runs, so this row needs more than the proposal: see *Open beside the claims*.
- The first review's first stop for T6.8 (the frozen compiled-interval route at `ConcurrentMap.get`, index 5 of
  `getStoredValue`) stands in its own record. This route gets further on the same call: it executes the map
  lookup and stops inside the key comparison the lookup makes.

## Remaining defects and maintainer questions, as observed

From the thirteen histories of this assessment's jobs; the lines are in `review.md` and each job's
`observations.json`.

- **T6.7, a key whose display throws (the two revisions differ).** Ordinary use gives V on both. The parent's
  nested call parks on its own task. On the landing the key's own exception is thrown from `toString()` under the
  guard's message supplier and escapes both calls; no precondition violation is thrown. As registered on both.
- **T6.12, a `put` for the key being computed (the two revisions differ).** The parent's map holds X and the actor
  is parked on its displaced task. On the landing `put` throws the precondition violation after it has stored X,
  the outer call throws the same object, and `get` returns X. As registered on both.
- **T6.13, two creators that ask for each other's key (left in place).** A parked on L's task, whose runner is B,
  and B on K's task, whose runner is A, on both revisions, one line. As registered.
- **The maintainer question on `put`** (is the replacement before the rejection intended) stands as asked.
- **The plan's two other questions** are about this route and are answered by the rows: the explorer as landed
  binds neither the blocked parent task nor the landed rejection (T6.8 open), and shows no transient product wait
  (T6.15 open).
- No further `Remaining defect` claim was registered.

## What was done, in order

1. Read the brief in full, the card, the round's page, the fork record, the plan, and the first review's notes.
2. Read the store's two sources again (the lookup, both compute methods, the supplier), and the controller's
   refusals, natives and blocked-terminal report.
3. Wrote both scenarios and probed each on both cached archives: four refusals at one instruction.
4. Read the refused run's record to place the stop, and confirmed it on a small fixture.
5. Wrote the controller change in a scratch copy, probed T6.8 on both sides and T6.15 on the landed side with it,
   fixed the scenario's message check, tested the change and laid it under `proposals/`.
6. Wrote the job step, copied the first review's caller files byte for byte (digests checked), rehearsed the step.
7. Registered plan revision 1, ran `project-job` last, described and submitted the job.
8. Job 1 passed and was collected on another line. `project-publish` laid its files, wrote `review.json` and
   failed in the renderer. Diagnosed from the traceback; registered revision 2; ran `project-job` again; queued
   job 2.
9. Job 2 passed. Published, compared the two jobs' records, wrote `repaired-attempt.json` and these notes.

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
- `sync.py check` reports one error on this line since this leg's second commit, about an earlier landed commit
  and no file of this case: change `wtmltuyyqwrw` names a log of session `6c5c7798-…` that this tree's manifest
  does not list, while the default workspace's does ("a merge brings that here"). `sync.py adopt-logs` reports
  the same and changes nothing. Merging lines is the watcher's.
- The proposals' `base` and the jobs' source ids are commit ids of this line as they were; the same changes have
  other ids now.

## Kinds of evidence, kept apart

- **Finite original-JVM observations:** the thirteen histories a side, 26 of 26 as registered, in each job.
- **Replay on original Java:** T6.1's history exhibits the parent's wait by its edge, as in the first review. The
  explorer as landed replayed nothing.
- **Exhaustive SC coverage of original bytecode:** none. All four explorations stopped at a refusal in run 0.
- **Java memory-model evidence:** none. **Induction:** none.
- **Apart from all five:** the diagnostic with the proposal's controller. Its two complete explorations of T6.8
  and its directed schedule of T6.15 ran on the original classes, with a controller that is not the round's.

## Raw listings

Under `~/.cache/in-the-loop/t6-junit-6261-sc1/` (not in the repository):

- `tmp/probe-own-fix.out` (SHA-256 `863ab1b1…`), `tmp/probe-own-parent.out` (`42821182…`),
  `tmp/probe-second-fix.out` (`7faee718…`), `tmp/probe-second-parent.out` (`b5277d0f…`): the four refusals with
  the controller as landed.
- `tmp/probe-own-fix-patched.out` (`5afb18a3…`), `tmp/probe-own-parent-patched.out` (`486d268a…`, with the parked
  actor's twenty frames), `tmp/probe-second-fix-patched.out` (`c3090e33…`): the same with the proposal's controller.
- `tmp/adapter-check-2.out` (`c56be0a1…`): the rehearsal of the job step, with the publisher's sentence for each
  row.
- `tmp/publish-1.out` (`f4b1d413…`): the publisher's traceback after the first job.
- `probe/`: each probe's receipt and run records. `patch/repo/`: the scratch copy the proposal was tested in.

The first review's disassemblies of the store's classes are named in its own notes.
