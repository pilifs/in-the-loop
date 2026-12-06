# Concurrent Java proof coverage

The first phase examines whether a proof receipt accounts for every actor it admits. The numbered ticket and map checks can now emit a graph and reopen it against the original compiled method and JDK. The second traversal derives the enabled actors independently and checks state identity, every terminal observation and each instruction of the recorded witnesses. Both traversals use the same bytecode instruction semantics and JDK-wrapper contract. The public reader checks the registered serial and overlapping calls against the original-JVM controls. [Library method and replay command](../../lib/README.md#bounded-schedule-coverage)

## Starting evidence

At `722522c5ad96`, the ticket reader accepted a copy of an authentic receipt with the entire overlap run removed. The seat reader accepted an empty two-worker corpus. The two calls used the original source locks and left the original receipts intact. The repaired record readers identify the missing overlap order and the first missing seat case, two distinct seats with one call per actor. [First attempts and input digests](../../verification/experiments/concurrency-proof-library/first-read.json) · [Results with the same changed receipts](../../verification/experiments/concurrency-proof-library/publication-controls.json)

The original fixture jobs accounted for 14 registered claims. The compiled schedule checks established eleven and refuted two. The fourteenth has an original-JVM counterexample on the named-seat fixture. The first new seat job completed its two- and three-worker corpora and replayed the witness. Its readback expected one field where the observation contains both result and exception. The corrected baseline read back `[0, null]` at selector 12 on the same implementation. [Commissioning receipts](../../verification/experiments/concurrency-proof-library/commissioning-receipts.json)

The first frontier jobs retained two further stops. Two JVMs running the pinned disassembler printed a HotSpot performance-counter warning into one listing. Exact comparison correctly refused those bytes. The corrected launcher suppresses that diagnostic and still checks the original class, JDK image and complete listing. The first seat producer passed a Python tuple to a check of the JSON call-count vector. Its corrected producer constructs the registered list before checking and serializing it.

All three corrected jobs passed and reproduced all 14 registered verdicts. Across 21 invocation-order and alias configurations, fresh processes rebuilt the subjects and checked **8,293 states and 14,118 enabled actor transitions**. Removing a runnable worker's edge and recomputing the certificate digest was refused at state 2, worker 1, before that worker's invocation. Ten commissioning jobs settled in total, including four failed first attempts. [Ticket receipts](../../verification/experiments/concurrency-proof-library/runs/qualified-repeat/342/summary.json) · [Map receipts](../../verification/experiments/concurrency-proof-library/runs/qualified-repeat/343/summary.json) · [Deleted edge](../../verification/experiments/concurrency-proof-library/runs/qualified-repeat/342/missing-successor.json)

| Final numbered job | What its fresh process checked | Job step time | Peak memory |
|---|---|---:|---:|
| 342 · tickets | 9 configurations, 2,715 states, 4,442 enabled transitions, and a rehashed missing-edge certificate | 13.098 s | 217.7 MiB |
| 343 · map reservations | 12 configurations, 5,578 states, 9,676 enabled transitions, and same-key and distinct-key JVM readbacks | 12.497 s | 217.5 MiB |
| 344 · seats | 12 two-worker cases, 3 three-worker cases, 36 JVM histories and the original named-seat JVM counterexample | 8.048 s | 206.2 MiB |

For two workers making two calls each to seats sharing one ordered log, both sound strategies visited 4,003 distinct machine states and preserved all 206 observable outcomes. Exhaustive search explored 6,186 edges in 0.063587 s. Identity-aware reduction explored 4,002 and justified pruning 2,184 in 0.042090 s. Both measurements peaked at 54,256 KiB. The wrong by-name rule lost 136 outcomes. The baseline repeat took 0.026803 s exhaustive and 0.039383 s reduced on that same case, so the relative timing changed between runs. [Final two-worker costs](../../examples/344-seat-schedule-reduction/records/schedule-reduction/2-workers/26f0e88f8b0c95f2b9d0/result.json) · [Three-worker costs](../../examples/344-seat-schedule-reduction/records/schedule-reduction/3-workers/16182780408fa8f0f3f7/result.json)

Run `python3 verification/experiments/concurrency-proof-library/commission.py --read-results` to verify the receipt digests and recover the per-job counts. A 46-file copy containing the reader, sealed receipts and recorded outputs reproduced the same table in a directory without Git or a runner. The seat records distinguish unique machine states from visited search nodes, which also contain the sleep set. They report enabled, explored and justified-pruned edges, terminal classes, wall time and peak resident memory. The deliberately incorrect by-name comparison has its own outcomes. Its pruning contributes zero to the justified count.

The command `python3 examples/tools/build.py --plan 343 --task history-split` exposes the original class and JDK image digests, scope, recorded observations and frontier counts. The commissioning jobs use the following command for a fresh-process check of the ticket-method certificate. The manifests give the corresponding jobs for the other cases. [Original jobs](../../verification/experiments/concurrency-proof-library/baseline.manifest.json) · [Final verification jobs](../../verification/experiments/concurrency-proof-library/frontier-repeat.manifest.json)

```sh
python3 examples/tools/build.py 342 --monitor-histories tickets-method --check-frontier \
  examples/342-two-thread-tickets/records/monitor-histories/tickets-method/805cc97ee8fe5f269f94/result.json
```

## Which claim each gate covers

| Gate | Disposition and scope |
|---|---|
| Ticket issuance, example 342 | **Established** for the protected methods within two fixed workers, one invocation per worker and SC execution. **Refuted** for the overlapping split operation. Both serial orders meet their registered property. |
| Map reservations, example 343 | **Established** for whole-method exclusion, final size and distinct keys. **Refuted** for the split operation on the same key. Both callers can succeed while only one owner is stored. The bounded check binds the JDK wrapper mutex and private delegate. |
| Seat reduction, example 344 | **Established** for the registered alias and shared-log cases. The two-worker JVM controls cover 36 histories. Three-worker support covers one call per worker. Its exhaustive, identity-aware and sequential results have 90 distinct-seat, 198 aliased-seat and 342 shared-log outcomes. JVM witnesses for the three-worker corpus remain **open**. The by-name reduction is **refuted**. |
| Platform startup, example 391 | **Open** from the three original public entries at `Thread.<init>()V`. Under successful construction the two protected cases are **established**, and the mixed-lock case is **refuted**. The pre-start and conditional claims have separate registrations. The eight JVM controls include absent, stored-null and removed parent bindings and a throwing `childValue`. [Registrations and original receipts](../../verification/experiments/concurrency-proof-library/startup-registration.json) |
| Three-worker duty mask, example 402 | The earlier fixture checked six atomic orders and 90 split orders. The split included 48 zero observations at the third commit. Bringing the original three-worker assertion through the new shared frontier remains **open**. [Original measurement](../../verification/receiver-discovery/deeper/opening/schedule/schedules/measurement.json) |
| Exception unwinding, opposite-order locks, reentrancy and a runnable third actor | **Open** on new compiled fixtures. The library's small graph controls distinguish disabled actions, live peers, normal exits and exceptional exits. They establish properties of the coverage verifier. [Verifier controls](../../lib/python/test_proof_coverage.py) |
| Java memory model and reference-array atomics | The monitor receipts cover bounded SC schedules. Example 650 exercises individual reference-array operations on one thread. The multi-actor atomic cover, release/acquire publication proof, plain-field store-buffer control and race-freedom argument remain **open**. [Java happens-before rules](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4.5) · [VarHandle access modes](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/VarHandle.html) |
| Jackson Core #1825 | **Open** for the repaired caller's bounded SC property and bytecode-linked arbitrary-history induction. Round 1 stopped at setup handoff. The recovered inputs support a separate assessment of the repaired caller and serial controls on both pins. [Original scope](../../verification/experiments/concurrency-proof-library/round-1/jackson.md) · [Recovered setup](../../verification/setups/pr-jackson-core-1825-c5af6af50249/setup-record.md) |
| Kafka #24425 | The earlier bounded model established six invariants, with six original-JVM readbacks per revision. Round 1 refused the observation as submitted. The Java-to-model assessment stopped under VF-061. Its callback correspondence remains **open** with no repeat. [Round dispositions](rounds/in-the-loop-concurrency-proof-library/1/results/db8daaec8f9a931e14111b5d9e3abb470ee41fc3871881c4e8bb12c5397a95dd.md) |
| Reactor #3707 and subsequent transfers | **Open**. The disclosed Reactor artifacts have not been opened for this campaign. Freeze the shared implementation and its admitted signatures before the first attempt. The Kafka deadline, Netty timer, Spring permit and lz4 cold-loader extensions depend on the observed blocker. |

## Independent selector coverage

Example 341 reuses the same exact-membership check with a domain derived independently from the UTF-8 oracle. For each claim the recheck opens its measured registration, collector packet, classpath, checker output for every leaf and historical four-byte proof. It then unions only the decisions on the original binding. [Machine-readable coverage](../../verification/experiments/concurrency-proof-library/utf8-cover.json) · [Recheck command implementation](../../verification/experiments/concurrency-proof-library/utf8_cover.py)

| Original claim | Strictly decided out of 5,578 | First open selector |
|---|---:|---:|
| Stream text | 98 | 14 |
| Stream repeated EOF | 98 | 18 |
| BOM text | 46 | 14 |
| BOM repeated EOF | 46 | 14 |
| Per-chunk repeated EOF | 3,530 | 3,530 |

Deleting an authentic singleton exposed selector 4. Replacing a passed one-selector interval with another passed interval kept the apparent count but exposed the missing interval `[0, 1)`. Using the text evidence for the EOF question failed the original claim binding. All five broader strict obligations remain open.

## What round 1 returned

The sealed round qualified **zero compiled upstream transitions**. Jackson stopped while handing its setup to the proof worker. Kafka's earlier protocol review was refused as an observation on the named landed line. Its Java callback worker stopped under VF-061. Both worker views recorded exposure. The denominator is three memberships on two comparisons, with two blocked and one refused. The historical Kafka protocol and JVM measurements retain their earlier scope. The callback assessment stays closed to retry. [Sealed outcomes and provenance](rounds/in-the-loop-concurrency-proof-library/1/results/db8daaec8f9a931e14111b5d9e3abb470ee41fc3871881c4e8bb12c5397a95dd.md)

The missing Jackson setup handoff can now be reconstructed from the collected jobs. The pin, BOM rebuild, caller-runtime builds and landed-test jobs all passed. The readiness receipt counts 24 tests. Both pinned revisions have an offline-built runtime closure. Both use the reconstructed `jackson-base:3.3.1-SNAPSHOT` input from `jackson-bom@7643214f68f5`. The pins identify the commits by object ID. The setup recorded an unsigned parent and lacked the key for the fix's signature. The generated record assigns the compile, observation and checker roles to the runtime build and the upstream-test role to the test receipt. This recovery supplies inputs for a separate reassessment. [Recovered setup record](../../verification/setups/pr-jackson-core-1825-c5af6af50249/setup-record.md)

The next operation to qualify is the identity-sensitive read or update of one exact `Object[]` cell through a reference-array VarHandle. The repaired caller's callback boundary and arbitrary-history property remain open. The first round stopped before it could locate an unmatched instruction in that caller.

## Reference-array operations on the pinned JDK

Example 650 registers fourteen observations of a single caller, a mutation that redirects an exchange to another array at the same index, and an independent weak-CAS question. The original JVM returned the expected values on all fourteen selectors. The mutation changed only selector 4, from 201 to 12. At selector 9 a narrowed return cast threw after the exchange and the caller saw the new cell. The first driver attempt stopped before either JVM started. Its original records and the successful readback are both available. [Caller, oracle and first attempt](../../examples/650-reference-array-atomics/README.md)

The native engine binds `MethodHandles.arrayElementVarHandle(Object[].class)` to sixteen bootstrap classes on Temurin 21.0.13+9. In that image the reference-array accessor calls `Unsafe.compareAndSetReference` at PC 67, `Unsafe.getAndSetReference` at PC 57 and `Unsafe.getReferenceVolatile` at PC 45. The compiler's invocation descriptor supplies the coordinate and result types. The proof trusts the admitted VM primitives and checks the single thread's reference identities, cell update and exceptional return. Cross-thread ordering, callback interference and arbitrary operation histories require additional evidence. [Frozen signatures and implementation digests](../../verification/experiments/concurrency-proof-library/round-2/signatures.json) · [Library method](../../lib/README.md#bounded-schedule-coverage)

The baseline strict job stopped at the factory in `Cells.<clinit>` after 1.804 seconds. The new checker established the original property, refuted the redirected exchange at selector 4 with a JVM replay, and matched the registered refusal at `Cells.weakControl` bytecode 18. The three numbered tasks took 4.410 seconds together. The respective jobs used 112.1 and 145.5 MiB peak for their execution steps, and built their checkers in 209.430 and 193.889 seconds. The old and new positive tasks bind identical caller bytecode, classpath and JDK. The second job's final reporting command could not find `rg` and exited 127. Its collector kept all 43 outputs. The independent reader reopens both original job receipts and verifies each collected file by digest. [Numbered results](../../examples/650-reference-array-atomics/README.md) · [Collector index](../../verification/experiments/concurrency-proof-library/round-2/atomic-jobs.json)

Run `python3 verification/experiments/concurrency-proof-library/commission.py --read-atomics` to recover the per-claim outcomes, JVM values, classpath bindings, witness and costs from the sealed evidence.

## Stopping point

**The bounded fixture coverage gate is established. The upstream product gate is open.** Round 1 returned the three dispositions above. The Kafka callback hold, Jackson's bounded and arbitrary-history obligations, Java memory-model qualification and the frozen Reactor transfer remain recorded separately. [Round 1 declaration](rounds/in-the-loop-concurrency-proof-library/1/declaration.json)
