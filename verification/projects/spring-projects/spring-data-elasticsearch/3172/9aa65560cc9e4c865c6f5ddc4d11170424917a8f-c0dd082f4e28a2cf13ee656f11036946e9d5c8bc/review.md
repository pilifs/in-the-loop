# Proof Workflow review

Spring Data Elasticsearch #3172 · Reuse a criteria hash without making equal keys diverge

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `D04.5` · Predict equal keys on both, with equal hashes and hit 7 → unequal hashes and miss. No key changes after insertion. The parent `9aa65560cc9e` returned `field=b, equals=true/true, equalHash=true, self=7, fresh=7`. The merge `c0dd082f4e28` returned `field=b, equals=true/true, equalHash=false, self=7, fresh=null`. [Claim](#remaining-defect--d045) · [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json) · candidate [`RC-a327f59881`](../../../../../review-candidates.md#rc-a327f59881)
- `D04.6` · Both keys should compare equal both ways. Predict equal hashes and lookup 7 on the parent, differing hashes and a miss on the landing. The parent `9aa65560cc9e` returned `negated=true, equals=true/true, equalHash=true, self=7, fresh=7`. The merge `c0dd082f4e28` returned `negated=true, equals=true/true, equalHash=false, self=7, fresh=null`. [Claim](#remaining-defect--d046) · [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json) · candidate [`RC-8b3cb068e7`](../../../../../review-candidates.md#rc-8b3cb068e7)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Use a fully constructed receiver and a fresh map, with no mutation during residency. Count calls rather than elapsed time. D04.6–7 test a retained child. Timings and other mutable state remain open. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: spring-data-build at e357e6ada5b8 (4.0.0-SNAPSHOT), spring-data-commons at 44f0f3188be2 (4.0.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree fe0d8f3d6ef7 (receipt a684ccd249c3). [Setup receipt](../../../../../readiness/receipts/34e04c0cfb5f24f1f09685cb544fef61d52fd85d1cd55fa5fec744ae37a084da.json)

**Parent `9aa65560cc9e`.** The original JVM observation was `{"return": "reads=2, fieldCalls=2, stable=true"}`.

**Landed revision `c0dd082f4e28`.** The original JVM observation was `{"return": "reads=2, fieldCalls=0, stable=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/9aa65560cc9e4c865c6f5ddc4d11170424917a8f...c0dd082f4e28a2cf13ee656f11036946e9d5c8bc) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3172) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D04.1

Two field hash calls → zero. Both return the same criterion hash on both reads within each run.

Call `hashCode()` twice on one untouched criterion after resetting the counter. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

The caller-supplied field observes repeated evaluation directly. Reuse should avoid re-reading it.

Falsifier — A field invocation on a merged read, or changing hash for an unchanged criterion.

Alternative implementation — A field invocation on a merged read, or changing hash for an unchanged criterion.

Distinguishing public observation — Call `hashCode()` twice on one untouched criterion after resetting the counter. Two field hash calls → zero. Both return the same criterion hash on both reads within each run.

Independent control — D04.3 · Build two ordinary `new Criteria("a")` instances and a third for `b`. Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects.

Independent control — D04.3

- **parent** · finite original JVM · matched. {"return": "reads=2, fieldCalls=2, stable=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "reads=2, fieldCalls=0, stable=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

### Variation · D04.2

Five field calls → zero, with one stable result per run.

Change only the number of reads from two to five. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

Repeated lookups require no intervening writes.

Falsifier — Field work grows on the merge or one result changes.

Alternative implementation — Field work grows on the merge or one result changes.

Distinguishing public observation — Change only the number of reads from two to five. Five field calls → zero, with one stable result per run.

Independent control — D04.3 · Build two ordinary `new Criteria("a")` instances and a third for `b`. Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects.

Independent control — D04.3

- **parent** · finite original JVM · matched. {"return": "reads=5, fieldCalls=5, stable=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "reads=5, fieldCalls=0, stable=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

### Control · D04.3

Both revisions give equal hashes and equality for the pair, inequality to the third.

Build two ordinary `new Criteria("a")` instances and a third for `b`. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects.

Falsifier — An equal pair with unequal hashes or an ignored field name.

Alternative implementation — An equal pair with unequal hashes or an ignored field name.

Distinguishing public observation — Build two ordinary `new Criteria("a")` instances and a third for `b`. Both revisions give equal hashes and equality for the pair, inequality to the third.

Independent control — D04.3 · Build two ordinary `new Criteria("a")` instances and a third for `b`. Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects.

Independent control — D04.3

- **parent** · finite original JVM · matched. {"return": "equals=true/true, equalHash=true, other=false"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "equals=true/true, equalHash=true, other=false"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

### Challenge · D04.4

Both yield `[7,null]`.

Call `.not()` on one newly built `Criteria("a")`, then store it in a fresh map with value 7. Look up with a separate `new Criteria("a").not()` and an unnegated key. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

Negation changes the query. A matching, independently made key should retrieve it.

Falsifier — A miss with the negated key or hit with the unnegated one.

Alternative implementation — A miss with the negated key or hit with the unnegated one.

Distinguishing public observation — Call `.not()` on one newly built `Criteria("a")`, then store it in a fresh map with value 7. Look up with a separate `new Criteria("a").not()` and an unnegated key. Both yield `[7,null]`.

Independent control — D04.3 · Build two ordinary `new Criteria("a")` instances and a third for `b`. Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects.

Independent control — D04.3

- **parent** · finite original JVM · matched. {"return": "negated=7, plain=null"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "negated=7, plain=null"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

### Remaining defect · D04.5

Predict equal keys on both, with equal hashes and hit 7 → unequal hashes and miss. No key changes after insertion.

Construct `k = new Criteria(field)` with `field = new SimpleField("a")`. Call `field.setName("b")` before inserting `(k,7)` in a new map. Compare and look up with fresh `new Criteria("b")`. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

Criteria retains the mutable field. Equality reads its current name, but a cached hash has no notification of the external rename.

Falsifier — If both equal keys still hash equally and retrieve 7 on the merge, the predicted divergence is absent.

Alternative implementation — If both equal keys still hash equally and retrieve 7 on the merge, the predicted divergence is absent.

Distinguishing public observation — Construct `k = new Criteria(field)` with `field = new SimpleField("a")`. Call `field.setName("b")` before inserting `(k,7)` in a new map. Compare and look up with fresh `new Criteria("b")`. Predict equal keys on both, with equal hashes and hit 7 → unequal hashes and miss. No key changes after insertion.

Independent control — D04.3 · Build two ordinary `new Criteria("a")` instances and a third for `b`. Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects.

Independent control — D04.3

- **parent** · finite original JVM · matched. {"return": "field=b, equals=true/true, equalHash=true, self=7, fresh=7"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "field=b, equals=true/true, equalHash=false, self=7, fresh=null"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

### Remaining defect · D04.6

Both keys should compare equal both ways. Predict equal hashes and lookup 7 on the parent, differing hashes and a miss on the landing.

Attach b to a with and(Criteria), then negate b before inserting a. Compare with freshly composed a and already negated b. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

The chain keeps a reference. Negation recomputes the child hash on the landing without notifying its owner. All writes finish before insertion.

Falsifier — An unchanged child, unequal keys or a landing that still gives equal hashes and a hit.

Alternative implementation — An unchanged child, unequal keys or a landing that still gives equal hashes and a hit.

Distinguishing public observation — Attach b to a with and(Criteria), then negate b before inserting a. Compare with freshly composed a and already negated b. Both keys should compare equal both ways. Predict equal hashes and lookup 7 on the parent, differing hashes and a miss on the landing.

Independent control — D04.7 · Negate b before attaching it to a. Insert only the finished chain, then probe with a separately constructed identical chain. Attachment can see the final state of the child. No later edits need to propagate.

Independent control — D04.7

- **parent** · finite original JVM · matched. {"return": "negated=true, equals=true/true, equalHash=true, self=7, fresh=7"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "negated=true, equals=true/true, equalHash=false, self=7, fresh=null"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

### Control · D04.7

Both show a negated child, symmetric equality, equal hashes and hits for the original and rebuilt key.

Negate b before attaching it to a. Insert only the finished chain, then probe with a separately constructed identical chain. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2.

Attachment can see the final state of the child. No later edits need to propagate.

Falsifier — An absent negation, unequal keys or failure to retrieve 7.

Alternative implementation — An absent negation, unequal keys or failure to retrieve 7.

Distinguishing public observation — Negate b before attaching it to a. Insert only the finished chain, then probe with a separately constructed identical chain. Both show a negated child, symmetric equality, equal hashes and hits for the original and rebuilt key.

Independent control — D04.7 · Negate b before attaching it to a. Insert only the finished chain, then probe with a separately constructed identical chain. Attachment can see the final state of the child. No later edits need to propagate.

Independent control — D04.7

- **parent** · finite original JVM · matched. {"return": "negated=true, equals=true/true, equalHash=true, self=7, fresh=7"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)
- **fix** · finite original JVM · matched. {"return": "negated=true, equals=true/true, equalHash=true, self=7, fresh=7"} [Evidence](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/observations.json)

## Preservation and coverage

Registered controls include D04.3, D04.7.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.4 minutes after submission.

[`20261215-023957-spring-05-data-obser-d04-6b4c6045` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d04-6b4c6045.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/fresh-builds.json)

- fix spring-data-elasticsearch-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

## Setup limitation

Compilation failed with the served Commons snapshot after its type APIs moved. Reconstructed Spring Data 4.0.0-SNAPSHOT parent e357e6ada5b8 and Commons 44f0f3188be2. Exact historical snapshot bytes remain unavailable.

- [Initial consumer stop](../../../../../results/2026/12/15/20261215-010323-resolve-18f5cac7bc84-d04-build-the-jars/outputs/verification/readiness/receipts/18f5cac7bc84f602b8add297692d9c7923a51e3572177a00d982544c18cca68c.json)
- [Reconstruction](../../../../../readiness/receipts/a684ccd249c30db8b97943b8ccf968988bf6111acc3911cdf516836fd36e65d3.json)
- [Build with reconstructed inputs](../../../../../readiness/receipts/34e04c0cfb5f24f1f09685cb544fef61d52fd85d1cd55fa5fec744ae37a084da.json)

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d04-6b4c6045/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e. Shared Fields.java from verification/projects/spring-projects/spring-data-elasticsearch/2859/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401-205d74b6dbdfc640c212d3421ef31bf47e278401/public/caller in the same registration, compiled separately.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
