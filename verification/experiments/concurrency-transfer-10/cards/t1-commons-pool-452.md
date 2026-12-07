# T1 · Commons Pool #452: two idle additions, one place

Core transfer. [Pull request](https://github.com/apache/commons-pool/pull/452) · parent `baa9891e9d05664481684c91ca087142c71bfa62` · fix `e2c3d1f7eefb972c554138867b69e7b43295ae97` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built and the landed tests run offline (213 tests) on Temurin 21.0.13+9 with Maven, receipt `26fb5522f53f` of the setup `concurrency-transfer-10`; the module is the repository root, and a caller's class path comes from `python3 jobs/classpath.py write 26fb5522f53f --module .`. Example 414 worked on the same class (`GenericObjectPool.evict`): say what is reused from it.

**What the change is meant to establish.** `GenericObjectPool.addObject()` adds an idle object only while the pool holds fewer than `maxIdle` idle objects, also when two callers add at once.

**Primary property.** An empty pool with `maxIdle=1`, `maxTotal=2` and a factory that succeeds and returns distinct objects; two actors call `addObject()` once each; no borrower, return or reconfiguration. After both calls return:
- on the fix, the pool holds exactly one idle object, for every schedule;
- on the parent, a schedule exists that leaves two: both callers pass the idle check before either inserts.

Observed by `getNumIdle()`, the factory's creation count and the identity of each idle object, read after both returns. The count alone is not enough: record creations and identities too.

**Domain.** Two actors, one call each, already running. Sequential consistency. On the fix, the limit check and the insertion are bound to the same monitor object (the pool's `makeObjectCountLock`), and `create()` re-enters that monitor: the reentrant path is part of the claim, and a refusal there is the case's first stop.

**Controls, each a row of its own.**
- Serial: the two calls one after the other leave one idle object on both pins.
- `maxIdle=0`: no object is added on either pin.
- `maxIdle` negative (no limit): two calls leave two idle objects on the fix. This row detects a sequential change of this pull request; it is never evidence of concurrent exclusion.
- The upstream test (ten callers, five places) is the public oracle, run by setup. The two-caller property is the minimum contested state.

**Open in the library at the baseline:** reentrant monitors; `AtomicLong` and the idle deque's own lock have no qualified summary; thread construction.

**Counts as** a frozen core transfer when exhaustive SC coverage of the fix's original bytecode gives one idle object on every schedule and the parent's two-object schedule is found by the same route. The parent witness counts when that schedule is replayed on the original parent classes.
