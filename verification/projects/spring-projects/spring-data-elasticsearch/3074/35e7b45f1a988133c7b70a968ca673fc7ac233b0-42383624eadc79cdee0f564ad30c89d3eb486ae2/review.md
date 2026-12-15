# Proof Workflow review

Spring Data Elasticsearch #3074 · Map both segments of a nested sort key

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `D05.5` · Predict `[title.raw ASC]` → `[title ASC]`. This would remove the selected subfield. The parent `35e7b45f1a98` returned `[title.raw ASC]`. The merge `42383624eadc` returned `[title ASC]`. [Claim](#remaining-defect--d055) · [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json) · candidate [`RC-5e04555af4`](../../../../../review-candidates.md#rc-5e04555af4)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Fresh Book and Author metadata. Read in-memory Sort.Order values. On the flagged history retain both first and second updates. The title.raw subfield is an index assumption. Commons 3.5.0-20250516.105206-276 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `35e7b45f1a98`.** The original JVM observation was `{"return": "[sortAuthor.sortName ASC, title DESC]"}`.

**Landed revision `42383624eadc`.** The original JVM observation was `{"return": "[sort_author.sort_name ASC, title DESC]"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/35e7b45f1a988133c7b70a968ca673fc7ac233b0...42383624eadc79cdee0f564ad30c89d3eb486ae2) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3074) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D05.1

`[sortAuthor.sortName ASC, title DESC]` → `[sort_author.sort_name ASC, title DESC]`.

Sort by `[sortAuthor.sortName ASC, title DESC]`. Commons 3.5.0-20250516.105206-276 from setup.

Each `@Field` supplies one stored segment. Title is the tie breaker.

Falsifier — One segment stays in Java spelling, the direction changes or title becomes primary.

Alternative implementation — One segment stays in Java spelling, the direction changes or title becomes primary.

Distinguishing public observation — Sort by `[sortAuthor.sortName ASC, title DESC]`. `[sortAuthor.sortName ASC, title DESC]` → `[sort_author.sort_name ASC, title DESC]`.

Independent control — D05.3 · Sort by `title DESC` alone. A field with no alias is already in stored spelling.

Independent control — D05.3

- **parent** · finite original JVM · matched. {"return": "[sortAuthor.sortName ASC, title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)
- **fix** · finite original JVM · matched. {"return": "[sort_author.sort_name ASC, title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)

### Variation · D05.2

`[title DESC, sortAuthor.sortName ASC]` → `[title DESC, sort_author.sort_name ASC]`.

Reverse only the order of the two keys. Commons 3.5.0-20250516.105206-276 from setup.

Switching precedence does not change either key’s identity or direction.

Falsifier — A key moves, disappears or maps only when first.

Alternative implementation — A key moves, disappears or maps only when first.

Distinguishing public observation — Reverse only the order of the two keys. `[title DESC, sortAuthor.sortName ASC]` → `[title DESC, sort_author.sort_name ASC]`.

Independent control — D05.3 · Sort by `title DESC` alone. A field with no alias is already in stored spelling.

Independent control — D05.3

- **parent** · finite original JVM · matched. {"return": "[title DESC, sortAuthor.sortName ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)
- **fix** · finite original JVM · matched. {"return": "[title DESC, sort_author.sort_name ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)

### Control · D05.3

Both expose `[title DESC]`.

Sort by `title DESC` alone. Commons 3.5.0-20250516.105206-276 from setup.

A field with no alias is already in stored spelling.

Falsifier — A changed property or direction.

Alternative implementation — A changed property or direction.

Distinguishing public observation — Sort by `title DESC` alone. Both expose `[title DESC]`.

Independent control — D05.3 · Sort by `title DESC` alone. A field with no alias is already in stored spelling.

Independent control — D05.3

- **parent** · finite original JVM · matched. {"return": "[title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)
- **fix** · finite original JVM · matched. {"return": "[title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)

### Challenge · D05.4

Each revision keeps its intent sequence, with ignore-case true and `NULLS_LAST` on the first order only.

On the intent query set `ignoreCase()` and `nullsLast()` on the first `Sort.Order`. Inspect both orders after a second `updateQuery`. Commons 3.5.0-20250516.105206-276 from setup.

Field translation should not alter comparison options. Reprocessing a converted query should be idempotent.

Falsifier — Correct field names paired with missing flags, or an order duplicated on the second call.

Alternative implementation — Correct field names paired with missing flags, or an order duplicated on the second call.

Distinguishing public observation — On the intent query set `ignoreCase()` and `nullsLast()` on the first `Sort.Order`. Inspect both orders after a second `updateQuery`. Each revision keeps its intent sequence, with ignore-case true and `NULLS_LAST` on the first order only.

Independent control — D05.3 · Sort by `title DESC` alone. A field with no alias is already in stored spelling.

Independent control — D05.3

- **parent** · finite original JVM · matched. {"return": "[sortAuthor.sortName ASC ignoreCase=true nulls=NULLS_LAST, title DESC ignoreCase=false nulls=NATIVE] then [sortAuthor.sortName ASC ignoreCase=true nulls=NULLS_LAST, title DESC ignoreCase=false nulls=NATIVE]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)
- **fix** · finite original JVM · matched. {"return": "[sort_author.sort_name ASC ignoreCase=true nulls=NULLS_LAST, title DESC ignoreCase=false nulls=NATIVE] then [sort_author.sort_name ASC ignoreCase=true nulls=NULLS_LAST, title DESC ignoreCase=false nulls=NATIVE]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)

### Remaining defect · D05.5

Predict `[title.raw ASC]` → `[title ASC]`. This would remove the selected subfield.

Request only `title.raw ASC` with `raw` defined in the index as a keyword subfield and no Java child beneath String `title`. Commons 3.5.0-20250516.105206-276 from setup.

Issue #3081 reports a related regression. The landed recursion returns the scalar field when there is no nested entity.

Falsifier — The merged converter retains the complete `title.raw` key.

Alternative implementation — The merged converter retains the complete `title.raw` key.

Distinguishing public observation — Request only `title.raw ASC` with `raw` defined in the index as a keyword subfield and no Java child beneath String `title`. Predict `[title.raw ASC]` → `[title ASC]`. This would remove the selected subfield.

Independent control — D05.3 · Sort by `title DESC` alone. A field with no alias is already in stored spelling.

Independent control — D05.3

- **parent** · finite original JVM · matched. {"return": "[title.raw ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)
- **fix** · finite original JVM · matched. {"return": "[title ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/observations.json)

## Preservation and coverage

Registered controls include D05.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.5 minutes after submission.

[`20261215-023957-spring-05-data-obser-d05-8ed08d89` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d05-8ed08d89.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/fresh-builds.json)

- fix spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d05-8ed08d89/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
