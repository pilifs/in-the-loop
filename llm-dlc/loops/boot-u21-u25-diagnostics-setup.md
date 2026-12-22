# Setup for boot-u21-u25-diagnostics

The setup agent (Claude Opus 5.6) set up [`boot-u21-u25-diagnostics.md`](boot-u21-u25-diagnostics.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u21-u25-diagnostics/`](../../verification/setups/boot-u21-u25-diagnostics/).

The case labels `U21`–`U25` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module | Tests asked for | Boot version | Gradle | JDK |
|---|---|---|---|---|---|---|---|---|
| U21 | #49571 | `27b4a3fc` | `19425037` | `core/spring-boot` | `AnsiOutputTests` (existing, named by the request) | 4.1.0-SNAPSHOT | 9.4.1 | 25.0.5 |
| U22 | #50303 | `9b007408` | `328c65da` | `spring-boot-project/spring-boot` | `StructuredLoggingJsonPropertiesTests` | 3.5.15-SNAPSHOT | 8.14.4 | 17.0.21 |
| U23 | #52495 | `85031779` | `b7f4c7d4` | `core/spring-boot` | `ElasticCommonSchemaPropertiesTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U24 | #52507 | `ada21161` | `0b8c2a7e` | `core/spring-boot` | `GraylogExtendedLogFormatStructuredLogFormatterTests` and the concrete classes of `AbstractStructuredLoggingTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U25 | #52509 | `5ee8f7ed` | `fc1dc39b` | `module/spring-boot-actuator` | `ThreadDumpEndpointTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |

## What was asked

There is one request for the five cases
([`request.json`](../../verification/setups/boot-u21-u25-diagnostics/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of the
  changed module: each side's jar and its resolved runtime scope, by coordinates and digest.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. U22's JDK 17
  is set in the case.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`, with the runtime closure of its changed module.
- **J3 (U21):** the landing changed no test, so the request names the existing `AnsiOutputTests`. It forces `ALWAYS`
  and so does not tell the fix from the parent.
- **J4 (U22):** the 3.5 line's Gradle 8.14.4 does not run on JDK 25, so U22 builds on JDK 17.
