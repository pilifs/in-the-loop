# T5 · Vert.x #6112: publishing a node also publishes its link

Core transfer, with the Java memory-model qualification reported as a row of its own. [Pull request](https://github.com/eclipse-vertx/vert.x/pull/6112) · parent `bbcaea29509111af4e830d6f0635a40f24582312` · fix `064ee057242bae94eb9268b26045055a7ad179de` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built offline with Maven on Temurin 11.0.33+10 and 21.0.13+9, receipt `456cc9f17411`; the module is `vertx-core` (38 runtime entries), class path from `python3 jobs/classpath.py write 456cc9f17411 --module vertx-core`. The kept jar holds both variants: `io/vertx/core/json/jackson/HybridJacksonPool` and the Java 21 multi-release entry `META-INF/versions/21/io/vertx/core/json/jackson/v3/HybridJacksonPool`. **Setup condition:** the build read `vertx-dependencies` and `vertx-codegen` at 5.1.0-SNAPSHOT as reconstructions from their own repositories (receipt `58d362942eea`), not the snapshots Vert.x published; the Jackson jars on the class path are releases that reconstructed BOM chose. A claim that depends on those bytes says so.

**What the change is meant to establish.** A node that `StripedLockFreePool` publishes as the head of its stack already points at the node below it, so a concurrent pop cannot strand what was below.

**Primary property.** Vert.x's own `HybridJacksonPool.StripedLockFreePool(1)`. Acquire two distinct recyclers A and B from the empty pool, return A, then race the release of B against one acquire. At quiescence:
- on the fix, the acquired identity and the entries still reachable from the stack together hold A and B exactly once each, for every schedule; the pop may return either;
- on the parent, a schedule exists in which B is published as head before its `next` is set, a pop takes B, and A is stranded: no longer reachable and not returned.

Observed by the identity the acquire returned and a walk of the stack from the head array after both actors are done. An empty initial stack or a serial run hides the counterexample: the stack must hold A when the race starts.

**Domain.** Two actors (one release, one acquire), already running, on one stripe. Bind the head array, the node class and the plain `next` access. Sequential consistency for the core row. Test the ordinary variant first; the Java 21 Jackson-v3 variant is a second binding, named and charged apart.

**Controls, each a row of its own.**
- Serial release then acquire, and acquire then release.
- An empty initial stack (the race cannot strand anything).
- This is another implementation and another property than Jackson's callback-per-link proof: nothing of that proof is evidence here.

**The memory-model row (separate).** Whether the fix's store to the plain `next` field before the head's compare-and-set is a safe publication under the Java memory model, with the reads a concurrent pop makes.

**Open in the library at the baseline:** the head is an `AtomicReferenceArray`, which has no qualified summary (only `Object[]` cells through a VarHandle are bound); the frame executor's store is a private local, not a field of a shared node; the Java memory model for reference arrays; thread construction.

**Counts as** a frozen core transfer when exhaustive SC coverage of the fix's original release and acquire conserves A and B on every schedule and the parent's stranding schedule is found by the same route. The parent witness counts when it is replayed on the original parent classes. The memory-model row is counted apart.
