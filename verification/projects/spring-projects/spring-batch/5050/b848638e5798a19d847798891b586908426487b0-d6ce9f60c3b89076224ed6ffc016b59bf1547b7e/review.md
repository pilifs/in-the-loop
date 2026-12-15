# Proof Workflow review

Spring Batch #5050 · Reject unnamed job parameters at construction

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Four String parameter constructions on the two locked Batch cores. JDK 17 and a reconstruction of Spring Framework 7.0.0-SNAPSHOT at 830f846766e8. Other types, null type and repository persistence remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: spring-framework at 830f846766e8 (7.0.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree e317de999845 (receipt c897ec9ed8a3). [Setup receipt](../../../../../readiness/receipts/344771adb2ffb1b0f5751766c9a5277a94bcadb3243d5550aeaf2baf9eaf3e72.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`spring-04-batch`), 2026-12-15T00:26:23Z: Pin the compiled caller from the first measurement and each participating Batch class. Keep all inputs, controls, predictions and bounds. Why: The Assert class came from the verified Framework rebuild outside the download bundle. Keep its original load check as separate evidence. Require the exact compiled caller and JobParameter bytes for the published comparison. Changes: check, control, observation, prediction. **Made after results were collected** for what it registers (`20261215-000136-spring-04-batch-obse-j01-5fd500d7`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `b848638e5798`.** The original JVM observation was `{"return": "name=<null>, value=v, type=java.lang.String, identifying=true"}`.

**Landed revision `d6ce9f60c3b8`.** The original JVM observation was `{"return": "java.lang.IllegalArgumentException(name must not be null), cause=null"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/b848638e5798a19d847798891b586908426487b0...d6ce9f60c3b89076224ed6ffc016b59bf1547b7e) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5050) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J01.1

Record `(null,"v",String.class,true)` → `IllegalArgumentException` with `name must not be null`.

Use `(null, "v")` for name and value.

The constructor requires a name for every parameter in the namespace.

Falsifier — A parent rejection or an unnamed record on the merge.

Alternative implementation — A parent rejection or an unnamed record on the merge.

Distinguishing public observation — Use `(null, "v")` for name and value. Record `(null,"v",String.class,true)` → `IllegalArgumentException` with `name must not be null`.

Independent control — J01.3 — Use `("p","v")`. Every required input is present.

Independent control — J01.3

- **parent** · finite original JVM · matched. {"return": "name=<null>, value=v, type=java.lang.String, identifying=true"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)
- **fix** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException(name must not be null), cause=null"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)

### Variation · J01.2

Same unnamed record with flag `false` → the same name error.

Change only `identifying` to `false`.

The flag selects participation in job identity, independently of naming.

Falsifier — Only identifying parameters reject the missing name.

Alternative implementation — Only identifying parameters reject the missing name.

Distinguishing public observation — Change only `identifying` to `false`. Same unnamed record with flag `false` → the same name error.

Independent control — J01.3 — Use `("p","v")`. Every required input is present.

Independent control — J01.3

- **parent** · finite original JVM · matched. {"return": "name=<null>, value=v, type=java.lang.String, identifying=false"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)
- **fix** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException(name must not be null), cause=null"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)

### Control · J01.3

Both return `("p","v",String.class,true)`.

Use `("p","v")`.

Every required input is present.

Falsifier — Any exception or altered component.

Alternative implementation — Any exception or altered component.

Distinguishing public observation — Use `("p","v")`. Both return `("p","v",String.class,true)`.

Independent control — Use `("p","v")`. Every required input is present.

Independent control — J01.3

- **parent** · finite original JVM · matched. {"return": "name=p, value=v, type=java.lang.String, identifying=true"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)
- **fix** · finite original JVM · matched. {"return": "name=p, value=v, type=java.lang.String, identifying=true"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)

### Challenge · J01.4

Both throw `IllegalArgumentException`. The message changes from `name must not be null` to `value must not be null`.

Call the three-argument constructor with `("p",null,String.class)`.

The overload supplies the identifying flag. Only the value is absent.

Falsifier — Either accepts the input or the merge blames the name.

Alternative implementation — Either accepts the input or the merge blames the name.

Distinguishing public observation — Call the three-argument constructor with `("p",null,String.class)`. Both throw `IllegalArgumentException`. The message changes from `name must not be null` to `value must not be null`.

Independent control — J01.3 — Use `("p","v")`. Every required input is present.

Independent control — J01.3

- **parent** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException(name must not be null), cause=null"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)
- **fix** · finite original JVM · matched. {"return": "java.lang.IllegalArgumentException(value must not be null), cause=null"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/observations.json)

## Preservation and coverage

Registered controls include J01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.8 minutes after submission.

Attempt `20261215-000136-spring-04-batch-obse-j01-5fd500d7` used an earlier registration. [Original execution](runs/20261215-000136-spring-04-batch-obse-j01-5fd500d7/execution.json)

Attempt `20261215-000136-spring-04-batch-obse-j01-5fd500d7` ran under the plan as frozen, and is graded against it: none of its 8 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261215-000136-spring-04-batch-obse-j01-5fd500d7` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j01-5fd500d7.json)

[`20261215-000136-spring-04-batch-obse-j01-cfa78265` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j01-cfa78265.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/fresh-builds.json)

- fix spring-batch-core-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-batch-infrastructure-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-core-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-infrastructure-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j01-cfa78265/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
