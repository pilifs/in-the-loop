# Proof Workflow review

Searching for the last occurrence of a slice should acquire the slice only once, including for a one-shot Iterable.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Predict −1 on both. The parent may probe hasNext but consumes zero items. The merge materializes [7,8] and consumes both in that order. The parent `607177756008` returned `-1,0`. The merge `6d4ac13c4485` returned `-1,2`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json) · candidate [`RC-80b516ab4a`](../../../../../review-candidates.md#rc-80b516ab4a)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `607177756008`.** The original JVM returned `{"return": "IllegalStateException,2"}`.

**Landed revision `6d4ac13c4485`.** The original JVM returned `{"return": "3,1"}`.

[Landed comparison](https://github.com/vavr-io/vavr/compare/607177756008736c272fc42bd371c0761eb3ab07...6d4ac13c448599ebfe36512a4cae7c00c6f861fe) · [Submitted PR](https://github.com/vavr-io/vavr/pull/3353) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect IllegalStateException on acquiring a second iterator. After, one acquisition and index 3.

Search for [1,2] in the vector.

Candidate starts for [1,2] are 0 and 3; a last-index search must return 3.

Falsifier — The merge traverses twice, throws or returns the earlier index.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/receipts/50fc4e7a54ac61b489edd551c61eae9e3aa966c4105a7228d33b24ba09b19f10.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "3,1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)

### Variation · q2

Before, expect the same second-acquisition failure. After, one acquisition and −1.

Reverse only the slice element order to [2,1].

The fixed vector contains no adjacent pair [2,1].

Falsifier — A reordered match is invented or only the no-match path still acquires twice.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/receipts/7fc1f1395f61b0a27655452d347f6bc34f7080997847aa73c2c75b7f0849afe9.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1,1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)

### Control · q3

Both return 3.

Use the ordinary repeatable Vavr List.of(1,2) as slice.

Repeatability changes the acquisition constraint but preserves the slice contents.

Falsifier — A different index on either revision.

Independent control — Independent expected readback: Repeatability changes the acquisition constraint but preserves the slice contents.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/receipts/c20e9fe1b90c3a5420954347216e7cd272028e8084911ba3aa34e2b291b6fc3e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "3"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "3"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)

### Challenge · q4

Before, expect the same acquisition failure. After, expect Some(3) and exactly one acquisition.

Use a linear Vavr List receiver with the same five elements and call lastIndexOfSliceOption with a fresh one-shot [1,2].

A linear representation and an Option return type do not change the ordered last match.

Falsifier — The alternate receiver returns None, changes position or reacquires the slice.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/receipts/7c8df859e0e3ab89a6671d5e65165a2605065297693e425b170bff8ca9ccfcd0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "Some(3),1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)

### Remaining defect · q5

Predict −1 on both. The parent may probe hasNext but consumes zero items. The merge materializes [7,8] and consumes both in that order.

Use Vector.empty() as receiver, end 0, and a finite, non-Collection Iterable [7,8] with a fresh recording iterator. Inspect how many next() calls lastIndexOfSlice makes.

A nonempty slice cannot occur in an empty receiver. The landed IndexedSeq and LinearSeq branches materialize the slice before asking whether the receiver is empty.

Falsifier — The merged Vector returns without consuming the elements, or the parent consumes them too.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/receipts/bd3977235fbe579f804d6be48bc8c12d3f218dec2673ad6747af3112e529365b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/observations.json)

### Formal obligation · general

Searching for the last occurrence of a slice should acquire the slice only once, including for a one-shot Iterable.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR gives the failing stream-supplier call and reports the new AbstractSeqTest on several sequence types. An ordinary List input hides the defect because it tolerates repeated acquisition.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 34.9 minutes after submission.

Attempt `20261201-074000-java-pr-fast-follow-vavr-3353-bcd0be69` used an earlier registration. [Original execution](runs/20261201-074000-java-pr-fast-follow-vavr-3353-bcd0be69/execution.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-vavr-3353-bcd0be69](runs/20261201-074000-java-pr-fast-follow-vavr-3353-bcd0be69/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-vavr-3353-bcd0be69` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-vavr-3353-bcd0be69.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-vavr-3353-56cb01dc/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
