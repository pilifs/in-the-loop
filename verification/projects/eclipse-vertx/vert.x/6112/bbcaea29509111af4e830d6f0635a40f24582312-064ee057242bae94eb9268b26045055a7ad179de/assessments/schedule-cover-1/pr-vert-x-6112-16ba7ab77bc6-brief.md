# Vert.x #6112 — which recyclers survive a concurrent release and acquire?

## Objective

When one caller returns a buffer recycler and another immediately borrows it, the recycler underneath should still be available to the next caller. Determine whether that holds for every sequentially consistent schedule of two calls on one stripe of the shipped pool. Check the ordinary Jackson 2 class and the Java 21 Jackson 3 class independently. A public drain after a directed race gives the caller-visible consequence.

## eclipse-vertx/vert.x#6112 · Publishing the head of a nonempty recycler stack

**Change and revisions.** Vert.x merged the one-commit PR on May 13, 2026. The landed comparison runs from first parent `bbcaea29509111af4e830d6f0635a40f24582312` to `064ee057242bae94eb9268b26045055a7ad179de`. The submitted head was `15c4ce6a6189599347c1d09bd10ae5439f2b9f48` and the recorded target tip was `3924e936b88e757fd9daf0949db1c66cf0d3cc4d`. The submitted and landed changes have identical before and after blobs for both files. On the parent, a release can publish a new head before assigning its predecessor. On the landing, each push attempt sets the link before its compare-and-set (CAS), including after a failed attempt. [PR #6112][pr] · [Immutable landed diff][diff] · [Comparison record][pair]

**Routing and inputs.** The complete difference contains two Java implementations in `vertx-core`. Subject `subject-d9993600dd11` is `shipped-runtime`, its consumer is callers of the shipped API, and its route is `build-proof` by `original-jvm`. The smallest prerequisite is the original module for each revision, ordered dependencies and the observation JVM. Decision digest `72fc9812e5fa541ce8f5c7bb80cf9f85e253a12c71dcf770806ced714c98660c` agrees in both routing records. The inventory is complete, with no audit request or proposed routing correction. The predecessor is the same pair’s sealed first assessment. `schedule-cover-1` changes the available checker and keeps the previously identified consumer and pins. [Ordered routing][index] · [Comparison routing][routing] · [Predecessor][first] · [Assessment plan][plan]

### Public scenario

Construct `io.vertx.core.json.jackson.HybridJacksonPool.StripedLockFreePool(1)`. Call `acquirePooled()` twice on the empty pool and keep the two distinct references A and B. Call `releasePooled(A)` to completion. The head now holds A and the caller still holds B. Give two already-started actors the safely initialized pool. P calls `releasePooled(B)` once and Q calls `acquirePooled()` once. One stripe forces both to the same head. Repeat on a fresh receiver for each history. Use the corresponding `io.vertx.core.json.jackson.v3` class and `tools.jackson.core.util.BufferRecycler` for the v3 rows.

Record identities by `==`. In the directed race rows, `(Q, chain, drain)` means Q’s returned reference, the ordered sequence from the actual head down through `next` after both calls return, and the result of the next public `acquirePooled()` on the same stripe. Read the chain before draining. Keep Q’s recycler checked out. `fresh` means a non-null reference distinct from the identities already obtained in that history. A second fresh drain must also be distinct from the first. A repeated node, an unexpected identity or a walk that never reaches null fails the chain check.

**Main observation.** Hold P just after its successful head CAS. Let Q run to return, then finish P. Q returns B on both pins. The next public acquire is the distinction. On the parent it must allocate because the previous stack is gone. On the landing it returns A. To reverse one input, keep the very same stop and run P to return before Q. Now both revisions should return B then A. The serial controls below exercise those same identities using public calls alone.

### Claims

Each row gives the product history and the observation that could overturn its prediction. The plan retains the exact caller outputs and gates. A missed gate leaves that directed history unobserved. An incomplete schedule search leaves coverage open.

| ID and role | Input or history | Parent → landing, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| T5.1 · Intent | Main observation. Q finishes while P is held after publishing B. | `(B, [], fresh)` → `(B, [A], A)`. Only the landing preserves the sole earlier release. | Q takes B. A must still be available to account for both identities. | On the observed schedule, parent drains A, landing drains fresh, or Q or the chain differs. |
| T5.2 · Variation | Change only who runs to return first after the T5.1 stop. Finish P, then Q. | Both `(B, [A], A)`. | B is fully linked atop A when Q reads it. | Either revision loses A or returns A first. |
| T5.3 · Control | From the primed pool, call P to completion before invoking Q. Drain once. | Both return B then A. | Last released is first on this stripe. | Either reference differs in its position. |
| T5.4 · Control | Call Q to completion before invoking P. Drain after P returns. | Both return A then B. | A is the only available recycler at Q’s call. B is the only later release. | Either reference differs in its position. |
| T5.5 · Control | Keep A checked out. Start with an empty stack and use the T5.1 stop and order. | Both `(B, [], fresh)`. | B is the only release and Q takes it. | A known recycler remains reachable or is handed out again. |
| T5.6 · Challenge | P reads A as the head for its push. Q removes A before P’s CAS. Finish P’s retry, walk, then drain twice. | Both `(A, [B], B)`, followed by `fresh`. | A is checked out throughout the retry. P must base the retried link on the now-empty head. | A reappears, B is lost, or another drain reuses either identity. |
| T5.12 · Second binding | Run T5.1 at the successful v3 publication. | `(B, [], fresh)` → `(B, [A], A)`. | A is still owed after Q takes B, using the separately loaded v3 provider. | The v3 drain or walk disagrees, or the observed class is the ordinary one. |
| T5.13 · Variation | At exactly the T5.12 stop, reverse only which actor finishes first. Finish P before Q. | Both `(B, [A], A)`. | B links to A before Q reads its link. | Either v3 drain fails to return A after B. |
| T5.14 · Control | On v3, finish P before invoking Q. Drain. | Both B then A. | The most recent release is B. | A different ordered pair. |
| T5.15 · Control | On v3, finish Q before invoking P. Drain. | Both A then B. | Each acquire has one available identity. | A different ordered pair. |
| T5.16 · Control | On v3, keep A checked out and use the T5.12 stop. Q finishes before P. | Both `(B, [], fresh)`. | The popped B had no predecessor. | Any known identity remains or returns again. |
| T5.17 · Challenge | On v3, make P’s first push CAS stale as in T5.6. | Both `(A, [B], B)`, followed by `fresh`. | A belongs to Q when the retry succeeds. | A reappears or either drain differs. |
| T5.18 · Challenge | Ordinary pool. Q reads head A. Finish P’s push of B, then resume Q with its old expected head. | Both `(B, [A], A)` after Q’s failed CAS and retry. | Q must reread the changed head. The push of B left A behind it. | Q succeeds against stale A, returns A, or loses A from the drain. |
| T5.19 · Variation | As in T5.1, Q has read B while P is held. Reverse only Q’s link read relative to P’s completion. Finish P before Q reads B’s link. | Both `(B, [A], A)`. | The head read alone cannot lose A. The operand of Q’s CAS comes from its later link read. | Either revision sees an empty link at this read or the next public acquire misses A. |
| T5.20 · Caller consequence | Use ordinary `HybridJacksonPool.getInstance()` in a fresh JVM. One virtual thread primes A and B, returns A and makes both acquires. A platform thread releases B. Apply the T5.1 stop. | `(B, [], fresh)` → `(B, [A], A)`. | The virtual caller selects one stripe. B carries its acquisition slot back to that pool across threads. | If the virtual caller gets a striped recycler, either pin’s drain or reachable chain disagrees. A different provider leaves the binding untested. |
| T5.21 · Control | Same singleton and threads. Let the platform release return before the virtual thread acquires. | Both return B then A, on the virtual striped path. | Same-worker acquires select the same stripe. | Wrong binding, reference or return order. |

**Every schedule.** Here the card admits every sequentially consistent (SC) order of one call per actor after thread startup. The pool’s stack discipline fixes the order once a push publishes or a pop takes the head. The public pool contract gives neither overlapping call priority, so the card permits either order of P and Q as well as interleaving their steps. In the occupied fixture, a successful push of B before the pop gives Q=B with A left. A pop of A before the successful push gives Q=A with B left. For an empty start an acquire that reads empty allocates a fresh recycler even if the release returns before that acquire returns. Compare each exact `(Q, ordered chain)` terminal. The two serial controls independently establish what the corresponding public drains return. [Case card][card] · [Ordinary implementation][ordinary] · [Java 21 implementation][v3]

| ID and role | Input or history | Parent → landing, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| T5.7 · Formal obligation | Occupied ordinary pool, P and Q from method entry, including failed CAS and retries. | Parent admits `acquired=B chain=[]`. Landing permits only `acquired=B chain=[A]` and `acquired=A chain=[B]`. | A and B must be accounted for exactly once. T5.3–4 give the serial orders and T5.24 changes the initial occupancy. | A completed parent cover with only allowed terminals, or one fix terminal outside them. |
| T5.8 · Second binding | Repeat T5.7 on the v3 classes with their own scenario, control and receipt. | Parent admits `acquired=B chain=[]`. Landing permits only `acquired=B chain=[A]` and `acquired=A chain=[B]`. | Same accounting on independent compiled classes. T5.14–15 and T5.25 check v3. | A completed v3 parent cover with only allowed terminals, or any other v3 fix terminal. |
| T5.24 · Control | Ordinary pool. Omit only `releasePooled(A)` from T5.7 and leave A checked out. Explore the full race. | Both permit only `acquired=fresh chain=[B]` and `acquired=B chain=[]`. | If Q sees empty, B remains. If Q pops B, the chain is empty. | A appears, B is missing when Q returns fresh, or any other terminal occurs. |
| T5.25 · Control | Omit only the priming release from T5.8, on v3. | Both permit only `acquired=fresh chain=[B]` and `acquired=B chain=[]`. | B is the sole possible release on this binding too. | Any other v3 return or chain, or either actor fails to return normally. |
| T5.9 · Memory-model qualification | Ordinary pool with A, no imposed synchronization between product calls. Q reads the B head installed by P. Bind the actual array cell, publishing CAS, plain predecessor store and read, including retries. | Parent can return B and later allocate fresh. On the landing, Q that reads and pops published B must see link A and leave A available. Qualification remains open pending a checked read-source and happens-before argument. | On the landing, writing the link precedes the successful CAS. Its volatile publication and Q’s volatile head read can order the subsequent plain link read. On the parent the store follows publication. | A legal in-domain fix execution reads the default link from that installation. An unbound access or a missing happens-before edge leaves qualification open. |

**Occupancy through the public API.** On a fresh four-stripe pool, keep a worker that acquires R, releases it, observes `size()==1` and `stackStats()` equal to `[0,0,0,1]`, then reacquires that identical R. On that same worker and a new pool of the requested size, acquire R anew, release R, call `size()`, call `stackStats()`, then acquire again. There are no concurrent calls. Three requested stripes round up to four physical stacks with the same index mask as four requested stripes. The occupancy code visits only the requested number. An uncalibrated worker does not exercise this property. [Constructor and occupancy scan][occupancy] · [Earlier occupancy readbacks][observations]

| ID and role | Input or history | Expected on both revisions | Independent basis | What would refute it |
|---|---|---|---|---|
| T5.10 · Remaining defect | Ordinary pool, request three stripes on the calibrated fourth-stripe worker. | Complete occupancy is absent. Size `0`, stats `[0,0,0]`, next acquire identical to R. | R is known to have been released and is recovered from the pool. | The reported occupancy includes R, or the calibrated drain cannot recover R. |
| T5.11 · Control | Ordinary pool, request four stripes. | Size `1`, stats `[0,0,0,1]`, drain R. | Exactly one release is available, in the fourth position. | Wrong size, position, vector length or reference. |
| T5.22 · Remaining defect | Repeat T5.10 on a worker calibrated on v3. | Complete occupancy is absent. Size `0`, stats `[0,0,0]`, drain R. | The v3 drain independently recovers the sole released recycler. | A positive reported count or failure to recover R under the stated calibration. |
| T5.23 · Control | On that v3 worker request four stripes. | Size `1`, stats `[0,0,0,1]`, drain R. | The v3 statistics now visit the selected fourth stack. | Any different count, vector or identity. |

### Earlier evidence and its limits

Issue #6111 describes the publication window and supplies no reproducer. Its closing comment points to the 4.x backport. The pinned master comparison shows both changes. The pre-existing single-thread test uses four stripes, checks size and recovers the same recycler. The Java 21 tests complete all 100 acquisitions before releasing the recyclers and then check occupancy and balance. Those histories never place a pop inside publication. [Issue #6111][issue] · [4.x backport][backport] · [Parent push][parent-push] · [Serial test][serialtest] · [Java 21 Jackson 2 test][test2] · [Java 21 Jackson 3 test][test3]

The earlier-work lookup found the same-pair project and its prepared setup, with zero shared-fixture proposals. Reuse its `public/caller/PublicCaller.java`, `Pools.java`, `DirectedPublication.java`, `public/comparison.json` and `public/runtime.json` for the finite histories and deployment. The sealed first attempt matched 40 side observations across 20 histories, including the two occupancy defects recorded as candidates `RC-a78e457f72` (ordinary) and `RC-f549d8559b` (v3). Its directed JVM witness showed B followed by a fresh allocation on the parent and B followed by A on the landing for both bindings. Its compiled-frame checker stopped at `AtomicReferenceArray.get` in `releasePooled` at index 22 and explored zero states. The read-source checker left T5.9 open. [Earlier-work lookup][lookup] · [Caller assets][assets] · [Execution and readbacks][observations] · [Sealed review][review] · [First attempt][first]

The ordinary `PoolLink.java` driver informed the repair. On the rebuilt archives the reported development probe took 28 runs on the parent and found the lost-A terminal, alongside both conserving terminals. The landing took 10 runs and reached the two conserving terminals. These counts belong to the probe. This assessment needs independently checked receipts bound to its own job, including one for the separately loaded v3 pool on each side. The outstanding maintainer question is whether occupancy should count all usable physical stacks when the requested number is not a power of two. [Development probe][repair] · [Driver fixture][driver] · [Original registration][registration] · [Round 2 requirements][round]

### Technical notes and results

The exact setup request is `verification/setups/concurrency-transfer-10/request.json`, case `t5-vertx-6112`. Both tasks, `rebuilt-inputs` and `landed-tests`, reached `builds`. The setup withheld neither. The diff added no regression test. The build used reconstructed `vertx-dependencies` and `vertx-codegen` 5.1.0-SNAPSHOT inputs, at `03669e5e384e` and `81dcd0f8d383` respectively. Their historical published snapshot bytes are unknown. The reconstruction selected `com.fasterxml.jackson.core:jackson-core:2.21.2` and `tools.jackson.core:jackson-core:3.1.2`. The receipt lists 38 runtime dependencies. The prior caller manifest has 36 entries including the module, after excluding three codegen artifacts with no staged location. Reuse that manifest in its recorded order for each side. The compile, observation and checker roles use `landed-tests` and Eclipse Temurin 21.0.13+9-LTS. [Setup request][request] · [Input lock][lock] · [Setup outcomes][setup] · [Build receipt][build] · [Rebuilt inputs][rebuilt] · [Caller classpath][classpath] · [Multi-release build descriptor][pom]

Bind the following archive entries by SHA-256. The plan also pins the corresponding `StripedLockFreePool$Node.class` entries, the two complete module archives and the JDK tree. The Java 21 multi-release entry requires its own loaded-class evidence. [Class and archive digests][first] · [Frozen role prerequisites][plan]

| Archive entry in `vertx-core-5.1.0-SNAPSHOT.jar` | Parent SHA-256 | Landing SHA-256 |
|---|---|---|
| `io/vertx/core/json/jackson/HybridJacksonPool$StripedLockFreePool.class` | `367117e1b69993e42a70d6b710ab694c4ebef9e132ffde2422338eaee6f9d06c` | `8c289bc6b0caf68deef8ab4a446367079b9b1ff97a869c84694098b6d187485a` |
| `META-INF/versions/21/io/vertx/core/json/jackson/v3/HybridJacksonPool$StripedLockFreePool.class` | `fab395547a889cae38eb4dd8bf1e8e3cb3ff1f8665ba4ec06f80d7456b20afa9` | `704458363db7a2a18047e2770c121a0e1b31503f5fdbda30476c2f1144f87a99` |

Direct construction exposes the stack without starting Vert.x. The singleton rows additionally check the path selected by the JSON codec and virtual-thread dispatch. Serial calls and the public occupancy readback suffice for their respective properties. The retained occupancy caller also reads the fourth head to corroborate the public result. A debugger-controlled child JVM is needed to establish the internal order of the eleven directed histories. A plain stress run can miss the failing interval on every attempt, and an acquire that always returns non-null can silently replace the lost recycler. A read-only chain walk after both calls distinguishes reachability from a cached size. [Codec entry][codec] · [Ordered caller expectations][caller] · [Java 21 atomic array contract][atomic] · [Java happens-before rules][jmm]

Before collecting new evidence, register four case-owned scenario classes in a `check` revision of the plan. Pin `route.scheduleCover` to the actual path and SHA-256 of `schedule-cover.json`, with the class, source digest, two actors, allowed strings and predictions of T5.7, T5.8, T5.24 and T5.25. Warm both paths and resolve the node fields on a throwaway pool, so the measured empty control can start empty. In one job run the existing finite caller and explore each question on each side’s same original archives. Require normal return of both actors as well as the registered terminal string. The independent checker must accept all required dependent orders. A parent counterexample must be found by that exploration and observed twice on the original parent. Record each witness schedule. Treat a refused operation or exhausted 20,000-run or time budget as open with the first stop, run and receipt. A setup or harness failure permits one diagnosed correction within the three-job limit. [Schedule-cover registration][sc] · [Assisted assessment][round]

Report the finite original-JVM observations, explorer counterexample and fixed-side SC cover with their scopes. Give T5.9 its own disposition. Separate any model witness or induction from those results. In `repaired-attempt.json`, record per claim and side the verdict against prediction, runs, transitions, instructions, terminals, replay, operations run whole, clock reads and first stop. Include elapsed time, peak memory, scenario and job-step lines, legs and cost. Charge the two bindings separately. Count Vert.x as the case that drove the repair.

For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

[pr]: https://github.com/eclipse-vertx/vert.x/pull/6112
[diff]: https://github.com/eclipse-vertx/vert.x/compare/bbcaea29509111af4e830d6f0635a40f24582312...064ee057242bae94eb9268b26045055a7ad179de
[pair]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/comparison.json
[index]: pr-vert-x-6112-16ba7ab77bc6-brief.routing.json
[routing]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/routing.json
[first]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/first-attempt.json
[plan]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/plan.json
[card]: ../../verification/experiments/concurrency-transfer-10/cards/t5-vertx-6112.md
[parent-push]: https://github.com/eclipse-vertx/vert.x/blob/bbcaea29509111af4e830d6f0635a40f24582312/vertx-core/src/main/java/io/vertx/core/json/jackson/HybridJacksonPool.java#L134-L151
[ordinary]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core/src/main/java/io/vertx/core/json/jackson/HybridJacksonPool.java#L117-L150
[v3]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core/src/main/java21/io/vertx/core/json/jackson/v3/HybridJacksonPool.java#L112-L145
[occupancy]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core/src/main/java/io/vertx/core/json/jackson/HybridJacksonPool.java#L84-L115
[observations]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json
[issue]: https://github.com/eclipse-vertx/vert.x/issues/6111
[backport]: https://github.com/eclipse-vertx/vert.x/pull/6114
[serialtest]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core/src/test/java/io/vertx/tests/json/jackson/HybridJacksonPoolTest.java
[test2]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core-java21-tests/src/test/java/io/vertx/tests/jacksonv2/HybridJacksonPoolTest.java
[test3]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core-java21-tests/src/test/java/io/vertx/tests/jacksonv3/HybridJacksonPoolTest.java
[lookup]: pr-vert-x-6112-16ba7ab77bc6-brief.earlier-work.json
[assets]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/public/caller
[review]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.md
[repair]: ../../verification/experiments/concurrency-transfer-10/repair.md
[driver]: ../../verification/experiments/concurrency-transfer-10/driver/PoolLink.java
[registration]: ../../verification/experiments/concurrency-transfer-10/registration.md
[round]: ../../verification/experiments/concurrency-transfer-10/round-2.md
[request]: ../../verification/setups/concurrency-transfer-10/request.json
[lock]: ../../verification/setups/concurrency-transfer-10/input-lock.json
[setup]: ../../verification/setups/concurrency-transfer-10/setup-record.json
[build]: ../../verification/readiness/receipts/456cc9f17411d487f25e48dba1d2e74621beb7748b841d3a370055f93c99b615.json
[rebuilt]: ../../verification/readiness/receipts/58d362942eea43e4ffd8f7d3052e9ebd99f642aa306e88dca5a8e39511f178cb.json
[classpath]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/public/runtime.json
[pom]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core/pom.xml
[codec]: https://github.com/eclipse-vertx/vert.x/blob/064ee057242bae94eb9268b26045055a7ad179de/vertx-core/src/main/java/io/vertx/core/json/jackson/JacksonCodec.java#L117
[caller]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/public/comparison.json
[atomic]: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReferenceArray.html
[jmm]: https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4.5
[sc]: ../project-proof.md#schedules-on-the-jvm
