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
