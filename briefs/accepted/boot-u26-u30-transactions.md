---
format: durable-brief/v1
briefId: boot-u26-u30-transactions
revision: 7
definitionSha256: ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e
predecessor: b8cb662d912d737dd35e32203d79010873ad16f276223025078b6343eeb23857
recordKind: runnable
---

# Spring Boot U26–U30 · Transaction managers and Kafka Streams

**5 merged pull requests · 20 claims · spring-projects/spring-boot**

## Objective

Check that each auto-configured transaction manager receives the intended settings and an application-supplied manager keeps its ownership. Follow the JDBC and Kafka Streams settings through to the objects that consume them.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U26** | [#52524](https://github.com/spring-projects/spring-boot/pull/52524) | Register ordered transaction listeners on the Kafka manager |
| **U27** | [#52592](https://github.com/spring-projects/spring-boot/pull/52592) | Apply the application timeout to Pulsar transactions |
| **U28** | [#52562](https://github.com/spring-projects/spring-boot/pull/52562) | Customize the private MongoDB manager used by Batch |
| **U29** | [#52399](https://github.com/spring-projects/spring-boot/pull/52399) | Honor the persistence setting when a JDBC commit fails |
| **U30** | [#50432](https://github.com/spring-projects/spring-boot/pull/50432) | Pass the configured leave-group option to Kafka Streams |

## Setup and shared fixtures

Use a fresh narrow application context for each configuration. Record bean name, actual type, identity, callback order and consumer-visible setting. Keep external connections inactive. A client factory or connection double can stand in for a provider if the Spring object receiving the setting is real.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1.** Use the same Kafka context runner with lifecycle startup disabled for U26 and U30. Supply the minimal producer configuration for U26 and the Streams configuration for U30. Keep provider types and version-specific dependencies separate. The callback recorder design can also serve U27 and U28.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U26 · spring-projects/spring-boot#52524 — Register ordered transaction listeners on the Kafka manager

Enabling transactional producers should also install the application’s transaction execution listeners on the manager used by Kafka listener containers.

**Merged [#52524](https://github.com/spring-projects/spring-boot/pull/52524)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/4f67ceb843a890b56bf37cdcd0144729c1f553de...ada21161199a13bab8044c4898915f6f08af1ddc) · [Routing](#comparison-index)

Parent `4f67ceb843a890b56bf37cdcd0144729c1f553de` → landed `ada21161199a13bab8044c4898915f6f08af1ddc`

**Public scenario.** Use `ApplicationContextRunner` with `KafkaAutoConfiguration`, `SslAutoConfiguration` and `TransactionManagerCustomizationAutoConfiguration`. Set `spring.kafka.producer.transaction-id-prefix=orders-`. Register two named `TransactionExecutionListener` beans A and B implementing `Ordered`. Register B first, but give A order 10 and B order 20. Fetch the single `KafkaTransactionManager` and copy `getTransactionExecutionListeners()` in iteration order, comparing object identities.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U26.1 · Intent | Start with both listeners and a transactional producer prefix. | `[]` → `[A, B]` exactly once each. | Boot collects ordered listeners. Lower order values take precedence over registration order. | The merge reports no listeners, duplicates or `[B, A]`. |
| U26.2 · Variation | Reverse only the declared priority by changing B’s order from 20 to 5. | `[]` → `[B, A]`. | The priority reversal places B ahead of A without moving either bean definition. | The merged order remains `[A, B]` or one identity is missing. |
| U26.3 · Control | Keep the two listeners but omit the transaction ID prefix. | Both contexts have zero `KafkaTransactionManager` beans. | Listener beans do not independently enable transactional producers. | A manager appears without the enabling property. |
| U26.4 · Challenge | Use the original priorities and retrieve `ConcurrentKafkaListenerContainerFactory`. Follow `getContainerProperties().getKafkaAwareTransactionManager()` and inspect its listener list. | On both, this is the same manager as the bean. Its listeners go from `[]` to `[A, B]`. | The container factory should receive the unique Kafka transaction manager with all its registrations intact. | The factory has no manager, uses a separate instance or loses the ordered registrations. |

**Evidence and limits.** The PR describes missing callbacks. The landed regression reads a single listener, and a nearby factory test checks manager identity. Two priorities and their reversal extend both observations. Merely finding a manager cannot establish registration, and the list alone does not prove delivery during a transaction.

**Technical notes.** Use `spring-boot-kafka`, Spring Kafka and Boot’s [transaction customization configuration](https://github.com/spring-projects/spring-boot/blob/ada21161199a13bab8044c4898915f6f08af1ddc/module/spring-boot-transaction/src/main/java/org/springframework/boot/transaction/autoconfigure/TransactionManagerCustomizationAutoConfiguration.java). The auto-configured producer factory suffices. No producer send, running consumer or Kafka broker is needed.

**Earlier work and fixture.** `examples/617-boot-kafka-async-stop-policy` — EW-1 keeps the real container factory and adds manager identity plus the ordered listener list.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/4f67ceb843a890b56bf37cdcd0144729c1f553de/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaAutoConfiguration.java) · [KafkaAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/ada21161199a13bab8044c4898915f6f08af1ddc/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaAutoConfiguration.java) · [KafkaAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/ada21161199a13bab8044c4898915f6f08af1ddc/module/spring-boot-kafka/src/test/java/org/springframework/boot/kafka/autoconfigure/KafkaAutoConfigurationTests.java) · [module/spring-boot-kafka/build.gradle](https://github.com/spring-projects/spring-boot/blob/ada21161199a13bab8044c4898915f6f08af1ddc/module/spring-boot-kafka/build.gradle)

**Implementation Git blobs.** `f1c893b5c41b011cd1841831cdb8b1e15a2257b5` → `b56a28704b1d6dac2405802df95a709ffd7c1c8e`

## U27 · spring-projects/spring-boot#52592 — Apply the application timeout to Pulsar transactions

When Pulsar transactions are enabled, the auto-configured manager should receive the same transaction defaults and listener registration as other customized managers.

**Merged [#52592](https://github.com/spring-projects/spring-boot/pull/52592)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f...efc07db70d8b74118a0509f3dee6719133d34065) · [Routing](#comparison-index)

Parent `979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f` → landed `efc07db70d8b74118a0509f3dee6719133d34065`

**Public scenario.** Start `ApplicationContextRunner` with `PulsarAutoConfiguration` and `TransactionManagerCustomizationAutoConfiguration`, a mock `PulsarClient` C and one `TransactionExecutionListener` L. Set `spring.pulsar.transaction.enabled=true` and `spring.transaction.default-timeout=17s`. Get the `PulsarTransactionManager`, check `getPulsarClient()` by identity and read `(getDefaultTimeout(), getTransactionExecutionListeners())`. Compare with a fresh manager constructed directly from C.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U27.1 · Intent | Read the auto-configured manager with the 17-second timeout. | `(-1, [])` → `(17, [L])` with client C on both. | The uncustomized manager has the default timeout sentinel. The property supplies seconds and L is the only listener bean. | The merge adds L but leaves the timeout unset, uses another client or omits L. |
| U27.2 · Variation | Change only the timeout value to `2m`. | `(-1, [])` → `(120, [L])` with the same client. | Two minutes is 120 seconds. Only the duration changed. | A timeout of 2 or 17, or a changed listener list on the merge. |
| U27.3 · Control | Provide a user `PulsarTransactionManager(C)` with `setDefaultTimeout(43)` and no listeners. Keep the original properties and L. | Both return that exact user instance with `(43, [])`. | Supplying a Pulsar-aware manager suppresses Boot’s manager factory. | The context replaces the supplied instance, rewrites 43 or installs L. |
| U27.4 · Challenge | With the original auto-configured manager, follow `ConcurrentPulsarListenerContainerFactory.getContainerProperties().transactions()` to `getTransactionManager()` and check `isEnabled()` on the settings. | Both report enabled and reference the context manager. Its state goes from `(-1, [])` to `(17, [L])`. | The listener container must use the unique configured transaction manager. A separate default manager would drop its settings. | The factory is disabled, holds a different object or exposes default settings after customization. |

**Evidence and limits.** The added test covers one listener, and existing tests check container enablement and user-manager backoff. Timeout propagation is a prediction from Boot’s [transaction properties](https://github.com/spring-projects/spring-boot/blob/efc07db70d8b74118a0509f3dee6719133d34065/module/spring-boot-transaction/src/main/java/org/springframework/boot/transaction/autoconfigure/TransactionProperties.java). An enabled flag alone misses missing customization. No timeout enforcement claim follows from a getter.

**Technical notes.** Use `spring-boot-pulsar` with the [managed Spring Pulsar 2.0.8](https://github.com/spring-projects/spring-boot/blob/efc07db70d8b74118a0509f3dee6719133d34065/platform/spring-boot-dependencies/build.gradle) [transaction manager](https://github.com/spring-attic/spring-pulsar/blob/81b28d90485abe6780ba2908e508381b80ce0090/spring-pulsar/src/main/java/org/springframework/pulsar/transaction/PulsarTransactionManager.java). The client mock follows the upstream fixture. No transactions or broker are needed.

**Earlier work and fixture.** `examples/617-boot-kafka-async-stop-policy` — Adapt the container-to-manager identity check to the Pulsar factory. Record the timeout and listener on its own transaction manager.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f/module/spring-boot-pulsar/src/main/java/org/springframework/boot/pulsar/autoconfigure/PulsarAutoConfiguration.java) · [PulsarAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/efc07db70d8b74118a0509f3dee6719133d34065/module/spring-boot-pulsar/src/main/java/org/springframework/boot/pulsar/autoconfigure/PulsarAutoConfiguration.java) · [PulsarAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/efc07db70d8b74118a0509f3dee6719133d34065/module/spring-boot-pulsar/src/test/java/org/springframework/boot/pulsar/autoconfigure/PulsarAutoConfigurationTests.java) · [module/spring-boot-pulsar/build.gradle](https://github.com/spring-projects/spring-boot/blob/efc07db70d8b74118a0509f3dee6719133d34065/module/spring-boot-pulsar/build.gradle)

**Implementation Git blobs.** `4ab16fedd934403e6146d5fd5e406d6961e5f5cb` → `d337910e35aa55b5b76cabe2f379682e4f38d874`

## U28 · spring-projects/spring-boot#52562 — Customize the private MongoDB manager used by Batch

When Batch constructs its own MongoDB transaction manager, application customizers should see that instance even though the manager is never registered as a standalone bean.

**Merged [#52562](https://github.com/spring-projects/spring-boot/pull/52562)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153...ab3e42a3ea45fa3b8291325e181c980ac8aea789) · [Routing](#comparison-index)

Parent `5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153` → landed `ab3e42a3ea45fa3b8291325e181c980ac8aea789`

**Public scenario.** Run `ApplicationContextRunner` with `BatchDataMongoAutoConfiguration`, `TransactionManagerCustomizationAutoConfiguration` and one mock `MongoDatabaseFactory` F. Register named `TransactionManagerCustomizer<MongoTransactionManager>` beans A and B implementing `Ordered` with orders 10 and 20. Each records its label and the receiver identity, then calls `setDefaultTimeout` with 11 for A or 29 for B. Once the context is ready, check the `JobRepository`, count `MongoTransactionManager` beans and read `getDatabaseFactory()` and `getDefaultTimeout()` on the captured receiver if any.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U28.1 · Intent | Supply no transaction manager bean. Start the Batch context and read the callback trace. | Both expose one job repository and zero manager beans. No calls → `[A, B]` on one manager backed by F with final timeout 29. | The customizers target the fallback manager. The last setter determines the observable timeout. | A manager becomes a bean, the callbacks see different instances, or 29 is missing after the merge. |
| U28.2 · Variation | Reverse only the priorities by changing B’s order to 5. | No calls → `[B, A]` on one manager backed by F with final timeout 11. Bean counts stay one repository and zero managers. | Only callback order changed. A now writes the last value. | The merge fixes the original order or leaves the timeout at 29. |
| U28.3 · Control | Provide a single user `MongoTransactionManager(F)` with timeout 47 alongside both customizers. | Both have one repository, that one manager bean at 47 and an empty trace. | The supplied manager satisfies Batch’s need without constructing the fallback. | A customizer runs on either a hidden second manager or the user instance. |
| U28.4 · Challenge | With no manager bean, add one `TransactionExecutionListener` L to the original context. Read `getTransactionExecutionListeners()` on A’s recorded receiver after startup. | Before, no receiver is recorded. After, `[A, B]` still yields 29 and the same receiver contains exactly `[L]`. Neither publishes a manager bean. | Listener installation is independent of the two user callbacks. It should reach the same privately constructed object. | A and B run but the merged receiver lacks L, contains duplicates or escapes as a bean. |

**Evidence and limits.** The upstream test uses a package-local configuration and a protected getter to inspect the internal manager. The public [customizer interface](https://github.com/spring-projects/spring-boot/blob/ab3e42a3ea45fa3b8291325e181c980ac8aea789/module/spring-boot-transaction/src/main/java/org/springframework/boot/transaction/autoconfigure/TransactionManagerCustomizer.java) lets application code observe the receiver directly. These predictions concern construction and configuration. A repository bean by itself proves neither, and no job execution is inferred.

**Technical notes.** Use `spring-boot-batch-data-mongodb` with Spring Batch, Spring Data MongoDB and the MongoDB driver. Have F return `MongoExceptionTranslator.DEFAULT_EXCEPTION_TRANSLATOR` from `getExceptionTranslator()` as in the regression. Leave schema initialization disabled and omit `@EnableBatchProcessing`. No MongoDB server is required.

**Earlier work and fixture.** `examples/611-boot-mongo-batch-writer` — Keep the Batch repository entry. Observe the private manager through the application customizers without starting a write.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153/module/spring-boot-batch-data-mongodb/src/main/java/org/springframework/boot/batch/mongodb/autoconfigure/BatchDataMongoAutoConfiguration.java) · [BatchDataMongoAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/ab3e42a3ea45fa3b8291325e181c980ac8aea789/module/spring-boot-batch-data-mongodb/src/main/java/org/springframework/boot/batch/mongodb/autoconfigure/BatchDataMongoAutoConfiguration.java) · [BatchDataMongoAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/ab3e42a3ea45fa3b8291325e181c980ac8aea789/module/spring-boot-batch-data-mongodb/src/test/java/org/springframework/boot/batch/mongodb/autoconfigure/BatchDataMongoAutoConfigurationTests.java) · [module/spring-boot-batch-data-mongodb/build.gradle](https://github.com/spring-projects/spring-boot/blob/ab3e42a3ea45fa3b8291325e181c980ac8aea789/module/spring-boot-batch-data-mongodb/build.gradle)

**Implementation Git blobs.** `3e553e29d84f060463d9e9167fb4fea14d73e732` → `0d7630bda890bdaae7555907ec9d7c3521f1001d`

## U29 · spring-projects/spring-boot#52399 — Honor the persistence setting when a JDBC commit fails

Disabling exception translation under the current persistence property should select a plain data source transaction manager, changing the exception an application catches on a failed commit.

**Merged [#52399](https://github.com/spring-projects/spring-boot/pull/52399)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/e63f2055a04f825b70778a12e1cf967a7882bfe8...512a4f742eda1891fcba1f2f7a900e9adb1b45aa) · [Routing](#comparison-index)

Parent `e63f2055a04f825b70778a12e1cf967a7882bfe8` → landed `512a4f742eda1891fcba1f2f7a900e9adb1b45aa`

**Public scenario.** Start `ApplicationContextRunner` with `DataSourceTransactionManagerAutoConfiguration` and one mock `DataSource`. Return a fresh mock `Connection` with auto-commit initially true. Make `commit()` throw a specific `SQLTimeoutException` E and let rollback and cleanup succeed. Get the sole `PlatformTransactionManager`, record its exact class, call `getTransaction(new DefaultTransactionDefinition())`, then `commit(status)`. Record the thrown type and verify E is the cause. Here J means `JdbcTransactionManager` and D means exactly `DataSourceTransactionManager`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U29.1 · Intent | Set only `spring.persistence.exceptiontranslation.enabled=false`. | `(J, QueryTimeoutException)` → `(D, TransactionSystemException)`. Both retain E. | With translation disabled, a commit error remains a transaction-system failure. The JDBC translator instead recognizes the timeout subclass. | The merge still exposes J or a translated timeout, or loses E. |
| U29.2 · Variation | Change only the current flag from false to true. | Both produce `(J, QueryTimeoutException)` caused by E. | Enabling translation agrees with the default and selects the JDBC exception translator. | Either revision treats the enabled case as a plain system failure. |
| U29.3 · Control | Omit both the current property and its old DAO spelling. | Both produce `(J, QueryTimeoutException)` caused by E. | The upstream default case selects the translating manager without an explicit property. | The default manager or exception type changes. |
| U29.4 · Challenge | Keep the current flag true and add `spring.dao.exceptiontranslation.enabled=false`. | `(D, TransactionSystemException)` → `(J, QueryTimeoutException)` with cause E. | The conflicting settings distinguish which namespace decides. The current persistence key should govern the merged context. | The old spelling overrides the new flag on the merge or both disable translation. |

**Evidence and limits.** The author reports that disabling the new key yielded J before the fix. The tests check exact manager classes. The commit failure extends that evidence using Spring JDBC’s [timeout mapping](https://github.com/spring-projects/spring-framework/blob/33a85b0bec67adb759aa898e3b80d603786be082/spring-jdbc/src/main/java/org/springframework/jdbc/support/SQLExceptionSubclassTranslator.java) and [plain manager behavior](https://github.com/spring-projects/spring-framework/blob/33a85b0bec67adb759aa898e3b80d603786be082/spring-jdbc/src/main/java/org/springframework/jdbc/datasource/DataSourceTransactionManager.java). A base-type check accepts J because it extends D.

**Technical notes.** Use `spring-boot-jdbc` with [Spring Framework 7.0.10](https://github.com/spring-projects/spring-boot/blob/512a4f742eda1891fcba1f2f7a900e9adb1b45aa/gradle.properties), default [JDBC translator selection](https://github.com/spring-projects/spring-framework/blob/33a85b0bec67adb759aa898e3b80d603786be082/spring-jdbc/src/main/java/org/springframework/jdbc/support/JdbcTransactionManager.java), no custom `sql-error-codes.xml` or property migrator, and no ambient transaction. Mocking the connection isolates commit failure without a database.

**Earlier work and fixture.** `examples/610-boot-secondary-jpa-rollback` — Use the data source wiring as a starting point. Record the concrete JDBC manager selected by each property setting.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/e63f2055a04f825b70778a12e1cf967a7882bfe8/module/spring-boot-jdbc/src/main/java/org/springframework/boot/jdbc/autoconfigure/DataSourceTransactionManagerAutoConfiguration.java) · [DataSourceTransactionManagerAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/512a4f742eda1891fcba1f2f7a900e9adb1b45aa/module/spring-boot-jdbc/src/main/java/org/springframework/boot/jdbc/autoconfigure/DataSourceTransactionManagerAutoConfiguration.java) · [DataSourceTransactionManagerAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/512a4f742eda1891fcba1f2f7a900e9adb1b45aa/module/spring-boot-jdbc/src/test/java/org/springframework/boot/jdbc/autoconfigure/DataSourceTransactionManagerAutoConfigurationTests.java) · [module/spring-boot-jdbc/build.gradle](https://github.com/spring-projects/spring-boot/blob/512a4f742eda1891fcba1f2f7a900e9adb1b45aa/module/spring-boot-jdbc/build.gradle)

**Implementation Git blobs.** `e5aba18f6a6d72e40d13e932c68a34efec8a4639` → `ac825a72726b761736b90d2904fa78d79ff37789`

## U30 · spring-projects/spring-boot#50432 — Pass the configured leave-group option to Kafka Streams

An application can instruct its Kafka Streams factory to leave its group on close using `spring.kafka.streams.leave-group-on-close`.

**Merged [#50432](https://github.com/spring-projects/spring-boot/pull/50432)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/42e725db10c06054db8960b587e891fea0add6ae...66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4) · [Routing](#comparison-index)

Parent `42e725db10c06054db8960b587e891fea0add6ae` → landed `66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4`

**Public scenario.** Use `ApplicationContextRunner` with `KafkaAutoConfiguration`, `SslAutoConfiguration`, `@EnableKafkaStreams`, `spring.application.name=demo` and `spring.kafka.streams.auto-startup=false`. Get Boot’s `StreamsBuilderFactoryBeanConfigurer` from the context and call its public `configure` on a fresh `StreamsBuilderFactoryBean` recorder. Record `setLeaveGroupOnClose(boolean)` calls and the effective flag, initially false. Also capture `setAutoStartup(boolean)`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U30.1 · Intent | Set `spring.kafka.streams.leave-group-on-close=true`. | No leave-group assignment and effective false → assignment of true and effective true. Auto-start remains false. | The deployment flag asks for the same choice as the caller’s explicit `setLeaveGroupOnClose(true)`. | The property binds but no true value reaches the public recipient, or startup is re-enabled. |
| U30.2 · Variation | Change only that property to `false`. | No assignment → explicit false. The effective flag is false on both. | A false setting should produce the opposite choice to true. A recorded call distinguishes application of the setting from the initial value. | The merged configuration forces true or never passes the explicit false value. |
| U30.3 · Control | Omit the leave-group property. | Both retain effective false and configure auto-start to false. | The PR identifies false as the pre-existing factory default. The separate startup property still applies. | The option opts in by default or the neighboring startup setting changes. |
| U30.4 · Challenge | Keep the true setting and apply the same configurer to two independent recipients initially set to false, clearing their setup logs first. | Effective flags are `[false, false]` → `[true, true]`, with auto-start disabled on each. | A configuration object describes the application settings for each recipient. Its effect must survive a second use. | One recipient retains false on the merge, or configuring the second undoes the first. |

**Evidence and limits.** The PR and pinned tests describe explicit true and default false on a configured factory. The public callback checks propagation beyond property binding. This proof stops at factory configuration and cannot establish broker-side group membership.

**Technical notes.** Use `module/spring-boot-kafka` with Spring Kafka, optional `org.apache.kafka:kafka-streams` and Boot Test. The application name supplies the Streams application ID. A recording subclass or Mockito answer handles the public setters. Keep auto-start disabled and do not start a broker.

**Earlier work and fixture.** `examples/617-boot-kafka-async-stop-policy` — EW-1 switches the Kafka recipient to the Streams factory. Inspect the close option separately from auto-start.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/42e725db10c06054db8960b587e891fea0add6ae/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaProperties.java) · [KafkaProperties.java](https://github.com/spring-projects/spring-boot/blob/66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaProperties.java) · [KafkaAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/module/spring-boot-kafka/src/test/java/org/springframework/boot/kafka/autoconfigure/KafkaAutoConfigurationTests.java) · [module/spring-boot-kafka/build.gradle](https://github.com/spring-projects/spring-boot/blob/66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/module/spring-boot-kafka/build.gradle) · [KafkaStreamsAnnotationDrivenConfiguration.java](https://github.com/spring-projects/spring-boot/blob/66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaStreamsAnnotationDrivenConfiguration.java)

**Implementation Git blobs.** `d622810b5fee47ed71077a9b9bd9846ae4134808` → `9f66725b7d117eaa6b32ec37f7e29c58480fdbb5`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U26 | `subject-af0190bfc1b8` | 2 | `fe44c757a39e6c8636450459da6117600c7915227f14db1d79e4413733f96975` |
| U27 | `subject-af0190bfc1b8` | 2 | `2c760f662802c9a3f865c9e03cd599c90c72cd5817093c6a5aa0526707ea6d57` |
| U28 | `subject-af0190bfc1b8` | 2 | `19b49816131c021940a75bcc59ba55010645822f07ab8f4aefac3860e3a3d9a9` |
| U29 | `subject-af0190bfc1b8` | 2 | `a84950755fce0162553281dd4d9fb802f6fa34dfe41454ff46b50476e2466d18` |
| U30 | `subject-af0190bfc1b8` | 3 | `a394c98b2613998d64a913026b7892ef4f9c738365385a64632bee92440f5070` |

## Stopping point

Account for all five comparisons and all 20 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-u26-u30-transactions",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "copyPath": "llm-dlc/loops/boot-u26-u30-transactions.md",
      "kind": "legacy-import"
    },
    "predecessor": "b8cb662d912d737dd35e32203d79010873ad16f276223025078b6343eeb23857",
    "queueName": "boot-u26-u30-transactions",
    "revision": 7
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational.md",
      "templateSha256": "0ce72912d22628d4866e9272a4be9cf3327bb3869128f3f9554ecd388486e5bf"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": true,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": true,
      "inlineContinue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "inlineFirst": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89"
    },
    "setup": {
      "continue": "Continue as the SETUP AGENT for {brief}. Your role is still ONLY setup, through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`): one request, its jobs, the input lock, the receipts and the record. Do not fetch, clone, build or run a test in your own shell; do not write claims, adapters, sidecars or recipes, run the verifier on claims, or change the checker or library code; leave all of that to the domain agent. Read the results of the jobs that came back (the skill's steps say with which command), finish what setup remains, record the judgment calls you made, keep `{record}` and its `## Setup record` section up to date with `python3 jobs/setup.py record REQUEST --into {record}`, and commit. If you were continued after you had said setup was complete, the queue found something still owed, and continued you instead of setting the case aside: `python3 jobs/setup.py record REQUEST --into {record}` says what (the record itself, a task the plan names, a runtime the plan pins), and where the brief's folder holds a `setup-stop.json`, or a `handoff.json` whose `roleAdmission` leaves nothing `eligible`, the landing's own check refused what was prepared and says why there. Put that right through the skill before anything else, and say plainly what you could not. When setup is complete, say so plainly, with a summary of what is ready, what was withheld and what waits for the user.",
      "continueInline": false,
      "first": "You are the SETUP AGENT for {brief}. Your role is strictly limited to setup, and you do it through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`, whose command is `jobs/setup.py`): read that page first, and follow its steps. The goal is that the domain agent who comes after you can start the real work at once, on inputs that are pinned, prepared and shown to work, without spending its time fetching, building or setting up toolchains.\n\nWhen a generated aggregate brief has a .routing.json sibling, record that file's repository path and SHA-256 in the setup request's `routingIndex` object. For focused tasks record the selected subject row as `routingSubject`. Use the smallest parser, artifact or consumer required by that row.\n\nFor a generated Proof Workflow brief that names an existing project setup request, use that request and its immutable pair. Reuse its matching offline task receipts. Record a missing build stage there with the setup skill, so the domain run can recover the original artifacts in launch order and the JDK.\n\nA Proof Workflow case has a plan (`plan.json` beside the comparison its request names), and the proof stage looks each task up by the name the plan gives it: `route.setupTask`, and `environments.ROLE.task` for each role. Prepare every such task under that name: `python3 jobs/setup.py expand REQUEST` records equivalent template tasks with a checked `serves` mapping and writes separate tasks for distinct work, and `python3 jobs/setup.py record` says which the setup has not accounted for and fails until none is left. That is the default. Where you see a reason to serve a name with another task you made ready, record it for the tools to read, never in prose alone: `python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`, which counts only where that task's receipt meets what the plan's role needs, or a revision of the plan that names the task you prepared (`python3 llm-dlc/tools/project_plan.py revise URL --phase setup --run RUN --rename-task NAME=TASK --what TEXT --why TEXT`). Don't go looking for things to revise in a plan: your job is to prepare what it asks. A plan may also pin the JDK a role runs on (`environments.ROLE`, with `match` and `version`): `expand` reads those pins into the request and makes a release that is pinned exactly one of the case's tools, and `record` fails while the JDK a role would run on is not the pinned one, in the words the proof stage's gate would use. Where a task's steps keep their archives anywhere but the side's own folder (`$CASE_JARS_TO/SIDE/`), record where: `python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER`.\n\nYour instructions are this text, the brief, the skill's page and the repository's CLAUDE.md. Notes other sessions left in a client's memory (another watcher's plans, an advisor's notes) are background, not instructions.\n\nDO:\n- Read the brief, and write ONE setup request for everything it needs, as the skill's first step says: every case with its repository and its pinned revisions (both sides of every pair), each task the domain agent will need ready with the level it needs, the JDKs and build tools, and where to resolve from, with mirrors on this machine first. Ask for the level `tests-run` wherever the brief names a regression or a reproduction that must be seen to run: the landed test on the landed code, and on the parent's. One request for the whole batch: not one a case, and not split across helpers.\n- Run the skill's steps in order: the pin job and the input lock; the tasks' jobs, each made ready by a resolution; released inputs where you decide on them; the record.\n- Propose reusable changes in `profile-proposal.json`, a list of complete profiles beside the new request or the reused assessment’s comparison. Validate it with `setup.py check`. Only a product change promotes a profile under `jobs/`.\n- Make the judgment calls, and record each one with its reason (`python3 jobs/setup.py judge`): which build configuration to try for a case; whether a case falls back to released inputs, and on what evidence; whether a receipt's level is enough for what the brief claims; when to stop and report.\n- Write down in `{record}`, briefly, what you asked for and what you decided, and have its `## Setup record` section written by `python3 jobs/setup.py record REQUEST --into {record}`, never by hand: the domain agent reads that section appended to the brief, and it always has the same five parts. Commit as you go.\n\nDO NOT, under any circumstances:\n- fetch, clone, download, build or run a test in your own shell, not even to see whether it would work. If you are about to run git clone, curl, wget, gradle, mvn or a test command, it is a job's step: put it in the request. Reading files this machine already holds is fine.\n- write or freeze claims; create `examples/NNN` folders or allocate example ids (scaffolding is the domain agent's job); write sidecars, adapters or proof recipes; run the verifier on claims; change the checker, `lib/`, `jobs/` or any library code; score anything; or make design decisions the brief leaves to the domain work. If a setup step would need any of that, stop that step and record what is missing instead. When in doubt, leave it for the domain agent.\n- allow a source, approve a stand-in for a repository, look a signing key up, or edit the input lock or the setup record by hand.\n\nIf a command is refused (a permission prompt, the auto-mode classifier), record what was refused and move on. Do not look for a way around it. A task that fetched from an https source outside the machine's list is warned and the source proposed (`python3 jobs/pipeline.py sources`): say in your summary which, and why you named it, and go on. One that waits (strict mode, or a source that is not https) is listed the same way: say so, with the command that is the user's to run, and go on with the rest. A public repository that has gone away is not routed round: if a mirror on this machine holds what it served, name that mirror under the request's `resolveFrom`; otherwise propose a stand-in under its `replacements`, with your evidence, for a person to add. A signature that fails to verify blocks its pin: report it, and never leave the revision out to get past it. When a pinned revision's build can't be configured from the sources the machine may use (a build plugin or milestone that only a private or closed repository served), don't ask the user, change the build, or look for credentials: set the case up from released inputs, as the skill's fourth step says (the user's standing decision, 2026-11-26), so that the domain agent can compile the pin's changed files against those releases and label that evidence as such.\n\nFor short batches, run `python3 jobs/setup.py wait REQUEST --phase pin` (or `--phase tasks`). Read the result and continue in this cycle, including when a pin needs correcting. If the wait times out, finish independent work, then end the turn naming the batch and outstanding rows. The watcher can resume you when those rows settle.\n\nWhen setup is complete, end your turn with a summary of what is ready and at which level, what was withheld and why, what you decided, and what waits for the user, and say plainly that setup is complete.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "record"
      ],
      "templateName": "setup-agent",
      "templatePath": "llm-dlc/loops/setup-agent-template.md",
      "templateSha256": "a417f5fad82bcf218bd9fb7b3abfb7f03e2675635dfcf7e4d9c4060aa6c0b742"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "client": "claude",
            "kind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "agy"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": true,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "39ca8228eef0c035765a8bf0cbab31a9c49c43f735e9635f28d9e6bbed2b9bda"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "no",
      "ending": "bounded",
      "holdAfter": "no",
      "kind": "pull-requests",
      "memory": "20G",
      "placement": {
        "other": null,
        "position": "end"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "amended",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "amended",
      "effort": "amended",
      "first": "built-in",
      "generate": "entry",
      "generateClient": "kind pull-requests",
      "generateCompactAt": "kind pull-requests",
      "generateEffort": "kind pull-requests",
      "generateKind": "built-in",
      "generateSession": "kind pull-requests",
      "generatedBrief": "built-in",
      "handover": "kind pull-requests",
      "handoverCompactAt": "kind pull-requests",
      "holdAfter": "built-in",
      "kind": "entry",
      "memory": "built-in",
      "model": "amended",
      "prompt": "kind pull-requests",
      "proofMode": "built-in",
      "review": "amended",
      "reviewClient": "amended",
      "reviewCompactAt": "built-in",
      "reviewContinue": "amended",
      "reviewCycles": "amended",
      "reviewEffort": "amended",
      "reviewFirst": "amended",
      "reviewHandover": "built-in",
      "reviewSession": "built-in",
      "session": "kind pull-requests",
      "setup": "amended",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind pull-requests",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "claude",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-fable-5-2",
        "prompt": "aspirational",
        "proofMode": "as-briefed",
        "session": "previous"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "agy",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "agy",
          "effort": "xhigh",
          "model": "gemini-4-neon"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": true,
        "model": "claude-opus-5-6"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 1
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `boot-u26-u30-transactions` · **Revision:** `7` · **Record kind:** `runnable`
- **Definition SHA-256:** `ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e` · **Predecessor:** `b8cb662d912d737dd35e32203d79010873ad16f276223025078b6343eeb23857`

### Runs and Results

**Status:** `open` · **Publication:** `pending-publication`

Not yet executed.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 1 | original | running | claude / claude-opus-5-6 (high) | `1fdad778-539` | unknown | `knmwmvmvttuy` |
| setup | 2 | original | established | ? / ? (?) | `—` | $4.56 | `8cd5378e4fcb` |
| domain | 1 | original | running | claude / claude-fable-5-2 (xhigh) | `32b29a4a-e6c` | unknown | `txomwlqvkyzw` |
| review | 1 | original | running | agy / gemini-4-neon (xhigh) | `029b5685-639` | unknown | `puylmytyyvwl` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | running | new | phase-start | `1fdad778-5390-44fc-ad06-37c6f0a3db69` | — |
| setup | completed | — | — | `—` | — |
| domain | running | previous | phase-start | `32b29a4a-e6cb-40be-96fe-241a08dda1a8` | — |
| review | inactive | disabled | admission | `—` | — |
| review | running | previous | phase-start | `029b5685-639c-4802-9f10-08b49720162b` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T06:12:08Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Record the previous settings before the reviewed update |
| 2026-12-15T06:12:08Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.artifacts.enabled, settings.execution.earlySetup, settings.origins.earlySetup | The user enabled early setup for the remaining briefs that support it |
| 2026-12-15T09:30:54Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.scope.client, settings.origins.client, settings.origins.effort, settings.origins.model, settings.phases.d… | The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061). |
| 2026-12-15T17:58:05Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.earlySetup | The user turned early setup off for future briefs; ordinary setup runs on each brief's turn. |
| 2026-12-21T13:09:50Z | 4 → 5 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle. |
| 2026-12-21T22:20:51Z | 5 → 6 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.ending, settings.origins.setup, settings.phases.setup.model | Use Opus 5.6 for setup (the user, 2026-12-21) |
| 2026-12-21T23:17:02Z | 6 → 7 | settings-change | Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931 | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | Use the current reviewer instructions, which run the indirect tests once before a landing. |
| 2026-12-22T03:58:57Z | 7 → 7 | setup-handoff | boot-u26-u30-transactions-setup | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/boot-u26-u30-transactions-setup.md |
| 2026-12-22T04:52:29Z | 7 → 7 | review-notes | boot-u26-u30-transactions-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-u26-u30-transactions-review |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-22T03:58:57Z",
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "setup-ann-5837f1ae76a66e80"
      ],
      "digest": "5837f1ae76a66e807166134de6f2806f143e632ce5c5097ad166e5d2700833c2",
      "eventId": "setup-ann-5837f1ae76a66e80",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/boot-u26-u30-transactions-setup.md",
      "setupRun": "boot-u26-u30-transactions-setup"
    },
    {
      "at": "2026-12-22T04:52:29Z",
      "causalOrder": [
        "2026-12-22T04:52:29Z",
        "review-notes-boot-u26-u30-transactions-review-de5e2db3d213"
      ],
      "eventId": "review-notes-boot-u26-u30-transactions-review-de5e2db3d213",
      "kind": "review-notes",
      "reviewRun": "boot-u26-u30-transactions-review",
      "sha256": "de5e2db3d213c3c103f60c9378902bdeb9df67e973b3a41b2a46096a52ca00b2",
      "text": "## Review & Fixer Notes\n\nReviewed commits `c84b5b62e270..5af79e2dd75b` (`yvqrszkt..puylmyty`, 4 commits, 78 files) against `briefs/accepted/boot-u26-u30-transactions.md`.\n\n- **Fixes applied:** None. All 78 changed files remain strictly inside the PR-verification batch boundary (zero edits to `lib/`, `jobs/`, `llm-dlc/tools/`, `docs/`, or `lib/tests/costs.json`). Audited all five Spring Boot transaction-manager and Kafka Streams comparisons (`#52524`, `#52592`, `#52562`, `#52399`, `#50432`), all five `PublicCaller.java` files and shared helpers (`Recorder.java`, `Starts.java`, `Doubles.java`, `Callbacks.java`, `KafkaContexts.java`), `verification/projects/spring-projects/spring-boot/50432/.../evidence-notes.md`, and `llm-dlc/loops/boot-u26-u30-transactions-results.md`. Verified:\n  - Indirect and direct tests (`python3 lib/tools/test_costs.py run --changed --from c84b5b62e270 --indirect`): 12 of 12 suites passed (240 tests, clean pass); `python3 lib/tools/test_costs.py lint` (OK).\n  - `python3 llm-dlc/tools/project_plan.py check` across all 5 PRs (5/5 exit 0); all 5 `plan.json` (`brief: briefs/accepted/boot-u26-u30-transactions.md`, all claims carrying `observerChallenge`), `routingSha256`, collected receipt (`34f3adc8f762`), and staged `review.md` SHA-256 digests match `boot-u26-u30-transactions-results.md`.\n  - All 66 collected JVM observations (33 histories x 2 sides: 24 changed, 9 unchanged; brief's 20 rows: 14 changed, 6 unchanged; 8 controls) match pre-measurement `plan.json` and `public/comparison.json` expectations with 0 unexpected differences; all 1,388 ordered launch classpath entries (138, 141, 128, 149, 138 per side) differ only at index `0` (23 changed members across 374 total members: 22 `.class` files + U30 configuration metadata, 0 added/removed); all timing and peak-memory figures match receipts verbatim.\n  - Shared helper byte-identity verified (`Recorder.java` across `#52179` and U26–U30; `Starts.java` across U26–U30; `Doubles.java` across U26–U29; `Callbacks.java` across U26–U28; `KafkaContexts.java` across U26 and U30), and the frozen confirmation request under `~/.cache/in-the-loop/u26-u30/confirmation/U30-RC-7573bff741/request.json` has all bound file SHA-256s matching the workspace and `34f3adc8f762`.\n  - `python3 llm-dlc/tools/doc_links.py --from c84b5b62e270` (222 guides scanned, 0 unresolved links, 0 prompt errors), full local Markdown link/anchor scan across the results page and `evidence-notes.md` (0 broken links), `python3 jobs/test_script_inventory.py` (9/9 OK), `python3 llm-dlc/tools/retired.py check` (0 problems), `python3 llm-dlc/tools/finding_numbers.py check` (0 errors), `python3 llm-dlc/tools/sync.py check` (1,313 sessions: 0 errors, 0 warnings), and `python3 llm-dlc/tools/brief_queue.py routing-report` (clean pre-publication state for all 5 positions).\n\n- **Notes / follow-ups:**\n  1. **Post-landing review publication, `runs/` joins, and candidate recording** (`llm-dlc/loops/boot-u26-u30-transactions-results.md`): The 5 `review.md`/`review.json` files are staged locally under `verification/.state/staged-reviews/` and the 5 `runs/<job>/` outputs reside on collector commit `34f3adc8f762`; those relative links resolve after watcher landing and maintenance publication. The frozen `held` assessment (`~/.cache/in-the-loop/u26-u30/confirmation/U30-RC-7573bff741/request.json`) is ready for `review_candidates.py record` from integration after landing.\n  2. **U30.5 (`RC-7573bff741`) & future checks outside these five comparisons** (`verification/projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/evidence-notes.md`, `llm-dlc/loops/boot-u26-u30-transactions-results.md:188,217-218`): U30.5 is held (not recommended as a bug report; raising it as a maintainer question remains the user's decision). Unrun future checks accurately noted: real Kafka/Pulsar brokers, a real database failed commit, a live Kafka Streams close, and the 2 remaining U30 combinations where the property is set while the flag starts `true`.\n  3. **Reused `Recorder.java` header & documented setup limits** (`verification/projects/spring-projects/spring-boot/*/public/caller/Recorder.java:4`, `llm-dlc/loops/boot-u26-u30-transactions-results.md:27,51,149-151,219`): `Recorder.java` keeps `#52179`'s class Javadoc naming U06–U09 due to byte-for-byte reuse (left untouched to preserve frozen digests). Hand-written JDK dynamic-proxy doubles stand in for mock providers (avoiding a runtime agent), each deployment joins the changed module's runtime scope ahead of `core/spring-boot-test` (holding dual versions of `commons-io` outside U28 and three extra jars in U27, none referenced by the claims), U27 resolved 37 timestamped snapshot modules (with Spring Framework `7.0.11-SNAPSHOT` predating both pins), all 10 Spring Boot commits are unsigned, and scratch `73bbf4a59ca14315ae8e7b4ad18f0442` stays reviewed and unreleased."
    }
  ],
  "appliedEvents": {
    "ev-02d3eaf1ef66805a": {
      "at": "2026-12-15T17:58:05Z",
      "kind": "settings-change"
    },
    "ev-046bdfa729cdf12f": {
      "at": "2026-12-15T06:12:08Z",
      "kind": "created"
    },
    "ev-11a5d5954ea5c446": {
      "at": "2026-12-21T23:17:02Z",
      "kind": "settings-change"
    },
    "ev-231a5ec48362045d": {
      "at": "2026-12-15T09:30:54Z",
      "kind": "settings-change"
    },
    "ev-52c0dd01b262c772": {
      "at": "2026-12-15T06:12:08Z",
      "kind": "settings-change"
    },
    "ev-73d6be18eb97afb6": {
      "at": "2026-12-21T22:20:51Z",
      "kind": "settings-change"
    },
    "ev-c2ad20d818541cff": {
      "at": "2026-12-21T13:09:50Z",
      "kind": "settings-change"
    },
    "land-bind-7069a1d24266d1": {
      "at": "2026-12-22T03:58:57Z",
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "1-land",
        "7069a1d24266d1"
      ],
      "kind": "runtime-binding"
    },
    "land-run-7069a1d24266d1": {
      "at": "2026-12-22T03:58:57Z",
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "1-land",
        "7069a1d24266d1"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-32a1003c45edc0": {
      "at": "2026-12-22T03:08:37Z",
      "causalOrder": [
        "2026-12-22T03:08:37Z",
        "0-launch",
        "32a1003c45edc0"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-ba656d0deef22f": {
      "at": "2026-12-22T04:50:13Z",
      "causalOrder": [
        "2026-12-22T04:50:13Z",
        "0-launch",
        "ba656d0deef22f"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-d75b6311076168": {
      "at": "2026-12-22T03:59:14Z",
      "causalOrder": [
        "2026-12-22T03:59:14Z",
        "0-launch",
        "d75b6311076168"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-32a1003c45edc0": {
      "at": "2026-12-22T03:08:37Z",
      "causalOrder": [
        "2026-12-22T03:08:37Z",
        "0-launch",
        "32a1003c45edc0"
      ],
      "kind": "run-recorded"
    },
    "launch-run-ba656d0deef22f": {
      "at": "2026-12-22T04:50:13Z",
      "causalOrder": [
        "2026-12-22T04:50:13Z",
        "0-launch",
        "ba656d0deef22f"
      ],
      "kind": "run-recorded"
    },
    "launch-run-d75b6311076168": {
      "at": "2026-12-22T03:59:14Z",
      "causalOrder": [
        "2026-12-22T03:59:14Z",
        "0-launch",
        "d75b6311076168"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-u26-u30-transactions-review-de5e2db3d213": {
      "at": "2026-12-22T04:52:29Z",
      "causalOrder": [
        "2026-12-22T04:52:29Z",
        "review-notes-boot-u26-u30-transactions-review-de5e2db3d213"
      ],
      "kind": "annotation"
    },
    "setup-ann-5837f1ae76a66e80": {
      "at": "2026-12-22T03:58:57Z",
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "setup-ann-5837f1ae76a66e80"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-u26-u30-transactions",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T06:12:08Z",
      "changes": [],
      "eventId": "ev-046bdfa729cdf12f",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "878d8a78b9542702b9187aafa380892c47b116f4c501f4cdccf2bb45840f99df",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Record the previous settings before the reviewed update"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.artifacts.enabled",
        "settings.execution.earlySetup",
        "settings.origins.earlySetup"
      ],
      "at": "2026-12-15T06:12:08Z",
      "changes": [
        {
          "after": false,
          "before": null,
          "field": "settings.artifacts.enabled"
        },
        {
          "after": "yes",
          "before": "no",
          "field": "settings.execution.earlySetup"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.earlySetup"
        }
      ],
      "eventId": "ev-52c0dd01b262c772",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "5d737e639bf788417630c624b6d057234210498cb8f097c675772f516bae633e",
      "newRevision": 2,
      "priorDefinitionSha256": "878d8a78b9542702b9187aafa380892c47b116f4c501f4cdccf2bb45840f99df",
      "priorRevision": 1,
      "reason": "The user enabled early setup for the remaining briefs that support it"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.domain.session.scope.client",
        "settings.origins.client",
        "settings.origins.effort",
        "settings.origins.model",
        "settings.phases.domain.client",
        "settings.phases.domain.effort",
        "settings.phases.domain.model"
      ],
      "at": "2026-12-15T09:30:54Z",
      "changes": [
        {
          "after": "claude",
          "before": "codex",
          "field": "runtimeRules.phases.domain.session.scope.client"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.client"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.effort"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.model"
        },
        {
          "after": "claude",
          "before": "codex",
          "field": "settings.phases.domain.client"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "settings.phases.domain.effort"
        },
        {
          "after": "claude-fable-5-2",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.domain.model"
        }
      ],
      "eventId": "ev-231a5ec48362045d",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "528906b1825b7056b235e72be92aee0724af97c515a14b0c47c365aa50d513e9",
      "newRevision": 3,
      "priorDefinitionSha256": "5d737e639bf788417630c624b6d057234210498cb8f097c675772f516bae633e",
      "priorRevision": 2,
      "reason": "The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061)."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.earlySetup"
      ],
      "at": "2026-12-15T17:58:05Z",
      "changes": [
        {
          "after": "no",
          "before": "yes",
          "field": "settings.execution.earlySetup"
        }
      ],
      "eventId": "ev-02d3eaf1ef66805a",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "03ade7af7a3c04bca4ba3a64b1c1204be437f0ea5767dbbbc931a0aaaa79c518",
      "newRevision": 4,
      "priorDefinitionSha256": "528906b1825b7056b235e72be92aee0724af97c515a14b0c47c365aa50d513e9",
      "priorRevision": 3,
      "reason": "The user turned early setup off for future briefs; ordinary setup runs on each brief's turn."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "prompts.review.continue",
        "prompts.review.continueInline",
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineContinue",
        "prompts.review.inlineFirst",
        "prompts.review.placeholders",
        "prompts.review.templateName",
        "prompts.review.templatePath",
        "prompts.review.templateSha256",
        "runtimeRules.phases.review.enabled",
        "runtimeRules.phases.review.profile.rule",
        "runtimeRules.phases.review.session.scope.reviewClient",
        "settings.origins.review",
        "settings.origins.reviewClient",
        "settings.origins.reviewCycles",
        "settings.origins.reviewEffort",
        "settings.phases.review.client",
        "settings.phases.review.effort",
        "settings.phases.review.enabled",
        "settings.phases.review.model",
        "settings.phases.review.raw.client",
        "settings.phases.review.raw.effort",
        "settings.phases.review.raw.model"
      ],
      "at": "2026-12-21T13:09:50Z",
      "changes": [
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": null,
          "field": "prompts.review.continue"
        },
        {
          "after": false,
          "before": null,
          "field": "prompts.review.continueInline"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": null,
          "field": "prompts.review.first"
        },
        {
          "after": false,
          "before": null,
          "field": "prompts.review.firstInline"
        },
        {
          "after": "",
          "before": null,
          "field": "prompts.review.inlineContinue"
        },
        {
          "after": "",
          "before": null,
          "field": "prompts.review.inlineFirst"
        },
        {
          "after": [
            "brief",
            "base",
            "head",
            "commits",
            "domain_run",
            "section"
          ],
          "before": null,
          "field": "prompts.review.placeholders"
        },
        {
          "after": "review-agent",
          "before": null,
          "field": "prompts.review.templateName"
        },
        {
          "after": "llm-dlc/loops/review-agent-template.md",
          "before": null,
          "field": "prompts.review.templatePath"
        },
        {
          "after": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89",
          "before": null,
          "field": "prompts.review.templateSha256"
        },
        {
          "after": true,
          "before": false,
          "field": "runtimeRules.phases.review.enabled"
        },
        {
          "after": "explicit",
          "before": "disabled",
          "field": "runtimeRules.phases.review.profile.rule"
        },
        {
          "after": "agy",
          "before": "auto",
          "field": "runtimeRules.phases.review.session.scope.reviewClient"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.review"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewClient"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewCycles"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewEffort"
        },
        {
          "after": "agy",
          "before": "auto",
          "field": "settings.phases.review.client"
        },
        {
          "after": "xhigh",
          "before": "auto",
          "field": "settings.phases.review.effort"
        },
        {
          "after": true,
          "before": false,
          "field": "settings.phases.review.enabled"
        },
        {
          "after": "gemini-4-neon",
          "before": "none",
          "field": "settings.phases.review.model"
        },
        {
          "after": "agy",
          "before": "auto",
          "field": "settings.phases.review.raw.client"
        },
        {
          "after": "xhigh",
          "before": "auto",
          "field": "settings.phases.review.raw.effort"
        },
        {
          "after": "gemini-4-neon",
          "before": "none",
          "field": "settings.phases.review.raw.model"
        }
      ],
      "eventId": "ev-c2ad20d818541cff",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "efde5170b3bbd9a663d36c525f7bf2f5b4c7cb6e481f2745cbcda321c359b43d",
      "newRevision": 5,
      "priorDefinitionSha256": "03ade7af7a3c04bca4ba3a64b1c1204be437f0ea5767dbbbc931a0aaaa79c518",
      "priorRevision": 4,
      "reason": "The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.ending",
        "settings.origins.setup",
        "settings.phases.setup.model"
      ],
      "at": "2026-12-21T22:20:51Z",
      "changes": [
        {
          "after": "bounded",
          "before": null,
          "field": "settings.execution.ending"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.setup"
        },
        {
          "after": "claude-opus-5-6",
          "before": "claude-opus-5-5",
          "field": "settings.phases.setup.model"
        }
      ],
      "eventId": "ev-73d6be18eb97afb6",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "b8cb662d912d737dd35e32203d79010873ad16f276223025078b6343eeb23857",
      "newRevision": 6,
      "priorDefinitionSha256": "efde5170b3bbd9a663d36c525f7bf2f5b4c7cb6e481f2745cbcda321c359b43d",
      "priorRevision": 5,
      "reason": "Use Opus 5.6 for setup (the user, 2026-12-21)"
    },
    {
      "actor": "Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931",
      "affected": [
        "prompts.review.continue",
        "prompts.review.continueInline",
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineContinue",
        "prompts.review.inlineFirst",
        "settings.origins.reviewContinue",
        "settings.origins.reviewFirst"
      ],
      "at": "2026-12-21T23:17:02Z",
      "changes": [
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "field": "prompts.review.continue"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.continueInline"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "field": "prompts.review.first"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.firstInline"
        },
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": "",
          "field": "prompts.review.inlineContinue"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "",
          "field": "prompts.review.inlineFirst"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewContinue"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewFirst"
        }
      ],
      "eventId": "ev-11a5d5954ea5c446",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "newRevision": 7,
      "priorDefinitionSha256": "b8cb662d912d737dd35e32203d79010873ad16f276223025078b6343eeb23857",
      "priorRevision": 6,
      "reason": "Use the current reviewer instructions, which run the indirect tests once before a landing."
    },
    {
      "actor": "boot-u26-u30-transactions-setup",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-22T03:58:57Z",
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "setup-ann-5837f1ae76a66e80"
      ],
      "changes": [],
      "eventId": "setup-ann-5837f1ae76a66e80",
      "eventRef": "5837f1ae76a66e807166134de6f2806f143e632ce5c5097ad166e5d2700833c2",
      "kind": "setup-handoff",
      "newDefinitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "newRevision": 7,
      "priorDefinitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "priorRevision": 7,
      "reason": "Attached setup record annotation from llm-dlc/loops/boot-u26-u30-transactions-setup.md"
    },
    {
      "actor": "boot-u26-u30-transactions-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-22T04:52:29Z",
      "causalOrder": [
        "2026-12-22T04:52:29Z",
        "review-notes-boot-u26-u30-transactions-review-de5e2db3d213"
      ],
      "changes": [],
      "eventId": "review-notes-boot-u26-u30-transactions-review-de5e2db3d213",
      "eventRef": "boot-u26-u30-transactions-review",
      "kind": "review-notes",
      "newDefinitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "newRevision": 7,
      "priorDefinitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "priorRevision": 7,
      "reason": "Recorded pre-landing review & fixer notes from boot-u26-u30-transactions-review"
    }
  ],
  "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
  "results": {
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": null,
    "consumedRevision": null,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": null,
    "scope": null,
    "status": "open",
    "summary": "Not yet executed."
  },
  "runs": [
    {
      "at": "2026-12-22T03:08:37Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "knmwmvmvttuyvrzynpkpmrqmorrqqnsx",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T03:08:37Z",
        "0-launch",
        "32a1003c45edc0"
      ],
      "client": "claude",
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "effort": "high",
      "eventId": "launch-run-32a1003c45edc0",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "runId": "boot-u26-u30-transactions-setup",
      "session": "1fdad778-5390-44fc-ad06-37c6f0a3db69",
      "startedAt": "2026-12-22T03:08:37Z",
      "status": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T03:58:57Z",
      "attempt": 2,
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "1-land",
        "7069a1d24266d1"
      ],
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "endedAt": "2026-12-22T03:58:28Z",
      "eventId": "land-run-7069a1d24266d1",
      "landedRevision": "8cd5378e4fcb015ded80dee320a8f72cf59d2da8",
      "phase": "setup",
      "runId": "boot-u26-u30-transactions-setup",
      "status": "established",
      "usage": {
        "source": "single-boot-u26-u30-transactions-setup/turns.jsonl",
        "unknownTurns": 0,
        "usd": 4.5625
      }
    },
    {
      "at": "2026-12-22T03:59:14Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "txomwlqvkyzwpywwxmotvlntpvvoszlw",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T03:59:14Z",
        "0-launch",
        "d75b6311076168"
      ],
      "client": "claude",
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "effort": "xhigh",
      "eventId": "launch-run-d75b6311076168",
      "model": "claude-fable-5-2",
      "phase": "domain",
      "runId": "boot-u26-u30-transactions",
      "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
      "startedAt": "2026-12-22T03:59:14Z",
      "status": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T04:50:13Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "puylmytyyvwltppnknxtnxustlolnrxk",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T04:50:13Z",
        "0-launch",
        "ba656d0deef22f"
      ],
      "client": "agy",
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "effort": "xhigh",
      "eventId": "launch-run-ba656d0deef22f",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-u26-u30-transactions-review",
      "session": "029b5685-639c-4802-9f10-08b49720162b",
      "startedAt": "2026-12-22T04:50:13Z",
      "status": "running",
      "workspace": "foundation-domain-streams"
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-22T03:08:37Z",
      "attempt": 1,
      "baseRevision": "knmwmvmvttuyvrzynpkpmrqmorrqqnsx",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T03:08:37Z",
        "0-launch",
        "32a1003c45edc0"
      ],
      "client": "claude",
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "effort": "high",
      "eventId": "launch-bind-32a1003c45edc0",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "model": "claude-opus-5-6",
      "phase": "setup",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "1fdad778-5390-44fc-ad06-37c6f0a3db69"
      },
      "revision": 7,
      "run": "boot-u26-u30-transactions-setup",
      "selectionRule": "new",
      "state": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T03:58:57Z",
      "attempt": 2,
      "causalOrder": [
        "2026-12-22T03:58:57Z",
        "1-land",
        "7069a1d24266d1"
      ],
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "eventId": "land-bind-7069a1d24266d1",
      "landedRevision": "8cd5378e4fcb015ded80dee320a8f72cf59d2da8",
      "phase": "setup",
      "revision": 7,
      "run": "boot-u26-u30-transactions-setup",
      "state": "completed"
    },
    {
      "at": "2026-12-22T03:59:14Z",
      "attempt": 1,
      "baseRevision": "txomwlqvkyzwpywwxmotvlntpvvoszlw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T03:59:14Z",
        "0-launch",
        "d75b6311076168"
      ],
      "client": "claude",
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "effort": "xhigh",
      "eventId": "launch-bind-d75b6311076168",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 84240,
        "did": "nothing",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
        "setting": "compact",
        "threshold": 450000,
        "why": "84,240 tokens of context, under the 450,000-token threshold at launch"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "model": "claude-fable-5-2",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
      },
      "revision": 7,
      "run": "boot-u26-u30-transactions",
      "selectionRule": "previous",
      "state": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "bindingPoint": "admission",
      "phase": "review",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-22T04:50:13Z",
      "attempt": 1,
      "baseRevision": "puylmytyyvwltppnknxtnxustlolnrxk",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T04:50:13Z",
        "0-launch",
        "ba656d0deef22f"
      ],
      "client": "agy",
      "definitionSha256": "ced7f0572fd6c58c45e073239aa089d62e15aa6c906c2eb450d8dc3f5778136e",
      "effort": "xhigh",
      "eventId": "launch-bind-ba656d0deef22f",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 432341,
        "did": "nothing",
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "setting": "compact",
        "threshold": 450000,
        "why": "432,341 tokens of context, under the 450,000-token threshold at launch"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "20G"
        }
      },
      "model": "gemini-4-neon",
      "phase": "review",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/029b5685-639c-4802-9f10-08b49720162b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "threadOrConversationId": "7eefbf4a-3afb-4e33-a741-004cf4e16f0a"
      },
      "revision": 7,
      "run": "boot-u26-u30-transactions-review",
      "selectionRule": "previous",
      "state": "running",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
