# Setup for boot-u11-u15-messages

The setup agent (Claude Opus 5.5) set up [`boot-u11-u15-messages.md`](boot-u11-u15-messages.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u11-u15-messages/`](../../verification/setups/boot-u11-u15-messages/).

The case labels `U11`–`U15` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source | Runtime closure kept |
|---|---|---|---|---|---|
| U11 | #51484 | `27720230` | `4e534dd8` | autoconfigure `context/MessageSourceAutoConfiguration.java`, new `ResourceBasedMessageSourceConfigurer.java` | `core/spring-boot-autoconfigure`, `core/spring-boot-test` |
| U12 | #52872 | `bc329b57` | `a28cc138` | autoconfigure `context/MessageSourceAutoConfiguration.java` | `core/spring-boot-autoconfigure`, `core/spring-boot-test` |
| U13 | #52829 | `bab1d6ef` | `00eb79cf` | autoconfigure `context/ResourceBasedMessageSourceConfigurer.java` | `core/spring-boot-autoconfigure` |
| U14 | #52180 | `a6332d94` | `14793c32` | core/spring-boot `validation/MessageSourceMessageInterpolator.java` | `core/spring-boot`, plus its `testRuntimeClasspath` |
| U15 | #52270 | `01ab90a2` | `76427ff4` | core/spring-boot `env/OriginTrackedPropertiesLoader.java` | `core/spring-boot` |

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u11-u15-messages/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` held U11's and U12's four commits; the pin job
  (`pinNetwork: fetch`) fetches the other six from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** each with the runtime closure the
  brief's public scenario needs: the original module jar at each pin and its resolved runtime scope by digest.
  `core/spring-boot-test` is kept for U11 and U12 because their scenario runs `ApplicationContextRunner` and
  `AutoConfigurations`, which that module ships. U14's scenario needs a Jakarta Validation provider (Hibernate
  Validator), which `core/spring-boot` takes only in its tests, so its `testRuntimeClasspath` is recorded at both
  pins as well.
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json), with
  its conditional `-x :buildSrc:test` rule) and from each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u11-u15-messages/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U11: landed-tests at `tests-run` (parent `2772023050341e293af9fc38b53115e810aa5cfb`, fix `4e534dd80e6c8ea0eb354f782bae31dc2028fb00`), https://github.com/spring-projects/spring-boot/pull/51484
- U12: landed-tests at `tests-run` (parent `bc329b57d1dde87e4af07c516e1ce8a8143e5077`, fix `a28cc138eea239e9a3a400043e3bbf78d499f7bd`), https://github.com/spring-projects/spring-boot/pull/52872
- U13: landed-tests at `tests-run` (parent `bab1d6ef59066459ced0ed18b5620d5d13374fc8`, fix `00eb79cfdf1e23790a25f63ecfd64ff4123bd8de`), https://github.com/spring-projects/spring-boot/pull/52829
- U14: landed-tests at `tests-run` (parent `a6332d94a1f07bbe302db96c7e03022f95f238c9`, fix `14793c32c8e17333b38dbc52b751054ed1ad0951`), https://github.com/spring-projects/spring-boot/pull/52180
- U15: landed-tests at `tests-run` (parent `01ab90a29820b1ab099b4b674eead68de4896b42`, fix `76427ff43040524ada8b8d14ff57d86dc62c51a7`), https://github.com/spring-projects/spring-boot/pull/52270
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u11-u15-messages/request.json`, asked by the setup agent of llm-dlc/loops/boot-u11-u15-messages.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u11-u15-messages/input-lock.json` (pinned, 15 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- U11: landed-tests at `tests-run`: not resolved yet
- U12: landed-tests at `tests-run`: not resolved yet
- U13: landed-tests at `tests-run`: not resolved yet
- U14: landed-tests at `tests-run`: not resolved yet
- U15: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U11-U15 By setup agent of boot-u11-u15-messages (Claude Opus 5.5): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled, wholeBrief empty), not a Proof Workflow brief: no .routing.json sibling exists in briefs/accepted or llm-dlc/loops, and no whole-brief import file exists. Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares pins and tasks by case label, as boot-u01-u05-archives and boot-u06-u10-json-conversion did.
- J2. Every case uses the task template at tests-run, keeping the runtime closure of the modules each public scenario calls: core/spring-boot-autoconfigure (U11-U13) with core/spring-boot-test (U11, U12), and core/spring-boot (U14, U15) By setup agent of boot-u11-u15-messages (Claude Opus 5.5): Each landing changes one main class with a landed test beside it (MessageSourceAutoConfigurationTests for U11-U13, MessageSourceMessageInterpolatorTests for U14, OriginTrackedPropertiesLoaderTests for U15), which the template runs at the fix and, where the parent holds it, at the parent. Every claim targets shipped-runtime with the original module, ordered dependencies and an observation JVM. U11 and U12's scenarios use ApplicationContextRunner and AutoConfigurations from core/spring-boot-test, which autoconfigure takes only in its tests, so that module's jar and runtime scope are kept at the same pin; core/spring-boot comes as autoconfigure's api sibling. Read a caller's class path with python3 jobs/classpath.py write RECEIPT --module MODULE, never by hand.
- J3. U14: U14 also records core/spring-boot's testRuntimeClasspath at both pins (inspectConfigurations), so the domain agent has a Jakarta Validation provider resolved at the pin By setup agent of boot-u11-u15-messages (Claude Opus 5.5): The brief's U14 scenario runs MessageInterpolatorFactory with a common validation provider such as Hibernate Validator, kept fixed on both sides. core/spring-boot takes jakarta.validation-api as optional and hibernate-validator only as testImplementation, so the runtime closure alone has no provider. The test runtime configuration at each pin names the provider and its EL implementation by coordinates and digest; which provider jar the caller loads, and keeping it the same on both sides, stays the domain agent's choice.
- J4. No reuse of an earlier deployment: none of the ten pins is a pin of an earlier setup's ready task By setup agent of boot-u11-u15-messages (Claude Opus 5.5): The brief allows reusing a deployment only when its pins and inputs match. U14's parent a6332d94 is U06's fix and U14's fix 14793c32 is U07's parent in boot-u06-u10-json-conversion, but those tasks keep a different runtime closure (no testRuntimeClasspath) and had no receipt when this request was written, so each case is resolved in its own task.

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- U11 landed-tests: no readiness yet (not resolved yet).
- U12 landed-tests: no readiness yet (not resolved yet).
- U13 landed-tests: no readiness yet (not resolved yet).
- U14 landed-tests: no readiness yet (not resolved yet).
- U15 landed-tests: no readiness yet (not resolved yet).
- revision `2772023050341e293af9fc38b53115e810aa5cfb` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `4e534dd80e6c8ea0eb354f782bae31dc2028fb00` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `bc329b57d1dde87e4af07c516e1ce8a8143e5077` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a28cc138eea239e9a3a400043e3bbf78d499f7bd` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `bab1d6ef59066459ced0ed18b5620d5d13374fc8` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `00eb79cfdf1e23790a25f63ecfd64ff4123bd8de` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a6332d94a1f07bbe302db96c7e03022f95f238c9` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `14793c32c8e17333b38dbc52b751054ed1ad0951` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `01ab90a29820b1ab099b4b674eead68de4896b42` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `76427ff43040524ada8b8d14ff57d86dc62c51a7` of spring-boot is pinned by its id alone: unsigned (no signature).
