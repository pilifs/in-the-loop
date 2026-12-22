# Setup for boot-u46-u50-customization

The setup agent (Claude Opus 5.6) set up [`boot-u46-u50-customization.md`](boot-u46-u50-customization.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u46-u50-customization/`](../../verification/setups/boot-u46-u50-customization/).

The case labels `U46`–`U50` come from the brief. None is an example id.

| Case | PR | Parent | Fix | Module | Landed tests | Boot version | Gradle | Build JDK |
|---|---|---|---|---|---|---|---|---|
| U46 | #50908 | `d849df08` | `d2b538be` | `module/spring-boot-graphql` | servlet `GraphQlWebMvcAutoConfigurationTests` | 4.0.8-SNAPSHOT | 9.5.0 | 25.0.5 |
| U47 | #49730 | `d413cc93` | `3898a88e` | `module/spring-boot-grpc-server` | `GrpcServerObservationAutoConfigurationTests` | 4.1.0-SNAPSHOT | 9.4.1 | 25.0.5 |
| U48 | #51509 | `fea4844b` | `f0e7cd9c` | `module/spring-boot-http-client` | the concrete subclasses of two abstract builder tests | 4.0.9-SNAPSHOT | 9.7.0 | 25.0.5 |
| U49 | #50225 | `37186284` | `fa876571` | `spring-boot-project/spring-boot` | `ThreadPoolTaskSchedulerBuilderTests` | 3.5.15-SNAPSHOT | 8.14.4 | 17.0.21 |
| U50 | #52878 | `cfdaceca` | `7af5fd93` | `module/spring-boot-opentelemetry` | the post-processor, variables and logging auto-configuration tests | 4.1.4-SNAPSHOT | 9.9.2 | 25.0.5 |

## What was asked

There is one request for the whole batch
([`request.json`](../../verification/setups/boot-u46-u50-customization/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **Tasks:** the task template `landed-tests` at `tests-run` for every case, with the runtime closure of the changed
  module. U46, U47, U48 and U50 also keep the module's `testRuntimeClasspath`, for the context runners, Mockito and
  WebFlux their scenarios use.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. The request
  sets JDK 17 for U49, on the 3.5.x line.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.
