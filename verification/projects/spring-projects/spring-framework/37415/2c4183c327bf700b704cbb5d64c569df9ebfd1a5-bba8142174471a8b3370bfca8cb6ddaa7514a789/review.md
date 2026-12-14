# Proof Workflow review

Spring Framework #37415 · The default collector advertises identity finishing

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `2c4183c327bf`.** The original JVM observation was `{"return": "flag=false values=[a, b] done=null sameIdentity=true"}`.

**Landed revision `bba814217447`.** The original JVM observation was `{"return": "flag=true values=[a, b] done=null sameIdentity=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/2c4183c327bf700b704cbb5d64c569df9ebfd1a5...bba8142174471a8b3370bfca8cb6ddaa7514a789) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37415) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C07.1

Expect flag `false → true` and list `[a, b]` on both.

Use the no-argument collector on `[a, b]`.

The default accumulated map is already the final result. A sequential ordered collector preserves encounter order.

Falsifier — The merge omits the flag or either side changes the values.

Alternative implementation — The merge omits the flag or either side changes the values.

Distinguishing public observation — Use the no-argument collector on `[a, b]`. Expect flag `false → true` and list `[a, b]` on both.

Independent control — C07.3 — A nontrivial finisher must run exactly once for the completed result.

Independent control — C07.3

- **parent** · finite original JVM · matched. {"return": "flag=false values=[a, b] done=null sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)
- **fix** · finite original JVM · matched. {"return": "flag=true values=[a, b] done=null sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)

### Variation · C07.2

Flag `false → true` with `[b, a]` on both.

Reverse only stream order.

The finishing rule is independent of encounter order.

Falsifier — Flag depends on input order or the second list remains `[a, b]`.

Alternative implementation — Flag depends on input order or the second list remains `[a, b]`.

Distinguishing public observation — Reverse only stream order. Flag `false → true` with `[b, a]` on both.

Independent control — C07.3 — A nontrivial finisher must run exactly once for the completed result.

Independent control — C07.3

- **parent** · finite original JVM · matched. {"return": "flag=false values=[b, a] done=null sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)
- **fix** · finite original JVM · matched. {"return": "flag=true values=[b, a] done=null sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)

### Control · C07.3

Both omit the flag, preserve `[a, b]` and return `done` list `[true]`.

Use an explicit finisher that adds `done → true` to the map and returns it.

A nontrivial finisher must run exactly once for the completed result.

Falsifier — The flag is set, the marker is absent or duplicated, or order changes.

Alternative implementation — The flag is set, the marker is absent or duplicated, or order changes.

Distinguishing public observation — Use an explicit finisher that adds `done → true` to the map and returns it. Both omit the flag, preserve `[a, b]` and return `done` list `[true]`.

Independent control — A nontrivial finisher must run exactly once for the completed result.

Independent control — C07.3

- **parent** · finite original JVM · matched. {"return": "flag=false values=[a, b] done=[true] sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)
- **fix** · finite original JVM · matched. {"return": "flag=false values=[a, b] done=[true] sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)

### Challenge · C07.4

Parent flag depends on its reference comparison with the JDK identity function. Either flag is permitted there. Merge must omit it. Both return `[a, b]`.

Use the overload with an explicit `Function.identity()` and `[a, b]`.

The JDK defines identity by result, with no guarantee of a shared function instance. The merged explicit overload treats all supplied finishers alike.

Falsifier — The merge advertises identity or either result loses a value.

Alternative implementation — A correct list hides a missing flag, or the explicit overload skips the supplied finisher.

Distinguishing public observation — Inspect the flag before collecting, the encounter order, the done marker count and the runtime identity comparison.

Independent control — C07.3 — A nontrivial finisher must run exactly once for the completed result.

Independent control — C07.3

- **parent** · finite original JVM · matched. {"return": "flag=true values=[a, b] done=null sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)
- **fix** · finite original JVM · matched. {"return": "flag=false values=[a, b] done=null sameIdentity=true"} [Evidence](runs/20261214-130541-spring-01-core-obser-c07-189c426d/observations.json)

## Preservation and coverage

Registered controls include C07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 27.5 minutes after submission.

[`20261214-130541-spring-01-core-obser-c07-189c426d` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c07-189c426d.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c07-189c426d/execution.json)

Runtime marker classes and ordered readback adapt Spring #37319 to the collector overloads.

[Job states, qualified conclusions and reproduction details](review.json)
