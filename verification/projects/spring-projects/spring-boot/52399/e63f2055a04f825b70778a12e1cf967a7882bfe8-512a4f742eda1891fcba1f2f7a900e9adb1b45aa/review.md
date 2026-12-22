# Proof Workflow review

Spring Boot #52399 · Honor the persistence setting when a JDBC commit fails

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U29.1 to U29.4 are the brief’s. Rows U29.5 to U29.6 were added by this run and registered with them, before any measurement. The observations are of the context Boot builds from the two pinned module/spring-boot-jdbc archives (4.0.10-SNAPSHOT) with Spring Framework 7.0.10 and Temurin 25.0.5+8, from `DataSourceTransactionManagerAutoConfiguration` and one data source double. No database, pool or driver takes part. The exception is the one a failed `commit()` leads to for a `SQLTimeoutException`. Other SQL exceptions, a failed rollback, `spring.transaction.rollback-on-commit-failure`, the persistence exception post-processor that the same key switches, the properties migrator and a custom `sql-error-codes.xml` are outside the rows; no class path entry holds that file. The connection calls listed are those whose names do not start with `get` or `is`. The class path is the changed module’s runtime scope followed by that of core/spring-boot-test, which brings the context runner, as setup recorded them (its J2 and J5). It holds commons-io twice (2.16.1 before 2.20.0), and no class these rows name is in it.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e63f2055a04f`.** The original JVM observation was `{"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"}`.

**Landed revision `512a4f742eda`.** The original JVM observation was `{"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.datasource.DataSourceTransactionManager / commit threw org.springframework.transaction.TransactionSystemException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, setAutoCommit(true), close"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/e63f2055a04f825b70778a12e1cf967a7882bfe8...512a4f742eda1891fcba1f2f7a900e9adb1b45aa) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52399) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U29.1

`(J, QueryTimeoutException)` → `(D, TransactionSystemException)`. Both retain E.

Set only `spring.persistence.exceptiontranslation.enabled=false`.

With translation disabled, a commit error remains a transaction-system failure. The JDBC translator instead recognizes the timeout subclass.

Falsifier — The merge still exposes J or a translated timeout, or loses E.

Alternative implementation — The merge still exposes J or a translated timeout, or loses E.

Distinguishing public observation — Set only `spring.persistence.exceptiontranslation.enabled=false`. `(J, QueryTimeoutException)` → `(D, TransactionSystemException)`. Both retain E.

Independent control — U29.3 — The upstream default case selects the translating manager without an explicit property.

Independent control — U29.3

- **parent** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)
- **fix** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.datasource.DataSourceTransactionManager / commit threw org.springframework.transaction.TransactionSystemException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)

### Variation · U29.2

Both produce `(J, QueryTimeoutException)` caused by E.

Change only the current flag from false to true.

Enabling translation agrees with the default and selects the JDBC exception translator.

Falsifier — Either revision treats the enabled case as a plain system failure.

Alternative implementation — Either revision treats the enabled case as a plain system failure.

Distinguishing public observation — Change only the current flag from false to true. Both produce `(J, QueryTimeoutException)` caused by E.

Independent control — U29.3 — The upstream default case selects the translating manager without an explicit property.

Independent control — U29.3

- **parent** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)
- **fix** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)

### Control · U29.3

Both produce `(J, QueryTimeoutException)` caused by E.

Omit both the current property and its old DAO spelling.

The upstream default case selects the translating manager without an explicit property.

Falsifier — The default manager or exception type changes.

Alternative implementation — The default manager or exception type changes.

Distinguishing public observation — Omit both the current property and its old DAO spelling. Both produce `(J, QueryTimeoutException)` caused by E.

Independent control — The upstream default case selects the translating manager without an explicit property.

Independent control — U29.3

- **parent** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)
- **fix** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)

### Challenge · U29.4

`(D, TransactionSystemException)` → `(J, QueryTimeoutException)` with cause E.

Keep the current flag true and add `spring.dao.exceptiontranslation.enabled=false`.

The conflicting settings distinguish which namespace decides. The current persistence key should govern the merged context.

Falsifier — The old spelling overrides the new flag on the merge or both disable translation.

Alternative implementation — Each revision could read both spellings, or the old one could still win. A row that sets one key cannot tell which key decides when the two disagree.

Distinguishing public observation — Set `spring.persistence.exceptiontranslation.enabled=true` and `spring.dao.exceptiontranslation.enabled=false` together. Record the exact class of the sole `PlatformTransactionManager`, the class of what `commit` throws, whether its cause is E, and every changing call the connection received.

Independent control — U29.3 — The upstream default case selects the translating manager without an explicit property.

Independent control — U29.3

- **parent** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.datasource.DataSourceTransactionManager / commit threw org.springframework.transaction.TransactionSystemException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)
- **fix** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)

### Variation · U29.5

`(D, TransactionSystemException)` → `(J, QueryTimeoutException)`, both with cause E.

Set only the old spelling, `spring.dao.exceptiontranslation.enabled=false`.

The merge reads the current key alone, and its default is true. Boot’s metadata marks the old key as replaced since 4.0.0, at level error.

Falsifier — The merged context still selects D for the old key, or the parent ignores it.

Alternative implementation — The merge could read the old key as a fallback when the current one is absent. U29.4 sets the current key and cannot show that. Here nothing but the old key is set.

Distinguishing public observation — Set only the old spelling, `spring.dao.exceptiontranslation.enabled=false`. `(D, TransactionSystemException)` → `(J, QueryTimeoutException)`, both with cause E.

Independent control — U29.3 — The upstream default case selects the translating manager without an explicit property.

Independent control — U29.3

- **parent** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.datasource.DataSourceTransactionManager / commit threw org.springframework.transaction.TransactionSystemException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)
- **fix** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [transactionManager] / class=org.springframework.jdbc.support.JdbcTransactionManager / commit threw org.springframework.dao.QueryTimeoutException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, rollback, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)

### Control · U29.6

Both use that one instance and produce `(D, TransactionSystemException)` caused by E.

Supply a plain `DataSourceTransactionManager` bean of the application’s own on the same data source, with `spring.persistence.exceptiontranslation.enabled=true`.

Boot declares its manager only when the application has none. The setting selects the class of Boot’s manager and does not replace or wrap one the application supplies.

Falsifier — Either revision adds a second manager, or the failure of the supplied manager is translated.

Alternative implementation — Either revision adds a second manager, or the failure of the supplied manager is translated.

Distinguishing public observation — Supply a plain `DataSourceTransactionManager` bean of the application’s own on the same data source, with `spring.persistence.exceptiontranslation.enabled=true`. Both use that one instance and produce `(D, TransactionSystemException)` caused by E.

Independent control — Boot declares its manager only when the application has none. The setting selects the class of Boot’s manager and does not replace or wrap one the application supplies.

Independent control — U29.6

- **parent** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / class=org.springframework.jdbc.datasource.DataSourceTransactionManager / commit threw org.springframework.transaction.TransactionSystemException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)
- **fix** · finite original JVM · matched. {"return": "PlatformTransactionManager beans=1 [ordersTransactionManager] / the application's own instance=yes / class=org.springframework.jdbc.datasource.DataSourceTransactionManager / commit threw org.springframework.transaction.TransactionSystemException / cause=E / status completed=true / connection calls: setAutoCommit(false), commit, setAutoCommit(true), close"} [Evidence](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/observations.json)

## Preservation and coverage

Registered controls include U29.3, U29.6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.4 minutes after submission.

[`20261222-040059-boot-u26-u30-transac-u29-d7cf1e60` job specification](../../../../../jobs/2026/12/22/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60.json)

[Execution record and original classpath](runs/20261222-040059-boot-u26-u30-transac-u29-d7cf1e60/execution.json)

examples/610-boot-secondary-jpa-rollback/caller/PublicCaller.java (as of c679a48e3a), the fixture the brief names, registers its data sources in an `ApplicationContextRunner` and reads what was committed. Its starting point is kept: a `DataSource` bean in a context runner. Its Hikari pools, H2 database, JPA units and row counts are not used, because here the connection is a double whose `commit()` throws. No observation or verdict of that example is reused. Doubles.java is new in this registration and byte-identical in U26 to U29: JDK dynamic proxies for the provider interfaces, which answer false, zero, an empty container or null unless the caller says otherwise. It was checked on Temurin 25.0.5+8 with no Spring class on the class path before registration (13 checks). Starts.java is new in this registration and byte-identical in all five cases: it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): Starts.java uses it to write every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
