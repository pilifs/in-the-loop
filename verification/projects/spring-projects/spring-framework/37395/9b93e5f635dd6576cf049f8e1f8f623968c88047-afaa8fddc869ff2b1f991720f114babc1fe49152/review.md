# Proof Workflow review

Spring Framework #37395 · Primitive annotation arrays retain element order in diagnostics

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `9b93e5f635dd`.** The original JVM observation was `{"return": "identityText=true elementText=false I(v)=[I@33909752 first={codes=[I@33909752, tag=ok}"}`.

**Landed revision `afaa8fddc869`.** The original JVM observation was `{"return": "identityText=false elementText=true I(v)=[I@33909752 first={codes=[2, 7], tag=ok}"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/9b93e5f635dd6576cf049f8e1f8f623968c88047...afaa8fddc869ff2b1f991720f114babc1fe49152) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37395) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C03.1

`{codes=I(v), tag=ok} → {codes=[2, 7], tag=ok}` after substituting the runtime identity string on the left.

Render the two entries as inserted.

Read indices 0 and 1 directly and retain key order.

Falsifier — The merge loses an index, changes separators or includes an array identity.

Alternative implementation — The merge loses an index, changes separators or includes an array identity.

Distinguishing public observation — Render the two entries as inserted. `{codes=I(v), tag=ok} → {codes=[2, 7], tag=ok}` after substituting the runtime identity string on the left.

Independent control — C03.3 — An object array already has bracketed element rendering.

Independent control — C03.3

- **parent** · finite original JVM · matched. {"return": "identityText=true elementText=false I(v)=[I@33909752 first={codes=[I@33909752, tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)
- **fix** · finite original JVM · matched. {"return": "identityText=false elementText=true I(v)=[I@33909752 first={codes=[2, 7], tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)

### Variation · C03.2

`{codes=I(v), tag=ok} → {codes=[7, 2], tag=ok}`.

Reverse only the array elements to `[7, 2]`.

An annotation array is ordered. Reversal must survive formatting.

Falsifier — The merge sorts values or still shows `[2, 7]`.

Alternative implementation — The merge sorts values or still shows `[2, 7]`.

Distinguishing public observation — Reverse only the array elements to `[7, 2]`. `{codes=I(v), tag=ok} → {codes=[7, 2], tag=ok}`.

Independent control — C03.3 — An object array already has bracketed element rendering.

Independent control — C03.3

- **parent** · finite original JVM · matched. {"return": "identityText=true elementText=false I(v)=[I@33909752 first={codes=[I@33909752, tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)
- **fix** · finite original JVM · matched. {"return": "identityText=false elementText=true I(v)=[I@33909752 first={codes=[7, 2], tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)

### Control · C03.3

Both give `{codes=[2, 7], tag=ok}`.

Substitute `Integer[]{2, 7}`.

An object array already has bracketed element rendering.

Falsifier — Boxed values change representation or `tag` moves.

Alternative implementation — Boxed values change representation or `tag` moves.

Distinguishing public observation — Substitute `Integer[]{2, 7}`. Both give `{codes=[2, 7], tag=ok}`.

Independent control — An object array already has bracketed element rendering.

Independent control — C03.3

- **parent** · finite original JVM · matched. {"return": "first={codes=[2, 7], tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)
- **fix** · finite original JVM · matched. {"return": "first={codes=[2, 7], tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)

### Challenge · C03.4

Both retain the same array object. The parent repeats its first text and the merge gives `{codes=[2, 9], tag=ok}`.

After the first rendering, change `v[1]` to `9`, read `a.get("codes")` and render again.

An alias to the stored array sees the update. Identity remains constant.

Falsifier — Stale merged text, a replaced object or a mutated first element.

Alternative implementation — The diagnostic sorts the array, copies it on insertion or caches the first rendering.

Distinguishing public observation — Compare the complete text with the same array’s identity and its actual indices, then check object identity and the second rendering after mutation.

Independent control — C03.3 — An object array already has bracketed element rendering.

Independent control — C03.3

- **parent** · finite original JVM · matched. {"return": "identityText=true elementText=false sameObject=true firstElement=2 sameText=true updated=false I(v)=[I@33909752 first={codes=[I@33909752, tag=ok} second={codes=[I@33909752, tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)
- **fix** · finite original JVM · matched. {"return": "identityText=false elementText=true sameObject=true firstElement=2 sameText=false updated=true I(v)=[I@33909752 first={codes=[2, 7], tag=ok} second={codes=[2, 9], tag=ok}"} [Evidence](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/observations.json)

## Preservation and coverage

Registered controls include C03.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.2 minutes after submission.

[`20261214-130541-spring-01-core-obser-c03-3ccb39ea` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c03-3ccb39ea.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c03-3ccb39ea/execution.json)

Fresh primitive and boxed arrays. No earlier caller or verdict reused.

[Job states, qualified conclusions and reproduction details](review.json)
