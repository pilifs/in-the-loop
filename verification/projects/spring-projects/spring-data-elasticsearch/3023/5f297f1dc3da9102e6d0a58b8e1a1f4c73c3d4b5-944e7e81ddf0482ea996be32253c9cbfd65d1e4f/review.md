# Proof Workflow review

Spring Data Elasticsearch #3023 · Read a scripted field through its declared alias

## What this review found

**Not as predicted on the merge — 1.** The parent bore out its prediction, or was not observed, and the merge did not bear out its own.

- `D10.5` (Variation) · Predict [null,ok] on the parent and ["",ok] on the landing. The parent `5f297f1dc3da` returned `[null, "ok"]`. The merge `944e7e81ddf0` returned `["bronze", "ok"]`, where it was predicted to return `["", "ok"]`. [Claim](#variation--d105) · [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json) · candidate [`RC-f31935a20c`](../../../../../review-candidates.md#rc-f31935a20c)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Read a fresh empty-source document with single-valued fields. D10.5 isolates a Java-name decoy without the alias. No script evaluation or network request. Commons 3.5.0-20250516.105206-276 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `5f297f1dc3da`.** The original JVM observation was `{"return": "[\"\", \"ok\"]"}`.

**Landed revision `944e7e81ddf0`.** The original JVM observation was `{"return": "[\"gold\", \"ok\"]"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5...944e7e81ddf0482ea996be32253c9cbfd65d1e4f) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3023) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D10.1

`["",ok]` → `[gold,ok]`.

Read the alias and plain fields from the empty-source document. Commons 3.5.0-20250516.105206-276 from setup.

The annotation chooses the field key. The unaliased property uses its own name.

Falsifier — The alias value is lost or assigned to the plain property.

Alternative implementation — The alias value is lost or assigned to the plain property.

Distinguishing public observation — Read the alias and plain fields from the empty-source document. `["",ok]` → `[gold,ok]`.

Independent control — D10.3 · Remove only the `rating-score` entry. The missing field should leave the initialized property untouched.

Independent control — D10.3

- **parent** · finite original JVM · matched. {"return": "[\"\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"gold\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)

### Variation · D10.2

`["",ok]` → `[silver,ok]`.

Change only the `rating-score` value from `gold` to `silver`. Commons 3.5.0-20250516.105206-276 from setup.

The observed value should follow the field payload independently of the key.

Falsifier — The merge retains gold, leaves the default or changes the other property.

Alternative implementation — The merge retains gold, leaves the default or changes the other property.

Distinguishing public observation — Change only the `rating-score` value from `gold` to `silver`. `["",ok]` → `[silver,ok]`.

Independent control — D10.3 · Remove only the `rating-score` entry. The missing field should leave the initialized property untouched.

Independent control — D10.3

- **parent** · finite original JVM · matched. {"return": "[\"\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"silver\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)

### Control · D10.3

Both yield `["",ok]`.

Remove only the `rating-score` entry. Commons 3.5.0-20250516.105206-276 from setup.

The missing field should leave the initialized property untouched.

Falsifier — The default becomes null or the plain property no longer maps.

Alternative implementation — The default becomes null or the plain property no longer maps.

Distinguishing public observation — Remove only the `rating-score` entry. Both yield `["",ok]`.

Independent control — D10.3 · Remove only the `rating-score` entry. The missing field should leave the initialized property untouched.

Independent control — D10.3

- **parent** · finite original JVM · matched. {"return": "[\"\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)

### Challenge · D10.4

Both yield `[gold,ok]`. The new, unrelated key must leave the merged intent result unchanged.

Keep the intent document and add `score=[bronze]` under the Java spelling. Commons 3.5.0-20250516.105206-276 from setup.

Explicit alias precedence selects `rating-score`. On the parent the additional key is predicted to enable the previously skipped assignment.

Falsifier — The Java-name decoy supplants the alias or adding it changes the merged result.

Alternative implementation — The Java-name decoy supplants the alias or adding it changes the merged result.

Distinguishing public observation — Keep the intent document and add `score=[bronze]` under the Java spelling. Both yield `[gold,ok]`. The new, unrelated key must leave the merged intent result unchanged.

Independent control — D10.3 · Remove only the `rating-score` entry. The missing field should leave the initialized property untouched.

Independent control — D10.3

- **parent** · finite original JVM · matched. {"return": "[\"gold\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"gold\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)

### Variation · D10.5

Predict [null,ok] on the parent and ["",ok] on the landing.

Give only score=[bronze] and plain=[ok]. Omit rating-score and leave the source empty. Commons 3.5.0-20250516.105206-276 from setup.

The parent gates on score and then reads a missing alias as null. The landing checks the alias itself, so a Java-name decoy cannot erase the initialized value.

Falsifier — The decoy is assigned directly or the initializer is overwritten on the landing.

Alternative implementation — The decoy is assigned directly or the initializer is overwritten on the landing.

Distinguishing public observation — Give only score=[bronze] and plain=[ok]. Omit rating-score and leave the source empty. Predict [null,ok] on the parent and ["",ok] on the landing.

Independent control — D10.3 · Remove only the `rating-score` entry. The missing field should leave the initialized property untouched.

Independent control — D10.3

- **parent** · finite original JVM · matched. {"return": "[null, \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)
- **fix** · finite original JVM · unexpected difference. {"return": "[\"bronze\", \"ok\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json)

## Preservation and coverage

Registered controls include D10.3.

The finite observations recorded 1 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 40.3 minutes after submission.

[`20261215-023957-spring-05-data-obser-d10-2714da52` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d10-2714da52.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d10-2714da52/fresh-builds.json)

- fix spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d10-2714da52/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e. Shared MappingFixture.java from verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller in the same registration, compiled separately.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
