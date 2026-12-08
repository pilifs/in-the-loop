## What I set out to do, the approach I took, and what worked

T2 in round 2: what the schedule explorer establishes on "two triggers share one eviction" of Pulsar #25988. Leg 1
registered three scenarios and queued one job. Leg 2 published that job's review (the landing covered, the parent
refuted by the explorer's own search) and queued a second job for the parent's unfinished search. Where things
stand and what the next leg does: `evidence-notes.md`.

- One job, one step: the first review's nine caller histories unchanged, then one exploration a claim and side.
- The scenario is one file a claim: the caller's fixture, a recorder that starts nothing, and the two calls.
- Probing each scenario on the setup's cached archives before registering paid off three times (below).
- Reading a stopped search's own records (`given` and `steps` of each run) showed how near its end it was.

## Major snags

- **The explored JVM may hold no thread but the actors, and Pulsar's class path starts two.** Solved in `setup()`:
  shut the scheduler and Log4j down, then join every thread outside the JVM's own groups. 15 minutes. Leg 1,
  search `Log4j2-TF-1-Scheduled-1`.
- **The parent's search hit the 3,000 runs I registered as job 1's time bound**, with the witness found at run 1,
  so the explorer repeated no schedule itself. The limit came from a 140-run probe; the records suggest it was a
  few per cent short. Not solved in job 1: plan revision 2 (after evidence, labelled) and a second job at 6,000.
  85 minutes of job time and a leg. Leg 2, change `lozuuouutqxz`, search `parentSearch`.
- **A public insert cannot be explored:** `ConcurrentSkipListMap.doPut` draws index levels at random, so two runs
  of one schedule differ and the explorer stops. Not solvable in a scenario; registered as T2.13 and open on both
  sides with the first differing instruction. 20 minutes. Leg 1, search `did not repeat the instructions`.
- **The plan's asset named the sealed first review's folder.** Revision 1 moves it to the assessment's own
  `public/`, with byte-for-byte copies. 10 minutes. Leg 1, search `r1-public.sha`.

## What to reuse

- `public/scenario/OneEvictionForTwoTriggers.java`: `settle()` (no thread left alive) and the lock-free readback.
- `public/adapter/review_one_eviction_schedules.py`: `installer_check` (who entered a method, from the run
  records) and `not_repeated` (the first instruction at which two runs of one schedule differ).
- `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/`: `probe.py`, `adapter_check.py`, `register.py`, `queue.py`,
  `repaired_attempt.py`, and `adapter_check_complete_refuted.py`, which rehearses a path the job has not taken
  by removing one allowed observation on the side that completes.

## What I would tell the next fork, and open questions

- Run the scenario once on cached archives before anything else: the first refusal names what `setup()` must end.
- Count `monitorexit`, not `monitorenter`, when reading lock order from run records.
- Don't size a run limit from the first hundred runs. If a search stops at its limit, read its `given` lengths
  before deciding on another job; a revision after evidence is allowed, and the record and the review label it.
- `handoff.json` here is over jj's 1 MiB limit for new files: `sync.py commit` takes it, a plain `jj st` warns.
- Open: whether the step's two controller runs count as "run twice" when a search stops at its limit, and
  whether job 2's search ends where revision 2 predicts.
