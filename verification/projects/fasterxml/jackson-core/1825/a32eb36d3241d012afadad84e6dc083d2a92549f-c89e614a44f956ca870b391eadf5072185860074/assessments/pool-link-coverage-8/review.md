# Proof Workflow review

Every finite prefix of overlapping calls has at most one typed delivery per installation. Each completed wave of one link and two releases delivers the same recycler exactly once to the installed pool. These inductions cover the repaired implementation with the registered returning leaf.

[Previous assessment](../pool-link-coverage-7/review.md)

**Primary intent — open on both revisions.** Two existing actors, a safely published exact default receiver, one owner slot, two named non-null pools, the exact leaf dispatch and sequential consistency. No fairness assumption, deadline or guarantee of future completion.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

## Repeated public links and releases

| Repaired claim | Result | Reachable states | Labelled edges | Independent JVM control |
|---|---|---:|---:|---|
| [Q17](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/q17-history.json) | established | 90,194 | 184,444 | [Q19](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/typed-entries.json) |
| [Q18](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/q18-history.json) | established | 2,666 | 4,932 | [Q20](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/typed-entries.json) |

The proof starts with two existing actors and one safely published recycler. Both the strong CAS and clearing exchange use sequential consistency. Callbacks use the exact returning leaf. The first unsupported operation in the full driver is the platform thread constructor. [Original strict-checker receipt](../pool-link-coverage-3/runs/20261206-071605-pr-jackson-core-1825-review-794919a7/strict-fix.json)

[Claims and evidence by changed subject](subject-evidence.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-f5629b01bee8-brief`), 2026-12-07T13:30:03Z: Bind the compiled leaf, four original-JVM controls and both cyclic public-call questions to the frozen pair. Why: Each repaired induction needs its own unchanged observer and an original-instruction successor relation through the public exits. The two domains and their predictions were registered during generation. Changes: check, observation. [Record](plan-revisions/1.json)

## Maintainer input

- When an already-linked recycler receives withPool(null), should the existing owner take precedence so callers can catch IllegalStateException, or is rejecting null first with NullPointerException the intended behavior?

**Parent `a32eb36d3241`.** Open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later.

**Landed revision `c89e614a44f9`.** Open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1825) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q10

The right to return r is spent once. The parent lacks that property here, entering A first on R then on L. The landing enters A only on L. All entries receive r, both releases return normally, and r ends unlinked.

Round 6 Q10 at the original owner-capture observation point. One marked link of r to A and two releases, with L first at capture. Observe the ordered typed records and both normal exits.

A gets one return for its one installation. The PR reports that the parent can return it twice. The fixed clearing exchange assigns the installed value to a single actor.

Falsifier — Any other ordered typed-entry sequence, receiver, argument, release completion or final linked bit.

Independent control — q3

- **parent** · open · open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json)
- **fix** · open · open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json)

### Variation · q11

Parent enters A first on L then on R. The landing enters A only on R. Every entry receives r. Both calls return normally and r ends unlinked.

Round 6 Q11 at the Q10 owner-capture point. Change only the order of the two actors, R first instead of L, keeping the same receiver, installation, callback and observation points.

The public operation assigns no preference to L or R. Reversing their positions transfers the first capture and leaves the ownership rule intact.

Falsifier — The original actor stays the fixed winner, the parent entries fail to reverse, or receiver, argument, completion order or post-state differs.

Independent control — q3

- **parent** · open · open. The reverse priority needs its own complete original caller recording. The reversed callback-entry handoff begins later. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json)
- **fix** · open · open. The reverse priority needs its own complete original caller recording. The reversed callback-entry handoff begins later. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json)

### Control · q3

Both: false and zero entries across the empty release. The link returns r. B raises exactly IllegalStateException with (true,0) at catch. The next release enters A(r,false) once. The last release is silent and r ends unlinked.

On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more.

The public owner contract gives a fresh recycler no delivery. The rejected attempt creates no second owner. The eventual callback independently identifies the retained owner.

Falsifier — An early entry, B receiving r, loss of A, a second delivery, a different exception or a linked final read.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/receipts/85a78ed159d46b177613a26372e839a51edd89f01347ad4b7ef93b19a3ff4529.json) · [Change plan](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)

### Control · q4

Both: first A(r,false), then r unlinked, s linked, zero entries at B and readback identical to m. Releasing r again adds nothing. Only then B(s,false). Both end unlinked.

Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s.

Each allocation owns its own pool cell. Public buffer readback independently identifies the adjacent live array element, and releasing s identifies its owner.

Falsifier — A wrong owner, callback argument, linked bit, count or order, or a different marker array.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/receipts/b194527b5704b2475eb90e278152f3a4689aa5fb705836e9025b06a5530f9ffd.json) · [Change plan](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)
- **fix** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)

### Challenge · q12

On each pin the first acquisition after the race returns the original r. Parent's second acquisition throws exactly IllegalStateException and leaves the first r linked. Landing returns a different linked recycler s, with r still linked. The deque is empty after the two attempts.

Round 6 Q12 at its original borrower observation point. A fresh shipped concurrent deque supplies r. Observe two acquireAndLinkPooled() calls after both releases in Q10's L-first history have returned, retaining the first borrower throughout.

ConcurrentDequePoolBase appends each delivered reference and polls the oldest on acquisition. Its concrete pool creates a fresh BufferRecycler when empty. The default acquire-and-link method links the object just polled. A duplicate retained r cannot be linked while the first acquisition holds it.

Falsifier — A different first recycler, an unexpected second return or exception, loss of the first live link, an unlinked new object, or a nonempty deque after the second attempt.

Independent control — q4

- **parent** · open · open. No paired original deque borrower readback after the registered overlapping returns. The serial deque control has one completed release. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json)
- **fix** · open · open. No paired original deque borrower readback after the registered overlapping returns. The serial deque control has one completed release. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/prior-scope.json)

### Formal obligation · q17

For every finite prefix, each successful installation permits at most one actual typed entry, on its exact pool with r. Failed links create no installation. An empty exchange adds no entry. A pending callback or release may end the prefix. This induction applies only to the fix; the parent's split capture and clear admit duplicate delivery for one installation.

On the repaired class either idle actor may invoke a public non-null link to A or B, or release, after any reachable prefix. It may invoke again after its genuine normal return or duplicate-link exception. Admit arbitrary overlaps and repeated installations of the same Java object.

A successful empty-to-pool CAS is the sole creator of an installation. A clearing exchange transfers its unique reference to one actor, and typed entry on that reference spends the selected permission. Check this correspondence on the authenticated permission graph against independently derived original steps and the Q19 JVM observer.

Falsifier — Two entries spend one selected installation, an unentitled callback, a missing peer or selection, a wrong receiver or mark for an older A, an erased failed CAS/empty clear, or an unmatched original failure/exit or restart edge.

Independent control — q19

- **parent** · outside repaired induction · outside the registered repaired induction. The compiled induction is registered on the repaired revision.
- **fix** · cyclic original-instruction refinement · established. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/q17-history.json)

### Formal obligation · q18

Every prefix has at most one typed entry for each installation. At the end of every completed wave the installed pool has received the identical r exactly once, both releases have returned, the cell is empty, and another public link from that state can start the next wave. The parent's one-wave duplicate-delivery case already violates the guarantee.

On the repaired class complete one public link on an empty r to A or B, then let each actor release exactly once in all admitted interleavings to both real returns. From the resulting idle empty state allow another wave and repeat without a bound on their number.

Exactly one of the two exchanges in a completed wave can take the sole installed value. Both public releases have actually returned, so the non-null path has already entered and returned from the bound callback. Check closure of the return-to-invocation cycle for A followed by A and A followed by B, with the independent Q20 serial receiver and checked empty release.

Falsifier — A completed wave has zero or two entries, a wrong pool or original argument, either release still pending, a live owner at both returns, a missing winning order, or a missing next invocation from a reachable wave boundary.

Independent control — q20

- **parent** · outside repaired induction · outside the registered repaired induction. The compiled induction is registered on the repaired revision.
- **fix** · cyclic original-instruction refinement · established. [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/q18-history.json)

### Control · q19

On both revisions the empty release returns normally with zero entries. Both successful links return the identical r. B throws exactly IllegalStateException with A still installed and zero entries at catch. The next two drains return normally and enter only A(r), raising the cumulative count first to one and then to two. r ends unlinked.

Start fresh empty r with distinct exact leaf instances A and B. Release empty r. Link r to A and attempt B while occupied. At catch record exception and retained link. Release r, link the same r to the very same A again, then release again. Count typed entries cumulatively at the empty release and both successful drains.

Two serial installations are independently known from their successful public returns. Two distinct releases of the same receiver and pool must give two independently observable entries to the same typed method. A failed B installation confers no delivery.

Falsifier — The JVM observer confuses one entry with two, counts the bridge or empty release, sees B receive r, loses a link/return, changes the exception or post-state, or misidentifies the argument.

Independent control — q20

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/receipts/da0034fd0a6a262a011f0663d552f339e55b64e366158d3351a2e17983487c69.json) · [Change plan](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "entries=empty:0,first:1,second:2|typed=A(r),A(r)|links=r,r|duplicate=IllegalStateException|end=false"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)
- **fix** · finite original JVM · matched. {"return": "entries=empty:0,first:1,second:2|typed=A(r),A(r)|links=r,r|duplicate=IllegalStateException|end=false"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)

### Control · q20

Both revisions return r then s from the links. The initially empty release of s returns normally without an entry and leaves r linked. The first linked release of s enters B(s) once and leaves s unlinked. The second release of s is silent, with r still linked. Finally A(r) enters once on release of r and both end unlinked. All releases return normally.

On two fresh exact recyclers r and s, link r to A and retain that binding. Release still-empty s, link s to distinct B, release s, release s a second time, then release r. Read both linked flags at each cut and the exact typed events in order.

Each default recycler owns an independent cell. The two named pool instances and two distinct argument identities make a crossed delivery visible. A separate empty release checks silence and the later drain of r independently reads back its retained owner.

Falsifier — An early or repeated entry, wrong order, receiver, argument or return identity, a lost independent link, non-silent release of empty s, or a linked final read.

Independent control — q19

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/receipts/562294781b74ba9a2432114cc71f729ae3c51300cf2063126d35aacddac19fe7.json) · [Change plan](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "links=r,s|emptyEntries=0|typed=B(s),A(r)|secondReleaseSilent=true|rLinkedUntilLast=true|end=false,false"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)
- **fix** · finite original JVM · matched. {"return": "links=r,s|emptyEntries=0|typed=B(s),A(r)|secondReleaseSilent=true|rLinkedUntilLast=true|end=false,false"} [Evidence](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/observations.json)

## Preservation and coverage

Registered controls include q3, q4, q19, q20.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 66.8 minutes after submission.

[Change-plan attempt 20261207-123046-pr-jackson-core-1825-review-b22ca629](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/change-plan/result.json)

[`20261207-123046-pr-jackson-core-1825-review-b22ca629` job specification](../../../../../../../jobs/2026/12/07/20261207-123046-pr-jackson-core-1825-review-b22ca629.json)

[Execution record and original classpath](runs/20261207-123046-pr-jackson-core-1825-review-b22ca629/execution.json)

EW-1 uses the #1695 ordered recorder and the #1693 argument-identity check through #1825's recording fixture for the historical finite controls. Round 7 reached the recording callback's typed entry for a single initial installation and both returns from empty. Q17–Q20 add repeated public links and callable exits on an independently observed, normally returning leaf.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
