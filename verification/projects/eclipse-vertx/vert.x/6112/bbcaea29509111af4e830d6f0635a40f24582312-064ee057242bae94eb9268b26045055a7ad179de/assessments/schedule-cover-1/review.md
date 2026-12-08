# Proof Workflow review

Can a pop strand a previously pooled recycler? Check every sequentially consistent schedule of one release and one acquire on a single stripe, on the ordinary Jackson 2 implementation and the Java 21 Jackson 3 implementation. Compare occupied and empty initial stacks. Keep the directed public observations and the separate Java memory-model question.

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T5.10` · An occupied fourth physical stripe can be missing from the public occupancy of a pool constructed for three stripes on both revisions. Both revisions returned `calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R`. [Claim](#remaining-defect--t510) · [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json) · candidate [`RC-a78e457f72`](../../../../../../../review-candidates.md#rc-a78e457f72)
- `T5.22` · On the Java 21 Jackson 3 pool, as on the ordinary one, a pool constructed for three stripes leaves a recycler in its fourth stack out of size() and stackStats() on both revisions. Both revisions returned `calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R`. [Claim](#remaining-defect--t522) · [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json) · candidate [`RC-f549d8559b`](../../../../../../../review-candidates.md#rc-f549d8559b)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** First stop, `memory`: no route of this assessment derives a happens-before order. The schedule explorer runs the original classes under sequential consistency only, and the first review's read-source route refused the pool's receiver. Under sequential consistency, in the 28 explored runs of T5.7 on this revision, the release stored its new node's link before each of its compare-and-sets of the head array in no run, and the acquire read that link before its store in 12 run(s). The sites of those accesses, as executed, are in the record. That binds the plain store, the publishing compare-and-set and the plain read to instructions of the original methods; it is no evidence under the Java memory model, and the qualification stays open on this revision.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: vertx-dependencies at 03669e5e384e (5.1.0-SNAPSHOT), vertx-codegen at 81dcd0f8d383 (5.1.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6ad8b2673e7d (receipt 58d362942eea). [Setup receipt](../../../../../../../readiness/receipts/456cc9f17411d487f25e48dba1d2e74621beb7748b841d3a370055f93c99b615.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-vert-x-6112-16ba7ab77bc6-brief`), 2026-12-08T22:17:16Z: Registers the schedule questions of this reassessment before any job: route.scheduleCover pins schedule-cover.json, which names four case-owned scenario classes by digest (T5.7 and T5.24 on the ordinary pool class, T5.8 and T5.25 on the Java 21 class), their allowed observations and each side's prediction, as the plan's claims already state them. It also registers what the job step reads from every explored run (where the release stored its node's link, where it published the node and what the acquire read of it), two controls of T5.7's and of T5.8's evidence that decide no row (the checker on records with one order removed, and the claim's scenario followed by two more public acquires), how the pool class is bound to the registered archive members, and that T5.9 stays an open memory-model row. route.asset moves from the sealed first review's public folder to this assessment's own, which holds byte-for-byte copies of the first review's caller, comparison and deployment files. Why: Round 2 asks what the schedule explorer, as landed, establishes on the card's property, registered before its job. The claims, their allowed observations and each side's verdict prediction are unchanged from the plan as generated; this revision binds them to the scenario sources that will run. The first review's folder is sealed, so the job's public asset has to be a folder of this assessment. Capped trials of each scenario on the setup's cached archives, which are not evidence, were used to see that the scenarios run and to state the predictions of the link-order check. Changes: check, observation. [Record](plan-revisions/1.json)

## Maintainer input

- Does the project intend occupancy on a non-power-of-two stripe count to include the fourth physical stack?

**Parent `bbcaea295091`.** The original JVM observation was `{"return": "initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"}`.

**Landed revision `064ee057242b`.** The original JVM observation was `{"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];Q@49;Q-returned;P@73;P-returned"}`.

[Landed comparison](https://github.com/eclipse-vertx/vert.x/compare/bbcaea29509111af4e830d6f0635a40f24582312...064ee057242bae94eb9268b26045055a7ad179de) · [Submitted PR](https://github.com/eclipse-vertx/vert.x/pull/6112) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T5.1

The parent can lose A from a one-stripe pool. The fix keeps A at the head after the competing acquire returns B.

Stop the release of B just after it publishes the new head. Let the racing acquire return, then finish the release. Walk the quiescent chain and acquire again. Schedule: P runs to index 30 and to the ifeq after its compare-and-set and is held there; Q runs from its entry to 40, to 49 and to its return; P runs through its success branch to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

Only B was acquired during the overlap. A correct stack must still contain A. A link written to an already popped B cannot reinstall A in the head array.

Falsifier — On the witnessed schedule the racing result differs from B, or the true chain or public drain differs from the predicted side. A schedule not seen as scripted gives unobserved(...) and cannot establish the row.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Variation · T5.2

Both revisions preserve A when the publisher completes its call before the competing actor pops B.

Use T5.1 through the identical successful publication stop. Reverse only the order in which the two actors run to return after it. Resume the releasing actor to return, then let the acquiring actor run to return. Schedule: P runs to index 30 and to the ifeq after its compare-and-set, the same stop as T5.1, then through its success branch to its return while Q stands at its entry; Q then runs to 40, to 49 and to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

The previous head A is linked by the time this acquire reads the published head on both sides. B must be first, then A.

Falsifier — With the specified reversal either side fails to return B, leaves a chain other than [A], or drains a different identity.

Independent control — T5.4

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];P@67;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];P@73;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.3

Without overlap, pushing B onto A gives B first and A next on both revisions.

Release B to return, then invoke acquire. Acquire again immediately on the same receiver. Use only public calls. P and Q are threads that are running and waiting before the pool is made; Q is let go after P's thread has ended (order=P-returned,Q-called).

A stack last given B returns B exactly once before the older A.

Falsifier — Either side returns identities other than B then A.

Independent control — T5.4

- **parent** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.4

Acquiring before the release gives A first and leaves B as the sole reachable recycler on both revisions.

Acquire to return while only A is pooled, then release B to return. Acquire again on the same receiver. Use only public calls. P and Q are threads that are running and waiting before the pool is made; P is let go after Q's thread has ended (order=Q-returned,P-called).

A and B are the only recyclers in the fixture and each is the sole available entry at one of the two acquires.

Falsifier — Either side returns identities other than A then B.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.5

Publishing into an empty stack leaves no older recycler to strand on either revision.

Keep A checked out by omitting its priming release. Otherwise use the same successful publication stop and actor order as T5.1. Walk and drain. Schedule and readback as in T5.1; the walk before the actors are let go gives initial=[].

B is the only recycler ever released in this history. After its removal the next acquire must allocate.

Falsifier — Either side returns something other than B, shows a reachable node after the race, or reuses a known identity for the drain.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@70[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Challenge · T5.6

After a failed push CAS and retry, neither revision resurrects the A that the other actor acquired.

Hold the pusher after reading head A but before its first CAS. Let the acquire pop A to return. Resume the pusher, confirm its CAS expecting A failed and it retried on empty. Drain with two further public acquires. Schedule: P runs to index 30 and is held with A's node as the head it will compare against; Q runs from its entry to 40, to 49 and to its return; P runs to the ifeq after its compare-and-set (the head cell is then empty), to 74 (the comparison failed), to 30 again (the head read again, empty), to the ifeq after its second compare-and-set, through its success branch and to its return. The chain is walked before the two drains.

The retry must use the current empty head as the predecessor. B is the only remaining pooled identity. A cannot be returned again without a release.

Falsifier — The first acquire is not A, the drain differs from B, or the extra drain yields a known identity.

Independent control — T5.4

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@64[head=empty,link=null];P@74;P@30[head=empty,expects=null];P@64[head=B,link=null];P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@70[head=empty,link=A];P@74;P@30[head=empty,expects=null];P@70[head=B,link=null];P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Formal obligation · T5.7

Across every schedule of the ordinary Jackson 2 occupied-stack history, Q and the reachable stack together retain A and B exactly once on the fix. The parent admits a history in which Q returns B and A is stranded.

Use the ordinary Jackson 2 compiled pool and Node, one stripe initially holding A, with B checked out. Run P and Q from entry without a scheduling gate. Read Q and walk the actual quiescent chain in head-to-tail order.

If Q takes A first, P leaves B. If P pushes B before Q takes it, Q leaves A. The parent can publish B, let Q take it with a null link, then write the link after A has become unreachable. The serial histories, corresponding empty-stack control and public drain give independent readbacks.

Falsifier — Any disallowed fix terminal refutes conservation. A complete checked parent cover without loss refutes the parent prediction. A replay that does not reproduce a loss, missing enabled order, wrong original provider or refused operation cannot establish the paired result.

Independent control — T5.24

- **parent** · schedule counterexample · matched. A schedule of 2 actor(s) of `BothRecyclersKeptByReleaseAndAcquire` under sequential consistency: 28 run(s), 6984 transitions, 19345 instructions of the original classes ends in `acquired=B chain=[]` (complete), outside the allowed observations. The explorer found it and ran it a second time on the original classes (204 transitions, run 1). Predicted: refuted. Original archive SHA-256 `7ed38a615b67da48acbcd3314ae460ebd78d4419b08c7d960135ebe496534e34`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.7/parent/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.7/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `BothRecyclersKeptByReleaseAndAcquire` under sequential consistency: 10 run(s), 2553 transitions, 7072 instructions of the original classes ends in an allowed observation (`acquired=B chain=[A]`, `acquired=A chain=[B]`). Predicted: established. Original archive SHA-256 `9928b26cdfc9aafb0376983fcaff655803d9a39b1a7de7dcccf626677bf2c3d3`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.7/fix/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.7/fix/receipt.json)

### Second binding · T5.8

Across every schedule of the Java 21 Jackson 3 occupied-stack history, Q and the reachable stack together retain A and B exactly once on the fix. The parent admits a history in which Q returns B and A is stranded.

Use the Java 21 Jackson 3 compiled pool and Node, one stripe initially holding A, with B checked out. Run P and Q from entry without a scheduling gate. Read Q and walk the actual quiescent chain in head-to-tail order.

If Q takes A first, P leaves B. If P pushes B before Q takes it, Q leaves A. The parent can publish B, let Q take it with a null link, then write the link after A has become unreachable. The serial histories, corresponding empty-stack control and public drain give independent readbacks.

Falsifier — Any disallowed fix terminal refutes conservation. A complete checked parent cover without loss refutes the parent prediction. A replay that does not reproduce a loss, missing enabled order, wrong original provider or refused operation cannot establish the paired result.

Independent control — T5.25

- **parent** · schedule counterexample · matched. A schedule of 2 actor(s) of `BothRecyclersKeptByReleaseAndAcquireJava21` under sequential consistency: 28 run(s), 6984 transitions, 19345 instructions of the original classes ends in `acquired=B chain=[]` (complete), outside the allowed observations. The explorer found it and ran it a second time on the original classes (204 transitions, run 1). Predicted: refuted. Original archive SHA-256 `7ed38a615b67da48acbcd3314ae460ebd78d4419b08c7d960135ebe496534e34`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.8/parent/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.8/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `BothRecyclersKeptByReleaseAndAcquireJava21` under sequential consistency: 10 run(s), 2553 transitions, 7072 instructions of the original classes ends in an allowed observation (`acquired=B chain=[A]`, `acquired=A chain=[B]`). Predicted: established. Original archive SHA-256 `9928b26cdfc9aafb0376983fcaff655803d9a39b1a7de7dcccf626677bf2c3d3`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.8/fix/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.8/fix/receipt.json)

### Memory-model qualification · T5.9

The parent can publish B without its link to A. On the fix the successful CAS that publishes B makes the prior plain link store visible to an acquire that reads that head.

Original ordinary pool, one stripe, one pre-existing release actor and one acquire actor, safely initialized with A. Apply the JMM to the actual AtomicReferenceArray and node access sites, including failed CAS and retry. No added synchronizes-with edge between product operations.

Program order before the release CAS, its publication to an acquire read of that head, and program order before the plain link read give a happens-before chain on the fix. The parent places its store after publication. Quiescent readback uses both completed actors.

Falsifier — A legal original fix execution satisfying this domain can observe the default predecessor after acquiring that published head, or the needed JDK/field binding cannot justify the claimed happens-before edge. An unsupported qualification leaves the result open.

Independent control — T5.3

- **parent** · open · open. First stop, `memory`: no route of this assessment derives a happens-before order. The schedule explorer runs the original classes under sequential consistency only, and the first review's read-source route refused the pool's receiver. Under sequential consistency, in the 28 explored runs of T5.7 on this revision, the release stored its new node's link before each of its compare-and-sets of the head array in no run, and the acquire read that link before its store in 12 run(s). The sites of those accesses, as executed, are in the record. That binds the plain store, the publishing compare-and-set and the plain read to instructions of the original methods; it is no evidence under the Java memory model, and the qualification stays open on this revision. [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/memory-model-open.json)
- **fix** · open · open. First stop, `memory`: no route of this assessment derives a happens-before order. The schedule explorer runs the original classes under sequential consistency only, and the first review's read-source route refused the pool's receiver. Under sequential consistency, in the 10 explored runs of T5.7 on this revision, the release stored its new node's link before each of its compare-and-sets of the head array in every run, and the acquire read that link before its store in 0 run(s). The sites of those accesses, as executed, are in the record. That binds the plain store, the publishing compare-and-set and the plain read to instructions of the original methods; it is no evidence under the Java memory model, and the qualification stays open on this revision. [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/memory-model-open.json)

### Remaining defect · T5.10

An occupied fourth physical stripe can be missing from the public occupancy of a pool constructed for three stripes on both revisions.

Use the positively calibrated worker from T5.11 on a fresh StripedLockFreePool(3). Acquire one fresh R, release it, read size and stackStats in that order, then acquire again on the same worker. No concurrent calls. fourth-stripe= is the recycler held by the head of the fourth stack (cell 48 of the head array), read by reflection when the occupancy is read; calibration= is the stackStats() of the separate four-stripe pool that selected the worker.

The same four-way mask lets this worker store R at physical slot 48. Reading back that exact R independently establishes one pooled recycler at the snapshot. The statistics visit the first three stripe positions.

Falsifier — Either size includes R, the stats show that occupied stripe, or the readback fails to return R on the calibrated worker.

Independent control — T5.11

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.11

For four requested stripes the public statistics include a recycler in the fourth stripe on both revisions.

On the selected worker and fresh StripedLockFreePool(4), acquire a fresh R, release it, read size then stackStats, then acquire on that worker. Select the worker by positive fourth-stripe calibration before the measured history. fourth-stripe= and calibration= as in T5.10.

There is exactly one release and no intervening acquire. Fourth-stripe selection and the identity drain establish the occupied slot and count.

Falsifier — After positive calibration either revision reports another size or ordered occupancy vector, or drains a different recycler.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Second binding · T5.12

On the Java 21 Jackson 3 pool the parent loses A when an acquire takes B between the release's compare-and-set and its link store, and the landing keeps A at the head.

T5.1's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

Only B was acquired during the overlap. A correct stack must still contain A. A link written to an already popped B cannot reinstall A in the head array. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — On the witnessed schedule the racing result differs from B, or the true chain or public drain differs from the predicted side. A schedule not seen as scripted gives unobserved(...) and cannot establish the row. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Variation · T5.13

On the Java 21 Jackson 3 pool both revisions keep A when the release returns before the acquire starts from the same stop.

T5.2's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

The previous head A is linked by the time this acquire reads the published head on both sides. B must be first, then A. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — With the specified reversal either side fails to return B, leaves a chain other than [A], or drains a different identity. Or the measured provider is the ordinary class.

Independent control — T5.15

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];P@67;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];P@73;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.14

On the Java 21 Jackson 3 pool a completed release of B onto A gives B then A on both revisions.

T5.3's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

A stack last given B returns B exactly once before the older A. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — Either side returns identities other than B then A. Or the measured provider is the ordinary class.

Independent control — T5.15

- **parent** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.15

On the Java 21 Jackson 3 pool an acquire completed before the release gives A then B on both revisions.

T5.4's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

A and B are the only recyclers in the fixture and each is the sole available entry at one of the two acquires. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — Either side returns identities other than A then B. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.16

On the Java 21 Jackson 3 pool publishing into an empty stack strands nothing on either revision.

T5.5's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

B is the only recycler ever released in this history. After its removal the next acquire must allocate. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — Either side returns something other than B, shows a reachable node after the race, or reuses a known identity for the drain. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@70[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Challenge · T5.17

On the Java 21 Jackson 3 pool a release whose first compare-and-set fails retries on the empty head and does not hand A out again on either revision.

T5.6's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

The retry must use the current empty head as the predecessor. B is the only remaining pooled identity. A cannot be returned again without a release. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — The first acquire is not A, the drain differs from B, or the extra drain yields a known identity. Or the measured provider is the ordinary class.

Independent control — T5.15

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@64[head=empty,link=null];P@74;P@30[head=empty,expects=null];P@64[head=B,link=null];P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@70[head=empty,link=A];P@74;P@30[head=empty,expects=null];P@70[head=B,link=null];P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Challenge · T5.18

An acquire that read A as head before a whole release of B fails its compare-and-set, reads the head again and returns B, and A stays in the stack, on both revisions.

Fresh StripedLockFreePool(1) holding A, B checked out, P and Q as in T5.1. Schedule: Q runs to index 40 and is held with A's node as the head it will compare against; P runs from its entry through 30, the ifeq after its compare-and-set and its success branch to its return; Q runs to 59 (its comparison failed, the head cell holds B), to 40 again (B's node read as head, linked to A), to 49 and to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

Q's compare-and-set expects A's node and the head cell holds B's node, which no release reuses, so it must fail on both revisions; the second round reads a head whose release has returned, so its link is stored on both. This is the one branch of acquirePooled no other row takes.

Falsifier — With the schedule seen: Q returns A or a fresh recycler, Q's first comparison is not seen to fail, the chain is not [A], or the drain is not A, on either pin.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=Q@40[head=A,expects=A,link=null];P@30[head=A,expects=A];P@64[head=B,link=null];P@67;P-returned;Q@59[head=B];Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=Q@40[head=A,expects=A,link=null];P@30[head=A,expects=A];P@70[head=B,link=A];P@73;P-returned;Q@59[head=B];Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Variation · T5.19

When the acquire has read the newly published B as head but reads B's link only after the release has returned, both revisions keep A: on the parent the loss needs the link read at index 40 to come before the link store at index 70, not merely the head read to fall inside the window.

T5.1's fixture and stop. Schedule: P runs to index 30 and to the ifeq after its compare-and-set and is held; Q runs from its entry to 40 and is held there, B's node read as head and its link about to be read; P runs through its success branch to its return; the link is read again through the debugger while Q still stands at 40; Q runs to 49 and to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

Q's compare-and-set installs whatever its getfield at index 40 reads. With P's thread ended the link holds A on both revisions under sequential consistency, so Q installs A's node as head. T5.1 differs from this row only in which side of P's store that one read falls on.

Falsifier — With the schedule seen: on either pin the link read while Q is held after P's return is not A, Q returns another recycler than B, the chain is not [A] or the drain is not A. On the parent the row says nothing about executions the Java memory model permits beyond sequential consistency.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];P@67;P-returned;Q-held@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];P@73;P-returned;Q-held@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Caller consequence · T5.20

Through the shipped singleton HybridJacksonPool.getInstance() on a virtual thread the parent loses A under T5.1's schedule and the landing keeps it.

A second JVM. One virtual thread V calls getInstance().acquirePooled() twice (A, B) and releasePooled(A), so every call of V selects one stack of the singleton's striped pool, whose stripe count is the JVM's processor count. The platform thread P calls getInstance().releasePooled(B) once. Schedule: P runs to index 30 of the striped pool's releasePooled and to the ifeq after its compare-and-set and is held; the first JVM tells V, V acquires once and says so (V-acquired); P runs through its success branch to its return. V then walks the stack B was released to and acquires again. entry= gives the entry, the kind of the acquiring thread and the simple class name of A.

On a virtual thread the singleton delegates acquire and release to one StripedLockFreePool, and a recycler is released to the stack it was acquired from, so the stack and the two methods are those of T5.1 with another stripe count and another way of selecting the stripe. The walk and the drain are independent of V's racing acquire.

Falsifier — With the schedule seen: the acquiring thread is not virtual or A is not the striped pool's recycler class; on the parent the chain is not empty or the drain is not fresh; on the landing the chain is not [A] or the drain is not A; on either pin V's racing acquire is not B.

Independent control — T5.21

- **parent** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];V-acquired;P@67;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];V-acquired;P@73;P-returned"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.21

Through the shipped singleton on a virtual thread, a release of B that has returned before the next acquire gives B then A on both revisions.

One JVM, public calls only. V and P as in T5.20: V acquires A and B and releases A; P releases B and its thread ends; V then acquires twice.

Two completed releases to one stack make the last released recycler the first available. V makes all acquires, so they select the stack B was released to.

Falsifier — Either pin returns other identities than B then A, the acquiring thread is not virtual, or A is not the striped pool's recycler class.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|acquire=B|drain=A|order=P-returned,V-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|acquire=B|drain=A|order=P-returned,V-called"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Remaining defect · T5.22

On the Java 21 Jackson 3 pool, as on the ordinary one, a pool constructed for three stripes leaves a recycler in its fourth stack out of size() and stackStats() on both revisions.

T5.10's history on the Java 21 binding, on a worker calibrated on that binding's own four-stripe pool. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

The Java 21 class has the same constructor, selection mask and stackSizes() as the ordinary class: three requested stripes round up to four stacks, and the occupancy scan visits the first three. The drain independently recovers the one released recycler.

Falsifier — On the calibrated worker either pin's size includes R, its stats show the occupied stack, the fourth stack's head does not hold R, or the drain is not R. Or the measured provider is the ordinary class.

Independent control — T5.23

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.23

On the Java 21 Jackson 3 pool the public occupancy of a four-stripe pool includes a recycler in the fourth stack on both revisions.

T5.11's history on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

There is exactly one release and no intervening acquire. Fourth-stripe selection and the identity drain establish the occupied slot and count.

Falsifier — After positive calibration either revision reports another size or ordered occupancy vector, or drains a different recycler. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/observations.json)

### Control · T5.24

Across every SC schedule on the ordinary Jackson 2 pool starting empty, Q obtains a fresh recycler and B remains, or Q obtains B and the stack is empty, on both revisions.

From T5.7, omit only the priming release of A. Keep A checked out throughout. Use a fresh pool, the same two original methods and starting actors, and the same observer. Explore every order on the ordinary Jackson 2 pool.

There is no older node to strand. An empty-head acquire allocates a new recycler and leaves B available after P returns. Pushing B and then popping it leaves the head empty.

Falsifier — On either revision any other returned reference or ordered chain, duplicate, blocked actor, exception or incomplete traversal. Report an incomplete exploration as open.

Independent control — T5.3

- **parent** · schedule cover · matched. Every schedule of 2 actor(s) of `SoleReleaseKeptOrTakenFromEmptyStack` under sequential consistency: 9 run(s), 1781 transitions, 4887 instructions of the original classes ends in an allowed observation (`acquired=B chain=[]`, `acquired=fresh chain=[B]`). Predicted: established. Original archive SHA-256 `7ed38a615b67da48acbcd3314ae460ebd78d4419b08c7d960135ebe496534e34`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.24/parent/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.24/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `SoleReleaseKeptOrTakenFromEmptyStack` under sequential consistency: 3 run(s), 575 transitions, 1569 instructions of the original classes ends in an allowed observation (`acquired=B chain=[]`, `acquired=fresh chain=[B]`). Predicted: established. Original archive SHA-256 `9928b26cdfc9aafb0376983fcaff655803d9a39b1a7de7dcccf626677bf2c3d3`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.24/fix/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.24/fix/receipt.json)

### Control · T5.25

Across every SC schedule on the Java 21 Jackson 3 pool starting empty, Q obtains a fresh recycler and B remains, or Q obtains B and the stack is empty, on both revisions.

From T5.8, omit only the priming release of A. Keep A checked out throughout. Use a fresh pool, the same two original methods and starting actors, and the same observer. Explore every order on the Java 21 Jackson 3 pool.

There is no older node to strand. An empty-head acquire allocates a new recycler and leaves B available after P returns. Pushing B and then popping it leaves the head empty.

Falsifier — On either revision any other returned reference or ordered chain, duplicate, blocked actor, exception or incomplete traversal. Report an incomplete exploration as open.

Independent control — T5.14

- **parent** · schedule cover · matched. Every schedule of 2 actor(s) of `SoleReleaseKeptOrTakenFromEmptyStackJava21` under sequential consistency: 9 run(s), 1781 transitions, 4887 instructions of the original classes ends in an allowed observation (`acquired=B chain=[]`, `acquired=fresh chain=[B]`). Predicted: established. Original archive SHA-256 `7ed38a615b67da48acbcd3314ae460ebd78d4419b08c7d960135ebe496534e34`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.25/parent/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.25/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `SoleReleaseKeptOrTakenFromEmptyStackJava21` under sequential consistency: 3 run(s), 575 transitions, 1569 instructions of the original classes ends in an allowed observation (`acquired=B chain=[]`, `acquired=fresh chain=[B]`). Predicted: established. Original archive SHA-256 `9928b26cdfc9aafb0376983fcaff655803d9a39b1a7de7dcccf626677bf2c3d3`, `8f48378a976112f4a5e24dbc29e8bb4c39bbba06372fae31283eb83e87da3f69`. [Exploration receipt](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.25/fix/receipt.json) [Evidence](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/T5.25/fix/receipt.json)

## Preservation and coverage

Registered controls include T5.3, T5.4, T5.5, T5.11, T5.14, T5.15, T5.16, T5.21, T5.23, T5.24, T5.25.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 254.6 minutes after submission.

[`20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb` job specification](../../../../../../../jobs/2026/12/08/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb.json)

[Execution record and original classpath](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
