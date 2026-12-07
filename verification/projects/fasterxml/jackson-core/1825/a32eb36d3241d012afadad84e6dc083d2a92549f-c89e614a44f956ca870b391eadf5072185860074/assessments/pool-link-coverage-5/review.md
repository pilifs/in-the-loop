# Proof Workflow review

Which successful pool installation does a release take when a second caller tries to link the same recycler? Q1–Q5 carry the paired original JVM observations. Q9 checks the origin of the repaired exchange result in the interval through its private store, with one competing strong CAS.

[Previous assessment](../pool-link-coverage-4/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Q1–Q5 are paired finite original caller observations. Q9 concerns the repaired class on two initialized, safely published invocation frames under the stated sequential consistency and return-type premises.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

## Which installation the repaired exchange returns · q9

With A already linked, an exchange that goes first saves that installation of A. A later successful link creates a fresh installation even if it uses A again. If the peer tries first, its CAS fails and the release takes the original A. With an empty slot, the release takes the peer's installation exactly when the peer acts first. The release stores the returned reference and its installation in local 1. [Collected proof](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/frame-transfer.json)

One initialized and safely published default recycler. Two non-reentrant invocations have the same receiver in local 0 and their prepared atomic operands on independent stacks. Only their two sequentially consistent atomics can write element 32 of the same 73-element Object array. A and B are distinct instances of the original recording pool. An occupied initial cell holds A from one successful installation. The peer proposes A or B.

The 8 initial cases covered all 24 complete orders, 72 prefixes and 64 actor-labelled edges. Selecting installation origins gave 108 marked prefixes. The checker rejected all 8 omitted peer-first edges and both same-reference mark substitutions. [Original instructions](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/original-bindings.json)

The original JVM resolved RecyclerPool in the receiver's defining loader, accepted both recording pools and returned the identical recycler once to each. An empty release produced no callback. [Loader and caller observations](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/jvm-return-types.txt) · [Bound class files](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/return-classes.zip)

The table gives the compiled endpoints and the predicted callbacks if the peer finishes, the release finishes, and the peer then drains the recycler. P is the peer's proposed pool. The marks i and j name separate successful links even when P is A.

| Initial slot | First operation | Peer CAS | Release local 1 | Final slot | Predicted release / drain |
|---|---|---|---|---|---|
| A(i) | exchange | true | A(i) | P(j) | A(r,true) / P(r,false) |
| A(i) | peer CAS | false | A(i) | empty | A(r,false) / silent |
| empty | exchange | true | null | P(j) | silent / P(r,false) |
| empty | peer CAS | true | P(j) | empty | P(r,false) / silent |

The first instructions beyond the proof are the release's load of local 1 at PC 16 and the peer's branch at PC 21. Initialization, safe publication, callback entry and return, reentry and weak-memory behavior remain open for the public caller. Its Java schedule count is unknown. the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.lang.Thread.<init>()V@jdk-21.0.13 (java.lang.Thread.<init>() at PoolPrefix$Other.<init>:23). With --gaps assume it assumes instead that java.lang.Thread.<init>() constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption [First public-entry stop](../pool-link-coverage-3/runs/20261206-071605-pr-jackson-core-1825-review-794919a7/strict-fix.json)

**Parent `a32eb36d3241`.** The original JVM observation was `{"return": "link=ISE|L:A(r,false)|drain=[]|end=false"}`.

**Landed revision `c89e614a44f9`.** The original JVM observation was `{"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1825) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent under this schedule: R gets exactly IllegalStateException, L enters A(r,false), drain silent. Fix: R gets r, L enters A(r,true), R's drain enters B(r,false). Both finish unlinked.

After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish.

An occupied link rejects replacement. The owner's callback belongs to the installation captured by the release. The fix removes A when it captures A, so B can already be installed at A's entry.

Falsifier — On the fixed schedule R is rejected, L enters B, A observes false, the drain misses B, or any identity, order or final state differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/receipts/5e365e3620ec6abf3b7a1b480c74184e0a201e87da2a6271a39a5b153ba0de57.json) · [Change plan](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)
- **fix** · finite original JVM · matched. {"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)

### Variation · q2

Both: L enters A(r,false) and returns normally. R receives r from the link. Its drain enters B(r,false), returns normally and leaves r unlinked.

Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain.

The old installation completed before the second link. Each pool can now observe the receiver on its own release. A caller can realize this order by waiting for L to return.

Falsifier — B is rejected, either callback sees a live link, either pool receives the wrong recycler, or the log differs from A then B.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/receipts/fc6d17334dd17a94a4c2d07a112faac09f39cb078fb9b2b2bcea9597e8c8b205.json) · [Change plan](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "L:A(r,false)|link=r|drain=B(r,false)|end=false"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)
- **fix** · finite original JVM · matched. {"return": "L:A(r,false)|link=r|drain=B(r,false)|end=false"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)

### Control · q3

Both: false and zero entries across the empty release. The link returns r. B raises exactly IllegalStateException with (true,0) at catch. The next release enters A(r,false) once. The last release is silent and r ends unlinked.

On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more.

The public owner contract gives a fresh recycler no delivery. The rejected attempt creates no second owner. The eventual callback independently identifies the retained owner.

Falsifier — An early entry, B receiving r, loss of A, a second delivery, a different exception or a linked final read.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/receipts/54a39a8813697c67b2a717d050c5156c3d0017003be3e894f59979200689bb79.json) · [Change plan](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)

### Control · q4

Both: first A(r,false), then r unlinked, s linked, zero entries at B and readback identical to m. Releasing r again adds nothing. Only then B(s,false). Both end unlinked.

Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s.

Each allocation owns its own pool cell. Public buffer readback independently identifies the adjacent live array element, and releasing s identifies its owner.

Falsifier — A wrong owner, callback argument, linked bit, count or order, or a different marker array.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/receipts/431ce53454f35167589e38c990cb4a6cdd08eef93919729563c2f70cc768735e.json) · [Change plan](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)
- **fix** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)

### Challenge · q5

Parent: R gets IllegalStateException, L enters A(r,false) for installation 1, drain silent. Fix: R gets r. L enters A(r,true) for installation 1, then R enters A(r,false) for installation 2. End unlinked.

Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain.

Reinstalling an identical pool creates a fresh right to one callback. The release actor's saved value and the intervening successful installation distinguish the two in the original instruction trace.

Falsifier — An incorrect public sequence, or a checked trace attributing L's entry to installation 2, losing installation 2, or spending installation 1 twice even with the expected public log.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/receipts/05f82ab31e168084af0f484b9a81b7d0c82dbbf2616548e46704aa8b0aad0c68.json) · [Change plan](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)
- **fix** · finite original JVM · matched. {"return": "link=r|L:A(r,true)|drain=A(r,false)|end=false"} [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/observations.json)

### Formal obligation · q9

The exchange takes the pool reference and installation present at that instant. Local 1 receives the same pair. The peer succeeds and creates a fresh installation exactly when the cell is empty at its CAS. On the parent the read precedes a separate clear. Its original public outcomes are registered under Q1–Q5.

On the repaired class, one release clears the selected slot and stores its return while a peer attempts a non-null link to that slot. Check every prefix for both actor assignments, both initial slot states and both peer pool identities.

The independent equations for exchange, private store and strong null-to-reference CAS determine each successor and boolean result. Compare the mapped labels and resulting permission states with the original collected graph, and keep the Q3 owner-retention and Q4 receiver/array controls.

Falsifier — A missing or extra labelled successor, a false successful link, a lost or invented installation, a wrong-actor transfer, a changed guard, or the acceptance of either registered synthetic fault refutes qualification.

Independent control — q4

- **parent** · historical comparison only · outside the registered local domain. The original caller uses separate read and clear operations. Q1–Q5 retain its paired observations.
- **fix** · conditional compiled-step proof · established. [Evidence](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/frame-transfer.json)

## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 581.0 minutes after submission.

[Change-plan attempt 20261206-193601-pr-jackson-core-1825-review-c8705cfa](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/change-plan/result.json)

[`20261206-193601-pr-jackson-core-1825-review-c8705cfa` job specification](../../../../../../../jobs/2026/12/06/20261206-193601-pr-jackson-core-1825-review-c8705cfa.json)

[Execution record and original classpath](runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa/execution.json)

EW-1 reuses the #1695 ordered recorder and #1693 argument identity check through #1825’s existing PoolFixture. Q1–Q5 use the original paired caller receipts from pool-link-coverage-3, job source aefdd5ae4a2f6f8137d9aad46012f475da818d9b. Round 4 checked the store under a premise about the detached return. Source paths, original attempts and digests for the caller, model, class, conditional predecessor and commissioning collector are in registration.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
