# commons-numbers-225 calibration review

**Covered.** The original parent JVM disagreed with the fraction oracle on 8/8 inputs. Landed matched on 8/8. Both controls passed. The strict checker proved the landed property and refuted it on parent at k=62.

DD.longValue() in commons-numbers-core as called on a double-double sum. [Upstream pull request](https://github.com/apache/commons-numbers/pull/225)

Parent `b839749b5cbba8960925774ad5574e4fea3ce75b` and landed `1e98cfad5931f9a024d9ad34e1a2face9c43146c`.

**Remaining obligation.** The full DD domain and saturation are open. The proof covers the registered eight exact binary fractions.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

One caller using the original DD.ofSum and longValue; an independent signed-integer fraction oracle for each exponent.

Wrote one caller and an exact rational oracle. Reused the original core build.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Strict checker

- parent · refuted.  [Receipt](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-parent/20261203T205840Z-2fe1fb6c/result.json)
- fix · established.  [Receipt](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-fix/20261203T205841Z-e9cf60a1/result.json)

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2.json) | passed | 60.0 |
| [20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746.json) | passed | 60.0 |

## Readbacks

- [observations.json](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)
- [native-parent.json](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/native-parent.json)
- [native-fix.json](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/native-fix.json)
- [Standard target verdict on parent](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-parent/20261203T205840Z-2fe1fb6c/result.json)
- [Standard target verdict on fix](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-fix/20261203T205841Z-e9cf60a1/result.json)

[Proof Workflow report](review.md)

## Suggested refinement

Retain explicit exact fractions as a control for future numeric narrowing reviews.
