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
