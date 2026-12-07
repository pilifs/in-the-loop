# X4 · Resilience4j #2506: grant, cancellation and expiry compete for one permit

Stretch case, beyond the first library. [Pull request](https://github.com/resilience4j/resilience4j/pull/2506) · parent `fc5636b379e5d94247fe1ad8d7521241eb26e9ea` · fix `7e3ab5252ed380b596e25240f19376a4435570b8` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built and the landed tests run offline (189 tests) with Gradle 9.4.1 on Temurin 21.0.13+9, receipt `8907c68e197d`; the core module is `resilience4j-bulkhead` (2 runtime entries, sibling `resilience4j-core`), class path from `python3 jobs/classpath.py write 8907c68e197d --module resilience4j-bulkhead`. The job's jars differ from the resolution's in `META-INF/MANIFEST.MF` only. Examples 582 and 583 and two earlier reviews exist on this repository: the build profile carries over.

**What the change is meant to establish.** A waiter of `SemaphoreBulkhead.acquirePermissionAsync()` reaches exactly one terminal decision (granted, cancelled or timed out), and the bulkhead's permits are conserved whichever contender wins.

**The async API is new on the fix.** Record it as absent on the parent: the parent comparison of every async row is inapplicable, not failed.

**Primary property (fix only).** The core `resilience4j-bulkhead` module, one permit. A holder occupies it. W1 then W2 are enqueued in that order. Race W1's cancellation against the holder's `releasePermission()`, with expiry disabled for the interval.
- if cancellation wins, W1 does not consume the permit, and a drain that runs may grant W2;
- if W1 wins, W2 waits until the permit is returned.
In both, after the registered work has drained, the available permit count is conserved: only a successful grantee returns its permit.

Observed by each future's terminal state, the permitted and rejected events the bulkhead published, and the final available-permit count.

**Second history.** Add a scheduled expiry as the third contender for W1's pending state; the actual timeout runnable is gated with logical time, not a wall clock. W1 has exactly one terminal decision, and permits are conserved after the drain.

**Third history.** W1's synchronous completion callback releases the permit re-entrantly, inside the grant. Same two requirements.

**Domain.** Three actors at most (holder, W1's canceller, the expiry) and the two waiters named. Sequential consistency. FIFO claims hold for the specified enqueues and callers only. Unbounded fairness, and arbitrary external completion of a returned future, are other domains.

**Controls, each a row of its own.**
- Synchronous `acquirePermission()` and `releasePermission()` preserve their behaviour on both pins: the one paired row of this case.
- A mutant of the merged side that loses the permit after a cancelled waiter: the route must show the lost permit.

**Open in the library at the baseline:** a runnable third actor and reentrancy have verifier controls only; `Semaphore`, `ConcurrentLinkedQueue`, `ReentrantLock`, `CompletableFuture` and a scheduler have no qualified summary; exception unwinding; thread construction.

**Counts as** a stretch result when, on the fix's original bytecode, the first history's one-decision and conservation properties are established and the mutant's lost permit is shown by the same route. The second and third histories are reported beside it.
