# Setup for spring-04-batch

The setup agent (Claude Opus 5.5) set up [`spring-04-batch.md`](spring-04-batch.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-14. It wrote no claims, examples, sidecars or
adapters, and it registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that. The
request and the jobs' outputs are in [`verification/setups/spring-04-batch/`](../../verification/setups/spring-04-batch/).

The case labels `J01`–`J10` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Build | Runtime closure kept | Landed tests |
|---|---|---|---|---|---|---|
| J01 | #5050 | `b848638e` | `d6ce9f60` | Maven 3.8.6, JDK 21 | `spring-batch-core` | `JobParameterTests` |
| J02 | #5367 | `2dd83d73` | `c91b8ac7` | Maven 3.9.9, JDK 21 | `spring-batch-core` (alone: the sample change is left out) | `ExitStatusTests` |
| J03 | #5393 | `899411a7` | `5ef9af37` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `RecordFieldSetMapperTests` |
| J04 | #4885 | `673cfe30` | `c329b9fd` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `FlatFileItemReaderBuilderTests` |
| J05 | #5046 | `114f0f31` | `63c970d4` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `MappingItemWriterTests` |
| J06 | #5282 | `ed3b2a9f` | `28b7509e` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | none changed: the case names `JsonItemReaderTests`, `GsonJsonItemReaderFunctionalTests`, `JacksonJsonItemReaderFunctionalTests` |
| J07 | #5540 | `c15bfcea` | `2c02bb78` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `JpaPagingItemReaderTests` |
| J08 | #5532 | `980f8ccd` | `abb16b8b` | Maven 3.9.9, JDK 21 | `spring-batch-core` | `ChunkOrientedStepTests` |
| J09 | #3682 | `0ecc0521` | `b9fa9c37` | Gradle 6.0.1, JDK 8 | `spring-batch-infrastructure`, plus the propdeps `optional` configuration (Jackson 2.10.1) | `JsonItemReaderTests` |
| J10 | #733 | `5ee6699c` | `e5855c7e` | Gradle 4.10.3, JDK 8 | `spring-batch-infrastructure` | `FlatFileItemReaderBuilderTests` |

## What was asked

There is one request for the ten cases ([`request.json`](../../verification/setups/spring-04-batch/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-batch.git` was shallow and held none of the 20 commits. The first pin job
  (`pinNetwork: fetch`) fetched them from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`.** Each task keeps the runtime closure of
  the module that the brief's caller uses. In the Maven builds, that module's runtime scope includes its optional
  dependencies (Gson, Jackson 2 and 3, Jakarta Persistence), which J06 and J07 need.
- **Toolchain:** `expand` read it from each pin's wrapper. J01–J08 build with Maven on Temurin 21.0.13. J09–J10 build
  with the older root Gradle build on Temurin 8u512. The case sets JDK 8 because the build names no toolchain and
  Gradle 4.10.3 and 6.0.1 do not run on the template's default JDK 25. No profile for spring-batch existed, and none
  of the cases took a setting.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, behind a Maven or Gradle door. For J09–J10 the
  door also asks repo.spring.io's `plugins-release` and `release`, which their `build.gradle` names (both are under the
  allowed `https://repo.spring.io/`).
- **Keys:** the folder that the S01–S50 Spring Boot setup retained, which holds Mahmoud Ben Hassine's key and GitHub's
  web-flow key.

## What was decided

The judgment calls are in the record below. In short:

- There is no routing index and no comparison registration. The brief is a Brief Workflow entry with no routing
  record, as for spring-01 to spring-03.
- Which module's runtime closure each case keeps. J02 keeps `spring-batch-core` alone. J09 also resolves the build's
  `optional` configuration, so that Jackson 2.10.1 is on its caller's class path.
- J06's landing changed no test class, so the case names three JSON reader test classes at `tests-run`. They are
  neighbouring evidence, not a regression test of the change.
- JDK 8 for J09–J10. If `plugins-release` no longer serves their build plugins anonymously, those cases go down the
  ladder to released inputs, under the user's decision of 2026-11-26.
- J01's Maven 3.8.6 is pinned by the SHA-512 that Apache publishes in its archive. Maven Central serves no `.sha256`
  or `.sha512` beside the file, and the second pin job was blocked until the request named a digest.

## What came back

Pins: the third pin job passed. The input lock holds 27 entries with no problems. Seven of the 20 revisions are
signed and verified against the retained keys. The other 13 are unsigned and are pinned by their commit id alone.

Tasks: the ten resolutions of batch `spring-04-batch` were queued at 21:13 UTC and were waiting for the runner's shared
download capacity when this page was first written.
