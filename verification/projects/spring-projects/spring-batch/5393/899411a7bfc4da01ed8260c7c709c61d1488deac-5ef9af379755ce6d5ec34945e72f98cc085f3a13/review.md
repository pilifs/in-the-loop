# Proof Workflow review

Spring Batch #5393 · Keep nullable numeric record fields distinct from zero

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `899411a7bfc4`.** The original JVM observation was `{"return": "java.lang.IllegalArgumentException(Cannot convert field 'id' to required type 'java.lang.Integer'), cause=null"}`.

**Landed revision `5ef9af379755`.** The original JVM observation was `{"return": "User(null,foo)"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/899411a7bfc4da01ed8260c7c709c61d1488deac...5ef9af379755ce6d5ec34945e72f98cc085f3a13) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5393) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J03.1

`IllegalArgumentException` naming `id` → `User(null,"foo")`.

Map `["","foo"]` with names `["id","name"]`.

An empty numeric token converts to an absent boxed value. The record accepts null.

Falsifier — The merge rejects the field, inserts zero or loses `"foo"`.

Alternative implementation — The merge rejects the field, inserts zero or loses `"foo"`.

Distinguishing public observation — Map `["","foo"]` with names `["id","name"]`. `IllegalArgumentException` naming `id` → `User(null,"foo")`.

Independent control — J03.3 — Supply `["0","foo"]` in original order. The explicit numeric zero is present.

Independent control — J03.3

- **parent** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException(Cannot convert field 'id' to required type 'java.lang.Integer'), cause=null"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "User(null,foo)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)

### Variation · J03.2

Same `id` conversion rejection → `User(null,"foo")`.

Reverse only the order of the named pairs to `name="foo"` followed by `id=""`.

The mapper documents matching by component name.

Falsifier — Mapping follows physical position or a different field fails.

Alternative implementation — Mapping follows physical position or a different field fails.

Distinguishing public observation — Reverse only the order of the named pairs to `name="foo"` followed by `id=""`. Same `id` conversion rejection → `User(null,"foo")`.

Independent control — J03.3 — Supply `["0","foo"]` in original order. The explicit numeric zero is present.

Independent control — J03.3

- **parent** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException(Cannot convert field 'id' to required type 'java.lang.Integer'), cause=null"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "User(null,foo)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)

### Control · J03.3

Both return `User(0,"foo")`.

Supply `["0","foo"]` in original order.

The explicit numeric zero is present.

Falsifier — Either treats zero as absent or changes the name.

Alternative implementation — Either treats zero as absent or changes the name.

Distinguishing public observation — Supply `["0","foo"]` in original order. Both return `User(0,"foo")`.

Independent control — Supply `["0","foo"]` in original order. The explicit numeric zero is present.

Independent control — J03.3

- **parent** · finite original JVM · matched. {"return": "User(0,foo)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "User(0,foo)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)

### Challenge · J03.4

Both retain `User(7,"foo")`. Second mapping rejects `id` → yields a distinct `User(null,"foo")`.

Reuse one mapper on `id="7"` then `id=""`, retaining the first record. Keep `name="foo"` throughout.

Each canonical constructor call uses that row alone.

Falsifier — The merge leaks `7` into the second record or changes the first.

Alternative implementation — The merge leaks `7` into the second record or changes the first.

Distinguishing public observation — Reuse one mapper on `id="7"` then `id=""`, retaining the first record. Keep `name="foo"` throughout. Both retain `User(7,"foo")`. Second mapping rejects `id` → yields a distinct `User(null,"foo")`.

Independent control — J03.3 — Supply `["0","foo"]` in original order. The explicit numeric zero is present.

Independent control — J03.3

- **parent** · finite original JVM · matched. {"return": "first=User(7,foo) / second=java.lang.IllegalArgumentException(Cannot convert field 'id' to required type 'java.lang.Integer'), cause=null / retained=User(7,foo)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=User(7,foo) / second=User(null,foo), distinct=true / retained=User(7,foo)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/observations.json)

## Preservation and coverage

Registered controls include J03.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.1 minutes after submission.

[`20261215-000136-spring-04-batch-obse-j03-8c054d1f` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j03-8c054d1f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/fresh-builds.json)

- fix spring-batch-infrastructure-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-infrastructure-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j03-8c054d1f/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Job states, qualified conclusions and reproduction details](review.json)
