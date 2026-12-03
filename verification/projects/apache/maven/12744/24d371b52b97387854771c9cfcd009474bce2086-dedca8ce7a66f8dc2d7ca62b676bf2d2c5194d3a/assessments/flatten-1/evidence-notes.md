# maven-12744 calibration review

**Open.** The explicitly flattened consumer POM awaits its original producer and independent reader.

Parent `24d371b52b97387854771c9cfcd009474bce2086` and landed `dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a`.

**Remaining obligation.** Check the three emitted profiles and the dependencies actually resolved by the older consumer.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Recorded the competing description and implementation predictions. Added a local artifact-reading Maven plugin and sentinel dependencies.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7](../../../../../../../jobs/2026/12/03/20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7.json) | unknown | — |

## Suggested refinement

For consumer-POM changes, inspect serialization and downstream resolution separately. Preserve conflicting intent.
