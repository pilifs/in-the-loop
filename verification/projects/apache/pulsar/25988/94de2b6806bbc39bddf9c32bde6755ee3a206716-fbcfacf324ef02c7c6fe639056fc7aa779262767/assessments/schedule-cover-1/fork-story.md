## What I set out to do, the approach I took, and what worked

T2 in round 2: what the schedule explorer establishes on "two triggers share one eviction" of Pulsar #25988. Leg 1
registered three scenarios and queued one job. Leg 2 published that job's review and queued a second job for the
parent's unfinished search. Leg 3 published the second job: the landing covered, the parent's search complete and
refuted, the public insert open. Numbers and first stops: `evidence-notes.md`.

- One step a job: the first review's nine caller histories unchanged, then one exploration a claim and side, each
  scenario one file (the caller's fixture, a recorder that starts nothing, the two calls).
- Probing each scenario on the setup's cached archives before registering paid off three times (below).

## Major snags

- **The explored JVM may hold no thread but the actors, and Pulsar's class path starts two.** Solved in `setup()`:
  shut the scheduler and Log4j down, then join every thread outside the JVM's own groups. 15 minutes. Leg 1,
  search `Log4j2-TF-1-Scheduled-1`.
- **The parent's search hit the 3,000 runs I registered as job 1's time bound**, with the witness found at run 1,
  so the explorer repeated no schedule itself. The limit came from a 140-run probe. Solved by plan revision 2
  (after evidence, labelled) and a second job at 6,000, which finished in 3,785; my own forecast of 3,030 to 3,300
  was wrong, at no cost because the limit had room. Cost: a job of 1h54m and a leg. Leg 2, change `lozuuouutqxz`,
  search `parentSearch`; leg 3, search `not as predicted`.
- **A public insert cannot be explored:** `ConcurrentSkipListMap.doPut` draws index levels at random, so two runs
  of one schedule differ and the explorer stops. Not solvable in a scenario; registered as T2.13 and open on both
  sides in both jobs. 20 minutes. Leg 1, search `did not repeat the instructions`.
- **The step words every failed exploration "wrote no receipt".** In job 2 the landing's T2.13 stopped with the
  explorer's refusal inside a receipt, and the checker refused the records. Not solved: the row is a kept record;
  the notes say what happened. 15 minutes. Leg 3, search `did not follow the schedule`.
- **The plan's asset named the sealed first review's folder.** Revision 1 moves it to the assessment's `public/`,
  as byte-for-byte copies. 10 minutes. Leg 1, search `r1-public.sha`.

## What to reuse

- `public/scenario/OneEvictionForTwoTriggers.java`: `settle()` (no thread left alive) and the lock-free readback.
- `public/adapter/review_one_eviction_schedules.py`: `installer_check` (who entered a method, from the run
  records) and `not_repeated` (the first instruction at which two runs of one schedule differ).
- `readings/job-2-run-records.txt`: what to read from run records (`given`, `steps`, the first move of an actor).
- `~/.cache/in-the-loop/t2-pulsar-25988-sc1/tools/`: `probe.py`, `register.py`, `queue.py`, `repaired_attempt.py`,
  `read_job2.py`, and `adapter_check_complete_refuted.py`, which rehearses a path the job has not taken.

## What I would tell the next fork, and open questions

- Run the scenario once on cached archives before anything else: the first refusal names what `setup()` must end.
- Count `monitorexit`, not `monitorenter`, when reading lock order from run records.
- Don't size a run limit from the first hundred runs or forecast a search's end from its kinds of run: register
  the limit with room. A revision after evidence is allowed, and the record and the review label it.
- When an exploration stops, take the row's words from the explorer's receipt if there is one.
- Open: how the explorer could treat the skip list's random level as a choice (T2.13), and which checked route
  could carry the ownership invariant across eviction epochs (T2.10).
