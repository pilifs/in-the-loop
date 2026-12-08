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
- **Job 2**, `20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60` (same batch,
  `pr-pulsar-25988-5c13e2602dd2-proof`), is queued with this commit: the same step on plan revision 2. It is job 2
  of at most 3, and the leg that reads it is the third and last.

**Next action on resuming** (reopen this file, `plan.json` and the job's receipt first; change nothing under
`public/` before the result is collected):

1. `python3 jobs/pipeline.py view --batch pr-pulsar-25988-5c13e2602dd2-proof` and read job 2's state.
2. `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/pulsar/pull/25988 --revision fbcfacf324ef02c7c6fe639056fc7aa779262767 --assessment schedule-cover-1`.
3. Hold the parent's row against the predictions of revision 2 (`scheduleCoverage.parentSearch` in `plan.json`):
   complete or not, the number of runs, the observations, `replayedByTheExplorationItself` in
   `runs/JOB/schedule-cover/T2.9/parent/witness-replays.json`, the installer check.
4. Bring `repaired-attempt.json`, *What was observed* and `fork-story.md` up to the second job, run the tests of
   what changed and commit.
5. If job 2 failed or stopped for a `harness` or `setup` cause: the review of job 1 stands as published. Record the
   diagnosis; no leg is left to read a third job, so a correction is a blocker for the parent to judge.

## What each claim is checked by

| Claims | Method | Where |
|---|---|---|
| T2.1 to T2.8, T2.11 | The first review's nine caller histories, unchanged, one JVM a side | `public/caller/` (byte-for-byte copies; digests equal the sealed files') |
| T2.9 | Schedule explorer, scenario `OneEvictionForTwoTriggers`: two triggers at 99 bytes | parent `refuted`, landing `established` |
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

## Predictions considered and not registered

- **A trigger against the owner's cleanup** (the accepted job run as an actor, the windows of T2.6 and T2.11) as a
  schedule question. Not registered: the terminal string cannot tell T2.11's window from T2.6's without the run
  record, and the two caller histories hold those windows already. It is the natural next schedule claim.
- **The size of the parent's search.** Not predicted beyond "more than 140 runs".

## Reused, and from where

- The caller, its nine histories and the runtime manifest: `../../public/` of the sealed first review, unchanged.
- The job step's frame (`Controller`, `replay_outside`, `one_row`, `review`): my step of the Commons Pool
  reassessment, `verification/projects/apache/commons-pool/452/…/assessments/schedule-cover-1/public/adapter/review_idle_place_schedules.py`
  at `tkqkktynttyt`, without its first-level diagnostic. No scenario code is shared with another case.

## Open beside the claims

- **A counterexample from a search that stopped short** is reported by the review as run a second time, though the
  explorer repeats a schedule only after a complete search. The step makes the two runs itself
  (`witness-replays.json`). The shared-code change is the Commons Pool case's proposal `60d0625fd3b1`; none is
  added here.
- **Whether the public insert can be covered at all** by this route: see T2.13 after the job.

## What was observed

Nothing yet: the job is queued.
