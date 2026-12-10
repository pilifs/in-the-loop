# Proof scope for Commons Collections #701

After a second ordinary iterator removed one of three copies of `"k"`, the previously primed `reader.next()` returned `"k"` on both revisions. Both `size()` and `getCount("k")` were 2. When the owner removed one copy directly, the same reader call threw `ConcurrentModificationException` at the same owner state on both revisions. These are the registered remaining defect Q6 and its independent control Q5. [Q6 and Q5 on both JVMs](runs/20261210-043223-pr-commons-collect-7-review-a8c4c210/observations.json)

## Removing the two named groups

Each run inserted three red and two blue elements into a fresh `HashMultiSet<String>`. Both view orders removed red first, then blue. The caller read the total, each named count, emptiness and every array slot at each checkpoint.

| Revision and operation | After removing red | After removing blue |
|---|---|---|
| Parent, either view order (Q1, Q2) | `(5, 0, 2, false, [blue, blue, null, null, null])` | `(5, 0, 0, true, [null, null, null, null, null])` |
| Landing, either view order (Q1, Q2) | `(2, 0, 2, false, [blue, blue])` | `(0, 0, 0, true, [])` |
| Direct counted removal on either pin (Q3) | `(2, 0, 2, false, [blue, blue])` | `(0, 0, 0, true, [])` |

The selector guard contains exactly 0 and 1. The original job observed each once per revision and matched Q3 once per revision. For Q4, an entry-view writer removed the only group after priming the reader on three copies. On the parent, size/count was 3/0 and the reader returned `"k"`. On the landing, it was 0/0 and the reader threw `ConcurrentModificationException`. [JVM observations and loaded class hashes](runs/20261210-043223-pr-commons-collect-7-review-a8c4c210/observations.json) · [Registered guard, oracles and controls](plan-revisions/1.plan.json)

## Which evidence the jobs used

The generation commit `5cca2171aa78243871cf7a990c5a1937cbe06a54` supplied the caller, eight predictions and unchanged control histories. The domain worker reused them. The first successor bound the two separate Temurin 21.0.13+9-LTS compilations to `PublicCaller.class` SHA-256 `5e006b6c08da168e1ec8fc3d6151451052e337cbd015013abb219afeb37e6f8e` and bound each question's product classes to their uncompressed JAR member digests. The registration records the worker's sources and prior-answer exposure. [Original plan](plan-revisions/frozen.json) · [Successor and its predecessor](plan-revisions/1.json) · [Worker registration and compile costs](domain-registration.json)

The family setup supplied the parent `a70ffd614602fa07d2429d76f77abcd1816d0be9` and landing `e218502f9f82237404bbce8e8ba5f81ffb467198` modules. Both launch orders used that side's Collections JAR followed by Commons Codec 1.22.0. Its `landed-tests` receipt records 4,890 executed tests as setup evidence. The domain worker used the family setup record at repository commit `488391432d043cb9ccdf9afce012498db8c69c5c` and the neutral case input at `35423bec6425cf05dc49e3a4a5a2bf83446143bd`. All #701 behavior values above come from the new case caller. [Family setup record](../../../../../../../setups/first-attempt-evidence-hardening/setup-record.json) · [Original archives and classpaths](../../../../../../../experiments/first-attempt-evidence-hardening/inputs/collections-701.json) · [Executed classpaths](runs/20261210-043223-pr-commons-collect-7-review-a8c4c210/runtime.json)

The first project job `20261210-043223-pr-commons-collect-7-review-a8c4c210` ran once from `86e79edbc386b1195efd9cf1fdc6830203717f99`. It took 184.0 seconds elapsed, including 16.4 seconds of preparation, with 200.4 CPU seconds reported for the requested step. The six finite JVM histories matched on both sides. The source, step, charges and output hashes are in its original receipt. [First collector receipt](first-attempt/collector.json) · [First execution](runs/20261210-043223-pr-commons-collect-7-review-a8c4c210/execution.json)

The application change-plan job `20261210-043223-pr-commons-collect-7-review-98dc3401` ran once and cost 226.0 seconds elapsed and 248.4 CPU seconds for its requested step. It reverified the first job's measurement key and reused its observation file byte for byte. Its independent method-boundary reads established Q1–Q6. The change-plan caller matched the corresponding original `PublicCaller.class` on each side. The generic one-call probe came from `verification/experiments/java-pr-fast-follow/UpgradeProbe.java` at repository commit `d25c829b1a75ed64d7c441b4e7afbd1ad7965f8a`. [Paired change-plan results](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json) · [Q6 receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/d4d1888e647f92ffe49296b401a177a5fd83200cd829e9f45e6a8bcd31a2ba46.json) · [Q5 control](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/59b5f8f1f354c327e560ed64c6d280cde5c50a752d98f63e4cc573f5e10886e6.json) · [First attempts and costs](attempts.json)

## Packaged superclass and wider scope

Q7 and Q8 stop at the first archive lookup. The family receipt inventories one main JAR per revision. It supplies neither original `commons-collections4-4.6.0-SNAPSHOT-tests.jar` nor the member digest of `AbstractMultiSetTest.class`. The compile role consequently withheld both archive histories before either method table could be read. The packaged new Jupiter test, the two existing annotated declarations used as checks, and actual downstream test execution remain open. [Role admission](handoff.json) · [Original task receipt](../../../../../../../readiness/receipts/07b014260762a4dd60e31df3423d4a5c44e0a740905c5f5a7c23509e08c7d98e.json) · [Prepared classifier-task description](setup-draft/attached-test-jar.task.json)

The finite result covers these keys, multiplicities, receivers, view orders, single-thread histories and pinned JVM. Other multiplicities, multiset implementations, thread schedules, JVMs and a strict symbolic proof are separate open obligations.

The first publication request stopped while reopening the landed main-JAR inventory from the family setup. Both original inventories were recovered into the ignored setup-output cache from the offline round. Their byte counts and SHA-256 digests matched the original collector receipt and their contents matched the handoff. The recovery used the existing proof receipts. [First publication stop](first-publication-stop.json) · [Delivery receipts](publication-receipts.json)
