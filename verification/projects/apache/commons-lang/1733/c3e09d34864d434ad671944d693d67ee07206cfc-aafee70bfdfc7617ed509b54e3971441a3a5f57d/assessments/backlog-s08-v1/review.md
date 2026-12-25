# Proof Workflow review

S08 · The floating-point varargs extrema should select the same signed zero as the JDK extrema in either argument order.

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `c3e09d34864d`.** The original JVM observation was `{"return": "8000000000000000,8000000000000000"}`.

**Landed revision `aafee70bfdfc`.** The original JVM observation was `{"return": "0,8000000000000000"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/c3e09d34864d434ad671944d693d67ee07206cfc...aafee70bfdfc7617ed509b54e3971441a3a5f57d) · [Submitted PR](https://github.com/apache/commons-lang/pull/1733) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S08.1

Parent (max,min) = (−0,−0). Landed = (+0,−0).

Use the ordered pair [−0,+0] for both calls.

The parent’s strict comparisons keep the first equal value. JDK Math.max selects positive zero and Math.min selects negative zero.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Keep the first tied zero regardless of sign.

Distinguishing public observation — Use the ordered pair [−0,+0] for both calls. Compare the complete registered return or exception.

Independent control — S08.3

Independent control — S08.3

- **parent** · finite original JVM · matched. {"return": "8000000000000000,8000000000000000"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,8000000000000000"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)

### Variation · S08.2

Parent gives (+0,+0). Landed gives (+0,−0).

Reverse only the array order to [+0,−0].

Reversing a tie changes which value the parent retains. The mathematical extrema are invariant under permutation.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Keep the first tied zero regardless of sign.

Distinguishing public observation — Reverse only the array order to [+0,−0]. Compare the complete registered return or exception.

Independent control — S08.3

Independent control — S08.3

- **parent** · finite original JVM · matched. {"return": "0,0"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,8000000000000000"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)

### Control · S08.3

Both yield (+1,−1), in (max,min) order.

Supply the two finite values [−1,+1].

Ordinary strict comparisons distinguish these inputs.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Keep the first tied zero regardless of sign.

Distinguishing public observation — Supply the two finite values [−1,+1]. Compare the complete registered return or exception.

Independent control — S08.3

Independent control — S08.3

- **parent** · finite original JVM · matched. {"return": "3ff0000000000000,bff0000000000000"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)
- **fix** · finite original JVM · matched. {"return": "3ff0000000000000,bff0000000000000"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)

### Challenge · S08.4

Parent yields (negative infinity,negative infinity). Landed yields (positive infinity,negative infinity).

Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity.

IEEE floating division exposes the selected sign through downstream arithmetic independently of a raw-bits assertion.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Keep the first tied zero regardless of sign.

Distinguishing public observation — Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity. Compare the complete registered return or exception.

Independent control — S08.3

Independent control — S08.3

- **parent** · finite original JVM · matched. {"return": "-Infinity,-Infinity"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)
- **fix** · finite original JVM · matched. {"return": "Infinity,-Infinity"} [Evidence](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/observations.json)

## Preservation and coverage

Registered controls include S08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 285.0 minutes after submission.

[`20261215-095517-pr-commons-lang-1733-review-4e7be5d7` job specification](../../../../../../../jobs/2026/12/15/20261215-095517-pr-commons-lang-1733-review-4e7be5d7.json)

[Execution record and original classpath](runs/20261215-095517-pr-commons-lang-1733-review-4e7be5d7/execution.json)

verification/projects/apache/commons-lang/1733/c3e09d34864d434ad671944d693d67ee07206cfc-aafee70bfdfc7617ed509b54e3971441a3a5f57d/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
