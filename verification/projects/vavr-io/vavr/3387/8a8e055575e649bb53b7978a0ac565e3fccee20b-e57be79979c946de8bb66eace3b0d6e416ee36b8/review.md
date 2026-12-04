# Proof Workflow review

Probing an inner iterator should preserve the elements of the outer concatenation that follow it.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict both yield [] despite the appended 3. Both revisions returned `[],false`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json) · candidate [`RC-c890863d19`](../../../../../review-candidates.md#rc-c890863d19)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `8a8e055575e6`.** The original JVM returned `{"return": "[1, 2],false"}`.

**Landed revision `e57be79979c9`.** The original JVM returned `{"return": "[1, 2, 3, 4],false"}`.

[Landed comparison](https://github.com/vavr-io/vavr/compare/8a8e055575e649bb53b7978a0ac565e3fccee20b...e57be79979c946de8bb66eace3b0d6e416ee36b8) · [Submitted PR](https://github.com/vavr-io/vavr/pull/3387) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent emits [1,2] and stops. Landed emits [1,2,3,4] and stops.

Place the probed inner iterator first and the plain list second.

hasNext does not consume an element. Flattening a one-chunk inner iterator must preserve the outer continuation.

Falsifier — An early false, repeated value or reordered tail on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/receipts/cdfa79a7f189c512e21c7798cc97d5fd9ba9c436e5678c34f8048dedd57a2028.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1, 2],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 2, 3, 4],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)

### Variation · q2

Both emit [3,4,1,2] and stop.

Reverse only the two outer arguments, retaining the same initial probe.

The inner iterator now has no outer successor to lose.

Falsifier — The prefix or any inner value disappears or moves.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/receipts/0c0c3e11679efd5bb12ee70a35ebc93ecbcdc99400f4f5aa31cc70563e4d5551.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[3, 4, 1, 2],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[3, 4, 1, 2],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)

### Control · q3

Both emit [1,2,3,4].

Use the original outer order and leave the inner iterator unprobed.

All four values are still queued when flattening begins.

Falsifier — An unprobed concatenation loses a chunk.

Independent control — Independent expected readback: All four values are still queued when flattening begins.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/receipts/d2ef136ce4566adc58f28dee954152f4465e00e0f9b0f240f1c5deaf30ad74d3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1, 2, 3, 4],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 2, 3, 4],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)

### Challenge · q4

Parent emits [2]. Landed emits [2,3,4].

Consume 1 via next() on the fresh inner iterator, then nest it first.

One item was consumed. That changes only the remaining inner prefix, leaving both outer items due.

Falsifier — The merge replays 1 or omits any of the three outstanding values.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/receipts/52ad9fd8f830feefb0c5bbf89ddee9fddbe58863ded94a888427e6e06d4f8d76.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[2],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[2, 3, 4],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)

### Remaining defect · q5

Predict both yield [] despite the appended 3.

Fully drain the single-chunk iterator and explicitly see hasNext() return false. Call its instance concat(List.of(3).iterator()) and drain the returned iterator.

The override appends a cell but leaves the cached negative hasNext result in place. Concatenating an empty remainder with a singleton should produce [3].

Falsifier — The returned iterator exposes 3 after the cached exhaustion.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/receipts/7d5fb116c4566c96ce2afdf6cae1d933fc378f75586b238818d477aa63dd7917.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[],false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/observations.json)

### Formal obligation · general

Probing an inner iterator should preserve the elements of the outer concatenation that follow it.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #3386 reports loss after hasNext. IteratorTest covers peeking and consuming. Inspecting only the first inner item would reproduce the same answer on both revisions.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.2 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-vavr-3387-3b9122dc/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
