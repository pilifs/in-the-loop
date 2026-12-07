# T4 · Hadoop #8518: recheck shared capacity under the class lock

Core transfer. [Pull request](https://github.com/apache/hadoop/pull/8518) · parent `fad73328b212c4b64e0bcc0bb85bc069c2282160` · fix `e33eb713c842cd399140b6e9e9c935228f8ad194` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built and the landed tests run offline (15 tests) on Temurin 21.0.13+9 with Maven, receipt `0d50af0c2848`; the module is `hadoop-common-project/hadoop-common` (95 runtime entries, siblings `hadoop-annotations` and `hadoop-auth`), class path from `python3 jobs/classpath.py write 0d50af0c2848 --module hadoop-common-project/hadoop-common`. The job's jars differ from the resolution's in `pom.properties` and `common-version-info.properties` only; bind the classes by their own digests.

**What the change is meant to establish.** `CoderUtil.getEmptyChunk(int)` returns an array at least as long as asked, and the shared cache never shrinks, when two callers grow it at once.

**Primary property.** The static cache starts at 4,096 bytes. One actor asks for 8,194 and holds the class monitor; the other asks for 4,097 and waits for it. For every two-caller SC history:
- on the fix, each returned array is at least as long as its own request, and after both returns the cache still has the larger capacity;
- on the parent, a history exists in which the waiting caller replaces the larger array with a 4,097-byte one, so the cache shrinks (and a caller can be handed an array shorter than it asked for).

Observed by the two returned lengths and by the cache's length after both returns, read without calling `getEmptyChunk` again (a further call could repair the evidence). `getEmptyChunk` is package-local: a package-local adapter in `org.apache.hadoop.io.erasurecode.rawcoder` is the boundary, and the report says so.

**Domain.** Two actors, one call each, already running. Sequential consistency is the primary memory model here. The fast path reads a plain static field outside the lock: a claim about what every unsynchronized JVM reader may see stays open unless a separate valid argument is given.

**Controls, each a row of its own.**
- The two requests reversed (4,097 holds the lock first, 8,194 waits).
- Equal sizes.
- The upstream blocked-waiter test is an independent positive control, run by setup on both pins.

**Open in the library at the baseline:** the monitor route admits a receiver's monitor, integer fields and normal return; a class monitor, a static reference field, `arraylength` and array allocation are not among its admitted operations; the Java memory model for the plain read; thread construction.

**Counts as** a frozen core transfer when exhaustive SC coverage of the fix's original `getEmptyChunk` gives the two length properties on every history and the parent's shrinking history is found by the same route. The parent witness counts when that history is replayed on the original parent classes.
