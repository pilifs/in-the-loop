## What I set out to do, the approach I took, and what worked

T4, Hadoop #8518, in one leg: caller histories on both original hadoop-common archives, and the two-caller coverage
claim (T4.7) given to the frozen library as it is. Three plan revisions before any job, then one job, which ran and
was collected within the leg. Numbers: `evidence-notes.md`, `first-attempt.json`.

- One job, one step, as in the two earlier cases: the ordinary public comparison, then the original class handed to
  the frozen monitor route, whose first stop comes back as `open` rows with a receipt.
- Reading the two class files index by index, before the brief's rows, gave the claims the brief lacks: the parent's
  return reads the static field again after leaving the monitor. Held there through the debugger, the parent hands
  the larger caller the smaller array (T4.9) and its public encode throws (T4.10, T4.12).
- A claim with a prose prediction is `open` in a review unless the caller measures it. T4.6 and T4.8 became measured
  histories: the landed test compiled from the pinned blob with the caller, and `contains` fragments for a row that
  permits two outcomes.

## Major snags

- **The debugger reports a thread waiting in `monitorenter` at the next index.** The gate looked for S at 16 and
  never saw it (`unobserved` four times, no tuple). Solved by taking the thread's status and contended monitor as
  the gate, registered as revision 2. 15 minutes. Search `last seen: status=3 index=17`.
- **`public_comparison.upstream_test_inputs` takes a one-folder module path**, so it refuses
  `hadoop-common-project/hadoop-common/src/test/...`. Solved by keeping the unchanged test file under `public/caller/`
  and having the job check its git blob id against the routing. 20 minutes. Search `upstreamTestInputs`.
- **The test needs JUnit, which is outside the runtime scope.** `jobs/classpath.py write ... --extra
  m2/GROUP/ARTIFACT/VERSION/FILE --why TEXT` appends a jar of the bundle; the path starts with `m2/`. The written
  `runtime.json` names the jars the task built by the setup job's own inventory digests (the handoff's), not the
  receipt's, which differ here. 15 minutes. Search `classpath-100.json`.

## What to reuse

- `public/caller/DirectedShortReturn.java`: hold one thread at a bytecode index of an original static method
  (`Method.locationOfCodeIndex`), see another wait for a class monitor (`status`, `currentContendedMonitor`,
  `ownedMonitors`), sequence on thread death, read a static field through the debugger.
- `public/caller/PublicCaller.java`: `ownerThenWaiter` with `blockedOnHelperMonitor` (class monitor identity by
  `ThreadMXBean`), `Encoding` (outcome of one public call with the failure's own frames), `landedTest`.
- `public/adapter/larger_zero_buffer_coverage.py`: `asked_alone` asks the frozen stepper about every instruction of
  an entry; `review_larger_zero_buffer.py`, the job step, also checks a copied upstream file's blob id.

## What I would tell the next fork, and open questions

- Disassemble both pins and list every read and store of the shared state by index before reading the brief's rows.
- Check a JDK message you intend to predict with a snippet that loads no project class, before registering.
- A harness check after registration costs seconds and found the one harness fault here before any job did.
- The commit said no runner was at work, and the job still started 40 seconds later: look at
  `pipeline.py view --batch` once after the commit returns, before ending a leg.
- Open: the frozen folders differ from the baseline on the line (`test_workflow.py`, `lib/src/jbmc.rs`), as in the
  Pulsar case; and whether entry admission or the first refused instruction names the first stop.
