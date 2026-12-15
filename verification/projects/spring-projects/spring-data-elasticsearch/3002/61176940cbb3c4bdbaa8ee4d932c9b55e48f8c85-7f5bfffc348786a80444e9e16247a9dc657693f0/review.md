# Proof Workflow review

Spring Data Elasticsearch #3002 · Keep latitude and longitude independently parseable

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Use only the FORMAT locale in a fresh JVM. Check separators before parsing. The two named geohash cells do not settle other precisions or locales. Commons 3.4.0-20241115.090322-277 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `61176940cbb3`.** The original JVM observation was `{"return": "45,000000,135,000000 | tokens=4, rejected, restored=true"}`.

**Landed revision `7f5bfffc3487`.** The original JVM observation was `{"return": "45.000000,135.000000 | tokens=2, parsed=[45.0, 135.0], restored=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85...7f5bfffc348786a80444e9e16247a9dc657693f0) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3002) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D02.1

`45,000000,135,000000` → `45.000000,135.000000`.

German formatting locale and `z`. Commons 3.4.0-20241115.090322-277 from setup.

In the single-character grid, `z` selects the last longitude and latitude bins. Their lower edges are 135° and 45°. The public order is latitude first.

Falsifier — Multiple separators, switched axes or different component values on the merge.

Alternative implementation — Multiple separators, switched axes or different component values on the merge.

Distinguishing public observation — German formatting locale and `z`. `45,000000,135,000000` → `45.000000,135.000000`.

Independent control — D02.3 · Change only the formatting locale from German to US for `z`. The existing decimal-point convention stays interoperable.

Independent control — D02.3

- **parent** · finite original JVM · matched. {"return": "45,000000,135,000000 | tokens=4, rejected, restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "45.000000,135.000000 | tokens=2, parsed=[45.0, 135.0], restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)

### Variation · D02.2

`45,000000,-180,000000` → `45.000000,-180.000000`.

Change only the hash to `b`. Commons 3.4.0-20241115.090322-277 from setup.

This cell has the same latitude bin and the first longitude bin. Its west edge is −180°.

Falsifier — A missing sign, changed latitude or locale-sensitive merged output.

Alternative implementation — A missing sign, changed latitude or locale-sensitive merged output.

Distinguishing public observation — Change only the hash to `b`. `45,000000,-180,000000` → `45.000000,-180.000000`.

Independent control — D02.3 · Change only the formatting locale from German to US for `z`. The existing decimal-point convention stays interoperable.

Independent control — D02.3

- **parent** · finite original JVM · matched. {"return": "45,000000,-180,000000 | tokens=4, rejected, restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "45.000000,-180.000000 | tokens=2, parsed=[45.0, -180.0], restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)

### Control · D02.3

Both yield `45.000000,135.000000`.

Change only the formatting locale from German to US for `z`. Commons 3.4.0-20241115.090322-277 from setup.

The existing decimal-point convention stays interoperable.

Falsifier — The US representation changes on either side.

Alternative implementation — The US representation changes on either side.

Distinguishing public observation — Change only the formatting locale from German to US for `z`. Both yield `45.000000,135.000000`.

Independent control — D02.3 · Change only the formatting locale from German to US for `z`. The existing decimal-point convention stays interoperable.

Independent control — D02.3

- **parent** · finite original JVM · matched. {"return": "45.000000,135.000000 | tokens=2, parsed=[45.0, 135.0], restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "45.000000,135.000000 | tokens=2, parsed=[45.0, 135.0], restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)

### Challenge · D02.4

Four tokens rejected → two accepted, equal to `[getLat(),getLon()]` or `[45,135]`.

Feed the German `z` result to a consumer requiring exactly two numeric tokens, then compare values in order with `toPoint("z")`. Commons 3.4.0-20241115.090322-277 from setup.

The consumer validates arity and numeric meaning independently of display formatting.

Falsifier — The merged string has two tokens but cannot reconstruct the same ordered point.

Alternative implementation — The merged string has two tokens but cannot reconstruct the same ordered point.

Distinguishing public observation — Feed the German `z` result to a consumer requiring exactly two numeric tokens, then compare values in order with `toPoint("z")`. Four tokens rejected → two accepted, equal to `[getLat(),getLon()]` or `[45,135]`.

Independent control — D02.3 · Change only the formatting locale from German to US for `z`. The existing decimal-point convention stays interoperable.

Independent control — D02.3

- **parent** · finite original JVM · matched. {"return": "45,000000,135,000000 | tokens=4, rejected, restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)
- **fix** · finite original JVM · matched. {"return": "45.000000,135.000000 | tokens=2, parsed=[45.0, 135.0], matchesPoint=true, restored=true"} [Evidence](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/observations.json)

## Preservation and coverage

Registered controls include D02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.4 minutes after submission.

[`20261215-023957-spring-05-data-obser-d02-0a2e12c1` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d02-0a2e12c1.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/fresh-builds.json)

- fix spring-data-elasticsearch-5.4.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-5.4.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d02-0a2e12c1/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e.

[Job states, qualified conclusions and reproduction details](review.json)
