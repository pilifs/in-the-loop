# Proof Workflow review

Preserve vector score order and delegate bulk scoring as a single operation

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both pins are predicted to throw ClassCastException before the caller can score. Both revisions returned `ClassCastException`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json) · candidate [`RC-4160fd2848`](../../../../../review-candidates.md#rc-4160fd2848)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b1099362566b`.** The original JVM observation was `{"return": "[1.0, 2.0, 77.0]|2.0|[score0, score1]"}`.

**Landed revision `85db434b000b`.** The original JVM observation was `{"return": "[1.0, 2.0, 77.0]|2.0|[bulk[0, 1]]"}`.

[Landed comparison](https://github.com/apache/lucene/compare/b1099362566b3c68bc7acb0d71f70ca75811566a...85db434b000b1a938f475e8eda353d532796688f) · [Submitted PR](https://github.com/apache/lucene/pull/17067) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both give [1,2,77] and return 2. Parent delegate trace [score(0),score(1)]; landed [bulk(0,1)].

Nodes [0,1], numNodes=2, scores initially [-1,-1,77].

A wrapper can preserve values while discarding a specialized bulk implementation. The counters identify the method actually called.

Falsifier — A reordered score, changed sentinel or return, or a scalar callback on the landed route.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/receipts/517f02c7732f15111f0ce01d8b85de81e45e3d08a6829a98669a8bdfd1c3fd44.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1.0, 2.0, 77.0]|2.0|[score0, score1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1.0, 2.0, 77.0]|2.0|[bulk[0, 1]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)

### Variation · q2

Both give [2,1,77], return 2. Parent [score(1),score(0)] → landed [bulk(1,0)].

Reverse only the nodes to [1,0].

Array position follows requested ordinal order.

Falsifier — Sorting nodes or scores, changing the maximum or delegating in the wrong order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/receipts/722bf04ff41a5e415a86c71027d6caeb426fb750e8670a5a29183407a5209223.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[2.0, 1.0, 77.0]|2.0|[score1, score0]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)
- **fix** · finite original JVM · matched. {"return": "[2.0, 1.0, 77.0]|2.0|[bulk[1, 0]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)

### Control · q3

Both return 2 and delegate exactly one scalar call.

Call score(1) directly.

Single-node scoring remains a separate public entry.

Falsifier — A bulk call, wrong value or duplicated callback.

Independent control — Independent expected readback: Single-node scoring remains a separate public entry.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/receipts/8fdfb3eed207af54a84758cf3a6db5d800f3d55a120f8eaff92d093525af22fb.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2.0|[score1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)
- **fix** · finite original JVM · matched. {"return": "2.0|[score1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)

### Challenge · q4

Both give [1,-1,77] and return 1. Parent trace [score(0)] → landed [bulk(0)].

Keep [0,1] but pass numNodes=1. Read back the full destination and the maximum.

The count bounds both consumed nodes and written slots, independently of array lengths.

Falsifier — A suffix is prefetched as a score, written, included in the maximum, or sent as a second requested node.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/receipts/93b6b2a1f41d820ed467026f26fd374e0784a7aae630253bd57ff62c441b092a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1.0, -1.0, 77.0]|1.0|[score0]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1.0, -1.0, 77.0]|1.0|[bulk[0]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)

### Remaining defect · q5

Both pins are predicted to throw ClassCastException before the caller can score.

Through the public fixed-target float-array overload of the same wrapper supply a FlatVectorsScorer whose return implements RandomVectorScorer directly, outside the nested AbstractRandomVectorScorer base class.

The public delegate interface permits RandomVectorScorer, while this neighboring wrapper route casts to the narrower implementation class.

Falsifier — The wrapper accepts the interface implementation and produces its correct scalar score.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/receipts/9a1787dc5953dce93de91428b30b6c07fc00813b581d5522d33b27b58e500702.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "ClassCastException"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)
- **fix** · finite original JVM · matched. {"return": "ClassCastException"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/observations.json)

### Formal obligation · general

Preserve vector score order and delegate bulk scoring as a single operation

All supported public inputs, configurations and operation histories at this entry.

The PR and package-level regression count bulk and scalar callbacks. The proposed recording supplier reaches the same change through the exported wrapper, and makes the maximum and output array independently observable. Timing cannot distinguish dispatch reliably.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.1 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-17067-cd2cf394/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
