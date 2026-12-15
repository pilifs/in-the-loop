# Proof Workflow review

Spring Data Elasticsearch #2975 · Exclude a multi-field’s stored name while retaining its index mapping

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Read JSON pointers within the same generated tree. Distinguish missing paths from nulls and empty arrays. No assertion about cluster behavior. Commons 3.4.0-20241115.090322-277 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `81eb16798156`.** The original JVM observation was `{"return": "excludes=absent"}`.

**Landed revision `555b5702467a`.** The original JVM observation was `{"return": "excludes=[\"display\"]"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/81eb1679815648a5f69016c4c831bb090b976bfb...555b5702467a904ecd40bac486d3ba4bdb71a744) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/2975) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D09.1

Absent → exactly `[display]`.

Build the single-field mapping and read `_source.excludes`. Commons 3.4.0-20241115.090322-277 from setup.

Only the main field is a source member and its stored name is `display`.

Falsifier — The merged list is missing or contains the Java name or an inner-field path.

Alternative implementation — The merged list is missing or contains the Java name or an inner-field path.

Distinguishing public observation — Build the single-field mapping and read `_source.excludes`. Absent → exactly `[display]`.

Independent control — D09.3 · Use a plain `@Field` with the same name, type and true flag in place of the multi-field. A direct field already supports exclusion.

Independent control — D09.3

- **parent** · finite original JVM · matched. {"return": "excludes=absent"} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)
- **fix** · finite original JVM · matched. {"return": "excludes=[\"display\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)

### Variation · D09.2

Both omit `_source.excludes`.

Change only `excludeFromSource` to false on an otherwise identical class. Commons 3.4.0-20241115.090322-277 from setup.

Without an exclusion request there are no paths to suppress.

Falsifier — An exclusion is emitted on either revision.

Alternative implementation — An exclusion is emitted on either revision.

Distinguishing public observation — Change only `excludeFromSource` to false on an otherwise identical class. Both omit `_source.excludes`.

Independent control — D09.3 · Use a plain `@Field` with the same name, type and true flag in place of the multi-field. A direct field already supports exclusion.

Independent control — D09.3

- **parent** · finite original JVM · matched. {"return": "excludes=absent"} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)
- **fix** · finite original JVM · matched. {"return": "excludes=absent"} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)

### Control · D09.3

Both yield exactly `[display]`.

Use a plain `@Field` with the same name, type and true flag in place of the multi-field. Commons 3.4.0-20241115.090322-277 from setup.

A direct field already supports exclusion.

Falsifier — The direct field stops contributing its alias or contributes it twice.

Alternative implementation — The direct field stops contributing its alias or contributes it twice.

Distinguishing public observation — Use a plain `@Field` with the same name, type and true flag in place of the multi-field. Both yield exactly `[display]`.

Independent control — D09.3 · Use a plain `@Field` with the same name, type and true flag in place of the multi-field. A direct field already supports exclusion.

Independent control — D09.3

- **parent** · finite original JVM · matched. {"return": "excludes=[\"display\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)
- **fix** · finite original JVM · matched. {"return": "excludes=[\"display\"]"} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)

### Challenge · D09.4

Both yield `[text,keyword]`, while the exclusion changes as in the intent.

For the intent class inspect `properties.display.type` and `properties.display.fields.keyword.type` in the same returned tree. Commons 3.4.0-20241115.090322-277 from setup.

A source exclusion affects stored source independently of the indexed field definitions.

Falsifier — The new exclusion is present but either searchable field definition disappears.

Alternative implementation — The new exclusion is present but either searchable field definition disappears.

Distinguishing public observation — For the intent class inspect `properties.display.type` and `properties.display.fields.keyword.type` in the same returned tree. Both yield `[text,keyword]`, while the exclusion changes as in the intent.

Independent control — D09.3 · Use a plain `@Field` with the same name, type and true flag in place of the multi-field. A direct field already supports exclusion.

Independent control — D09.3

- **parent** · finite original JVM · matched. {"return": "excludes=absent, type=\"text\", child=\"keyword\""} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)
- **fix** · finite original JVM · matched. {"return": "excludes=[\"display\"], type=\"text\", child=\"keyword\""} [Evidence](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/observations.json)

## Preservation and coverage

Registered controls include D09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 40.4 minutes after submission.

[`20261215-023957-spring-05-data-obser-d09-bdcc2554` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d09-bdcc2554.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/fresh-builds.json)

- fix spring-data-elasticsearch-5.4.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.4.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d09-bdcc2554/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e. Shared MappingFixture.java from verification/projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/caller in the same registration, compiled separately.

[Job states, qualified conclusions and reproduction details](review.json)
