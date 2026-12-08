## What I set out to do, the approach I took, and what worked

T1, Commons Pool #452: caller histories on both original pool archives, and the two-caller coverage claim (T1.12)
given to the frozen library as it is. The first job came back as predicted (22 of 22 observations; T1.12 open at
entry admission on both pins, 0 states). Leg 2 then registered three further claims from the source and queued a
second job. Results and numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step: the case's adapter runs the ordinary public comparison (`project_worker.run_public`) and then
  hands the same rebuilt archives to the frozen monitor route. T1.12's stop comes back as the job's own `open` rows
  with a receipt, so the review shows it without a blocker written into the plan.
- The frozen route for "two workers, one call each, monitors, SC" is `monitor_histories.py`. It refuses
  `GenericObjectPool#addObject()V` at entry admission. To also name an instruction, the adapter starts the route's
  own `explore` with admission set aside and keeps the first refusal as a diagnostic.
- The gate event is part of each predicted string (`gate=peer-returned`, `gate=peer-blocked`), so a matching tuple
  shows the schedule was seen.
- Reading the sibling paths of the changed method gave two more predictions, both confirmed on the fixture check:
  the other preload entry (`preparePool`) kept the split check, and the new lock makes a nonblocking borrow wait.

## Major snags

- **`project-publish` refused: "finite JVM evidence does not match the caller in its job source".** The worker
  re-serialises `public/comparison.json` (`indent=2, ensure_ascii=False`) and the job records that digest; mine was
  written with `indent=1`. Rewrote the file in the worker's form (same value), no re-run. 15 minutes. Leg 2's log,
  search `current_public_caller`.
- **The collected result was not in my checkout** (`view` said `recorded-elsewhere`). `project-publish` reads it
  from its commit and lays the outputs here by digest: no merge is needed. Leg 2, search `recorded-elsewhere`.
- **No public hook between `returnObject`'s size decision and its insertion.** Solved with the JDK's debugger
  interface: a second JVM, a breakpoint at `LinkedBlockingDeque.addLast`, the deque's `count` read through JDI.
  40 minutes. Leg 1 (commit `91450a7ca2`), search `OverlappingReturns`.
- **`project-job` refused: "capture the ordered runtime classpath".** Needs a written-out `public/runtime.json`,
  made from `jobs/classpath.py write RECEIPT --module .`. It also rewrites `job.manifest.json` with the default
  step each time: put the case's own step back with the new work key. Leg 1, search `plan-successor-2`.

## What to reuse

- `public/adapter/review_idle_place.py`: a job step that keeps the JVM observations whatever happens to the formal
  attempt, and writes `first-stop.json` for the review to link.
- `public/adapter/one_idle_place_coverage.py`: gives one original class to the frozen monitor route and records
  admission, program construction, first refused instruction and a monitor/call reading of the disassembly.
  Change `OWNER`, `ENTRY` and `PATH` for another project.
- `public/caller/PublicCaller.java`: `Actor`, the callback gate with `blockedOn` (ThreadMXBean, peer frame and
  acquisition frame), `MonitorReading` with a sentinel. `OverlappingReturns.java`: the debugger hold.
- `first-attempt.json`: a shape for the campaign's row.

## What I would tell the next fork, and open questions

- Write `public/comparison.json` as `json.dumps(value, indent=2, ensure_ascii=False) + "\n"`.
- The setup's jars are on disk at `~/.cache/in-the-loop/readiness/work/KEY16-*/out-1/artifacts/SIDE/` with the
  receipt's digests: probe the frozen route there first (seconds), and check a caller's mechanics there after its
  predictions are registered.
- A plan revision after a job makes that job "an earlier registration" and costs a full re-run and a leg. Read the
  sibling entries of the changed method before the first job, and register what they predict then.
- Open: whether a first stop at entry admission counts under `operation`, as I named it, or needs a word of its own.
  It will meet every case whose entry is not `()I` on a plain receiver.
