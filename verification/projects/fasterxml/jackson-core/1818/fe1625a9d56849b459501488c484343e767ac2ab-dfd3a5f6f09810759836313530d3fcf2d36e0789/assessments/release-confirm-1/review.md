# Proof Workflow review

Does the float-to-double repair preserve exact integral decimal values and reject overflow after a decimal read?

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q6` · After an exact decimal read the parent gives 9007199254740993 and the merge gives 9007199254740992. The parent `fe1625a9d568` returned `true,9007199254740993`. The merge `dfd3a5f6f098` returned `true,9007199254740992`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json) · candidate [`RC-f640fc9808`](../../../../../../../review-candidates.md#rc-f640fc9808)
- `q7` · After an exact decimal read the parent gives overflow and the merge gives 9223372036854775807. The parent `fe1625a9d568` returned `true,overflow`. The merge `dfd3a5f6f098` returned `true,9223372036854775807`. [Claim](#remaining-defect--q7) · [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json) · candidate [`RC-ec0cc6d6f6`](../../../../../../../review-candidates.md#rc-ec0cc6d6f6)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `fe1625a9d568`.** The original JVM observation was `{"return": "true,3fb99999a0000000"}`.

**Landed revision `dfd3a5f6f098`.** The original JVM observation was `{"return": "true,3fb999999999999a"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/fe1625a9d56849b459501488c484343e767ac2ab...dfd3a5f6f09810759836313530d3fcf2d36e0789) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1818) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The second getter should round the original token to double. Expect the parent to widen the float and the merge to recover the double.

0.1, float then double

The JDK parses the same text independently at each precision. The first flag checks the float bits, then the caller reports the raw double bits.

Falsifier — The first getter disagrees or the second retains float rounding on the merge.

Independent control — q2

- **parent** · finite original JVM · matched. {"return": "true,3fb99999a0000000"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,3fb999999999999a"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Control · q2

Double first preserves both independently rounded results.

0.1, double then float

The first double has the original text. Its nearest float agrees with Float.parseFloat.

Falsifier — Either getter differs from the JDK.

Independent control — q2

- **parent** · finite original JVM · matched. {"return": "true,3fb999999999999a"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,3fb999999999999a"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Control · q3

Both PR revisions retain the deferred BigInteger. This checks #1814 separately.

Get number type, double, then BigInteger on 123456789012345678901234567890.

Check the type, compare with BigInteger.doubleValue(), then read back the original digits.

Falsifier — Missing parser state, a different type or changed digits.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "BIG_INTEGER,true,123456789012345678901234567890"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "BIG_INTEGER,true,123456789012345678901234567890"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Control · q4

Both should yield 9007199254740992.

9007199254740992.0, getDecimalValue() then getLongValue(). The flag compares the decimal to the literal.

2⁵³ is exactly representable at both precisions used in the conversion.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "true,9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Variation · direct-4

Both should yield 9007199254740992.

9007199254740992.0, getLongValue() first.

2⁵³ is exactly representable at both precisions used in the conversion.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Control · near-limit

Both should yield 9223372036854774784.

9223372036854774784.0, getDecimalValue() then getLongValue(). The flag compares the decimal to the literal.

2⁶³ − 1024 is the greatest binary64 value below the overflow boundary.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — near-limit

- **parent** · finite original JVM · matched. {"return": "true,9223372036854774784"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,9223372036854774784"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Variation · direct-5

Both should yield 9223372036854774784.

9223372036854774784.0, getLongValue() first.

2⁶³ − 1024 is the greatest binary64 value below the overflow boundary.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — near-limit

- **parent** · finite original JVM · matched. {"return": "9223372036854774784"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "9223372036854774784"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Remaining defect · q6

After an exact decimal read the parent gives 9007199254740993 and the merge gives 9007199254740992.

9007199254740993.0, getDecimalValue() then getLongValue(). The flag compares the decimal to the literal.

2⁵³ + 1 is an exact long but lies halfway between consecutive doubles.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "true,9007199254740993"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Variation · direct-6

Expect direct access to yield 9007199254740992 on both sides, against 9007199254740993 from the exact decimal.

9007199254740993.0, getLongValue() first.

2⁵³ + 1 is an exact long but lies halfway between consecutive doubles.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Remaining defect · q7

After an exact decimal read the parent gives overflow and the merge gives 9223372036854775807.

9223372036854775808.0, getDecimalValue() then getLongValue(). The flag compares the decimal to the literal.

2⁶³ exceeds Long.MAX_VALUE by one and rounds to the same double as that limit.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — near-limit

- **parent** · finite original JVM · matched. {"return": "true,overflow"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,9223372036854775807"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

### Variation · direct-7

Expect direct access to yield 9223372036854775807 on both sides, against overflow from the exact decimal.

9223372036854775808.0, getLongValue() first.

2⁶³ exceeds Long.MAX_VALUE by one and rounds to the same double as that limit.

Falsifier — Any change to the predicted integer, exception or preceding decimal equality.

Independent control — near-limit

- **parent** · finite original JVM · matched. {"return": "9223372036854775807"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)
- **fix** · finite original JVM · matched. {"return": "9223372036854775807"} [Evidence](runs/20261213-174422-pr-jackson-core-1818-review-85129236/observations.json)

## Preservation and coverage

Registered controls include q2, q3, q4, near-limit.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 15.5 minutes after submission.

[`20261213-174422-pr-jackson-core-1818-review-85129236` job specification](../../../../../../../jobs/2026/12/13/20261213-174422-pr-jackson-core-1818-review-85129236.json)

[Execution record and original classpath](runs/20261213-174422-pr-jackson-core-1818-review-85129236/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
