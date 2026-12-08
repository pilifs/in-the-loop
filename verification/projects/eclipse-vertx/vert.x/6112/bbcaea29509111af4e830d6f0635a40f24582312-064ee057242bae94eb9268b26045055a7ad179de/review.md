# Proof Workflow review

When a recycler is pushed on top of another, can an overlapping acquire strand the earlier recycler? Does the public occupancy report account for every usable stripe?

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T5.10` · An occupied fourth physical stripe can be missing from the public occupancy of a pool constructed for three stripes on both revisions. Both revisions returned `calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R`. [Claim](#remaining-defect--t510) · [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json) · candidate [`RC-a78e457f72`](../../../../../review-candidates.md#rc-a78e457f72)
- `T5.22` · On the Java 21 Jackson 3 pool, as on the ordinary one, a pool constructed for three stripes leaves a recycler in its fourth stack out of size() and stackStats() on both revisions. Both revisions returned `calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R`. [Claim](#remaining-defect--t522) · [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json) · candidate [`RC-f549d8559b`](../../../../../review-candidates.md#rc-f549d8559b)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReferenceArray.get:(I)Ljava/lang/Object;` at bytecode index 22 of `releasePooled(Lcom/fasterxml/jackson/core/util/BufferRecycler;)V`, the release's head read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at releasePooled PC 22": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of `AtomicReferenceArray`. Of the 45 instructions of the release it steps 2 and of the 38 of the acquire 2; from each entry it first refuses bytecode index 0 (`aload_1`, `aload_0`). The acquire's first registered step is the stripe selection, `io/vertx/core/json/jackson/HybridJacksonPool$XorShiftThreadProbe.index:()I` at index 4 (`operation`), and its head read is the same `AtomicReferenceArray.get`. The plain store of the new head's link, the step the change moves, is the `putfield` at index 70 of the release (`operation`): the route's one store is a private local, not a field of a shared node. The monitor route does not admit either entry ("counter requires entry descriptor ()I, found (Lcom/fasterxml/jackson/core/util/BufferRecycler;)V"), and the public-entry binding refuses the acquire ("unsupported exchange entry instruction at acquirePooled PC 0"). No schedule was covered and no witness produced (0 states, 0 transitions).

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: vertx-dependencies at 03669e5e384e (5.1.0-SNAPSHOT), vertx-codegen at 81dcd0f8d383 (5.1.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6ad8b2673e7d (receipt 58d362942eea). [Setup receipt](../../../../../readiness/receipts/456cc9f17411d487f25e48dba1d2e74621beb7748b841d3a370055f93c99b615.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-vert-x-6112-5bcd79abdd40-brief`), 2026-12-08T14:11:30Z: Twelve claims are added (T5.12 to T5.23), eight registered claims get the line their observer must return, the caller's class path is pinned, and three of the four plan questions are withdrawn. Why: Registered before any history ran and before any job, from the two original pool classes read index by index. (1) T5.1 to T5.6, T5.10 and T5.11 keep their predicted identities and now end with what shows the schedule was seen: every stop of both actors at the bytecode indexes of the original releasePooled and acquirePooled, with the head, the expected head and the link read through the debugger at each (schedule=), the order of the serial controls (order=), or the calibration and the fourth stack's head for the occupancy rows. The stop after the release's compare-and-set is the ifeq at index 64 on the parent and 70 on the landing; the link store is the putfield at 70 on the parent and 53 on the landing. (2) T5.8's finite half becomes measured rows of their own on the Java 21 class: T5.12 to T5.17 repeat T5.1 to T5.6 there; T5.8 keeps the coverage. (3) T5.18 takes the one branch of acquirePooled no registered row takes, a failed compare-and-set and its retry. (4) T5.19 holds the acquire between its head read and its link read while the release returns: on the parent the loss needs the link read at index 40 before the link store at index 70. (5) T5.20 and T5.21 run T5.1's schedule and a serial control through the shipped singleton HybridJacksonPool.getInstance() on a virtual thread, the entry Vert.x's JSON codec uses. (6) T5.22 and T5.23 register the three-stripe occupancy defect and its control on the Java 21 class, which has the same constructor and scan. (7) route.runtimeSha256 pins public/runtime.json: the receipt's runtime scope of vertx-core without the three reconstructed vertx-codegen jars, which the receipt records with no place in the bundle, so no caller's class path can be laid with them; both pool classes are providers of the registered archive. (8) Three of the four plan questions were the work's own and not for the maintainers, and each is answered by a row: whether the stop can be identified (the schedule= field of T5.1 to T5.6), where complete coverage first stops (T5.7's open rows), whether the accesses can be qualified under the memory model (T5.9's open rows). The question about occupancy on a stripe count that is not a power of two stays. Changes: check, control, observation, prediction, question. [Record](plan-revisions/1.json)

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

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Variation · T5.2

Both revisions preserve A when the publisher completes its call before the competing actor pops B.

Use T5.1 through the identical successful publication stop. Reverse only the order in which the two actors run to return after it. Resume the releasing actor to return, then let the acquiring actor run to return. Schedule: P runs to index 30 and to the ifeq after its compare-and-set, the same stop as T5.1, then through its success branch to its return while Q stands at its entry; Q then runs to 40, to 49 and to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

The previous head A is linked by the time this acquire reads the published head on both sides. B must be first, then A.

Falsifier — With the specified reversal either side fails to return B, leaves a chain other than [A], or drains a different identity.

Independent control — T5.4

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];P@67;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];P@73;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.3

Without overlap, pushing B onto A gives B first and A next on both revisions.

Release B to return, then invoke acquire. Acquire again immediately on the same receiver. Use only public calls. P and Q are threads that are running and waiting before the pool is made; Q is let go after P's thread has ended (order=P-returned,Q-called).

A stack last given B returns B exactly once before the older A.

Falsifier — Either side returns identities other than B then A.

Independent control — T5.4

- **parent** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.4

Acquiring before the release gives A first and leaves B as the sole reachable recycler on both revisions.

Acquire to return while only A is pooled, then release B to return. Acquire again on the same receiver. Use only public calls. P and Q are threads that are running and waiting before the pool is made; P is let go after Q's thread has ended (order=Q-returned,P-called).

A and B are the only recyclers in the fixture and each is the sole available entry at one of the two acquires.

Falsifier — Either side returns identities other than A then B.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.5

Publishing into an empty stack leaves no older recycler to strand on either revision.

Keep A checked out by omitting its priming release. Otherwise use the same successful publication stop and actor order as T5.1. Walk and drain. Schedule and readback as in T5.1; the walk before the actors are let go gives initial=[].

B is the only recycler ever released in this history. After its removal the next acquire must allocate.

Falsifier — Either side returns something other than B, shows a reachable node after the race, or reuses a known identity for the drain.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@70[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Challenge · T5.6

After a failed push CAS and retry, neither revision resurrects the A that the other actor acquired.

Hold the pusher after reading head A but before its first CAS. Let the acquire pop A to return. Resume the pusher, confirm its CAS expecting A failed and it retried on empty. Drain with two further public acquires. Schedule: P runs to index 30 and is held with A's node as the head it will compare against; Q runs from its entry to 40, to 49 and to its return; P runs to the ifeq after its compare-and-set (the head cell is then empty), to 74 (the comparison failed), to 30 again (the head read again, empty), to the ifeq after its second compare-and-set, through its success branch and to its return. The chain is walked before the two drains.

The retry must use the current empty head as the predecessor. B is the only remaining pooled identity. A cannot be returned again without a release.

Falsifier — The first acquire is not A, the drain differs from B, or the extra drain yields a known identity.

Independent control — T5.4

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@64[head=empty,link=null];P@74;P@30[head=empty,expects=null];P@64[head=B,link=null];P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@70[head=empty,link=A];P@74;P@30[head=empty,expects=null];P@70[head=B,link=null];P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Formal obligation · T5.7

The parent admits a loss schedule. At every terminal SC schedule of the fix the racing acquire and remaining reachable stack account for A and B exactly once.

Original Jackson 2 release and acquire, two already-running actors, one call apiece, one stripe primed with A, B checked out. Cover all enabled SC steps through both returns and read the actual chain.

With exactly one push and one pop of a non-empty stack, only two serial outcomes conserve identities. The independent walk and drain distinguish them and expose loss. Check the edge cover and replay the distinguishing parent schedule on original Java.

Falsifier — An in-domain fix schedule strands or duplicates an identity, a claimed exhaustive graph omits an enabled edge, or its parent loss path fails original replay.

Independent control — T5.3

- **parent** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReferenceArray.get:(I)Ljava/lang/Object;` at bytecode index 22 of `releasePooled(Lcom/fasterxml/jackson/core/util/BufferRecycler;)V`, the release's head read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at releasePooled PC 22": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of `AtomicReferenceArray`. Of the 45 instructions of the release it steps 2 and of the 38 of the acquire 2; from each entry it first refuses bytecode index 0 (`aload_1`, `aload_0`). The acquire's first registered step is the stripe selection, `io/vertx/core/json/jackson/HybridJacksonPool$XorShiftThreadProbe.index:()I` at index 4 (`operation`), and its head read is the same `AtomicReferenceArray.get`. The plain store of the new head's link, the step the change moves, is the `putfield` at index 70 of the release (`operation`): the route's one store is a private local, not a field of a shared node. The monitor route does not admit either entry ("counter requires entry descriptor ()I, found (Lcom/fasterxml/jackson/core/util/BufferRecycler;)V"), and the public-entry binding refuses the acquire ("unsupported exchange entry instruction at acquirePooled PC 0"). No schedule was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/parent.ordinary.json)
- **fix** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReferenceArray.get:(I)Ljava/lang/Object;` at bytecode index 22 of `releasePooled(Lcom/fasterxml/jackson/core/util/BufferRecycler;)V`, the release's head read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at releasePooled PC 22": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of `AtomicReferenceArray`. Of the 45 instructions of the release it steps 2 and of the 38 of the acquire 2; from each entry it first refuses bytecode index 0 (`aload_1`, `aload_0`). The acquire's first registered step is the stripe selection, `io/vertx/core/json/jackson/HybridJacksonPool$XorShiftThreadProbe.index:()I` at index 4 (`operation`), and its head read is the same `AtomicReferenceArray.get`. The plain store of the new head's link, the step the change moves, is the `putfield` at index 53 of the release (`operation`): the route's one store is a private local, not a field of a shared node. The monitor route does not admit either entry ("counter requires entry descriptor ()I, found (Lcom/fasterxml/jackson/core/util/BufferRecycler;)V"), and the public-entry binding refuses the acquire ("unsupported exchange entry instruction at acquirePooled PC 0"). No schedule was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/fix.ordinary.json)

### Second binding · T5.8

The Java 21 Jackson 3 variant has the same identity predictions on its own compiled pool and node.

Run T5.1–T5.7 on the separately bound v3 class from the multi-release JAR and its matching tools.jackson.core recyclers. Keep the actor domain, original method gates, independent walks and public drains.

The one-stack accounting and the two serial orders apply to either recycler type. The v3 class has different class bytes and needs its own witnesses, controls, coverage and cost.

Falsifier — Any selected v3 observation contradicts its registered row, an enabled v3 schedule loses an identity on the fix, or the measured provider is the ordinary class.

Independent control — T5.4

- **parent** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReferenceArray.get:(I)Ljava/lang/Object;` at bytecode index 22 of `releasePooled(Ltools/jackson/core/util/BufferRecycler;)V`, the release's head read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at releasePooled PC 22": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of `AtomicReferenceArray`. Of the 45 instructions of the release it steps 2 and of the 38 of the acquire 2; from each entry it first refuses bytecode index 0 (`aload_1`, `aload_0`). The acquire's first registered step is the stripe selection, `io/vertx/core/json/jackson/v3/HybridJacksonPool$XorShiftThreadProbe.index:()I` at index 4 (`operation`), and its head read is the same `AtomicReferenceArray.get`. The plain store of the new head's link, the step the change moves, is the `putfield` at index 70 of the release (`operation`): the route's one store is a private local, not a field of a shared node. The monitor route does not admit either entry ("counter requires entry descriptor ()I, found (Ltools/jackson/core/util/BufferRecycler;)V"), and the public-entry binding refuses the acquire ("unsupported exchange entry instruction at acquirePooled PC 0"). No schedule was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/parent.v3.json)
- **fix** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReferenceArray.get:(I)Ljava/lang/Object;` at bytecode index 22 of `releasePooled(Ltools/jackson/core/util/BufferRecycler;)V`, the release's head read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at releasePooled PC 22": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of `AtomicReferenceArray`. Of the 45 instructions of the release it steps 2 and of the 38 of the acquire 2; from each entry it first refuses bytecode index 0 (`aload_1`, `aload_0`). The acquire's first registered step is the stripe selection, `io/vertx/core/json/jackson/v3/HybridJacksonPool$XorShiftThreadProbe.index:()I` at index 4 (`operation`), and its head read is the same `AtomicReferenceArray.get`. The plain store of the new head's link, the step the change moves, is the `putfield` at index 53 of the release (`operation`): the route's one store is a private local, not a field of a shared node. The monitor route does not admit either entry ("counter requires entry descriptor ()I, found (Ltools/jackson/core/util/BufferRecycler;)V"), and the public-entry binding refuses the acquire ("unsupported exchange entry instruction at acquirePooled PC 0"). No schedule was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/fix.v3.json)

### Memory-model qualification · T5.9

The parent can publish B without its link to A. On the fix the successful CAS that publishes B makes the prior plain link store visible to an acquire that reads that head.

Original ordinary pool, one stripe, one pre-existing release actor and one acquire actor, safely initialized with A. Apply the JMM to the actual AtomicReferenceArray and node access sites, including failed CAS and retry. No added synchronizes-with edge between product operations.

Program order before the release CAS, its publication to an acquire read of that head, and program order before the plain link read give a happens-before chain on the fix. The parent places its store after publication. Quiescent readback uses both completed actors.

Falsifier — A legal original fix execution satisfying this domain can observe the default predecessor after acquiring that published head, or the needed JDK/field binding cannot justify the claimed happens-before edge. An unsupported qualification leaves the result open.

Independent control — T5.3

- **parent** · open · open. First stop, `memory`: the frozen read-source route (`examples/tools/targets/field_order.py`), the one frozen route that derives a happens-before order between a volatile read and a plain read, answers "register two distinct entries on one exact final direct Object receiver" for `io.vertx.core.json.jackson.HybridJacksonPool$StripedLockFreePool` with the entries `releasePooled(Lcom/fasterxml/jackson/core/util/BufferRecycler;)V` and `acquirePooled()Lcom/fasterxml/jackson/core/util/BufferRecycler;`: the pool implements `RecyclerPool` and is not final, and the route has no step for a cell of an `AtomicReferenceArray` or for a plain field of another object. The accesses the claim binds are refused by the compiled-interval route as well: the publishing compare-and-set (`java/util/concurrent/atomic/AtomicReferenceArray.compareAndSet:(ILjava/lang/Object;Ljava/lang/Object;)Z` at bytecode index 61 of the release, `jdk-summary`), the plain store of the new head's link (`putfield` at index 70 of the release, `operation`) and the plain read of the head's link (`getfield` at index 40 of the acquire). No read-source set was enumerated and no race check ran, so nothing is qualified under the Java memory model for this revision. [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/parent.ordinary.json)
- **fix** · open · open. First stop, `memory`: the frozen read-source route (`examples/tools/targets/field_order.py`), the one frozen route that derives a happens-before order between a volatile read and a plain read, answers "register two distinct entries on one exact final direct Object receiver" for `io.vertx.core.json.jackson.HybridJacksonPool$StripedLockFreePool` with the entries `releasePooled(Lcom/fasterxml/jackson/core/util/BufferRecycler;)V` and `acquirePooled()Lcom/fasterxml/jackson/core/util/BufferRecycler;`: the pool implements `RecyclerPool` and is not final, and the route has no step for a cell of an `AtomicReferenceArray` or for a plain field of another object. The accesses the claim binds are refused by the compiled-interval route as well: the publishing compare-and-set (`java/util/concurrent/atomic/AtomicReferenceArray.compareAndSet:(ILjava/lang/Object;Ljava/lang/Object;)Z` at bytecode index 67 of the release, `jdk-summary`), the plain store of the new head's link (`putfield` at index 53 of the release, `operation`) and the plain read of the head's link (`getfield` at index 40 of the acquire). No read-source set was enumerated and no race check ran, so nothing is qualified under the Java memory model for this revision. [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/fix.ordinary.json)

### Remaining defect · T5.10

An occupied fourth physical stripe can be missing from the public occupancy of a pool constructed for three stripes on both revisions.

Use the positively calibrated worker from T5.11 on a fresh StripedLockFreePool(3). Acquire one fresh R, release it, read size and stackStats in that order, then acquire again on the same worker. No concurrent calls. fourth-stripe= is the recycler held by the head of the fourth stack (cell 48 of the head array), read by reflection when the occupancy is read; calibration= is the stackStats() of the separate four-stripe pool that selected the worker.

The same four-way mask lets this worker store R at physical slot 48. Reading back that exact R independently establishes one pooled recycler at the snapshot. The statistics visit the first three stripe positions.

Falsifier — Either size includes R, the stats show that occupied stripe, or the readback fails to return R on the calibrated worker.

Independent control — T5.11

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.11

For four requested stripes the public statistics include a recycler in the fourth stripe on both revisions.

On the selected worker and fresh StripedLockFreePool(4), acquire a fresh R, release it, read size then stackStats, then acquire on that worker. Select the worker by positive fourth-stripe calibration before the measured history. fourth-stripe= and calibration= as in T5.10.

There is exactly one release and no intervening acquire. Fourth-stripe selection and the identity drain establish the occupied slot and count.

Falsifier — After positive calibration either revision reports another size or ordered occupancy vector, or drains a different recycler.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Second binding · T5.12

On the Java 21 Jackson 3 pool the parent loses A when an acquire takes B between the release's compare-and-set and its link store, and the landing keeps A at the head.

T5.1's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

Only B was acquired during the overlap. A correct stack must still contain A. A link written to an already popped B cannot reinstall A in the head array. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — On the witnessed schedule the racing result differs from B, or the true chain or public drain differs from the predicted side. A schedule not seen as scripted gives unobserved(...) and cannot establish the row. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Variation · T5.13

On the Java 21 Jackson 3 pool both revisions keep A when the release returns before the acquire starts from the same stop.

T5.2's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

The previous head A is linked by the time this acquire reads the published head on both sides. B must be first, then A. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — With the specified reversal either side fails to return B, leaves a chain other than [A], or drains a different identity. Or the measured provider is the ordinary class.

Independent control — T5.15

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];P@67;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];P@73;P-returned;Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.14

On the Java 21 Jackson 3 pool a completed release of B onto A gives B then A on both revisions.

T5.3's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

A stack last given B returns B exactly once before the older A. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — Either side returns identities other than B then A. Or the measured provider is the ordinary class.

Independent control — T5.15

- **parent** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=B|drain=A|order=P-returned,Q-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.15

On the Java 21 Jackson 3 pool an acquire completed before the release gives A then B on both revisions.

T5.4's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

A and B are the only recyclers in the fixture and each is the sole available entry at one of the two acquires. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — Either side returns identities other than A then B. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "acquire=A|drain=B|order=Q-returned,P-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.16

On the Java 21 Jackson 3 pool publishing into an empty stack strands nothing on either revision.

T5.5's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

B is the only recycler ever released in this history. After its removal the next acquire must allocate. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — Either side returns something other than B, shows a reachable node after the race, or reuses a known identity for the drain. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=empty,expects=null];P@70[head=B,link=null];Q@40[head=B,expects=B,link=null];Q@49;Q-returned;P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Challenge · T5.17

On the Java 21 Jackson 3 pool a release whose first compare-and-set fails retries on the empty head and does not hand A out again on either revision.

T5.6's history, schedule and readback on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

The retry must use the current empty head as the predecessor. B is the only remaining pooled identity. A cannot be returned again without a release. The Java 21 class is compiled from its own source file and has its own bytes; its two methods have the same bytecode indexes as the ordinary class's.

Falsifier — The first acquire is not A, the drain differs from B, or the extra drain yields a known identity. Or the measured provider is the ordinary class.

Independent control — T5.15

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@64[head=empty,link=null];P@74;P@30[head=empty,expects=null];P@64[head=B,link=null];P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=A|chain=[B]|drain=B|extra=fresh|schedule=P@30[head=A,expects=A];Q@40[head=A,expects=A,link=null];Q@49;Q-returned;P@70[head=empty,link=A];P@74;P@30[head=empty,expects=null];P@70[head=B,link=null];P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Challenge · T5.18

An acquire that read A as head before a whole release of B fails its compare-and-set, reads the head again and returns B, and A stays in the stack, on both revisions.

Fresh StripedLockFreePool(1) holding A, B checked out, P and Q as in T5.1. Schedule: Q runs to index 40 and is held with A's node as the head it will compare against; P runs from its entry through 30, the ifeq after its compare-and-set and its success branch to its return; Q runs to 59 (its comparison failed, the head cell holds B), to 40 again (B's node read as head, linked to A), to 49 and to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

Q's compare-and-set expects A's node and the head cell holds B's node, which no release reuses, so it must fail on both revisions; the second round reads a head whose release has returned, so its link is stored on both. This is the one branch of acquirePooled no other row takes.

Falsifier — With the schedule seen: Q returns A or a fresh recycler, Q's first comparison is not seen to fail, the chain is not [A], or the drain is not A, on either pin.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=Q@40[head=A,expects=A,link=null];P@30[head=A,expects=A];P@64[head=B,link=null];P@67;P-returned;Q@59[head=B];Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=Q@40[head=A,expects=A,link=null];P@30[head=A,expects=A];P@70[head=B,link=A];P@73;P-returned;Q@59[head=B];Q@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Variation · T5.19

When the acquire has read the newly published B as head but reads B's link only after the release has returned, both revisions keep A: on the parent the loss needs the link read at index 40 to come before the link store at index 70, not merely the head read to fall inside the window.

T5.1's fixture and stop. Schedule: P runs to index 30 and to the ifeq after its compare-and-set and is held; Q runs from its entry to 40 and is held there, B's node read as head and its link about to be read; P runs through its success branch to its return; the link is read again through the debugger while Q still stands at 40; Q runs to 49 and to its return. After both actors' threads have ended the main thread walks the chain from the head cell through each node's link by reflection (chain=, top first), then acquires again (drain=). initial= is the same walk before the actors are let go.

Q's compare-and-set installs whatever its getfield at index 40 reads. With P's thread ended the link holds A on both revisions under sequential consistency, so Q installs A's node as head. T5.1 differs from this row only in which side of P's store that one read falls on.

Falsifier — With the schedule seen: on either pin the link read while Q is held after P's return is not A, Q returns another recycler than B, the chain is not [A] or the drain is not A. On the parent the row says nothing about executions the Java memory model permits beyond sequential consistency.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];Q@40[head=B,expects=B,link=null];P@67;P-returned;Q-held@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];Q@40[head=B,expects=B,link=A];P@73;P-returned;Q-held@40[head=B,expects=B,link=A];Q@49;Q-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Caller consequence · T5.20

Through the shipped singleton HybridJacksonPool.getInstance() on a virtual thread the parent loses A under T5.1's schedule and the landing keeps it.

A second JVM. One virtual thread V calls getInstance().acquirePooled() twice (A, B) and releasePooled(A), so every call of V selects one stack of the singleton's striped pool, whose stripe count is the JVM's processor count. The platform thread P calls getInstance().releasePooled(B) once. Schedule: P runs to index 30 of the striped pool's releasePooled and to the ifeq after its compare-and-set and is held; the first JVM tells V, V acquires once and says so (V-acquired); P runs through its success branch to its return. V then walks the stack B was released to and acquires again. entry= gives the entry, the kind of the acquiring thread and the simple class name of A.

On a virtual thread the singleton delegates acquire and release to one StripedLockFreePool, and a recycler is released to the stack it was acquired from, so the stack and the two methods are those of T5.1 with another stripe count and another way of selecting the stripe. The walk and the drain are independent of V's racing acquire.

Falsifier — With the schedule seen: the acquiring thread is not virtual or A is not the striped pool's recycler class; on the parent the chain is not empty or the drain is not fresh; on the landing the chain is not [A] or the drain is not A; on either pin V's racing acquire is not B.

Independent control — T5.21

- **parent** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|initial=[A]|acquire=B|chain=[]|drain=fresh|schedule=P@30[head=A,expects=A];P@64[head=B,link=null];V-acquired;P@67;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|initial=[A]|acquire=B|chain=[A]|drain=A|schedule=P@30[head=A,expects=A];P@70[head=B,link=A];V-acquired;P@73;P-returned"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.21

Through the shipped singleton on a virtual thread, a release of B that has returned before the next acquire gives B then A on both revisions.

One JVM, public calls only. V and P as in T5.20: V acquires A and B and releases A; P releases B and its thread ends; V then acquires twice.

Two completed releases to one stack make the last released recycler the first available. V makes all acquires, so they select the stack B was released to.

Falsifier — Either pin returns other identities than B then A, the acquiring thread is not virtual, or A is not the striped pool's recycler class.

Independent control — T5.3

- **parent** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|acquire=B|drain=A|order=P-returned,V-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "entry=singleton,virtual,VThreadBufferRecycler|acquire=B|drain=A|order=P-returned,V-called"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Remaining defect · T5.22

On the Java 21 Jackson 3 pool, as on the ordinary one, a pool constructed for three stripes leaves a recycler in its fourth stack out of size() and stackStats() on both revisions.

T5.10's history on the Java 21 binding, on a worker calibrated on that binding's own four-stripe pool. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

The Java 21 class has the same constructor, selection mask and stackSizes() as the ordinary class: three requested stripes round up to four stacks, and the occupancy scan visits the first three. The drain independently recovers the one released recycler.

Falsifier — On the calibrated worker either pin's size includes R, its stats show the occupied stack, the fourth stack's head does not hold R, or the drain is not R. Or the measured provider is the ordinary class.

Independent control — T5.23

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=0|stats=[0,0,0]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

### Control · T5.23

On the Java 21 Jackson 3 pool the public occupancy of a four-stripe pool includes a recycler in the fourth stack on both revisions.

T5.11's history on the Java 21 binding. The binding is io.vertx.core.json.jackson.v3.HybridJacksonPool.StripedLockFreePool, loaded from META-INF/versions/21 of the same archive, with tools.jackson.core.util.BufferRecycler; the launcher checks that both pool classes came from the registered archive.

There is exactly one release and no intervening acquire. Fourth-stripe selection and the identity drain establish the occupied slot and count.

Falsifier — After positive calibration either revision reports another size or ordered occupancy vector, or drains a different recycler. Or the measured provider is the ordinary class.

Independent control — T5.14

- **parent** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)
- **fix** · finite original JVM · matched. {"return": "calibration=[0,0,0,1]|size=1|stats=[0,0,0,1]|fourth-stripe=R|drain=R"} [Evidence](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json)

## Preservation and coverage

Registered controls include T5.3, T5.4, T5.5, T5.11, T5.14, T5.15, T5.16, T5.21, T5.23.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 937.7 minutes after submission.

[First failed operation](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/first-stop.json)

[`20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530` job specification](../../../../../jobs/2026/12/07/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530.json)

[Execution record and original classpath](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
