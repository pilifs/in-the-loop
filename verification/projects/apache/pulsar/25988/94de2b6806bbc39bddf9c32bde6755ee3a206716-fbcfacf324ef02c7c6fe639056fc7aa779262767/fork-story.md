## What I set out to do, the approach I took, and what worked

T2, Pulsar #25988: caller histories on both original managed-ledger archives, and the coverage and induction claims
(T2.9, T2.10) given to the frozen library as it is. Leg 1 wrote the caller, registered revision 1 and queued one job.
Leg 2 published its review, wrote `first-attempt.json`, registered T2.11 (revision 2), and published again from a
second job that ran within the leg. Where things stand: `evidence-notes.md`.

- One job, one step, as in the Commons Pool case: the ordinary public comparison, then the original class handed
  to the frozen routes, whose first stop comes back as `open` rows with a receipt.
- A thread is held at the original class's own instructions by the JDK's debugger interface in a second JVM, at the
  line the class file records: two callers after the empty read, a caller at its return, and the worker between
  the last two statements of its job. The gate event is the last field of the predicted tuple.
- The factory and ledger want BookKeeper in their constructors: fixture subclasses made without running one
  (`sun.reflect.ReflectionFactory`), with four overridden getters, were enough.
- The frozen route's step function is asked about every instruction, and the first registered step it refuses is
  named (`AtomicReference.get`, index 27). The job's records equal the probe's.

## Major snags

- **No `sides` in the handoff, so `project-job` wants a written-out `public/runtime.json`.** Built it from
  `jobs/classpath.py write RECEIPT --module managed-ledger --side SIDE` (143 entries a side) and pinned it in the
  same revision as the predictions. 15 minutes. Leg 1, search `runtimeSha256`.
- **The frozen folders differ from the baseline on the line itself** (`test_workflow.py`, `lib/src/jbmc.rs`, landed
  by other work). Not solved and not mine to solve: recorded with what the attempt loads. 10 minutes. Leg 1,
  search `jj diff --stat --from 4df18de2034a`; `first-attempt.json`, `registrationDiffAtTheJobSource`.
- **The commit's check reports errors, none on this case's commits** (6 in leg 1, 10 in leg 2): trace lines of
  ancestor commits name logs whose manifests are on other lines. Not solved: a merge is the landing's. 10 minutes.
  Leg 1, search `manifest predates`.
- **Commit ids on the line changed between legs** (other sessions' description rewrites). Cite jj change ids in
  notes; the job's receipt keeps the commit id it ran at. 5 minutes. Leg 2, search `0f45a83ecb03`.

## What to reuse

- `public/caller/ScheduledTriggers.java`: stop named threads at a source line of an original method, read a field
  and a local through the debugger, hold a thread at its start, and pass a signal each way between the two JVMs.
- `public/caller/InsertBeforeClearing.java`: the same for one thread inside a lambda's body, found by
  `ReferenceType.locationsOfLine`, with a JDK object's private field read as the witness of its state.
- `public/caller/PublicCaller.java`: `RecordingExecutor` (labels a submission by thread, runs on request),
  `withoutConstructor`, and the owner-by-completion reading in `ScheduledTriggers.bothReadEmpty`.
- `public/adapter/shared_eviction_coverage.py` (`frame_answer`, `DOMAIN`) and `review_shared_eviction.py`, the job step.

## What I would tell the next fork, and open questions

- Compile the caller, register, then run the harness check on the setup's cached archives (`jobs/classpath.py lay`
  gives a class path there). Eighteen JVM histories took about half a minute.
- A job committed while a runner is at work starts within minutes: wait for its collect in the same leg
  (`pipeline.py view --batch`, until `recorded-elsewhere`) before asking for another.
- After the first review, read the unchanged statements next to the changed ones once more. T2.11 came from the two
  lines that end the job's body, which the brief's own rows walk past.
- A case with any `java.util.concurrent` call on its path stops at `jdk-summary` on the frame route.
- Open: whether an attempt counts as frozen when the line's head differs from the baseline in files it never
  loads; whether the first stop is the entry's first refused instruction or the first registered step; and the two
  maintainer questions (T2.8, T2.11).
