# Proof Workflow review

S09 · A reverse search in a floating-point array should locate the last eligible NaN within the requested start bound.

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `034fea0a8d8b`.** The original JVM observation was `{"return": "-1,false"}`.

**Landed revision `3e50a7f9cf10`.** The original JVM observation was `{"return": "2,true"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/034fea0a8d8b87cd3bacdf52334186d3ec74aa97...3e50a7f9cf103357d781483d41ec9c9386e69e9d) · [Submitted PR](https://github.com/apache/commons-lang/pull/1718) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S09.1

Parent returns −1; merge returns 2 and the element there is NaN.

Use [NaN,4,NaN,9].

Eligible indices are 0 through 3. The largest NaN index is 2. Primitive == never matches NaN.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Select the first NaN when the start admits two payloads.

Distinguishing public observation — Use [NaN,4,NaN,9]. Compare the complete registered return or exception.

Independent control — S09.3

Independent control — S09.3

- **parent** · finite original JVM · matched. {"return": "-1,false"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)
- **fix** · finite original JVM · matched. {"return": "2,true"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)

### Variation · S09.2

Parent returns −1; merge returns 3.

Reverse only array order to [9,NaN,4,NaN].

The same two values are NaNs at indices 1 and 3 after reversal; backward search encounters 3 first.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Select the first NaN when the start admits two payloads.

Distinguishing public observation — Reverse only array order to [9,NaN,4,NaN]. Compare the complete registered return or exception.

Independent control — S09.3

Independent control — S09.3

- **parent** · finite original JVM · matched. {"return": "-1,false"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)
- **fix** · finite original JVM · matched. {"return": "3,true"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)

### Control · S09.3

Both return 1.

Search for finite 4 on the original array from index 3.

There is one exact ordinary match in range.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Select the first NaN when the start admits two payloads.

Distinguishing public observation — Search for finite 4 on the original array from index 3. Compare the complete registered return or exception.

Independent control — S09.3

Independent control — S09.3

- **parent** · finite original JVM · matched. {"return": "1,false"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,false"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)

### Challenge · S09.4

Parent returns (−1,−1); merge returns (0,0).

Search the original array for NaN from index 1 through the double overload with tolerance 0.0, then replay its values as floats with the same integral start index.

On both representations only index 0 is a NaN in [0,1]. Zero tolerance leaves exact finite matches unchanged and the NaN path identifies NaNs explicitly.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Select the first NaN when the start admits two payloads.

Distinguishing public observation — Search the original array for NaN from index 1 through the double overload with tolerance 0.0, then replay its values as floats with the same integral start index. Compare the complete registered return or exception.

Independent control — S09.3

Independent control — S09.3

- **parent** · finite original JVM · matched. {"return": "-1,-1"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,0"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)

### Challenge · S09.5

-1,true to 1,true

Read two distinct quiet NaNs at start MAX_INT, and compare the original payloads.

Read two distinct quiet NaNs at start MAX_INT, and compare the original payloads. The expected readback is computed from the card's independent model.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Select the first NaN when the start admits two payloads.

Distinguishing public observation — Read two distinct quiet NaNs at start MAX_INT, and compare the original payloads. Compare the complete registered return or exception.

Independent control — S09.3

Independent control — S09.3

- **parent** · finite original JVM · matched. {"return": "-1,true"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,true"} [Evidence](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/observations.json)

## Preservation and coverage

Registered controls include S09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 285.0 minutes after submission.

[`20261215-095517-pr-commons-lang-1718-review-e01095bd` job specification](../../../../../../../jobs/2026/12/15/20261215-095517-pr-commons-lang-1718-review-e01095bd.json)

[Execution record and original classpath](runs/20261215-095517-pr-commons-lang-1718-review-e01095bd/execution.json)

verification/projects/apache/commons-lang/1718/034fea0a8d8b87cd3bacdf52334186d3ec74aa97-3e50a7f9cf103357d781483d41ec9c9386e69e9d/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
