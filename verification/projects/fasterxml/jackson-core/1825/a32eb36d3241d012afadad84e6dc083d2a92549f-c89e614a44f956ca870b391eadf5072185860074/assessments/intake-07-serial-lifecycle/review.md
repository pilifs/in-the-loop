# Proof Workflow review

On each pinned Jackson Core revision, one owner releases a recycler into its concrete deque and the next borrower asks for it. Five serial histories check ownership, identity and pool counts. A separate caller checks which exception handler receives an occupied null link.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q6` · For a caller that catches IllegalStateException on a duplicate link, r.withPool(null) on an occupied recycler reaches that handler on the parent. On the landing it escapes that handler with NullPointerException. On both pins A keeps its link and supplies the same recycler after release. The parent `a32eb36d3241` returned `handler=duplicate/IllegalStateException|counts=00,00,00,10,00|links=true,true,false,true|same=true`. The merge `c89e614a44f9` returned `handler=outer/NullPointerException|counts=00,00,00,10,00|links=true,true,false,true|same=true`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json) · candidate [`RC-064735ddb9`](../../../../../../../review-candidates.md#rc-064735ddb9)

[Previous assessment](../pool-link-coverage-8/review.md)

**Primary intent — the property holds on the parent and on the merge.** One thread, fresh concrete deques and seven enumerated public histories on the pinned JVM. The complete competing-actor driver through deque readback remains open. Its strict check first stopped at java.lang.Thread.<init>()V in PoolPrefix$Other.<init>.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-10df6e5d680b-brief`), 2026-12-10T15:07:12Z: Bind the five serial histories to the separately compiled caller and original classes. Register the occupied-link handler comparison, its non-null control and the open full-driver obligation. Why: Both pins have a ready runtime, and the next borrower observes identity independently of the link bit. The changed validation order and earlier Q6 receipt justify measuring exception compatibility separately. The earlier thread-constructor stop limits the wider schedule claim. Changes: check, control, observation, other, prediction, question. [Record](plan-revisions/1.json)

## Maintainer input

- When an already-linked recycler receives withPool(null), should the existing owner take precedence so callers can catch IllegalStateException, or is rejecting null first with NullPointerException the intended behavior?

**Parent `a32eb36d3241`.** The original JVM observation was `{"return": "counts=0,0,1,0|links=true,false,true|same=true"}`.

**Landed revision `c89e614a44f9`.** The original JVM observation was `{"return": "counts=0,0,1,0|links=true,false,true|same=true"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1825) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · s1

Both pins preserve ordinary return and reuse. Counts at start and after each operation are 0,0,1,0. r is linked on borrow and unlinked at release. t is r and is linked.

Borrow r from A. Release r once, then borrow t from A.

The concrete deque appends the returned reference and removes the first available reference. Exactly one entry is available.

Falsifier — An exception, wrong count, wrong link state or t distinct from r.

Alternative implementation — Clear the owner and discard r, then allocate a fresh object.

Distinguishing public observation — Both pins preserve ordinary return and reuse. Counts at start and after each operation are 0,0,1,0. r is linked on borrow and unlinked at release. t is r and is linked.

Independent control — s3

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — s3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/553291b529d4c42593e8a2849be63fa7d6a37532c4862ac1dec0832ac5de49d4.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "counts=0,0,1,0|links=true,false,true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "counts=0,0,1,0|links=true,false,true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Variation · s2

Both pins yield counts 0,0,0,1. At the second borrow r and t are distinct and both linked. At the release r becomes unlinked and t stays linked.

Repeat S1, reversing only the order of release(r) and borrow(t).

An empty concrete deque constructs a fresh recycler. The first borrower still holds r at the second borrow.

Falsifier — An alias, an exception, an early pool entry or a change to the outstanding t link.

Alternative implementation — Make an outstanding recycler available before its owner releases it.

Distinguishing public observation — Both pins yield counts 0,0,0,1. At the second borrow r and t are distinct and both linked. At the release r becomes unlinked and t stays linked.

Independent control — s3

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — s3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/6a5d965c9f67b356085487c1a25cea516ee11f2e275519fb8939f289d7c45477.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "counts=0,0,0,1|distinct=true|beforeRelease=true,true|afterRelease=false,true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "counts=0,0,0,1|distinct=true|beforeRelease=true,true|afterRelease=false,true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Control · s3

Both pins give (A,B) counts (0,0) initially and after each initial borrow, then (1,0), (1,0), (0,0). At release r alone becomes unlinked. t is fresh, distinct from s and r. u is r. All three held objects end linked.

Borrow r from A and s from fresh B. Release r. Borrow t from B while s stays held. Borrow u from A.

A and B are separately constructed deques. Only A has received an object.

Falsifier — B supplies r or s, A loses r, a held link changes, a count differs or an operation throws.

Alternative implementation — Deliver the released recycler to a shared queue used by both pools.

Distinguishing public observation — Both pins give (A,B) counts (0,0) initially and after each initial borrow, then (1,0), (1,0), (0,0). At release r alone becomes unlinked. t is fresh, distinct from s and r. u is r. All three held objects end linked.

Independent control — s4

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — s4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/5047d187513986c90dd8c7cf23fa6c7f29dd3dbc29c70fa860793fa1d1dbb52c.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "counts=00,00,00,10,10,00|release=false,true|freshB=true|sameA=true|held=true,true,true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "counts=00,00,00,10,10,00|release=false,true|freshB=true|sameA=true|held=true,true,true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Control · s4

Both pins keep r unlinked throughout. Counts are 0,0,0,1,0. The last raw borrow returns r.

From fresh A call acquirePooled() directly. Read its link, invoke releaseToPool() on this unlinked r, then use A.releasePooled(r) and A.acquirePooled().

RecyclerPool documents direct acquire and direct release as the unlinked pair. An empty owner supplies no callback.

Falsifier — A linked read, an entry after the empty release, a lost identity, an exception or a wrong count.

Alternative implementation — Always install an owner, even on a direct borrow.

Distinguishing public observation — Both pins keep r unlinked throughout. Counts are 0,0,0,1,0. The last raw borrow returns r.

Independent control — s3

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — s3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/17e64cf6d0cc34e1bb3a0d7ba3886f7b98ae6a213f9b189efe06307f88734210.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "counts=0,0,0,1,0|alwaysUnlinked=true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "counts=0,0,0,1,0|alwaysUnlinked=true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Challenge · s5

Both pins preserve the full S1 prefix. The extra borrow returns a distinct linked u with t still linked and count zero.

Complete S1, keep t held, then borrow u from A again.

One returned object can supply the first borrower once. The second borrower needs a fresh recycler.

Falsifier — A second-borrow exception, alias, lost link or any divergence in the count history.

Alternative implementation — Queue r twice on a single release. A first successful reborrow alone would miss the duplicate.

Distinguishing public observation — Both pins preserve the full S1 prefix. The extra borrow returns a distinct linked u with t still linked and count zero.

Independent control — s3

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — s3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/1189d426ffae0dc7703095914595f7fac37473b710dde953f444205a541254b0.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "counts=0,0,1,0,0|links=true,false,true|same=true|extraDistinct=true|held=true,true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "counts=0,0,1,0,0|links=true,false,true|same=true|extraDistinct=true|held=true,true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Control · occupied-non-null

The occupied non-null link to B reaches the duplicate handler with IllegalStateException on both pins. A retains the only right of return and lends r again.

Create independent deques A and B. Borrow r from A, then call r.withPool(B) inside a duplicate-binding handler with an outer RuntimeException handler. Read both counts and the link at the handler, release r, and borrow t from A. Stop with t held.

An occupied recycler rejects a second non-null owner. The two independent deque counts and the next A borrower identify which owner was retained.

Falsifier — A different handler or exact exception class, any change to the incumbent link at rejection, any unexpected count or return, or a distinct A reborrow.

Alternative implementation — The rejected relink silently changes the destination, or the caller enters the same handler for both invalid arguments on the landing.

Distinguishing public observation — Check the selected Java catch clause, runtime exception class, both deque counts, visible link and identity on reborrow.

Independent control — s3

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — s3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/5cf9f925622245571bff9b8ba5cdde7eb869934d6f66784cd2fa18280197ea89.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "handler=duplicate/IllegalStateException|counts=00,00,00,10,00|links=true,true,false,true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "handler=duplicate/IllegalStateException|counts=00,00,00,10,00|links=true,true,false,true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Remaining defect · q6

For a caller that catches IllegalStateException on a duplicate link, r.withPool(null) on an occupied recycler reaches that handler on the parent. On the landing it escapes that handler with NullPointerException. On both pins A keeps its link and supplies the same recycler after release.

Create independent deques A and B. Borrow r from A, then call r.withPool(null) inside a duplicate-binding handler with an outer RuntimeException handler. Read both counts and the link at the handler, release r, and borrow t from A. Stop with t held.

The pinned parent tests the occupied slot before checking null. The landing checks null before its compare-and-set. Round 3 Q6 observed the corresponding handlers with a recording pool. Its precedence contract is the question for the maintainer.

Falsifier — A different handler or exact exception class, any change to the incumbent link at rejection, any unexpected count or return, or a distinct A reborrow.

Alternative implementation — The rejected relink silently changes the destination, or the caller enters the same handler for both invalid arguments on the landing.

Distinguishing public observation — Check the selected Java catch clause, runtime exception class, both deque counts, visible link and identity on reborrow.

Independent control — occupied-non-null

Remaining central question — Can two overlapping links both succeed, or can overlapping releases return one installation twice, on the original public path from actor construction through deque readback?

Independent control — occupied-non-null

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/receipts/093f52eaca458e03d9df0c8269c50b8e958072df98e89306cf18f0bc4e7ce507.json) · [Change plan](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "handler=duplicate/IllegalStateException|counts=00,00,00,10,00|links=true,true,false,true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)
- **fix** · finite original JVM · matched. {"return": "handler=outer/NullPointerException|counts=00,00,00,10,00|links=true,true,false,true|same=true"} [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/observations.json)

### Formal obligation · exclusive-overlapping-ownership

The parent permits overlapping links to install competing owners or two releases to deliver one installation twice. The landing should admit one winning installation or take, with the identical recycler reaching the incumbent pool once. The end-to-end property stays open on both pins.

Two public actors on one default recycler and the shipped deque, from thread construction through contested non-null links or releases, both method exits and subsequent deque borrowers.

The parent separates the owner read and write. The landing uses compare-and-set and a clearing exchange. The two-actor closure in round 8 has an exact normally returning leaf callback and pre-existing actors.

Falsifier — A parent-wide exclusivity proof contradicts the parent prediction. A landed schedule that overwrites an incumbent owner, loses its return, or lends the same object twice without an intervening return contradicts the landing prediction.

Independent control — s3

- **parent** · open · open. Q10, Q11 and the subsequent deque borrows in Q12 lack a parent schedule cover. The strict landed driver first stopped at java.lang.Thread.<init>()V. [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-acf96544/full-driver-parent-scope.json)
- **fix** · open · open. The landed full-driver check stopped at java.lang.Thread.<init>()V in PoolPrefix$Other.<init>, PC 1. [Evidence](runs/20261210-105006-pr-jackson-core-1825-review-acf96544/strict-full-driver-fix.json)

## Preservation and coverage

Registered controls include s3, s4, occupied-non-null.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 263.2 minutes after submission.

[`20261210-105006-pr-jackson-core-1825-review-d07f5f37` job specification](../../../../../../../jobs/2026/12/10/20261210-105006-pr-jackson-core-1825-review-d07f5f37.json)

[Change-plan attempt 20261210-105006-pr-jackson-core-1825-review-369715b2](runs/20261210-105006-pr-jackson-core-1825-review-369715b2/change-plan/result.json)

[`20261210-105006-pr-jackson-core-1825-review-369715b2` job specification](../../../../../../../jobs/2026/12/10/20261210-105006-pr-jackson-core-1825-review-369715b2.json)

[`20261210-105006-pr-jackson-core-1825-review-acf96544` job specification](../../../../../../../jobs/2026/12/10/20261210-105006-pr-jackson-core-1825-review-acf96544.json)

[Execution record and original classpath](runs/20261210-105006-pr-jackson-core-1825-review-acf96544/execution.json)

verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8/review.md

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
