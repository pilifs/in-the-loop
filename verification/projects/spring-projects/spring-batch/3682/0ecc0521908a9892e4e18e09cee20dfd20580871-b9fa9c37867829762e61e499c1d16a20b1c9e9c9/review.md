# Proof Workflow review

Spring Batch #3682 · Resume a directly constructed JSON reader at the next item

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Partial build. Compile the pinned reader roots and transitive Batch sources with JDK 8. Resolve Jackson 2.10.1 and Spring Core 5.2.4.RELEASE, replacing the build snapshot only for this observation. The full upstream Gradle build and snapshot deployment remain open at spring-io-plugin 0.0.5.RELEASE.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`spring-04-batch`), 2026-12-15T00:27:40Z: Pin the compiled caller from the first measurement and each participating Batch class. Keep all inputs, controls, predictions and bounds. Why: The publisher only qualifies original project providers from an explicit classpath. Keep the first dependency load checks separately. Bind the caller and all three Batch providers by class bytes on the same receipt-derived order. Changes: check, control, observation, prediction. **Made after results were collected** for what it registers (`20261215-000136-spring-04-batch-obse-j09-7b410e43`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `0ecc0521908a`.** The original JVM observation was `{"return": "open=java.lang.IllegalArgumentException(Name must be assigned for the sake of defining the execution context keys prefix.), cause=null / close=ok / size=0, JsonItemReader.read.count=absent, importA.read.count=absent"}`.

**Landed revision `b9fa9c378678`.** The original JVM observation was `{"return": "first=1 / close=ok / size=1, JsonItemReader.read.count=1, importA.read.count=absent"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/0ecc0521908a9892e4e18e09cee20dfd20580871...b9fa9c37867829762e61e499c1d16a20b1c9e9c9) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/3682) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J09.1

`open` throws `IllegalArgumentException` for a missing key prefix → first id `1` and `c.getInt("JsonItemReader.read.count") == 1`.

Leave the reader unnamed.

The stream convention is a short class name followed by `.read.count`. Exactly one record was consumed.

Falsifier — An opening failure, wrong key or count, or the wrong first id.

Alternative implementation — An opening failure, wrong key or count, or the wrong first id.

Distinguishing public observation — Leave the reader unnamed. `open` throws `IllegalArgumentException` for a missing key prefix → first id `1` and `c.getInt("JsonItemReader.read.count") == 1`.

Independent control — J09.3 — Call `setName("importA")` before opening the original input. An explicit component name selects its own checkpoint namespace.

Independent control — J09.3

- **parent** · finite original JVM · matched. {"return": "open=java.lang.IllegalArgumentException(Name must be assigned for the sake of defining the execution context keys prefix.), cause=null / close=ok / size=0, JsonItemReader.read.count=absent, importA.read.count=absent"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=1 / close=ok / size=1, JsonItemReader.read.count=1, importA.read.count=absent"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)

### Variation · J09.2

Same parent failure → first id `2` and the same key with count `1`.

Reverse only the two JSON objects.

The counter measures consumed objects independently of their field values.

Falsifier — The id or count tracks the wrong quantity.

Alternative implementation — The id or count tracks the wrong quantity.

Distinguishing public observation — Reverse only the two JSON objects. Same parent failure → first id `2` and the same key with count `1`.

Independent control — J09.3 — Call `setName("importA")` before opening the original input. An explicit component name selects its own checkpoint namespace.

Independent control — J09.3

- **parent** · finite original JVM · matched. {"return": "open=java.lang.IllegalArgumentException(Name must be assigned for the sake of defining the execution context keys prefix.), cause=null / close=ok / size=0, JsonItemReader.read.count=absent, importA.read.count=absent"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=2 / close=ok / size=1, JsonItemReader.read.count=1, importA.read.count=absent"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)

### Control · J09.3

Both read id `1` and write `importA.read.count` equal to `1`, without a `JsonItemReader.read.count` entry.

Call `setName("importA")` before opening the original input.

An explicit component name selects its own checkpoint namespace.

Falsifier — A default key replaces or duplicates the requested key.

Alternative implementation — A default key replaces or duplicates the requested key.

Distinguishing public observation — Call `setName("importA")` before opening the original input. Both read id `1` and write `importA.read.count` equal to `1`, without a `JsonItemReader.read.count` entry.

Independent control — Call `setName("importA")` before opening the original input. An explicit component name selects its own checkpoint namespace.

Independent control — J09.3

- **parent** · finite original JVM · matched. {"return": "first=1 / close=ok / size=1, JsonItemReader.read.count=absent, importA.read.count=1"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=1 / close=ok / size=1, JsonItemReader.read.count=absent, importA.read.count=1"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)

### Challenge · J09.4

Parent fails before producing the checkpoint. The merge yields id `2` then `null`.

On a successful unnamed checkpoint, open a fresh unnamed reader on the original resource with the saved context and read to EOF.

Removing the single consumed item from `[1,2]` leaves `[2]`. A second instance cannot depend on the old stream position.

Falsifier — A replay of item `1`, skipped item `2`, or an extra item.

Alternative implementation — A replay of item `1`, skipped item `2`, or an extra item.

Distinguishing public observation — On a successful unnamed checkpoint, open a fresh unnamed reader on the original resource with the saved context and read to EOF. Parent fails before producing the checkpoint. The merge yields id `2` then `null`.

Independent control — J09.3 — Call `setName("importA")` before opening the original input. An explicit component name selects its own checkpoint namespace.

Independent control — J09.3

- **parent** · finite original JVM · matched. {"return": "open=java.lang.IllegalArgumentException(Name must be assigned for the sake of defining the execution context keys prefix.), cause=null / close=ok / size=0, JsonItemReader.read.count=absent, importA.read.count=absent"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=1 / close=ok / size=1, JsonItemReader.read.count=1, importA.read.count=absent / restart=2,EOF / close=ok"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/observations.json)

## Preservation and coverage

Registered controls include J09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 22.9 minutes after submission.

Attempt `20261215-000136-spring-04-batch-obse-j09-7b410e43` used an earlier registration. [Original execution](runs/20261215-000136-spring-04-batch-obse-j09-7b410e43/execution.json)

Attempt `20261215-000136-spring-04-batch-obse-j09-7b410e43` ran under the plan as frozen, and is graded against it: none of its 8 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261215-000136-spring-04-batch-obse-j09-7b410e43` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j09-7b410e43.json)

[`20261215-000136-spring-04-batch-obse-j09-e5e4f529` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j09-e5e4f529.json)

## Setup limitation

Resolve io.spring.gradle:spring-io-plugin:0.0.5.RELEASE in the original Gradle build. The release matcher then stopped at its mirror lookup. Only the separate pinned source build ran.

- [First withheld fetch](../../../../../results/2026/12/14/20261214-211302-resolve-f496324f03d6-j09-build-the-jars/result.json)
- [Supplemental build and earlier release attempts](../../../../../setups/spring-04-batch/setup-record.md)

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j09-e5e4f529/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219. Supplemental setup task at 3755f425b480.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
