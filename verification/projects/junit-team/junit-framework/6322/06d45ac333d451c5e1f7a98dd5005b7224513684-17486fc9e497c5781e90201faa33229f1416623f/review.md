# Proof Workflow review

Observe the dynamic Jupiter invocation source and independently count actual template executions.

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `06d45ac333d4`.** The original JVM observation was `{"return": "PublicCaller$Fixture#invocation"}`.

**Landed revision `17486fc9e497`.** The original JVM observation was `{"return": "test.js@42,21"}`.

[Landed comparison](https://github.com/junit-team/junit-framework/compare/06d45ac333d451c5e1f7a98dd5005b7224513684...17486fc9e497c5781e90201faa33229f1416623f) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6322) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · custom

The custom dynamic descriptor changes from the template method to a positioned resource.

One template provider supplies classpath:/test.js?line=42&column=21 on the first invocation.

A Jupiter provider compilable against both public APIs gives one custom URI and one default context. A launcher listener reads the dynamic descriptors, and the test body counts executions independently.

Falsifier — A different registered return field on either revision or failure of the independently observed execution control.

Independent control — execution

- **parent** · finite original JVM · matched. {"return": "PublicCaller$Fixture#invocation"} [Evidence](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/observations.json)
- **fix** · finite original JVM · matched. {"return": "test.js@42,21"} [Evidence](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/observations.json)

### Preservation · default

The engine keeps the test template MethodSource.

The second invocation supplies no custom source.

A Jupiter provider compilable against both public APIs gives one custom URI and one default context. A launcher listener reads the dynamic descriptors, and the test body counts executions independently.

Falsifier — A different registered return field on either revision or failure of the independently observed execution control.

Independent control — execution

- **parent** · finite original JVM · matched. {"return": "PublicCaller$Fixture#invocation"} [Evidence](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/observations.json)
- **fix** · finite original JVM · matched. {"return": "PublicCaller$Fixture#invocation"} [Evidence](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/observations.json)

### Control · execution

Two distinct invocations execute successfully.

Read the body counter and the launcher's independent finished statuses.

A Jupiter provider compilable against both public APIs gives one custom URI and one default context. A launcher listener reads the dynamic descriptors, and the test body counts executions independently.

Falsifier — A different registered return field on either revision or failure of the independently observed execution control.

Independent control — execution

- **parent** · finite original JVM · matched. {"return": "2|[true, true]"} [Evidence](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/observations.json)
- **fix** · finite original JVM · matched. {"return": "2|[true, true]"} [Evidence](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/observations.json)

## Preservation and coverage

Registered controls include execution.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 52.1 minutes after submission.

[`20261203-121500-verification-intake-junit-framework-6322-0823db3f` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-junit-framework-6322-0823db3f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/fresh-builds.json)

- fix junit-jupiter-api-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix junit-jupiter-engine-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix junit-platform-commons-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix junit-platform-engine-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix junit-platform-launcher-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-jupiter-api-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-jupiter-engine-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-platform-commons-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-platform-engine-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-platform-launcher-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF

[Execution record and original classpath](runs/20261203-121500-verification-intake-junit-framework-6322-0823db3f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
