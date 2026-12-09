## What I set out to do, the approach I took, and what worked

X4 in round 2: what the schedule explorer establishes on "one permit is owned exactly once, whichever of a
cancellation, a release and an expiry wins" of Resilience4j #2506. Result: no stretch result. X4.6 is open at 600
runs with both allowed observations; the same explorer does find the control's lost permit. One leg, two jobs.
Numbers: `evidence-notes.md` and `repaired-attempt.json`.

- One step: the first review's caller histories unchanged, one exploration a claim, three diagnostics that are no
  rows.
- Probed each scenario on the setup's cached archives first, read from the run records why the search grows, and
  registered the measurement I expected beside the property's prediction. It came out as registered, to the run.
- Wrote the missing piece as a tested proposal and measured it in the job as a labelled diagnostic.

## Major snags

Log: session `ad0032ad`, in the snapshots of commits `rymvzkoq` (job 1 queued) and `sylyllmw` (job 2 queued).

- **The scheduler's worker is a thread that is no actor.** Solved in the scenario, as the card allows: a JDK
  scheduler whose thread factory makes no thread goes into the bulkhead's scheduler field, and the real timeout
  tasks queue on it. 30 minutes. `rymvzkoq`, search `logicalClock`.
- **No search ends.** The controller reports a field of a hidden class (a lambda's) without its object, so the
  explorer reorders it against every compare-and-set of the other actor. Not solved: rows at registered limits, and
  `proposals/0baea7981eae…`, which alone does not end the search either. 90 minutes. `rymvzkoq`, search
  `Why no search ends`.
- **The publisher refused job 1: "successful attempts disagree on ('X4.7', 'fix')".** My step wrote
  `rows += f(execution)` where `f` replaces `execution["rows"]`, so a finite row stayed beside its replacement.
  Solved with one statement, plan revision 2 (job 1 becomes an attempt under revision 1) and a second job. Cost: an
  hour's job and the round's one correction. `sylyllmw`, search `rehearse_publish.py`.
- **A probe stopped with "did not repeat the instructions".** A timeout task that ends normally makes the JDK
  resolve a VarHandle mode on first use. Solved: a spare task run to its end in `setup()`. 15 minutes. `rymvzkoq`,
  search `Idle`.

## What to reuse

- `public/scenario/OnePermitOwnedOnceByCancelReleaseAndExpiry.java`: `logicalClock()`, a named recorder class over a
  compare-and-set chain, an order question observed by one volatile store and one read.
- `public/adapter/review_one_permit_schedules.py`: `dependence` (dependent pairs a run, and how many only through a
  field with no object), `subjects` (a diagnostic class compiled and packed), `directed`, `together`.
- `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tools/`: `probe.py`, `differ.py` (where two runs of one schedule
  first differ), `rehearse_publish.py` (the publisher's whole publication on a job's rows, written to scratch),
  `compare_jobs.py`, `repaired_attempt.py`.

## What I would tell the next fork, and open questions

- Rehearse the publisher on the execution your step writes, every row kind in it, before the first job.
- Count a run's dependent pairs before you size a limit. A product lambda on an actor's path costs the search dearly.
- Warm every JDK path an interleaving can reach, not only the whole-call orders.
- Open: whether X4.6's search ends at all (800 runs with the proposal's controller did not); whether logical time
  through a private scheduler field is shaping the card allows; whether a job may carry such a diagnostic.
