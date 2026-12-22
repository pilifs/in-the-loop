# Setup for boot-u26-u30-transactions

The setup agent (Claude Opus 5.6) set up [`boot-u26-u30-transactions.md`](boot-u26-u30-transactions.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u26-u30-transactions/`](../../verification/setups/boot-u26-u30-transactions/).

The case labels `U26`–`U30` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module | Landed tests | Boot version | Gradle | JDK |
|---|---|---|---|---|---|---|---|---|
| U26 | #52524 | `4f67ceb8` | `ada21161` | `module/spring-boot-kafka` | `KafkaAutoConfigurationTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U27 | #52592 | `979ccd4e` | `efc07db7` | `module/spring-boot-pulsar` | `PulsarAutoConfigurationTests` | 4.0.10-SNAPSHOT | 9.9.1 | 25.0.5 |
| U28 | #52562 | `5d159c7a` | `ab3e42a3` | `module/spring-boot-batch-data-mongodb` | `BatchDataMongoAutoConfigurationTests` | 4.1.3-SNAPSHOT | 9.8.1 | 25.0.5 |
| U29 | #52399 | `e63f2055` | `512a4f74` | `module/spring-boot-jdbc` | `DataSourceTransactionManagerAutoConfigurationTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U30 | #50432 | `42e725db` | `66b7a98e` | `module/spring-boot-kafka` | `KafkaAutoConfigurationTests` | 4.2.0-SNAPSHOT | 9.6.1 | 25.0.5 |

## What was asked

There is one request for the five cases
([`request.json`](../../verification/setups/boot-u26-u30-transactions/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping two runtime closures on each
  side: the changed module's, and `core/spring-boot-test`'s for `ApplicationContextRunner` and Mockito.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`. It keeps the closure of the changed module and that of
  `core/spring-boot-test`, because the changed modules take the context runner and Mockito for their tests only.
