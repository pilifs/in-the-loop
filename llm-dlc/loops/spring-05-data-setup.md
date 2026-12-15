# Setup for spring-05-data

The setup agent (Claude Opus 5.5) set up [`spring-05-data.md`](spring-05-data.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters, and it registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in [`verification/setups/spring-05-data/`](../../verification/setups/spring-05-data/).

The case labels `D01`–`D10` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Build | Tests run |
|---|---|---|---|---|---|
| D01 | #2859 | `7a8a9a15` | `205d74b6` | Maven wrapper 3.9.6, JDK 21; SDE 5.3.0-SNAPSHOT, Commons 3.3.0-SNAPSHOT | none landed: names `CriteriaQueryMappingUnitTests` |
| D02 | #3002 | `61176940` | `7f5bfffc` | Maven 3.9.9, JDK 21; 5.4.0-SNAPSHOT, Commons 3.4.0-SNAPSHOT | none (level `builds`) |
| D03 | #3088 | `95059b32` | `0e5af905` | Maven 3.9.9, JDK 21; 5.5.0-SNAPSHOT, Commons 3.5.0-SNAPSHOT | `CriteriaQueryMappingUnitTests` |
| D04 | #3172 | `9aa65560` | `c0dd082f` | Maven 3.9.11, JDK 21; 6.0.0-SNAPSHOT, Commons 4.0.0-SNAPSHOT | `CriteriaTest`, `CriteriaQueryMappingUnitTests` |
| D05 | #3074 | `35e7b45f` | `42383624` | Maven 3.9.9, JDK 21; 5.5.0-SNAPSHOT | landed test is integration-only: names `MappingElasticsearchConverterUnitTests` |
| D06 | #3082 | `2366f67b` | `1ae6301c` | Maven 3.9.9, JDK 21; 5.5.0-SNAPSHOT | as D05 |
| D07 | #3206 | `e31b6676` | `69746441` | Maven 3.9.11, JDK 21; 6.1.0-SNAPSHOT, Commons 4.1.0-SNAPSHOT | `UpdateQueryTest` |
| D08 | #3337 | `cc7bd2b7` | `cd1bd524` | Maven 3.9.16, JDK 21; 6.2.0-SNAPSHOT, Commons 4.2.0-SNAPSHOT | `ElasticsearchDateConverterUnitTests` |
| D09 | #2975 | `81eb1679` | `555b5702` | Maven 3.9.8, JDK 21; 5.4.0-SNAPSHOT | `MappingBuilderUnitTests` |
| D10 | #3023 | `5f297f1d` | `944e7e81` | Maven 3.9.9, JDK 21; 5.5.0-SNAPSHOT | `MappingElasticsearchConverterUnitTests` |

## What was asked

There is one request for the ten cases ([`request.json`](../../verification/setups/spring-05-data/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. This machine had no
  mirror of spring-data-elasticsearch. The first pin job (`pinNetwork: fetch`) brought the 20 commits from github.com into
  the canonical mirror under `/srv/in-the-loop/proof-data/projects/github.com/spring-projects/spring-data-elasticsearch/`.
- **One task per case from the task template, `landed-tests`,** with `runtime: true`: the build keeps the runtime
  closure of the single `spring-data-elasticsearch` module, from which a domain agent takes the class path of the
  brief's independently compiled caller (`python3 jobs/classpath.py write RECEIPT --module .`). The level is
  `tests-run` for every case except D02, which is at `builds`.
- **Toolchain:** `expand` read it from each pin. Each pin builds with its own Maven wrapper (3.9.6 to 3.9.16) on Temurin 21.0.13. No build
  profile for spring-data-elasticsearch existed, and no case has a setting of its own.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, and repo.spring.io's
  milestone and snapshot repositories (the two the POMs name), behind a Maven door.
- **Keys:** the folder that the S01–S50 Spring Boot setup retained. In the lock, 18 of the 20 revisions are verified against
  GitHub's web-flow key (`B5690EEEBB952194`). Two are signed by keys that are not in that folder (`55BC6374BAA9D973` and
  `E6054036D0C37A4B`). They are pinned by commit id alone, and no key was looked up.

## What was decided

The judgment calls are in the record below. In short:

- No routing index and no comparison registration. The brief has no `.routing.json` sibling and names no Proof
  Workflow plan. Its comparison index lists one runtime subject and the route `build-proof` for all ten cases.
- D05 and D06 changed only `RepositoryPartQueryIntegrationTests`, an abstract class tagged `integration-test`. The POM's
  default test execution excludes that tag, and its subclasses need a running Elasticsearch, which the brief
  excludes. Both cases therefore run `MappingElasticsearchConverterUnitTests` instead. These tests show that the converter builds and runs on each side. They are not a regression test of the change.
- D01 changed `SimpleField` and no test. It names `CriteriaQueryMappingUnitTests`, which exists at both pins, as neighbouring evidence.
  D02 changed `Geohash` and no test, and no unit test at either pin uses `Geohash`, so D02 stays at `builds`.
- JDK 21 is the template's choice. The Spring Data parent POMs are remote SNAPSHOTs, so nothing on this machine
  shows a toolchain requirement beyond what `expand` found.

## What came back

The first resolution round is running (batch `spring-05-data`). This section is filled in when it settles.
