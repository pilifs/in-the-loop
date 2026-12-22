# Setup for boot-v01-v10-organic

The setup agent (Claude Opus 5.6) set up [`boot-v01-v10-organic.md`](boot-v01-v10-organic.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-v01-v10-organic/`](../../verification/setups/boot-v01-v10-organic/).

The case labels `V01`–`V10` come from the brief. None is an example id. Every case builds with Gradle 9.9.2 on
JDK 25.0.5.

| Case | PR | Parent | Fix | Modules kept | Tests run | Boot version |
|---|---|---|---|---|---|---|
| V01 | #52984 | `05c8ed69` | `f28642af` | `module/spring-boot-grpc-client` | landed `GrpcClientAutoConfigurationTests` | 4.1.4-SNAPSHOT |
| V02 | #52802 | `9787e53c` | `effdb9c2` | `module/spring-boot-grpc-server` | landed `PropertiesServerBuilderCustomizerTests` | 4.2.1-SNAPSHOT |
| V03 | #53003 | `e27cc0d1` | `aaae5bb0` | `module/spring-boot-mongodb` | landed `PropertiesMongoConnectionDetailsTests` | 4.0.11-SNAPSHOT |
| V04 | #53001 | `9c0ca3fc` | `d93dbb17` | `configuration-metadata/spring-boot-configuration-processor`, `core/spring-boot`, and Lombok | landed `LombokMetadataGenerationTests` | 4.0.11-SNAPSHOT |
| V05 | #52994 | `494e3a1a` | `7d8baaa1` | `core/spring-boot-test`, `core/spring-boot-autoconfigure`, and the modules for GraphQL, FreeMarker and web server | existing `SpringBootMockServletContextTests` | 4.0.11-SNAPSHOT |
| V06 | #52925 | `685e4092` | `891261b1` | `module/spring-boot-tomcat` | existing `TomcatWebServerFactoryCustomizerTests` | 4.0.11-SNAPSHOT |
| V07 | #52898 | `79d3cc26` | `906029c2` | `module/spring-boot-session-data-redis` | none: its only tests need Docker | 4.0.11-SNAPSHOT |
| V08 | #52819 | `702af5e0` | `61c339f1` | `module/spring-boot-amqp-rabbitmq` | landed `RabbitUriTests` | 4.2.1-SNAPSHOT |
| V09 | #52810 | `fbf09296` | `94454de2` | the eight modules whose metadata changed, and `core/spring-boot-properties-migrator` | the migrator's two existing test classes | 4.0.11-SNAPSHOT |
| V10 | #52871 | `8fd61afa` | `a0d427d4` | `module/spring-boot-webmvc` | landed `WebMvcAutoConfigurationTests` | 4.2.1-SNAPSHOT |

## What was asked

There is one request for the whole batch
([`request.json`](../../verification/setups/boot-v01-v10-organic/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all twenty.
- **Tasks:** the task template `landed-tests`, at `tests-run` for nine cases and at `builds` for V07, with the runtime
  closure of the modules each caller uses. V01, V02, V06, V07, V08 and V10 also keep the changed module's
  `testRuntimeClasspath`, for the context runners, Mockito and Spring Test their scenarios use.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The jobs are still running. The judgment calls so far are in
[`judgments.json`](../../verification/setups/boot-v01-v10-organic/judgments.json).
