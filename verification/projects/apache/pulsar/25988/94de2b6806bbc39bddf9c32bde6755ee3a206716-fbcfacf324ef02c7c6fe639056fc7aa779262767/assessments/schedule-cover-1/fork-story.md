## What I set out to do, the approach I took, and what worked

T2 in round 2: what the schedule explorer establishes on "two triggers share one eviction" of Pulsar #25988. Leg 1
registered three scenarios and queued one job; nothing is measured yet. Where things stand: `evidence-notes.md`.

- One job, one step: the first review's nine caller histories unchanged, then one exploration a claim and side.
- The scenario is one file a claim: the caller's fixture, a recorder that starts nothing, and the two calls.
- Probing each scenario on the setup's cached archives before registering paid off three times (below).

## Major snags

- **The explored JVM may hold no thread but the actors, and Pulsar's class path starts two.** The ordered
  scheduler, and a Log4j scheduler thread from the class path's configuration. Solved in `setup()`: shut both down,
  then join every thread outside the JVM's own groups and name one that stays. 15 minutes. Leg 1, search
  `Log4j2-TF-1-Scheduled-1`.
- **The parent's search is far larger than the landing's** (22 runs against more than 140 in a capped probe); why
  was not established. Not solved, bounded: a registered parent run limit of 3,000. 20 minutes. Leg 1, search
  `divergence from the previous run`.
- **A public insert cannot be explored:** `ConcurrentSkipListMap.doPut` draws index levels at random, so two runs
  of one schedule differ and the explorer stops. Not solvable in a scenario; registered as T2.13 so the job records
  the stop. 20 minutes. Leg 1, search `did not repeat the instructions`.
- **The plan's asset named the sealed first review's folder.** Revision 1 moves it to the assessment's own
  `public/`, with byte-for-byte copies. 10 minutes. Leg 1, search `r1-public.sha`.

## What to reuse

- `public/scenario/OneEvictionForTwoTriggers.java`: `settle()` (no thread left alive) and the lock-free readback.
- `public/adapter/review_one_eviction_schedules.py`: `installer_check` (who entered a method, from the run
  records) and `not_repeated` (the first instruction at which two runs of one schedule differ).
- `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/`: `probe.py`, `adapter_check.py`, `register.py`, `queue.py`.

## What I would tell the next fork, and open questions

- Run the scenario once on cached archives before anything else: the first refusal names what `setup()` must end.
- Count `monitorexit`, not `monitorenter`, when reading lock order from run records.
- `handoff.json` here is over jj's 1 MiB limit for new files: `sync.py commit` takes it, a plain `jj st` warns.
- Open: whether the step's two controller runs count as "run twice" when the parent search stops at its limit.
