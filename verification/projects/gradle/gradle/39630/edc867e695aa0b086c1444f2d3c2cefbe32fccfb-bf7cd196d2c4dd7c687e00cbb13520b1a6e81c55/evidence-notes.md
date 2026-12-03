# gradle-39630 calibration review

**Partial.** Fixture timestamp trial: parent EXECUTED, landed FROM-CACHE. Both inspected class changes executed. Cache hits and present-output skips have distinct receipts.

Parent `edc867e695aa0b086c1444f2d3c2cefbe32fccfb` and landed `bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55`.

**Remaining obligation.** The pinned nightly required by both original architecture tasks remains unavailable through the Maven-layout door.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Compare JAR members and record cache key, producer and Gradle task outcome after removing outputs; vary relocation separately.

Reopened the withheld Ivy baseline. Registered a smaller real Gradle cache experiment.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-170600-guided-java-pr-calib-gradle-39630-normali-85e5940a](../../../../../jobs/2026/12/03/20261203-170600-guided-java-pr-calib-gradle-39630-normali-85e5940a.json) | passed | 20.9 |

## Readbacks

- [fixture-parent.json](measurements/20261203-170600-guided-java-pr-calib-gradle-39630-normali-85e5940a/fixture-parent.json)
- [fixture-fix.json](measurements/20261203-170600-guided-java-pr-calib-gradle-39630-normali-85e5940a/fixture-fix.json)

## Suggested refinement

Require clean outputs, an earlier cache producer, a class-member miss and a separate relocation trial.
