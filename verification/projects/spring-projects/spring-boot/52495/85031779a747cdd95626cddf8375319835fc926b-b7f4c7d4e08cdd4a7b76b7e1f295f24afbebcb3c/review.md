# Proof Workflow review

Spring Boot #52495 · Omit empty ECS service objects while preserving named nodes

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U23.1 to U23.4 are the brief’s. Rows U23.5 to U23.6 were added by this run and registered with them, before any measurement. The observations are of ElasticCommonSchemaProperties and, in U23.6, of the Logback StructuredLogEncoder, on the two pinned core/spring-boot archives (4.0.10-SNAPSHOT), Logback 1.5.38 and Temurin 25.0.5+8. The Log4j2 formatter, which writes the same properties, an event with an exception, MDC values or markers, and `logging.structured.json` settings are outside them. Both builds resolved released Spring Framework 7.0.10 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `85031779a747`.** The original JVM observation was `{"return": "raw={\"service\":{\"name\":\"cart\",\"node\":{}}} / $={1} / $.service={2} / $.service.name=\"cart\" / $.service.node={0}"}`.

**Landed revision `b7f4c7d4e08c`.** The original JVM observation was `{"return": "raw={\"service\":{\"name\":\"cart\"}} / $={1} / $.service={1} / $.service.name=\"cart\""}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/85031779a747cdd95626cddf8375319835fc926b...b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52495) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U23.1

Parent emits `service.name` equal to `cart` followed by an empty `service.node` → merge emits only `service.name` under `service`.

Write `Service("cart", null, null, null)`.

The supplied name is the only nonempty value. An object with no node name carries no node detail.

Falsifier — The merge emits a null or empty node, or loses `cart`.

Alternative implementation — The merge emits a null or empty node, or loses `cart`.

Distinguishing public observation — Write `Service("cart", null, null, null)`. Parent emits `service.name` equal to `cart` followed by an empty `service.node` → merge emits only `service.name` under `service`.

Independent control — U23.3 — The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Independent control — U23.3

- **parent** · finite original JVM · matched. {"return": "raw={\"service\":{\"name\":\"cart\",\"node\":{}}} / $={1} / $.service={2} / $.service.name=\"cart\" / $.service.node={0}"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "raw={\"service\":{\"name\":\"cart\"}} / $={1} / $.service={1} / $.service.name=\"cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)

### Variation · U23.2

Parent writes `service` containing only an empty `node` → merge writes the empty root object `{}`.

Change only the service name from `cart` to null.

No supplied service field remains. The reader can check the root member count independently.

Falsifier — The merge retains a `service` key in any form.

Alternative implementation — The merge retains a `service` key in any form.

Distinguishing public observation — Change only the service name from `cart` to null. Parent writes `service` containing only an empty `node` → merge writes the empty root object `{}`.

Independent control — U23.3 — The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Independent control — U23.3

- **parent** · finite original JVM · matched. {"return": "raw={\"service\":{\"node\":{}}} / $={1} / $.service={1} / $.service.node={0}"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "raw={} / $={0}"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)

### Control · U23.3

Both write `service` members in order `name`, `version`, `environment`, `node` with the first three strings unchanged and `node.name` equal to `west`.

Populate all four fields with `cart`, `2`, `test`, `west`.

The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Falsifier — Any value disappears, moves to a different path or appears in a different emitted order.

Alternative implementation — Any value disappears, moves to a different path or appears in a different emitted order.

Distinguishing public observation — Populate all four fields with `cart`, `2`, `test`, `west`. Both write `service` members in order `name`, `version`, `environment`, `node` with the first three strings unchanged and `node.name` equal to `west`.

Independent control — The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Independent control — U23.3

- **parent** · finite original JVM · matched. {"return": "raw={\"service\":{\"name\":\"cart\",\"version\":\"2\",\"environment\":\"test\",\"node\":{\"name\":\"west\"}}} / $={1} / $.service={4} / $.service.name=\"cart\" / $.service.version=\"2\" / $.service.environment=\"test\" / $.service.node={1} / $.service.node.name=\"west\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "raw={\"service\":{\"name\":\"cart\",\"version\":\"2\",\"environment\":\"test\",\"node\":{\"name\":\"west\"}}} / $={1} / $.service={4} / $.service.name=\"cart\" / $.service.version=\"2\" / $.service.environment=\"test\" / $.service.node={1} / $.service.node.name=\"west\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)

### Challenge · U23.4

Both emit only `service.node.name` with string `west`, retaining both containing objects.

Bind only `logging.structured.ecs.service.node-name=west` via `ElasticCommonSchemaProperties.get(environment)`, then serialize the result.

A node alone is meaningful service data. Property binding and serialization must agree on the nested path.

Falsifier — The merge drops a node-only service, flattens the path or adds an unset service name.

Alternative implementation — The merge could decide that a service is empty from its name, version and environment alone. A service with only a node name would then disappear, and no row that sets a name would show it.

Distinguishing public observation — Record the raw text `JsonWriter` returns and beside it an independent reading of that text: every path in the order written, each object with its member count, a string in quotes and a JSON null as the bare word. A path that is not listed is missing.

Independent control — U23.3 — The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Independent control — U23.3

- **parent** · finite original JVM · matched. {"return": "bound=Service[name=null, version=null, environment=null, nodeName=west] / raw={\"service\":{\"node\":{\"name\":\"west\"}}} / $={1} / $.service={1} / $.service.node={1} / $.service.node.name=\"west\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bound=Service[name=null, version=null, environment=null, nodeName=west] / raw={\"service\":{\"node\":{\"name\":\"west\"}}} / $={1} / $.service={1} / $.service.node={1} / $.service.node.name=\"west\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)

### Variation · U23.5

Parent writes `service` containing only an empty `node` → merge writes the empty root object `{}`.

Write `Service("", "", "", "")`.

An empty string has no length, like null, and each service member is written only when it has length.

Falsifier — The merge keeps a `service` key, or an empty string appears as a value.

Alternative implementation — The merge could test for null where the members test for length. Four empty strings would then give a `service` object with no member at all, a new empty container.

Distinguishing public observation — Write `Service("", "", "", "")`. Parent writes `service` containing only an empty `node` → merge writes the empty root object `{}`.

Independent control — U23.3 — The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Independent control — U23.3

- **parent** · finite original JVM · matched. {"return": "raw={\"service\":{\"node\":{}}} / $={1} / $.service={1} / $.service.node={0}"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "raw={} / $={0}"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)

### Challenge · U23.6

Without properties the parent line has `service` containing only an empty `node` → the merged line has no `service` member, and its five other members are unchanged. With the node name both lines carry `service.node.name` equal to `west`.

Encode one Logback event with message `hold` through `StructuredLogEncoder` with format `ecs`: first with an environment that sets no property, then with only `logging.structured.ecs.service.node-name=west`.

The ECS formatter writes these properties into every log line, between `process` and `message`. A log consumer reads the line and never the properties alone.

Falsifier — The merged line keeps a `service` key without properties, drops the node-only service, or changes another member.

Alternative implementation — The repair could hold when the properties are written alone and fail inside a log line, where they share one object with the other members. Only the encoded line shows what a log consumer receives.

Distinguishing public observation — Encode one Logback event with message `hold` through `StructuredLogEncoder` with format `ecs`: first with an environment that sets no property, then with only `logging.structured.ecs.service.node-name=west`. Without properties the parent line has `service` containing only an empty `node` → the merged line has no `service` member, and its five other members are unchanged. With the node name both lines carry `service.node.name` equal to `west`.

Independent control — U23.3 — The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle.

Independent control — U23.3

- **parent** · finite original JVM · matched. {"return": "no service property: $={6} / $.@timestamp=\"2026-01-02T03:04:05.678Z\" / $.log={2} / $.log.level=\"INFO\" / $.log.logger=\"example.Cart\" / $.process={1} / $.process.thread={1} / $.process.thread.name=\"main\" / $.service={1} / $.service.node={0} / $.message=\"hold\" / $.ecs={1} / $.ecs.version=\"8.11\" || node name only: $={6} / $.@timestamp=\"2026-01-02T03:04:05.678Z\" / $.log={2} / $.log.level=\"INFO\" / $.log.logger=\"example.Cart\" / $.process={1} / $.process.thread={1} / $.process.thread.name=\"main\" / $.service={1} / $.service.node={1} / $.service.node.name=\"west\" / $.message=\"hold\" / $.ecs={1} / $.ecs.version=\"8.11\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)
- **fix** · finite original JVM · matched. {"return": "no service property: $={5} / $.@timestamp=\"2026-01-02T03:04:05.678Z\" / $.log={2} / $.log.level=\"INFO\" / $.log.logger=\"example.Cart\" / $.process={1} / $.process.thread={1} / $.process.thread.name=\"main\" / $.message=\"hold\" / $.ecs={1} / $.ecs.version=\"8.11\" || node name only: $={6} / $.@timestamp=\"2026-01-02T03:04:05.678Z\" / $.log={2} / $.log.level=\"INFO\" / $.log.logger=\"example.Cart\" / $.process={1} / $.process.thread={1} / $.process.thread.name=\"main\" / $.service={1} / $.service.node={1} / $.service.node.name=\"west\" / $.message=\"hold\" / $.ecs={1} / $.ecs.version=\"8.11\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json)

## Preservation and coverage

Registered controls include U23.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.9 minutes after submission.

[`20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e` job specification](../../../../../jobs/2026/12/22/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e.json)

[Execution record and original classpath](runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/execution.json)

examples/626-boot-ecs-nonfinite-values/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, has the independent ECS reader the brief names. JsonPaths.java is new in this registration and byte-identical in U23 and U24. It keeps that example’s strict Jackson reader, which fails on trailing tokens and tells a string from a number and from a missing member. It adds that a repeated member name is refused, a decimal number is kept as written, and every path is listed in the order written with the member count of each object. The Spring application and console capture of that example are not used: U23.1 to U23.5 write the properties directly and U23.6 encodes one event. No observation or verdict of that example is reused. EncodedEvent.java is new in this registration and byte-identical in U23 and U24: one hand-built Logback event with fixed values through Boot’s encoder, in a Logback context of its own. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
