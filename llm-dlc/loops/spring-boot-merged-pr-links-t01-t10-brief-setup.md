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
  `20261129-142200-pin-the-inputs-of-the-setup-spring-boot`. That job passed in 51 s: all 20 commits are in the
  mirror, and the lock it gave was pinned (26 entries, no problems).
- **Gradle: what each pin's wrapper names, or the nearest release this machine holds.** Read from the mirror once
  the commits were there; the two sides of every pair agree, and no wrapper pins its distribution. A first plan
  took 9.4.0, 9.4.1 and 7.6.1 from services.gradle.org, and its pin (`20261129-063000-spring-boot-t01-t10-pin-f0f26338`)
  was blocked on exactly those three: asking for each publisher's `.sha256` came back `unauthorized-source`, the
  redirect guard refusing the host services.gradle.org sends on to (the zip, asked at the same address when a task
  is resolved, would meet the same refusal). So every Gradle is now an unpacked distribution this machine already
  holds, pinned by the publisher's checksum kept beside it and read by the task as a tree, and two cases are built
  with a near release of their wrapper's (judgments recorded, `rely: may-not` on the wrapper's own version):

  | Gradle used | Wrapper names | Cases | Held at (`~/.cache/in-the-loop/…`) |
  |---|---|---|---|
  | 9.4.1 | 9.4.0 | T01 | `spring-pr-links-p01-p30/tools/gradle-9.4.1` (its checksum agrees with the Q batch's) |
  | 9.4.1 | 9.4.1 | T03, T07 | the same |
  | 9.6.1 | 9.6.1 | T02, T06, T09, T10 | `spring-boot-pr-links-s01-s50/tools/gradle-9.6.1` |
  | 9.7.0 | 9.7.0 | T04, T05 | `spring-boot-pr-links-s01-s50/tools/gradle-9.7.0` |
  | 7.6 | 7.6.1 | T08, on JDK 17 | `merged-pr-links-r01-r50/tools/gradle-7.6`, compared with the held zip |

  `case_task.sh` takes the tree a step is given (`CASE_GRADLE`) and prints any substitution in its log. The exact
  9.4.0 and 7.6.1 would need the host Gradle's downloads redirect to, allowed by the user; nothing waits on it.
  The request was pinned again (`20261129-063000-spring-boot-t01-t10-pin-6dc1cecb`); its lock, and then the ten task
  jobs, follow.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/spring-boot-t01-t10/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- T01: landed-tests at `tests-run` (fix `bf1b0f6e32a91f2e56c8f6ea6a8aabae0bfe889a`, parent `bd663c155165ee58550ce67c93d1cff287a712a5`), https://github.com/spring-projects/spring-boot/pull/49285
- T02: landed-tests at `tests-run` (fix `39bc9e91db80fe14e0f3160a730fc68b69fd974b`, parent `e7741bf1522ee61298b28d9214cbc38a0a168956`), https://github.com/spring-projects/spring-boot/pull/50891
- T03: landed-tests at `tests-run` (fix `e328ca98c0ece764a30123891094ec5a6fb0e348`, parent `c44336780d964f2ba03dc6b97f5e866970232891`), https://github.com/spring-projects/spring-boot/pull/49883
- T04: landed-tests at `tests-run` (fix `1dab448cc973b36e53ea967a735e60cf40ba71a6`, parent `924d10733e3c084ff0b7c97856d20d1259415ae8`), https://github.com/spring-projects/spring-boot/pull/51656
- T05: landed-tests at `tests-run` (fix `87cacdaabd38be0b8c0bc4a9809fbea35c9e48f8`, parent `a2869a0c6b38b37bc15a84a2388013ef68599986`), https://github.com/spring-projects/spring-boot/pull/51505
- T06: landed-tests at `tests-run` (fix `6644a6cbff48265ecf8d25ca10b87d8b3e013e5c`, parent `6d28fc10f9386a039d6dbfe14ba8a240456abd93`), https://github.com/spring-projects/spring-boot/pull/50194
- T07: landed-tests at `tests-run` (fix `52e0d7e2338c29b9a14d97bcd509888ffeeed7a7`, parent `1e58a6e711e46dfefbe2fdff53f8d4c59ae88690`), https://github.com/spring-projects/spring-boot/pull/50119
- T08: landed-tests at `tests-run` (fix `5d49889bfde45ec0cf1d73b96ae61096add9dae7`, parent `d4980ea9931c6f48641dd0316d1b1737a50a4a7a`), https://github.com/spring-projects/spring-boot/pull/34958
- T09: landed-tests at `tests-run` (fix `42e725db10c06054db8960b587e891fea0add6ae`, parent `9d472e84717a1eb22843f694a61081e1ebf3e334`), https://github.com/spring-projects/spring-boot/pull/50957
- T10: landed-tests at `tests-run` (fix `ccf6767e00f63475292a142fb74ccd8c479ab406`, parent `c539367ea2e7cad05519627205615d00058d07bb`), https://github.com/spring-projects/spring-boot/pull/50899
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/spring-boot-t01-t10/request.json`, asked by the setup agent of llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/spring-boot-t01-t10/input-lock.json` (pinned, 30 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- T01: landed-tests at `tests-run`: not resolved yet
- T02: landed-tests at `tests-run`: not resolved yet
- T03: landed-tests at `tests-run`: not resolved yet
- T04: landed-tests at `tests-run`: not resolved yet
- T05: landed-tests at `tests-run`: not resolved yet
- T06: landed-tests at `tests-run`: not resolved yet
- T07: landed-tests at `tests-run`: not resolved yet
- T08: landed-tests at `tests-run`: not resolved yet
- T09: landed-tests at `tests-run`: not resolved yet
- T10: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- No mirror on this machine is named for the pins: the 20 commits are fetched from https://github.com/spring-projects/spring-boot.git into the shared bare mirror (pinNetwork: fetch), and the partial clone example-targets-negative/spring-boot.git is not used. By the setup agent (Claude Opus 5.5): The shared mirror was shallow and held none of the 20 commits. The partial clone (tree:0) held the commit objects but lacked 8,000 to 11,000 objects at each pin, read with lazy fetching off, so it cannot serve a tree; naming it would have let a task fetch lazily outside the door. The user allowed https://github.com/spring-projects/ on 2026-11-29 at 14:19, and the pin then put all 20 commits in the mirror.
- Each pin's Gradle is the version its own wrapper names (fix and parent agree in every case): 9.4.0 (T01), 9.4.1 (T03, T07), 9.6.1 (T02, T06, T09, T10), 9.7.0 (T04, T05), 7.6.1 (T08). 9.6.1 and 9.7.0 are taken from the S cache's unpacked trees, pinned by the publisher checksums that cache kept; 9.4.0, 9.4.1 and 7.6.1 are pinned as the wrapper's distribution (wrapperOf) and laid in each task's view at downloads/gradle-V-bin.zip. Gradle 9 runs on JDK 25, Gradle 7.6.1 on JDK 17 (case_task.sh), with all five JDKs offered as toolchains. By the setup agent (Claude Opus 5.5): The wrappers do not pin their distributions (no distributionSha256Sum), so the request does. A tree the S setup already unpacked and the lock pins needs no download; the other three versions are not held on this machine, and services.gradle.org/distributions/ is an allowed source. Gradle 7.6 does not run on Java 25, and Spring Boot 3.1 (T08) builds with Java 17.
- Test source sets that need Docker or the network are not asked for: T03's SessionDataRedisAutoConfigurationTests and T07's ElasticsearchDockerComposeConnectionDetailsFactoryIntegrationTests (dockerTest), and any intTest. *IntegrationTests classes are left out of the landed tests generally. By the setup agent (Claude Opus 5.5): A readiness operation's offline proof has no Docker daemon and no network, and the brief's claims for T03 and T07 are about in-memory contexts and factory selection, not about a live Redis or Elasticsearch. *IntegrationTests in these projects start Gradle TestKit or a container. A domain agent may not rely on these tests having run at either pin.
- The landed tests are every *Test/*Tests file (Java or Kotlin) the merge changed under a project's src/test/, at the fix and at the parent (where the parent has the class); the case's consuming job adds a third step that lays the fix's changed test files over the parent and expects them to fail or not compile. By the setup agent (Claude Opus 5.5): The landed regression is the brief's evidence for each change (its 'Evidence and limits' cite those test classes); running it on both sides and over the parent shows the pins build and that the tests discriminate the two revisions, without writing any of the brief's own claims.
- The level asked for every task is tests-run, with the build of the jar projects the brief's technical notes name. By the setup agent (Claude Opus 5.5): Every claim in the brief is a public-API observation on the built jars of one or two modules, run in an in-memory JVM fixture; a receipt showing those modules built and their landed tests ran offline on the prepared inputs is what a domain agent needs to compile and run its own drivers on both pins. No claim needs a packaged application, a server, Docker or a network.
- Replaces the second judgment's download route: no Gradle distribution is taken from services.gradle.org. Every case's Gradle is an unpacked distribution this machine already holds, pinned by the publisher's checksum kept beside it and read by the task as a tree: 9.6.1 and 9.7.0 from the S batch's cache (as before), 9.4.1 from the P batch's cache (~/.cache/in-the-loop/spring-pr-links-p01-p30), 7.6 from the R batch's cache, where the held zip is also compared with the tree. By the setup agent (Claude Opus 5.5): The pin job 20261129-063000-spring-boot-t01-t10-pin-f0f26338 was blocked on gradle-9.4.0, gradle-9.4.1 and gradle-7.6.1: asking services.gradle.org for each .sha256 came back unauthorized-source, which is the redirect guard refusing the host services.gradle.org sends on to; the zip itself, fetched at resolution from the same address, would meet the same guard. Distributions held here need no permission. The P batch's 9.4.1 checksum agrees with the Q batch's, and the three kept 7.6 checksums agree with each other and with the held zip.
- T01: T01's fix and parent are built with Gradle 9.4.1, a patch release after the 9.4.0 their wrappers name (case_task.sh prints the substitution in each step's log). By the setup agent (Claude Opus 5.5): Gradle 9.4.0 is held nowhere on this machine and cannot be pinned from an allowed source (its publisher's checksum redirects to a host not allowed); 9.4.1 is the next patch release in the same line, held unpacked with its publisher checksum, and both sides of the case run on the same one. A domain agent may not say the case was built with the wrapper's own Gradle; what the landed tests show at fix and parent is unaffected by that unless a test reads the Gradle version.
- T08: T08's fix and parent (Spring Boot 3.1, 2023) are built with Gradle 7.6, the release before the 7.6.1 their wrappers name, launched on JDK 17. By the setup agent (Claude Opus 5.5): Gradle 7.6.1 is held nowhere on this machine and cannot be pinned from an allowed source; 7.6 is held both as the publisher's zip and unpacked, with three kept publisher checksums that agree with the zip. 7.6.1 is a patch release of 7.6. If the build needs something 7.6.1 fixed, the task's job will fail and say so, and the exact version then needs a source the user allows. A domain agent may not say the case was built with the wrapper's own Gradle.

### What a domain agent may and may not rely on

**May rely on:**

- revision `bf1b0f6e32a91f2e56c8f6ea6a8aabae0bfe889a` of spring-boot: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- No mirror on this machine is named for the pins: the 20 commits are fetched from https://github.com/spring-projects/spring-boot.git into the shared bare mirror (pinNetwork: fetch), and the partial clone example-targets-negative/spring-boot.git is not used. (the setup agent (Claude Opus 5.5): The shared mirror was shallow and held none of the 20 commits. The partial clone (tree:0) held the commit objects but lacked 8,000 to 11,000 objects at each pin, read with lazy fetching off, so it cannot serve a tree; naming it would have let a task fetch lazily outside the door. The user allowed https://github.com/spring-projects/ on 2026-11-29 at 14:19, and the pin then put all 20 commits in the mirror.)
- Each pin's Gradle is the version its own wrapper names (fix and parent agree in every case): 9.4.0 (T01), 9.4.1 (T03, T07), 9.6.1 (T02, T06, T09, T10), 9.7.0 (T04, T05), 7.6.1 (T08). 9.6.1 and 9.7.0 are taken from the S cache's unpacked trees, pinned by the publisher checksums that cache kept; 9.4.0, 9.4.1 and 7.6.1 are pinned as the wrapper's distribution (wrapperOf) and laid in each task's view at downloads/gradle-V-bin.zip. Gradle 9 runs on JDK 25, Gradle 7.6.1 on JDK 17 (case_task.sh), with all five JDKs offered as toolchains. (the setup agent (Claude Opus 5.5): The wrappers do not pin their distributions (no distributionSha256Sum), so the request does. A tree the S setup already unpacked and the lock pins needs no download; the other three versions are not held on this machine, and services.gradle.org/distributions/ is an allowed source. Gradle 7.6 does not run on Java 25, and Spring Boot 3.1 (T08) builds with Java 17.)
- The landed tests are every *Test/*Tests file (Java or Kotlin) the merge changed under a project's src/test/, at the fix and at the parent (where the parent has the class); the case's consuming job adds a third step that lays the fix's changed test files over the parent and expects them to fail or not compile. (the setup agent (Claude Opus 5.5): The landed regression is the brief's evidence for each change (its 'Evidence and limits' cite those test classes); running it on both sides and over the parent shows the pins build and that the tests discriminate the two revisions, without writing any of the brief's own claims.)
- The level asked for every task is tests-run, with the build of the jar projects the brief's technical notes name. (the setup agent (Claude Opus 5.5): Every claim in the brief is a public-API observation on the built jars of one or two modules, run in an in-memory JVM fixture; a receipt showing those modules built and their landed tests ran offline on the prepared inputs is what a domain agent needs to compile and run its own drivers on both pins. No claim needs a packaged application, a server, Docker or a network.)
- Replaces the second judgment's download route: no Gradle distribution is taken from services.gradle.org. Every case's Gradle is an unpacked distribution this machine already holds, pinned by the publisher's checksum kept beside it and read by the task as a tree: 9.6.1 and 9.7.0 from the S batch's cache (as before), 9.4.1 from the P batch's cache (~/.cache/in-the-loop/spring-pr-links-p01-p30), 7.6 from the R batch's cache, where the held zip is also compared with the tree. (the setup agent (Claude Opus 5.5): The pin job 20261129-063000-spring-boot-t01-t10-pin-f0f26338 was blocked on gradle-9.4.0, gradle-9.4.1 and gradle-7.6.1: asking services.gradle.org for each .sha256 came back unauthorized-source, which is the redirect guard refusing the host services.gradle.org sends on to; the zip itself, fetched at resolution from the same address, would meet the same guard. Distributions held here need no permission. The P batch's 9.4.1 checksum agrees with the Q batch's, and the three kept 7.6 checksums agree with each other and with the held zip.)

**May not rely on:**

- T01 landed-tests: no readiness yet (not resolved yet).
- T02 landed-tests: no readiness yet (not resolved yet).
- T03 landed-tests: no readiness yet (not resolved yet).
- T04 landed-tests: no readiness yet (not resolved yet).
- T05 landed-tests: no readiness yet (not resolved yet).
- T06 landed-tests: no readiness yet (not resolved yet).
- T07 landed-tests: no readiness yet (not resolved yet).
- T08 landed-tests: no readiness yet (not resolved yet).
- T09 landed-tests: no readiness yet (not resolved yet).
- T10 landed-tests: no readiness yet (not resolved yet).
- revision `bf1b0f6e32a91f2e56c8f6ea6a8aabae0bfe889a` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `bd663c155165ee58550ce67c93d1cff287a712a5` of spring-boot is pinned by its id alone: its signature is missing.
- revision `bd663c155165ee58550ce67c93d1cff287a712a5` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `39bc9e91db80fe14e0f3160a730fc68b69fd974b` of spring-boot is pinned by its id alone: its signature is missing.
- revision `e7741bf1522ee61298b28d9214cbc38a0a168956` of spring-boot is pinned by its id alone: its signature is missing.
- revision `e328ca98c0ece764a30123891094ec5a6fb0e348` of spring-boot is pinned by its id alone: its signature is missing.
- revision `c44336780d964f2ba03dc6b97f5e866970232891` of spring-boot is pinned by its id alone: its signature is missing.
- revision `1dab448cc973b36e53ea967a735e60cf40ba71a6` of spring-boot is pinned by its id alone: its signature is missing.
- revision `924d10733e3c084ff0b7c97856d20d1259415ae8` of spring-boot is pinned by its id alone: its signature is missing.
- revision `87cacdaabd38be0b8c0bc4a9809fbea35c9e48f8` of spring-boot is pinned by its id alone: its signature is missing.
- revision `a2869a0c6b38b37bc15a84a2388013ef68599986` of spring-boot is pinned by its id alone: its signature is missing.
- revision `6644a6cbff48265ecf8d25ca10b87d8b3e013e5c` of spring-boot is pinned by its id alone: its signature is missing.
- revision `6d28fc10f9386a039d6dbfe14ba8a240456abd93` of spring-boot is pinned by its id alone: its signature is missing.
- revision `52e0d7e2338c29b9a14d97bcd509888ffeeed7a7` of spring-boot is pinned by its id alone: its signature is missing.
- revision `1e58a6e711e46dfefbe2fdff53f8d4c59ae88690` of spring-boot is pinned by its id alone: its signature is missing.
- revision `5d49889bfde45ec0cf1d73b96ae61096add9dae7` of spring-boot is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `828AFD0254A84974`).
- revision `5d49889bfde45ec0cf1d73b96ae61096add9dae7` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-7.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `d4980ea9931c6f48641dd0316d1b1737a50a4a7a` of spring-boot is pinned by its id alone: its signature is missing.
- revision `d4980ea9931c6f48641dd0316d1b1737a50a4a7a` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-7.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `42e725db10c06054db8960b587e891fea0add6ae` of spring-boot is pinned by its id alone: its signature is missing.
- revision `9d472e84717a1eb22843f694a61081e1ebf3e334` of spring-boot is pinned by its id alone: its signature is missing.
- revision `ccf6767e00f63475292a142fb74ccd8c479ab406` of spring-boot is pinned by its id alone: its signature is missing.
- revision `c539367ea2e7cad05519627205615d00058d07bb` of spring-boot is pinned by its id alone: its signature is missing.
- `tool:gradle-9.4.1`: a task reads the tree at `~/.cache/in-the-loop/spring-pr-links-p01-p30/tools/gradle-9.4.1`, which is held to its own digest and was not compared with the pinned distribution (this machine does not hold the pinned archive (`path`)).
- `tool:gradle-9.6.1`: a task reads the tree at `~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/tools/gradle-9.6.1`, which is held to its own digest and was not compared with the pinned distribution (this machine does not hold the pinned archive (`path`)).
- `tool:gradle-9.7.0`: a task reads the tree at `~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/tools/gradle-9.7.0`, which is held to its own digest and was not compared with the pinned distribution (this machine does not hold the pinned archive (`path`)).
- Test source sets that need Docker or the network are not asked for: T03's SessionDataRedisAutoConfigurationTests and T07's ElasticsearchDockerComposeConnectionDetailsFactoryIntegrationTests (dockerTest), and any intTest. *IntegrationTests classes are left out of the landed tests generally. (the setup agent (Claude Opus 5.5): A readiness operation's offline proof has no Docker daemon and no network, and the brief's claims for T03 and T07 are about in-memory contexts and factory selection, not about a live Redis or Elasticsearch. *IntegrationTests in these projects start Gradle TestKit or a container. A domain agent may not rely on these tests having run at either pin.)
- T01: T01's fix and parent are built with Gradle 9.4.1, a patch release after the 9.4.0 their wrappers name (case_task.sh prints the substitution in each step's log). (the setup agent (Claude Opus 5.5): Gradle 9.4.0 is held nowhere on this machine and cannot be pinned from an allowed source (its publisher's checksum redirects to a host not allowed); 9.4.1 is the next patch release in the same line, held unpacked with its publisher checksum, and both sides of the case run on the same one. A domain agent may not say the case was built with the wrapper's own Gradle; what the landed tests show at fix and parent is unaffected by that unless a test reads the Gradle version.)
- T08: T08's fix and parent (Spring Boot 3.1, 2023) are built with Gradle 7.6, the release before the 7.6.1 their wrappers name, launched on JDK 17. (the setup agent (Claude Opus 5.5): Gradle 7.6.1 is held nowhere on this machine and cannot be pinned from an allowed source; 7.6 is held both as the publisher's zip and unpacked, with three kept publisher checksums that agree with the zip. 7.6.1 is a patch release of 7.6. If the build needs something 7.6.1 fixed, the task's job will fail and say so, and the exact version then needs a source the user allows. A domain agent may not say the case was built with the wrapper's own Gradle.)
