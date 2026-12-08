## What I set out to do, the approach I took, and what worked

T2, Pulsar #25988: eight caller histories on both original managed-ledger archives, and the coverage and induction
claims (T2.9, T2.10) given to the frozen library as it is. Leg 1 wrote the caller, registered revision 1 and queued
one job. Where things stand and what to do next: `evidence-notes.md`.

- One job, one step, as in the Commons Pool case: the ordinary public comparison, then the original class handed
  to the frozen routes, whose first stop comes back as `open` rows with a receipt.
- The two-caller prefix is held at the method's own instructions by the JDK's debugger interface in a second JVM,
  at the line the class file records. Both pins have a local variable table, so the observer reads each thread's
  local as well as the marker. The gate event is the last field of the predicted tuple.
- The factory and ledger want BookKeeper in their constructors: fixture subclasses made without running one
  (`sun.reflect.ReflectionFactory`), with four overridden getters, were enough.
- The frozen route's own step function is asked about every instruction, and the first registered step it refuses
  is named (`AtomicReference.get`, index 27). Its refusal from the entry is only `aload_0`.

## Major snags

- **No `sides` in the handoff, so `project-job` wants a written-out `public/runtime.json`.** Built it from
  `jobs/classpath.py write RECEIPT --module managed-ledger --side SIDE` (143 entries a side) and pinned it in the
  same revision as the predictions. 15 minutes. Leg 1, search `runtimeSha256`.
- **The frozen folders differ from the baseline on the line itself** (`test_workflow.py`, `lib/src/jbmc.rs`, landed
  by other work). Not solved and not mine to solve: recorded in the notes with what the attempt loads. 10 minutes.
  Leg 1, search `jj diff --stat --from 4df18de2034a`.
- **Which instruction is the first stop** when a route refuses the very first load. Named the first registered
  step and kept both. Leg 1, search `firstRefusedFromEntry`.
- **The commit's check reported 6 errors, none on this case's commit**: trace lines of ancestor commits name logs
  whose manifests are on other lines (`adopt-logs`: 0 missing bytes, 6 without a binding, "land that line"). Not
  solved here: a merge is the landing's. 10 minutes. Leg 1, search `manifest predates`.

## What to reuse

- `public/caller/ScheduledTriggers.java`: stop named threads at a source line of an original method, read a field
  and a local through the debugger, hold a thread at its start, and pass a signal each way between the two JVMs.
- `public/caller/PublicCaller.java`: `RecordingExecutor` (labels a submission by thread, runs on request),
  `withoutConstructor`, and the owner-by-completion reading in `ScheduledTriggers.bothReadEmpty`.
- `public/adapter/shared_eviction_coverage.py`: `frame_answer` puts one bound instruction to the frozen frame
  route; `DOMAIN` maps registered steps to members. `review_shared_eviction.py`: the job step, two open claims.

## What I would tell the next fork, and open questions

- Compile the caller, register, then run the harness check on the setup's cached archives
  (`jobs/classpath.py lay` gives a class path there). Sixteen JVM histories took about half a minute.
- A case with any `java.util.concurrent` call on its path will stop at `jdk-summary` on the frame route. Asking the
  route per instruction costs a quarter of a second and gives the whole list of refused steps for the ranking.
- Open: whether an attempt counts as frozen when the line's own head differs from the baseline in files the
  attempt never loads; and whether the first stop is the entry's first refused instruction or the first registered
  step.
