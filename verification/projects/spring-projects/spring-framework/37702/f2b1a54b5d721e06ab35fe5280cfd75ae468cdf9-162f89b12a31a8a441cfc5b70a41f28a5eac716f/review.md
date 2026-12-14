# Proof Workflow review

Spring Framework #37702 · Destroying an exporter leaves ignored MBeans in place

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `f2b1a54b5d72`.** The original JVM observation was `{"return": "A=foreign B=owned / A=absent B=absent registered=[] events=[]"}`.

**Landed revision `162f89b12a31`.** The original JVM observation was `{"return": "A=foreign B=owned / A=foreign B=absent registered=[] events=[]"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9...162f89b12a31a8a441cfc5b70a41f28a5eac716f) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37702) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C10.1

Both show `[foreign, owned]` before destroy. Afterward neither name survives → A alone survives with `foreign`.

Attempt A, then B.

The exporter obtained B only. An ignored collision cannot transfer ownership.

Falsifier — The merge removes A, replaces its value or leaves B registered.

Alternative implementation — The merge removes A, replaces its value or leaves B registered.

Distinguishing public observation — Attempt A, then B. Both show `[foreign, owned]` before destroy. Afterward neither name survives → A alone survives with `foreign`.

Independent control — C10.3 — Successful replacement gives the exporter responsibility for both resources.

Independent control — C10.3

- **parent** · finite original JVM · matched. {"return": "A=foreign B=owned / A=absent B=absent registered=[] events=[]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "A=foreign B=owned / A=foreign B=absent registered=[] events=[]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)

### Variation · C10.2

Again both show `[foreign, owned]`, then neither survives → only `A = foreign` survives.

Reverse only the registration calls to B, then A. Read by name in A, B order.

Inserting an unrelated owned name first cannot transfer ownership of A.

Falsifier — Either prediction differs with call order.

Alternative implementation — Either prediction differs with call order.

Distinguishing public observation — Reverse only the registration calls to B, then A. Read by name in A, B order. Again both show `[foreign, owned]`, then neither survives → only `A = foreign` survives.

Independent control — C10.3 — Successful replacement gives the exporter responsibility for both resources.

Independent control — C10.3

- **parent** · finite original JVM · matched. {"return": "A=foreign B=owned / A=absent B=absent registered=[] events=[]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "A=foreign B=owned / A=foreign B=absent registered=[] events=[]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)

### Control · C10.3

Both expose `[candidate, owned]` and remove both on destroy.

Set `REPLACE_EXISTING` instead and attempt A then B.

Successful replacement gives the exporter responsibility for both resources.

Falsifier — Either leaves a registration behind or exposes the old value.

Alternative implementation — Either leaves a registration behind or exposes the old value.

Distinguishing public observation — Set `REPLACE_EXISTING` instead and attempt A then B. Both expose `[candidate, owned]` and remove both on destroy.

Independent control — Successful replacement gives the exporter responsibility for both resources.

Independent control — C10.3

- **parent** · finite original JVM · matched. {"return": "A=candidate B=owned / A=absent B=absent registered=[] events=[]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "A=candidate B=owned / A=absent B=absent registered=[] events=[]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)

### Challenge · C10.4

`[+A, +B, −A, −B] → [+B, −B]`. Final registrations match the intent.

Add a single nonthrowing `MBeanExporterListener` via `setListeners` before A then B under `IGNORE_EXISTING`. Log registration (+) and removal (−).

Exporter callbacks should track its actual work. These pins traverse tracked names in insertion order.

Falsifier — An A callback survives on the merge, a B event is lost or order differs.

Alternative implementation — An ignored registration is reported to the listener or becomes owned at cleanup.

Distinguishing public observation — Read the server by name before and after destroy and record callbacks in order, including registration events before cleanup.

Independent control — C10.3 — Successful replacement gives the exporter responsibility for both resources.

Independent control — C10.3

- **parent** · finite original JVM · matched. {"return": "A=foreign B=owned / A=absent B=absent registered=[+A, +B] events=[+A, +B, -A, -B]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)
- **fix** · finite original JVM · matched. {"return": "A=foreign B=owned / A=foreign B=absent registered=[+B] events=[+B, -B]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/observations.json)

## Preservation and coverage

Registered controls include C10.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 48.3 minutes after submission.

Earlier stop in `20261214-130541-spring-01-core-obser-c10-17065559`. prepare the runtime dependency spring-javapoet-repack-0.10.0.jar at its registered digest

[`20261214-130541-spring-01-core-obser-c10-17065559` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c10-17065559.json)

[`20261214-130541-spring-01-core-obser-c10-02aa9f1b` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c10-02aa9f1b.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c10-02aa9f1b/execution.json)

Fresh private MBean server, standard MBeans and listener. No earlier caller or verdict reused.

[Job states, qualified conclusions and reproduction details](review.json)
