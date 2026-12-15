# Proof Workflow review

Spring Data Elasticsearch #3088 · Retain both distinct alternatives in a criteria group

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Observe the public OR group before conversion. Rebuild each ordered branch with and(Criteria). No request serialization or server matching. Commons 3.5.0-20250516.105206-276 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `95059b328228`.** The original JVM observation was `{"return": "size=1, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao, equals=true/true, hashContract=true"}`.

**Landed revision `0e5af905818c`.** The original JVM observation was `{"return": "size=2, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao | [third, fourth] 1*EXISTS/1*EQUALS=hi, equals=false/false, hashContract=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/95059b328228c6887f934aa4f1b2bf1e9b50fdb8...0e5af905818ca852c377c0aa576e56516b713dac) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3088) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D03.1

One branch `[ciao]` → two `[ciao,hi]`. Each retained chain has fields `[third,fourth]`.

Insert `ciao` then `hi`. Commons 3.5.0-20250516.105206-276 from setup.

Both alternatives accept distinct values. The linked set preserves first insertion order.

Falsifier — A missing or reordered branch, or loss of its second condition.

Alternative implementation — A missing or reordered branch, or loss of its second condition.

Distinguishing public observation — Insert `ciao` then `hi`. One branch `[ciao]` → two `[ciao,hi]`. Each retained chain has fields `[third,fourth]`.

Independent control — D03.3 · Insert two separately built branches with `v=ciao`. An exact duplicate contributes no new alternative.

Independent control — D03.3

- **parent** · finite original JVM · matched. {"return": "size=1, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao, equals=true/true, hashContract=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao | [third, fourth] 1*EXISTS/1*EQUALS=hi, equals=false/false, hashContract=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)

### Variation · D03.2

`[hi]` → `[hi,ciao]` with the same field order per branch.

Reverse only insertion order. Commons 3.5.0-20250516.105206-276 from setup.

A first-wins collision keeps whichever value arrived first. Distinct alternatives must both survive on the merge.

Falsifier — The merged readback drops the later value or sorts the branches.

Alternative implementation — The merged readback drops the later value or sorts the branches.

Distinguishing public observation — Reverse only insertion order. `[hi]` → `[hi,ciao]` with the same field order per branch.

Independent control — D03.3 · Insert two separately built branches with `v=ciao`. An exact duplicate contributes no new alternative.

Independent control — D03.3

- **parent** · finite original JVM · matched. {"return": "size=1, kept=[third, fourth] 1*EXISTS/1*EQUALS=hi, equals=true/true, hashContract=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2, kept=[third, fourth] 1*EXISTS/1*EQUALS=hi | [third, fourth] 1*EXISTS/1*EQUALS=ciao, equals=false/false, hashContract=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)

### Control · D03.3

Both expose just `[ciao]` and the equal branches have equal hash codes.

Insert two separately built branches with `v=ciao`. Commons 3.5.0-20250516.105206-276 from setup.

An exact duplicate contributes no new alternative.

Falsifier — Both copies survive or the two equal branches hash differently.

Alternative implementation — Both copies survive or the two equal branches hash differently.

Distinguishing public observation — Insert two separately built branches with `v=ciao`. Both expose just `[ciao]` and the equal branches have equal hash codes.

Independent control — D03.3 · Insert two separately built branches with `v=ciao`. An exact duplicate contributes no new alternative.

Independent control — D03.3

- **parent** · finite original JVM · matched. {"return": "size=1, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao, equals=true/true, hashContract=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=1, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao, equals=true/true, hashContract=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)

### Challenge · D03.4

`[true,true]` → `[false,true]`.

Build a group containing only `ciao`. Test `getSubCriteria().contains(freshHi)` then `.contains(freshCiao)`. Commons 3.5.0-20250516.105206-276 from setup.

A consumer must be able to distinguish membership from matching only the first predicate.

Falsifier — Merged membership accepts the absent alternative or rejects the independently rebuilt one.

Alternative implementation — Merged membership accepts the absent alternative or rejects the independently rebuilt one.

Distinguishing public observation — Build a group containing only `ciao`. Test `getSubCriteria().contains(freshHi)` then `.contains(freshCiao)`. `[true,true]` → `[false,true]`.

Independent control — D03.3 · Insert two separately built branches with `v=ciao`. An exact duplicate contributes no new alternative.

Independent control — D03.3

- **parent** · finite original JVM · matched. {"return": "contains=true/true, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)
- **fix** · finite original JVM · matched. {"return": "contains=false/true, kept=[third, fourth] 1*EXISTS/1*EQUALS=ciao"} [Evidence](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/observations.json)

## Preservation and coverage

Registered controls include D03.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.4 minutes after submission.

[`20261215-023957-spring-05-data-obser-d03-1b00ec20` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d03-1b00ec20.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/fresh-builds.json)

- fix spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.5.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d03-1b00ec20/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e.

[Job states, qualified conclusions and reproduction details](review.json)
