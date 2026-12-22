# Setup for boot-u36-u40-loading-tests

The setup agent (Claude Opus 5.6) set up [`boot-u36-u40-loading-tests.md`](boot-u36-u40-loading-tests.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u36-u40-loading-tests/`](../../verification/setups/boot-u36-u40-loading-tests/).

The case labels `U36`–`U40` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module | Landed test | Boot version | Gradle | JDK |
|---|---|---|---|---|---|---|---|---|
| U36 | #52284 | `6d94aa43` | `1434d211` | `loader/spring-boot-loader` | `LoadableNamesTests` | 4.2.0-SNAPSHOT | 9.8.1 | 25.0.5 |
| U37 | #51708 | `96f5c74b` | `252dce03` | `module/spring-boot-devtools` | `DevToolsPropertyDefaultsPostProcessorTests` (new) | 4.0.9-SNAPSHOT | 9.7.0 | 25.0.5 |
| U38 | #51841 | `76cc1459` | `f4fb0592` | `module/spring-boot-devtools` | `ClassLoaderFilesResourcePatternResolverTests` | 4.2.0-SNAPSHOT | 9.7.0 | 25.0.5 |
| U39 | #51489 | `133572f6` | `9581d49f` | `core/spring-boot-test` | `TypeExcludeFiltersContextCustomizerFactoryTests` | 4.2.0-SNAPSHOT | 9.7.0 | 25.0.5 |
| U40 | #50456 | `3a37d166` | `596e9059` | `spring-boot-project/spring-boot-test` | `ApplicationContextAssertProviderTests` | 3.5.15-SNAPSHOT | 8.14.5 | 17.0.21 |

## What was asked

There is one request for the five cases
([`request.json`](../../verification/setups/boot-u36-u40-loading-tests/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **Tasks:** the task template `landed-tests` at `tests-run` for every case, with the runtime closure of the
  changed module. U37, U39 and U40 also keep its `testRuntimeClasspath`.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. JDK 17 for
  U40, on the 3.5.x line, is set in the request.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.
