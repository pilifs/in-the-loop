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

## What was decided

All five cases are ready at `tests-run`, each at its first attempt, and nothing was withheld. The record below holds
the judgment calls J1 to J7 and their reasons. These matter most to a caller:

- **Which tests fail on the parent.** With the landed tests on the parent's code, only tests of the change fail:

  | Case | Failing on the parent |
  |---|---|
  | U46 | `shouldApplyJsonCustomizersInOrderB` |
  | U47 | `whenCustomConventionBeanIsPresentThenInterceptorUsesIt` |
  | U48 | `withCustomizerWhenCustomizerIsNullThrowsException`, in all ten concrete builder test classes |
  | U49 | `awaitTerminationPeriodShouldApply` |
  | U50 | `timeoutZeroShouldBeInterpretedAsInfinite`, `getTimeoutShouldTreatZeroAsInfinity` |

- **Class paths.** For U46, U47, U48 and U50 use
  `python3 jobs/classpath.py write RECEIPT --module MODULE --scope testRuntimeClasspath`. It holds the context runners,
  Mockito and WebFlux, which the runtime scope lacks. U49 needs only the default scope. Between the two sides only the
  changed module's own jar differs.
- **U47:** no landed test supplies an interceptor of its own, so U47.1 and U47.2 rest on the caller's observation.
- **U49 belongs on JDK 17.** Its build and tests ran there. The other cases' builds ran on JDK 25.
- **U50:** start the caller's JVM with the three `OTEL_*` variables and print them there. No landed test carries the
  mapped timeout into the SDK.

No source outside the machine's list was used, and no dependency on these class paths is a snapshot. The
[profile proposal](../../verification/setups/boot-u46-u50-customization/profile-proposal.json) asks again for JDK 17 on
the 3.5 line. Accepting it is a product change.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u46-u50-customization/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U46: landed-tests at `tests-run` (parent `d849df08b6c48d98af7c6596e61596b2637ca76f`, fix `d2b538be086aa7af6c16a3d157a19ee76ee6499e`), https://github.com/spring-projects/spring-boot/pull/50908
- U47: landed-tests at `tests-run` (parent `d413cc93ec8c3885b7ab4a83782c4282bfc0635c`, fix `3898a88eeff3fb914bd9379e634b29c21412e766`), https://github.com/spring-projects/spring-boot/pull/49730
- U48: landed-tests at `tests-run` (parent `fea4844b1a9893e164568957db2063460d3d3f03`, fix `f0e7cd9c5e997173bda5d13720e299833933d6dd`), https://github.com/spring-projects/spring-boot/pull/51509
- U49: landed-tests at `tests-run` (parent `37186284e411489c96455cf627c53c69aa44b7b9`, fix `fa8765717de572ca9db3fb27f50e8fbe1046ef56`), https://github.com/spring-projects/spring-boot/pull/50225
- U50: landed-tests at `tests-run` (parent `cfdaceca6eba4bc587ef71950ef6f9e48068babc`, fix `7af5fd93030caeb1216c75819b49ee162bf73953`), https://github.com/spring-projects/spring-boot/pull/52878
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u46-u50-customization/request.json`, asked by the setup agent of llm-dlc/loops/boot-u46-u50-customization.md (Claude Opus 5.6), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u46-u50-customization/input-lock.json` (pinned, 18 entries).

### What is ready, at which level, by which receipt

- U46: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/042f81c298991e975a581d4202ab49fb8d7e8dbd796586d44326ca3389adda78.json` (1 fetch run and 1 offline run(s), 35 test(s) executed). Lock entries: `revision:spring-boot@d2b538be086aa7af6c16a3d157a19ee76ee6499e`, `revision:spring-boot@d849df08b6c48d98af7c6596e61596b2637ca76f`, `tool:gradle-9.5.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-112727-boot-u46-u50-customi-u46-landed-tests-71c54b9d`: passed.
- U47: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0ad9a0f348a8628f4882aa8693b609c1e6cc026ac4fc4ddc53cb05bfef4a3e3f.json` (1 fetch run and 1 offline run(s), 25 test(s) executed). Lock entries: `revision:spring-boot@3898a88eeff3fb914bd9379e634b29c21412e766`, `revision:spring-boot@d413cc93ec8c3885b7ab4a83782c4282bfc0635c`, `tool:gradle-9.4.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-112727-boot-u46-u50-customi-u47-landed-tests-ad25374e`: passed.
- U48: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/b6292c3b197ad250ce5b64b00a38fdb4621e6220a7e601a1ae6430457aed2075.json` (1 fetch run and 1 offline run(s), 484 test(s) executed). Lock entries: `revision:spring-boot@f0e7cd9c5e997173bda5d13720e299833933d6dd`, `revision:spring-boot@fea4844b1a9893e164568957db2063460d3d3f03`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-112727-boot-u46-u50-customi-u48-landed-tests-b91dc370`: passed.
- U49: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/4df4919fa5675f82167840eeda93b451e336fbaf3b5b9bd4239b7ad59835c333.json` (1 fetch run and 1 offline run(s), 26 test(s) executed). Lock entries: `revision:spring-boot@37186284e411489c96455cf627c53c69aa44b7b9`, `revision:spring-boot@fa8765717de572ca9db3fb27f50e8fbe1046ef56`, `tool:gradle-8.14.4`, `tool:jdk-17.0.21-9`. Job `20261222-112727-boot-u46-u50-customi-u49-landed-tests-e99b5da3`: passed.
- U50: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d74799477f511d8f437d85f68d6c0da02ad03cca4a0728bd6747ba7c32592d10.json` (1 fetch run and 1 offline run(s), 295 test(s) executed). Lock entries: `revision:spring-boot@7af5fd93030caeb1216c75819b49ee162bf73953`, `revision:spring-boot@cfdaceca6eba4bc587ef71950ef6f9e48068babc`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-112727-boot-u46-u50-customi-u50-landed-tests-40d32711`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `U46` | `landed-tests` | `tests-run` | 35 | `fails` (1 failing / 18) | yes |
| `U47` | `landed-tests` | `tests-run` | 25 | `fails` (1 failing / 13) | yes |
| `U48` | `landed-tests` | `tests-run` | 484 | `fails` (10 failing / 247) | yes |
| `U49` | `landed-tests` | `tests-run` | 26 | `fails` (1 failing / 13) | yes |
| `U50` | `landed-tests` | `tests-run` | 295 | `fails` (2 failing / 148) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U46-U50 By setup agent of boot-u46-u50-customization (Claude Opus 5.6): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief, and it has no .routing.json sibling. The brief asks for missing comparisons to be registered inside the owning workspace. Registration belongs to the domain run (brief_queue.py project-register answers only there), as in the Boot U batches before this one.
- J2. Every case uses the task template landed-tests at tests-run and keeps the runtime closure of its changed module. U46, U47, U48 and U50 also keep that module's testRuntimeClasspath By setup agent of boot-u46-u50-customization (Claude Opus 5.6): The brief's scenarios for U46, U47 and U50 use Boot Test's context runners, U47 a mock convention, and U48 a WebFlux type. The modules' build files take spring-boot-test and spring-webflux for tests only, so the runtime closure does not have to hold them. U49 needs the module and Spring Context alone, which is a declared api dependency.
- J3. U49: U49 builds and runs its tests on JDK 17 (17.0.21+9), not on the build profile's JDK 25 By setup agent of boot-u46-u50-customization (Claude Opus 5.6): Its pins are 3.5.15-SNAPSHOT, whose wrapper names Gradle 8.14.4, which does not run on Java 25. The .sdkmanrc at the fix names java=17.0.18-librca. U22, U31 to U33, U40 and U42, on the same line, were made ready this way. A caller for this case belongs on 17 as well, or its different runtime is to be stated.
- J4. The level tests-run is enough for the brief's claims on all five cases, and nothing is withheld or set up from released inputs By setup agent of boot-u46-u50-customization (Claude Opus 5.6): Both pins of every case build offline, and the landed tests pass at the fix. On the parent's code only tests this landing added or changed fail: 1 of 18 for U46, 1 of 13 for U47, 10 of 247 for U48 (one inherited null check in each concrete builder test), 1 of 13 for U49 and 2 of 148 for U50. The claims themselves are the domain agent's to observe: no landed test covers every row.
- J5. The kept scopes serve as the callers' class paths: on each, both sides have the same names in the same order, and only the changed module's own jar differs in bytes By setup agent of boot-u46-u50-customization (Claude Opus 5.6): Generated with classpath.py write from the five receipts and compared by digest. For U46, U47 and U50 take testRuntimeClasspath: it holds spring-boot-test, AssertJ and Mockito, which the runtime scope lacks. For U48 it adds Spring WebFlux 7.0.9. U49's runtime scope holds Spring Context 6.2.18. No dependency on any of them comes at a SNAPSHOT version.
- J6. U47: The failing landed test of U47 does not show the user-supplied interceptor of U47.1 and U47.2 By setup agent of boot-u46-u50-customization (Claude Opus 5.6): The test that fails on the parent is whenCustomConventionBeanIsPresentThenInterceptorUsesIt, which supplies a convention and not an interceptor. That part of the change is seen by no landed test. The class path also holds grpc-kotlin-stub and context-propagation, so a coroutine interceptor can appear beside the observed one: look beans up by the concrete type, as the brief says.
- J7. U50: No landed test of U50 carries the mapped timeout into the SDK, and the setup's test JVMs had none of the brief's OTEL variables set by the request By setup agent of boot-u46-u50-customization (Claude Opus 5.6): The two tests that fail on the parent check the mapped string and its conversion. The landed logging test passes on the parent too, because it is given the finite duration directly. The post-processor's public constructor reads System.getenv, so the caller's own JVM has to be started with the three variables and to print them.

**Not yet in a build profile:**

- U49: its own setting is in no build profile (jdk: 17). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- U46 landed-tests: ready at `tests-run` by receipt `042f81c29899`: the task ran through with no network on the base and the bundle the receipt names, and 35 test(s) executed.
- U46 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 18 test(s)): upstream test discrimination confirmed.
- U46 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U47 landed-tests: ready at `tests-run` by receipt `0ad9a0f348a8`: the task ran through with no network on the base and the bundle the receipt names, and 25 test(s) executed.
- U47 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 13 test(s)): upstream test discrimination confirmed.
- U47 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U48 landed-tests: ready at `tests-run` by receipt `b6292c3b197a`: the task ran through with no network on the base and the bundle the receipt names, and 484 test(s) executed.
- U48 landed-tests: landed tests transplanted onto the parent code failed (10 failing out of 247 test(s)): upstream test discrimination confirmed.
- U48 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U49 landed-tests: ready at `tests-run` by receipt `4df4919fa567`: the task ran through with no network on the base and the bundle the receipt names, and 26 test(s) executed.
- U49 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 13 test(s)): upstream test discrimination confirmed.
- U49 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U50 landed-tests: ready at `tests-run` by receipt `d74799477f51`: the task ran through with no network on the base and the bundle the receipt names, and 295 test(s) executed.
- U50 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 148 test(s)): upstream test discrimination confirmed.
- U50 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- Every case uses the task template landed-tests at tests-run and keeps the runtime closure of its changed module. U46, U47, U48 and U50 also keep that module's testRuntimeClasspath (setup agent of boot-u46-u50-customization (Claude Opus 5.6): The brief's scenarios for U46, U47 and U50 use Boot Test's context runners, U47 a mock convention, and U48 a WebFlux type. The modules' build files take spring-boot-test and spring-webflux for tests only, so the runtime closure does not have to hold them. U49 needs the module and Spring Context alone, which is a declared api dependency.)
- The level tests-run is enough for the brief's claims on all five cases, and nothing is withheld or set up from released inputs (setup agent of boot-u46-u50-customization (Claude Opus 5.6): Both pins of every case build offline, and the landed tests pass at the fix. On the parent's code only tests this landing added or changed fail: 1 of 18 for U46, 1 of 13 for U47, 10 of 247 for U48 (one inherited null check in each concrete builder test), 1 of 13 for U49 and 2 of 148 for U50. The claims themselves are the domain agent's to observe: no landed test covers every row.)
- The kept scopes serve as the callers' class paths: on each, both sides have the same names in the same order, and only the changed module's own jar differs in bytes (setup agent of boot-u46-u50-customization (Claude Opus 5.6): Generated with classpath.py write from the five receipts and compared by digest. For U46, U47 and U50 take testRuntimeClasspath: it holds spring-boot-test, AssertJ and Mockito, which the runtime scope lacks. For U48 it adds Spring WebFlux 7.0.9. U49's runtime scope holds Spring Context 6.2.18. No dependency on any of them comes at a SNAPSHOT version.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `U46` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-graphql` (81) | 18B+0E / 18B+0E |
| `U47` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-grpc-server` (73) | 11B+0E / 11B+0E |
| `U48` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-http-client` (63) | 12B+0E / 12B+0E |
| `U49` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot` (220) | 0B+1E / 0B+1E |
| `U50` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-opentelemetry` (45) | 7B+0E / 7B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- revision `d849df08b6c48d98af7c6596e61596b2637ca76f` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `d2b538be086aa7af6c16a3d157a19ee76ee6499e` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `d413cc93ec8c3885b7ab4a83782c4282bfc0635c` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `3898a88eeff3fb914bd9379e634b29c21412e766` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `fea4844b1a9893e164568957db2063460d3d3f03` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `f0e7cd9c5e997173bda5d13720e299833933d6dd` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `37186284e411489c96455cf627c53c69aa44b7b9` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `fa8765717de572ca9db3fb27f50e8fbe1046ef56` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `cfdaceca6eba4bc587ef71950ef6f9e48068babc` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `7af5fd93030caeb1216c75819b49ee162bf73953` of spring-boot is pinned by its id alone: unsigned (no signature).
- U47: The failing landed test of U47 does not show the user-supplied interceptor of U47.1 and U47.2 (setup agent of boot-u46-u50-customization (Claude Opus 5.6): The test that fails on the parent is whenCustomConventionBeanIsPresentThenInterceptorUsesIt, which supplies a convention and not an interceptor. That part of the change is seen by no landed test. The class path also holds grpc-kotlin-stub and context-propagation, so a coroutine interceptor can appear beside the observed one: look beans up by the concrete type, as the brief says.)
- U50: No landed test of U50 carries the mapped timeout into the SDK, and the setup's test JVMs had none of the brief's OTEL variables set by the request (setup agent of boot-u46-u50-customization (Claude Opus 5.6): The two tests that fail on the parent check the mapped string and its conversion. The landed logging test passes on the parent too, because it is given the finite duration directly. The post-processor's public constructor reads System.getenv, so the caller's own JVM has to be started with the three variables and to print them.)
