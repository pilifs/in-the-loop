## What I set out to do, the approach I took, and what worked

T1, Commons Pool #452: eleven caller histories on both original pool archives, and the two-caller coverage claim
(T1.12) given to the frozen library as it is. Leg 1 ended with one review job out; the outcome is in
`evidence-notes.md` once it is collected.

- One job, one step: the case's adapter runs the ordinary public comparison (`project_worker.run_public`) and then
  hands the same rebuilt archives to the frozen monitor route. T1.12's stop comes back as the job's own rows, one a
  side, so the review shows it without a blocker written into the plan.
- The frozen route for "two workers, one call each, monitors, SC" is `monitor_histories.py`. It refuses
  `GenericObjectPool#addObject()V` at entry admission on both pins, before any instruction. To also name an
  instruction, the adapter starts the route's own `explore` with admission set aside and keeps the first refusal as
  a diagnostic.
- The gate event is part of each predicted string (`gate=peer-returned`, `gate=peer-blocked`), registered before
  measuring, so a matching tuple shows the schedule was seen.

## Major snags

- **No public hook between `returnObject`'s size decision and its insertion** (`getLifo`, `isClosed` are final).
  Solved with the JDK's debugger interface: a second JVM, a breakpoint at `LinkedBlockingDeque.addLast` entry, each
  thread held alone, the deque's `count` read through JDI. About 40 minutes. In the log: search
  `OverlappingReturns`.
- **`project-job` refused: "capture the ordered runtime classpath"**. This setup keeps a runtime closure, not
  `sides`, so `original-deployment.json` needs a written-out `public/runtime.json` (the `receipt` form is not read
  there). Made from `jobs/classpath.py write RECEIPT --module .`. Ten minutes. Search `plan-successor-2`.
- **A broad `find` over `~/.cache/in-the-loop` ran into the time limit.** The setup's built jars are at
  `~/.cache/in-the-loop/readiness/work/KEY16-*/out-1/artifacts/SIDE/`: look there directly.

## What to reuse

- `public/adapter/review_idle_place.py`: a job step that keeps the JVM observations whatever happens to the formal
  attempt, and writes `first-stop.json` for the review to link.
- `public/adapter/one_idle_place_coverage.py`: gives one original class to the frozen monitor route and records
  admission, program construction, first refused instruction and a monitor/call reading of the disassembly.
  Change `OWNER`, `ENTRY` and `PATH` for another project.
- `public/caller/PublicCaller.java`: `Actor` (already-running threads), the callback gate with
  `blockedOnLeader` (ThreadMXBean), `MonitorReading` with a sentinel. `OverlappingReturns.java`: the debugger hold.

## What I would tell the next fork, and open questions

- The setup's jars on disk have the receipt's digests: probe the frozen route on them inline first (seconds), and
  check a caller's mechanics there before the job. Register the plan revision before the caller runs.
- A plan revision after a job makes that job's observations "an earlier registration": get the plan final first.
- Open: whether a first stop at entry admission should count under `operation`, as I named it, or get a word of its
  own in the registration's list. The same stop will meet every case whose entry is not `()I` on a plain receiver.
