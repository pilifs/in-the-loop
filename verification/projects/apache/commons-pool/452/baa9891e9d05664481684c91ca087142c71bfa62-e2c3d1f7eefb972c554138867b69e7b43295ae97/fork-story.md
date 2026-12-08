## What I set out to do, the approach I took, and what worked

T1, Commons Pool #452: caller histories on both original pool archives, and the two-caller coverage claim (T1.12)
given to the frozen library as it is. The first job came back as predicted (22 of 22 observations; T1.12 open at
entry admission on both pins, 0 states). Leg 2 registered three further claims from the source and queued a second
job. Numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step: the case's adapter runs the ordinary public comparison, then hands the same rebuilt archives
  to the frozen monitor route. T1.12's stop comes back as the job's own `open` rows with a receipt, so the review
  shows it with no blocker written into the plan.
- The gate event is part of each predicted string (`gate=peer-returned`, `gate=peer-blocked`), so a matching tuple
  shows the schedule was seen.
- Reading the sibling paths of the changed method gave two more predictions (`preparePool` kept the split check;
  the new lock makes a nonblocking borrow wait), both as predicted on the fixture check.

## Major snags

- **`project-publish` refused: "finite JVM evidence does not match the caller in its job source".** The worker
  re-serialises `public/comparison.json` and the job records that digest; mine had another indentation. Rewrote
  the file in the worker's form, no re-run. 15 minutes. Leg 2, search `current_public_caller`.
- **The collected result was not in my checkout** (`recorded-elsewhere`). `project-publish` reads it from its
  commit and lays the outputs here by digest: no merge needed. Leg 2, search `recorded-elsewhere`.
- **`project-publish` crashes while a job is queued and unseen** (`why: null`). Not solved: publish before the
  commit that queues, or after collection. Proposal under `proposals/`. 10 minutes. Leg 2, search `public_reason`.
- **No public hook between `returnObject`'s size decision and its insertion.** Solved with the JDK's debugger
  interface in a second JVM. 40 minutes. Leg 1 (commit `91450a7ca2`), search `OverlappingReturns`.
- **`project-job` wants a written-out `public/runtime.json`** (from `jobs/classpath.py write RECEIPT --module .`)
  and rewrites `job.manifest.json` with the default step each time. Leg 1, search `plan-successor-2`.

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
- A plan revision after a job costs a full re-run and a leg. Read the sibling entries of the changed method before
  the first job, and register what they predict then.
- Open: whether a first stop at entry admission counts under `operation` or needs a word of its own. It will meet
  every case whose entry is not `()I` on a plain receiver.
