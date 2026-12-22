# Setup for boot-u31-u35-actuator

The setup agent (Claude Opus 5.6) set up [`boot-u31-u35-actuator.md`](boot-u31-u35-actuator.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u31-u35-actuator/`](../../verification/setups/boot-u31-u35-actuator/).

The case labels `U31`–`U35` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module | Tests asked for | Boot version | Gradle | JDK |
|---|---|---|---|---|---|---|---|---|
| U31 | #50373 | `f6ef0c1f` | `9b007408` | `spring-boot-project/spring-boot-actuator` | `MappingsEndpointTests` (the module's existing class) | 3.5.15-SNAPSHOT | 8.14.4 | 17.0.21 |
| U32 | #49942 | `b36edad2` | `a35de559` | `spring-boot-project/spring-boot-actuator` | `EnvironmentEndpointTests` | 3.5.14-SNAPSHOT | 8.14.4 | 17.0.21 |
| U33 | #50273 | `328c65da` | `c66ea413` | `spring-boot-project/spring-boot-actuator` | `ConfigurationPropertiesReportEndpointSerializationTests` | 3.5.15-SNAPSHOT | 8.14.4 | 17.0.21 |
| U34 | #51441 | `67d7523f` | `fcd2c9a9` | `module/spring-boot-ldap` | `LdapHealthIndicatorTests` | 4.1.2-SNAPSHOT | 9.7.0 | 25.0.5 |
| U35 | #50799 | `d107f342` | `ace30667` | `module/spring-boot-grpc-server` | `AutoConfiguredHealthCheckedGrpcComponentsTests`, `GrpcServerHealthAutoConfigurationTests` | 4.1.1-SNAPSHOT | 9.6.1 | 25.0.5 |

## What was asked

There is one request for the five cases
([`request.json`](../../verification/setups/boot-u31-u35-actuator/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of the
  changed module. U31, U33, U34 and U35 also keep its `testRuntimeClasspath`, which has the context runner.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. JDK 17 for the
  three 3.5.x cases is set in the request.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.
