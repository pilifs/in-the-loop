# Setup for the Spring Boot T01–T10 brief

Setup of [`spring-boot-merged-pr-links-t01-t10-brief.md`](spring-boot-merged-pr-links-t01-t10-brief.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md), begun on 2026-11-29 by its setup agent (Claude Opus 5.5).
It writes no claims, examples, sidecars or adapters, allocates no example id, and fetches, clones and builds nothing
in its own shell: every such step is a job's. The request, its script and the jobs' outputs are in
[`verification/setups/spring-boot-t01-t10/`](../../verification/setups/spring-boot-t01-t10/).

Case labels `T01`–`T10` follow the brief's order (that of the PR list
[`spring-boot-merged-pr-links-t01-t10.md`](spring-boot-merged-pr-links-t01-t10.md)). They are this setup's labels,
not example ids.

| Case | PR | Parent | Fix | Jar projects built |
|---|---|---|---|---|
| T01 | #49285 | `bd663c15` | `bf1b0f6e` | `core/spring-boot` |
| T02 | #50891 | `e7741bf1` | `39bc9e91` | `core/spring-boot` |
| T03 | #49883 | `c4433678` | `e328ca98` | `module/spring-boot-session` |
| T04 | #51656 | `924d1073` | `1dab448c` | `module/spring-boot-micrometer-tracing-opentelemetry` |
| T05 | #51505 | `a2869a0c` | `87cacdaa` | `loader/spring-boot-jarmode-tools` |
| T06 | #50194 | `6d28fc10` | `6644a6cb` | `core/spring-boot` |
| T07 | #50119 | `1e58a6e7` | `52e0d7e2` | `core/spring-boot-autoconfigure`, `core/spring-boot-docker-compose`, `module/spring-boot-elasticsearch` |
| T08 | #34958 | `d4980ea9` | `5d49889b` | `spring-boot-project/spring-boot-actuator-autoconfigure` (Spring Boot 3.1 layout, 2023) |
| T09 | #50957 | `9d472e84` | `42e725db` | `module/spring-boot-jms` |
| T10 | #50899 | `c539367e` | `ccf6767e` | `buildpack/spring-boot-buildpack-platform`, `build-plugin/spring-boot-gradle-plugin` |

## What was asked

One request for the ten cases ([`request.json`](../../verification/setups/spring-boot-t01-t10/request.json), written
by `make_request.py` beside it so that the rows stay alike):

- **Revisions:** both sides of every pair, by full commit id, from the bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git`, with the pull request named beside them.
- **One task a case, `landed-tests`, at the level `tests-run`:** build the jar projects the brief's technical notes
  name, and run the landed test classes (every `*Test`/`*Tests` file the merge changed under a project's
  `src/test/`, `*IntegrationTests` left out) at the fix and at the parent. The case's own job then runs a third
  step, the fix's changed test files laid over the parent, which is expected to fail or not compile: the landed
  regression seen on the parent's code. `dockerTest` and `intTest` source sets (T03's Redis test, T07's
  Elasticsearch integration test) need Docker and are not asked for. The script is
  [`case_task.sh`](../../verification/setups/spring-boot-t01-t10/case_task.sh), adapted from the S batch's.
- **Toolchain:** the five Temurin JDKs (8, 11, 17, 21, 25) under `~/.sdkman/candidates/java/`; Gradle as each pin's
  wrapper names it (see below).
- **Where to resolve from**, in order: the S batch's full mirror on this machine
  (`~/.cache/in-the-loop/readiness-gates/s-full-mirror/`), then Maven Central, the Gradle plugin portal, and
  repo.spring.io's milestone and snapshot repositories, all four allowed. A door for Gradle; the base is the S
  cache laid with its scripts and unpacked Gradle distributions alone.

## What was found and decided

- **No mirror on this machine holds the pins.** The shared mirror `git-mirrors/spring-boot.git` is shallow and
  holds the S batch's pins only: none of these 20 commits. A second clone,
  `example-targets-negative/spring-boot.git`, has all 20 commit objects but is a partial clone (`tree:0`) missing
  8,000 to 11,000 objects at each pin (read with lazy fetching off), so it cannot serve a tree and is not named.
  The pin job therefore asks `https://github.com/spring-projects/spring-boot.git` for the commits (`pinNetwork:
  fetch`). Its first job (`20261129-063000-…-pin-07b807ed`) was blocked, as expected, on 21 problems: GitHub was
  not an allowed source, and so none of the 20 revisions was in the mirror. The user allowed
  `https://github.com/spring-projects/` on 2026-11-29 at 14:19, and the pin was resubmitted, unchanged, as
  `20261129-142200-pin-the-inputs-of-the-setup-spring-boot`. The blocked lock is kept until it has run.
- **Gradle versions are not yet known**, since no tree of these pins is on the machine. Once the mirror holds the
  commits, each pin's wrapper will be read and named as a tool: a version the S cache holds unpacked (9.5.0 to
  9.9.2) by its tree and kept checksum, any other by `wrapperOf` with the distribution pinned into the view, and
  the request pinned again. T08 (2023) will need a Gradle 8.

## Setup record

Not written yet: the pin job `spring-boot-t01-t10-pin` has not run.
