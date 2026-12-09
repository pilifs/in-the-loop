# Pulsar #25988, reassessment `schedule-cover-1`: notes

Round 2 of the concurrency transfer study for T2: what the schedule explorer, as landed, establishes on "two
triggers share one eviction". The first review of this pair is sealed in the folder two levels up
([review](../../review.md), [first attempt](../../first-attempt.json), [its notes](../../evidence-notes.md)) and is
read here, never written. [Round 2](../../../../../../../experiments/concurrency-transfer-10/round-2.md) ·
[card](../../../../../../../experiments/concurrency-transfer-10/cards/t2-pulsar-25988.md) ·
[brief](pr-pulsar-25988-5c13e2602dd2-brief.md) · [plan](plan.json) · [registration](schedule-cover.json)

## Where this case stands

**Reported (leg 3, 2026-12-09). Nothing is owed: no job is pending and none is asked for.**

- **The [review](review.md) reports job 2**, `20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60`, which ran the same step under plan
  revision 2 and passed in 1h54m at a 3.3 GiB peak. The parent's search of T2.9 is complete in it. What it measured
  is under *What was observed*.
- **Job 1**, `20261208-180907-pr-pulsar-25988-5c13-review-476ff335`, ran under plan revision 1 and passed. The review lists it as an
  attempt under that revision, and its own report is kept as [`review-under-revision-1.md`](review-under-revision-1.md)
  and `.json`.
- **Plan revision 2** (2026-12-08 22:55:33Z) raised the registered limit of T2.9's exploration on the parent
  archives from 3,000 to 6,000 runs and registered what job 2's search was predicted to show. It was made after
  job 1's evidence for T2.9, and the record and the review label it so. No prediction, scenario, digest or allowed
  observation changed. Five of its six predictions held and one did not (*The parent's search*).
- **[`repaired-attempt.json`](repaired-attempt.json)** is the round's record for both jobs: a repaired core transfer
  by the round's three conditions. Scoring is the parent's.
- **Used:** two jobs of at most three, three legs of at most three, no harness correction.

## What each claim is checked by

| Claims | Method | Where |
|---|---|---|
| T2.1 to T2.8, T2.11 | The first review's nine caller histories, unchanged, one JVM a side | `public/caller/` (byte-for-byte copies; digests equal the sealed files') |
| T2.9 | Schedule explorer, scenario `OneEvictionForTwoTriggers`: two triggers at 99 bytes | parent `refuted` (limit 3,000 runs in job 1, 6,000 in job 2), landing `established`; both as predicted and complete |
| T2.12 (new, Control) | Schedule explorer, `NoEvictionBelowThreshold`: two triggers at 97 bytes | `established` on both |
| T2.13 (new, Formal obligation) | Schedule explorer, `OneEvictionForTwoInserts`: two public one-byte inserts at 99 bytes | parent `refuted`, landing `established`; expected to stay open, and open |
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

## What was done, in order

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
8. Leg 3: read job 2's receipt and records, published its review, held the parent's row against revision 2's
   predictions, read both jobs' run records side by side (`readings/job-2-run-records.txt`) and wrote
   `repaired-attempt.json` for both jobs.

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
  Leg 3 asked again with job 2's records: the parent's complete search has four outcomes and the landing's two, all
  of them the registered ones, and the three registered defects came out as before. No further claim is added.

## Reused, and from where

- The caller, its nine histories and the runtime manifest: `../../public/` of the sealed first review, unchanged.
- The job step's frame (`Controller`, `replay_outside`, `one_row`, `review`): my step of the Commons Pool
  reassessment, `verification/projects/apache/commons-pool/452/…/assessments/schedule-cover-1/public/adapter/review_idle_place_schedules.py`
  at `tkqkktynttyt`, without its first-level diagnostic. No scenario code is shared with another case.

## Open beside the claims

- **The review's sentence for the parent's counterexample is now true as written.** It says the explorer "found it
  and ran it a second time". In job 1 the search stopped short, the explorer repeated nothing and the step made
  the two runs itself. In job 2 the search is complete and the explorer repeated the schedule itself. The
  shared-code change for a stopped search is the Commons Pool case's proposal `60d0625fd3b1`; none is added here.
- **The row of T2.13 on the landing says "wrote no receipt", and in job 2 that is wrong.** The explorer wrote a
  receipt that carries its own refusal, and the shared checker then refused those records. The step words every
  failed exploration alike. The row is a kept record and is not changed; what happened is under *What was observed*.
- **Whether the public insert can be covered at all** by this route: not as the explorer is (T2.13).
- **The review's headline** quotes T2.10's open row after "Primary intent". The text is the job's own row.

## What was observed

Both jobs ran the same step on the same registered scenarios. Job 2 had the higher limit for the parent's search
and is the one the review reports. Records: `runs/JOB/`, summary in `schedule-cover-summary.json`.

| | Job 1, `…-476ff335` | Job 2, `…-f2b94b60` |
|---|---|---|
| Source, plan revision | `da63b8185736`, revision 1 | `e3d4a5676eb6`, revision 2 |
| Ran (UTC) | 2026-12-08 20:27:32 to 21:57:51 | 2026-12-08 22:57:35 to 2026-12-09 00:52:28 |
| Elapsed, CPU, peak memory | 1h30m, 9,505 s, 3.6 GiB | 1h54m, 12,023 s, 3.3 GiB |
| Schedule part, and the parent's T2.9 in it | 5,219 s, 5,116 s | 6,694 s, 6,565 s |
| Rows as registered | 24 of 26; T2.13's two open, as expected | the same |

Job 2, row by row:

| Claim, side | Predicted | Verdict | Complete | Runs | Transitions | Instructions | Observations (runs) |
|---|---|---|---|---|---|---|---|
| T2.9, landing | established | established | yes | 22 | 3,798 | 9,054 | `handles=same jobs=[A]` (12), `handles=same jobs=[B]` (10) |
| T2.9, parent | refuted | refuted | yes | 3,785 | 1,292,615 | 3,237,840 | `handles=distinct jobs=[B,A]` (1,872), `handles=distinct jobs=[A,B]` (1,908), `handles=same jobs=[A]` (4), `handles=same jobs=[B]` (1) |
| T2.12, landing | established | established | yes | 1 | 32 | 52 | `A=empty B=empty handles=none jobs=[]` |
| T2.12, parent | established | established | yes | 1 | 32 | 52 | the same |
| T2.13, landing | established | open | no | stopped at run 2 | | | two runs `size=101 jobs=[A]` |
| T2.13, parent | refuted | open | no | stopped at run 2 | | | first run `size=101 jobs=[A]` |

Job 1 differs in one row: T2.9 on the parent was refuted and not complete, stopped at its limit of 3,000 runs
(1,025,298 transitions, 2,568,434 instructions; the four observations in 1,483, 1,512, 4 and 1 runs). Its landing
and control rows have the same counts as job 2's.

In every run of T2.9 and T2.12 both actors returned, both handles of T2.9 were pending and no work had started.
Nothing ran whole (`ranWhole` is empty) and no clock was read.

- **Landing, T2.9.** The independent checker accepts the records as complete: 88 races, each with its other order
  run. The explorer ran the first schedule of each observation a second time itself. Longest run 181 transitions.
- **Parent, T2.9: complete and refuted.** The independent checker accepts the records as complete: 39,915 races,
  each with its other order run. Under the registered domain the parent has four outcomes and no other: one shared
  future with A's job or with B's (first at runs 0 and 1,515), and two distinct pending futures with two accepted
  jobs in either order (first at runs 1 and 4). Longest run 359 transitions.
- **The witness is the explorer's own, and the explorer ran it twice.** Its search reached the two-job outcome at
  run 1 (`jobs=[B,A]`) and run 4 (`jobs=[A,B]`), 358 transitions each, and after the complete search it ran the
  first schedule of each of the four observations again, each with the same result (`replays` in
  `schedule-cover/T2.9/parent/receipt.json`). The step's two further runs of each witness agree
  (`witness-replays.json`, SHA-256 `3023b40d663c72a6d7224375883921886e28711a2541f15dd16a9e5791b4b0bb`). The two
  schedules have the digests they had in job 1.
- **Run 1 by position**, from `schedule-cover/T2.9/parent/witness.txt` of job 2 (214 lines, SHA-256
  `446330ac18e6ffea7504b4789e1ba7622239a06ecbdc62ab76a23b17ef1bb9d2`, the transitions of both witness runs inside
  `org.apache.bookkeeper.mledger` and `AtomicReference`; job 1's listing differs in eight lines, by the address in
  a hidden class's name alone):
  1. A reads the empty marker (11), enters `updateAndGet`, reads it again (21) and makes its future. The search
     gives B the turn at position 65, where A's compare-and-set would have run.
  2. B reads empty twice (76, 86), installs its future (compare-and-set at 130, `updateAndGet` returns at 135),
     submits (159) and returns (186).
  3. A's compare-and-set runs now and fails (190). `updateAndGet` reads B's future (196), the update function maps
     it to null, and the next compare-and-set stores null (236): A has cleared B's marker.
  4. A's loop reads empty again (244, 254), installs its own future (298), submits (327) and returns (354).

  Run 4 is the same up to B's submission call; A then goes through to its own submission (305) before the recorder
  has accepted B's, which gives `jobs=[A,B]`.
- **The two jobs made the same search.** Job 2's runs 0 to 2,999 are job 1's 3,000 runs: the same choices, the same
  number of instructions an actor and the same observation, run for run, in another JVM of another job
  ([`readings/job-2-run-records.txt`](readings/job-2-run-records.txt), 71 lines, SHA-256
  `ab728fc23788460cacb1473de56cbc9697641200a7a5bfc62e9ea9203189fdd0`: what a script of mine read from both jobs'
  run records).
- **Installer check** (decides no row): in all 22 landed and all 3,785 parent runs the actors with a transition in
  the original `triggerEvictionToMakeSpace` are the submitters the recorder reports, in the order they left its
  lock.
- **T2.13, the public insert, is open on both sides in both jobs, as registered.** The cause is the same each time:
  two runs of one schedule take different branches of `java.util.concurrent.ConcurrentSkipListMap.doPut`. The
  skip list draws its index levels from a per-thread seed that differs from JVM to JVM, in `setup()`'s insert and
  in each actor's. In three of the four stops the branch is the one directly after
  `ThreadLocalRandom.nextSecondarySeed` returns. How it showed:

  | Job, side | The explorer's word | Runs before the stop | Same instructions for | Then `doPut` at index |
  |---|---|---|---|---|
  | 1, landing | "run 2 did not repeat the instructions of the run it continues" | first run complete, 3,402 transitions | 3,056 transitions | 540 against 381 |
  | 1, parent | the same, at run 1 | first run complete, 3,424 | 1,217 | 100 against 167 |
  | 2, landing | refused, `harness`, run 2 at schedule position 3,363: "actor 1 is not enabled there: the run is not the one the schedule was taken from" | two complete, 3,402 and 3,513 | 3,017 (runs 1 and 2) | 381 against 540 |
  | 2, parent | "run 2 did not repeat the instructions of the run it continues" | two complete, 3,418 and 3,529 | 1,308 | 540 against 381 |

  Every run the explorer completed read the clock twice and ended `size=101 jobs=[A]`. On the landing in job 2 the
  shared checker refused the stopped records ("run 2 did not follow the schedule it was given"), so the step's
  own diagnostic did not run there; the 3,017 is read from the three run records afterwards (the reading above).
  Receipts: `schedule-cover/T2.13/SIDE/check.json`, and on the landing in job 2 `receipt.json` beside it.
- **One parent run of T2.13 ended `size=101 jobs=[B,A]`** in each job: two public inserts, two accepted jobs. It is
  the run the step made to find the difference, a single run with no repetition, and counts as no witness.
- **The eighteen caller observations** matched their predictions in both jobs, each measured anew. T2.1 on the
  parent: `owners=[A,B]|same=false|jobs=[A,B]`; on the landing `owners=[A,A]|same=true|jobs=[A]`.
- **T2.10** is an open row on both sides (`induction-open.json`).

## The parent's search: two jobs, and revision 2's predictions

The brief asks for the explorer to find the parent's duplicate and run the same schedule twice, and a search that
stops short leaves the parent's full set of outcomes open. Job 1 stopped at 3,000 runs. Revision 2 registered six
predictions for job 2's search, after job 1's evidence and labelled so. Held against job 2:

| Predicted by revision 2 | Observed in job 2 | |
|---|---|---|
| The search completes within 6,000 runs | complete in 3,785 | as predicted |
| Expected between about 3,030 and 3,300 runs | 3,785 | **not as predicted** |
| Refuted | refuted | as predicted |
| Exactly the four observations job 1 saw, both actors returned in every run | those four, 3,785 of 3,785 returned | as predicted |
| The explorer itself repeats the first schedule of each observation | four repeated schedules for four observations | as predicted |
| The installer check differs in no run | 0 of 3,785 | as predicted |

**Why the size was wrong.** I read job 1's records as a search that treats the two actors alike and would make
its unequal kinds of run equal. It does not. By the number of instructions each actor executes, the complete
search has:

- 1,260 runs each way in which one actor takes the loop twice after a failed compare-and-set (equal, as in job 1);
- 756 against 504 in which one actor takes it twice after reading the other's future inside `updateAndGet`
  (unequal, as in job 1's 601 against 378);
- 4 against 1 in which one actor finds the marker set and returns it (unchanged).

Every run lets A move first. By where B first moves, the runs are 2,270 (before A's first read of the marker,
position 11), 1,135 (before A's read inside `updateAndGet`, 21), 379 (before A's compare-and-set, 65) and 1 (after
A returned, 125). Job 1 had stopped 1,485 runs into the largest of these. The explorer runs one schedule for each
order of the transitions that depend on each other, and nothing in that makes the two actors' kinds equal in
number. The prediction assumed it would.

At 1.73 s a run the complete search took 1h49m. The reading is in `readings/job-2-run-records.txt`.

## Kinds of evidence, kept apart

- **Finite original JVM:** the eighteen caller observations, in each job. T2.1 and T2.2 stage the parent's two-job
  schedule by hand, through the debugger interface.
- **Replay on original Java:** the explorer's second run of each observation's first schedule (two on the landing,
  one in each control, four on the parent), and the step's two further runs of each parent witness. Job 2's first
  3,000 parent runs repeat job 1's.
- **Exhaustive coverage under sequential consistency, original bytecode:** T2.9 on the landing (established), T2.12
  on both (established) and, since job 2, T2.9 on the parent (refuted, with its four outcomes). T2.13 has none.
- **Model witness:** none; no model is built.
- **Java memory model:** none. The marker is an `AtomicReference` and the size an `AtomicLong`; no tool checked
  what follows from that.
- **Induction:** none. T2.10 is open, and the cover removes neither its history bound nor its actor bound.

## Open claims, with the first stop of each

T2.9 is open on neither side since job 2. Two claims are open, each on both sides.

- **T2.10, Induction** (both sides). Obligation as registered: across successive epochs with the same two callers,
  only the installer submits, its marker stays until the owner's cleanup, and a caller returns the handle it
  selected. Bounds as registered: one epoch, two callers; the cover removes neither. Independent controls T2.4 and
  T2.6, observed as registered in both jobs. First stop: no route in this assessment produces a certificate, and
  the first review's stop stands (the frozen routes refused the conditional update, bytecode index 47 on the parent
  and 54 on the landing). What would move it: a checked route that takes the worker's cleanup and a trigger as
  actors over more than one epoch.
- **T2.13, Formal obligation** (both sides). Obligation as registered: T2.9's property through the public
  `EntryCache.insert` alone. Bounds as registered: two actors, one public insert each, the one initial state.
  Independent control T2.5, observed as registered. First stop, `harness`, the explorer's own: two runs of one
  schedule execute different instructions from `ConcurrentSkipListMap.doPut` on, in both jobs on both sides (table
  above). What would move it: an explorer that treats the skip list's draw of a level as
  a choice of its own, or holds it fixed and says so. A fixed seed in the scenario would cover one draw of levels
  and not the draws. No patch is proposed: I have no change to the explorer that I could check.

## Remaining defects and maintainer questions, as observed

Each was observed again on both revisions in both jobs, with the string registered for it. The code gave no
reason to predict a further one (*Predictions considered and not registered*).

- **T2.7** (candidate `RC-153b6e4e8d`): no coalescing across the periodic pass.
  `inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]`.
- **T2.8** (candidate `RC-ad7f9728d7`): below a raised threshold the trigger returns empty while A's job is pending.
  `secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true`.
- **T2.11** (candidate `RC-c91e199513`): an insert that meets a completed, not yet cleared marker gets no eviction
  cycle. `sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]`.
- **Questions in the plan,** unchanged: whether the return documentation promises the in-progress handle after a
  configuration change raises the threshold (T2.8), and whether an insert in the completion window is meant to get
  no cycle of its own (T2.11).

