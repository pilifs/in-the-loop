# Proof Workflow review

Spring Data Elasticsearch #3082 · Preserve an index-only suffix on a mapped sort

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `D06.6` · The desired key is sort_author.variant.sortName. Predict truncation to sort_author.variant on the parent and an incorrect alias sort_author.variant.sort_name on the landing. The parent `2366f67bba24` returned `[sort_author.variant ASC]`. The merge `1ae6301c2f7a` returned `[sort_author.variant.sort_name ASC]`. [Claim](#remaining-defect--d066) · [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json) · candidate [`RC-17e5939e0e`](../../../../../review-candidates.md#rc-17e5939e0e)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Book and Author metadata only. Treat additional index segments as opaque after leaving the Java model. D06.5–6 probe a scalar and an unmapped object. No server-side sorting. Commons 3.5.0-20250516.105206-276 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- For an index-only object below a mapped property, must the converter preserve every remaining path segment literally once Java metadata runs out? D06.6 distinguishes that contract from continuing alias lookup in the last known Java entity.

**Parent `2366f67bba24`.** The original JVM observation was `{"return": "[sort_author.sort_name ASC, title DESC]"}`.

**Landed revision `1ae6301c2f7a`.** The original JVM observation was `{"return": "[sort_author.sort_name.raw ASC, title DESC]"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/2366f67bba249cdaa540ef98de8932997d0b4361...1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3082) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D06.1

`[sort_author.sort_name ASC, title DESC]` → `[sort_author.sort_name.raw ASC, title DESC]`.

Sort by `[sortAuthor.sortName.raw ASC, title DESC]`. Commons 3.5.0-20250516.105206-276 from setup.

The first two segments have explicit aliases. The third names an index subfield outside the Java model.

Falsifier — An unconverted prefix, a missing suffix or altered precedence.

Alternative implementation — An unconverted prefix, a missing suffix or altered precedence.

Distinguishing public observation — Sort by `[sortAuthor.sortName.raw ASC, title DESC]`. `[sort_author.sort_name ASC, title DESC]` → `[sort_author.sort_name.raw ASC, title DESC]`.

Independent control — D06.3 · Omit `.raw` from the intent sort. The #3074 behavior for completely mapped paths remains necessary.

Independent control — D06.3

- **parent** · finite original JVM · matched. {"return": "[sort_author.sort_name ASC, title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[sort_author.sort_name.raw ASC, title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)

### Variation · D06.2

`[title DESC, sort_author.sort_name ASC]` → `[title DESC, sort_author.sort_name.raw ASC]`.

Reverse only the two orders. Commons 3.5.0-20250516.105206-276 from setup.

The subfield belongs to the same order regardless of priority.

Falsifier — The suffix survives only in primary position or direction follows position.

Alternative implementation — The suffix survives only in primary position or direction follows position.

Distinguishing public observation — Reverse only the two orders. `[title DESC, sort_author.sort_name ASC]` → `[title DESC, sort_author.sort_name.raw ASC]`.

Independent control — D06.3 · Omit `.raw` from the intent sort. The #3074 behavior for completely mapped paths remains necessary.

Independent control — D06.3

- **parent** · finite original JVM · matched. {"return": "[title DESC, sort_author.sort_name ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[title DESC, sort_author.sort_name.raw ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)

### Control · D06.3

Both give `[sort_author.sort_name ASC, title DESC]`.

Omit `.raw` from the intent sort. Commons 3.5.0-20250516.105206-276 from setup.

The #3074 behavior for completely mapped paths remains necessary.

Falsifier — A mapped segment disappears or the converter adds a suffix.

Alternative implementation — A mapped segment disappears or the converter adds a suffix.

Distinguishing public observation — Omit `.raw` from the intent sort. Both give `[sort_author.sort_name ASC, title DESC]`.

Independent control — D06.3 · Omit `.raw` from the intent sort. The #3074 behavior for completely mapped paths remains necessary.

Independent control — D06.3

- **parent** · finite original JVM · matched. {"return": "[sort_author.sort_name ASC, title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[sort_author.sort_name ASC, title DESC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)

### Challenge · D06.4

Parent gives `[sort_author.sort_name DESC, sort_author.sort_name ASC]`. Merge gives `[sort_author.sort_name.folded DESC, sort_author.sort_name.raw ASC]`.

Use two distinct subfields on the same leaf. Sort by `[sortAuthor.sortName.folded DESC, sortAuthor.sortName.raw ASC]`. Commons 3.5.0-20250516.105206-276 from setup.

Two index-only names must remain distinct under one shared prefix.

Falsifier — The merged path is correct for one key but both keys collapse or exchange suffixes.

Alternative implementation — The merged path is correct for one key but both keys collapse or exchange suffixes.

Distinguishing public observation — Use two distinct subfields on the same leaf. Sort by `[sortAuthor.sortName.folded DESC, sortAuthor.sortName.raw ASC]`. Parent gives `[sort_author.sort_name DESC, sort_author.sort_name ASC]`. Merge gives `[sort_author.sort_name.folded DESC, sort_author.sort_name.raw ASC]`.

Independent control — D06.3 · Omit `.raw` from the intent sort. The #3074 behavior for completely mapped paths remains necessary.

Independent control — D06.3

- **parent** · finite original JVM · matched. {"return": "[sort_author.sort_name DESC, sort_author.sort_name ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[sort_author.sort_name.folded DESC, sort_author.sort_name.raw ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)

### Variation · D06.5

Expect title ASC on the parent and title.raw ASC on the landing.

Use only title.raw ASC, with a keyword subfield defined in the index below the scalar title. Commons 3.5.0-20250516.105206-276 from setup.

There is no Java entity beneath title. The final raw segment has no alias and must stay in the key.

Falsifier — The converter still truncates a scalar suffix or changes direction.

Alternative implementation — The converter still truncates a scalar suffix or changes direction.

Distinguishing public observation — Use only title.raw ASC, with a keyword subfield defined in the index below the scalar title. Expect title ASC on the parent and title.raw ASC on the landing.

Independent control — D06.3 · Omit `.raw` from the intent sort. The #3074 behavior for completely mapped paths remains necessary.

Independent control — D06.3

- **parent** · finite original JVM · matched. {"return": "[title ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[title.raw ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)

### Remaining defect · D06.6

The desired key is sort_author.variant.sortName. Predict truncation to sort_author.variant on the parent and an incorrect alias sort_author.variant.sort_name on the landing.

Map sortAuthor.variant.sortName ASC. Under sort_author the index alone defines object variant with literal leaf sortName. Author has no variant property. Commons 3.5.0-20250516.105206-276 from setup.

The nested field belongs to variant. After an unknown segment the loop keeps Author as its current entity, so it may apply the alias of an unrelated sibling.

Falsifier — The landing keeps the literal sortName after variant, or the converter stops elsewhere.

Alternative implementation — The landing keeps the literal sortName after variant, or the converter stops elsewhere.

Distinguishing public observation — Map sortAuthor.variant.sortName ASC. Under sort_author the index alone defines object variant with literal leaf sortName. Author has no variant property. The desired key is sort_author.variant.sortName. Predict truncation to sort_author.variant on the parent and an incorrect alias sort_author.variant.sort_name on the landing.

Independent control — D06.3 · Omit `.raw` from the intent sort. The #3074 behavior for completely mapped paths remains necessary.

Independent control — D06.3

- **parent** · finite original JVM · matched. {"return": "[sort_author.variant ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)
- **fix** · finite original JVM · matched. {"return": "[sort_author.variant.sort_name ASC]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json)

## Preservation and coverage

Registered controls include D06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.6 minutes after submission.

[`20261215-023957-spring-05-data-obser-d06-b1975f6c` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d06-b1975f6c.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/fresh-builds.json)

- fix spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e. Shared PublicCaller.java and MappingFixture.java from verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller in the same registration, compiled separately.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
