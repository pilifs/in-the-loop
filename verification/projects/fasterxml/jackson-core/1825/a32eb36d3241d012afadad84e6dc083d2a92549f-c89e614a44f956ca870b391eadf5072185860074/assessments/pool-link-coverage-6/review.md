# Proof Workflow review

With two prepared releases on the repaired recycler, one installed recording pool received exactly one typed entry on every completed path. An empty recycler returned silently on both actors. The check covered 12,264 complete instruction orders and 50,425 prefixes. The paired JVM controls and the earlier public histories have separate results below.

[Previous assessment](../pool-link-coverage-5/review.md)

**Primary intent — open on both revisions.** Q10–Q12 concern controlled finite caller histories. Q13/Q14 stop each actor at original null return or typed callback entry. Arbitrarily delayed actors may remain pending.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

## Two repaired releases through typed callback entry

With A or B installed, the first exchanging actor reached that exact pool with the original recycler. Every prefix had at most one entry for the installation. Its peer could return before or after the winner entered the typed callback. With an empty cell both actors returned silently. [Collected proof](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-entry.json)

| Initial cell | Complete orders | Prefixes | Actor-labelled prefix edges | Typed entries per completed path |
|---|---:|---:|---:|---:|
| A | 6,006 | 24,751 | 24,750 | 1 |
| B | 6,006 | 24,751 | 24,750 | 1 |
| empty | 252 | 923 | 922 | 0 |

Every step executes one original instruction. The checker kept the peer enabled after typed entry, rejected 12 deliberate alterations, and matched 18 distinct labelled transitions and 11 states in the 656-edge, 160-state permission model. Empty exchanges retain their actor label. [Concrete frame graph](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-prefixes.json.gz)

The two clearing exchanges require sequential consistency and the same safely published, initialized receiver. The actual defining loader accepted both recording pools and the original recycler. [JVM observations](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-loader.txt) · [Four bound classes](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-classes.zip)

The occupied path stops before the first instruction of the typed callback. A cast, linkage or allocation failure could leave a cleared slot without a typed entry. The empty path reaches the original return at PC 27. Deriving the entry frames from public calls first stops at thread construction in `PoolPrefix$Other.<init>`. [Original strict stop](../pool-link-coverage-3/runs/20261206-071605-pr-jackson-core-1825-review-794919a7/strict-fix.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-e08e8f2d47ce-brief`), 2026-12-07T08:20:21Z: Bind the repaired two-release interval and add three public control histories for callback and deque observations. Why: The frozen seven obligations and their controls stay on the original pair. A public callback boundary and a completed deque return supply independently measurable narrower histories. Each remains distinct from the earlier capture cut. Changes: check, control, observation, question. [Record](plan-revisions/1.json)

**Parent `a32eb36d3241`.** Open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later.

**Landed revision `c89e614a44f9`.** Open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1825) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q10

The right to return r is spent once. The parent lacks that property here, entering A first on R then on L. The landing enters A only on L. All entries receive r, both releases return normally, and r ends unlinked.

One successful r.withPool(A). Gate L just after its release has saved the selected owner. Run R.releaseToPool() through return, then finish L. Both callbacks are nonthrowing and non-reentrant.

WithPool releases to the owner of one installed link. Two parent reads can save that owner before either clears. The first clearing exchange takes the only installation on the landing.

Falsifier — Any other ordered typed-entry sequence, receiver, argument, release completion or final linked bit.

Independent control — q3

- **parent** · open · open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/history-scope.json)
- **fix** · open · open. No independent record of the full designated caller history with actor, owner, argument and both normal exits. The recorded callback-entry handoff begins later. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/history-scope.json)

### Variation · q11

Parent enters A first on L then on R. The landing enters A only on R. Every entry receives r. Both calls return normally and r ends unlinked.

Reverse only actor priority in Q10. R reaches the identical cut first, L completes, then R resumes. Keep the recycler, installation at A, actor names, callback, gates and samples fixed.

The public operation assigns no preference to L or R. Reversing their positions transfers the first capture and leaves the ownership rule intact.

Falsifier — The original actor stays the fixed winner, the parent entries fail to reverse, or receiver, argument, completion order or post-state differs.

Independent control — q3

- **parent** · open · open. The reverse priority needs its own complete original caller recording. The reversed callback-entry handoff begins later. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/history-scope.json)
- **fix** · open · open. The reverse priority needs its own complete original caller recording. The reversed callback-entry handoff begins later. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/history-scope.json)

### Control · q3

Both: false and zero entries across the empty release. The link returns r. B raises exactly IllegalStateException with (true,0) at catch. The next release enters A(r,false) once. The last release is silent and r ends unlinked.

On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more.

The public owner contract gives a fresh recycler no delivery. The rejected attempt creates no second owner. The eventual callback independently identifies the retained owner.

Falsifier — An early entry, B receiving r, loss of A, a second delivery, a different exception or a linked final read.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/receipts/2877a854a7a102d7784b1a4669c0415e2bf53027947c4e50d01f4eb4f264a876.json) · [Change plan](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=false:0,false:0|link=r|duplicate=IllegalStateException,true:0|A(r,false)|end=false:1"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)

### Control · q4

Both: first A(r,false), then r unlinked, s linked, zero entries at B and readback identical to m. Releasing r again adds nothing. Only then B(s,false). Both end unlinked.

Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s.

Each allocation owns its own pool cell. Public buffer readback independently identifies the adjacent live array element, and releasing s identifies its owner.

Falsifier — A wrong owner, callback argument, linked bit, count or order, or a different marker array.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/receipts/a3e9ca6d7b9c54891fc6e416ea94ce4e3a3b9fa1a4dc9f5fab46c023fe473ba9.json) · [Change plan](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)
- **fix** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)

### Challenge · q12

On each pin the first acquisition after the race returns the original r. Parent's second acquisition throws exactly IllegalStateException and leaves the first r linked. Landing returns a different linked recycler s, with r still linked. The deque is empty after the two attempts.

Use a fresh nonshared JsonRecyclerPools.newConcurrentDequePool() as the sole pool. Obtain r with acquireAndLinkPooled(), apply Q10's L-first schedule with the shipped deque callback through both returns, then acquireAndLinkPooled() twice without releasing the first acquisition.

ConcurrentDequePoolBase appends each delivered reference and polls the oldest on acquisition. Its concrete pool creates a fresh BufferRecycler when empty. The default acquire-and-link method links the object just polled. A duplicate retained r cannot be linked while the first acquisition holds it.

Falsifier — A different first recycler, an unexpected second return or exception, loss of the first live link, an unlinked new object, or a nonempty deque after the second attempt.

Independent control — q4

- **parent** · open · open. No paired original deque borrower readback after the registered overlapping returns. The serial deque control has one completed release. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/history-scope.json)
- **fix** · open · open. No paired original deque borrower readback after the registered overlapping returns. The serial deque control has one completed release. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/history-scope.json)

### Formal obligation · q13

On every prefix at most one typed entry spends i. At both endpoints exactly the first exchanging actor has entered that very pool with r for i. Its peer has returned through the null branch. The parent admits the duplicate in Q10 and Q11.

Two initialized non-reentrant repaired release frames at the same clearing exchange. The initial slot contains one marked installation i of A or B. All actor-labelled finite prefixes through each endpoint under the registered premises.

The shared slot contains the sole right until its clearing exchange. That actor alone can carry it from the returned value to a private local and through a resolved forwarding bridge to the typed method. Independent equations enumerate and label each eligible next step.

Falsifier — An omitted enabled actor, a mismatched exchanged value or mark, wrong receiver or argument, a bridge counted as a typed entry, a lost or duplicate entry, or an occupied fully traversed path with a different winner.

Independent control — q4

- **parent** · outside repaired interval · outside the registered repaired interval. This compiled interval starts at the repaired atomic exchange.
- **fix** · conditional compiled-step proof · established. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-entry.json)

### Formal obligation · q14

Entry count is zero throughout, and both fully traversed endpoints are original normal returns. The parent also predicts silent releases from empty with no intervening writer. The exhaustive compiled interval is requested only on the landing.

Same two repaired release frames and all labelled prefixes, starting with a genuinely empty slot and no installation. Both null branches extend to original normal return.

Neither exchange has an owner to take. The independent null-branch equation supplies no dispatch, and requires an actual return on each frame.

Falsifier — An invented mark or callback, a missing peer path, or a terminal recorded before both original returns.

Independent control — q3

- **parent** · outside repaired interval · outside the registered repaired interval. This compiled interval starts at the repaired atomic exchange.
- **fix** · conditional compiled-step proof · established. [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/callback-entry.json)

### Preservation · q10-entry

On both revisions only L delivers the identical unlinked recycler. R then L return normally and r stays unlinked.

A single public link of r to a recording pool. After L enters its typed recording callback on A, R calls release and returns. Then L returns.

The callback is already observing the cleared owner. The peer can inspect the same recycler while that user callback is pending.

Falsifier — An extra entry, wrong receiver, argument, link bit or completion order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/receipts/55f1d226dc89d1701bad5bf42b3899d1ceede8a4474e1b691b7f2cfd7af20d65.json) · [Change plan](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "entries=L:A(r,false)|returns=R,L|linked=false"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)
- **fix** · finite original JVM · matched. {"return": "entries=L:A(r,false)|returns=R,L|linked=false"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)

### Variation · q11-entry

On both revisions only R delivers the identical unlinked recycler. L then R return normally and r stays unlinked.

A single public link of r to a recording pool. After R enters its typed recording callback on A, L calls release and returns. Then R returns.

The callback is already observing the cleared owner. The peer can inspect the same recycler while that user callback is pending.

Falsifier — An extra entry, wrong receiver, argument, link bit or completion order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/receipts/bdfef38966c48a922b63d276a4b8c42dd11f7191d63219e52f6078325f7f9ceb.json) · [Change plan](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "entries=R:A(r,false)|returns=L,R|linked=false"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)
- **fix** · finite original JVM · matched. {"return": "entries=R:A(r,false)|returns=L,R|linked=false"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)

### Control · q12-serial

On both revisions the first borrower gets r and the second gets a different linked recycler. Both stay linked and the deque ends empty.

Acquire and link from a new private concurrent deque. Complete one release, then acquire twice while retaining the first borrower.

One returned object can satisfy one acquisition. The empty deque creates a second recycler.

Falsifier — A wrong object, unlinked borrower, exception or retained deque entry.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/receipts/74dda2936b30963f380093ea1a6dc043cd9ec18461163ae6f80963a71ce86056.json) · [Change plan](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "first=r|second=fresh|rLinked=true|secondLinked=true|pooledCount=0"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=r|second=fresh|rLinked=true|secondLinked=true|pooledCount=0"} [Evidence](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/observations.json)

## Preservation and coverage

Registered controls include q3, q4, q12-serial.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 104.7 minutes after submission.

[Change-plan attempt 20261207-065001-pr-jackson-core-1825-review-ca2f0c2f](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/change-plan/result.json)

[`20261207-065001-pr-jackson-core-1825-review-ca2f0c2f` job specification](../../../../../../../jobs/2026/12/07/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f.json)

[Execution record and original classpath](runs/20261207-065001-pr-jackson-core-1825-review-ca2f0c2f/execution.json)

EW-1 is applied via the round-3 PoolFixture, using #1695's ordered recorder and #1693's argument-identity observation. Preserve Q1–Q5 and Q9 at their original evidence commitments. Q3 and Q4 supply independent controls in this plan.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
