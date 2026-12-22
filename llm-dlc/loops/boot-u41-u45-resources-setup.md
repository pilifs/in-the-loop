# Setup for boot-u41-u45-resources

The setup agent (Claude Opus 5.6) set up [`boot-u41-u45-resources.md`](boot-u41-u45-resources.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u41-u45-resources/`](../../verification/setups/boot-u41-u45-resources/).

The case labels `U41`–`U45` come from the brief. `U45-latin1` is this setup's own label. None is an example id.

| Case | PR | Parent | Fix | Module | Landed tests | Boot version | Gradle | Build JDK |
|---|---|---|---|---|---|---|---|---|
| U41 | #52508 | `fc1dc39b` | `099ddaeb` | `loader/spring-boot-loader` | `NestedJarFileTests`, `ZipContentTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U42 | #50382 | `0ecdaa65` | `f6ef0c1f` | `spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform` | `LogUpdateEventTests`, `ContentTests` | 3.5.15-SNAPSHOT | 8.14.4 | 17.0.21 |
| U43 | #52828 | `095685d8` | `68f823ce` | `buildpack/spring-boot-buildpack-platform` and `core/spring-boot-docker-compose` | `ImageReferenceTests` in each | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |
| U44 | #53002 | `d93dbb17` | `e27cc0d1` | `buildpack/spring-boot-buildpack-platform` | `MappedObjectTests` | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |
| U45 | #53040 | `e910a218` | `925a616d` | `core/spring-boot` | `ConfigTreePropertySourceTests` | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |
| U45-latin1 | #53040 | as U45 | as U45 | as U45, for its tests only | the same, on JDK 17 with an ISO-8859-1 default | 4.0.11-SNAPSHOT | 9.9.2 | 25.0.5 |

## What was asked

There is one request for the whole batch
([`request.json`](../../verification/setups/boot-u41-u45-resources/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **Tasks:** the task template `landed-tests` at `tests-run` for every case. U41 to U45 keep the runtime closure of
  each changed module.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper. The request
  sets JDK 17 for U42, on the 3.5.x line, and pins JDK 17 beside JDK 25 for U45's Latin-1 runner.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

All six cases are ready at `tests-run`, and nothing is withheld. The judgment calls are J1 to J11 in the record below.
These matter most to a caller:

- **Which tests fail on the parent.** With the landed tests on the parent's code, only tests of the change fail:

  | Case | Failing on the parent |
  |---|---|
  | U41 | `jarGetCommentWhenHasNoCommentAlignsWithJdkJar`, `getCommentWhenNoCommentReturnsNull` |
  | U42 | `ofFileWhenFileTooLargeThrowsException`, and `readAllWhenPayloadSizeExceedsIntMaxReturnsErrorEvent`, which is outside the brief's claim |
  | U43 | in each parser's `ImageReferenceTests`: `my..app`, `my._app`, `my-_app` and `my---app` |
  | U44 | `valueAtWhenMethodNameHasNoPropertyThrowsException` |
  | U45 | none, under the project's UTF-8 test JVMs |
  | U45-latin1 | `getPropertyAsStringWhenContentIsNotAsciiDecodesUtf8` |

- **U45 needs a Latin-1 JVM.** Use U45's jars with the pinned JDK 17.0.21+9 and `-Dfile.encoding=ISO-8859-1`. Print the
  release and the default charset in the observing process: the Latin-1 test run recorded neither.
- **Class paths.** `python3 jobs/classpath.py write RECEIPT --module MODULE` gives each one. Between the two sides only
  the changed module's own jar differs. U43 needs one class path for each parser's module.
- **U42 belongs on JDK 17.** Its build and tests ran there. The other cases' builds ran on JDK 25.
- **U45's snapshots.** Its pins name `-SNAPSHOT` dependencies. Both sides use the same files, but micrometer and
  reactor-core are builds from after the merge.

No source outside the machine's list was used. The [profile proposal](../../verification/setups/boot-u41-u45-resources/profile-proposal.json)
asks again for JDK 17 on the 3.5 line. Accepting it is a product change.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u41-u45-resources/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U41: landed-tests at `tests-run` (parent `fc1dc39b342644ada72cc43f39ad7abde976ac67`, fix `099ddaebbc753f9a6a713019965e1b88220b4b5d`), https://github.com/spring-projects/spring-boot/pull/52508
- U42: landed-tests at `tests-run` (parent `0ecdaa659e8ee465b30ec950f2ca59a8f75380e3`, fix `f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a`), https://github.com/spring-projects/spring-boot/pull/50382
- U43: landed-tests at `tests-run` (parent `095685d86c7e268ba3d2175df1001b8f406b25e4`, fix `68f823ceabc77d1786ec0ff416bb128dc13ce93b`), https://github.com/spring-projects/spring-boot/pull/52828
- U44: landed-tests at `tests-run` (parent `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd`, fix `e27cc0d10a1d2ae929429e8c0b690a74c4229078`), https://github.com/spring-projects/spring-boot/pull/53002
- U45: landed-tests at `tests-run` (parent `e910a218832e0ab547ac4d02c28b9a12524d4b83`, fix `925a616daafee1648e0b5d0da14a2b6fced85938`), https://github.com/spring-projects/spring-boot/pull/53040
- U45-latin1: landed-tests at `tests-run` (parent `e910a218832e0ab547ac4d02c28b9a12524d4b83`, fix `925a616daafee1648e0b5d0da14a2b6fced85938`), https://github.com/spring-projects/spring-boot/pull/53040
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u41-u45-resources/request.json`, asked by the setup agent of llm-dlc/loops/boot-u41-u45-resources.md (Claude Opus 5.6), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u41-u45-resources/input-lock.json` (pinned, 16 entries).

### What is ready, at which level, by which receipt

- U41: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7818e99f67b7a9d808a6a9b4e37c0cc640029d7ea8585b99e50d9f389a069426.json` (1 fetch run and 1 offline run(s), 146 test(s) executed). Lock entries: `revision:spring-boot@099ddaebbc753f9a6a713019965e1b88220b4b5d`, `revision:spring-boot@fc1dc39b342644ada72cc43f39ad7abde976ac67`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-092219-boot-u41-u45-resourc-u41-landed-tests-f2be1cc4`: passed.
- U42: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/fa5981dfbe0e5b58ca55d98cfc308b0961bf0d72ca2808d4989cb281ce55f645.json` (1 fetch run and 1 offline run(s), 20 test(s) executed). Lock entries: `revision:spring-boot@0ecdaa659e8ee465b30ec950f2ca59a8f75380e3`, `revision:spring-boot@f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a`, `tool:gradle-8.14.4`, `tool:jdk-17.0.21-9`. Job `20261222-092219-boot-u41-u45-resourc-u42-landed-tests-21f18e46`: passed.
- U43: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/cea7f50487bbd3be28b9cb61d7cbc662f9fd04580945107bf3c77c5c0524a694.json` (1 fetch run and 1 offline run(s), 114 test(s) executed). Lock entries: `revision:spring-boot@095685d86c7e268ba3d2175df1001b8f406b25e4`, `revision:spring-boot@68f823ceabc77d1786ec0ff416bb128dc13ce93b`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-092219-boot-u41-u45-resourc-u43-landed-tests-b7ba8918`: passed.
- U44: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/4f281bbe3bfbda4adfd13730cd3ab49c91060142885876dfb523284ffed035b1.json` (1 fetch run and 1 offline run(s), 17 test(s) executed). Lock entries: `revision:spring-boot@d93dbb17cbffa7d5e76f27efcb7cd79a009250cd`, `revision:spring-boot@e27cc0d10a1d2ae929429e8c0b690a74c4229078`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-092219-boot-u41-u45-resourc-u44-landed-tests-a1e4be07`: passed.
- U45: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/82bbe78779c1279d6a59dba614593a962b890fcb51cd81dd1dd26bc72927d902.json` (1 fetch run and 1 offline run(s), 53 test(s) executed). Lock entries: `revision:spring-boot@925a616daafee1648e0b5d0da14a2b6fced85938`, `revision:spring-boot@e910a218832e0ab547ac4d02c28b9a12524d4b83`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-092219-boot-u41-u45-resourc-u45-landed-tests-1ba12563`: passed.
- U45-latin1: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ae8343004c4265147770fbe29ebb5c8c0e488ab6ab6f37c494cdc61e15f75748.json` (1 fetch run and 1 offline run(s), 53 test(s) executed). Lock entries: `revision:spring-boot@925a616daafee1648e0b5d0da14a2b6fced85938`, `revision:spring-boot@e910a218832e0ab547ac4d02c28b9a12524d4b83`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-092219-boot-u41-u45-resourc-u45-latin1-landed-te-c01c2129`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `U41` | `landed-tests` | `tests-run` | 146 | `fails` (2 failing / 74) | yes |
| `U42` | `landed-tests` | `tests-run` | 20 | `fails` (2 failing / 11) | yes |
| `U43` | `landed-tests` | `tests-run` | 114 | `fails` (8 failing / 67) | yes |
| `U44` | `landed-tests` | `tests-run` | 17 | `fails` (1 failing / 9) | yes |
| `U45` | `landed-tests` | `tests-run` | 53 | `passes` (27 passed) | no |
| `U45-latin1` | `landed-tests` | `tests-run` | 53 | `fails` (1 failing / 27) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U41-U45 By setup agent of boot-u41-u45-resources (Claude Opus 5.6): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief, and it has no .routing.json sibling. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares pins and tasks by case label, as the Boot U batches before this one did.
- J2. Every case uses the task template landed-tests at tests-run and keeps the runtime closure of its changed modules. U43 keeps two closures, the buildpack platform's and Docker Compose's By setup agent of boot-u41-u45-resources (Claude Opus 5.6): Each observation is of the shipped module called through its public API. Every library a caller names in the brief (Jackson 3 and Spring Core for U44, Spring Core for U42 and U45) is a declared dependency of the changed module, so the build's own runtime closure should hold it, and no test class path is asked for. The brief says a single parser gives U43 only partial coverage, so both modules are built at both pins.
- J3. U42: U42 builds and runs its tests on JDK 17 (17.0.21+9), not on the build profile's JDK 25 By setup agent of boot-u41-u45-resources (Claude Opus 5.6): Its pins are 3.5.15-SNAPSHOT, whose wrapper names Gradle 8.14.4, which does not run on Java 25. The .sdkmanrc at the fix names java=17.0.18-librca. U22, U31 to U33 and U40, on the same line, were made ready this way. A caller for this case belongs on 17 as well, or its different runtime is to be stated.
- J4. U45: JDK 17.0.21+9 is pinned as a tool of U45 beside the JDK 25 its build runs on By setup agent of boot-u41-u45-resources (Claude Opus 5.6): The brief asks for a JDK 17 runner started with a Latin-1 default charset. The build of the 4.0 line needs Java 25 and compiles for release 17, so the jars are the build's own and the runner is a second pinned input.
- J5. U45-latin1: A sixth case, U45-latin1, has U45's two pins and runs the landed tests on JDK 17 in test JVMs whose default charset is set to ISO-8859-1 By setup agent of boot-u41-u45-resources (Claude Opus 5.6): The project's build starts its test JVMs with UTF-8, where the landed regression should pass on the parent's code too, so U45 alone would not show the test failing before the change. The flags change the charset of the whole build JVM, so they are kept out of U45, whose jars are built with the project's own settings. The case is for the tests only: it keeps no runtime closure, and callers use U45's jars.
- J6. The level tests-run is enough for the brief's claims on all five cases, and nothing is withheld or set up from released inputs By setup agent of boot-u41-u45-resources (Claude Opus 5.6): Both pins of every case build offline. The landed tests pass at the fix, and on the parent's code exactly the tests of the change fail: 2 of 74 for U41, 2 of 11 for U42 (one of them is the Docker log event test, outside the brief's claim), 8 of 67 for U43 (four in each parser), 1 of 9 for U44 and 1 of 27 for U45-latin1. The claims themselves are the domain agent's to observe: no landed test covers every row.
- J7. The kept closures serve as the callers' class paths: classpath.py write gives the same names in the same order on both sides, and only the changed module's own jar differs in bytes By setup agent of boot-u41-u45-resources (Claude Opus 5.6): Generated from the six receipts' closures and compared by digest. U41 is the loader jar alone. U42 has Spring Core 6.2.18 and Jackson 2.21.3. U43 and U44 have Spring Core 7.0.11 and Jackson 3 (3.1.8 and 3.1.9), and U43's Compose closure has the sibling jars of spring-boot and spring-boot-autoconfigure, equal on both sides. U45 has Spring Core 7.0.12-SNAPSHOT. This confirms what J2 expected of the closures.
- J8. U45-latin1: U45's regression is shown by U45-latin1 and not by U45: getPropertyAsStringWhenContentIsNotAsciiDecodesUtf8 fails on the parent only in the ISO-8859-1 test JVMs By setup agent of boot-u41-u45-resources (Claude Opus 5.6): On the parent's code all 27 tests pass under the project's UTF-8 setting and this one fails under ISO-8859-1. The two cases resolved the same snapshot files by digest, so the test settings are the difference. Both the JDK and the charset differ between the two runs, so this pair alone does not say which one matters.
- J9. U45-latin1: The Latin-1 run does not record the test JVM's own release or default charset By setup agent of boot-u41-u45-resources (Claude Opus 5.6): The build ran on JDK 25. That its test JVMs ran on JDK 17 follows from the pin's ToolchainPlugin, which gives every Test task the launcher toolchainVersion names, and the charset follows from the flag and the failing test. Neither was read inside the test JVM. The brief asks for the default charset to be verified in the observing process, so the caller prints both itself.
- J10. U45: U45's snapshot dependencies are not evidence of what Spring Boot's merge was built against By setup agent of boot-u41-u45-resources (Claude Opus 5.6): Its pins name -SNAPSHOT versions. The class path holds Spring Framework 7.0.12-20261210.155841-5, from before the merge (2026-12-10T23:41Z), but micrometer 1.16.10-20261211.092332-16 and reactor-core 3.8.10-20261215.083538-2, from after it. Both sides use the same files by digest, so a difference between them comes from the changed module. The receipt's snapshotDrift list names 20 of its 37 modules and leaves out Spring Framework: read the builds from classpath.py instead.
- J11. U45-latin1: U45-latin1's Gradle flags are not proposed for the build profile By setup agent of boot-u41-u45-resources (Claude Opus 5.6): They set the test JDK and default charset for one regression. In the profile they would change every later Spring Boot case. The record will go on listing them as in no profile, and that is intended.

**Not yet in a build profile:**

- U42: its own setting is in no build profile (jdk: 17). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.
- U45-latin1: its own setting is in no build profile (gradleFlags: -PtoolchainVersion=17 -Dorg.gradle.jvmargs=-Xmx3g -Dfile.encoding=ISO-8859-1): U45's landed test sees the defect only in a JVM whose default charset is not UTF-8. toolchainVersion is Spring Boot's own property for the JDK its test tasks run on. Gradle starts each test JVM with the build JVM's default charset, which gradle.properties sets to UTF-8 and this flag sets to ISO-8859-1. Only this case's test runs need it.. Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- U41 landed-tests: ready at `tests-run` by receipt `7818e99f67b7`: the task ran through with no network on the base and the bundle the receipt names, and 146 test(s) executed.
- U41 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 74 test(s)): upstream test discrimination confirmed.
- U41 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U42 landed-tests: ready at `tests-run` by receipt `fa5981dfbe0e`: the task ran through with no network on the base and the bundle the receipt names, and 20 test(s) executed.
- U42 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 11 test(s)): upstream test discrimination confirmed.
- U42 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U43 landed-tests: ready at `tests-run` by receipt `cea7f50487bb`: the task ran through with no network on the base and the bundle the receipt names, and 114 test(s) executed.
- U43 landed-tests: landed tests transplanted onto the parent code failed (8 failing out of 67 test(s)): upstream test discrimination confirmed.
- U43 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U44 landed-tests: ready at `tests-run` by receipt `4f281bbe3bfb`: the task ran through with no network on the base and the bundle the receipt names, and 17 test(s) executed.
- U44 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 9 test(s)): upstream test discrimination confirmed.
- U44 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U45 landed-tests: ready at `tests-run` by receipt `82bbe78779c1`: the task ran through with no network on the base and the bundle the receipt names, and 53 test(s) executed.
- U45 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U45-latin1 landed-tests: ready at `tests-run` by receipt `ae8343004c42`: the task ran through with no network on the base and the bundle the receipt names, and 53 test(s) executed.
- U45-latin1 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 27 test(s)): upstream test discrimination confirmed.
- U45-latin1 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U45-latin1 landed-tests: it is given a setting of its own by the request (`this-case`), beside what the repository's profile holds.
- The level tests-run is enough for the brief's claims on all five cases, and nothing is withheld or set up from released inputs (setup agent of boot-u41-u45-resources (Claude Opus 5.6): Both pins of every case build offline. The landed tests pass at the fix, and on the parent's code exactly the tests of the change fail: 2 of 74 for U41, 2 of 11 for U42 (one of them is the Docker log event test, outside the brief's claim), 8 of 67 for U43 (four in each parser), 1 of 9 for U44 and 1 of 27 for U45-latin1. The claims themselves are the domain agent's to observe: no landed test covers every row.)
- The kept closures serve as the callers' class paths: classpath.py write gives the same names in the same order on both sides, and only the changed module's own jar differs in bytes (setup agent of boot-u41-u45-resources (Claude Opus 5.6): Generated from the six receipts' closures and compared by digest. U41 is the loader jar alone. U42 has Spring Core 6.2.18 and Jackson 2.21.3. U43 and U44 have Spring Core 7.0.11 and Jackson 3 (3.1.8 and 3.1.9), and U43's Compose closure has the sibling jars of spring-boot and spring-boot-autoconfigure, equal on both sides. U45 has Spring Core 7.0.12-SNAPSHOT. This confirms what J2 expected of the closures.)
- U45-latin1: U45's regression is shown by U45-latin1 and not by U45: getPropertyAsStringWhenContentIsNotAsciiDecodesUtf8 fails on the parent only in the ISO-8859-1 test JVMs (setup agent of boot-u41-u45-resources (Claude Opus 5.6): On the parent's code all 27 tests pass under the project's UTF-8 setting and this one fails under ISO-8859-1. The two cases resolved the same snapshot files by digest, so the test settings are the difference. Both the JDK and the charset differ between the two runs, so this pair alone does not say which one matters.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `U41` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `loader/spring-boot-loader` (0) | 1B+0E / 1B+0E |
| `U42` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform` (19) | 0B+1E / 0B+1E |
| `U43` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 2 / 2 JVMs | `buildpack/spring-boot-buildpack-platform` (19), `core/spring-boot-docker-compose` (14) | 4B+0E / 4B+0E |
| `U44` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `buildpack/spring-boot-buildpack-platform` (19) | 1B+0E / 1B+0E |
| `U45` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot` (33) | 1B+0E / 1B+0E |
| `U45-latin1` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests`, `this-case` | 1 / 1 JVMs | — | 1B+0E / 1B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- U45 landed-tests: landed tests transplanted onto the parent code passed (27 test(s), 0 failing): the landed test(s) alone do not discriminate fix from parent.
- revision `fc1dc39b342644ada72cc43f39ad7abde976ac67` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `099ddaebbc753f9a6a713019965e1b88220b4b5d` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `0ecdaa659e8ee465b30ec950f2ca59a8f75380e3` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `095685d86c7e268ba3d2175df1001b8f406b25e4` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `68f823ceabc77d1786ec0ff416bb128dc13ce93b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e27cc0d10a1d2ae929429e8c0b690a74c4229078` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e910a218832e0ab547ac4d02c28b9a12524d4b83` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `925a616daafee1648e0b5d0da14a2b6fced85938` of spring-boot is pinned by its id alone: unsigned (no signature).
- U45-latin1: The Latin-1 run does not record the test JVM's own release or default charset (setup agent of boot-u41-u45-resources (Claude Opus 5.6): The build ran on JDK 25. That its test JVMs ran on JDK 17 follows from the pin's ToolchainPlugin, which gives every Test task the launcher toolchainVersion names, and the charset follows from the flag and the failing test. Neither was read inside the test JVM. The brief asks for the default charset to be verified in the observing process, so the caller prints both itself.)
- U45: U45's snapshot dependencies are not evidence of what Spring Boot's merge was built against (setup agent of boot-u41-u45-resources (Claude Opus 5.6): Its pins name -SNAPSHOT versions. The class path holds Spring Framework 7.0.12-20261210.155841-5, from before the merge (2026-12-10T23:41Z), but micrometer 1.16.10-20261211.092332-16 and reactor-core 3.8.10-20261215.083538-2, from after it. Both sides use the same files by digest, so a difference between them comes from the changed module. The receipt's snapshotDrift list names 20 of its 37 modules and leaves out Spring Framework: read the builds from classpath.py instead.)
