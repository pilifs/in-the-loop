# Proof Workflow review

Spring Framework #37412 · Clear a reactive JDK request deadline with zero

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `11d2c457e7bc`.** The original JVM observation was `{"return": "java.lang.IllegalArgumentException cause=null callbacks=0 timeout=null"}`.

**Landed revision `439741622052`.** The original JVM observation was `{"return": "returned callbacks=1 timeout=Optional.empty"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/11d2c457e7bc32cc3670dbedc6a47503757fdd6f...4397416220525eb7e4dea6e2c4c97f2185bd64f9) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37412) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W08.1

`IllegalArgumentException` before callback → one callback with `Optional.empty()`.

Set `Duration.ZERO` once.

Zero denotes an infinite timeout here. The JDK request expresses that by omitting a deadline.

Falsifier — An exception or any positive duration remains on the merge.

Alternative implementation — An exception or any positive duration remains on the merge.

Distinguishing public observation — Set `Duration.ZERO` once. `IllegalArgumentException` before callback → one callback with `Optional.empty()`.

Independent control — W08.3 — The default connector supplies no explicit request deadline.

Independent control — W08.3

- **parent** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException cause=null callbacks=0 timeout=null"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)
- **fix** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional.empty"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)

### Variation · W08.2

Both call back once with exactly 1 ms.

Change only zero to `Duration.ofMillis(1)`.

One millisecond is a positive duration and must survive without a unit conversion error.

Falsifier — A missing timeout, rounded value or rejection.

Alternative implementation — A missing timeout, rounded value or rejection.

Distinguishing public observation — Change only zero to `Duration.ofMillis(1)`. Both call back once with exactly 1 ms.

Independent control — W08.3 — The default connector supplies no explicit request deadline.

Independent control — W08.3

- **parent** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional[PT0.001S]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)
- **fix** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional[PT0.001S]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)

### Control · W08.3

Both call back once with an empty timeout.

Do not set a timeout.

The default connector supplies no explicit request deadline.

Falsifier — A finite duration appears without configuration.

Alternative implementation — A finite duration appears without configuration.

Distinguishing public observation — Do not set a timeout. Both call back once with an empty timeout.

Independent control — The default connector supplies no explicit request deadline.

Independent control — W08.3

- **parent** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional.empty"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)
- **fix** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional.empty"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)

### Challenge · W08.4

Both first report 3 seconds. The second fails before callback → succeeds with no timeout. The first retains 3 seconds on both.

Set 3 seconds and observe one request. On the same connector set zero and observe a second. Recheck the first native request.

Omitting an update could leave the previous deadline in effect. Each native request is an independent snapshot.

Falsifier — The merge inherits 3 seconds on the second request or changes the first.

Alternative implementation — Ignoring zero instead of clearing the stored deadline would leave three seconds on the second request.

Distinguishing public observation — Count synchronous callbacks and inspect each native deadline, then reread the first request without subscribing.

Independent control — W08.3 — The default connector supplies no explicit request deadline.

Independent control — W08.3

- **parent** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional[PT3S] / java.lang.IllegalArgumentException cause=null callbacks=0 timeout=null / retained=Optional[PT3S]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)
- **fix** · finite original JVM · matched. {"return": "returned callbacks=1 timeout=Optional[PT3S] / returned callbacks=1 timeout=Optional.empty / retained=Optional[PT3S]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w08-97deadea/observations.json)

## Preservation and coverage

Registered controls include W08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 11.4 minutes after submission.

[`20261214-155830-spring-02-web-observ-w08-97deadea` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w08-97deadea.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w08-97deadea/execution.json)

Adapt the zero versus positive timeout distinction from the first-evidence-v1 review of #37234. Its blocking HTTP read is outside this reactive callback history.

[Job states, qualified conclusions and reproduction details](review.json)
