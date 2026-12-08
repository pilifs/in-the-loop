## What I set out to do, the approach I took, and what worked

T1 again, on the schedule explorer: does it cover every schedule of two `addObject()` calls on the landed archive
and find the parent's two-object schedule itself. Numbers and order of work: `evidence-notes.md`.

- One scenario file a claim under `public/scenario/` (T1.12, T1.16, T1.17), pinned by digest in
  `schedule-cover.json`; the round 1 caller reused whole, with two histories added for the passivation failure.
- Registered first (revision 1), then tried each exploration once on the setup's cached archives under the probe's
  cap, then registered the parent's run limits from what that showed (revision 2), then queued one job.
- The landed side finishes in 7 runs a claim. The job step was run in a scratch copy with tiny limits and its rows
  given to `project_schedule_cover.qualify` before queueing, so the publication was rehearsed.

## Major snags

- **The parent side does not finish.** Two `size()` calls on the idle deque's `ReentrantLock` gave 453 runs in five
  minutes with five of seven first-level requests open; the explorer steps the synchronizer as it is. Not solved:
  the parent explorations run to a registered run limit and stay open. 25 minutes to see and size. Leg 1, heading
  *Probes* in `evidence-notes.md`.
- **The parent's two-object schedule is one backtrack request from the first run and is taken last.** The search
  goes deepest first, and the requests inside `addLast`'s critical section come before it. Not solved in the
  explorer; the job step runs each first-level request once as a registered diagnostic that is no row. 20 minutes.
  Leg 1, search `first_level` in the job step.
- **A counterexample from a search that stopped short is reported as run twice** (`"replayed": true` in
  `project_schedule_cover.qualify`), though the explorer replays only after a complete search. Worked around in the
  step, which runs the schedule twice more itself, and left as a tested patch (`proposals/60d0625fd3b1…`). 40
  minutes with the patch. Leg 1, search `replay_outside`.
- **A background batch of probes was stopped at its ten-minute limit.** Run a capped probe as its own call, and
  give a long one `--max-runs` so that it ends with a receipt. 10 minutes lost. Leg 1.

## What to reuse

- `public/scenario/OnePlaceAdds.java`: a factory that names a creation by the actor's thread
  (`itl-actor-N`) and writes only that actor's fields, so it adds no order between the actors.
- `public/adapter/review_idle_place_schedules.py`: `explore_one` (receipt, the checker's summary, a second reading
  against another allowed set), `replay_outside`, `first_level`, and the three parent explorations side by side.
- `~/.cache/in-the-loop/t1-commons-pool-452-sc1/tools/adapter_check.py` is not in the repository: its idea is to
  copy `public/` and the question file to a scratch folder, lower the limits and call `schedule_rows` there.

## What I would tell the next fork, and open questions

- Before registering a run limit, try the scenario on the cached archives with `--max-runs` small, read the first
  run's requests with `schedule_explorer.requests`, and look at which the search finishes first.
- A `java.util.concurrent.locks` lock that both actors take is expensive: every state read of a failed acquire is
  a point of its own. Count the lock's uses on each actor's path before you estimate.
- The run records are committed (the publisher reads them again): about 2 kB a run for 230 transitions, 8 kB for 750.
- Open: whether a schedule found by the first-level diagnostic counts for anything in round 2's score; whether the
  explorer should take shallow requests first, or bound a search by time with a receipt.
