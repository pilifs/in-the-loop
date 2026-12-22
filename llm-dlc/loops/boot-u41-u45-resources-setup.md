# Setup for boot-u41-u45-resources

The setup agent (Claude Opus 5.6) set up [`boot-u41-u45-resources.md`](boot-u41-u45-resources.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u41-u45-resources/`](../../verification/setups/boot-u41-u45-resources/).

The case labels `U41`–`U45` come from the brief. `U45-latin1` is this setup's own label. None is an example id.

| Case | PR | Parent | Fix | Module | Landed tests | Boot version | Gradle | Build JDK |
|---|---|---|---|---|---|---|---|---|
| U41 | #52508 | `fc1dc39b` | `099ddaeb` | `loader/spring-boot-loader` | `NestedJarFileTests`, `ZipContentTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U42 | #50382 | `0ecdaa65` | `f6ef0c1f` | `spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform` | `LogUpdateEventTests`, `ContentTests` | 3.5.15-SNAPSHOT | 8.14.4 | 17.0.21 |
| U43 | #52828 | `095685d8` | `68f823ce` | `buildpack/spring-boot-buildpack-platform` and `core/spring-boot-docker-compose` | `ImageReferenceTests` in each | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |
| U44 | #53002 | `d93dbb17` | `e27cc0d1` | `buildpack/spring-boot-buildpack-platform` | `MappedObjectTests` | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |
| U45 | #53040 | `e910a218` | `925a616d` | `core/spring-boot` | `ConfigTreePropertySourceTests` | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |
| U45-latin1 | #53040 | as U45 | as U45 | as U45, for its tests only | the same, on JDK 17 with an ISO-8859-1 default | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |

## What was asked

There is one request for the whole batch
([`request.json`](../../verification/setups/boot-u41-u45-resources/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **Tasks:** the task template `landed-tests` at `tests-run` for every case. U41 to U45 keep the runtime closure of
  each changed module.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. The request
  sets JDK 17 for U42, on the 3.5.x line, and pins JDK 17 beside JDK 25 for U45's Latin-1 runner.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.
