# Setup for boot-u16-u20-logging

The setup agent (Claude Opus 5.5) set up [`boot-u16-u20-logging.md`](boot-u16-u20-logging.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u16-u20-logging/`](../../verification/setups/boot-u16-u20-logging/).

The case labels `U16`–`U20` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source (core/spring-boot, `logging/`) | Boot version | Gradle |
|---|---|---|---|---|---|---|
| U16 | #50779 | `2eedeabe` | `b75932f2` | `log4j2/Log4J2LoggingSystem.java`, `logback/LogbackLoggingSystem.java` | 4.0.8-SNAPSHOT | 9.6.1 |
| U17 | #52826 | `15845e12` | `5367599f` | `java/JavaLoggingSystem.java` | 4.0.11-SNAPSHOT | 9.9.1 |
| U18 | #52434 | `8ae250cb` | `e0b90288` | `log4j2/Log4J2LoggingSystem.java` | 4.0.10-SNAPSHOT | 9.8.1 |
| U19 | #53029 | `2de84614` | `5c7849c1` | `java/JavaLoggingSystem.java` | 4.0.11-SNAPSHOT | 9.9.2 |
| U20 | #52228 | `43dfe6bb` | `4b6d48b0` | `logback/ColorConverter.java` | 4.1.2-SNAPSHOT | 9.8.1 |

Each landing also changed the matching test class (`Log4J2LoggingSystemTests`, `LogbackLoggingSystemTests`,
`JavaLoggingSystemTests`, `ColorConverterTests`), which the template runs on both sides.

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u16-u20-logging/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten commits and is not shallow, so the
  pin job reads it without the network.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of
  `core/spring-boot`: each side's original module jar and its resolved runtime scope, by coordinates and digest.
  The scope includes the logging backends the brief's callers need: Logback, `jul-to-slf4j`, `log4j-api`,
  `log4j-core`, `log4j-jul` and `spring-test` (for U19's `MockEnvironment`). `core/spring-boot` declares them
  `optional`, and Boot's `OptionalDependenciesPlugin` puts `optional` on every source set's runtime class path.
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json), with
  its conditional `-x :buildSrc:test` rule) and from each pin's Gradle wrapper: JDK 25.0.5, and Gradle 9.6.1,
  9.9.1, 9.8.1 and 9.9.2, each pinned by the publisher's checksum this machine kept.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`, with the runtime closure of `core/spring-boot`. That
  closure holds Logback and Log4j2 together, so the domain agent's caller still has to split it into the separate
  backend classpaths the brief asks for.
- **J3 (U16) and J4 (U18):** both are withheld at `tests-run` after their first attempt, with no retry. Their landed
  `Log4J2LoggingSystemTests` carries `@ConfigureClasspathToPreferLog4j2`, a `@ClassPathOverrides` of `log4j-core`
  and `log4j-slf4j-impl` 2.24.3. U16's `LogbackLoggingSystemTests` has two `jbossLogging*` tests with
  `@ClassPathOverrides` too. Spring Boot's `ModifiedClassPathClassLoader` resolves those artifacts inside the test
  JVM, from `~/.m2/repository` and then Maven Central directly. It never goes through Gradle's repository door, so
  in the sandbox every such test fails with `UnknownHostException`. That held for all 112 failed test results, and
  it happened in the fetch run already. A retry would fail the same way: `skipTests` drops only whole classes, and
  setup changes neither the template nor Spring Boot's build. So setup kept no jars for U16 or U18. Building
  `core/spring-boot` at those pins is left to a job of the domain agent's, or to a person's decision on how a test
  that resolves at run time may run (as for S19).
- **J5 (U17, U19, U20):** `tests-run` is enough for setup on U17 (26 tests), U19 (29) and U20
  (64), each proved offline. Their task jobs, which add the transplant step, wait in the queue for the early-setup
  permit. The SNAPSHOT dependencies U17 and U20 resolved (about 9 days from the fix) are reported with the
  observations and not treated as pinned upstream.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u16-u20-logging/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U16: landed-tests at `tests-run` (parent `2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d`, fix `b75932f259ccabfa8d2c628e82c8f0ce854fb225`), https://github.com/spring-projects/spring-boot/pull/50779
- U17: landed-tests at `tests-run` (parent `15845e127061aeb72719ea9dbbd6680a8718c809`, fix `5367599f12c19caa933e79ccaf1a6dd296219aa0`), https://github.com/spring-projects/spring-boot/pull/52826
- U18: landed-tests at `tests-run` (parent `8ae250cb6798ef6ebd18f71d14a10fd86a48080b`, fix `e0b90288665c06d4bead5624c61a32c2fa495895`), https://github.com/spring-projects/spring-boot/pull/52434
- U19: landed-tests at `tests-run` (parent `2de84614e20717e8c007826f880d2f9763c6c67c`, fix `5c7849c175e2c5e6db1329099887422e566c5e3e`), https://github.com/spring-projects/spring-boot/pull/53029
- U20: landed-tests at `tests-run` (parent `43dfe6bb61d28ef0a4fae559d3984d77166b5757`, fix `4b6d48b07c615da0d0cd6a029ffc80307cda6531`), https://github.com/spring-projects/spring-boot/pull/52228
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u16-u20-logging/request.json`, asked by the setup agent of llm-dlc/loops/boot-u16-u20-logging.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u16-u20-logging/input-lock.json` (pinned, 16 entries).

### What is ready, at which level, by which receipt

- U17: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9bc6671892fa69dc7c0b8b92de7935ace23dceb2453e651532b87631964310ea.json` (1 fetch run and 1 offline run(s), 26 test(s) executed). Lock entries: `revision:spring-boot@15845e127061aeb72719ea9dbbd6680a8718c809`, `revision:spring-boot@5367599f12c19caa933e79ccaf1a6dd296219aa0`, `tool:gradle-9.9.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-173156-boot-u16-u20-logging-u17-landed-tests-91927bb9`: queued.
- U19: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6bdf15d08c8dcc35cfd808b36b005120db04fdff013beac4064c00b1e1088a43.json` (1 fetch run and 1 offline run(s), 29 test(s) executed). Lock entries: `revision:spring-boot@2de84614e20717e8c007826f880d2f9763c6c67c`, `revision:spring-boot@5c7849c175e2c5e6db1329099887422e566c5e3e`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-173156-boot-u16-u20-logging-u19-landed-tests-d7946866`: queued.
- U20: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d2ec156261c7fd538cc80db4910c13f097d4b9ca8b397e5041f42bfc775ce74f.json` (1 fetch run and 1 offline run(s), 64 test(s) executed). Lock entries: `revision:spring-boot@43dfe6bb61d28ef0a4fae559d3984d77166b5757`, `revision:spring-boot@4b6d48b07c615da0d0cd6a029ffc80307cda6531`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-173156-boot-u16-u20-logging-u20-landed-tests-c3f26ff5`: queued.

### What was withheld, and why

- U16: landed-tests at `tests-run`: withheld at the consumer stage (gradle-build): step fix exited 1 in the fetch run: Execution failed for task ':core:spring-boot:test'. > There were failing tests. See the report at: file:///srv/in-the-loop/proof-data/work/20261215-175019-resolve-d5a1e525ea6e-u16-build-the-jars/20261215-175019-resolve-d5a1e525ea6e-u16-build-the-jars.001.243b0a/resolution/d5a1e525ea6e297e-6683092d/scratch-fetch/.build-U16-fix-svelrob5/tree/core/spring-boot/build/reports/tests/test/index.html Deprecated Gradle features were used in this build, making it incompatible with Gradle 10.
- U18: landed-tests at `tests-run`: withheld at the consumer stage (gradle-build): step fix exited 1 in the fetch run: Execution failed for task ':core:spring-boot:test'. > There were failing tests. See the report at: file:///srv/in-the-loop/proof-data/work/20261215-175019-resolve-46a2faa50008-u18-build-the-jars/20261215-175019-resolve-46a2faa50008-u18-build-the-jars.001.baa32c/resolution/46a2faa500083633-14c7b5b8/scratch-fetch/.build-U18-fix-5h6w924o/tree/core/spring-boot/build/reports/tests/test/index.html Deprecated Gradle features were used in this build, making it incompatible with Gradle 10.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U16-U20 By setup agent of boot-u16-u20-logging (Claude Opus 5.5): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief. It has no .routing.json sibling (briefs/accepted and llm-dlc/loops hold only the .md), and none of its five decision digests appears in any routing record in the repository. Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work. So setup prepares the pins and tasks by case label, as boot-u01-u05-archives and boot-u06-u10-json-conversion did.
- J2. Every case uses the task template landed-tests at tests-run, keeping the runtime closure of core/spring-boot (template option runtime: [core/spring-boot]), with no extra modules or classpath scopes By setup agent of boot-u16-u20-logging (Claude Opus 5.5): Each landing changed one or two production classes of core/spring-boot's logging package and the matching test classes (U16: Log4J2LoggingSystem, LogbackLoggingSystem; U17 and U19: JavaLoggingSystem; U18: Log4J2LoggingSystem; U20: ColorConverter), so the template runs those landed tests at the fix and at the parent. The brief's callers need Logback, jul-to-slf4j, log4j-api, log4j-core, log4j-jul and spring-test (MockEnvironment, for U19). core/spring-boot/build.gradle declares all of them as optional, and buildSrc's OptionalDependenciesPlugin makes every source set's runtimeClasspath extend optional (read at b75932f2), so the kept runtime scope holds them by coordinates and digest. Splitting that scope into separate Logback and Log4j2 classpaths, as the brief asks, is for the domain agent's caller and is not done here.
- J3. U16: U16 stays withheld at tests-run, after its initial attempt, with no retry: its landed tests need the network inside the test JVM, which no offline task serves By setup agent of boot-u16-u20-logging (Claude Opus 5.5): Resolution 20261215-175019-resolve-d5a1e525ea6e-u16-build-the-jars withheld readiness d5a1e525ea6e at the consumer stage: the fix step's :core:spring-boot:test failed (142 tests, 57 failed). Its landed Log4J2LoggingSystemTests carries @ConfigureClasspathToPreferLog4j2 (test-support/spring-boot-test-support), which is @ClassPathOverrides of org.apache.logging.log4j:log4j-core:2.24.3 and log4j-slf4j-impl:2.24.3. Spring Boot's ModifiedClassPathClassLoader resolves such overrides inside the test JVM with Maven Resolver, from user.home/.m2/repository and then https://repo.maven.apache.org/maven2 directly, not through the build tool, so the repository door never sees the request. The step's home is empty and the sandbox has no name resolution, so every test of that class fails with IllegalStateException caused by java.net.UnknownHostException, in the fetch run already (consumer-fetch.log of the resolution: 112 of 112 failed test results have this cause and no other). LogbackLoggingSystemTests' two jbossLogging* tests fail the same way (@ClassPathOverrides of org.jboss.logging:jboss-logging:3.5.0.Final). No template option serves a resolution made inside the test JVM: skipTests drops whole classes only, and skipping Log4J2LoggingSystemTests would still leave the two Logback methods failing. So a retry of the same task would fail identically, and setup changes neither the template nor Spring Boot's build. The domain agent has no kept jars for U16 from setup: core/spring-boot at 2eedeabe/b75932f2 is still to be built, by a job of its own (case_task at the level builds) or after a person decides how a test that resolves at run time may run, as for S19's online mark. Its claims are observations by a caller, not the landed tests, so this blocks no claim by itself.
- J4. U18: U18 stays withheld at tests-run, after its initial attempt, with no retry: its only landed test class needs the network inside the test JVM By setup agent of boot-u16-u20-logging (Claude Opus 5.5): Resolution 20261215-175019-resolve-46a2faa50008-u18-build-the-jars withheld readiness 46a2faa50008 at the consumer stage: the fix step's :core:spring-boot:test ran 57 tests and all 57 failed. Its landed Log4J2LoggingSystemTests carries @ConfigureClasspathToPreferLog4j2 (test-support/spring-boot-test-support), which is @ClassPathOverrides of org.apache.logging.log4j:log4j-core:2.24.3 and log4j-slf4j-impl:2.24.3. Spring Boot's ModifiedClassPathClassLoader resolves such overrides inside the test JVM with Maven Resolver, from user.home/.m2/repository and then https://repo.maven.apache.org/maven2 directly, not through the build tool, so the repository door never sees the request. The step's home is empty and the sandbox has no name resolution, so every test of that class fails with IllegalStateException caused by java.net.UnknownHostException, in the fetch run already (consumer-fetch.log of the resolution: 112 of 112 failed test results have this cause and no other). Log4J2LoggingSystemTests is U18's only landed test class, so skipping it would leave a tests-run task with no test to show. A retry of the same task would fail identically, and setup changes neither the template nor Spring Boot's build. The domain agent has no kept jars for U18 from setup: core/spring-boot at 8ae250cb/e0b90288 is still to be built, by a job of its own or after a person decides how a test that resolves at run time may run. U18's claims are observations of Log4J2LoggingSystem by a caller, so this blocks no claim by itself.
- J5. tests-run is enough for setup on U17, U19 and U20; their task jobs, which add the transplant step, wait in the queue for the early-setup permit By setup agent of boot-u16-u20-logging (Claude Opus 5.5): Each resolution proved its task offline (no network, empty home): U17 ran 26 landed tests (JavaLoggingSystemTests), U19 29 (JavaLoggingSystemTests) and U20 64 (ColorConverterTests), none of which uses @ClassPathOverrides or @ConfigureClasspathToPreferLog4j2 (read at the fixes). No unlisted source was asked; repo.spring.io's snapshot redirects to its storage host were followed by the door as before. The kept runtime closure of core/spring-boot has 33 entries a side. U17 resolved 38 timestamped SNAPSHOT modules up to 9.5 days before the fix commit, and U20 41 up to 9.3 days after it: the brief's claims concern Boot's own logging classes, built from the pins, so the domain agent reports those SNAPSHOT versions with its observations rather than treating them as pinned upstream. The brief's own rows (U17.4's native registry, U19's FileHandler destination, U20.4 and U20.5's successive events and restart) are left to the domain agent's observations on the kept jars.

### What a domain agent may and may not rely on

**May rely on:**

- U17 landed-tests: ready at `tests-run` by receipt `9bc6671892fa`: the task ran through with no network on the base and the bundle the receipt names, and 26 test(s) executed.
- U17 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U19 landed-tests: ready at `tests-run` by receipt `6bdf15d08c8d`: the task ran through with no network on the base and the bundle the receipt names, and 29 test(s) executed.
- U19 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U20 landed-tests: ready at `tests-run` by receipt `d2ec156261c7`: the task ran through with no network on the base and the bundle the receipt names, and 64 test(s) executed.
- U20 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U16-U20 (setup agent of boot-u16-u20-logging (Claude Opus 5.5): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief. It has no .routing.json sibling (briefs/accepted and llm-dlc/loops hold only the .md), and none of its five decision digests appears in any routing record in the repository. Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work. So setup prepares the pins and tasks by case label, as boot-u01-u05-archives and boot-u06-u10-json-conversion did.)
- Every case uses the task template landed-tests at tests-run, keeping the runtime closure of core/spring-boot (template option runtime: [core/spring-boot]), with no extra modules or classpath scopes (setup agent of boot-u16-u20-logging (Claude Opus 5.5): Each landing changed one or two production classes of core/spring-boot's logging package and the matching test classes (U16: Log4J2LoggingSystem, LogbackLoggingSystem; U17 and U19: JavaLoggingSystem; U18: Log4J2LoggingSystem; U20: ColorConverter), so the template runs those landed tests at the fix and at the parent. The brief's callers need Logback, jul-to-slf4j, log4j-api, log4j-core, log4j-jul and spring-test (MockEnvironment, for U19). core/spring-boot/build.gradle declares all of them as optional, and buildSrc's OptionalDependenciesPlugin makes every source set's runtimeClasspath extend optional (read at b75932f2), so the kept runtime scope holds them by coordinates and digest. Splitting that scope into separate Logback and Log4j2 classpaths, as the brief asks, is for the domain agent's caller and is not done here.)
- tests-run is enough for setup on U17, U19 and U20; their task jobs, which add the transplant step, wait in the queue for the early-setup permit (setup agent of boot-u16-u20-logging (Claude Opus 5.5): Each resolution proved its task offline (no network, empty home): U17 ran 26 landed tests (JavaLoggingSystemTests), U19 29 (JavaLoggingSystemTests) and U20 64 (ColorConverterTests), none of which uses @ClassPathOverrides or @ConfigureClasspathToPreferLog4j2 (read at the fixes). No unlisted source was asked; repo.spring.io's snapshot redirects to its storage host were followed by the door as before. The kept runtime closure of core/spring-boot has 33 entries a side. U17 resolved 38 timestamped SNAPSHOT modules up to 9.5 days before the fix commit, and U20 41 up to 9.3 days after it: the brief's claims concern Boot's own logging classes, built from the pins, so the domain agent reports those SNAPSHOT versions with its observations rather than treating them as pinned upstream. The brief's own rows (U17.4's native registry, U19's FileHandler destination, U20.4 and U20.5's successive events and restart) are left to the domain agent's observations on the kept jars.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `U17` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot` (33) | — |
| `U19` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot` (33) | — |
| `U20` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot` (33) | — |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- U16 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, gradle-build).
- U17 landed-tests: resolved 38 timestamped -SNAPSHOT module(s) with up to -9.5 day(s) drift from the fix commit (latest 2026-11-20T08:04:57+00:00).
- U18 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, gradle-build).
- U20 landed-tests: resolved 41 timestamped -SNAPSHOT module(s) with up to +9.3 day(s) drift from the fix commit (latest 2026-10-26T08:04:23+00:00).
- revision `2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `b75932f259ccabfa8d2c628e82c8f0ce854fb225` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `15845e127061aeb72719ea9dbbd6680a8718c809` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `5367599f12c19caa933e79ccaf1a6dd296219aa0` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `8ae250cb6798ef6ebd18f71d14a10fd86a48080b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e0b90288665c06d4bead5624c61a32c2fa495895` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `2de84614e20717e8c007826f880d2f9763c6c67c` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `5c7849c175e2c5e6db1329099887422e566c5e3e` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `43dfe6bb61d28ef0a4fae559d3984d77166b5757` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `4b6d48b07c615da0d0cd6a029ffc80307cda6531` of spring-boot is pinned by its id alone: unsigned (no signature).
- U16: U16 stays withheld at tests-run, after its initial attempt, with no retry: its landed tests need the network inside the test JVM, which no offline task serves (setup agent of boot-u16-u20-logging (Claude Opus 5.5): Resolution 20261215-175019-resolve-d5a1e525ea6e-u16-build-the-jars withheld readiness d5a1e525ea6e at the consumer stage: the fix step's :core:spring-boot:test failed (142 tests, 57 failed). Its landed Log4J2LoggingSystemTests carries @ConfigureClasspathToPreferLog4j2 (test-support/spring-boot-test-support), which is @ClassPathOverrides of org.apache.logging.log4j:log4j-core:2.24.3 and log4j-slf4j-impl:2.24.3. Spring Boot's ModifiedClassPathClassLoader resolves such overrides inside the test JVM with Maven Resolver, from user.home/.m2/repository and then https://repo.maven.apache.org/maven2 directly, not through the build tool, so the repository door never sees the request. The step's home is empty and the sandbox has no name resolution, so every test of that class fails with IllegalStateException caused by java.net.UnknownHostException, in the fetch run already (consumer-fetch.log of the resolution: 112 of 112 failed test results have this cause and no other). LogbackLoggingSystemTests' two jbossLogging* tests fail the same way (@ClassPathOverrides of org.jboss.logging:jboss-logging:3.5.0.Final). No template option serves a resolution made inside the test JVM: skipTests drops whole classes only, and skipping Log4J2LoggingSystemTests would still leave the two Logback methods failing. So a retry of the same task would fail identically, and setup changes neither the template nor Spring Boot's build. The domain agent has no kept jars for U16 from setup: core/spring-boot at 2eedeabe/b75932f2 is still to be built, by a job of its own (case_task at the level builds) or after a person decides how a test that resolves at run time may run, as for S19's online mark. Its claims are observations by a caller, not the landed tests, so this blocks no claim by itself.)
- U18: U18 stays withheld at tests-run, after its initial attempt, with no retry: its only landed test class needs the network inside the test JVM (setup agent of boot-u16-u20-logging (Claude Opus 5.5): Resolution 20261215-175019-resolve-46a2faa50008-u18-build-the-jars withheld readiness 46a2faa50008 at the consumer stage: the fix step's :core:spring-boot:test ran 57 tests and all 57 failed. Its landed Log4J2LoggingSystemTests carries @ConfigureClasspathToPreferLog4j2 (test-support/spring-boot-test-support), which is @ClassPathOverrides of org.apache.logging.log4j:log4j-core:2.24.3 and log4j-slf4j-impl:2.24.3. Spring Boot's ModifiedClassPathClassLoader resolves such overrides inside the test JVM with Maven Resolver, from user.home/.m2/repository and then https://repo.maven.apache.org/maven2 directly, not through the build tool, so the repository door never sees the request. The step's home is empty and the sandbox has no name resolution, so every test of that class fails with IllegalStateException caused by java.net.UnknownHostException, in the fetch run already (consumer-fetch.log of the resolution: 112 of 112 failed test results have this cause and no other). Log4J2LoggingSystemTests is U18's only landed test class, so skipping it would leave a tests-run task with no test to show. A retry of the same task would fail identically, and setup changes neither the template nor Spring Boot's build. The domain agent has no kept jars for U18 from setup: core/spring-boot at 8ae250cb/e0b90288 is still to be built, by a job of its own or after a person decides how a test that resolves at run time may run. U18's claims are observations of Log4J2LoggingSystem by a caller, so this blocks no claim by itself.)
