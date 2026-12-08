# Pulsar #25988, reassessment `schedule-cover-1`: notes

Round 2 of the concurrency transfer study for T2: what the schedule explorer, as landed, establishes on "two
triggers share one eviction". The first review of this pair is sealed in the folder two levels up
([review](../../review.md), [first attempt](../../first-attempt.json), [its notes](../../evidence-notes.md)) and is
read here, never written. [Round 2](../../../../../../../experiments/concurrency-transfer-10/round-2.md) ·
[card](../../../../../../../experiments/concurrency-transfer-10/cards/t2-pulsar-25988.md) ·
[brief](pr-pulsar-25988-5c13e2602dd2-brief.md) · [plan](plan.json) · [registration](schedule-cover.json)

## Where this case stands

**Leg 2 (2026-12-08): the first job is back and its [review](review.md) is published; a second job is queued for
the parent's search.**

- **Job 1**, `20261208-180907-pr-pulsar-25988-5c13-review-476ff335`, passed in 1h30m at a 3.6 GiB peak, under plan
  revision 1. The published review is the report of that job. What it measured is under *What was observed*.
- **Plan revision 2** (22:55:33Z) raises the registered limit of T2.9's exploration on the parent archives from
  3,000 to 6,000 runs and registers what the second job's search is predicted to show. It was made after job 1's
  evidence for T2.9 and the record and the review label it so. No prediction, scenario, digest or allowed
  observation changed.
- **[`repaired-attempt.json`](repaired-attempt.json)** is the round's record after job 1: a repaired core transfer by
  the round's three conditions, with the parent's unfinished search stated beside it. Scoring is the parent's.
- **Job 2**, `20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60` (same batch,
  `pr-pulsar-25988-5c13e2602dd2-proof`), is queued with this commit: the same step on plan revision 2. It is job 2
  of at most 3, and the leg that reads it is the third and last.

**Next action on resuming** (reopen this file, `plan.json` and the job's receipt first; change nothing under
`public/` before the result is collected):

1. `python3 jobs/pipeline.py view --batch pr-pulsar-25988-5c13e2602dd2-proof` and read job 2's state.
2. The first job's report is kept as `review-under-revision-1.md` and `.json` (copies made in leg 2), so
   publishing again loses nothing:
   `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/pulsar/pull/25988 --revision fbcfacf324ef02c7c6fe639056fc7aa779262767 --assessment schedule-cover-1`.
3. Hold the parent's row against the predictions of revision 2 (`scheduleCoverage.parentSearch` in `plan.json`):
   complete or not, the number of runs, the observations, `replayedByTheExplorationItself` in
   `runs/JOB/schedule-cover/T2.9/parent/witness-replays.json`, the installer check.
4. Bring `repaired-attempt.json` up to the second job (`tools/repaired_attempt.py 3 JOB1 JOB2 --write` under
   `~/.cache/in-the-loop/t2-pulsar-25988-sc1/`, after editing its `repaired_text.json`), then *What was observed*
   and `fork-story.md`; run the tests of what changed and commit.
5. If job 2 failed or stopped for a `harness` or `setup` cause: the review of job 1 stands as published. Record the
   diagnosis; no leg is left to read a third job, so a correction is a blocker for the parent to judge.

## What each claim is checked by

| Claims | Method | Where |
|---|---|---|
| T2.1 to T2.8, T2.11 | The first review's nine caller histories, unchanged, one JVM a side | `public/caller/` (byte-for-byte copies; digests equal the sealed files') |
| T2.9 | Schedule explorer, scenario `OneEvictionForTwoTriggers`: two triggers at 99 bytes | parent `refuted` (limit 3,000 runs in job 1, 6,000 in job 2), landing `established` |
| T2.12 (new, Control) | Schedule explorer, `NoEvictionBelowThreshold`: two triggers at 97 bytes | `established` on both |
| T2.13 (new, Formal obligation) | Schedule explorer, `OneEvictionForTwoInserts`: two public one-byte inserts at 99 bytes | parent `refuted`, landing `established`; expected to stay open |
| T2.10 | None in this assessment: an open row a side | the cover removes neither the history bound nor the actor bound |

The independent control of T2.9 is threefold: the parent side through the same explorer and scenario (it must show
the duplicate), T2.12 through the same fixture and readback (it must show no job), and the recorder's admissions,
which are read apart from the returned futures. The job step also reads every explored run's record and checks
that the actors that entered the original `triggerEvictionToMakeSpace` are the submitters the recorder reports
(`installerCheck` in `check.json`).

## The scenarios, and what was shaped

Three classes under `public/scenario/`, each the whole scenario in one file. Their initial state is the caller
histories': public constructor at maximum 200 and watermark 1.0, one public insert of 99 bytes (97 in the control),
maximum lowered to 100. The trigger scenarios call the original method through the first review's
`EvictionTrigger`, compiled with the scenario and registered by digest (`with` in `schedule-cover.json`).

- **The eviction executor is a recorder** that accepts each `execute` once under its own lock, keeps the
  submitting thread and the runnable, and starts nothing (the card's recording executor).
- **No thread besides the actors may be alive.** The ordered scheduler the constructor asks for is built, handed
  over and shut down in `setup()`. The class path's Log4j configuration keeps a scheduler thread
  (`Log4j2-TF-1-Scheduled-1`), so `setup()` ends with `LogManager.shutdown()` and then joins every thread it finds
  outside the JVM's own groups. The trigger reads neither the scheduler nor a logger.
- **Warm-up:** `setup()` runs both calls once on a throwaway manager and holds the result to the expected string.

## What was done before the job, in order

1. Read the brief, the round's pages, the first review's notes and story; wrote `handoff.json` with `project-setup`.
2. Copied the first review's `public/` (caller, `comparison.json`, `runtime.json`) and checked the digests.
3. Wrote the scenarios and probed them on the setup's cached archives (below).
4. Wrote the job step, `public/adapter/review_one_eviction_schedules.py`, and rehearsed its schedule part twice in
   a scratch copy outside the checkout (below).
5. Registered revision 1, then `project-job`, the manifest's description, `pipeline.py submit`.
6. Leg 2: read job 1's receipt and records, published its review with `project-publish`, and wrote
   `repaired-attempt.json` for it.
7. Read the parent's 3,000 run records for how far its search had come (below), rehearsed the step's path for a
   complete exploration that is refuted, registered revision 2 and queued job 2.

## Probes (not evidence)

Each under the probe cap, on round 1's laid copy of the setup's archives (`~/.cache/in-the-loop/t2-pulsar-25988/cp`,
jar digests equal the plan's), JDK 25.0.5+8, with `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/probe.py`.

- **First try of the scenario:** the explored JVM ended in `setup()`; my own thread check named
  `Log4j2-TF-1-Scheduled-1`. Hence the Log4j shutdown above.
- **`OneEvictionForTwoTriggers`, landing:** complete in 22 runs, 3,798 transitions, 9,054 instructions, 40 s; the
  two allowed observations (`jobs=[A]` in 12 runs, `jobs=[B]` in 10); nothing ran whole, no clock read.
- **Same, parent:** stopped at my cap of 140 runs after 257 s (1.85 s a run). Run 0, the serial order, coalesces;
  run 1 ends `handles=distinct jobs=[B,A]`, run 4 `handles=distinct jobs=[A,B]`. The search's divergence positions
  suggest some hundreds of runs to finish, which is why the parent has a registered limit of 3,000.
- **`NoEvictionBelowThreshold`:** one run of 32 transitions on each side; no pair of transitions depends on another.
- **`OneEvictionForTwoInserts`, landing:** run 0 completed (3,493 transitions, 2 clock reads, `jobs=[A]`); then the
  explorer stopped: "run 1 did not repeat the instructions of the run it continues". Running run 0's schedule again
  gave the same instructions for 1,217 transitions and then another branch of
  `java.util.concurrent.ConcurrentSkipListMap.doPut`. The skip list draws its index levels at random, in `setup()`'s
  insert and in each actor's.
- **Rehearsals of the step** (scratch copy, small limits): landing rows as above; parent T2.9 at 8 runs refuted and
  not complete, each outside schedule repeated twice by the controller; T2.13 open on both. The installer check
  first counted `monitorenter`, which the controller logs once more when it had to wait; it counts `monitorexit` now.
- **Rehearsal before job 2** (leg 2, `tools/adapter_check_complete_refuted.py`): job 1 never took the step's path
  for a complete exploration that is refuted. The landed archive's T2.9 scenario with `jobs=[B]` removed from the
  allowed observations, in a scratch copy: complete in 22 runs, refuted, the explorer's own repetition of the
  schedule recognised (`replayedByTheExplorationItself`), and the shared review row accepted the records.

## Predictions considered and not registered

- **A trigger against the owner's cleanup** (the accepted job run as an actor, the windows of T2.6 and T2.11) as a
  schedule question. Not registered: the terminal string cannot tell T2.11's window from T2.6's without the run
  record, and the two caller histories hold those windows already. It is the natural next schedule claim.
- **The size of the parent's search.** Not predicted in leg 1 beyond "more than 140 runs". Predicted in revision 2
  from job 1's records (below).
- **A further `Remaining defect` claim** (leg 2). The code gives one candidate: the job's `finally` block clears
  the marker with `set(null)` whoever owns it, so after T2.7's history A's late job clears B's marker and a third
  trigger queues a third job. The first review considered it and judged it T2.7's defect one step further
  ([its notes](../../evidence-notes.md), *Predictions considered and not registered*); nothing in job 1 changes
  that, so no claim is added. Nothing else in the six changed lines or their callers gives a reason for one.

## Reused, and from where

- The caller, its nine histories and the runtime manifest: `../../public/` of the sealed first review, unchanged.
- The job step's frame (`Controller`, `replay_outside`, `one_row`, `review`): my step of the Commons Pool
  reassessment, `verification/projects/apache/commons-pool/452/…/assessments/schedule-cover-1/public/adapter/review_idle_place_schedules.py`
  at `tkqkktynttyt`, without its first-level diagnostic. No scenario code is shared with another case.

## Open beside the claims

- **A counterexample from a search that stopped short** is reported by the review as run a second time, though the
  explorer repeats a schedule only after a complete search. The step makes the two runs itself
  (`witness-replays.json`). The shared-code change is the Commons Pool case's proposal `60d0625fd3b1`; none is
  added here. Job 2 asks for the complete search, which would make the review's sentence true as written.
- **Whether the public insert can be covered at all** by this route: not as the explorer is (T2.13, below).
- **The review's headline** quotes T2.10's open row after "Primary intent". The text is the job's own row.

## What was observed

Job 1, `20261208-180907-pr-pulsar-25988-5c13-review-476ff335`, at source `da63b8185736`, plan revision 1: passed,
one step, 1h30m (20:27:32Z to 21:57:51Z), 9,505 CPU seconds, peak 3.6 GiB. The schedule part took 5,219 s, of
which the parent's exploration of T2.9 took 5,116 s. All 26 rows have the verdict or observation registered for
them, except T2.13's two, which are open as expected. Records: `runs/JOB/`, summary in
`schedule-cover-summary.json`.

| Claim, side | Predicted | Verdict | Complete | Runs | Transitions | Instructions | Observations (runs) |
|---|---|---|---|---|---|---|---|
| T2.9, landing | established | established | yes | 22 | 3,798 | 9,054 | `handles=same jobs=[A]` (12), `handles=same jobs=[B]` (10) |
| T2.9, parent | refuted | refuted | no, 3,000-run limit | 3,000 | 1,025,298 | 2,568,434 | `handles=distinct jobs=[B,A]` (1,483), `handles=distinct jobs=[A,B]` (1,512), `handles=same jobs=[A]` (4), `handles=same jobs=[B]` (1) |
| T2.12, landing | established | established | yes | 1 | 32 | 52 | `A=empty B=empty handles=none jobs=[]` |
| T2.12, parent | established | established | yes | 1 | 32 | 52 | the same |
| T2.13, landing | established | open | no | stopped at run 2 | | | first run `size=101 jobs=[A]` |
| T2.13, parent | refuted | open | no | stopped at run 1 | | | first run `size=101 jobs=[A]` |

In every run of T2.9 and T2.12 both actors returned, both handles of T2.9 were pending and no work had started.
Nothing ran whole (`ranWhole` is empty) and no clock was read.

- **Landing, T2.9.** The independent checker accepts the records as complete: 88 races, each with its other order
  run. The explorer ran the first schedule of each observation a second time itself. Longest run 181 transitions.
- **Parent, T2.9: the witness is the explorer's own.** Its search reached two distinct pending futures with two
  accepted jobs at run 1 (`jobs=[B,A]`) and run 4 (`jobs=[A,B]`), 358 transitions each. Run 1 by position, from
  `schedule-cover/T2.9/parent/witness.txt` (214 lines, SHA-256
  `f6429eaae606df44413a0a5f0079d870a3426f959a2fb885f376b19fe97450da`, the transitions of both runs inside
  `org.apache.bookkeeper.mledger` and `AtomicReference`):
  1. A reads the empty marker (11), enters `updateAndGet`, reads it again (21) and makes its future. The search
     gives B the turn at position 65, where A's compare-and-set would have run.
  2. B reads empty twice (76, 86), installs its future (compare-and-set at 130, `updateAndGet` returns at 135),
     submits (159) and returns (186).
  3. A's compare-and-set runs now and fails (190). `updateAndGet` reads B's future (196), the update function maps
     it to null, and the next compare-and-set stores null (236): A has cleared B's marker.
  4. A's loop reads empty again (244, 254), installs its own future (298), submits (327) and returns (354).

  Run 4 is the same up to B's submission call; A then goes through to its own submission (305) before the recorder
  has accepted B's, which gives `jobs=[A,B]`.
- **The parent's search stopped at its registered limit** ("3000 runs made and a further order still asked for"),
  so the explorer repeated no schedule itself. The step ran each of the two schedules twice more with the
  explorer's controller: the same choices, instructions and observation each time (`witness-replays.json`,
  SHA-256 `3ba787ebac08e9644dad174bddeed8cf3a0500986643c2446f772f9479475c71`).
- **Installer check** (decides no row): in all 22 landed and all 3,000 parent runs the actors with a transition in
  the original `triggerEvictionToMakeSpace` are the submitters the recorder reports, in the order they left its
  lock.
- **T2.13, the public insert, is open on both sides, as registered.** First stop, `harness`, the explorer's own
  word: "run N did not repeat the instructions of the run it continues: the scenario is not deterministic under a
  schedule". The first run completed on each side (3,402 transitions on the landing, 3,424 on the parent, two
  clock reads, `size=101 jobs=[A]`). The first schedule run again took the same instructions for 3,056
  transitions on the landing and 1,217 on the parent, and then another branch of
  `java.util.concurrent.ConcurrentSkipListMap.doPut` (bytecode index 540 against 381 on the landing, right after
  `ThreadLocalRandom.nextSecondarySeed`; index 100 against 167 on the parent). The skip list draws its index levels from a
  per-thread seed that differs from JVM to JVM. Receipts: `schedule-cover/T2.13/SIDE/check.json`.
- **One parent run of T2.13 ended `size=101 jobs=[B,A]`**: two public inserts, two accepted jobs. It is the run the
  step made to find the difference, a single run with no repetition, and counts as no witness.
- **The eighteen caller observations** matched their predictions, measured anew in this job. T2.1 on the parent:
  `owners=[A,B]|same=false|jobs=[A,B]`; on the landing `owners=[A,A]|same=true|jobs=[A]`.
- **T2.10** is an open row on both sides (`induction-open.json`).

## The parent's search, and why there is a second job

The brief asks for the explorer to find the parent's duplicate and run the same schedule twice, and a search that
stops short leaves the parent's full set of outcomes open. Read from job 1's 3,000 run records (a reading of
evidence already collected, with `given`, `steps` and the terminal of each run):

- By the number of instructions each actor executes there are six kinds of run: one actor takes the loop twice
  after a failed compare-and-set (1,008 runs each way), one takes it twice after reading the other's future inside
  `updateAndGet` (601 and 378), or one finds the marker set and returns it (4 and 1). Runs of a kind come in blocks
  of 126.
- The positions at which the search switched actors earliest were 22, 43 and 33 before its run 1,515, which
  switched at 12, and 33, 43 and 23 after it: the opposite order.

A search that treats the two actors alike would therefore end between about 3,030 runs (the block in progress
complete) and 3,300 (the unequal kinds made equal). Revision 2 registers that as a prediction with a limit of
6,000 runs, after job 1's evidence and labelled so. If the search is still unfinished there, the row is reported
as it comes. The round's own budget of 20,000 runs would be about nine and a half hours at 1.7 s a run.

## Kinds of evidence, kept apart

- **Finite original JVM:** the eighteen caller observations. T2.1 and T2.2 stage the parent's two-job schedule by
  hand, through the debugger interface.
- **Replay on original Java:** the explorer's second run of each landed and control observation, and the step's two
  further runs of each parent witness.
- **Exhaustive coverage under sequential consistency, original bytecode:** T2.9 on the landing and T2.12 on both.
  T2.9 on the parent is a counterexample from an incomplete search. T2.13 has none.
- **Model witness:** none; no model is built.
- **Java memory model:** none. The marker is an `AtomicReference` and the size an `AtomicLong`; no tool checked
  what follows from that.
- **Induction:** none. T2.10 is open, and the cover removes neither its history bound nor its actor bound.

## Open claims, with the first stop of each

- **T2.9, parent, completeness** (the verdict is not open): the registered run limit, at run 3,000. Next: job 2.
- **T2.10** (both sides): no route in this assessment produces a certificate. The first review's stop stands (the
  frozen routes refused the conditional update, index 47 on the parent and 54 on the landing). Bounds as
  registered: one epoch, two callers. Controls T2.4 and T2.6 observed as registered.
- **T2.13** (both sides): the explorer's stop above, at `ConcurrentSkipListMap.doPut`. Bounds as registered: two
  actors, one public insert each. Control T2.5 observed as registered. It is a limit of the shared explorer, which
  requires a schedule to determine the instructions; a fixed seed would cover one draw of levels and not the draws.
  No patch is proposed: I have no change to the explorer that I could check.

## Remaining defects and maintainer questions, as observed

Each was observed again on both revisions in job 1, with the string registered for it.

- **T2.7** (candidate `RC-153b6e4e8d`): no coalescing across the periodic pass.
  `sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]`.
- **T2.8** (candidate `RC-ad7f9728d7`): below a raised threshold the trigger returns empty while A's job is pending.
  `secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true`.
- **T2.11**: an insert that meets a completed, not yet cleared marker gets no eviction cycle.
  `windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]`.
- **Questions in the plan,** unchanged: whether the return documentation promises the in-progress handle after a
  configuration change raises the threshold (T2.8), and whether an insert in the completion window is meant to get
  no cycle of its own (T2.11).
