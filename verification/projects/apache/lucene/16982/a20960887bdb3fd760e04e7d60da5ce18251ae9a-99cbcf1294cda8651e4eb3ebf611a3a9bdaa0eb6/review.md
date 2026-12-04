# Proof Workflow review

Resume bulk scoring at the next document window

**Primary intent — the property holds on the parent and on the merge.**

**Parent `a20960887bdb`.** The original JVM observation was `{"return": "[0]->1|[1, 2, 3]->END"}`.

**Landed revision `99cbcf1294cd`.** The original JVM observation was `{"return": "[0]->1|[1, 2, 3]->END"}`.

[Landed comparison](https://github.com/apache/lucene/compare/a20960887bdb3fd760e04e7d60da5ce18251ae9a...99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6) · [Submitted PR](https://github.com/apache/lucene/pull/16982) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both emit `[0]` and return 1, then emit `[1,2,3]` and return END.

Starting at 0, score consecutive windows of widths `[1,3]`

Every ID in `[0,4)` matches. A half-open window excludes its upper bound. The next match is exactly 1, so the first return is bounded both above and below by 1.

Falsifier — A duplicate, missing or out-of-order ID, an ID in the wrong window, or a different return.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/receipts/bdcaeefa187561367dd9d896c64a3933fe9abb97f6944518bbd9e8b1d6ca2205.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0]->1|[1, 2, 3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0]->1|[1, 2, 3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)

### Variation · q2

Both emit `[0,1,2]` and return 3, then emit `[3]` and return END.

Reverse only the width sequence to `[3,1]`. Windows still advance from 0.

Moving the boundary to 3 leaves the same four matching IDs and makes 3 the first possible uncollected match.

Falsifier — Doc 3 appears in the first batch, doc 2 reappears in the second, or either return differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/receipts/ee21739e7d6179d26ac9b7806280f76e9bd58cc240c5428bd8f913f27d8b7252.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 1, 2]->3|[3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 1, 2]->3|[3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)

### Control · q3

Both collect `[0,1,2,3]` in order and return END.

Score the single window `[0,4)` on a fresh receiver.

The complete match list for `all(4)` is known independently of how the request is partitioned.

Falsifier — A different ordered list or a finite continuation.

Independent control — Independent expected readback: The complete match list for `all(4)` is known independently of how the request is partitioned.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/receipts/299db79150d178d379ac6e03453a771fc68d700a41cf5ad3c309ba8cf3cd8fff.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 1, 2, 3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 1, 2, 3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)

### Challenge · q4

Both emit `[0]` and return 1, then emit `[2,3]` and return END.

Keep the first window `[0,1)`. Advance the second minimum past the saved continuation and score `[2,4)`.

The next-call precondition admits a gap. Doc 1 is a real match, but belongs to neither requested interval.

Falsifier — Emitting doc 1 on resumption, dropping doc 2, or restarting collection from 0.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/receipts/2917a42cdc622fc7f30805e9e0e239276fb93c9ffcc4653c5aaa89229a4617bf.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0]->1|[2, 3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0]->1|[2, 3]->END"} [Evidence](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/observations.json)

### Formal obligation · general

Resume bulk scoring at the next document window

All supported public inputs, configurations and operation histories at this entry.

The PR links the existing windowed use by `TimeLimitingBulkScorer` and the assertions introduced by #7246. It attributes the separate `DrillSidewaysScorer` fix to #16981. The single submitted change and the landed diff add exactly the same five comment lines. These public expectations apply on both revisions. A count of four hides reordered or misplaced hits. The caller's trace measures collection and continuation, while redundant internal work could remain invisible.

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
The first useful job result arrived 22.9 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-lucene-16982-71842406](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-lucene-16982-71842406` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-lucene-16982-71842406.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-lucene-16982-71842406/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
