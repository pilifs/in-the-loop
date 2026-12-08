## What I set out to do, the approach I took, and what worked

T1 again, on the schedule explorer: does it cover every schedule of two `addObject()` calls on the landed archive
and find the parent's two-object schedule itself. It covers the landing and does not find the parent's schedule.

- One scenario file a claim under `public/scenario/`, pinned by digest in `schedule-cover.json`; the round 1 caller
  reused whole, with two histories added for the passivation failure (T1.18 observed on both pins).
- Registered first, tried each exploration once on the setup's cached archives under the probe's cap, registered
  the parent's run limits from that, then queued one job. The step was rehearsed in a scratch copy with tiny limits
  and its rows given to `project_schedule_cover.qualify`, so `project-publish` went through at once in leg 2.

## Major snags

- **The parent side does not finish.** The explorer steps the idle deque's `ReentrantLock` as it is. In the job
  3,000 runs of `ZeroPlaceAdds` ended under the third of seven requests. Not solved: the parent rows are open at a
  registered run limit. 25 minutes to see and size. Leg 1 (change `tkqkktynttyt`), heading *Probes* in the notes.
- **The parent's two-object schedule is one backtrack request from the first run, and the search takes it after
  five deeper ones.** The job step runs each request of run 0 once as a registered diagnostic that is no row: three
  of sixteen end in two objects. Left as a tested patch (`proposals/0c8b7c12d102…`): the search runs each request
  when it is asked. 70 minutes over both legs. Search `first_level` in the job step, and *What was observed* and
  *The order of the search* in the notes (leg 2).
- **A counterexample from a search that stopped short is reported as run twice** (`"replayed": true` in
  `project_schedule_cover.qualify`), though the explorer replays only after a complete search. Worked around in the
  step, which runs the schedule twice more, and left as a tested patch (`proposals/60d0625fd3b1…`). 40 minutes.
  Leg 1 (change `snwmvwsskwrq`), search `replay_outside`; the sentence is T1.17's parent row in `review.md`.

## What to reuse

- `public/scenario/OnePlaceAdds.java`: a factory that names a creation by the actor's thread (`itl-actor-N`) and
  writes only that actor's fields, so it adds no order between the actors.
- `public/adapter/review_idle_place_schedules.py`: `explore_one` (receipt, the checker's summary, a second reading
  against another allowed set), `replay_outside`, `first_level`, and the three parent explorations side by side.
- Not in the repository, under `~/.cache/in-the-loop/t1-commons-pool-452-sc1/tools/`: `adapter_check.py` (the
  step in a scratch copy with lower limits) and `repaired_attempt.py` (the record from the job's files).

## What I would tell the next fork, and open questions

- Before registering a run limit, run the scenario with `--max-runs` small, read the first run's requests with
  `schedule_explorer.requests`, and group the runs by where their `choices` first leave run 0: that shows how much
  of the search is done, and whether a larger limit could reach the request you need.
- A `java.util.concurrent.locks` lock that both actors take is expensive: every state read of a failed acquire is
  a point of its own. Count the lock's uses on each actor's path before you estimate.
- Run a capped probe as its own call with `--max-runs`, so that it ends with a receipt. The run records are
  committed (the publisher reads them again): about 8 kB a run of 750 transitions, compressed.
- Open: whether a schedule found by the first-level diagnostic counts for anything in round 2's score; whether the
  explorer should take the look-ahead patch, and bound a search by time with a receipt.
