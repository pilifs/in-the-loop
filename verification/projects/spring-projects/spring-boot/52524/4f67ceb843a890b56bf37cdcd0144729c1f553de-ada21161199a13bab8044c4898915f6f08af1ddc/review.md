# Proof Workflow review

Spring Boot #52524 · Register ordered transaction listeners on the Kafka manager

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U26.1 to U26.4 are the brief’s. Rows U26.5 to U26.7 were added by this run and registered with them, before any measurement. The observations are of the context Boot builds from the two pinned module/spring-boot-kafka archives (4.0.10-SNAPSHOT) with Spring for Apache Kafka 4.0.8, Kafka clients 4.1.2, Spring Framework 7.0.10 and Temurin 25.0.5+8. No broker, producer send or running listener container takes part. U26.1 to U26.6 read registrations and settings. U26.7 runs one transaction through the configured manager on a producer double of the application’s: it shows the callbacks arriving in order around the producer’s calls, and nothing about a broker’s transaction. A transaction that fails or rolls back and the `@Transactional` interceptor are outside the rows. The class path is the changed module’s runtime scope followed by that of core/spring-boot-test, which brings the context runner, as setup recorded them (its J2 and J5). It holds commons-io twice (2.16.1 before 2.20.0), and no class these rows name is in it.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `4f67ceb843a8`.** The original JVM observation was `{"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[]"}`.

**Landed revision `ada21161199a`.** The original JVM observation was `{"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[A, B]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/4f67ceb843a890b56bf37cdcd0144729c1f553de...ada21161199a13bab8044c4898915f6f08af1ddc) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52524) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U26.1

`[]` → `[A, B]` exactly once each.

Start with both listeners and a transactional producer prefix.

Boot collects ordered listeners. Lower order values take precedence over registration order.

Falsifier — The merge reports no listeners, duplicates or `[B, A]`.

Alternative implementation — The merge reports no listeners, duplicates or `[B, A]`.

Distinguishing public observation — Start with both listeners and a transactional producer prefix. `[]` → `[A, B]` exactly once each.

Independent control — U26.3 — Listener beans do not independently enable transactional producers.

Independent control — U26.3

- **parent** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[A, B]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

### Variation · U26.2

`[]` → `[B, A]`.

Reverse only the declared priority by changing B’s order from 20 to 5.

The priority reversal places B ahead of A without moving either bean definition.

Falsifier — The merged order remains `[A, B]` or one identity is missing.

Alternative implementation — The merged order remains `[A, B]` or one identity is missing.

Distinguishing public observation — Reverse only the declared priority by changing B’s order from 20 to 5. `[]` → `[B, A]`.

Independent control — U26.3 — Listener beans do not independently enable transactional producers.

Independent control — U26.3

- **parent** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[B, A]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

### Control · U26.3

Both contexts have zero `KafkaTransactionManager` beans.

Keep the two listeners but omit the transaction ID prefix.

Listener beans do not independently enable transactional producers.

Falsifier — A manager appears without the enabling property.

Alternative implementation — A manager appears without the enabling property.

Distinguishing public observation — Keep the two listeners but omit the transaction ID prefix. Both contexts have zero `KafkaTransactionManager` beans.

Independent control — Listener beans do not independently enable transactional producers.

Independent control — U26.3

- **parent** · finite original JVM · matched. {"return": "listener beans=2 / KafkaTransactionManager beans=0 [] / TransactionManager beans of any kind=0 / container factory manager=none"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "listener beans=2 / KafkaTransactionManager beans=0 [] / TransactionManager beans of any kind=0 / container factory manager=none"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

### Challenge · U26.4

On both, this is the same manager as the bean. Its listeners go from `[]` to `[A, B]`.

Use the original priorities and retrieve `ConcurrentKafkaListenerContainerFactory`. Follow `getContainerProperties().getKafkaAwareTransactionManager()` and inspect its listener list.

The container factory should receive the unique Kafka transaction manager with all its registrations intact.

Falsifier — The factory has no manager, uses a separate instance or loses the ordered registrations.

Alternative implementation — The container factory could hold no manager, or a second manager made without the registrations. The bean would then show the listeners while the containers that begin the transactions run without them.

Distinguishing public observation — Fetch the `ConcurrentKafkaListenerContainerFactory` bean, follow `getContainerProperties().getKafkaAwareTransactionManager()` and compare that object with the `KafkaTransactionManager` bean by identity. Read the default timeout and the listeners from the object the factory holds, each listener named by identity in iteration order.

Independent control — U26.3 — Listener beans do not independently enable transactional producers.

Independent control — U26.3

- **parent** · finite original JVM · matched. {"return": "container factory=org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory / its manager=the KafkaTransactionManager bean / timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "container factory=org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory / its manager=the KafkaTransactionManager bean / timeout=-1 / listeners=[A, B]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

### Control · U26.5

Both contexts have that one manager bean, the application’s own instance, with timeout 43 and no listeners. The container factory holds the same object.

Add a `KafkaTransactionManager` bean of the application’s own, built on the auto-configured producer factory with `setDefaultTimeout(43)`. Keep the prefix and both listeners, and set `spring.transaction.default-timeout=17s`.

Boot declares its manager for the case that the application has none. Customizers are applied where Boot builds a manager, and a manager the application supplies is not Boot’s to change.

Falsifier — Either revision adds a second manager, rewrites 43 or installs a listener on the supplied instance.

Alternative implementation — Either revision adds a second manager, rewrites 43 or installs a listener on the supplied instance.

Distinguishing public observation — Add a `KafkaTransactionManager` bean of the application’s own, built on the auto-configured producer factory with `setDefaultTimeout(43)`. Keep the prefix and both listeners, and set `spring.transaction.default-timeout=17s`. Both contexts have that one manager bean, the application’s own instance, with timeout 43 and no listeners. The container factory holds the same object.

Independent control — Boot declares its manager for the case that the application has none. Customizers are applied where Boot builds a manager, and a manager the application supplies is not Boot’s to change.

Independent control — U26.5

- **parent** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / timeout=43 / listeners=[] / container factory manager=the KafkaTransactionManager bean"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / timeout=43 / listeners=[] / container factory manager=the KafkaTransactionManager bean"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

### Variation · U26.6

Timeout -1 and `[]` → timeout 17 and `[A, B]`.

Keep the original listeners and add `spring.transaction.default-timeout=17s`.

The listeners reach the manager through Boot’s transaction manager customizers, and the transaction properties are one of those customizers. A manager that is customized receives both.

Falsifier — The merge installs the listeners and leaves the timeout at -1, or the parent sets the timeout.

Alternative implementation — The merge could add the listener registrations alone. The Kafka manager would then still ignore `spring.transaction.default-timeout`, and a row that sets no property would not show it.

Distinguishing public observation — Keep the original listeners and add `spring.transaction.default-timeout=17s`. Timeout -1 and `[]` → timeout 17 and `[A, B]`.

Independent control — U26.3 — Listener beans do not independently enable transactional producers.

Independent control — U26.3

- **parent** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=-1 / listeners=[]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / type=org.springframework.kafka.transaction.KafkaTransactionManager / timeout=17 / listeners=[A, B]"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

### Challenge · U26.7

The producer is asked to begin, commit and close, and no listener is called → the same producer calls, with A then B called before and after the begin and before and after the commit.

Supply a `ProducerFactory` of the application’s own that supports transactions and hands out a recording producer double. With the original listeners, begin one transaction on the auto-configured manager, record `body` and commit.

Spring’s transaction manager base class calls its registered listeners around the begin and the commit of each transaction, in list order. A manager without registrations calls none.

Falsifier — The merged manager begins and commits without calling A and B, calls B first, or the parent calls a listener.

Alternative implementation — The registrations could be on the manager and still go unused: a list behind a getter does not show that a transaction calls it. Only a transaction through the configured manager shows the callbacks arriving.

Distinguishing public observation — Supply a `ProducerFactory` of the application’s own that supports transactions and hands out a recording producer double. With the original listeners, begin one transaction on the auto-configured manager, record `body` and commit. The producer is asked to begin, commit and close, and no listener is called → the same producer calls, with A then B called before and after the begin and before and after the commit.

Independent control — U26.3 — Listener beans do not independently enable transactional producers.

Independent control — U26.3

- **parent** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / producer factory=the application's / one transaction: factory.createProducer(null), producer.beginTransaction, body, producer.commitTransaction, producer.close / completed=true"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)
- **fix** · finite original JVM · matched. {"return": "KafkaTransactionManager beans=1 [kafkaTransactionManager] / producer factory=the application's / one transaction: A.beforeBegin, B.beforeBegin, factory.createProducer(null), producer.beginTransaction, A.afterBegin, B.afterBegin, body, A.beforeCommit, B.beforeCommit, producer.commitTransaction, A.afterCommit, B.afterCommit, producer.close / completed=true"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/observations.json)

## Preservation and coverage

Registered controls include U26.3, U26.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.6 minutes after submission.

[`20261222-040059-boot-u26-u30-transac-u26-2152527c` job specification](../../../../../jobs/2026/12/22/20261222-040059-boot-u26-u30-transac-u26-2152527c.json)

[Execution record and original classpath](runs/20261222-040059-boot-u26-u30-transac-u26-2152527c/execution.json)

examples/617-boot-kafka-async-stop-policy/caller/PublicCaller.java (as of 34da303ab8), the fixture the brief names, starts `KafkaAutoConfiguration` and `SslAutoConfiguration` in an `ApplicationContextRunner` with `spring.kafka.admin.auto-create=false` and reads the real `ConcurrentKafkaListenerContainerFactory`. KafkaContexts.java keeps that runner and adds that listener containers and Kafka Streams are not started. It is new in this registration and byte-identical in U26 and U30 (EW-1). The real container factory is kept too. That example’s listener, broker and shutdown reading are not used, and no observation or verdict of it is reused. Callbacks.java is new in this registration and byte-identical in U26, U27 and U28 (the callback recorder of EW-1): one ordered log, and transaction listeners that are named by object identity. It uses Spring Framework’s transaction interfaces and no Spring Boot class. Doubles.java is new in this registration and byte-identical in U26 to U29: JDK dynamic proxies for the provider interfaces, which answer false, zero, an empty container or null unless the caller says otherwise. It was checked on Temurin 25.0.5+8 with no Spring class on the class path before registration (13 checks). Starts.java is new in this registration and byte-identical in all five cases: it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): Starts.java uses it to write every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
