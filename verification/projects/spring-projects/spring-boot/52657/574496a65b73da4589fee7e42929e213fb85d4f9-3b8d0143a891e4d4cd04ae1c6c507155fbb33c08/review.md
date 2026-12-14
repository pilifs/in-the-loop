# Proof Workflow review

Spring Boot #52657 · Document separators keep the next indented property

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `574496a65b73`.** The original JVM observation was `{"return": "a=a b=null"}`.

**Landed revision `3b8d0143a891`.** The original JVM observation was `{"return": "a=a b=null / a=null b=b"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/574496a65b73da4589fee7e42929e213fb85d4f9...3b8d0143a891e4d4cd04ae1c6c507155fbb33c08) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52657) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · B04.1

`[{a=a}]` → `[{a=a}, {b=b}]`.

Load the original document pair.

The separator delimits two nonempty documents. Leading padding precedes the second key.

Falsifier — The second source disappears, merges with the first or loses `b`.

Alternative implementation — The second source disappears, merges with the first or loses `b`.

Distinguishing public observation — Load the original document pair. `[{a=a}]` → `[{a=a}, {b=b}]`.

Independent control — B04.3 — An unpadded separator already marks a document boundary.

Independent control — B04.3

- **parent** · finite original JVM · matched. {"return": "a=a b=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)
- **fix** · finite original JVM · matched. {"return": "a=a b=null / a=null b=b"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)

### Variation · B04.2

`[{b=b}]` → `[{b=b}, {a=a}]`.

Reverse which assignment occupies each slot, keeping the separator and indentation fixed.

Only the slot after the separator is exposed to the cursor error.

Falsifier — The merge sorts documents by key or loses the new second assignment.

Alternative implementation — The merge sorts documents by key or loses the new second assignment.

Distinguishing public observation — Reverse which assignment occupies each slot, keeping the separator and indentation fixed. `[{b=b}]` → `[{b=b}, {a=a}]`.

Independent control — B04.3 — An unpadded separator already marks a document boundary.

Independent control — B04.3

- **parent** · finite original JVM · matched. {"return": "a=null b=b"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)
- **fix** · finite original JVM · matched. {"return": "a=null b=b / a=a b=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)

### Control · B04.3

Both return `[{a=a}, {b=b}]` in that order.

Drop only the trailing space after `#---`.

An unpadded separator already marks a document boundary.

Falsifier — A source vanishes or contains both keys.

Alternative implementation — A source vanishes or contains both keys.

Distinguishing public observation — Drop only the trailing space after `#---`. Both return `[{a=a}, {b=b}]` in that order.

Independent control — An unpadded separator already marks a document boundary.

Independent control — B04.3

- **parent** · finite original JVM · matched. {"return": "a=a b=null / a=null b=b"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)
- **fix** · finite original JVM · matched. {"return": "a=a b=null / a=null b=b"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)

### Challenge · B04.4

Both return both documents in order. The one-based value position changes from `3:9` to `3:3`.

Remove indentation only, keeping the separator space. Read `OriginLookup.getOrigin(second, "b")` as `TextResourceOrigin` and format `getLocation()`.

The value starts after the two characters `b=` on physical line three.

Falsifier — Correct values with stale column 9, missing origin or an incorrect line on the merge.

Alternative implementation — The second value could be present while its origin still includes the consumed separator columns.

Distinguishing public observation — Read both keys in every document in order, then inspect the origin of the unindented second value.

Independent control — B04.3 — An unpadded separator already marks a document boundary.

Independent control — B04.3

- **parent** · finite original JVM · matched. {"return": "a=a b=null / a=null b=b / origin=3:9"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)
- **fix** · finite original JVM · matched. {"return": "a=a b=null / a=null b=b / origin=3:3"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/observations.json)

## Preservation and coverage

Registered controls include B04.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.7 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b04-e660be59` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b04-e660be59.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b04-e660be59/execution.json)

EW-1 shares the PropertyFixture.java source with B03 in this batch. Each pair compiles it separately. The loader source is identical at the B04 landing and B03 parent. No measurement is shared.

[Job states, qualified conclusions and reproduction details](review.json)
