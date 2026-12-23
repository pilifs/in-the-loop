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
| V03 | #53003 | `e27cc0d1` | `aaae5bb0` | `module/spring-boot-mongodb` | landed `PropertiesMongoConnectionDetailsTests`, without one method that needs DNS | 4.0.11-SNAPSHOT |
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

All ten cases are ready: V07 at `builds`, the others at `tests-run`. V03 needed one retry, the others none. The record
below holds the judgment calls J1 to J14. These matter most to a caller:

- **V03's retry.** Both sides built at the first attempt, but the landed method `protocolCanBeConfigured()` parses a
  `mongodb+srv` address, which needs a DNS query, and a job has no network. It failed the same way on both sides, and
  the landing did not touch it. The retry names the class's other 17 methods, which hold all four assertions the
  landing added. No claim of the brief uses that protocol.
- **Which tests fail on the parent.** With the landed tests on the parent's code, only tests of the change fail:

  | Case | Failing on the parent |
  |---|---|
  | V01 | `namedChannelWithInProcessTargetIsCreated` |
  | V02 | six `customizeWhenMax…` tests: minus one, other negatives and too big, each for message and metadata |
  | V03 | `databaseHasDefaultWhenNotConfigured`, `authenticationDatabaseCanBeConfigured`, `replicaSetCanBeNull`, `replicaSetCanBeBlank` |
  | V04 | `lombokDataProperties` |
  | V08 | `ofDecodesEncodedUrisWhenNoPortIsSpecified`, `ofDecodesEncodedDefaultVirtualHostWhenNoPortIsSpecified` |
  | V10 | `shouldCustomizeResources`, `shouldCustomizeResourcesWhenResourceChainIsEnabled` |

  V05, V06 and V09 pass all of theirs (2, 67 and 16). Their landings changed none of the tests this setup runs, so
  that says nothing about the change. V07's record says
  `does-not-build`. That is no finding about the change: with no test to name, Gradle built everything, and the
  documentation build wanted Node.
- **V03 changes a second text.** One of its four failing tests sets an authentication database and no replica set. By
  the source, the parent's option list then starts with an empty string, so a separator comes before `authSource`. The
  brief's claims cover only the replica set. The parent's exact text was not recorded here.
- **V05's two sides are the same bytes.** The landing changed the source of all five modules, and `javac` made the
  same class files from both forms. All 20 kept jars have equal digests. The ten other changed main classes are not
  covered by this setup.
- **Class paths** come from `python3 jobs/classpath.py write RECEIPT` with these options. Only the changed module's
  own jar differs between the two sides, and in V05 none does:

  | Case | Options |
  |---|---|
  | V01 | `--module module/spring-boot-grpc-client --scope testRuntimeClasspath --without io.grpc:grpc-netty-shaded --why TEXT` |
  | V02 | `--module module/spring-boot-grpc-server --scope testRuntimeClasspath --without io.grpc:grpc-netty-shaded --why TEXT` |
  | V03 | `--module module/spring-boot-mongodb` |
  | V04 | `--module configuration-metadata/spring-boot-configuration-processor --module core/spring-boot`; for Lombok, the processor module with `--scope lombok` |
  | V05 | `--module` for each of its five modules |
  | V06, V07, V08, V10 | the module, with `--scope testRuntimeClasspath` |
  | V09 | `--module module/spring-boot-liquibase --module core/spring-boot-properties-migrator --without :module:spring-boot-actuator-autoconfigure --why TEXT` |

  V01 and V02 need the exception because their test scopes hold both Netty transports. V09 needs it because
  Liquibase's scope brings in one of the other jars whose metadata changed. V10's path has no `webjars-locator-lite`,
  as the brief wants.
- **V01 and V02 stand on snapshot builds** of Spring Framework and Micrometer, and V02 also of Spring Security and
  Reactor Core. J12 names each build. The receipts pin them by digest, and both sides use the same files.

No source outside the machine's list was used.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-v01-v10-organic/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- V01: landed-tests at `tests-run` (parent `05c8ed6977e1f6efe40897da09f94992bee503bf`, fix `f28642af3ed7ec3480af952a7eda2eb90e54b7e4`), https://github.com/spring-projects/spring-boot/pull/52984
- V02: landed-tests at `tests-run` (parent `9787e53cbc00107478564624ff1ff08b390f761b`, fix `effdb9c2a66597b2e648336a672157aefd3d84e1`), https://github.com/spring-projects/spring-boot/pull/52802
- V03: landed-tests at `tests-run` (parent `e27cc0d10a1d2ae929429e8c0b690a74c4229078`, fix `aaae5bb09c4f38c0038c9390c1f51727cbd9ee04`), https://github.com/spring-projects/spring-boot/pull/53003
- V04: landed-tests at `tests-run` (parent `9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2`, fix `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd`), https://github.com/spring-projects/spring-boot/pull/53001
- V05: landed-tests at `tests-run` (parent `494e3a1ae58f14d1956cf131752bf0d1a102c9fa`, fix `7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c`), https://github.com/spring-projects/spring-boot/pull/52994
- V06: landed-tests at `tests-run` (parent `685e40924f3df4340d4e2e868baa8b39e245e090`, fix `891261b19b118605bb91bd5d279c21392ed0beb8`), https://github.com/spring-projects/spring-boot/pull/52925
- V07: landed-tests at `builds` (parent `79d3cc26509620e47d9f3db445795b4984b6f567`, fix `906029c2a9b33ef5052141a91eac5de8177ede9d`), https://github.com/spring-projects/spring-boot/pull/52898
- V08: landed-tests at `tests-run` (parent `702af5e07240a15435e07c5ffee42d1103986187`, fix `61c339f1b03494b64048c5dc378e8c5bd90b3e5f`), https://github.com/spring-projects/spring-boot/pull/52819
- V09: landed-tests at `tests-run` (parent `fbf092964d437bb92ffa7b75c3c6c0f405c8b666`, fix `94454de261456c8f81d8f2b14904c3627250f813`), https://github.com/spring-projects/spring-boot/pull/52810
- V10: landed-tests at `tests-run` (parent `8fd61afa69e2559a86390f01aff2c17c45f21f52`, fix `a0d427d4b53e22dacc61b99efcdedc5243b19366`), https://github.com/spring-projects/spring-boot/pull/52871
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-v01-v10-organic/request.json`, asked by the setup agent of briefs/accepted/boot-v01-v10-organic.md (Claude Opus 5.6), following the /run-setup skill's steps; the input lock is `verification/setups/boot-v01-v10-organic/input-lock.json` (pinned, 23 entries).

### What is ready, at which level, by which receipt

- V01: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/624a81355565288a97dcfaaf137882db2ac06b9e75850f3a6676fa82c06a6039.json` (1 fetch run and 1 offline run(s), 69 test(s) executed). Lock entries: `revision:spring-boot@05c8ed6977e1f6efe40897da09f94992bee503bf`, `revision:spring-boot@f28642af3ed7ec3480af952a7eda2eb90e54b7e4`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v01-landed-tests-9edeca0d`: passed.
- V02: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/4442145b60ac075525450e4b936574966e9d74ccc487a3cb1e80f04450e7902f.json` (1 fetch run and 1 offline run(s), 12 test(s) executed). Lock entries: `revision:spring-boot@9787e53cbc00107478564624ff1ff08b390f761b`, `revision:spring-boot@effdb9c2a66597b2e648336a672157aefd3d84e1`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v02-landed-tests-700d1251`: passed.
- V03: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/f3942e6c58a6a97c62a5dda724b260c91e9aae5c3c8fe9202b27a431fb2403ff.json` (1 fetch run and 1 offline run(s), 58 test(s) executed). Lock entries: `revision:spring-boot@aaae5bb09c4f38c0038c9390c1f51727cbd9ee04`, `revision:spring-boot@e27cc0d10a1d2ae929429e8c0b690a74c4229078`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v03-landed-tests-fb3d35ed`: passed.
- V04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/3fc6454a32a270f5c4ff3539723e4e4b4dca99178bfaeeed24473789fbb89b9e.json` (1 fetch run and 1 offline run(s), 20 test(s) executed). Lock entries: `revision:spring-boot@9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2`, `revision:spring-boot@d93dbb17cbffa7d5e76f27efcb7cd79a009250cd`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v04-landed-tests-453a1e7b`: passed.
- V05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/fc00a6d281e6f0066124cb381aa6f6f1544377cf9158eb63d8b174ffa75d92fc.json` (1 fetch run and 1 offline run(s), 4 test(s) executed). Lock entries: `revision:spring-boot@494e3a1ae58f14d1956cf131752bf0d1a102c9fa`, `revision:spring-boot@7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v05-landed-tests-d45663b5`: passed.
- V06: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d5fd21a4541f308b3b8c6e1d7681e67249db47c5d9428530ee9f939bc3d49506.json` (1 fetch run and 1 offline run(s), 134 test(s) executed). Lock entries: `revision:spring-boot@685e40924f3df4340d4e2e868baa8b39e245e090`, `revision:spring-boot@891261b19b118605bb91bd5d279c21392ed0beb8`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v06-landed-tests-caa21d22`: passed.
- V07: landed-tests at `builds`, by receipt `verification/readiness/receipts/cd58faa2feda822f2136f81acc4aa84a98a2bf91af26b1f4cd150dfd597d762c.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-boot@79d3cc26509620e47d9f3db445795b4984b6f567`, `revision:spring-boot@906029c2a9b33ef5052141a91eac5de8177ede9d`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v07-landed-tests-a9987b71`: passed.
- V08: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0ef5c64a8d9a858c99755f89263b2567f0eac385f83f1bdefcb037402cc86a3e.json` (1 fetch run and 1 offline run(s), 63 test(s) executed). Lock entries: `revision:spring-boot@61c339f1b03494b64048c5dc378e8c5bd90b3e5f`, `revision:spring-boot@702af5e07240a15435e07c5ffee42d1103986187`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v08-landed-tests-2716feea`: passed.
- V09: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7c93186c04ac028ee8e029774c69b32dc808df87bf4a46618e52576d2bb075ac.json` (1 fetch run and 1 offline run(s), 32 test(s) executed). Lock entries: `revision:spring-boot@94454de261456c8f81d8f2b14904c3627250f813`, `revision:spring-boot@fbf092964d437bb92ffa7b75c3c6c0f405c8b666`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v09-landed-tests-1f141da0`: passed.
- V10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/70852c13b0624912d6f13e2ba9eee70aac04b4e2fe21b863b9f28a52198ff48f.json` (1 fetch run and 1 offline run(s), 184 test(s) executed). Lock entries: `revision:spring-boot@8fd61afa69e2559a86390f01aff2c17c45f21f52`, `revision:spring-boot@a0d427d4b53e22dacc61b99efcdedc5243b19366`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-143843-boot-v01-v10-organic-v10-landed-tests-241c9cd9`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `V01` | `landed-tests` | `tests-run` | 69 | `fails` (1 failing / 36) | yes |
| `V02` | `landed-tests` | `tests-run` | 12 | `fails` (6 failing / 9) | yes |
| `V03` | `landed-tests` | `tests-run` | 58 | `fails` (4 failing / 29) | yes |
| `V04` | `landed-tests` | `tests-run` | 20 | `fails` (1 failing / 10) | yes |
| `V05` | `landed-tests` | `tests-run` | 4 | `passes` (2 passed) | no |
| `V06` | `landed-tests` | `tests-run` | 134 | `passes` (67 passed) | no |
| `V07` | `landed-tests` | `builds` | — | `does-not-build` | no |
| `V08` | `landed-tests` | `tests-run` | 63 | `fails` (2 failing / 33) | yes |
| `V09` | `landed-tests` | `tests-run` | 32 | `passes` (16 passed) | no |
| `V10` | `landed-tests` | `tests-run` | 184 | `fails` (2 failing / 93) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels V01-V10 By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief, and it has no .routing.json sibling. Its routing decisions are a file inside the companion ZIP, which a request cannot name by path. The brief asks for missing comparisons to be resolved in their owning workspace, which is the domain run's (brief_queue.py project-register), as in the Boot U batches.
- J2. Every case uses the task template landed-tests and keeps the runtime closure of the modules its caller uses. V01, V02, V06, V07, V08 and V10 also keep the changed module's testRuntimeClasspath By setup agent of boot-v01-v10-organic (Claude Opus 5.6): Those six scenarios use Boot Test's context runners, Mockito or Spring Test's mocks, which the modules' build files take for tests only. V03 needs the module and its MongoDB driver, V05 five modules' public types, and V09 the packaged jars and the migrator, all of which are on runtime scopes.
- J3. V04: V04 keeps core/spring-boot beside the configuration processor, and Lombok 1.18.48 as a closure of its own named lombok By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The processor's jar has no runtime dependency, and its test class path does not hold spring-boot, whose @ConfigurationProperties the brief's fixture uses. The brief wants Lombok on the compile class path in every run and alone on the processor path in the challenge, so it is kept apart from the processor. 1.18.48 is the version the pin's dependency platform manages.
- J4. V05: V05 builds five of the changed modules (spring-boot-test, autoconfigure, graphql, freemarker, web-server) and runs the existing SpringBootMockServletContextTests By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing changed 46 files. The brief's six claims read types of these five modules only and leave the plugins, loader tools, Actuator, DevTools, Compose and the 30 changed repository tests outside. None of the changed test classes covers the claims, so the existing test of the mock servlet context, which the brief names, is run on both sides.
- J5. V06: V06 names the existing TomcatWebServerFactoryCustomizerTests By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing changed one class and no test, so the template would have had none to run. The brief lists this class among its sources.
- J6. V07: V07 is asked for at the level builds: no test of it is run By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing changed no test. The module's only two test classes are in its dockerTest source set and start Redis containers, which the sandbox cannot do and the brief calls unnecessary. A test of another module would say nothing about this change. The claims are the caller's own observations, which need the built jars and the kept class path.
- J7. ~~withdrawn, replaced by J9~~ V09: V09 keeps the jars of the eight modules whose metadata changed, and the runtime closures of spring-boot-liquibase and spring-boot-properties-migrator only. It runs the migrator's two existing test classes By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The brief routes V09 as focused: it reads each packaged jar on its own and runs one application on the Liquibase module and the migrator. The other six modules' jars stay off that class path, as the brief asks. The landing changed no test, and the migrator's own tests show that this reader works at both pins.
- J8. V03: V03's retry names 17 of the 18 test methods of the landed class PropertiesMongoConnectionDetailsTests and leaves out protocolCanBeConfigured() By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The first attempt built both sides, but that one method failed at the fix and at the parent alike: it parses a mongodb+srv address, for which the driver makes a DNS query, and a job has no network (DnsException caused by PortUnreachableException). The landing did not touch the method. All four assertions the landing added are in methods that still run. The template's skipTests drops whole classes only, so the methods are named one by one.
- J9. V09: V09 keeps the jars of the eight modules whose metadata changed, each to be read on its own, and runs the migrator's two existing test classes. Its caller class path is the runtime scopes of spring-boot-liquibase and spring-boot-properties-migrator without :module:spring-boot-actuator-autoconfigure By setup agent of boot-v01-v10-organic (Claude Opus 5.6): J7 said that the other changed modules' jars stay off the Liquibase class path. That is wrong for one of them: the Liquibase module's runtime scope holds spring-boot-actuator-autoconfigure, whose metadata this landing changed too, and the brief wants those jars kept off. classpath.py leaves it out as a declared exception (--without :module:spring-boot-actuator-autoconfigure --why TEXT). The path then has 48 entries a side, and only the Liquibase jar differs. All eight jars differ between the sides. The landing changed no test, and the migrator's own tests passed at both pins. Replaces J7.
- J10. V05: V05's two sides are the same bytes: all 20 jars kept for its class path, the five changed modules' among them, have equal digests at the fix and at the parent By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing writes new String[] { ... } as { ... } in these five modules, which javac compiles to the same class files. It is no mix-up of the builds: each step's log names its own revision, and the source files differ between the pins. An observation on the two sides therefore runs the same code, and equal digests are the stronger evidence for the preservation claims on these modules. They say nothing about the ten other changed main classes, whose jars this setup does not keep, nor about config/checkstyle/checkstyle.xml.
- J11. V07: V07's transplant verdict, does-not-build, says nothing about the change By setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing changed no test, so the transplant step had no test task to name and Gradle ran its default tasks for the whole build. Those wanted Node 16.14.2 for the Gradle plugin's documentation, which nobody prepared. The fix and parent builds, which make the jars and the class path, both passed offline.
- J12. V01 and V02 stand on SNAPSHOT dependencies, each at the one build its receipt pins by digest By setup agent of boot-v01-v10-organic (Claude Opus 5.6): Their platforms manage snapshots, which repo.spring.io still served. On V01's class path: Spring Framework 7.0.12 build 20261210.155841-5 and Micrometer 1.17.4 build 20261211.190233-14. On V02's: Spring Framework 7.1.1 build 20261210.175743-14, Micrometer 1.18.1 build 20261211.190246-14, Spring Security 7.2.1 build 20261210.102520-58 and Reactor Core 3.9.1 build 20261209.070611-1. Both sides of a case use the same files. A result holds for these builds, not for the releases that follow. The other cases' class paths hold no snapshot but Boot's own modules.
- J13. The levels reached are enough for the domain agent to start on all ten cases: tests-run for nine and builds for V07 By setup agent of boot-v01-v10-organic (Claude Opus 5.6): Every claim is the caller's own observation of built jars, or of V09's packaged metadata. Both sides of each case are built, and their class paths are kept with digests. Between the two sides only the changed module's own jar differs, and in V05 none (J10). V09's class path needs the exclusion in J9. V01, V02, V03, V04, V08 and V10 also have a landed test that fails on the parent. V05, V06 and V09 ran only tests their landings did not change, which pass on both sides, and V07 ran none, so in those four no upstream test shows the change. The levels establish no claim of the brief.
- J14. V03: V03 is ready at its first retry, and its landing also changes the text when an authentication database is set without a replica set By setup agent of boot-v01-v10-organic (Claude Opus 5.6): Four of the 17 named methods fail on the parent, the four that got a new assertion. One is authenticationDatabaseCanBeConfigured, which has a real option. By the source, the parent puts an empty string in the option list when no replica set is set, so a separator comes before authSource. The brief's V03 claims cover only the replica set. This is read from the source and from which tests fail: the parent's exact text was not recorded here.

### What a domain agent may and may not rely on

**May rely on:**

- V01 landed-tests: ready at `tests-run` by receipt `624a81355565`: the task ran through with no network on the base and the bundle the receipt names, and 69 test(s) executed.
- V01 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 36 test(s)): upstream test discrimination confirmed.
- V01 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V02 landed-tests: ready at `tests-run` by receipt `4442145b60ac`: the task ran through with no network on the base and the bundle the receipt names, and 12 test(s) executed.
- V02 landed-tests: landed tests transplanted onto the parent code failed (6 failing out of 9 test(s)): upstream test discrimination confirmed.
- V02 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V03 landed-tests: ready at `tests-run` by receipt `f3942e6c58a6`: the task ran through with no network on the base and the bundle the receipt names, and 58 test(s) executed.
- V03 landed-tests: landed tests transplanted onto the parent code failed (4 failing out of 29 test(s)): upstream test discrimination confirmed.
- V03 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V04 landed-tests: ready at `tests-run` by receipt `3fc6454a32a2`: the task ran through with no network on the base and the bundle the receipt names, and 20 test(s) executed.
- V04 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 10 test(s)): upstream test discrimination confirmed.
- V04 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V05 landed-tests: ready at `tests-run` by receipt `fc00a6d281e6`: the task ran through with no network on the base and the bundle the receipt names, and 4 test(s) executed.
- V05 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V06 landed-tests: ready at `tests-run` by receipt `d5fd21a4541f`: the task ran through with no network on the base and the bundle the receipt names, and 134 test(s) executed.
- V06 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V07 landed-tests: ready at `builds` by receipt `cd58faa2feda`: the task ran through with no network on the base and the bundle the receipt names.
- V07 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V08 landed-tests: ready at `tests-run` by receipt `0ef5c64a8d9a`: the task ran through with no network on the base and the bundle the receipt names, and 63 test(s) executed.
- V08 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 33 test(s)): upstream test discrimination confirmed.
- V08 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V09 landed-tests: ready at `tests-run` by receipt `7c93186c04ac`: the task ran through with no network on the base and the bundle the receipt names, and 32 test(s) executed.
- V09 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V10 landed-tests: ready at `tests-run` by receipt `70852c13b062`: the task ran through with no network on the base and the bundle the receipt names, and 184 test(s) executed.
- V10 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 93 test(s)): upstream test discrimination confirmed.
- V10 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V04: V04 keeps core/spring-boot beside the configuration processor, and Lombok 1.18.48 as a closure of its own named lombok (setup agent of boot-v01-v10-organic (Claude Opus 5.6): The processor's jar has no runtime dependency, and its test class path does not hold spring-boot, whose @ConfigurationProperties the brief's fixture uses. The brief wants Lombok on the compile class path in every run and alone on the processor path in the challenge, so it is kept apart from the processor. 1.18.48 is the version the pin's dependency platform manages.)
- V05: V05 builds five of the changed modules (spring-boot-test, autoconfigure, graphql, freemarker, web-server) and runs the existing SpringBootMockServletContextTests (setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing changed 46 files. The brief's six claims read types of these five modules only and leave the plugins, loader tools, Actuator, DevTools, Compose and the 30 changed repository tests outside. None of the changed test classes covers the claims, so the existing test of the mock servlet context, which the brief names, is run on both sides.)
- V03: V03's retry names 17 of the 18 test methods of the landed class PropertiesMongoConnectionDetailsTests and leaves out protocolCanBeConfigured() (setup agent of boot-v01-v10-organic (Claude Opus 5.6): The first attempt built both sides, but that one method failed at the fix and at the parent alike: it parses a mongodb+srv address, for which the driver makes a DNS query, and a job has no network (DnsException caused by PortUnreachableException). The landing did not touch the method. All four assertions the landing added are in methods that still run. The template's skipTests drops whole classes only, so the methods are named one by one.)
- V09: V09 keeps the jars of the eight modules whose metadata changed, each to be read on its own, and runs the migrator's two existing test classes. Its caller class path is the runtime scopes of spring-boot-liquibase and spring-boot-properties-migrator without :module:spring-boot-actuator-autoconfigure (setup agent of boot-v01-v10-organic (Claude Opus 5.6): J7 said that the other changed modules' jars stay off the Liquibase class path. That is wrong for one of them: the Liquibase module's runtime scope holds spring-boot-actuator-autoconfigure, whose metadata this landing changed too, and the brief wants those jars kept off. classpath.py leaves it out as a declared exception (--without :module:spring-boot-actuator-autoconfigure --why TEXT). The path then has 48 entries a side, and only the Liquibase jar differs. All eight jars differ between the sides. The landing changed no test, and the migrator's own tests passed at both pins.)
- V05: V05's two sides are the same bytes: all 20 jars kept for its class path, the five changed modules' among them, have equal digests at the fix and at the parent (setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing writes new String[] { ... } as { ... } in these five modules, which javac compiles to the same class files. It is no mix-up of the builds: each step's log names its own revision, and the source files differ between the pins. An observation on the two sides therefore runs the same code, and equal digests are the stronger evidence for the preservation claims on these modules. They say nothing about the ten other changed main classes, whose jars this setup does not keep, nor about config/checkstyle/checkstyle.xml.)
- V01 and V02 stand on SNAPSHOT dependencies, each at the one build its receipt pins by digest (setup agent of boot-v01-v10-organic (Claude Opus 5.6): Their platforms manage snapshots, which repo.spring.io still served. On V01's class path: Spring Framework 7.0.12 build 20261210.155841-5 and Micrometer 1.17.4 build 20261211.190233-14. On V02's: Spring Framework 7.1.1 build 20261210.175743-14, Micrometer 1.18.1 build 20261211.190246-14, Spring Security 7.2.1 build 20261210.102520-58 and Reactor Core 3.9.1 build 20261209.070611-1. Both sides of a case use the same files. A result holds for these builds, not for the releases that follow. The other cases' class paths hold no snapshot but Boot's own modules.)
- The levels reached are enough for the domain agent to start on all ten cases: tests-run for nine and builds for V07 (setup agent of boot-v01-v10-organic (Claude Opus 5.6): Every claim is the caller's own observation of built jars, or of V09's packaged metadata. Both sides of each case are built, and their class paths are kept with digests. Between the two sides only the changed module's own jar differs, and in V05 none (J10). V09's class path needs the exclusion in J9. V01, V02, V03, V04, V08 and V10 also have a landed test that fails on the parent. V05, V06 and V09 ran only tests their landings did not change, which pass on both sides, and V07 ran none, so in those four no upstream test shows the change. The levels establish no claim of the brief.)
- V03: V03 is ready at its first retry, and its landing also changes the text when an authentication database is set without a replica set (setup agent of boot-v01-v10-organic (Claude Opus 5.6): Four of the 17 named methods fail on the parent, the four that got a new assertion. One is authenticationDatabaseCanBeConfigured, which has a real option. By the source, the parent puts an empty string in the option list when no replica set is set, so a separator comes before authSource. The brief's V03 claims cover only the replica set. This is read from the source and from which tests fail: the parent's exact text was not recorded here.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `V01` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-grpc-client` (76) | 6B+0E / 6B+0E |
| `V02` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-grpc-server` (73) | 11B+0E / 11B+0E |
| `V03` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-mongodb` (47) | 9B+0E / 9B+0E |
| `V04` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `configuration-metadata/spring-boot-configuration-processor` (0), `core/spring-boot` (33) | 2B+0E / 2B+0E |
| `V05` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-autoconfigure` (18), `core/spring-boot-test` (107), `module/spring-boot-freemarker` (31) … | 20B+0E / 20B+0E |
| `V06` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-tomcat` (30) | 13B+0E / 13B+0E |
| `V07` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | — | `module/spring-boot-session-data-redis` (46) | 14B+0E / 14B+0E |
| `V08` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-amqp-rabbitmq` (55) | 10B+0E / 10B+0E |
| `V09` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | — | `core/spring-boot-properties-migrator` (11), `module/spring-boot-activemq` (46), `module/spring-boot-actuator-autoconfigure` (28) … | 28B+0E / 28B+0E |
| `V10` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-webmvc` (40) | 23B+0E / 23B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- V05 landed-tests: landed tests transplanted onto the parent code passed (2 test(s), 0 failing): the landed test(s) alone do not discriminate fix from parent.
- V06 landed-tests: landed tests transplanted onto the parent code passed (67 test(s), 0 failing): the landed test(s) alone do not discriminate fix from parent.
- V07 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the landing changed no test class. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- V07 landed-tests: landed tests transplanted onto the parent code did not build (buildExit=1): upstream test discrimination is not established by transplant alone.
- V09 landed-tests: landed tests transplanted onto the parent code passed (16 test(s), 0 failing): the landed test(s) alone do not discriminate fix from parent.
- revision `05c8ed6977e1f6efe40897da09f94992bee503bf` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `f28642af3ed7ec3480af952a7eda2eb90e54b7e4` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9787e53cbc00107478564624ff1ff08b390f761b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `effdb9c2a66597b2e648336a672157aefd3d84e1` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e27cc0d10a1d2ae929429e8c0b690a74c4229078` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `aaae5bb09c4f38c0038c9390c1f51727cbd9ee04` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `494e3a1ae58f14d1956cf131752bf0d1a102c9fa` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `685e40924f3df4340d4e2e868baa8b39e245e090` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `891261b19b118605bb91bd5d279c21392ed0beb8` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `79d3cc26509620e47d9f3db445795b4984b6f567` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `906029c2a9b33ef5052141a91eac5de8177ede9d` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `702af5e07240a15435e07c5ffee42d1103986187` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `61c339f1b03494b64048c5dc378e8c5bd90b3e5f` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `fbf092964d437bb92ffa7b75c3c6c0f405c8b666` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `94454de261456c8f81d8f2b14904c3627250f813` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `8fd61afa69e2559a86390f01aff2c17c45f21f52` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a0d427d4b53e22dacc61b99efcdedc5243b19366` of spring-boot is pinned by its id alone: unsigned (no signature).
- V07: V07's transplant verdict, does-not-build, says nothing about the change (setup agent of boot-v01-v10-organic (Claude Opus 5.6): The landing changed no test, so the transplant step had no test task to name and Gradle ran its default tasks for the whole build. Those wanted Node 16.14.2 for the Gradle plugin's documentation, which nobody prepared. The fix and parent builds, which make the jars and the class path, both passed offline.)
