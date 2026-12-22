# Setup for boot-u36-u40-loading-tests

The setup agent (Claude Opus 5.6) set up [`boot-u36-u40-loading-tests.md`](boot-u36-u40-loading-tests.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u36-u40-loading-tests/`](../../verification/setups/boot-u36-u40-loading-tests/).

The case labels `U36`–`U40` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module | Landed test | Boot version | Gradle | JDK |
|---|---|---|---|---|---|---|---|---|
| U36 | #52284 | `6d94aa43` | `1434d211` | `loader/spring-boot-loader` | `LoadableNamesTests` | 4.2.0-SNAPSHOT | 9.8.1 | 25.0.5 |
| U37 | #51708 | `96f5c74b` | `252dce03` | `module/spring-boot-devtools` | `DevToolsPropertyDefaultsPostProcessorTests` (new) | 4.0.9-SNAPSHOT | 9.7.0 | 25.0.5 |
| U38 | #51841 | `76cc1459` | `f4fb0592` | `module/spring-boot-devtools` | `ClassLoaderFilesResourcePatternResolverTests` | 4.2.0-SNAPSHOT | 9.7.0 | 25.0.5 |
| U39 | #51489 | `133572f6` | `9581d49f` | `core/spring-boot-test` | `TypeExcludeFiltersContextCustomizerFactoryTests` | 4.2.0-SNAPSHOT | 9.7.0 | 25.0.5 |
| U40 | #50456 | `3a37d166` | `596e9059` | `spring-boot-project/spring-boot-test` | `ApplicationContextAssertProviderTests` | 3.5.15-SNAPSHOT | 8.14.5 | 17.0.21 |

## What was asked

There is one request for the five cases
([`request.json`](../../verification/setups/boot-u36-u40-loading-tests/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **Tasks:** the task template `landed-tests` at `tests-run` for every case, with the runtime closure of the
  changed module. U37, U39 and U40 also keep its `testRuntimeClasspath`.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. JDK 17 for
  U40, on the 3.5.x line, is set in the request.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

All five cases are ready at `tests-run`, each at its first attempt, and nothing was withheld. The record holds the
judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J5 (replaces J2):** every case uses the task template and keeps the runtime closure of its changed module. U37,
  U39 and U40 also keep the module's `testRuntimeClasspath`, the only one with Logback. Write it with
  `python3 jobs/classpath.py write RECEIPT --module MODULE --scope testRuntimeClasspath`. J2 wrongly said that U37's
  runtime closure leaves the optional web libraries out.
- **J6 (U37):** both of its class paths hold `spring-web` and `jakarta.servlet-api`. For a caller without them, use
  `--without` with `--why`. Setup has run no caller on such a class path.
- **J3 (U40):** the 3.5 line's Gradle 8.14.5 does not run on Java 25, so this case builds on JDK 17.
  [`profile-proposal.json`](../../verification/setups/boot-u36-u40-loading-tests/profile-proposal.json) proposes that
  for the build profile again. Accepting it is a product change, not setup's.
- **J4:** the pin job read Gradle 8.14.5's checksum from its publisher.
- **J7:** `tests-run` is enough. Only the changed module's contents differ between the two sides of a case.
- **J8 (U39):** Spring Framework comes at 7.1.0-SNAPSHOT, built 57 days after the fix. It is the same on both sides,
  but the observed route uses it, so state the build with the results.
- **J9 (U36):** the loader's runtime closure is its own jar, so the snapshots its build resolved do not reach a caller.
- **J10 (U40):** Spring GraphQL comes at a later snapshot that the observed API does not use. Unchanged sibling jars
  differ in bytes but not in entries, so compare them by entries.

What the landed tests say about the change, run on the parent's code:

| Case | Result on the parent | The tests that fail there |
|---|---|---|
| U36 | 5 of 7 fail | `isValidClassNameWhenNotJavaIdentifierReturnsTrue`, `isValidClassNameWhenInvalidReturnsFalse`, `isValidWhenPackageNameInBadCharRangeReturnsFalse`, `isValidWhenPackageNameWithEscapesReturnsTrue`, `isValidWhenSimpleClassNameDoesNotEnforcePackageRules` |
| U37 | 1 of 4 fails | `postProcessWhenReactiveWebEnvironmentLogsWebLoggingHint` |
| U38 | 1 of 15 fails | `getResourceWhenManyFilesAreDeletedShouldCheckResourceOnlyOnce` |
| U39 | 3 of 12 fail | `getContextCustomizerWhenSuperclassHasAnnotationShouldIncludeTypeExcludeFilters`, `getContextCustomizerWhenEnclosingClassHasAnnotationsTypeExcludeFilters`, `getContextCustomizerWhenDeeplyNestedShouldIncludeAllEnclosingExcludeFilters` |
| U40 | 1 of 18 fails | `getWhenSupplierIsNullShouldThrowException` |

The brief's rows go further than these tests, so they rest on the domain agent's own observations.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u36-u40-loading-tests/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U36: landed-tests at `tests-run` (parent `6d94aa43a2289d117055aed5fd4ee70a46eaf052`, fix `1434d2112bb979f6464e283d7a17ab728bf40ce4`), https://github.com/spring-projects/spring-boot/pull/52284
- U37: landed-tests at `tests-run` (parent `96f5c74b03045d83367d09908f1194c30bd4af4e`, fix `252dce0361dd91c6283181150377189017dd420f`), https://github.com/spring-projects/spring-boot/pull/51708
- U38: landed-tests at `tests-run` (parent `76cc14590082c0badd0d74bf921ea5b0499266c7`, fix `f4fb05920474541c58b66d92dc57c6b067d4ba96`), https://github.com/spring-projects/spring-boot/pull/51841
- U39: landed-tests at `tests-run` (parent `133572f6cb31ae096241405255705e7181ac7144`, fix `9581d49f66f19eb7bebca116aaed537d44b48100`), https://github.com/spring-projects/spring-boot/pull/51489
- U40: landed-tests at `tests-run` (parent `3a37d166396b9dcf07cce48779462407d8d54fb0`, fix `596e9059e18e7ba3ba4f189209236284f46f251b`), https://github.com/spring-projects/spring-boot/pull/50456
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u36-u40-loading-tests/request.json`, asked by the setup agent of llm-dlc/loops/boot-u36-u40-loading-tests.md (Claude Opus 5.6), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u36-u40-loading-tests/input-lock.json` (pinned, 16 entries).

### What is ready, at which level, by which receipt

- U36: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/76867861d7baaae45c41140e8d6378111211ab6983896c0a36a3be23c0f9dbed.json` (1 fetch run and 1 offline run(s), 11 test(s) executed). Lock entries: `revision:spring-boot@1434d2112bb979f6464e283d7a17ab728bf40ce4`, `revision:spring-boot@6d94aa43a2289d117055aed5fd4ee70a46eaf052`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-073744-boot-u36-u40-loading-u36-landed-tests-d59c029a`: passed.
- U37: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0c61b15cb46929ec3ffb69c03ee4c4531711772d5bd871a3bf68e159aec0ad39.json` (1 fetch run and 1 offline run(s), 4 test(s) executed). Lock entries: `revision:spring-boot@252dce0361dd91c6283181150377189017dd420f`, `revision:spring-boot@96f5c74b03045d83367d09908f1194c30bd4af4e`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-073744-boot-u36-u40-loading-u37-landed-tests-baf3b47e`: passed.
- U38: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/29ca00e0f6cf754c65abe8457b8b71466a07ec1ed9c507b331d482800f3225e5.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-boot@76cc14590082c0badd0d74bf921ea5b0499266c7`, `revision:spring-boot@f4fb05920474541c58b66d92dc57c6b067d4ba96`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-073744-boot-u36-u40-loading-u38-landed-tests-46b049cc`: passed.
- U39: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d26bf4673af90a1f04d0c6efe42625000780b7a378591ea5e0fc7b911994f491.json` (1 fetch run and 1 offline run(s), 17 test(s) executed). Lock entries: `revision:spring-boot@133572f6cb31ae096241405255705e7181ac7144`, `revision:spring-boot@9581d49f66f19eb7bebca116aaed537d44b48100`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-073744-boot-u36-u40-loading-u39-landed-tests-77aa4cbd`: passed.
- U40: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/b3be1518b217da86698ac70bbb7e48b3140906f8285250e6bab58f7328a78427.json` (1 fetch run and 1 offline run(s), 36 test(s) executed). Lock entries: `revision:spring-boot@3a37d166396b9dcf07cce48779462407d8d54fb0`, `revision:spring-boot@596e9059e18e7ba3ba4f189209236284f46f251b`, `tool:gradle-8.14.5`, `tool:jdk-17.0.21-9`. Job `20261222-073744-boot-u36-u40-loading-u40-landed-tests-d9f464ba`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `U36` | `landed-tests` | `tests-run` | 11 | `fails` (5 failing / 7) | yes |
| `U37` | `landed-tests` | `tests-run` | 4 | `fails` (1 failing / 4) | yes |
| `U38` | `landed-tests` | `tests-run` | 27 | `fails` (1 failing / 15) | yes |
| `U39` | `landed-tests` | `tests-run` | 17 | `fails` (3 failing / 12) | yes |
| `U40` | `landed-tests` | `tests-run` | 36 | `fails` (1 failing / 18) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U36-U40 By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief, and it has no .routing.json sibling. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares pins and tasks by case label, as the Boot U batches before this one did.
- J2. ~~withdrawn, replaced by J5~~ Every case uses the task template landed-tests at tests-run and keeps the runtime closure of its changed module. U37, U39 and U40 also keep that module's testRuntimeClasspath By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): U37 needs Spring Web for the servlet row and an INFO-capable logging backend, which DevTools takes as optional or for its tests only. U39 loads every ContextCustomizerFactory that spring-boot-test registers and U40 needs AssertJ, which that module declares optional. The module's testRuntimeClasspath is one resolution by the build itself. The runtime closure is kept beside it, so U37 can also be observed without the optional web libraries. U36's caller needs only the loader and the JDK, and U38's only DevTools and Spring Context, so those two keep the runtime closure alone.
- J3. U40: U40 builds and runs its tests on JDK 17 (17.0.21+9), not on the build profile's JDK 25 By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): Its pins are on the 3.5.x line, whose wrapper names Gradle 8.14.5, which does not run on Java 25. The .sdkmanrc at the fix names java=17.0.18-librca. U31 to U33 of boot-u31-u35-actuator, on the same line, were made ready this way. A caller for this case belongs on 17 as well, or its different runtime is to be stated.
- J4. The pin job asks the network (pinNetwork: fetch) for the publisher's checksum of gradle-8.14.5-bin.zip By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): U40's wrapper names Gradle 8.14.5 with no distributionSha256Sum, and the task template found no kept checksum for it on this machine. Without the network the pin job could not pin it. Two earlier setups pinned the same distribution from the same address on services.gradle.org.
- J5. Every case uses the task template landed-tests at tests-run and keeps the runtime closure of its changed module. U37, U39 and U40 also keep that module's testRuntimeClasspath, for Logback and the build's test libraries By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): J2 said the runtime closure of U37 leaves the optional web libraries out. The receipt shows otherwise: Boot's build puts optional dependencies on the runtime class path, so spring-web 7.0.9 and jakarta.servlet-api are in it, and AssertJ is in the runtime closures of U39 and U40. No kept closure lacks spring-web except U36's, which is the loader jar alone. Only a testRuntimeClasspath has Logback: U37's holds logback-classic 1.5.38. U38's runtime closure has DevTools, Spring Context 7.1.0-M2 and commons-logging, which is what its caller needs. Replaces J2.
- J6. U37: U37's kept class paths do not by themselves give a reactive caller without the servlet stack: both hold spring-web and jakarta.servlet-api By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): The brief asks that optional web libraries stay off the parent class path when their visibility is checked. ConfigurableWebEnvironment, the servlet name DevTools looks up, is in spring-web. StandardReactiveWebEnvironment is in core/spring-boot, which both closures hold. For a caller without the web libraries, jobs/classpath.py write takes --without with --why and records the exception. Which jars to leave out is the domain agent's choice, and setup has not run a caller on such a class path.
- J7. tests-run is enough for setup on all five cases, and no further task is needed: each side's original jars and class paths are kept, and only the changed module's contents differ between parent and fix By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): Each task built both pins and ran its tests offline with none failing, at the first attempt: U36 11, U37 4, U38 27, U39 17, U40 36. The landed tests fail on the parent's code where the change is: five of LoadableNamesTests (U36), postProcessWhenReactiveWebEnvironmentLogsWebLoggingHint (U37), getResourceWhenManyFilesAreDeletedShouldCheckResourceOnlyOnce (U38), the superclass, enclosing class and deeply nested tests of TypeExcludeFiltersContextCustomizerFactoryTests (U39), and getWhenSupplierIsNullShouldThrowException (U40). jobs/classpath.py writes every kept class path with the same names in the same order on both sides. No source outside the machine's list was asked.
- J8. U39: U39 stays on the Spring Framework 7.1.0-SNAPSHOT that repo.spring.io served, a build eight weeks newer than the pins By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): Its pins name 7.1.0-SNAPSHOT, so there is no exact upstream to pin. The files are 7.1.0-20261113.124602-603, 57 days after the fix, and Reactor and Micrometer come as snapshots of November too. The same files are on both sides, so the difference between the sides is Boot's own. The observed route does use Spring's SpringFactoriesLoader, merged annotations and application context, so the domain agent should state this build with U39's results.
- J9. U36: The snapshots U36 resolved touch its build and tests only: the loader's runtime closure is its own jar with no dependency By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): The pins name Spring Framework 7.1.0-SNAPSHOT, and the build resolved 7.1.0-20261113.124602-603, 26 days after the fix. The loader takes spring-core as compileOnly. A caller with the loader jar and the JDK loads none of these files.
- J10. U40: U40 stays on the Spring GraphQL 1.4.6-SNAPSHOT that repo.spring.io served, 16 days newer than the fix, and its unchanged sibling jars are to be compared by entries By setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): spring-boot-dependencies names that snapshot at the pins. The file is the same on both sides, and ApplicationContextAssertProvider does not use GraphQL. Spring Framework is the release 6.2.18. spring-boot and spring-boot-test-support differ in bytes between parent and fix but have the same digest over their entries, as in the 3.5.x cases of boot-u31-u35-actuator. Only spring-boot-test has different entries.

**Not yet in a build profile:**

- U40: its own setting is in no build profile (jdk: 17). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- U36 landed-tests: ready at `tests-run` by receipt `76867861d7ba`: the task ran through with no network on the base and the bundle the receipt names, and 11 test(s) executed.
- U36 landed-tests: landed tests transplanted onto the parent code failed (5 failing out of 7 test(s)): upstream test discrimination confirmed.
- U36 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U37 landed-tests: ready at `tests-run` by receipt `0c61b15cb469`: the task ran through with no network on the base and the bundle the receipt names, and 4 test(s) executed.
- U37 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 4 test(s)): upstream test discrimination confirmed.
- U37 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U38 landed-tests: ready at `tests-run` by receipt `29ca00e0f6cf`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- U38 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 15 test(s)): upstream test discrimination confirmed.
- U38 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U39 landed-tests: ready at `tests-run` by receipt `d26bf4673af9`: the task ran through with no network on the base and the bundle the receipt names, and 17 test(s) executed.
- U39 landed-tests: landed tests transplanted onto the parent code failed (3 failing out of 12 test(s)): upstream test discrimination confirmed.
- U39 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U40 landed-tests: ready at `tests-run` by receipt `b3be1518b217`: the task ran through with no network on the base and the bundle the receipt names, and 36 test(s) executed.
- U40 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 18 test(s)): upstream test discrimination confirmed.
- U40 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `U36` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `loader/spring-boot-loader` (0) | 1B+0E / 1B+0E |
| `U37` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 0 JVMs | `module/spring-boot-devtools` (58) | 17B+0E / 17B+0E |
| `U38` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-devtools` (57) | 12B+0E / 12B+0E |
| `U39` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-test` (106) | 3B+0E / 3B+0E |
| `U40` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot-test` (109) | 0B+3E / 0B+3E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- U36 landed-tests: resolved 32 timestamped -SNAPSHOT module(s) with up to +32.4 day(s) drift from the fix commit (latest 2026-11-20T08:05:11+00:00).
- U37 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- U39 landed-tests: resolved 33 timestamped -SNAPSHOT module(s) with up to +63.9 day(s) drift from the fix commit (latest 2026-11-20T08:05:11+00:00).
- U40 landed-tests: resolved 2 timestamped -SNAPSHOT module(s) with up to +15.7 day(s) drift from the fix commit (latest 2026-06-10T07:30:48+00:00).
- revision `6d94aa43a2289d117055aed5fd4ee70a46eaf052` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `1434d2112bb979f6464e283d7a17ab728bf40ce4` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `96f5c74b03045d83367d09908f1194c30bd4af4e` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `252dce0361dd91c6283181150377189017dd420f` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `76cc14590082c0badd0d74bf921ea5b0499266c7` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `f4fb05920474541c58b66d92dc57c6b067d4ba96` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `133572f6cb31ae096241405255705e7181ac7144` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9581d49f66f19eb7bebca116aaed537d44b48100` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `3a37d166396b9dcf07cce48779462407d8d54fb0` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `596e9059e18e7ba3ba4f189209236284f46f251b` of spring-boot is pinned by its id alone: unsigned (no signature).
- U37: U37's kept class paths do not by themselves give a reactive caller without the servlet stack: both hold spring-web and jakarta.servlet-api (setup agent of boot-u36-u40-loading-tests (Claude Opus 5.6): The brief asks that optional web libraries stay off the parent class path when their visibility is checked. ConfigurableWebEnvironment, the servlet name DevTools looks up, is in spring-web. StandardReactiveWebEnvironment is in core/spring-boot, which both closures hold. For a caller without the web libraries, jobs/classpath.py write takes --without with --why and records the exception. Which jars to leave out is the domain agent's choice, and setup has not run a caller on such a class path.)
