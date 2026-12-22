# Spring Boot U26–U30 · Transaction managers and Kafka Streams

**All five merges did what the brief predicted, on every row. One row this run added shows what #50432 does when its property is not set: Boot's configurer now assigns `false`, so a Kafka Streams factory that an application had already told to leave its group is reset. It is held.** The callers ran 33 histories on both original revisions: the brief's 20 rows and 13 that this run added and registered with them, before any measurement. All 66 observations matched the registered predictions, the predicted problem included. Twenty-four histories changed and nine stayed the same, eight of them independent controls. Of the brief's 20 rows, 14 changed and six stayed the same. Nothing differed unexpectedly.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U30.5 · An omitted property is assigned as `false`](#u30--leave-the-group-on-close) · `RC-7573bff741` | The configurer assigns nothing, and a flag the application set to `true` stays | The configurer assigns `false`, and the flag is `false` | New with #50432, whose description says nothing changes unless the property is set. Reachable in a context only by a configurer that runs before Boot's (U30.7). A configurer with the default order still decides (U30.6). No upstream report was found. Held. |

It was investigated once on the recorded evidence. Nothing is prepared for upstream, and no entry was added to the register of bugs to report.

The brief asks which behaviour changed as intended, which stayed fixed and which differed unexpectedly.

- **Changed as intended:** 22 rows. The brief's U26.1, U26.2, U26.4, U27.1, U27.2, U27.4, U28.1, U28.2, U28.4, U29.1, U29.4, U30.1, U30.2 and U30.4, and the added U26.6, U26.7, U27.6, U27.7, U28.5, U28.6, U29.5 and U30.6. In U30.6 only the recorded assignments differ, and the flag ends `true` on both.
- **Changed as predicted, and not what the change was for:** two rows, the added U30.5 and U30.7.
- **Stayed fixed:** nine rows. The eight controls and U29.2.
- **Differed unexpectedly:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 33 rows on both sides. Each row is one history on named inputs, and says nothing about its neighbours.
- **Open question:** none registered and none raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

Each table marks its unchanged control. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

Every row starts a new, narrow application context with Boot's `ApplicationContextRunner`, in a JVM of its own. No broker, database or server takes part, and nothing is started. Where the brief names a mock provider, the callers use a hand-written double instead, a JDK dynamic proxy whose answers are written in the caller, so that no agent runs in the observation JVM. An object is told apart by identity: a listener appears under its label only if it is the very object the row created.

## U26 · Listeners on the Kafka manager

[#52524 review](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/review.md) · `4f67ceb843a8` → `ada21161199a` · [Plan](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/runtime.json)

Each context has `KafkaAutoConfiguration`, `SslAutoConfiguration` and `TransactionManagerCustomizationAutoConfiguration`, the property `spring.kafka.producer.transaction-id-prefix=orders-`, and two `TransactionExecutionListener` beans. B is registered before A. A has order 10 and B order 20. The caller reads the `KafkaTransactionManager` bean: its default timeout and its listeners in iteration order.

| Row | Context | Parent | Landing |
|---|---|---|---|
| U26.1 | The scenario | One manager bean, listeners `[]` | `[A, B]` |
| U26.2 | B's order is 5 | `[]` | `[B, A]` |
| U26.3 · Control | No transaction ID prefix | No `KafkaTransactionManager` bean, and none on the container factory | The same |
| U26.4 | Follow `ConcurrentKafkaListenerContainerFactory` to the manager its container properties hold | The same object as the bean, `[]` | The same object as the bean, `[A, B]` |
| U26.5 · added Control | A manager of the application's own with timeout 43, and `spring.transaction.default-timeout=17s` | That one bean, the application's instance, timeout 43, `[]`. The container factory holds it | The same |
| U26.6 · added | `spring.transaction.default-timeout=17s` | Timeout -1, `[]` | Timeout 17, `[A, B]` |
| U26.7 · added | One transaction through the auto-configured manager, on a producer double of the application's | The producer begins, commits and is closed. No listener is called | A then B are called before and after the begin and before and after the commit, around the same producer calls |

The landing registers each listener once, in priority order, and reversing only B's priority reverses the list (U26.1, U26.2). Registration order does not decide: B was registered first in both. Without the prefix neither build has a manager, so the listener beans enable nothing (U26.3). The listener container factory holds the one manager bean on both builds, so its containers get the registrations too (U26.4).

U26.5 is the ownership the brief's objective asks about: a manager the application supplies is left as it is, with its own timeout and no listeners, although the context has both listeners and the timeout property. U26.6 shows the merge brings more than listeners. The manager is now customized like the others, so `spring.transaction.default-timeout` reaches it as well. The pull request says so itself, and adds that Spring for Apache Kafka records that timeout without enforcing it. Read from the source of 4.0.8, the manager copies it to its resource holder and nothing in these rows reads it again.

U26.7 answers the limit the brief names, that a list does not prove delivery. The landing's whole sequence is `A.beforeBegin`, `B.beforeBegin`, the factory's `createProducer`, the producer's `beginTransaction`, `A.afterBegin`, `B.afterBegin`, the body, `A.beforeCommit`, `B.beforeCommit`, the producer's `commitTransaction`, `A.afterCommit`, `B.afterCommit`, and the producer's `close`. The parent's sequence is the same without the eight listener calls. The manager is Boot's on both, built on the application's producer factory.

**Scope and reuse.** [`examples/617-boot-kafka-async-stop-policy`](../../examples/617-boot-kafka-async-stop-policy/caller/PublicCaller.java), as of `34da303ab8`, is the fixture the brief names. It starts `KafkaAutoConfiguration` and `SslAutoConfiguration` in a context runner with `spring.kafka.admin.auto-create=false` and reads the real `ConcurrentKafkaListenerContainerFactory`. `KafkaContexts.java` keeps that runner and adds that listener containers and Kafka Streams are not started. It is new here and the same file in U26 and U30, as the brief's EW-1 asks. The real container factory is kept too. That example's listener, broker and shutdown reading are not used, and no observation or verdict of it was reused. `Callbacks.java`, the callback recorder of EW-1, is new here and the same file in U26, U27 and U28. `Doubles.java` is new here and the same file in U26 to U29, and `Starts.java` in all five. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`, here and in the four other cases. Outside the evidence: a broker, a producer send, a running listener container, a transaction that fails or rolls back, and the `@Transactional` interceptor.

## U27 · Timeout and listener on the Pulsar manager

[#52592 review](../../verification/projects/spring-projects/spring-boot/52592/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f-efc07db70d8b74118a0509f3dee6719133d34065/review.md) · `979ccd4e9ff5` → `efc07db70d8b` · [Plan](../../verification/projects/spring-projects/spring-boot/52592/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f-efc07db70d8b74118a0509f3dee6719133d34065/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52592/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f-efc07db70d8b74118a0509f3dee6719133d34065/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52592/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f-efc07db70d8b74118a0509f3dee6719133d34065/runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52592/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f-efc07db70d8b74118a0509f3dee6719133d34065/runs/20261222-040059-boot-u26-u30-transac-u27-5d83ec34/runtime.json)

Each context has `PulsarAutoConfiguration` and `TransactionManagerCustomizationAutoConfiguration`, a client double C as the `PulsarClient` bean, one listener bean L, `spring.pulsar.transaction.enabled=true` and `spring.transaction.default-timeout=17s`. The pairs below are the manager's default timeout in seconds and its listeners. In every row that reads Boot's manager, a manager the caller makes directly from C reads `(-1, [])`, which is the comparison the brief asks for.

| Row | Context | Parent | Landing |
|---|---|---|---|
| U27.1 | The scenario | Client C, `(-1, [])` | Client C, `(17, [L])` |
| U27.2 | The timeout is `2m` | `(-1, [])` | `(120, [L])` |
| U27.3 · Control | A manager of the application's own on C, with timeout 43 | That instance, `(43, [])`. The container factory holds it | The same |
| U27.4 | Follow `ConcurrentPulsarListenerContainerFactory` to its transaction settings | Enabled, and holds the manager bean, `(-1, [])` | Enabled, and holds the manager bean, `(17, [L])` |
| U27.5 · added Control | Transactions are not enabled | No manager bean. The factory reports transactions disabled and holds no manager | The same |
| U27.6 · added | One transaction through the auto-configured manager, on the client double | The client is asked for a transaction and its builder is given no timeout. L is not called | The builder is given a timeout of 18 seconds. L is called before and after the begin and the commit |
| U27.7 · added | `spring.transaction.rollback-on-commit-failure=true` as well | `(-1, false, [])` | `(17, true, [L])` |

The landing applies the timeout in seconds, `17s` as 17 and `2m` as 120, and installs L, on the manager that holds the application's client (U27.1, U27.2). The listener container factory holds that same manager, so its settings are the ones the containers use (U27.4). A manager the application supplies keeps 43 and gets no listener (U27.3), and a timeout or a listener bean does not enable transactions (U27.5). Both transaction defaults arrive, the timeout and the commit-failure setting (U27.7).

U27.6 follows the timeout to the object that consumes it. When the merged manager begins a transaction, the client's transaction builder is given `withTransactionTimeout(18, SECONDS)`: Spring for Apache Pulsar 2.0.8 passes the manager's default timeout on and adds one second, so that the native transaction does not expire first. The parent gives the builder no timeout, so whatever the client does by default applies. So after this merge an application that sets `spring.transaction.default-timeout`, perhaps for another manager, also limits its Pulsar transactions. The description of #52524 names this consequence as its reason to leave Pulsar out, and #52592 then made the change, which is labelled a bug fix for 4.0.10. No broker enforced a timeout here.

**Scope and reuse.** [`examples/617-boot-kafka-async-stop-policy`](../../examples/617-boot-kafka-async-stop-policy/caller/PublicCaller.java), as of `34da303ab8`, compares what a listener container factory holds with the context's settings. That check is kept and adapted to the Pulsar factory: the manager it holds is compared with the bean by identity. Its Kafka runner, listener and broker are not used, and no observation or verdict of it was reused. The client C is a double from `Doubles.java` in place of the Mockito mock of the upstream fixture. Both pins declare Spring Framework 7.0.11-SNAPSHOT, and both sides ran the same snapshot jars, built on 12 November 2026 before both pins, as setup recorded. Outside the evidence: a broker, a transaction coordinator, a real client, a rollback, a failing commit, `PulsarTemplate` and the reactive support.

## U28 · The manager Batch builds for itself

[#52562 review](../../verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/review.md) · `5d159c7acd57` → `ab3e42a3ea45` · [Plan](../../verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/runs/20261222-040059-boot-u26-u30-transac-u28-94a03e4b/runtime.json)

Each context has `BatchDataMongoAutoConfiguration` and `TransactionManagerCustomizationAutoConfiguration`, a `MongoDatabaseFactory` double F, and two `TransactionManagerCustomizer<MongoTransactionManager>` beans. B is registered before A. A has order 10 and sets the timeout to 11, and B has order 20 and sets it to 29. Each customizer records its label and the object it received. Every row has exactly one `JobRepository` bean on both builds.

| Row | Context | Parent | Landing |
|---|---|---|---|
| U28.1 | No manager bean | No manager bean. No customizer is called | No manager bean. `[A, B]` on one manager backed by F, timeout 29 |
| U28.2 | B's order is 5 | No customizer is called | `[B, A]` on one manager, timeout 11 |
| U28.3 · Control | A `MongoTransactionManager` bean of the application's own, with timeout 47 | That one bean at 47. No customizer is called | The same |
| U28.4 | A listener bean L as well | No customizer is called | `[A, B]`, timeout 29, and the same object holds `[L]` |
| U28.5 · added | `spring.transaction.default-timeout=17s` as well | No customizer is called | `[A, B]`, timeout 17 |
| U28.6 · added | Customizer C for JDBC managers at order 1 and customizer D for the common base class at order 30 | No customizer is called | `[A, B, D]` on one manager, timeout 29. C is never called |

On the landing the application's customizers see the manager Boot builds for Batch, once each and in priority order, although that manager never becomes a bean (U28.1, U28.2, U28.4). All calls of a row reach one object, it is backed by F, and it is not a manager the application made. With a manager of the application's own no fallback is built and no customizer runs, on both builds (U28.3).

U28.5 shows who has the last word on the timeout. Boot's transaction properties are a customizer without a declared order, so they are applied after A and B, and the manager ends at 17 and not at 29. U28.6 shows which customizers apply: those declared for `MongoTransactionManager` or for a type it extends, which is how the timeout property and the listeners arrive. A customizer for another kind of manager is not called.

**Scope and reuse.** [`examples/611-boot-mongo-batch-writer`](../../examples/611-boot-mongo-batch-writer/caller/PublicCaller.java), as of `34da303ab8`, is the fixture the brief names. It starts `BatchDataMongoAutoConfiguration` in a context runner with a `MongoDatabaseFactory` bean and reads the `JobRepository`. That entry is kept. Its replica set, its write and its recording manager are not used: the factory is a double, nothing is written, and the private manager is seen through the application's customizers. No observation or verdict of that example was reused. F returns `MongoExceptionTranslator.DEFAULT_EXCEPTION_TRANSLATOR`, as the mock of the upstream regression does. Outside the evidence: a MongoDB server, a job, a transaction, a manager qualified with `@BatchTransactionManager`, schema initialization and `@EnableBatchProcessing`.

## U29 · The setting that selects the JDBC manager

[#52399 review](../../verification/projects/spring-projects/spring-boot/52399/e63f2055a04f825b70778a12e1cf967a7882bfe8-512a4f742eda1891fcba1f2f7a900e9adb1b45aa/review.md) · `e63f2055a04f` → `512a4f742eda` · [Plan](../../verification/projects/spring-projects/spring-boot/52399/e63f2055a04f825b70778a12e1cf967a7882bfe8-512a4f742eda1891fcba1f2f7a900e9adb1b45aa/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52399/e63f2055a04f825b70778a12e1cf967a7882bfe8-512a4f742eda1891fcba1f2f7a900e9adb1b45aa/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52399/e63f2055a04f825b70778a12e1cf967a7882bfe8-512a4f742eda1891fcba1f2f7a900e9adb1b45aa/runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52399/e63f2055a04f825b70778a12e1cf967a7882bfe8-512a4f742eda1891fcba1f2f7a900e9adb1b45aa/runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/runtime.json)

Each context has `DataSourceTransactionManagerAutoConfiguration` and one `DataSource` double. Its connections start with auto-commit on, and `commit()` throws one `SQLTimeoutException`, E. The caller gets the sole `PlatformTransactionManager`, begins a transaction with the default definition and commits. J is `JdbcTransactionManager` and D is exactly `DataSourceTransactionManager`. The current key is `spring.persistence.exceptiontranslation.enabled` and the old one `spring.dao.exceptiontranslation.enabled`.

| Row | Settings | Parent | Landing |
|---|---|---|---|
| U29.1 | Current key `false` | J, `QueryTimeoutException` | D, `TransactionSystemException` |
| U29.2 | Current key `true` | J, `QueryTimeoutException` | The same |
| U29.3 · Control | Neither key | J, `QueryTimeoutException` | The same |
| U29.4 | Current key `true`, old key `false` | D, `TransactionSystemException` | J, `QueryTimeoutException` |
| U29.5 · added | Old key `false` alone | D, `TransactionSystemException` | J, `QueryTimeoutException` |
| U29.6 · added Control | A plain manager of the application's own, current key `true` | That instance, D, `TransactionSystemException` | The same |

In every row the cause of what the application catches is E itself, and the transaction status is completed afterwards. The landing reads the current key and nothing else: disabling it selects the plain manager (U29.1), and the old key no longer decides, with the current key beside it (U29.4) or alone (U29.5). The pull request names that mirror case, and Boot's metadata has marked the old key as replaced, at level error, since 4.0.0. A manager the application supplies is used as it is, whatever the key says (U29.6).

The rows also record what the connection was asked to do, which is the state the brief wants kept apart from the exception. With J it is `setAutoCommit(false)`, `commit`, `rollback`, `setAutoCommit(true)`, `close`. With D there is no `rollback`. So the setting decides more than the type an application catches: after a failed commit the translating manager asks the connection to roll back, and the plain one hands it back without. Read from the source of Spring Framework 7.0.10, the translated exception is no `TransactionException`, so the manager's base class rolls back, while the plain manager's `TransactionSystemException` is one and leads to a rollback only when `rollbackOnCommitFailure` is set. Each build does this for the manager it selects. What the merge changes is which key selects.

**Scope and reuse.** [`examples/610-boot-secondary-jpa-rollback`](../../examples/610-boot-secondary-jpa-rollback/caller/PublicCaller.java), as of `c679a48e3a`, is the fixture the brief names. It registers its data sources in a context runner and reads what was committed. Its starting point is kept: a `DataSource` bean in a context runner. Its Hikari pools, H2 database, JPA units and row counts are not used, because here the connection is a double whose `commit()` throws. No observation or verdict of that example was reused. Outside the evidence: a database, a pool, a driver, other SQL exceptions, a failed rollback, `spring.transaction.rollback-on-commit-failure`, the persistence exception post-processor that the same key switches, the properties migrator and a custom `sql-error-codes.xml`.

## U30 · Leave the group on close

[#50432 review](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/review.md) · `42e725db10c0` → `66b7a98edcdd` · [Plan](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/runs/20261222-040059-boot-u26-u30-transac-u30-26a6a8d5/runtime.json) · [Notes on U30.5](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/evidence-notes.md)

Each context comes from the Kafka runner shared with U26, with a configuration class annotated `@EnableKafkaStreams`, `spring.application.name=demo` and Streams not started. The caller takes Boot's `StreamsBuilderFactoryBeanConfigurer` bean and applies it to a recipient of its own: a `StreamsBuilderFactoryBean` subclass that records each `setLeaveGroupOnClose` and `setAutoStartup` call and keeps the flag it was last given. In every row the recipient's auto-startup ends `false` on both builds.

| Row | History | Parent | Landing |
|---|---|---|---|
| U30.1 | Property `true` | No assignment, flag `false` | Assigns `true`, flag `true` |
| U30.2 | Property `false` | No assignment, flag `false` | Assigns `false`, flag `false` |
| U30.3 · Control | Property omitted | Flag `false` | The same |
| U30.4 | Property `true`, the one configurer applied to two recipients | `false` and `false` | `true` and `true`, and the first is still `true` after the second |
| U30.5 · added, Remaining defect | Property omitted. The application calls `setLeaveGroupOnClose(true)` on the recipient first | No assignment, and the flag stays `true` | Assigns `false`, and the flag is `false` |
| U30.6 · added | Property omitted. An application configurer with the default order sets `true`. The context's configurers are applied in Spring's order | Boot's runs first. Assignments `[true]`, flag `true` | Boot's runs first. Assignments `[false, true]`, flag `true` |
| U30.7 · added | As U30.6, with the application's configurer at the highest precedence | The application's runs first. Assignments `[true]`, flag `true` | The application's runs first. Assignments `[true, false]`, flag `false` |

The landing passes the property to the recipient, `true` as `true` and `false` as an explicit `false`, and does so again for a second recipient without disturbing the first (U30.1, U30.2, U30.4). With the property omitted the flag is `false` on both builds and the neighbouring startup setting is applied as before (U30.3). The control reads the flags, as the brief's does. What the configurer assigns in that case is the subject of the next three rows.

**The finding, investigated once.** U30.5 was added by this run from a reading of the landing's source, registered as a defect the change would introduce, and it matched (`RC-7573bff741`). The merged property is a primitive `boolean` that is `false` when nothing is set, and the configurer passes it on every use, so it cannot tell an omitted property from one set to `false`. A recipient that already had the flag set to `true` is therefore reset. The parent's configurer does not touch the flag.

U30.6 and U30.7 bound the reach, with the context's configurers applied in the order `ObjectProvider.orderedStream()` gives them, which is how Spring for Apache Kafka 4.1.0 configures the factory it creates. Boot's configurer has the highest precedence. An application configurer with the default order runs after it and still decides: the flag ends `true` on both builds (U30.6). That was the way to set the option before this change, and it keeps working. Only a configurer at the same highest precedence, which runs before Boot's because the application's beans are registered first, is overridden after the merge (U30.7).

The pull request's description says the default is `false`, the same as the factory's, *so there should be no change in behaviour unless the property is explicitly set*. That holds for a factory that Boot's configurer reaches first, and U30.5 and U30.7 are the case where it does not. The reading against a defect is that this configurer already assigns auto-startup and the cleanup settings from their defaults in the same way, at the highest precedence, so that later configurers can override it. No application with a configurer ahead of Boot's was looked for. The one other caller read, the Kafka Streams binder of Spring Cloud Stream on its main branch, applies the configurers to factories whose flag it has not set. Spring Boot's `main` has the same lines on 22 December 2026, the change shipped in 4.2.0, and a search of the project's issues, pull requests and release notes found no report. The assessment is ambiguous on an extension point, impact plausible and not shown, introduced by this change, no upstream match, held. [The notes](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/evidence-notes.md) give the reproduction, the source lines and the search.

**Scope and reuse.** [`examples/617-boot-kafka-async-stop-policy`](../../examples/617-boot-kafka-async-stop-policy/caller/PublicCaller.java), as of `34da303ab8`, supplies the runner that `KafkaContexts.java` keeps, as in U26. The recipient here is a recording `StreamsBuilderFactoryBean` subclass in place of that example's listener container factory. Its listener, broker and shutdown reading are not used, and no observation or verdict of it was reused. `StreamsBuilderFactoryBean` has no getter for the flag, so the factory bean of the context itself is not read, and the upstream test reads its private field instead. Outside the evidence: a broker, a topology, a running Kafka Streams instance, and whether a consumer leaves its group.

## Inputs, attempts and limits

[Commission](../../briefs/accepted/boot-u26-u30-transactions.md) · [Ordered comparisons](../../verification/project-submissions/5b82bfa111cd1bccf0cfd1151c5b2fe88dcaba17948bfd173f7a4f4b5cea8c95/7efb94875763b89b8f6bfa636ad056a0cd27607d651e036f2c47c15d5224e414.json) · [Setup](../../verification/setups/boot-u26-u30-transactions/setup-record.md) · [Input lock](../../verification/setups/boot-u26-u30-transactions/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u26-u30-transactions/observations.manifest.json) · [Job history](../../verification/batches/boot-u26-u30-transactions-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. For U30 the brief names the properties class, and the Streams configuration changed with it. Each landing is its pull request's merge commit, and registration checked the parent and the landing on the first-parent chain and both trees against the input lock. Setup had made every case ready on 22 December with the task `landed-tests`, and this run changed none of it.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `65afffa51d` supplied the build JDK, Temurin 25.0.5+8, for all five. The wrapper chose Gradle 9.8.1 for U26, U28 and U29, 9.9.1 for U27 and 9.6.1 for U30. U26, U28, U29 and U30 resolved every dependency at a released version. U27's two pins declare snapshot versions: setup resolved 37 timestamped snapshot modules, the same files for both sides, and judged that the Spring Framework 7.0.11 snapshot on the class path was built before both pins.

Each deployment joins two runtime scopes that setup recorded, with nothing left out: the changed module's first, so that its versions win, and then that of `core/spring-boot-test`, which brings the context runner. No build ran that joined class path as one. Outside U28 it holds a few libraries at two versions, commons-io in four cases and three more in U27, and no class these rows name is in them. Within each pair every entry but the changed module's own archive is the same bytes in the same order on both sides.

| Case | Module | Tests setup executed | Landed tests transplanted onto the parent | Launch entries a side | Changed class files in the archive |
|---|---|---:|---|---:|---:|
| U26 | `module/spring-boot-kafka` | 105 | 53, of which 1 fails | 138 | 2 |
| U27 | `module/spring-boot-pulsar` | 149 | 77, of which 1 fails | 141 | 2 |
| U28 | `module/spring-boot-batch-data-mongodb` | 27 | 14, of which 1 fails | 128 | 3 |
| U29 | `module/spring-boot-jdbc` | 20 | 10, of which 1 fails | 149 | 1 |
| U30 | `module/spring-boot-kafka` | 107 | 54, of which 1 fails | 138 | 14 |
| **Total** | | **408** | | **694** | **22** |

In each case the one transplant failure is the upstream regression for the change, so every pair has an upstream test that tells its two builds apart. The rows here go beyond those tests: order and its reversal, the timeouts, the container factories, the failed commit, repeated configuration and the added rows. Of 374 corresponding members across the five archive pairs, 23 changed: the 22 class files and U30's configuration metadata. None was added or removed. In U30 thirteen of the fourteen class files are nested classes of `KafkaProperties`. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `47c473de4db4` precede measurement. Each job took the archives setup had built and kept and rebuilt nothing. It compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new JVM for each row and side with a 256 MB heap, its own temporary folder and a UTF-8 locale, on Eclipse Temurin 25.0.5+8-LTS.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| U26 | `20261222-040059-boot-u26-u30-transac-u26-2152527c` | `8569aba86345ca0310a9b72b42c0b2f8986cd4706bfc7bafc6600fd65ccc56b2` | 17.4 s | 47.7 s | 66 s | 420 MiB |
| U27 | `20261222-040059-boot-u26-u30-transac-u27-5d83ec34` | `a34fbc18f6c45703c66ec30d40c769a0f797a301ccd387eb42563e124ef63c06` | 16.0 s | 45.4 s | 62 s | 405 MiB |
| U28 | `20261222-040059-boot-u26-u30-transac-u28-94a03e4b` | `900c42559e1298c5fbc1fd3d2ae1c570fdb3168e98ad87f2e90112a0baf2ea5a` | 14.4 s | 46.9 s | 62 s | 285 MiB |
| U29 | `20261222-040059-boot-u26-u30-transac-u29-d7cf1e60` | `4e5186863ca8c2fee9d83da672cd81ef5d1595c2375e6b2053b53713bf574110` | 10.0 s | 48.1 s | 58 s | 350 MiB |
| U30 | `20261222-040059-boot-u26-u30-transac-u30-26a6a8d5` | `fba9b3305a100afe3e662a3fa24b23ddd939fc265eaeb5affade9c82f93c435e` | 17.4 s | 47.2 s | 65 s | 406 MiB |
| **Total** | | | **75.2 s** | **235.3 s** | **313 s** | |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, each measured on the runner's clock. All five jobs passed on their first attempt, and the watcher collected them in `34f3adc8f762`. They started about two minutes after they were written to the queue. The job generator's estimate of 6 GiB a job was 15 to 22 times the peak.

### Checks on the evidence

- **Every side against its prediction.** A script compared three readings of each of the 66 outcomes with the values registered in the plans: the collected `observations.json`, the rows of `execution.json` and the staged review. All are equal. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** All 1,388 ordered launch entries of the five jobs have the names and the digests setup recorded, so no archive needed an entry-by-entry binding. Within each pair the two sides differ at position 0 alone, the changed module's archive. The launcher checks from each JVM's class-loading log that every named provider class came from its registered entry: Boot's changed class from the pinned archive at position 0, the context runner from `spring-boot-test` at position 1, and the managers, the Pulsar client interface, the job repository and the Streams factory from their own archives.
- **Callers that compile on both sides.** Before registration all five callers compiled against the landing's and the parent's class paths without warnings. No caller was run on a pinned archive outside the jobs.
- **The doubles on the JDK alone.** With no Spring class on the class path, on the same Temurin 25.0.5, the doubles passed 13 checks before registration: identity, use as a map key, the plain answers, a builder that hands back itself, a completed future, and a checked exception that arrives as the very object thrown.
- **Predictions from the sources.** Every predicted value was derived before registration from the pinned Boot sources and from the tagged sources of Spring Framework 7.0.10, Spring for Apache Kafka 4.0.8 and 4.1.0, Spring for Apache Pulsar 2.0.8, Spring Data MongoDB 5.1.2 and Spring Batch 6.0.6. The 18-second timeout of U27.6 and the `rollback` call of U29 came from that reading and were not in the brief.
- **Staging again.** The five reviews were staged a second time after the commit that added the evidence notes. The `review.md` and `review.json` of U26 to U29 kept their digests. U30's changed in one way, as intended: it gained its link to the notes.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. Each change here is one call added to, or one key changed in, a bean method that Spring's container invokes: the behaviour a caller sees depends on condition evaluation, bean ordering and generic type matching inside the container, for which the strict checker has no model on this route. A proof under stand-ins for the container would be a proof about the stand-ins. U30 is the one case with a small closed domain, a property that is `true`, `false` or omitted and a flag that starts `true` or `false`, and this run observed four of those six combinations. It left out the two in which the property is set and the flag starts `true`. A reader who wants a universal claim, such as *every customizer bean is applied exactly once to every manager Boot builds*, would need a checked model of the customizer collection and its ordering.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commit `34f3adc8f762` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U26 | `71890866dbd97c367d3544d65fbe2fadd3fac84aff9078ce44c5d9d01d7d3c92` | `b27c27b1bb82485fdc07d5bb902cd202f928a670ac30f2f6f546d1a06a4c7261` |
| U27 | `fbff7fbc505ed2021c5048e3054f2cd263ee4c033ba1ab9b6fb9107f6f5d9c6c` | `dbbe3487015ad2fd1aba82afa91c0a953b1a960b89f7adcebb9103105a96f5b1` |
| U28 | `02eb36284b94c2ac5cdde84369963d212da20d3193be10c0a52935560a31f611` | `acf5b81b99b556b49db370b59769fde25cc3b3f6481bfce349f3e7a9011070e9` |
| U29 | `fa132cac7d0129a7e1e437121c90223b224b4d5d54b41ebd56f7194ccedd1d9f` | `8dc158d8b839dd1c459cfd006d6cec57c40a3726572226618b403060546832c0` |
| U30 | `f41fb69b18d3550a05d6d5ea31aa9f281e1f0935123e0df075bb782f770bb4c4` | `f7f8e1085d777ab0f898312478441548fb32be8a09125b7845cc3d928b3b8515` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/5b82bfa111cd1bccf0cfd1151c5b2fe88dcaba17948bfd173f7a4f4b5cea8c95/7efb94875763b89b8f6bfa636ad056a0cd27607d651e036f2c47c15d5224e414.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review, and maintenance then publishes the five reviews.
- **The assessment.** The preview validated against the prepared case, and the frozen request is in the private cache for the watcher to record from integration after this evidence lands, with `python3 llm-dlc/tools/review_candidates.py record FILE`.

  | Candidate | Decision | Frozen request |
  |---|---|---|
  | `RC-7573bff741` · U30.5 | Reviewed. Ambiguous on an extension point, impact plausible, introduced by the change, no upstream match. Held | `~/.cache/in-the-loop/u26-u30/confirmation/U30-RC-7573bff741/request.json` |

- **A choice for the user.** The finding is not recommended as a report. If the user wants to raise it with the maintainers as a question, the reproduction and the pull request's own sentence are in [the notes](../../verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/evidence-notes.md). An agent files nothing.
- **Checks nobody ran.** A transaction against a real Kafka or Pulsar broker, a failed commit on a real database, and a Kafka Streams instance that closes with the flag set. Each needs its own setup and a successor assessment, outside these five comparisons.
- **Scratch.** The allocation `73bbf4a59ca14315ae8e7b4ad18f0442` under `/srv/in-the-loop/proof-data/scratch/boot-u26-u30-transactions/` is reviewed and not released. It holds the scripts that wrote the plans, laid out the class paths for the compile check and audited the staged reviews. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 20 rows of the brief, and for the 13 rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. One added row matched the prediction of a problem and is investigated once. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, released archives, other JDKs or untested inputs, and none involves a broker, a database or a running container. Later repairs and every other change after the five landings stay outside these comparisons.
