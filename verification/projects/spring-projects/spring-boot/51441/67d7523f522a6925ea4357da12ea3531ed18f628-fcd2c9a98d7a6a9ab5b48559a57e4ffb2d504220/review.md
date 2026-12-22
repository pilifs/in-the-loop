# Proof Workflow review

Spring Boot #51441 · LDAP health when the protocol version is absent

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U34.1 to U34.4 are the brief’s. Rows U34.5 to U34.6 were added by this run and registered with them, before any measurement. The observations are of `LdapHealthIndicator` in the two pinned module/spring-boot-ldap archives (4.1.2-SNAPSHOT) with Spring LDAP 4.1.1 and Spring Framework 7.0.9 on Temurin 25.0.5+8. No directory server, connection or JNDI provider takes part: the operations, the context source and the directory context are doubles, and the environment is an in-memory `Hashtable`. The rows show what the indicator reports for a read that succeeds or fails, and nothing about whether a real server answers. A version that is no `String`, a null environment and the health endpoint’s aggregation are outside the rows. The class path is the module’s runtime scope as setup recorded it. Only the changed module’s jar differs between the sides, and no library is there at two versions. It has no logging backend, so the warning the indicator logs for a failed check is not captured.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `67d7523f522a`.** The original JVM observation was `{"return": "status UNKNOWN; details {}; version key absent; provider calls [operations.executeReadOnly]"}`.

**Landed revision `fcd2c9a98d7a`.** The original JVM observation was `{"return": "status UP; details {}; version key absent; provider calls [operations.executeReadOnly]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/67d7523f522a6925ea4357da12ea3531ed18f628...fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/51441) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U34.1

`UNKNOWN` → `UP`, with one read and no `version` key on either side.

Return null from one successful read.

Success establishes that the operation completed. There is no version value to publish.

Falsifier — The merge remains unknown, fabricates a version or never performs the read.

Alternative implementation — The merge remains unknown, fabricates a version or never performs the read.

Distinguishing public observation — Return null from one successful read. `UNKNOWN` → `UP`, with one read and no `version` key on either side.

Independent control — U34.3 — The indicator’s exception path must distinguish failure from an absent optional result.

Independent control — U34.3

- **parent** · finite original JVM · matched. {"return": "status UNKNOWN; details {}; version key absent; provider calls [operations.executeReadOnly]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)
- **fix** · finite original JVM · matched. {"return": "status UP; details {}; version key absent; provider calls [operations.executeReadOnly]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)

### Variation · U34.2

Both make one read and return `UP` with `version` equal to the string `"3"`.

Change only the read result to the string `"3"`.

A reported protocol version is valid detail and must retain its value and type.

Falsifier — The merge omits the field or converts it to a number.

Alternative implementation — The merge omits the field or converts it to a number.

Distinguishing public observation — Change only the read result to the string `"3"`. Both make one read and return `UP` with `version` equal to the string `"3"`.

Independent control — U34.3 — The indicator’s exception path must distinguish failure from an absent optional result.

Independent control — U34.3

- **parent** · finite original JVM · matched. {"return": "status UP; details {version=String(1)=3}; version key present; provider calls [operations.executeReadOnly]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)
- **fix** · finite original JVM · matched. {"return": "status UP; details {version=String(1)=3}; version key present; provider calls [operations.executeReadOnly]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)

### Control · U34.3

Both report `DOWN` with `error` containing `Connection failed` and no version.

Have the read throw Spring LDAP’s `CommunicationException` wrapping a JNDI communication error with message `Connection failed`.

The indicator’s exception path must distinguish failure from an absent optional result.

Falsifier — An exception escapes, or a failed connection reports success.

Alternative implementation — An exception escapes, or a failed connection reports success.

Distinguishing public observation — Have the read throw Spring LDAP’s `CommunicationException` wrapping a JNDI communication error with message `Connection failed`. Both report `DOWN` with `error` containing `Connection failed` and no version.

Independent control — The indicator’s exception path must distinguish failure from an absent optional result.

Independent control — U34.3

- **parent** · finite original JVM · matched. {"return": "status DOWN; details {error=String(66)=org.springframework.ldap.CommunicationException: Connection failed}; version key absent; provider calls [operations.executeReadOnly]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)
- **fix** · finite original JVM · matched. {"return": "status DOWN; details {error=String(66)=org.springframework.ldap.CommunicationException: Connection failed}; version key absent; provider calls [operations.executeReadOnly]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)

### Challenge · U34.4

`UP` with version then `UNKNOWN` without it → `UP` twice, with the detail only on the first call. Each call reads the environment.

On one indicator make the double actually run the supplied `ContextExecutor` against a `DirContext` whose environment first contains `java.naming.ldap.version=3` and then lacks that key. Call `health()` twice.

The JNDI attribute is per lookup. The first response cannot supply a value for the next one.

Falsifier — The second result retains `3`, skips the executor or still reports `UNKNOWN` on the merge.

Alternative implementation — The indicator could remember the first version, or decide the status from whether a version was ever seen. One call cannot show either.

Distinguishing public observation — On one indicator, let the double run the supplied executor against a directory context whose environment holds `java.naming.ldap.version=3` at the first call and lacks the key at the second. Read the status, the details and the provider calls of each `health()` call.

Independent control — U34.3 — The indicator’s exception path must distinguish failure from an absent optional result.

Independent control — U34.3

- **parent** · finite original JVM · matched. {"return": "first call: status UP; details {version=String(1)=3}; version key present; provider calls [operations.executeReadOnly, context.getEnvironment] | second call: status UNKNOWN; details {}; version key absent; provider calls [operations.executeReadOnly, context.getEnvironment]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)
- **fix** · finite original JVM · matched. {"return": "first call: status UP; details {version=String(1)=3}; version key present; provider calls [operations.executeReadOnly, context.getEnvironment] | second call: status UP; details {}; version key absent; provider calls [operations.executeReadOnly, context.getEnvironment]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)

### Challenge · U34.5

`UNKNOWN` → `UP`, with no `version` key. On both revisions the template opens one read-only context, reads its environment once and closes it.

Use a real `LdapTemplate` on a context source double that hands out one directory context whose environment has no version key. Record the calls on the source and on the context.

The indicator’s own executor reads the context’s environment. Spring LDAP’s default context source sets no protocol version, so this is the configuration the pull request describes, through the template an application uses.

Falsifier — The merge remains `UNKNOWN` through the template, or the context is left open.

Alternative implementation — The fix could hold only for a double that returns null from `executeReadOnly`. The indicator’s own executor, run by the real template against a context without the key, is the path an application takes.

Distinguishing public observation — Use a real `LdapTemplate` on a context source double that hands out one directory context whose environment has no version key. Record the calls on the source and on the context. `UNKNOWN` → `UP`, with no `version` key. On both revisions the template opens one read-only context, reads its environment once and closes it.

Independent control — U34.3 — The indicator’s exception path must distinguish failure from an absent optional result.

Independent control — U34.3

- **parent** · finite original JVM · matched. {"return": "status UNKNOWN; details {}; version key absent; provider calls [source.getReadOnlyContext, context.getEnvironment, context.close]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)
- **fix** · finite original JVM · matched. {"return": "status UP; details {}; version key absent; provider calls [source.getReadOnlyContext, context.getEnvironment, context.close]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)

### Control · U34.6

Both report `DOWN` with `error` naming Spring LDAP’s `CommunicationException` and `Connection failed`, no version, and the context closed.

Use the real `LdapTemplate` on a context whose `getEnvironment()` throws JNDI’s `CommunicationException` with the message `Connection failed`.

The template translates JNDI failures and closes the context. The indicator reports any exception as `DOWN`; that the merge sets `UP` before the read does not survive a failed read.

Falsifier — The merge reports `UP` for a failed read because the status is set first, or either revision lets the exception escape.

Alternative implementation — The merge reports `UP` for a failed read because the status is set first, or either revision lets the exception escape.

Distinguishing public observation — Use the real `LdapTemplate` on a context whose `getEnvironment()` throws JNDI’s `CommunicationException` with the message `Connection failed`. Both report `DOWN` with `error` naming Spring LDAP’s `CommunicationException` and `Connection failed`, no version, and the context closed.

Independent control — The template translates JNDI failures and closes the context. The indicator reports any exception as `DOWN`; that the merge sets `UP` before the read does not survive a failed read.

Independent control — U34.6

- **parent** · finite original JVM · matched. {"return": "status DOWN; details {error=String(66)=org.springframework.ldap.CommunicationException: Connection failed}; version key absent; provider calls [source.getReadOnlyContext, context.getEnvironment, context.close]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)
- **fix** · finite original JVM · matched. {"return": "status DOWN; details {error=String(66)=org.springframework.ldap.CommunicationException: Connection failed}; version key absent; provider calls [source.getReadOnlyContext, context.getEnvironment, context.close]"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json)

## Preservation and coverage

Registered controls include U34.3, U34.6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.1 minutes after submission.

[`20261222-054808-boot-u31-u35-actuato-u34-28948c97` job specification](../../../../../jobs/2026/12/22/20261222-054808-boot-u31-u35-actuato-u34-28948c97.json)

[Execution record and original classpath](runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/execution.json)

examples/622-boot-mongo-health-commands/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, hands a health indicator a recording provider and reads the status, the details and the provider’s calls. That design is kept and adapted to LDAP: the provider is an `LdapOperations` double, and in U34.5 and U34.6 a real `LdapTemplate` on a context source double. Its Mockito mocks, MongoDB client and commands are not used, and no observation or verdict of it is reused. Doubles.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/Doubles.java (registered at 47c473de4db4, SHA-256 21e5ab0b9b70): JDK dynamic proxies that answer false, zero, an empty container or null unless the caller says otherwise, so no mocking library and no agent runs in the observation JVM. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and a value with its class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
