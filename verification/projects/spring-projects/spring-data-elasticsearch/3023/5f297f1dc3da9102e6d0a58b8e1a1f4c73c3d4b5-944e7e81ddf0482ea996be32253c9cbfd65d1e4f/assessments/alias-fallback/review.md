# Proof Workflow review

Spring Data Elasticsearch #3023 · Trace the Java-name fallback when the script alias is missing

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** This follow-up was registered after D10.5. The two Java beans are independent. Getter values alone cannot establish how many writes occurred. No scripts ran.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- When rating-score is absent, should a property annotated @ScriptedField(name="rating-score") keep a value mapped from a separate field called score, or does an explicit script alias exclude that fallback?

**Parent `5f297f1dc3da`.** The original JVM observation was `{"return": "contains=false, get=[bronze], ordinary=\"bronze\", scripted=null, plain=\"ok\""}`.

**Landed revision `944e7e81ddf0`.** The original JVM observation was `{"return": "contains=false, get=[bronze], ordinary=\"bronze\", scripted=\"bronze\", plain=\"ok\""}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5...944e7e81ddf0482ea996be32253c9cbfd65d1e4f) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3023) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D10.F1

Expect the ordinary reader to set bronze on both sides. The scripted value changes from null to bronze.

Read a Java-name field only, with no score in the source.

The document adapter falls back to fields, but the parent checks the Java spelling before reading an absent alias.

Falsifier — A missing ordinary value or a landing that clears the initial read.

Alternative implementation — A missing ordinary value or a landing that clears the initial read.

Distinguishing public observation — Read a Java-name field only, with no score in the source. Expect the ordinary reader to set bronze on both sides. The scripted value changes from null to bronze.

Independent control — D10.F3 · No source or fields entry can supply a score.

Independent control — D10.F3

- **parent** · finite original JVM · matched. {"return": "contains=false, get=[bronze], ordinary=\"bronze\", scripted=null, plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)
- **fix** · finite original JVM · matched. {"return": "contains=false, get=[bronze], ordinary=\"bronze\", scripted=\"bronze\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)

### Variation · D10.F2

Ordinary value copper on both. Scripted null then copper.

Change only the fallback value to copper.

Changing the payload alone identifies the source of the later value.

Falsifier — A stale bronze value or a change in the unrelated property.

Alternative implementation — A stale bronze value or a change in the unrelated property.

Distinguishing public observation — Change only the fallback value to copper. Ordinary value copper on both. Scripted null then copper.

Independent control — D10.F3 · No source or fields entry can supply a score.

Independent control — D10.F3

- **parent** · finite original JVM · matched. {"return": "contains=false, get=[copper], ordinary=\"copper\", scripted=null, plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)
- **fix** · finite original JVM · matched. {"return": "contains=false, get=[copper], ordinary=\"copper\", scripted=\"copper\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)

### Control · D10.F3

Both initializers remain empty and plain is ok.

Supply neither score nor rating-score anywhere.

No source or fields entry can supply a score.

Falsifier — An initializer is cleared or a score appears.

Alternative implementation — An initializer is cleared or a score appears.

Distinguishing public observation — Supply neither score nor rating-score anywhere. Both initializers remain empty and plain is ok.

Independent control — D10.F3 · No source or fields entry can supply a score.

Independent control — D10.F3

- **parent** · finite original JVM · matched. {"return": "contains=false, get=null, ordinary=\"\", scripted=\"\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)
- **fix** · finite original JVM · matched. {"return": "contains=false, get=null, ordinary=\"\", scripted=\"\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)

### Challenge · D10.F4

Direct and ordinary lookups select silver. Scripted null then silver.

Add a score of silver to the source while keeping score=[bronze] in the fields.

The adapter gives the source priority over the fields map.

Falsifier — The script property retains bronze while the ordinary property reads silver.

Alternative implementation — The script property retains bronze while the ordinary property reads silver.

Distinguishing public observation — Add a score of silver to the source while keeping score=[bronze] in the fields. Direct and ordinary lookups select silver. Scripted null then silver.

Independent control — D10.F3 · No source or fields entry can supply a score.

Independent control — D10.F3

- **parent** · finite original JVM · matched. {"return": "contains=true, get=silver, ordinary=\"silver\", scripted=null, plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)
- **fix** · finite original JVM · matched. {"return": "contains=true, get=silver, ordinary=\"silver\", scripted=\"silver\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)

### Control · D10.F5

Ordinary bronze and scripted gold on both.

Supply both field spellings on an empty source.

Both the old and new guards are true, so explicit alias assignment wins on both.

Falsifier — The Java spelling wins over a present alias.

Alternative implementation — The Java spelling wins over a present alias.

Distinguishing public observation — Supply both field spellings on an empty source. Ordinary bronze and scripted gold on both.

Independent control — D10.F5 · Both the old and new guards are true, so explicit alias assignment wins on both.

Independent control — D10.F5

- **parent** · finite original JVM · matched. {"return": "contains=false, get=[bronze], ordinary=\"bronze\", scripted=\"gold\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)
- **fix** · finite original JVM · matched. {"return": "contains=false, get=[bronze], ordinary=\"bronze\", scripted=\"gold\", plain=\"ok\""} [Evidence](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json)

## Preservation and coverage

Registered controls include D10.F3, D10.F5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 4.2 minutes after submission.

[`20261215-032603-spring-05-data-contr-d10-8c6bf329` job specification](../../../../../../../jobs/2026/12/15/20261215-032603-spring-05-data-contr-d10-8c6bf329.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/fresh-builds.json)

- fix spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/execution.json)

D10.5 was refuted on the landing in job 20261215-023957-spring-05-data-obser-d10-2714da52. The extra histories follow that observation. The original prediction is unchanged. Retain the same converter initializer at verification/projects/spring-projects/spring-data-elasticsearch/3023/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5-944e7e81ddf0482ea996be32253c9cbfd65d1e4f/public/caller/MappingFixture.java from a24b4abf16cb.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
