# maven-12744 calibration review

**Partial.** With default settings both revisions emitted the same POM, retaining the plain, nonmatching and JDK-gated profiles. Maven 3 resolved only the gated and unconditional sentinels on both.

Parent `24d371b52b97387854771c9cfcd009474bce2086` and landed `dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a`.

**Remaining obligation.** The changed non-POM transformation requires explicit flattening. Maintainer intent for the nonmatching profile remains unresolved.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Recorded the competing description and implementation predictions. Added a local artifact-reading Maven plugin and sentinel dependencies.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Competing intent

The PR description says a nonmatching profile survives unchanged. The landed implementation drops it. The maintainer's intent remains open. [PR description](https://github.com/apache/maven/pull/12744)

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-203600-guided-java-pr-calib-maven-12744-4cf15068](../../../../../jobs/2026/12/03/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068.json) | passed | 9.7 |
| [20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7](../../../../../jobs/2026/12/03/20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7.json) | unknown | — |

## Readbacks

- [result.json](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)
- [consumer-parent.pom](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/consumer-parent.pom)
- [consumer-fix.pom](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/consumer-fix.pom)
- [evidence-notes.md](assessments/flatten-1/evidence-notes.md)

## Suggested refinement

For consumer-POM changes, inspect serialization and downstream resolution separately. Preserve conflicting intent.
