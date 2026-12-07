# Proof Workflow review

From two public releaseToPool() entries on the repaired recycler, the first actor to clear an installed pool entered that exact pool’s typed callback once with the original recycler. Its peer returned silently. With an empty cell both actors returned silently. These results cover every admitted order from method entry. The earlier caller histories that also require both release exits or later borrower observations remain open on both revisions.

[Previous assessment](../pool-link-coverage-6/review.md)

**Primary intent — open on both revisions.** Two existing actors, a single installation or an empty start, conditional successful paths and sequentially consistent exchange semantics. Arbitrary delay may leave an actor pending.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

## Two public releases on the repaired recycler

Both actors start at instruction zero on the same initialized receiver. Each can reach its exchange while its peer has yet to load a single operand. The table counts distinct orders, including orders that reach the same private frames. [Collected proof](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/release-from-entry.json)

| Initial cell | Complete orders | Prefixes | Last endpoint for a fixed first exchanger |
|---|---:|---:|---|
| A | 36,933,624 | 144,570,243 | 7,684,248 peer returns last, 10,782,564 first exchanger enters last |
| B | 36,933,624 | 144,570,243 | 7,684,248 peer returns last, 10,782,564 first exchanger enters last |
| empty | 705,432 | 2,704,155 | 214,578 peer returns last, 138,138 first exchanger returns last |

Across both choices of first exchanger, each actor returned last in 352,716 empty orders. The three domains together covered 74,572,680 complete orders and 291,844,641 prefixes. The checker rejected 6 alterations, including a missing overlap and substitutions of a receiver, index, endpoint event or actor. [Graph and control digests](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/release-from-entry.json)

Q15 establishes at most one typed entry at every occupied prefix and exactly one on completion. Q4 independently checked the adjacent byte-buffer identity and ownership of a separate recycler. Q16 establishes zero entries at every empty prefix and two original normal returns on completion. Q3 independently checked the empty release and retained owner. [Original public frames and enabled actors](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/public-release-prefixes.json.gz)

The original defining loader resolved the final handle and the receiver’s own 73-element array. A clear changed element 32 while the receiver fields, the adjacent marker at 33 and a second receiver’s owner retained their identities. [JVM coordinate observations](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/release-coordinates.txt) · [Four original classes](../pool-link-coverage-6/runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-classes.zip)

The actors already exist on a safely published receiver. Only their two sequentially consistent exchanges write. The occupied winner parks at PC 0 of `PoolFixture$Pool.releasePooled(BufferRecycler)`. The empty branch executes the original return at PC 27. Linkage, casts and frame allocation must succeed. In the full driver, the first unsupported operation is `java.lang.Thread.<init>()V` at PC 1 of `PoolPrefix$Other.<init>`. [First strict failure](../pool-link-coverage-3/runs/20261206-071605-pr-jackson-core-1825-review-794919a7/strict-fix.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-0561784f4790-brief`), 2026-12-07T10:36:43Z: Bind Q15 and Q16 to the public-entry checker and its two serial JVM controls. Carry the existing invalid-call compatibility question. Why: The two formal claims have different starting cells. Their predictions and the three broader caller histories stay as registered. The same earlier maintainer question keeps its candidate identity. Changes: check, observation, question. [Record](plan-revisions/1.json)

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

- **parent** · open · open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/history-scope.json)
- **fix** · open · open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/history-scope.json)

### Variation · q11

Parent enters A first on L then on R. The landing enters A only on R. Every entry receives r. Both calls return normally and r ends unlinked.

Round 6 Q11 at the Q10 owner-capture point. Change only the order of the two actors, R first instead of L, keeping the same receiver, installation, callback and observation points.

The public operation assigns no preference to L or R. Reversing their positions transfers the first capture and leaves the ownership rule intact.

Falsifier — The original actor stays the fixed winner, the parent entries fail to reverse, or receiver, argument, completion order or post-state differs.

Independent control — q3

- **parent** · open · open. The reverse priority needs its own complete original caller recording. The reversed callback-entry handoff begins later. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/history-scope.json)
- **fix** · open · open. The reverse priority needs its own complete original caller recording. The reversed callback-entry handoff begins later. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/history-scope.json)

### Control · q3

Both: false and zero entries across the empty release. The link returns r. B raises exactly IllegalStateException with (true,0) at catch. The next release enters A(r,false) once. The last release is silent and r ends unlinked.

On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more.

The public owner contract gives a fresh recycler no delivery. The rejected attempt creates no second owner. The eventual callback independently identifies the retained owner.

Falsifier — An early entry, B receiving r, loss of A, a second delivery, a different exception or a linked final read.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/change-plan/receipts/6f5647a976d425e5df557f6a01898cf670f5b634c811d0c153fd980472fc80d4.json) · [Change plan](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/observations.json)

### Control · q4

Both: first A(r,false), then r unlinked, s linked, zero entries at B and readback identical to m. Releasing r again adds nothing. Only then B(s,false). Both end unlinked.

Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s.

Each allocation owns its own pool cell. Public buffer readback independently identifies the adjacent live array element, and releasing s identifies its owner.

Falsifier — A wrong owner, callback argument, linked bit, count or order, or a different marker array.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/change-plan/receipts/8ac692aeeb01b19dd6b2e25394d2b5daa92dfbe0540be67af4acf0a8bb605013.json) · [Change plan](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/observations.json)
- **fix** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/observations.json)

### Challenge · q12

On each pin the first acquisition after the race returns the original r. Parent's second acquisition throws exactly IllegalStateException and leaves the first r linked. Landing returns a different linked recycler s, with r still linked. The deque is empty after the two attempts.

Round 6 Q12 at its original borrower observation point. A fresh shipped concurrent deque supplies r. Observe two acquireAndLinkPooled() calls after both releases in Q10's L-first history have returned, retaining the first borrower throughout.

ConcurrentDequePoolBase appends each delivered reference and polls the oldest on acquisition. Its concrete pool creates a fresh BufferRecycler when empty. The default acquire-and-link method links the object just polled. A duplicate retained r cannot be linked while the first acquisition holds it.

Falsifier — A different first recycler, an unexpected second return or exception, loss of the first live link, an unlinked new object, or a nonempty deque after the second attempt.

Independent control — q4

- **parent** · open · open. No paired original deque borrower readback after the registered overlapping returns. The serial deque control has one completed release. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/history-scope.json)
- **fix** · open · open. No paired original deque borrower readback after the registered overlapping returns. The serial deque control has one completed release. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/history-scope.json)

### Formal obligation · q15

For either installed pool on the fix, every prefix has at most one typed entry for its installation. At both endpoints together the first exchanger has entered that exact pool with r and its peer has returned silently. The parent lacks the single-delivery guarantee.

Start L and R independently at public releaseToPool() instruction zero on the same initialized exact default recycler. Check each finite labelled prefix through typed entry or silent return, once for an installation of A and separately for B.

The first atomic clear takes the only installed reference. Each actor's stable receiver fields still identify the same array and index after any peer step. The owned reference is passed through the checked bridge to the typed target.

Falsifier — A missing enabled step while a peer is loading or parked, a misbound array or index, wrong mark, actor, target or argument, or any terminal with a missing or duplicate typed entry.

Independent control — q4

- **parent** · outside repaired interval · outside the registered repaired interval. This compiled claim is registered only on the repaired implementation.
- **fix** · conditional compiled-step proof · established. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/release-from-entry.json)

### Formal obligation · q16

Both implementations predict silent releases from this empty receiver. For the compiled fix every prefix has zero entries and every completed order reaches two actual silent returns.

Same two public entries and finite prefixes, with the receiver empty and no installation. Follow each null path through its own original normal return.

A clearing exchange cannot deliver an owner from an initially empty cell when no other operation installs one. Each original null path leads to its actor's return.

Falsifier — An invented installation or dispatch, a missing enabled peer step, a substituted endpoint event or a finished order with either return pending.

Independent control — q3

- **parent** · outside repaired interval · outside the registered repaired interval. This compiled claim is registered only on the repaired implementation.
- **fix** · conditional compiled-step proof · established. [Evidence](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/release-from-entry.json)

## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 57.9 minutes after submission.

[Change-plan attempt 20261207-095055-pr-jackson-core-1825-review-8ec55ccb](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/change-plan/result.json)

[`20261207-095055-pr-jackson-core-1825-review-8ec55ccb` job specification](../../../../../../../jobs/2026/12/07/20261207-095055-pr-jackson-core-1825-review-8ec55ccb.json)

[Execution record and original classpath](runs/20261207-095055-pr-jackson-core-1825-review-8ec55ccb/execution.json)

EW-1 uses the earlier #1695 ordered recorder through #1825's PoolFixture with #1693's argument-identity check. Reuse round 6's five paired finite histories only at their documented boundaries, and its checked original suffix for Q15/Q16.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
