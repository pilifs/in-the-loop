# T6 · JUnit #6261: a wait on oneself is rejected, a second waiter is not

Core transfer. [Pull request](https://github.com/junit-team/junit-framework/pull/6261) · parent `12f007f531867169baefe4483b7d7e5dd15acc77` · fix `2805ce8946de27fb24add53fd842efcd9efd2940` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built and the landed tests run offline (154 tests) with Gradle 9.9.0 (JDKs 17.0.21+9, 21.0.13+9, 24.0.2+12 and 25.0.5+8 offered as themselves), receipt `1a72b5b98efb`; the module is `junit-platform-engine` (2 runtime entries, sibling `junit-platform-commons`), class path from `python3 jobs/classpath.py write 1a72b5b98efb --module junit-platform-engine`. The job's jars differ from the resolution's in `META-INF/MANIFEST.MF` only. Eight earlier reviews and four numbered examples exist on this repository, none on this class: the build profile is what carries over.

**What the change is meant to establish.** `NamespacedHierarchicalStore.computeIfAbsent` whose creator asks the store for the same namespace and key fails at once instead of waiting for its own unfinished computation.

**Primary property.** One actor calls `computeIfAbsent(namespace, key, creator)`; the creator calls the store again with the same namespace and key. Ordinary execution: no external interruption or cancellation.
- on the fix, the inner call throws `PreconditionViolationException` before the actor waits on anything;
- on the parent, the actor reaches a wait whose only release is the completion of its own unfinished `FutureTask`: an edge from the actor to itself.

Observed, on the fix, by the exception type the inner call raised and the absence of a wait; on the parent, by the wait edge itself (the task the actor waits on and the task's runner). A watchdog timeout certifies nothing about a blocked terminal state: name the edge.

**Domain.** One actor for the primary claim. Sequential consistency.

**Controls, each a row of its own.**
- Two unequal keys with the same hash: the inner call for the other key computes normally on both pins.
- A different thread waits on the original key and receives the result after the creator completes, on both pins: a legitimate second waiter is not rejected.
- On the fix, the runner identity is recorded while the creator runs and is cleared on exit, normal and exceptional.
- Cycles between two creators over several keys are outside this claim.

**Open in the library at the baseline:** a blocked actor and its wait-for edge exist only in the coverage checker's own small graphs; `FutureTask` and `ConcurrentHashMap.computeIfAbsent` have no qualified summary; exception unwinding has no compiled fixture.

**Counts as** a frozen core transfer when the frozen route, on the fix's original bytecode, shows the exception before any wait on every path of the registered call, and the same route shows the self-wait edge on the parent. The parent witness counts when the self-wait is exhibited on the original parent classes by its edge.
