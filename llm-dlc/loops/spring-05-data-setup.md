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
| D04 | #3172 | `9aa65560` | `c0dd082f` | Maven 3.9.11, JDK 21; 6.0.0-SNAPSHOT, parent and Commons 4.0.0-SNAPSHOT **rebuilt** (a reconstruction) | `CriteriaTest`, `CriteriaQueryMappingUnitTests` |
| D05 | #3074 | `35e7b45f` | `42383624` | Maven 3.9.9, JDK 21; 5.5.0-SNAPSHOT | landed test is integration-only: names `MappingElasticsearchConverterUnitTests` |
| D06 | #3082 | `2366f67b` | `1ae6301c` | Maven 3.9.9, JDK 21; 5.5.0-SNAPSHOT | as D05 |
| D07 | #3206 | `e31b6676` | `69746441` | Maven 3.9.11, JDK 21; 6.1.0-SNAPSHOT, Commons 4.1.0-SNAPSHOT | `UpdateQueryTest` |
| D08 | #3337 | `cc7bd2b7` | `cd1bd524` | Maven 3.9.16, JDK 21; 6.2.0-SNAPSHOT, parent and Commons 4.2.0-SNAPSHOT **rebuilt** (a reconstruction) | `ElasticsearchDateConverterUnitTests` |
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

**First round (resolution jobs `20261215-010323-resolve-*`).** Eight tasks are ready: D01, D03, D05, D06, D07, D09 and
D10 at `tests-run`, and D02 at `builds`. Every Spring Data parent and Commons SNAPSHOT came from repo.spring.io's
snapshot repository as the **last build of that version**, pinned in each receipt by its timestamp. These are
3.3.0-20240516 (D01), 3.4.0-20241115 (D02, D09), 3.5.0-20250515/16 (D03, D05, D06, D10) and 4.1.0-20260609 (D07).
Each is about one to six months later than its fix. No source outside the machine's list was asked, and no receipt
carries a warning.

D04 and D08 were withheld at the consumer stage, with the outcome `zero-tests`:

- **D04:** the only 4.0.0-SNAPSHOT builds still served are from 2025-11-14, two months after the fix. Neither pin
  compiles against them, because `TypeInformation` and `ReactiveWrappers` are no longer in
  `org.springframework.data.util` and `org.jetbrains.annotations` is no longer brought in.
- **D08:** both sides compiled against the 4.2.0-SNAPSHOT builds of 2026-11-13/17. That parent manages surefire
  3.6.1, which the pin's own Develocity Maven extension cannot drive (`SurefireMojo#generateTestClasspath` not
  found), so no test ran.

**Second round.** Following the skill's step 4, D04 and D08 rebuilt `spring-data-build` and
`spring-data-commons` from github.com/spring-projects, an allowed source. The pin job chose the last commit on
`main` at or before each fix that states the version:

- **D04:** build `e357e6ad`, Commons `44f0f318`.
- **D08:** build `bea433ee`, Commons `bd0ccbb5`.

Their signing keys are not among the batch's keys, so they are pinned by commit id. Both rebuilds passed (jobs
`…-d04-rebuilt-inputs-e8eef269` and `…-d08-rebuilt-inputs-4fd70476`). On the rebuilt trees, D04's `landed-tests`
is ready at `tests-run` with 23 tests executed (`CriteriaTest` and `CriteriaQueryMappingUnitTests`), and D08's with
264 (`ElasticsearchDateConverterUnitTests`). Both sides of each case built against one rebuilt tree, which is a
reconstruction and not the bytes Spring published. The brief calls a missing historical snapshot a setup stop, and
every claim of D04 and D08 carries that condition (J7, J8).

**Where it ends.** All twelve tasks are ready: ten `landed-tests` and the two rebuilds. Nothing is withheld. No
source outside the machine's list was asked, and no signature failed. Four rebuild revisions and two
spring-data-elasticsearch revisions are pinned by commit id alone, because their keys are not among the batch's.

Two settings stay at case level, so the record warns about them until someone acts:

- The rebuild repositories of D04 and D08 are proposed for the spring-data-elasticsearch profile in
  [`profile-proposal.json`](../../verification/setups/spring-05-data/profile-proposal.json). It is for the
  product phase to promote.
- The test classes named for D01, D05 and D06 stay in their cases (J10).

## Setup record

Written by `jobs/setup.py record` from `verification/setups/spring-05-data/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- D01: landed-tests at `tests-run` (parent `7a8a9a15f12a43ebf28a40f2ec389cb6350ad401`, fix `205d74b6dbdfc640c212d3421ef31bf47e278401`), https://github.com/spring-projects/spring-data-elasticsearch/pull/2859
- D02: landed-tests at `builds` (parent `61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85`, fix `7f5bfffc348786a80444e9e16247a9dc657693f0`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3002
- D03: landed-tests at `tests-run` (parent `95059b328228c6887f934aa4f1b2bf1e9b50fdb8`, fix `0e5af905818ca852c377c0aa576e56516b713dac`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3088
- D04: landed-tests at `tests-run` (parent `9aa65560cc9e4c865c6f5ddc4d11170424917a8f`, fix `c0dd082f4e28a2cf13ee656f11036946e9d5c8bc`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3172
- D04: rebuilt-inputs at `builds` (parent `9aa65560cc9e4c865c6f5ddc4d11170424917a8f`, fix `c0dd082f4e28a2cf13ee656f11036946e9d5c8bc`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3172
- D05: landed-tests at `tests-run` (parent `35e7b45f1a988133c7b70a968ca673fc7ac233b0`, fix `42383624eadc79cdee0f564ad30c89d3eb486ae2`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3074
- D06: landed-tests at `tests-run` (parent `2366f67bba249cdaa540ef98de8932997d0b4361`, fix `1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3082
- D07: landed-tests at `tests-run` (parent `e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f`, fix `69746441e1341434d0a795b568ff205c25f652f1`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3206
- D08: landed-tests at `tests-run` (parent `cc7bd2b729efbe05092fff16e91ef94feccdd189`, fix `cd1bd5246635e01033a37b3bd6d5ffadd25deba9`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3337
- D08: rebuilt-inputs at `builds` (parent `cc7bd2b729efbe05092fff16e91ef94feccdd189`, fix `cd1bd5246635e01033a37b3bd6d5ffadd25deba9`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3337
- D09: landed-tests at `tests-run` (parent `81eb1679815648a5f69016c4c831bb090b976bfb`, fix `555b5702467a904ecd40bac486d3ba4bdb71a744`), https://github.com/spring-projects/spring-data-elasticsearch/pull/2975
- D10: landed-tests at `tests-run` (parent `5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5`, fix `944e7e81ddf0482ea996be32253c9cbfd65d1e4f`), https://github.com/spring-projects/spring-data-elasticsearch/pull/3023
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/spring-05-data/request.json`, asked by the setup agent of llm-dlc/loops/spring-05-data.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/spring-05-data/input-lock.json` (pinned, 36 entries).

### What is ready, at which level, by which receipt

- D01: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/2129c07961180caaff7a017ff7d7458bbc5fa44f39470a028c2b3b8f7b61eddf.json` (1 fetch run and 1 offline run(s), 20 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@205d74b6dbdfc640c212d3421ef31bf47e278401`, `revision:spring-data-elasticsearch@7a8a9a15f12a43ebf28a40f2ec389cb6350ad401`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.6-a6d71699f54c76ee`. Job `20261215-005647-spring-05-data-d01-landed-tests-2d4d82b0`: passed.
- D02: landed-tests at `builds`, by receipt `verification/readiness/receipts/3ec7efccd615b1608cd02bbf23fa0eb5e11784d58a0ffff19879a420fc3456a6.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-data-elasticsearch@61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85`, `revision:spring-data-elasticsearch@7f5bfffc348786a80444e9e16247a9dc657693f0`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.9-77225ee39ca21e31`. Job `20261215-005647-spring-05-data-d02-landed-tests-dfda3534`: passed.
- D03: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/002f936aa5fea1a11e4ab230d02b8039ee21fa05b959c34974857ff8f5e6c7a0.json` (1 fetch run and 1 offline run(s), 21 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@0e5af905818ca852c377c0aa576e56516b713dac`, `revision:spring-data-elasticsearch@95059b328228c6887f934aa4f1b2bf1e9b50fdb8`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.9-77225ee39ca21e31`. Job `20261215-005647-spring-05-data-d03-landed-tests-3de3b1e4`: passed.
- D04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/34e04c0cfb5f24f1f09685cb544fef61d52fd85d1cd55fa5fec744ae37a084da.json` (1 fetch run and 1 offline run(s), 23 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@9aa65560cc9e4c865c6f5ddc4d11170424917a8f`, `revision:spring-data-elasticsearch@c0dd082f4e28a2cf13ee656f11036946e9d5c8bc`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261215-005647-spring-05-data-d04-landed-tests-b29db469`: passed.
- D04: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/a684ccd249c30db8b97943b8ccf968988bf6111acc3911cdf516836fd36e65d3.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-data-build@e357e6ada5b86ccb296bdb3346fe08aacdbbfb98`, `revision:spring-data-commons@44f0f3188be21649834ee2a8d362bfbf48c909ba`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:rebuild-maven-03d7e36a140982ee`. Job `20261215-005647-spring-05-data-d04-rebuilt-inputs-e8eef269`: passed.
- D05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/e4a9536c96d9875f0103d1e4a72e30a151b29998876983893fac028629a2b742.json` (1 fetch run and 1 offline run(s), 168 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@35e7b45f1a988133c7b70a968ca673fc7ac233b0`, `revision:spring-data-elasticsearch@42383624eadc79cdee0f564ad30c89d3eb486ae2`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.9-77225ee39ca21e31`. Job `20261215-005647-spring-05-data-d05-landed-tests-98b90f53`: passed.
- D06: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/b757d6487270bef3057047d5a43123b5c6e0fa725ef2b0acd92f33c70aa72c68.json` (1 fetch run and 1 offline run(s), 168 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0`, `revision:spring-data-elasticsearch@2366f67bba249cdaa540ef98de8932997d0b4361`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.9-77225ee39ca21e31`. Job `20261215-005647-spring-05-data-d06-landed-tests-3f995727`: passed.
- D07: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c256ac187dfed9625cbc1c59b1f7c48ff936efb9f4b3ea57780d2aa026d93f35.json` (1 fetch run and 1 offline run(s), 4 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@69746441e1341434d0a795b568ff205c25f652f1`, `revision:spring-data-elasticsearch@e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261215-005647-spring-05-data-d07-landed-tests-dfd2f54b`: passed.
- D08: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/066e27bc0141376f1428924ecba1fe86231e059824b827b90496a89018913aeb.json` (1 fetch run and 1 offline run(s), 264 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@cc7bd2b729efbe05092fff16e91ef94feccdd189`, `revision:spring-data-elasticsearch@cd1bd5246635e01033a37b3bd6d5ffadd25deba9`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.16-75e192fe55dc6b3c`. Job `20261215-005647-spring-05-data-d08-landed-tests-dd240def`: passed.
- D08: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/891245a704ec43654ee572243c5f00568e3db8fb064569bab37e4a45a9afb34f.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-data-build@bea433eede5cb4d98cf3677b91ec49260503d25e`, `revision:spring-data-commons@bd0ccbb5125463b50116f52ffef51b7b3951a5a5`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:rebuild-maven-0daed3be3ebd1c70`. Job `20261215-005647-spring-05-data-d08-rebuilt-inputs-4fd70476`: passed.
- D09: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/5655c28e9cddb6cc2c3f2610fa7f288cc4da66d855ddd9274b80dada64e98443.json` (1 fetch run and 1 offline run(s), 90 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@555b5702467a904ecd40bac486d3ba4bdb71a744`, `revision:spring-data-elasticsearch@81eb1679815648a5f69016c4c831bb090b976bfb`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.8-e1d6d07307aa8cec`. Job `20261215-005647-spring-05-data-d09-landed-tests-0989117f`: passed.
- D10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/4bde3ec916a071d02a66e677bfff5281d4d1b14c7c011d6df0cdd9a48cd312b2.json` (1 fetch run and 1 offline run(s), 167 test(s) executed). Lock entries: `revision:spring-data-elasticsearch@5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5`, `revision:spring-data-elasticsearch@944e7e81ddf0482ea996be32253c9cbfd65d1e4f`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.9.9-77225ee39ca21e31`. Job `20261215-005647-spring-05-data-d10-landed-tests-d85b2896`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routing index and no comparison registration: every case uses the landed-tests template with runtime: true (the single spring-data-elasticsearch module's runtime closure kept for an independently compiled caller) By the setup agent of spring-05-data (Claude Opus 5.5): The brief has no .routing.json sibling and names no Proof Workflow comparison or plan; its comparison index lists one runtime subject for all ten cases and the route build-proof, whose minimum input is the original module, ordered dependencies and the observation JVM, which the kept runtime closure supplies, as in spring-01 to spring-04.
- J2. D05: D05 runs MappingElasticsearchConverterUnitTests in place of its landed test class By the setup agent of spring-05-data (Claude Opus 5.5): The landing changed RepositoryPartQueryIntegrationTests, an abstract class tagged integration-test through @SpringIntegrationTest: the POM's default-test execution excludes that group and its concrete subclasses need a running Elasticsearch, which the brief rules out of scope (claims are about the in-memory converter). The unit tests of the changed class are neighbouring evidence that both sides build and their converter tests run, not a regression test of #3074.
- J3. D06: D06 runs MappingElasticsearchConverterUnitTests in place of its landed test class By the setup agent of spring-05-data (Claude Opus 5.5): Same reason as D05: its landed RepositoryPartQueryIntegrationTests is integration-tagged and needs a cluster. The named class is neighbouring evidence, not a regression test of #3082.
- J4. D01: D01 names CriteriaQueryMappingUnitTests, at tests-run By the setup agent of spring-05-data (Claude Opus 5.5): The landing changed SimpleField alone and no test. CriteriaQueryMappingUnitTests (client/elc) exists at both pins and maps Criteria built over SimpleField, so it shows the test class path of both sides works; it is neighbouring evidence, not a test of the new equals/hashCode.
- J5. D02: D02 stays at the level builds By the setup agent of spring-05-data (Claude Opus 5.5): The landing changed Geohash alone and no test, and no unit test at either pin touches Geohash (only Geo*IntegrationTests and NativeQueryIntegrationTests, which need a cluster). The brief's claims are a caller's observations of Geohash.toLatLon, which a build with its runtime closure supports.
- J6. JDK 21 and each pin's Maven wrapper, as expand read them; no case-level setting By the setup agent of spring-05-data (Claude Opus 5.5): No build profile for spring-data-elasticsearch existed. The POMs inherit spring-data-parent, which is a remote SNAPSHOT, so nothing on this machine shows a toolchain or an Error Prone/NullAway JDK requirement beyond what expand found; the first task round decides whether a pin needs another JDK, as JSpecify mode did for spring-04.
- J7. D04: Rebuild spring-data-build (spring-data-parent) and spring-data-commons 4.0.0-SNAPSHOT from github.com/spring-projects for D04, at the revisions the pin job chooses by the rebuild rule (build e357e6ad, Commons 44f0f318, main, at or before the fix's commit time 2025-09-20), and build both sides against that one rebuilt tree. By the setup agent of llm-dlc/loops/spring-05-data.md (Claude Opus 5.5): Resolution 18f5cac7bc84 was withheld at the consumer stage (zero-tests): the only 4.0.0-SNAPSHOT builds still served (parent 20251114.094243-471, Commons 20251114.100653-395, two months after the fix) no longer compile either pin (TypeInformation and ReactiveWrappers gone from org.springframework.data.util, org.jetbrains.annotations no longer brought in). The setup prompt and the skill's step 4, under the user's standing decision of 2026-11-26, put a rebuild before any fallback. The brief calls a missing historical snapshot a setup stop for the affected case; the rebuilt inputs are a reconstruction, not the bytes Spring published, and every claim of D04 carries that condition. A domain agent who reads the brief's sentence as excluding reconstructions records D04 as stopped at its first prerequisite instead.
- J8. D08: Rebuild spring-data-build (spring-data-parent) and spring-data-commons 4.2.0-SNAPSHOT from github.com/spring-projects for D08, at the revisions the pin job chooses by the rebuild rule (build bea433ee, Commons bd0ccbb5, main, at or before the fix's commit time 2026-08-30), and build both sides against that one rebuilt tree. By the setup agent of llm-dlc/loops/spring-05-data.md (Claude Opus 5.5): Resolution 09163a30e1f1 was withheld at the consumer stage (zero-tests): both sides compiled against the only 4.2.0-SNAPSHOT builds still served (parent 20261113.094853-71, Commons 20261117.141558-53, ten to eleven weeks after the fix), but that parent manages maven-surefire-plugin 3.6.1, which the pin's own Develocity Maven extension cannot drive (SurefireMojo#generateTestClasspath not found), so no test ran. Turning the project's extension off would edit or override its build; the skill rebuilds the input of the pin's date instead. The same condition as D04's: the inputs are a reconstruction, and the brief's setup-stop sentence is for the domain agent to apply to it.
- J9. Accept the eight ready cases (D01, D02, D03, D05, D06, D07, D09, D10) on the last build of their Spring Data parent and Commons snapshot version that repo.spring.io still serves, pinned by its timestamped identity, without a rebuild. By the setup agent of llm-dlc/loops/spring-05-data.md (Claude Opus 5.5): Each resolved spring-data-parent and spring-data-commons at a timestamped snapshot (3.3.0-20240516 for D01, 3.4.0-20241115 for D02 and D09, 3.5.0-20250515/16 for D03, D05, D06 and D10, 4.1.0-20260609 for D07) and built and ran its tests offline on it; the skill fetches and pins a snapshot its publisher still serves like any file. Those builds are later than each fix (by about one to six months), so they are the final snapshot of the version, not the one current at the pin's date: the brief's 'historical snapshot' is, strictly, gone for these too. I judge that a same-version snapshot on which both sides build and their tests run is not a missing input in the brief's sense; the dependency identities are in each receipt. Claims about the elasticsearch module's own classes may rely on it; a claim whose outcome depends on Commons behaviour that changed between the fix and that snapshot may not, and the domain agent names the snapshot it ran against.
- J10. Keep the test classes named for D01, D05 and D06 (J2-J4) in their cases, and propose only the Spring Data input repositories for the spring-data-elasticsearch profile (profile-proposal.json). By the setup agent of llm-dlc/loops/spring-05-data.md (Claude Opus 5.5): The record flags each case-level setting no profile holds. The named tests stand in for changes that landed no runnable unit test, and each is chosen for its own change (CriteriaQueryMappingUnitTests for SimpleField, MappingElasticsearchConverterUnitTests for the sort conversion); a profile's defaultTests would apply one choice to every later case without a landed test, which no evidence here supports. The rebuild inputs (spring-data-build, spring-data-commons) are what any later pin of this repository needs when its snapshot is gone, so they are proposed.

**Not yet in a build profile:**

- D01: its own setting is in no build profile (tests: ['.:org.springframework.data.elasticsearch.client.elc.CriteriaQueryMappingUnitTests']). Propose the change to `jobs/profiles/spring-projects/spring-data-elasticsearch.json` in `profile-proposal.json` with its reason, revisions and judgment.
- D04: its own setting is in no build profile (inputRepositories: spring-projects/spring-data-build; inputRepositories: spring-projects/spring-data-commons). Propose the change to `jobs/profiles/spring-projects/spring-data-elasticsearch.json` in `profile-proposal.json` with its reason, revisions and judgment.
- D05: its own setting is in no build profile (tests: ['.:org.springframework.data.elasticsearch.core.convert.MappingElasticsearchConverterUnitTests']). Propose the change to `jobs/profiles/spring-projects/spring-data-elasticsearch.json` in `profile-proposal.json` with its reason, revisions and judgment.
- D06: its own setting is in no build profile (tests: ['.:org.springframework.data.elasticsearch.core.convert.MappingElasticsearchConverterUnitTests']). Propose the change to `jobs/profiles/spring-projects/spring-data-elasticsearch.json` in `profile-proposal.json` with its reason, revisions and judgment.
- D08: its own setting is in no build profile (inputRepositories: spring-projects/spring-data-build; inputRepositories: spring-projects/spring-data-commons). Propose the change to `jobs/profiles/spring-projects/spring-data-elasticsearch.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- D01 landed-tests: ready at `tests-run` by receipt `2129c0796118`: the task ran through with no network on the base and the bundle the receipt names, and 20 test(s) executed.
- D01 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2129c0796118 --module MODULE`), not by hand.
- D01 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.14.12.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D01 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D01 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2129c0796118 --module MODULE`), not by hand.
- D01 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.14.12.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D01 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D02 landed-tests: ready at `builds` by receipt `3ec7efccd615`: the task ran through with no network on the base and the bundle the receipt names.
- D02 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 3ec7efccd615 --module MODULE`), not by hand.
- D02 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D02 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 3ec7efccd615 --module MODULE`), not by hand.
- D02 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D03 landed-tests: ready at `tests-run` by receipt `002f936aa5fe`: the task ran through with no network on the base and the bundle the receipt names, and 21 test(s) executed.
- D03 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 002f936aa5fe --module MODULE`), not by hand.
- D03 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D03 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D03 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 002f936aa5fe --module MODULE`), not by hand.
- D03 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D03 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D04 landed-tests: ready at `tests-run` by receipt `34e04c0cfb5f`: the task ran through with no network on the base and the bundle the receipt names, and 23 test(s) executed.
- D04 landed-tests: at the fix, the runtime closure was kept: .: 43 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 34e04c0cfb5f --module MODULE`), not by hand.
- D04 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.6.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D04 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D04 landed-tests: at the parent, the runtime closure was kept: .: 43 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 34e04c0cfb5f --module MODULE`), not by hand.
- D04 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.6.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D04 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D04 rebuilt-inputs: ready at `builds` by receipt `a684ccd249c3`: the task ran through with no network on the base and the bundle the receipt names.
- D04 rebuilt-inputs: its inputs were rebuilt (spring-data-build at e357e6ada5b8, committed 2025-09-12T10:47:16+00:00, spring-data-commons at 44f0f3188be2, committed 2025-09-19T06:57:31+00:00) and kept as the tree fe0d8f3d6ef7 (6 file(s)), which the case's other tasks read at their door.
- D05 landed-tests: ready at `tests-run` by receipt `e4a9536c96d9`: the task ran through with no network on the base and the bundle the receipt names, and 168 test(s) executed.
- D05 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e4a9536c96d9 --module MODULE`), not by hand.
- D05 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D05 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D05 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e4a9536c96d9 --module MODULE`), not by hand.
- D05 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D05 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D06 landed-tests: ready at `tests-run` by receipt `b757d6487270`: the task ran through with no network on the base and the bundle the receipt names, and 168 test(s) executed.
- D06 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write b757d6487270 --module MODULE`), not by hand.
- D06 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D06 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D06 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write b757d6487270 --module MODULE`), not by hand.
- D06 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D06 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D07 landed-tests: ready at `tests-run` by receipt `c256ac187dfe`: the task ran through with no network on the base and the bundle the receipt names, and 4 test(s) executed.
- D07 landed-tests: at the fix, the runtime closure was kept: .: 43 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c256ac187dfe --module MODULE`), not by hand.
- D07 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D07 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D07 landed-tests: at the parent, the runtime closure was kept: .: 43 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c256ac187dfe --module MODULE`), not by hand.
- D07 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D08 landed-tests: ready at `tests-run` by receipt `066e27bc0141`: the task ran through with no network on the base and the bundle the receipt names, and 264 test(s) executed.
- D08 landed-tests: at the fix, the runtime closure was kept: .: 45 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 066e27bc0141 --module MODULE`), not by hand.
- D08 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D08 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D08 landed-tests: at the parent, the runtime closure was kept: .: 45 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 066e27bc0141 --module MODULE`), not by hand.
- D08 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D08 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D08 rebuilt-inputs: ready at `builds` by receipt `891245a704ec`: the task ran through with no network on the base and the bundle the receipt names.
- D08 rebuilt-inputs: its inputs were rebuilt (spring-data-build at bea433eede5c, committed 2026-08-21T09:01:30+00:00, spring-data-commons at bd0ccbb51254, committed 2026-08-26T07:27:25+00:00) and kept as the tree 67d817abb14d (6 file(s)), which the case's other tasks read at their door.
- D09 landed-tests: ready at `tests-run` by receipt `5655c28e9cdd`: the task ran through with no network on the base and the bundle the receipt names, and 90 test(s) executed.
- D09 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5655c28e9cdd --module MODULE`), not by hand.
- D09 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.4.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D09 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D09 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5655c28e9cdd --module MODULE`), not by hand.
- D09 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.4.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D09 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D10 landed-tests: ready at `tests-run` by receipt `4bde3ec916a0`: the task ran through with no network on the base and the bundle the receipt names, and 167 test(s) executed.
- D10 landed-tests: at the fix, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 4bde3ec916a0 --module MODULE`), not by hand.
- D10 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D10 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- D10 landed-tests: at the parent, the runtime closure was kept: .: 36 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 4bde3ec916a0 --module MODULE`), not by hand.
- D10 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- D10 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- revision `7a8a9a15f12a43ebf28a40f2ec389cb6350ad401` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `205d74b6dbdfc640c212d3421ef31bf47e278401` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7f5bfffc348786a80444e9e16247a9dc657693f0` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `95059b328228c6887f934aa4f1b2bf1e9b50fdb8` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0e5af905818ca852c377c0aa576e56516b713dac` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `c0dd082f4e28a2cf13ee656f11036946e9d5c8bc` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `35e7b45f1a988133c7b70a968ca673fc7ac233b0` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `42383624eadc79cdee0f564ad30c89d3eb486ae2` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `2366f67bba249cdaa540ef98de8932997d0b4361` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `69746441e1341434d0a795b568ff205c25f652f1` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cc7bd2b729efbe05092fff16e91ef94feccdd189` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cd1bd5246635e01033a37b3bd6d5ffadd25deba9` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `81eb1679815648a5f69016c4c831bb090b976bfb` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `555b5702467a904ecd40bac486d3ba4bdb71a744` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `944e7e81ddf0482ea996be32253c9cbfd65d1e4f` of spring-data-elasticsearch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

- D02 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the landing changed no test class. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- D04 landed-tests: an unreleased input is a reconstruction: spring-data-build at e357e6ada5b8 (4.0.0-SNAPSHOT), spring-data-commons at 44f0f3188be2 (4.0.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree fe0d8f3d6ef7. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- D07 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- D08 landed-tests: an unreleased input is a reconstruction: spring-data-build at bea433eede5c (4.2.0-SNAPSHOT), spring-data-commons at bd0ccbb51254 (4.2.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 67d817abb14d. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85` of spring-data-elasticsearch is pinned by its id alone: signed, key not held: not checked (key `55BC6374BAA9D973`).
- revision `9aa65560cc9e4c865c6f5ddc4d11170424917a8f` of spring-data-elasticsearch is pinned by its id alone: signed, key not held: not checked (key `E6054036D0C37A4B`).
- revision `e357e6ada5b86ccb296bdb3346fe08aacdbbfb98` of spring-data-build is pinned by its id alone: signed, key not held: not checked (key `E6054036D0C37A4B`).
- revision `44f0f3188be21649834ee2a8d362bfbf48c909ba` of spring-data-commons is pinned by its id alone: signed, key not held: not checked (key `55BC6374BAA9D973`).
- revision `bea433eede5cb4d98cf3677b91ec49260503d25e` of spring-data-build is pinned by its id alone: signed, key not held: not checked (key `55BC6374BAA9D973`).
- revision `bd0ccbb5125463b50116f52ffef51b7b3951a5a5` of spring-data-commons is pinned by its id alone: signed, key not held: not checked (key `55BC6374BAA9D973`).
