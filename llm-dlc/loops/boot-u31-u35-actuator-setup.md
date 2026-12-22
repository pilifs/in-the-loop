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

## What was decided

All five cases are ready at `tests-run`, each at its first attempt, and nothing was withheld. The record holds the
judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template and keeps the runtime closure of its changed module. U31, U33, U34 and U35
  also keep the module's `testRuntimeClasspath`, with the context runner, AssertJ, Mockito and JUnit. Write it with
  `python3 jobs/classpath.py write RECEIPT --module MODULE --scope testRuntimeClasspath`.
- **J3 and J6 (U31):** the landed test lies under `module/`, which the 3.5.x build does not include. The task ran the
  actuator's existing `MappingsEndpointTests` instead, which cannot tell the fix from the parent. The landed test
  itself has not been run.
- **J4 (U31, U32, U33):** the 3.5 line's Gradle 8.14.4 does not run on Java 25, so these build on JDK 17.
  [`profile-proposal.json`](../../verification/setups/boot-u31-u35-actuator/profile-proposal.json) proposes that for
  the build profile again. Accepting it is a product change, not setup's.
- **J5:** `tests-run` is enough. Only the changed module's contents differ between the two sides of a case.
- **J7 (U31, U33):** Spring GraphQL comes at 1.4.6-SNAPSHOT, built 28 days after the pins. It is the same file on both
  sides, and the observed endpoints do not use it.
- **J8 (U31, U32, U33):** unchanged sibling jars differ in bytes between the sides but not in their entries, so compare
  them by entries.

What the landed tests say about the change, run on the parent's code:

| Case | Result on the parent | The tests that fail there |
|---|---|---|
| U31 | the landed test is not built | none: the 4 existing tests pass |
| U32 | 1 of 17 fails | `responseWhenPatternIsInvalidThrowsInvalidEndpointRequestException` |
| U33 | 3 of 15 fail | `aopProxyDoesNotLeakAdvisedInternals`, `aopProxyTargetingAnotherProxyIsUnwrapped`, `aopProxyWithUnresolvableTarget` |
| U34 | 1 of 3 fails | `ldapIsUpWhenVersionIsUnavailable` |
| U35 | 2 of 49 fail | `getServerWhenIncludeOverallHealthIsFalseReturnsNull`, `whenIncludeOverallHealthIsFalseDoesNotReportOverallHealth` |

The brief's rows go further than these tests, so they rest on the domain agent's own observations.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u31-u35-actuator/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U31: landed-tests at `tests-run` (parent `f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a`, fix `9b00740823bf57ebd96c0c3b854625db39a89581`), https://github.com/spring-projects/spring-boot/pull/50373
- U32: landed-tests at `tests-run` (parent `b36edad27d3139cbb0971de1224454311cf20bd4`, fix `a35de55979193dc307e136d457a53e8fdc4f8aae`), https://github.com/spring-projects/spring-boot/pull/49942
- U33: landed-tests at `tests-run` (parent `328c65daeaeaa3e821bf0264433fa078325d9922`, fix `c66ea4136776e91022faf8f0e9e1ac3b1b71f474`), https://github.com/spring-projects/spring-boot/pull/50273
- U34: landed-tests at `tests-run` (parent `67d7523f522a6925ea4357da12ea3531ed18f628`, fix `fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220`), https://github.com/spring-projects/spring-boot/pull/51441
- U35: landed-tests at `tests-run` (parent `d107f342f06ba4cc6b95cacc0e1bf91d646406d1`, fix `ace30667b88cb92237105522fc48e8d9fbe1ca5c`), https://github.com/spring-projects/spring-boot/pull/50799
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u31-u35-actuator/request.json`, asked by the setup agent of llm-dlc/loops/boot-u31-u35-actuator.md (Claude Opus 5.6), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u31-u35-actuator/input-lock.json` (pinned, 16 entries).

### What is ready, at which level, by which receipt

- U31: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/e7f65d53408c9cce5668b8c8b0d2584d3fc4bc1013134d76f608015e812d50d4.json` (1 fetch run and 1 offline run(s), 8 test(s) executed). Lock entries: `revision:spring-boot@9b00740823bf57ebd96c0c3b854625db39a89581`, `revision:spring-boot@f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a`, `tool:gradle-8.14.4`, `tool:jdk-17.0.21-9`. Job `20261222-045808-boot-u31-u35-actuato-u31-landed-tests-1fbbbdb8`: passed.
- U32: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/82e568016a8f73d3428df118457e62b13ee9b1edd91ed64dc2eb5565423cc008.json` (1 fetch run and 1 offline run(s), 33 test(s) executed). Lock entries: `revision:spring-boot@a35de55979193dc307e136d457a53e8fdc4f8aae`, `revision:spring-boot@b36edad27d3139cbb0971de1224454311cf20bd4`, `tool:gradle-8.14.4`, `tool:jdk-17.0.21-9`. Job `20261222-045808-boot-u31-u35-actuato-u32-landed-tests-78392a16`: passed.
- U33: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9ba0f0750b1f28dd256d132edb8775d83297f1a6b3a1d88b1b89ef45c24b824a.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-boot@328c65daeaeaa3e821bf0264433fa078325d9922`, `revision:spring-boot@c66ea4136776e91022faf8f0e9e1ac3b1b71f474`, `tool:gradle-8.14.4`, `tool:jdk-17.0.21-9`. Job `20261222-045808-boot-u31-u35-actuato-u33-landed-tests-87298d97`: passed.
- U34: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a36d82713b647a750431c5d05a1d59c49eeb208362b412860171676aa678deef.json` (1 fetch run and 1 offline run(s), 5 test(s) executed). Lock entries: `revision:spring-boot@67d7523f522a6925ea4357da12ea3531ed18f628`, `revision:spring-boot@fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-045808-boot-u31-u35-actuato-u34-landed-tests-6b01fef1`: passed.
- U35: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/38661104d3d36fba759fd8ea18c587d3d3f8aa5c42f80096aa76b24c251bb714.json` (1 fetch run and 1 offline run(s), 96 test(s) executed). Lock entries: `revision:spring-boot@ace30667b88cb92237105522fc48e8d9fbe1ca5c`, `revision:spring-boot@d107f342f06ba4cc6b95cacc0e1bf91d646406d1`, `tool:gradle-9.6.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-045808-boot-u31-u35-actuato-u35-landed-tests-a07a3a80`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `U31` | `landed-tests` | `tests-run` | 8 | `passes` (4 passed) | no |
| `U32` | `landed-tests` | `tests-run` | 33 | `fails` (1 failing / 17) | yes |
| `U33` | `landed-tests` | `tests-run` | 27 | `fails` (3 failing / 15) | yes |
| `U34` | `landed-tests` | `tests-run` | 5 | `fails` (1 failing / 3) | yes |
| `U35` | `landed-tests` | `tests-run` | 96 | `fails` (2 failing / 49) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U31-U35 By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief, and it has no .routing.json sibling. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares pins and tasks by case label, as the Boot U batches before this one did.
- J2. Every case uses the task template landed-tests at tests-run and keeps the runtime closure of its changed module. U31, U33, U34 and U35 also keep that module's testRuntimeClasspath, for the context runner and mocks By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): The changed modules take spring-boot-test and Mockito for their tests only, so their runtime closure has no ApplicationContextRunner. The Boot U26-U30 setup joined that closure with core/spring-boot-test's own, which gave a class path no build ran, with two versions of some libraries. The module's testRuntimeClasspath is one resolution by the build itself. U32's caller needs only the actuator and Spring Core, so it keeps the runtime closure alone.
- J3. U31: U31 names the existing MappingsEndpointTests of spring-boot-project/spring-boot-actuator as its test, not the landed file By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): The landing added its test as module/spring-boot-actuator/src/test/java/.../MappingsEndpointTests.java. settings.gradle at the fix includes spring-boot-project:spring-boot-actuator and no project under module/, so the pinned build never compiles that file, and the template would have asked Gradle for a project that does not exist. The existing class has the same full name, is unchanged by the landing and exercises the same endpoint. Laying the landed file over it would change the pinned tree, which setup does not do.
- J4. U31, U32 and U33 build and run their tests on JDK 17 (17.0.21+9), not on the build profile's JDK 25 By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): Their pins are on the 3.5.x line, whose wrapper names Gradle 8.14.4, which does not run on Java 25. The .sdkmanrc at U31's fix names java=17.0.18-librca. U22 of boot-u21-u25-diagnostics, on the same line, was made ready this way. A caller for these cases belongs on 17 as well, or its different runtime is to be stated.
- J5. tests-run is enough for setup on all five cases, and no further task is needed: each side's original jar and class paths are kept, and only the changed module's contents differ between parent and fix By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): Each task built both pins and ran its tests offline with none failing, at the first attempt: U31 8, U32 33, U33 27, U34 5, U35 96. On the parent's code the landed tests fail where the change is: EnvironmentEndpointTests.responseWhenPatternIsInvalidThrowsInvalidEndpointRequestException (U32), the three aopProxy tests of ConfigurationPropertiesReportEndpointSerializationTests (U33), LdapHealthIndicatorTests.ldapIsUpWhenVersionIsUnavailable (U34), and getServerWhenIncludeOverallHealthIsFalseReturnsNull and whenIncludeOverallHealthIsFalseDoesNotReportOverallHealth (U35). jobs/classpath.py writes every kept class path with the same names in the same order on both sides, and no library is there at two versions. The testRuntimeClasspath of U31, U33, U34 and U35 (written with --scope testRuntimeClasspath) holds spring-boot-test, AssertJ, Mockito and JUnit. U34's and U35's runtime closures hold spring-boot-health, and U35's grpc-services 1.81.0 and spring-grpc-core 1.1.0. No source outside the machine's list was asked.
- J6. U31: U31's tests say nothing about the parent link: the class that ran is the module's existing one, and the landed test was not run by any task By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): The four existing tests pass on the parent and on the fix, by design. The transplant laid the landed file at its own path under module/, which the 3.5.x build ignores, so its verdict of passes is about the existing class and is no evidence against the fix. The landed file can be read at the fix, and U31's testRuntimeClasspath has the context runner, AssertJ and the JUnit engine it needs, so the domain agent can compile it outside the pinned tree. U31.1 to U31.4 rest on the domain agent's own observation.
- J7. U31 and U33 stay on the Spring GraphQL 1.4.6-SNAPSHOT that repo.spring.io served, a build four weeks newer than the pins By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): spring-boot-dependencies names 1.4.6-SNAPSHOT at these pins, so there is no exact upstream to pin. The file is spring-graphql-1.4.6-20260610.073048-13, 28 days after the fixes. The same file is on both sides, and the endpoints the brief observes (MappingsEndpoint with no mapping provider, ConfigurationPropertiesReportEndpoint) do not use it. U32's pin names the release 1.4.5. The domain agent should report the version if a caller loads it.
- J8. In U31, U32 and U33 the unchanged sibling jars (spring-boot and, in U31 and U33, spring-boot-autoconfigure, spring-boot-test and spring-boot-test-support) differ in bytes between parent and fix, but not in their entries By setup agent of boot-u31-u35-actuator (Claude Opus 5.6): The receipts' inventories give each of these jars the same digest over its entries on both sides, and a different digest of the file. Only the changed actuator jar has different entries. In U34 and U35, on Gradle 9, the unchanged jars are equal byte for byte. Compare the 3.5.x siblings by entries: a comparison by file digest would report a difference that is only packaging.

**Not yet in a build profile:**

- U31: its own setting is in no build profile (jdk: 17). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.
- U32: its own setting is in no build profile (jdk: 17). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.
- U33: its own setting is in no build profile (jdk: 17). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- U31 landed-tests: ready at `tests-run` by receipt `e7f65d53408c`: the task ran through with no network on the base and the bundle the receipt names, and 8 test(s) executed.
- U31 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U32 landed-tests: ready at `tests-run` by receipt `82e568016a8f`: the task ran through with no network on the base and the bundle the receipt names, and 33 test(s) executed.
- U32 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 17 test(s)): upstream test discrimination confirmed.
- U32 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U33 landed-tests: ready at `tests-run` by receipt `9ba0f0750b1f`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- U33 landed-tests: landed tests transplanted onto the parent code failed (3 failing out of 15 test(s)): upstream test discrimination confirmed.
- U33 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U34 landed-tests: ready at `tests-run` by receipt `a36d82713b64`: the task ran through with no network on the base and the bundle the receipt names, and 5 test(s) executed.
- U34 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 3 test(s)): upstream test discrimination confirmed.
- U34 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U35 landed-tests: ready at `tests-run` by receipt `38661104d3d3`: the task ran through with no network on the base and the bundle the receipt names, and 96 test(s) executed.
- U35 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 49 test(s)): upstream test discrimination confirmed.
- U35 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `U31` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot-actuator` (205) | 0B+5E / 0B+5E |
| `U32` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot-actuator` (205) | 0B+2E / 0B+2E |
| `U33` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot-actuator` (205) | 0B+5E / 0B+5E |
| `U34` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-ldap` (35) | 8B+0E / 8B+0E |
| `U35` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-grpc-server` (73) | 11B+0E / 11B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- U31 landed-tests: landed tests transplanted onto the parent code passed (4 test(s), 0 failing): the landed test(s) alone do not discriminate fix from parent.
- U31 landed-tests: resolved 2 timestamped -SNAPSHOT module(s) with up to +28.5 day(s) drift from the fix commit (latest 2026-06-10T07:30:48+00:00).
- U33 landed-tests: resolved 2 timestamped -SNAPSHOT module(s) with up to +28.3 day(s) drift from the fix commit (latest 2026-06-10T07:30:48+00:00).
- revision `f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9b00740823bf57ebd96c0c3b854625db39a89581` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `b36edad27d3139cbb0971de1224454311cf20bd4` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a35de55979193dc307e136d457a53e8fdc4f8aae` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `328c65daeaeaa3e821bf0264433fa078325d9922` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `c66ea4136776e91022faf8f0e9e1ac3b1b71f474` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `67d7523f522a6925ea4357da12ea3531ed18f628` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `d107f342f06ba4cc6b95cacc0e1bf91d646406d1` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `ace30667b88cb92237105522fc48e8d9fbe1ca5c` of spring-boot is pinned by its id alone: unsigned (no signature).
- U31: U31's tests say nothing about the parent link: the class that ran is the module's existing one, and the landed test was not run by any task (setup agent of boot-u31-u35-actuator (Claude Opus 5.6): The four existing tests pass on the parent and on the fix, by design. The transplant laid the landed file at its own path under module/, which the 3.5.x build ignores, so its verdict of passes is about the existing class and is no evidence against the fix. The landed file can be read at the fix, and U31's testRuntimeClasspath has the context runner, AssertJ and the JUnit engine it needs, so the domain agent can compile it outside the pinned tree. U31.1 to U31.4 rest on the domain agent's own observation.)
