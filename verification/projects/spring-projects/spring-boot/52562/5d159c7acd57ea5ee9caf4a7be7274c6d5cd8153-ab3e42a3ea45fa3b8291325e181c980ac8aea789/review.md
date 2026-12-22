# Proof Workflow review

Spring Boot #52562 · Customize the private MongoDB manager used by Batch

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U28.1 to U28.4 are the brief’s. Rows U28.5 to U28.6 were added by this run and registered with them, before any measurement. The observations are of the context Boot builds from the two pinned module/spring-boot-batch-data-mongodb archives (4.1.3-SNAPSHOT) with Spring Batch 6.0.6, Spring Data MongoDB 5.1.2, the MongoDB driver 5.8.1, Spring Framework 7.0.10 and Temurin 25.0.5+8. No MongoDB server takes part, no job runs and no transaction begins: the rows read how the manager is built and configured. A manager qualified with `@BatchTransactionManager`, schema initialization and `@EnableBatchProcessing` are outside the rows. The class path is the changed module’s runtime scope followed by that of core/spring-boot-test, which brings the context runner, as setup recorded them (its J2 and J5). It holds no library twice.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `5d159c7acd57`.** The original JVM observation was `{"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=none / no receiver"}`.

**Landed revision `ab3e42a3ea45`.** The original JVM observation was `{"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=A, B / receivers=one object / receiver is the application's own instance=no / type=org.springframework.data.mongodb.MongoTransactionManager / database factory=F / timeout=29 / listeners=[]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153...ab3e42a3ea45fa3b8291325e181c980ac8aea789) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52562) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U28.1

Both expose one job repository and zero manager beans. No calls → `[A, B]` on one manager backed by F with final timeout 29.

Supply no transaction manager bean. Start the Batch context and read the callback trace.

The customizers target the fallback manager. The last setter determines the observable timeout.

Falsifier — A manager becomes a bean, the callbacks see different instances, or 29 is missing after the merge.

Alternative implementation — A manager becomes a bean, the callbacks see different instances, or 29 is missing after the merge.

Distinguishing public observation — Supply no transaction manager bean. Start the Batch context and read the callback trace. Both expose one job repository and zero manager beans. No calls → `[A, B]` on one manager backed by F with final timeout 29.

Independent control — U28.3 — The supplied manager satisfies Batch’s need without constructing the fallback.

Independent control — U28.3

- **parent** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)
- **fix** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=A, B / receivers=one object / receiver is the application's own instance=no / type=org.springframework.data.mongodb.MongoTransactionManager / database factory=F / timeout=29 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)

### Variation · U28.2

No calls → `[B, A]` on one manager backed by F with final timeout 11. Bean counts stay one repository and zero managers.

Reverse only the priorities by changing B’s order to 5.

Only callback order changed. A now writes the last value.

Falsifier — The merge fixes the original order or leaves the timeout at 29.

Alternative implementation — The merge fixes the original order or leaves the timeout at 29.

Distinguishing public observation — Reverse only the priorities by changing B’s order to 5. No calls → `[B, A]` on one manager backed by F with final timeout 11. Bean counts stay one repository and zero managers.

Independent control — U28.3 — The supplied manager satisfies Batch’s need without constructing the fallback.

Independent control — U28.3

- **parent** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)
- **fix** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=B, A / receivers=one object / receiver is the application's own instance=no / type=org.springframework.data.mongodb.MongoTransactionManager / database factory=F / timeout=11 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)

### Control · U28.3

Both have one repository, that one manager bean at 47 and an empty trace.

Provide a single user `MongoTransactionManager(F)` with timeout 47 alongside both customizers.

The supplied manager satisfies Batch’s need without constructing the fallback.

Falsifier — A customizer runs on either a hidden second manager or the user instance.

Alternative implementation — A customizer runs on either a hidden second manager or the user instance.

Distinguishing public observation — Provide a single user `MongoTransactionManager(F)` with timeout 47 alongside both customizers. Both have one repository, that one manager bean at 47 and an empty trace.

Independent control — The supplied manager satisfies Batch’s need without constructing the fallback.

Independent control — U28.3

- **parent** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / timeout=47 / listeners=[] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)
- **fix** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / timeout=47 / listeners=[] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)

### Challenge · U28.4

Before, no receiver is recorded. After, `[A, B]` still yields 29 and the same receiver contains exactly `[L]`. Neither publishes a manager bean.

With no manager bean, add one `TransactionExecutionListener` L to the original context. Read `getTransactionExecutionListeners()` on A’s recorded receiver after startup.

Listener installation is independent of the two user callbacks. It should reach the same privately constructed object.

Falsifier — A and B run but the merged receiver lacks L, contains duplicates or escapes as a bean.

Alternative implementation — The listeners could be installed on another manager than the one A and B received, or the customized manager could be published as a bean. A trace of A and B alone would show neither.

Distinguishing public observation — Start the context with a `TransactionExecutionListener` bean L beside A and B. After startup read `getTransactionExecutionListeners()` on the object A’s call received, and count the `MongoTransactionManager` beans.

Independent control — U28.3 — The supplied manager satisfies Batch’s need without constructing the fallback.

Independent control — U28.3

- **parent** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)
- **fix** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=A, B / receivers=one object / receiver is the application's own instance=no / type=org.springframework.data.mongodb.MongoTransactionManager / database factory=F / timeout=29 / listeners=[L]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)

### Challenge · U28.5

No calls → `[A, B]` on one manager backed by F with final timeout 17.

Keep A at 10 and B at 20 and add `spring.transaction.default-timeout=17s`.

Boot’s transaction properties are themselves a customizer without a declared order, so they are applied after customizers that declare one. The last setter decides the timeout.

Falsifier — The merged timeout is 29 or 11, or the property changes the order of A and B.

Alternative implementation — The application’s ordered customizers could be applied last and keep 29. The property would then have no effect on the manager Batch uses whenever a customizer sets a timeout.

Distinguishing public observation — Keep A at 10 and B at 20 and add `spring.transaction.default-timeout=17s`. No calls → `[A, B]` on one manager backed by F with final timeout 17.

Independent control — U28.3 — The supplied manager satisfies Batch’s need without constructing the fallback.

Independent control — U28.3

- **parent** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)
- **fix** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=A, B / receivers=one object / receiver is the application's own instance=no / type=org.springframework.data.mongodb.MongoTransactionManager / database factory=F / timeout=17 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)

### Variation · U28.6

No calls → `[A, B, D]` on one manager with final timeout 29. C is never called.

Add customizer C for `JdbcTransactionManager` at order 1 and customizer D for `AbstractPlatformTransactionManager` at order 30. Neither sets a timeout.

Boot calls a customizer only with a manager of the type it declares. A MongoDB manager is an `AbstractPlatformTransactionManager` and is no `JdbcTransactionManager`.

Falsifier — C is called, D is skipped, or the calls reach different objects.

Alternative implementation — The merge could call only customizers declared for `MongoTransactionManager` itself, or every customizer whatever its type. A customizer for the common base class, which is how the timeout property and the listeners arrive, tells these apart.

Distinguishing public observation — Add customizer C for `JdbcTransactionManager` at order 1 and customizer D for `AbstractPlatformTransactionManager` at order 30. Neither sets a timeout. No calls → `[A, B, D]` on one manager with final timeout 29. C is never called.

Independent control — U28.3 — The supplied manager satisfies Batch’s need without constructing the fallback.

Independent control — U28.3

- **parent** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=none / no receiver"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)
- **fix** · finite original JVM · matched. {"return": "JobRepository beans=1 / MongoTransactionManager beans=0 [] / customizer calls=A, B, D / receivers=one object / receiver is the application's own instance=no / type=org.springframework.data.mongodb.MongoTransactionManager / database factory=F / timeout=29 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json)

## Preservation and coverage

Registered controls include U28.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.5 minutes after submission.

[`20261222-040059-boot-u26-u30-transac-u28-94a03e4b` job specification](../../../../../jobs/2026/12/22/20261222-040059-boot-u26-u30-transac-u28-94a03e4b.json)

[Execution record and original classpath](runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/execution.json)

examples/611-boot-mongo-batch-writer/caller/PublicCaller.java (as of 34da303ab8), the fixture the brief names, starts `BatchDataMongoAutoConfiguration` in an `ApplicationContextRunner` with a `MongoDatabaseFactory` bean and reads the `JobRepository`. That entry is kept. Its replica set, its write and its recording manager are not used: the factory is a double, nothing is written, and the private manager is seen through the application’s customizers. No observation or verdict of that example is reused. Callbacks.java is new in this registration and byte-identical in U26, U27 and U28 (the callback recorder of EW-1): one ordered log, and transaction listeners that are named by object identity. It uses Spring Framework’s transaction interfaces and no Spring Boot class. Doubles.java is new in this registration and byte-identical in U26 to U29: JDK dynamic proxies for the provider interfaces, which answer false, zero, an empty container or null unless the caller says otherwise. It was checked on Temurin 25.0.5+8 with no Spring class on the class path before registration (13 checks). The factory F is such a double in place of the Mockito mock of the upstream regression, and returns `MongoExceptionTranslator.DEFAULT_EXCEPTION_TRANSLATOR` as that mock does. Starts.java is new in this registration and byte-identical in all five cases: it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): Starts.java uses it to write every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
