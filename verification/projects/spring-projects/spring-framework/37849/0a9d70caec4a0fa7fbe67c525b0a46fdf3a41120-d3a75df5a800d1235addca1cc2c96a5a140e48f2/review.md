# Proof Workflow review

Spring Framework #37849 · Preserve servlet metric labels when reusing key values

**Primary intent — the property holds on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `0a9d70caec4a`.** The original JVM observation was `{"return": "[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}]"}`.

**Landed revision `d3a75df5a800`.** The original JVM observation was `{"return": "[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}]"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120...d3a75df5a800d1235addca1cc2c96a5a140e48f2) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37849) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W03.1

Both return `[GET, SERVER_ERROR, 503]`.

Set status 503.

503 belongs to the server error series. The request method and numeric status are independent inputs.

Falsifier — A shifted series index, duplicate tag or altered status.

Alternative implementation — A shifted series index, duplicate tag or altered status.

Distinguishing public observation — Set status 503. Both return `[GET, SERVER_ERROR, 503]`.

Independent control — W03.3 — Success already had its own label before the optimization.

Independent control — W03.3

- **parent** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)

### Variation · W03.2

Both return `[GET, UNKNOWN, 599]`.

Change only 503 to 599.

The regression distinguishes an unregistered non-success code from an enumerated 5xx status.

Falsifier — A numeric-series shortcut emits `SERVER_ERROR`.

Alternative implementation — A numeric-series shortcut emits `SERVER_ERROR`.

Distinguishing public observation — Change only 503 to 599. Both return `[GET, UNKNOWN, 599]`.

Independent control — W03.3 — Success already had its own label before the optimization.

Independent control — W03.3

- **parent** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=UNKNOWN, status=599, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=UNKNOWN, status=599, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)

### Control · W03.3

Both return `[GET, SUCCESS, 200]`.

Set status 200 with the same GET.

Success already had its own label before the optimization.

Falsifier — The label becomes `SUCCESSFUL` or a non-success value.

Alternative implementation — The label becomes `SUCCESSFUL` or a non-success value.

Distinguishing public observation — Set status 200 with the same GET. Both return `[GET, SUCCESS, 200]`.

Independent control — Success already had its own label before the optimization.

Independent control — W03.3

- **parent** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=SUCCESS, status=200, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=SUCCESS, status=200, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)

### Challenge · W03.4

Both return `[UNKNOWN, REDIRECTION, 302]` for the new call and the original 503 tuple for the first.

Retain the first 503 tag collection. On the same context replace the method with `SPRING` and set status 302. Read again and revisit the retained collection.

Unknown methods use a fixed label. Reusing immutable values must allow a new observation without mutating prior readings.

Falsifier — A previous tag persists in the new call, the raw method appears or the stored values change.

Alternative implementation — The convention could cache the previous method or outcome on the context, or mutate an earlier tag collection.

Distinguishing public observation — Read every key and value in iteration order, change the method and status together and iterate the retained tags again.

Independent control — W03.3 — Success already had its own label before the optimization.

Independent control — W03.3

- **parent** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}] / [exception=none, method=UNKNOWN, outcome=REDIRECTION, status=302, uri=/orders/{id}] / retained=[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}] / [exception=none, method=UNKNOWN, outcome=REDIRECTION, status=302, uri=/orders/{id}] / retained=[exception=none, method=GET, outcome=SERVER_ERROR, status=503, uri=/orders/{id}]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/observations.json)

## Preservation and coverage

Registered controls include W03.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.2 minutes after submission.

[`20261214-155830-spring-02-web-observ-w03-62a07b2c` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w03-62a07b2c.json)

## Setup limitation

Building the caller classpath stopped before compilation. The receipt 024fe6899ea6 records no runtime scope of spring-test at the fix: it has spring-web, spring-webflux. The caller-runtime task explicitly built the public mocks with the same source pair and retained both scopes.

- [Original landed-tests receipt](../../../../../readiness/receipts/024fe6899ea6c1f56cedd545986f45ce6617d03e91684bce1955e06a39d1dd98.json)
- [Caller runtime with matching Spring Test](../../../../../readiness/receipts/46581051a48b5203c652b1c38e6991f75cd32e1593df7b5e2e4dc10b2dc587e7.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w03-62a07b2c/execution.json)

EW-1. The servlet factory is the same Java source in the W02 and W03 callers. Each pair compiles it independently. No earlier result transfers.

[Job states, qualified conclusions and reproduction details](review.json)
