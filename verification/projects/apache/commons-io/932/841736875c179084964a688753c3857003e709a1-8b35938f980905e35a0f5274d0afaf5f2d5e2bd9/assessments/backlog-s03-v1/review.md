# Proof Workflow review

S03 · A reader positioned partway through a sequence should skip at most the characters still available, even when the request is the largest positive long.

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `841736875c17`.** The original JVM observation was `{"return": "-1,98,99"}`.

**Landed revision `8b35938f9809`.** The original JVM observation was `{"return": "1,-1,99"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/841736875c179084964a688753c3857003e709a1...8b35938f980905e35a0f5274d0afaf5f2d5e2bd9) · [Submitted PR](https://github.com/apache/commons-io/pull/932) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S03.1

Parent: −1 skipped, then `b`. Landed: 1 skipped, then EOF. Reset yields `c` on both.

Use `n = Long.MAX_VALUE` at index 2.

Only one character remains. On the parent, adding the request to index 2 wraps and narrowing the result yields index 1.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Reset returns to the post-skip cursor.

Distinguishing public observation — Use `n = Long.MAX_VALUE` at index 2. Compare the complete registered return or exception.

Independent control — S03.3

Independent control — S03.3

- **parent** · finite original JVM · matched. {"return": "-1,98,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)

### Variation · S03.2

Parent: −2 skipped, then `a`. Landed: 1 skipped, then EOF. Reset still yields `c`.

Change only the request to `Long.MAX_VALUE - 1`.

The overflowing parent sum now narrows to zero. The remaining extent stays one.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Reset returns to the post-skip cursor.

Distinguishing public observation — Change only the request to `Long.MAX_VALUE - 1`. Compare the complete registered return or exception.

Independent control — S03.3

Independent control — S03.3

- **parent** · finite original JVM · matched. {"return": "-2,97,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)

### Control · S03.3

Both return 1, reach EOF and reset to `c`.

From the same mark request exactly 1.

The exact remaining distance fits in both arithmetic types.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Reset returns to the post-skip cursor.

Distinguishing public observation — From the same mark request exactly 1. Compare the complete registered return or exception.

Independent control — S03.3

Independent control — S03.3

- **parent** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)

### Challenge · S03.4

Both return 0 while the cursor lies beyond the current end. After regrowth the next character is `c`.

Back the reader with `StringBuilder("abc")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read.

Changing the backing length does not move the saved cursor. Regrowth makes its position observable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Reset returns to the post-skip cursor.

Distinguishing public observation — Back the reader with `StringBuilder("abc")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read. Compare the complete registered return or exception.

Independent control — S03.3

Independent control — S03.3

- **parent** · finite original JVM · matched. {"return": "0,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,99"} [Evidence](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/observations.json)

## Preservation and coverage

Registered controls include S03.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 260.2 minutes after submission.

[`20261215-095516-pr-commons-io-932-22-review-7137aeef` job specification](../../../../../../../jobs/2026/12/15/20261215-095516-pr-commons-io-932-22-review-7137aeef.json)

[Execution record and original classpath](runs/20261215-095516-pr-commons-io-932-22-review-7137aeef/execution.json)

verification/projects/apache/commons-io/932/841736875c179084964a688753c3857003e709a1-8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
