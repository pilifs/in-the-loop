# Proof Workflow review

Spring Boot #52592 · Apply the application timeout to Pulsar transactions

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U27.1 to U27.4 are the brief’s. Rows U27.5 to U27.7 were added by this run and registered with them, before any measurement. The observations are of the context Boot builds from the two pinned module/spring-boot-pulsar archives (4.0.10-SNAPSHOT) with Spring for Apache Pulsar 2.0.8, the Pulsar client 4.1.3 and Temurin 25.0.5+8. Both pins declare Spring Framework 7.0.11-SNAPSHOT: both sides ran the same snapshot jars, built on 2026-11-12 before both pins (setup’s J4). No broker, transaction coordinator or real client takes part. U27.6 begins and commits one transaction on the client double: it shows which timeout the manager hands to the client’s transaction builder, and nothing about a broker enforcing it. A rollback, a failing commit, `PulsarTemplate` and the reactive support are outside the rows. The class path is the changed module’s runtime scope followed by that of core/spring-boot-test, which brings the context runner, as setup recorded them (its J2 and J5). It holds guava, commons-io, error_prone_annotations and j2objc-annotations twice, and no class these rows name is in them.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `979ccd4e9ff5`.** The original JVM observation was `{"return": "PulsarAwareTransactionManager beans=1 [pulsarTransactionManager] / type=org.springframework.pulsar.transaction.PulsarTransactionManager / client=C / timeout=-1 / listeners=[] / a manager made directly from C: timeout=-1 / listeners=[]"}`.

**Landed revision `efc07db70d8b`.** The original JVM observation was `{"return": "PulsarAwareTransactionManager beans=1 [pulsarTransactionManager] / type=org.springframework.pulsar.transaction.PulsarTransactionManager / client=C / timeout=17 / listeners=[L] / a manager made directly from C: timeout=-1 / listeners=[]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f...efc07db70d8b74118a0509f3dee6719133d34065) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52592) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U27.1

`(-1, [])` → `(17, [L])` with client C on both.

Read the auto-configured manager with the 17-second timeout.

The uncustomized manager has the default timeout sentinel. The property supplies seconds and L is the only listener bean.

Falsifier — The merge adds L but leaves the timeout unset, uses another client or omits L.

Alternative implementation — The merge adds L but leaves the timeout unset, uses another client or omits L.

Distinguishing public observation — Read the auto-configured manager with the 17-second timeout. `(-1, [])` → `(17, [L])` with client C on both.

Independent control — U27.3 — Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Independent control — U27.3

- **parent** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=1 [pulsarTransactionManager] / type=org.springframework.pulsar.transaction.PulsarTransactionManager / client=C / timeout=-1 / listeners=[] / a manager made directly from C: timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=1 [pulsarTransactionManager] / type=org.springframework.pulsar.transaction.PulsarTransactionManager / client=C / timeout=17 / listeners=[L] / a manager made directly from C: timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

### Variation · U27.2

`(-1, [])` → `(120, [L])` with the same client.

Change only the timeout value to `2m`.

Two minutes is 120 seconds. Only the duration changed.

Falsifier — A timeout of 2 or 17, or a changed listener list on the merge.

Alternative implementation — A timeout of 2 or 17, or a changed listener list on the merge.

Distinguishing public observation — Change only the timeout value to `2m`. `(-1, [])` → `(120, [L])` with the same client.

Independent control — U27.3 — Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Independent control — U27.3

- **parent** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=1 [pulsarTransactionManager] / type=org.springframework.pulsar.transaction.PulsarTransactionManager / client=C / timeout=-1 / listeners=[] / a manager made directly from C: timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=1 [pulsarTransactionManager] / type=org.springframework.pulsar.transaction.PulsarTransactionManager / client=C / timeout=120 / listeners=[L] / a manager made directly from C: timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

### Control · U27.3

Both return that exact user instance with `(43, [])`.

Provide a user `PulsarTransactionManager(C)` with `setDefaultTimeout(43)` and no listeners. Keep the original properties and L.

Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Falsifier — The context replaces the supplied instance, rewrites 43 or installs L.

Alternative implementation — The context replaces the supplied instance, rewrites 43 or installs L.

Distinguishing public observation — Provide a user `PulsarTransactionManager(C)` with `setDefaultTimeout(43)` and no listeners. Keep the original properties and L. Both return that exact user instance with `(43, [])`.

Independent control — Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Independent control — U27.3

- **parent** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / client=C / timeout=43 / listeners=[] / container factory manager=the PulsarTransactionManager bean"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / client=C / timeout=43 / listeners=[] / container factory manager=the PulsarTransactionManager bean"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

### Challenge · U27.4

Both report enabled and reference the context manager. Its state goes from `(-1, [])` to `(17, [L])`.

With the original auto-configured manager, follow `ConcurrentPulsarListenerContainerFactory.getContainerProperties().transactions()` to `getTransactionManager()` and check `isEnabled()` on the settings.

The listener container must use the unique configured transaction manager. A separate default manager would drop its settings.

Falsifier — The factory is disabled, holds a different object or exposes default settings after customization.

Alternative implementation — The factory could be enabled for transactions and hold a manager of its own with default settings. An enabled flag and a manager that is not null would then say nothing about the timeout and the listener.

Distinguishing public observation — Fetch the `ConcurrentPulsarListenerContainerFactory` bean, follow `getContainerProperties().transactions()` and record `isEnabled()`. Compare `getTransactionManager()` with the `PulsarTransactionManager` bean by identity, and read the default timeout and the listeners from the object the factory holds.

Independent control — U27.3 — Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Independent control — U27.3

- **parent** · finite original JVM · matched. {"return": "container factory transactions enabled=true / its manager=the PulsarTransactionManager bean / timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "container factory transactions enabled=true / its manager=the PulsarTransactionManager bean / timeout=17 / listeners=[L]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

### Control · U27.5

Both contexts have no Pulsar transaction manager bean, and the listener container factory reports transactions disabled with no manager.

Omit `spring.pulsar.transaction.enabled`. Keep the client, the 17-second timeout and L.

Boot declares the manager only when transactions are enabled. A timeout or a listener bean does not enable them.

Falsifier — Either revision creates a manager, or the factory reports transactions enabled.

Alternative implementation — Either revision creates a manager, or the factory reports transactions enabled.

Distinguishing public observation — Omit `spring.pulsar.transaction.enabled`. Keep the client, the 17-second timeout and L. Both contexts have no Pulsar transaction manager bean, and the listener container factory reports transactions disabled with no manager.

Independent control — Boot declares the manager only when transactions are enabled. A timeout or a listener bean does not enable them.

Independent control — U27.5

- **parent** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=0 [] / container factory transactions enabled=false / its manager=none"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "PulsarAwareTransactionManager beans=0 [] / container factory transactions enabled=false / its manager=none"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

### Challenge · U27.6

The client is asked for a transaction with no timeout, and L is not called → L is called before and after the begin and the commit, and the builder is given a timeout of 18 seconds.

With the 17-second timeout and L, begin one transaction on the auto-configured manager with the default definition, record `body` and commit. The client double records what it and its transaction builder are asked.

Spring for Apache Pulsar 2.0.8 passes the manager’s default timeout to the client’s transaction builder and adds one second, so that the native transaction does not expire first. Without a default timeout it sets none.

Falsifier — The merged manager begins without a timeout on the builder, gives 17 or another value, or does not call L.

Alternative implementation — The timeout could be stored on the manager and never used. A getter that returns 17 would then describe a setting that no transaction receives.

Distinguishing public observation — With the 17-second timeout and L, begin one transaction on the auto-configured manager with the default definition, record `body` and commit. The client double records what it and its transaction builder are asked. The client is asked for a transaction with no timeout, and L is not called → L is called before and after the begin and the commit, and the builder is given a timeout of 18 seconds.

Independent control — U27.3 — Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Independent control — U27.3

- **parent** · finite original JVM · matched. {"return": "client=C / one transaction: client.newTransaction, builder.build, body, transaction.commit / completed=true"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "client=C / one transaction: L.beforeBegin, client.newTransaction, builder.withTransactionTimeout(18 SECONDS), builder.build, L.afterBegin, body, L.beforeCommit, transaction.commit, L.afterCommit / completed=true"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

### Variation · U27.7

`(-1, false, [])` → `(17, true, [L])`, read as the timeout, `isRollbackOnCommitFailure()` and the listeners.

Add `spring.transaction.rollback-on-commit-failure=true` to the 17-second timeout.

The transaction properties carry two defaults, and Boot applies both to a manager it customizes.

Falsifier — The merge applies the timeout and leaves the commit-failure setting false.

Alternative implementation — The merge could pass the timeout alone. The other transaction default would then still be ignored for Pulsar.

Distinguishing public observation — Add `spring.transaction.rollback-on-commit-failure=true` to the 17-second timeout. `(-1, false, [])` → `(17, true, [L])`, read as the timeout, `isRollbackOnCommitFailure()` and the listeners.

Independent control — U27.3 — Supplying a Pulsar-aware manager suppresses Boot’s manager factory.

Independent control — U27.3

- **parent** · finite original JVM · matched. {"return": "timeout=-1 / rollbackOnCommitFailure=false / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)
- **fix** · finite original JVM · matched. {"return": "timeout=17 / rollbackOnCommitFailure=true / listeners=[L]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json)

## Preservation and coverage

Registered controls include U27.3, U27.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.5 minutes after submission.

[`20261222-040059-boot-u26-u30-transac-u27-5d83ec34` job specification](../../../../../jobs/2026/12/22/20261222-040059-boot-u26-u30-transac-u27-5d83ec34.json)

[Execution record and original classpath](runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/execution.json)

examples/617-boot-kafka-async-stop-policy/caller/PublicCaller.java (as of 34da303ab8), the fixture the brief names, compares what a listener container factory holds with the context’s settings. That check is kept and adapted to the Pulsar factory: the manager the factory holds is compared with the bean by identity. Its Kafka runner, listener and broker are not used, and no observation or verdict of it is reused. Callbacks.java is new in this registration and byte-identical in U26, U27 and U28 (the callback recorder of EW-1): one ordered log, and transaction listeners that are named by object identity. It uses Spring Framework’s transaction interfaces and no Spring Boot class. Doubles.java is new in this registration and byte-identical in U26 to U29: JDK dynamic proxies for the provider interfaces, which answer false, zero, an empty container or null unless the caller says otherwise. It was checked on Temurin 25.0.5+8 with no Spring class on the class path before registration (13 checks). The client C is such a double in place of the Mockito mock of the upstream fixture: it needs no agent in the observation JVM, and what it answers is written in the caller. Starts.java is new in this registration and byte-identical in all five cases: it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): Starts.java uses it to write every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
