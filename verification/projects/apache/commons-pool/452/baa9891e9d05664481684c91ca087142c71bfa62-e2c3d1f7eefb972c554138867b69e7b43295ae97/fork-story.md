## What I set out to do, the approach I took, and what worked

T1, Commons Pool #452, in three legs: caller histories on both original pool archives, and the two-caller coverage
claim (T1.12) given to the frozen library as it is. Numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step: the case's adapter runs the ordinary public comparison, then hands the same rebuilt archives
  to the frozen monitor route. T1.12's stop comes back as the job's own `open` rows with a receipt, so the review
  shows it with no blocker written into the plan.
- The gate event is part of each predicted string (`gate=peer-returned`, `gate=peer-blocked`), so a matching tuple
  shows the schedule was seen.
- Leg 2 read the sibling paths of the changed method and registered two more defects with a control before they
  ran (`preparePool` kept the split check; the new lock makes a nonblocking borrow wait). Both came back as
  predicted in the second job. Leg 3 only published: the result was on the line by then.

## Major snags

- **`project-publish` refused: "finite JVM evidence does not match the caller in its job source".** The worker
  re-serialises `public/comparison.json` and the job records that digest; mine had another indentation. Rewrote
  the file in the worker's form, no re-run. 15 minutes. Leg 2, search `current_public_caller`.
- **`project-publish` crashes while a job is queued and unseen** (`why: null`). Not solved: publish before the
  commit that queues, or after collection. Proposal under `proposals/`. 10 minutes. Leg 2, search `public_reason`.
- **No public hook between `returnObject`'s size decision and its insertion.** Solved with the JDK's debugger
  interface in a second JVM. 40 minutes. Leg 1 (change `nxypwomllunr`), search `OverlappingReturns`.
- **A defect read from the source in the last leg could not be measured.** `addIdleObject` leaves a created
  object counted and undestroyed when its passivation callback throws. Not solved: no leg and no runner were left
  for a job, so it is written down unregistered and unrun. Leg 3, heading *Read from the source and not
  registered* in `evidence-notes.md`.

## What to reuse

- `public/adapter/review_idle_place.py`: a job step that keeps the JVM observations whatever happens to the formal
  attempt, and writes `first-stop.json` for the review to link.
- `public/adapter/one_idle_place_coverage.py`: gives one original class to the frozen monitor route and records
  admission, first refused instruction and a monitor/call reading. Change `OWNER`, `ENTRY`, `PATH`.
- `public/caller/PublicCaller.java`: `Actor`, the callback gate with `blockedOn` (ThreadMXBean), `MonitorReading`
  with a sentinel. `OverlappingReturns.java`: the debugger hold. `first-attempt.json`: a shape for the row.

## What I would tell the next fork, and open questions

- Write `public/comparison.json` as `json.dumps(value, indent=2, ensure_ascii=False) + "\n"`.
- The setup's jars are at `~/.cache/in-the-loop/readiness/work/KEY16-*/out-1/artifacts/SIDE/` with the receipt's
  digests: probe the frozen route there first, and check a caller there after its predictions are registered.
- A plan revision after a job costs a full re-run and a leg. Before the first job, read every helper of the
  changed method, the failure path of each callback included, and register what they predict then.
- With no runner at work, a job queued inside a leg starts only after the leg ends: do not plan to wait for it.
- Open: whether a first stop at entry admission counts under `operation` or needs a word of its own. Whether
  someone registers the passivation prediction in a later round. The two maintainer questions nobody registered
  (T1.13, T1.15), in `evidence-notes.md`.
