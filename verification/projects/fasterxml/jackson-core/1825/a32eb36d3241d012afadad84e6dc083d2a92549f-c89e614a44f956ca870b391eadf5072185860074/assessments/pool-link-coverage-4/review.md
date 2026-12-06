# Proof Workflow review

Jackson Core #1825 changes when a second link can succeed and which installation each release owes a callback. Q1–Q5 reuse the two original JVMs. Q8-local checks both orders of the repaired local store and peer link under their registered entry conditions. [Two-frame result, controls and remaining caller obligations](evidence-notes.md)

[Previous assessment](../pool-link-coverage-3/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The original caller histories and the conditional transfer have different domains. [Two-frame disposition, first unsupported public operation and receipts](evidence-notes.md).

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-e23fc43d478d-brief`), 2026-12-06T17:55:14Z: Bind the landed-test role and name the separately registered compiled-step check Why: The original two-revision measurements already exist. The local proof needs its own typed frame domain, independent edges and original class binding. The upstream test receipt has a separate environment. Changes: check, environment, other. [Record](plan-revisions/1.json)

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

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/receipts/5e365e3620ec6abf3b7a1b480c74184e0a201e87da2a6271a39a5b153ba0de57.json) · [Change plan](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)
- **fix** · finite original JVM · matched. {"return": "link=r|L:A(r,true)|drain=B(r,false)|end=false"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)

### Variation · q2

Both: L enters A(r,false) and returns normally. R receives r from the link. Its drain enters B(r,false), returns normally and leaves r unlinked.

Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain.

The old installation completed before the second link. Each pool can now observe the receiver on its own release. A caller can realize this order by waiting for L to return.

Falsifier — B is rejected, either callback sees a live link, either pool receives the wrong recycler, or the log differs from A then B.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/receipts/fc6d17334dd17a94a4c2d07a112faac09f39cb078fb9b2b2bcea9597e8c8b205.json) · [Change plan](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "L:A(r,false)|link=r|drain=B(r,false)|end=false"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)
- **fix** · finite original JVM · matched. {"return": "L:A(r,false)|link=r|drain=B(r,false)|end=false"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)

### Control · q3

Both: false and zero entries across the empty release. The link returns r. B raises exactly IllegalStateException with (true,0) at catch. The next release enters A(r,false) once. The last release is silent and r ends unlinked.

On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more.

The public owner contract gives a fresh recycler no delivery. The rejected attempt creates no second owner. The eventual callback independently identifies the retained owner.

Falsifier — An early entry, B receiving r, loss of A, a second delivery, a different exception or a linked final read.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/receipts/54a39a8813697c67b2a717d050c5156c3d0017003be3e894f59979200689bb79.json) · [Change plan](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)

### Control · q4

Both: first A(r,false), then r unlinked, s linked, zero entries at B and readback identical to m. Releasing r again adds nothing. Only then B(s,false). Both end unlinked.

Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s.

Each allocation owns its own pool cell. Public buffer readback independently identifies the adjacent live array element, and releasing s identifies its owner.

Falsifier — A wrong owner, callback argument, linked bit, count or order, or a different marker array.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/receipts/431ce53454f35167589e38c990cb4a6cdd08eef93919729563c2f70cc768735e.json) · [Change plan](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)
- **fix** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)

### Challenge · q5

Parent: R gets IllegalStateException, L enters A(r,false) for installation 1, drain silent. Fix: R gets r. L enters A(r,true) for installation 1, then R enters A(r,false) for installation 2. End unlinked.

Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain.

Reinstalling an identical pool creates a fresh right to one callback. The release actor's saved value and the intervening successful installation distinguish the two in the original instruction trace.

Falsifier — An incorrect public sequence, or a checked trace attributing L's entry to installation 2, losing installation 2, or spending installation 1 twice even with the expected public log.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/receipts/05f82ab31e168084af0f484b9a81b7d0c82dbbf2616548e46704aa8b0aad0c68.json) · [Change plan](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "link=ISE|L:A(r,false)|drain=[]|end=false"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)
- **fix** · finite original JVM · matched. {"return": "link=r|L:A(r,true)|drain=A(r,false)|end=false"} [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/observations.json)

### Formal obligation · q8-local

Once the exchange has returned installation i to the releasing frame, the store transfers the same reference and i to local 1. A peer linking the same receiver with fresh installation j can run either before or after the store. In either order the slot then owns j and the release owns i, even when both pool references are identical. The parent uses a separate load and clear. Its paired public observations supply historical evidence only.

Every admitted pair of well-typed invocation frames on the repaired deployment satisfying the entry conditions below, for either actor as releaser and each admitted pool-identity relation. Each actor takes one specified action. Compare the enabled one-step successors from the initial pair and the remaining step from each successor.

JVMS astore_1 removes a reference from the current frame's operand stack and writes it to that frame's local 1. The qualified Object[] reference CAS replaces the expected null in the shared cell and returns true. Compare the original-instruction successors against these independently specified effects and the collected protocol relation.

Falsifier — A successor loses, copies or substitutes either installation, changes an unrelated frame value or cell, observes the wrong CAS result, changes the abstract state on the local store, or contains a missing, extra or incorrect enabled step. Acceptance of either synthetic fault defeats qualification.

Independent control — q4

- **parent** · historical comparison only · open. The parent uses a separate load and clear. Its Q1 and Q5 paired receipts cover its original caller.
- **fix** · public-entry derivation · open. The conditional compiled transfer is established at the two registered PCs. Reaching its entry from the original two-actor caller remains open at Thread.<init>()V. [Domains and controls](evidence-notes.md). [Evidence](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/frame-transfer.json)

## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 65.9 minutes after submission.

[Change-plan attempt 20261206-165826-pr-jackson-core-1825-review-7dc07aeb](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/change-plan/result.json)

[`20261206-165826-pr-jackson-core-1825-review-7dc07aeb` job specification](../../../../../../../jobs/2026/12/06/20261206-165826-pr-jackson-core-1825-review-7dc07aeb.json)

[Execution record and original classpath](runs/20261206-165826-pr-jackson-core-1825-review-7dc07aeb/execution.json)

The paired Q1–Q5 caller observations come from pool-link-coverage-3, job source aefdd5ae4a2f6f8137d9aad46012f475da818d9b. Its recording pool adapts the EW-1 ordered recorder from #1695 and the argument-identity check from #1693. The two-frame claim takes the collected permission model and the one-release exchange qualification at the paths and digests in this plan. [Caller and fixture provenance](../pool-link-coverage-3/evidence-notes.md) · [Original receipt bindings](plan.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
