# Proof Workflow review

Spring Boot #50432 · Pass the configured leave-group option to Kafka Streams

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U30.5` · The configurer assigns nothing and the flag stays true → the configurer assigns false and the flag is false. The parent `42e725db10c0` returned `set to true by the application, then configured: configurer's leave-group calls=[] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]`. The merge `66b7a98edcdd` returned `set to true by the application, then configured: configurer's leave-group calls=[false] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]`. [Claim](#remaining-defect--u305) · [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json) · candidate [`RC-7573bff741`](../../../../../review-candidates.md#rc-7573bff741)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U30.1 to U30.4 are the brief’s. Rows U30.5 to U30.7 were added by this run and registered with them, before any measurement. The observations are of the context Boot builds from the two pinned module/spring-boot-kafka archives (4.2.0-SNAPSHOT) with Spring for Apache Kafka 4.1.0, Kafka Streams 4.2.1, Spring Framework 7.0.8 and Temurin 25.0.5+8. No broker, topology or running Kafka Streams instance takes part. `StreamsBuilderFactoryBean` has no getter for the flag, so the rows read a recording subclass that the configurer is applied to, and the factory bean of the context itself is not read. Whether a consumer leaves its group at a broker is outside them. U30.3 reads the flags alone, as the brief’s control does; what the configurer assigns when the property is omitted is U30.5. U30.6 and U30.7 apply the context’s configurers in the order `ObjectProvider.orderedStream()` gives them, which is how Spring for Apache Kafka 4.1.0 configures the factory it creates. The class path is the changed module’s runtime scope followed by that of core/spring-boot-test, which brings the context runner, as setup recorded them (its J2 and J5). It holds commons-io twice (2.16.1 before 2.21.0), and no class these rows name is in it.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `42e725db10c0`.** The original JVM observation was `{"return": "leave-group calls=[] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"}`.

**Landed revision `66b7a98edcdd`.** The original JVM observation was `{"return": "leave-group calls=[true] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/42e725db10c06054db8960b587e891fea0add6ae...66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50432) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U30.1

No leave-group assignment and effective false → assignment of true and effective true. Auto-start remains false.

Set `spring.kafka.streams.leave-group-on-close=true`.

The deployment flag asks for the same choice as the caller’s explicit `setLeaveGroupOnClose(true)`.

Falsifier — The property binds but no true value reaches the public recipient, or startup is re-enabled.

Alternative implementation — The property binds but no true value reaches the public recipient, or startup is re-enabled.

Distinguishing public observation — Set `spring.kafka.streams.leave-group-on-close=true`. No leave-group assignment and effective false → assignment of true and effective true. Auto-start remains false.

Independent control — U30.3 — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "leave-group calls=[] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "leave-group calls=[true] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

### Variation · U30.2

No assignment → explicit false. The effective flag is false on both.

Change only that property to `false`.

A false setting should produce the opposite choice to true. A recorded call distinguishes application of the setting from the initial value.

Falsifier — The merged configuration forces true or never passes the explicit false value.

Alternative implementation — The merged configuration forces true or never passes the explicit false value.

Distinguishing public observation — Change only that property to `false`. No assignment → explicit false. The effective flag is false on both.

Independent control — U30.3 — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "leave-group calls=[] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "leave-group calls=[false] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

### Control · U30.3

Both retain effective false and configure auto-start to false.

Omit the leave-group property.

The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Falsifier — The option opts in by default or the neighboring startup setting changes.

Alternative implementation — The option opts in by default or the neighboring startup setting changes.

Distinguishing public observation — Omit the leave-group property. Both retain effective false and configure auto-start to false.

Independent control — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

### Challenge · U30.4

Effective flags are `[false, false]` → `[true, true]`, with auto-start disabled on each.

Keep the true setting and apply the same configurer to two independent recipients initially set to false, clearing their setup logs first.

A configuration object describes the application settings for each recipient. Its effect must survive a second use.

Falsifier — One recipient retains false on the merge, or configuring the second undoes the first.

Alternative implementation — The configurer could apply the option on its first use only, or keep state that a second use changes. One recipient would never show it.

Distinguishing public observation — Set the property to true. Make two separate recipients, call `setLeaveGroupOnClose(false)` on each as their starting state and clear their logs. Apply Boot’s one configurer bean to the first and read it, apply it to the second, then read the second and the first again.

Independent control — U30.3 — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "first: leaveGroupOnClose=false / autoStartup=false / second: leaveGroupOnClose=false / autoStartup=false / first after the second: leaveGroupOnClose=false / autoStartup=false"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "first: leaveGroupOnClose=true / autoStartup=false / second: leaveGroupOnClose=true / autoStartup=false / first after the second: leaveGroupOnClose=true / autoStartup=false"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

### Remaining defect · U30.5

The configurer assigns nothing and the flag stays true → the configurer assigns false and the flag is false.

Omit the leave-group property. On a fresh recipient call `setLeaveGroupOnClose(true)` as an application would, clear the log and apply Boot’s configurer.

The merged property is a primitive boolean that is false when nothing is set, and the configurer passes it on every use. It cannot tell an omitted property from one set to false.

Falsifier — The merged configurer leaves the true flag alone when the property is omitted, or the parent already resets it.

Alternative implementation — The merge could pass the option only when the property is set. An omitted property would then leave a flag the application set, as the parent does.

Distinguishing public observation — Omit the leave-group property. On a fresh recipient call `setLeaveGroupOnClose(true)` as an application would, clear the log and apply Boot’s configurer. The configurer assigns nothing and the flag stays true → the configurer assigns false and the flag is false.

Independent control — U30.3 — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "set to true by the application, then configured: configurer's leave-group calls=[] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "set to true by the application, then configured: configurer's leave-group calls=[false] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

### Variation · U30.6

Boot’s configurer runs first on both, and the flag ends true on both. The recorded assignments are `[true]` → `[false, true]`.

Omit the property and add a `StreamsBuilderFactoryBeanConfigurer` bean of the application’s own, with the default order, that calls `setLeaveGroupOnClose(true)`. Apply the context’s configurers to a fresh recipient in the order Spring gives them.

Boot’s configurer has the highest precedence, and an application’s configurer has order 0 unless it says otherwise. The application’s assignment therefore comes last.

Falsifier — The flag ends false on either revision, or the application’s configurer runs first.

Alternative implementation — The merged default could override an application that sets the option in its own configurer, which was the way to set it before this change. The order of the two configurers decides, and only applying both shows it.

Distinguishing public observation — Omit the property and add a `StreamsBuilderFactoryBeanConfigurer` bean of the application’s own, with the default order, that calls `setLeaveGroupOnClose(true)`. Apply the context’s configurers to a fresh recipient in the order Spring gives them. Boot’s configurer runs first on both, and the flag ends true on both. The recorded assignments are `[true]` → `[false, true]`.

Independent control — U30.3 — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "configurers in the order Spring applies them=[Boot's, the application's] / leave-group calls=[true] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "configurers in the order Spring applies them=[Boot's, the application's] / leave-group calls=[false, true] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

### Challenge · U30.7

The application’s configurer runs first on both. The flag ends true → false, and the recorded assignments are `[true]` → `[true, false]`.

As U30.6, with the application’s configurer at `Ordered.HIGHEST_PRECEDENCE`, the order Boot’s own configurer has.

Two configurers of equal order are applied in the order their beans were registered, and an application’s beans are registered before Boot’s. The merged configurer then assigns false last.

Falsifier — The merged flag ends true, or Boot’s configurer runs first.

Alternative implementation — The reset of U30.5 could be out of reach in a context, because Boot’s configurer always ran first. A configurer of the same precedence that the application registers runs before it.

Distinguishing public observation — As U30.6, with the application’s configurer at `Ordered.HIGHEST_PRECEDENCE`, the order Boot’s own configurer has. The application’s configurer runs first on both. The flag ends true → false, and the recorded assignments are `[true]` → `[true, false]`.

Independent control — U30.3 — The PR identifies false as the pre-existing factory default. The separate startup property still applies.

Independent control — U30.3

- **parent** · finite original JVM · matched. {"return": "configurers in the order Spring applies them=[the application's, Boot's] / leave-group calls=[true] / leaveGroupOnClose=true / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)
- **fix** · finite original JVM · matched. {"return": "configurers in the order Spring applies them=[the application's, Boot's] / leave-group calls=[true, false] / leaveGroupOnClose=false / autoStartup=false / auto-startup calls=[false]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json)

## Preservation and coverage

Registered controls include U30.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.6 minutes after submission.

[`20261222-040059-boot-u26-u30-transac-u30-26a6a8d5` job specification](../../../../../jobs/2026/12/22/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5.json)

[Execution record and original classpath](runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/execution.json)

examples/617-boot-kafka-async-stop-policy/caller/PublicCaller.java (as of 34da303ab8), the fixture the brief names, starts `KafkaAutoConfiguration` and `SslAutoConfiguration` in an `ApplicationContextRunner` with `spring.kafka.admin.auto-create=false`. KafkaContexts.java keeps that runner and adds that listener containers and Kafka Streams are not started. It is new in this registration and byte-identical in U26 and U30 (EW-1). The recipient here is a `StreamsBuilderFactoryBean` subclass that records `setLeaveGroupOnClose` and `setAutoStartup`, in place of that example’s listener container factory. Its listener, broker and shutdown reading are not used, and no observation or verdict of it is reused. Starts.java is new in this registration and byte-identical in all five cases: it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): Starts.java uses it to write every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
