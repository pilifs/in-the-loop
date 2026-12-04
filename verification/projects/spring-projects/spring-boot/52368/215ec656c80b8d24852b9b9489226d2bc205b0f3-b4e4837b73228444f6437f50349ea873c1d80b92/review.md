# Proof Workflow review

Read MongoDB, Hazelcast and R2DBC health properties with the packaged Spring Boot metadata consumer.

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Packaged configuration metadata. Runtime health indicator execution is outside this comparison.

| Subject | Registered method |
|---|---|
| shipped-resource | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `215ec656c80b`.** The original JVM observation was `{"return": "[]"}`.

**Landed revision `b4e4837b7322`.** The original JVM observation was `{"return": "[mongodb|management.health.mongo.enabled|null|null|management.health.mongodb.enabled, mongodb|management.health.mongodb.enabled|java.lang.Boolean|true|null]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/215ec656c80b8d24852b9b9489226d2bc205b0f3...b4e4837b73228444f6437f50349ea873c1d80b92) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52368) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · alone

Both MongoDB entries become discoverable from mongodb alone.

Resource classpath includes mongodb, hazelcast and r2dbc. The data-mongodb JAR is absent from this loader.

The pinned module metadata names the new owner, default and deprecated replacement. A parentless resource loader enumerates every record, preserving its supplying JAR.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[mongodb|management.health.mongo.enabled|null|null|management.health.mongodb.enabled, mongodb|management.health.mongodb.enabled|java.lang.Boolean|true|null]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)

### Variation · both

Each entry occurs once and its provider moves from data-mongodb to mongodb.

Add the original data-mongodb JAR to the same consumer classpath.

The pinned module metadata names the new owner, default and deprecated replacement. A parentless resource loader enumerates every record, preserving its supplying JAR.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "[data-mongodb|management.health.mongo.enabled|null|null|management.health.mongodb.enabled, data-mongodb|management.health.mongodb.enabled|java.lang.Boolean|true|null]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[mongodb|management.health.mongo.enabled|null|null|management.health.mongodb.enabled, mongodb|management.health.mongodb.enabled|java.lang.Boolean|true|null]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)

### Variation · extra

The two added Boolean health switches default to true in their own JARs.

Independently enumerate the Hazelcast and R2DBC modules' health entries.

The pinned module metadata names the new owner, default and deprecated replacement. A parentless resource loader enumerates every record, preserving its supplying JAR.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[hazelcast|management.health.hazelcast.enabled|java.lang.Boolean|true|null, r2dbc|management.health.r2dbc.enabled|java.lang.Boolean|true|null]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)

### Control · control

The unchanged alias is still attributed to mongodb.

Read the existing Mongo command-metrics alias through the same metadata builder and module loader.

The pinned module metadata names the new owner, default and deprecated replacement. A parentless resource loader enumerates every record, preserving its supplying JAR.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · matched. {"return": "[mongodb|management.metrics.mongo.command.enabled|null|null|management.metrics.mongodb.command.enabled]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[mongodb|management.metrics.mongo.command.enabled|null|null|management.metrics.mongodb.command.enabled]"} [Evidence](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/observations.json)

## Preservation and coverage

Registered controls include control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 58.8 minutes after submission.

[`20261203-121500-verification-intake-spring-boot-52368-ad60df6f` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-spring-boot-52368-ad60df6f.json)

[Execution record and original classpath](runs/20261203-121500-verification-intake-spring-boot-52368-ad60df6f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
