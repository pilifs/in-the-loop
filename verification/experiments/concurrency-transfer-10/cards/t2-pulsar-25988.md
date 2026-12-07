# T2 · Pulsar #25988: two triggers share the running eviction

Core transfer, with the induction reported as a row of its own. [Pull request](https://github.com/apache/pulsar/pull/25988) · parent `94de2b6806bbc39bddf9c32bde6755ee3a206716` · fix `fbcfacf324ef02c7c6fe639056fc7aa779262767` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built offline with Gradle 9.5.1 on Temurin 25.0.5+8, receipt `9552c2c0497a`; the module is `managed-ledger` (142 runtime entries with five sibling jars), class path from `python3 jobs/classpath.py write 9552c2c0497a --module managed-ledger`. The pull request changed one production file and added no test, so no test ran on either pin.

**What the change is meant to establish.** Two callers of `RangeEntryCacheManagerImpl.triggerEvictionWhenNeeded()` that both find the eviction marker empty start one eviction and are handed the same future.

**Primary property.** The cache is above its threshold and the marker (`evictionInProgress`) is empty; two actors call `triggerEvictionWhenNeeded()` and both observe the empty marker; the executor is a recording one that queues accepted work and runs none of it until both callers have returned. After both return:
- on the fix, exactly one job was queued and both returned optionals hold the same future object;
- on the parent, a schedule exists in which the losing `updateAndGet` writes null to the marker, so a further owner is admitted: two jobs, or two different futures.

Observed by the executor's admission count and the identity of the two returned futures. Completing both futures successfully would hide the duplicate: compare identities before any completion.

**Domain.** Two actors, one call each, already running. Sequential consistency. Every other writer of the marker is held out of the primary domain and named in the report.

**Controls, each a row of its own.**
- Below the threshold: the call returns an empty optional and queues nothing.
- After the queued work has run through its real cleanup, a later above-threshold trigger may own a fresh future.
- The executor's admission count is the independent observation; it is not read from the future.

**The induction (separate row).** If the frozen per-link rule applies, define an eviction epoch from the successful installation of a fresh future until its owner clears the marker. Show that the marker stays bound to that owner until its cleanup, that only the installer can submit its job, and that a trigger observing the marker returns that future even when the worker finishes before the trigger returns. Any number of successive epochs; the other marker-writing entry points excluded; an executor that accepts each invocation once; future completion and marker clearing as separate steps. Inject the parent's losing write and require the certificate verifier to reject the induction step. Say which bound the proof removed: history length, actor count, or neither. A successful two-caller run is a different result.

**Open in the library at the baseline:** `AtomicReference.compareAndSet` and `updateAndGet`, and `CompletableFuture`, have no qualified summary (only `Object[]` cells through a VarHandle are bound); the frozen permission rule was qualified on Jackson's repaired side only; thread construction.

**Counts as** a frozen core transfer when the fix's original bytecode gives one job and one future on every schedule and the parent's duplicate is found by the same route. The induction row is counted apart, as the registration says.
