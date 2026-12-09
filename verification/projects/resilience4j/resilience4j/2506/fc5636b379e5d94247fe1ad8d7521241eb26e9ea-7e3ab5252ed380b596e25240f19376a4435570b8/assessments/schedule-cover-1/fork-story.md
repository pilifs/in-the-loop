## What I set out to do, the approach I took, and what worked

X4 in round 2: what the schedule explorer establishes on "one permit is owned exactly once, whichever of a
cancellation, a release and an expiry wins" of Resilience4j #2506. Job 1 measured everything as registered (three
open rows at their run limits, the lost permit found on the diagnostic class) and could not be published; job 2, the
one corrected attempt, is queued. Where things stand and what comes next: `evidence-notes.md`.

- One job, one step: the first review's seventeen caller histories unchanged, then one exploration a claim.
- Probed each scenario on the setup's cached archives first, read why the search grows from the run records, and
  registered the measurement I expect (three open rows at run limits) beside the property's prediction.
- Rehearsed the step in a scratch copy with tiny limits and gave its rows to the publisher's `qualify`.
- Wrote the missing piece as a tested proposal and registered diagnostics that are no rows.

## Major snags

- **The scheduler's worker is a thread that is no actor.** The first asynchronous request starts it. Solved in the
  scenario, as the card allows: a JDK scheduler whose thread factory makes no thread goes into the bulkhead's
  scheduler field, and the real timeout tasks are queued on it. The unshaped state is a registered diagnostic.
  30 minutes. Leg 1, search `logicalClock`.
- **No search ends.** The controller reports a field of a hidden class (a lambda's) without its object, and the
  explorer reorders it against every compare-and-set of the other actor: 85 dependent pairs in one run, 82 for that
  reason. Not solvable in a scenario: rows at registered run limits, and `proposals/0baea7981eae…`. 90 minutes.
  Leg 1, search `Why no search ends` in the notes.
- **A probe stopped with "did not repeat the instructions".** A timeout task that ends normally makes the JDK
  resolve a VarHandle mode on first use, by code of varying length. Solved: a spare task run to its end in
  `setup()`. 15 minutes. Leg 1, search `differ.py` and `Idle`.
- **The publisher refused job 1: "successful attempts disagree on ('X4.7', 'fix')".** My step wrote
  `rows += f(execution)` where `f` replaces `execution["rows"]`, so the old list was added to and X4.7's finite row
  stayed beside its replacement. Solved with one statement, plan revision 2 (which makes job 1 an attempt under
  revision 1, so its kept rows are not read) and a second job. Cost: a job of an hour and the round's one
  correction. Leg 1, search `rehearse_publish.py`.
- **`explore_case` digests every class-path entry as a file**, so the diagnostic class goes in as an archive the
  step packs. 5 minutes. Leg 1, search `IsADirectoryError`.

## What to reuse

- `public/scenario/OnePermitOwnedOnceByCancelReleaseAndExpiry.java`: `logicalClock()`, a named recorder class over a
  compare-and-set chain, an order question observed by one volatile store and one read.
- `public/adapter/review_one_permit_schedules.py`: `dependence` (dependent pairs a run, and how many only through a
  field with no object), `subjects` (a diagnostic class compiled and packed), `directed`, `together` (explorations
  side by side, records checked one at a time).
- `~/.cache/in-the-loop/x4-resilience4j-2506-sc1/tools/`: `probe.py`, `differ.py` (where two runs of one schedule
  first differ), `adapter_check.py`, `register.py`, `queue.py`, `propose.py`, and `rehearse_publish.py` (the
  publisher's whole publication on a job's rows, written to scratch).

## What I would tell the next fork, and open questions

- Count a run's dependent pairs before you size a limit, and replay the explorer's `search` over the first run's
  sequences to see when the order you care about is first taken.
- A product lambda on an actor's path costs the search dearly until hidden-class fields carry their object.
- Warm every JDK path an interleaving can reach, not only the whole-call orders.
- Rehearse the publisher on the execution your step writes, every row kind in it, before the first job. A
  rehearsal of the schedule rows alone missed a fault two lines away.
- Open: whether the proposal's controller ends X4.6's search; whether a job may carry such a diagnostic.
