# X3 · Ratis #1617: a thread join takes part in a lock cycle

Stretch case, beyond the first library. [Pull request](https://github.com/apache/ratis/pull/1617) · parent `456f1ea49c39d2e0eda4358d50bec38b996b1e12` · fix `68d21674cc35df1078467ad19fe0975baa55b8cd` · [Registration all ten share](../registration.md)

**Prepared.** Both pins are built offline, on the Maven the tree's own wrapper names (3.9.16) and JDK 21.0.13+9: receipt `4c3f97991584` of the setup `verification/setups/vf128-wrapper-readiness` (case `x3-ratis-1617`, task `landed-tests`, level `builds`: the pull request changed one production file and no test, so no test ran on either side). The module is `ratis-server`; the changed classes are `SegmentedRaftLog` and its nested classes. Both pins' signatures verify.

- **Class path.** `python3 jobs/classpath.py write 4c3f97991584 --module ratis-server` gives the module's jar with its siblings built at the same pin (`ratis-common`, which holds `AwaitToRun`, `ratis-client`, `ratis-proto`, `ratis-server-api`, `ratis-metrics-api`, all 3.3.0-SNAPSHOT) and the resolved runtime scope.
- **The first setup attempt** stays on record: under the setup `concurrency-transfer-10`, job `20261206-023956-concurrency-transfer-x3-ratis-1617-landed-2c0139da` (readiness `9e0bd7cbd53e`) was withheld, because the Develocity extension in `.mvn/extensions.xml` fails under this machine's Maven 3.10.0. That setup also holds a fallback made before the pins could be built: the released jars `org.apache.ratis:ratis-server` and `ratis-common` 3.3.1, whose `SegmentedRaftLog.java` is the parent's byte for byte. With both pins built it is not this case's route; a claim made on it is about the released classes, parent side only.

**What the change is meant to establish.** `SegmentedRaftLog.close()` cannot deadlock with the log's eviction worker: it joins the worker before it takes the write lock the worker may still need.

**Primary property.** An active eviction worker (`AwaitToRun`'s thread, running `checkAndEvictCache`) is about to acquire the log's write lock; a second actor enters `SegmentedRaftLog.close()`.
- on the parent, a state is reachable in which the closer holds the write lock and waits in `AwaitToRun.close()` for the worker to end, while the worker needs that same lock to end: a cycle of two wait edges;
- on the fix, that cycle is unreachable, because the join happens before the closer takes the lock.

Observed by the two wait edges, each with the object it waits on: the same lock object for the worker, the worker thread for the closer's join. The worker's lock acquisition is not interruptible, and that matters: say how the interrupt `AwaitToRun.close()` sends is treated. The stacks in the pull request guide the property; enabledness and lock identity are derived by the product, not read from them.

**Domain.** Two actors: the worker and the closer. Sequential consistency. State the scope for interrupts, other actors and completion of the worker's task before any liveness claim; the primary claim is the absence of that one cycle.

**Controls, each a row of its own.**
- The worker has already exited: `close()` completes on both pins.
- The worker stays runnable and is not waiting for the lock: a closer that waits here is not a deadlock, and must not be reported as one.

**Open in the library at the baseline:** a blocked actor and its wait-for edges exist only in the coverage checker's own small graphs; `Thread.join`, `ReentrantReadWriteLock` and the worker's signal have no qualified summary; opposite-order locks have no compiled fixture; thread construction, start and join ordering.

**Counts as** a stretch result when the absence of the cycle is established on the fix's original bytecode with the lock object, the worker and the join bound, and the parent's cycle is shown by the same route. A parent cycle shown on the released 3.3.1 classes alone is reported as that narrower result.
