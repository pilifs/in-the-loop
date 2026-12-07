# X2 · Lucene #15590: exact after join, approximate during updates

Stretch case, beyond the first library. [Pull request](https://github.com/apache/lucene/pull/15590) · parent `f523b6f890f7143895eaa9b106c4863c5d4a2cc6` · fix `3b8a0cdbcc6edacfd3ce1305f74c6540183d1ea8` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built offline with Gradle 9.3.1 (JDKs 17.0.21+9, 21.0.13+9 and 25.0.5+8 offered as themselves), receipt `ec3cd824651f`; the module is `lucene/core` (no runtime dependency), class path from `python3 jobs/classpath.py write ec3cd824651f --module lucene/core`. The pull request added no test, so none ran; the parent is pinned by its id alone. Example 403 and eleven earlier reviews exist on this repository: the build profile carries over.

**What the change is meant to establish.** `OnHeapHnswGraph.ramBytesUsed()`, read after concurrent `addNode` calls have finished, counts every allocation those calls made.

**Primary property.** A pre-sized `OnHeapHnswGraph`; two actors each add one distinct in-range node at level zero. Establish first the graph's initial `ramBytesUsed()` and the byte increment of each allocation on the pinned JDK, independently of the counter under study. After both actors have joined:
- on the fix, `ramBytesUsed()` equals the initial value plus both increments, for every schedule;
- on the parent, a schedule exists in which the volatile read, add and write of the two callbacks interleave and one increment is lost.

Observed by `ramBytesUsed()` after the joins, and by a record that both real allocation callbacks executed.

**Domain.** Two actors, one call each, already running; the reading is taken at quiescence. A `sum()` taken while updates run has a weaker contract and is not this claim. Sequential consistency.

**Controls, each a row of its own.**
- The two additions in series: the accounting oracle, equal on both pins.
- A deliberately split update on the parent (read, peer's whole update, write): the lost increment, as the opposing control.

**`LongAdder` on the fix.** Qualify its base path and its striped-cell path, or say exactly which path the evidence covered. A scalar counter put in its place can hide interference: that is a surrogate, and a recorded gap.

**Open in the library at the baseline:** `LongAdder` (and `Striped64`) have no qualified summary; a volatile `long` read-modify-write is not one of the field-order route's three admitted shapes; thread construction and join ordering.

**Counts as** a stretch result when the post-join equality is established on the fix's original bytecode with `LongAdder`'s covered path named, and the parent's lost increment is shown by the same route.
