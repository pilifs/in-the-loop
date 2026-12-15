# Setup for boot-u16-u20-logging

The setup agent (Claude Opus 5.5) set up [`boot-u16-u20-logging.md`](boot-u16-u20-logging.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u16-u20-logging/`](../../verification/setups/boot-u16-u20-logging/).

The case labels `U16`–`U20` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source (core/spring-boot, `logging/`) | Boot version | Gradle |
|---|---|---|---|---|---|---|
| U16 | #50779 | `2eedeabe` | `b75932f2` | `log4j2/Log4J2LoggingSystem.java`, `logback/LogbackLoggingSystem.java` | 4.0.8-SNAPSHOT | 9.6.1 |
| U17 | #52826 | `15845e12` | `5367599f` | `java/JavaLoggingSystem.java` | 4.0.11-SNAPSHOT | 9.9.1 |
| U18 | #52434 | `8ae250cb` | `e0b90288` | `log4j2/Log4J2LoggingSystem.java` | 4.0.10-SNAPSHOT | 9.8.1 |
| U19 | #53029 | `2de84614` | `5c7849c1` | `java/JavaLoggingSystem.java` | 4.0.11-SNAPSHOT | 9.9.2 |
| U20 | #52228 | `43dfe6bb` | `4b6d48b0` | `logback/ColorConverter.java` | 4.1.2-SNAPSHOT | 9.8.1 |

Each landing also changed the matching test class (`Log4J2LoggingSystemTests`, `LogbackLoggingSystemTests`,
`JavaLoggingSystemTests`, `ColorConverterTests`), which the template runs on both sides.

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u16-u20-logging/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten commits and is not shallow, so the
  pin job reads it without the network.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of
  `core/spring-boot`: each side's original module jar and its resolved runtime scope, by coordinates and digest.
  The scope includes the logging backends the brief's callers need: Logback, `jul-to-slf4j`, `log4j-api`,
  `log4j-core`, `log4j-jul` and `spring-test` (for U19's `MockEnvironment`). `core/spring-boot` declares them
  `optional`, and Boot's `OptionalDependenciesPlugin` puts `optional` on every source set's runtime class path.
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json), with
  its conditional `-x :buildSrc:test` rule) and from each pin's Gradle wrapper: JDK 25.0.5, and Gradle 9.6.1,
  9.9.1, 9.8.1 and 9.9.2, each pinned by the publisher's checksum this machine kept.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`, with the runtime closure of `core/spring-boot`. That
  closure holds Logback and Log4j2 together, so the domain agent's caller still has to split it into the separate
  backend classpaths the brief asks for.
