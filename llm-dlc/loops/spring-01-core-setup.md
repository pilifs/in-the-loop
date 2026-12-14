# Setup for spring-01-core

Setup of [`spring-01-core.md`](spring-01-core.md) through [`/run-setup`](../../.claude/skills/run-setup/SKILL.md),
on 2026-12-14, by its setup agent (Claude Opus 5.5). It writes no claims, examples, sidecars or adapters,
registers no comparison, and fetches, clones and builds nothing in its own shell: every such step is a job's. The
request and the jobs' outputs are in [`verification/setups/spring-01-core/`](../../verification/setups/spring-01-core/).

Case labels `C01`–`C10` are the brief's. They are this setup's labels, not example ids.

| Case | PR | Parent | Fix | Module (runtime closure kept) | Landed test |
|---|---|---|---|---|---|
| C01 | #37737 | `ecd5e5ee` | `9d3ca114` | `spring-core` | none (builds) |
| C02 | #37865 | `968d10cb` | `6f5ec3a0` | `spring-core` | `LinkedCaseInsensitiveMapTests` |
| C03 | #37395 | `9b93e5f6` | `afaa8fdd` | `spring-core` | none (builds) |
| C04 | #36915 | `42c0a9bc` | `d4fa386f` | `spring-core` | `XMLEventStreamReaderTests` |
| C05 | #36965 | `2b5229ff` | `4a803961` | `spring-core` | `ValueCodeGeneratorTests` |
| C06 | #37437 | `f19cc58e` | `b7edfc51` | `spring-core` | `RetryPolicyTests` |
| C07 | #37415 | `2c4183c3` | `bba81421` | `spring-core` | `MergedAnnotationCollectorsTests` |
| C08 | #37413 | `46c87e45` | `9b14f1c0` | `spring-core` | `AnnotatedElementUtilsTests` |
| C09 | #36919 | `34ed7a5e` | `6316c06a` | `spring-core` | `AbstractMethodMetadataTests` (via its concrete subclasses) |
| C10 | #37702 | `f2b1a54b` | `162f89b1` | `spring-context` | `MBeanExporterTests` |

## What was asked

One request for the ten cases ([`request.json`](../../verification/setups/spring-01-core/request.json)):

- **Revisions:** both sides of every pair by full commit id, from the bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-projects/spring-framework.git`, with the pull request named beside them.
  The mirror held 18 of the 20 commits; C02's two (#37865) are fetched by the pin job from
  `https://github.com/spring-projects/` (allowed since 2026-11-29), `pinNetwork: fetch`.
- **One task a case from the task template, `landed-tests`,** with the runtime closure of `spring-core` (C01–C09) or
  `spring-context` (C10) kept, so the domain agent has each side's original module, its sibling jars at the same
  pin and the resolved runtime scope by digest. `tests-run` where the landing changed a test class, `builds` for
  C01 and C03, whose landings changed none.
- **Toolchain:** as `expand` read it from the profile and each pin's wrapper: Temurin 17, 21 and 25 from
  `~/.sdkman/candidates/java/`, the build on JDK 25; Gradle 9.7.1 (C05, C09), 9.8.0 (C03, C07, C08), 9.8.1 (C04,
  C06) and 9.9.2 (C01, C10), each pinned by the publisher's checksum this machine kept.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (the profile's), behind a Gradle door.

## What happened

- **Pin.** The first pin job (`20261214-070000-spring-01-core-pin-pin-5625bdd8`) passed with 28 entries and no
  problems, and brought C02's two commits into the mirror. `expand` then wrote C02's task and added the Gradle 9.9.3
  distribution its wrapper names, so the request was pinned again (`…-pin-e8d35351`, passed): the input lock holds
  29 entries (20 revisions, three JDKs, five Gradle distributions) with no problems.
- **Tasks.** Ten readiness operations and the batch `spring-01-core` of ten jobs; one resolution job each, admitted
  at 08:14Z (`20261214-081407-resolve-…`), and all ten resolutions and task jobs passed. C01 and C03 are ready at
  `builds`, C02 and C04–C10 at `tests-run` (20 to 179 tests executed a side), every one with no fetch warning.
- **C09 asked again.** Its first receipt (`acec6919d928`) ran 114 tests but kept no jar and no runtime closure: the
  landing's main change is under `spring-core/src/main/java24/`, where the template does not look for a main module.
  The case now names `jarModules: ["spring-core"]` (J5); `expand` and `tasks` gave it a new operation
  (`2189b48d6426`) and one new job, which supersedes the first. The other nine are unchanged. Its resolution
  (`20261214-122536-resolve-2189b48d6426-…`) is ready at `tests-run` with no fetch warning: 114 tests executed, none
  failed, and at each side spring-core's 3 archives and its runtime closure of 23 entries kept. The task job
  (`…-c09-landed-tests-b67605de`) passed in the main checkout's runner; until that collect reaches this line the
  record names it `queued` and omits its per-side lines (runtime closure, archives bound by bytes), which a
  `record` after the collect adds.

## What was decided

The judgment calls are in the record below with their reasons: no routing index or comparison registration (the
brief has no routing record and is a Brief Workflow entry); the runtime closure for every case; C01 and C03 at
`builds`; C09's abstract landed test run through its subclasses, and its jar module named explicitly.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/spring-01-core/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- C01: landed-tests at `builds` (parent `ecd5e5ee2e1fd50c57abe1acd762b7db945309bf`, fix `9d3ca1146f5640abbc9cce31140d13313ca73f09`), https://github.com/spring-projects/spring-framework/pull/37737
- C02: landed-tests at `tests-run` (parent `968d10cb65b8b851b7acfb28886f912749c0a069`, fix `6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0`), https://github.com/spring-projects/spring-framework/pull/37865
- C03: landed-tests at `builds` (parent `9b93e5f635dd6576cf049f8e1f8f623968c88047`, fix `afaa8fddc869ff2b1f991720f114babc1fe49152`), https://github.com/spring-projects/spring-framework/pull/37395
- C04: landed-tests at `tests-run` (parent `42c0a9bcc6755d0938f5b4854308c5e62856bfb9`, fix `d4fa386f8136d2330af1fa4f3b92d1888654e13b`), https://github.com/spring-projects/spring-framework/pull/36915
- C05: landed-tests at `tests-run` (parent `2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78`, fix `4a803961bc5f80cb4f7126091f298e1e76b33020`), https://github.com/spring-projects/spring-framework/pull/36965
- C06: landed-tests at `tests-run` (parent `f19cc58ee11496c2344bec06332c42c345b1dd26`, fix `b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356`), https://github.com/spring-projects/spring-framework/pull/37437
- C07: landed-tests at `tests-run` (parent `2c4183c327bf700b704cbb5d64c569df9ebfd1a5`, fix `bba8142174471a8b3370bfca8cb6ddaa7514a789`), https://github.com/spring-projects/spring-framework/pull/37415
- C08: landed-tests at `tests-run` (parent `46c87e4577beabcaa28500948268a8b2c06df334`, fix `9b14f1c0337cca18e5678dff6dc624cad1a26e90`), https://github.com/spring-projects/spring-framework/pull/37413
- C09: landed-tests at `tests-run` (parent `34ed7a5e2262a0999b41215aa8f805c32780245b`, fix `6316c06a9772a88001e73f04b595eb10ee42f4cb`), https://github.com/spring-projects/spring-framework/pull/36919
- C10: landed-tests at `tests-run` (parent `f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9`, fix `162f89b12a31a8a441cfc5b70a41f28a5eac716f`), https://github.com/spring-projects/spring-framework/pull/37702
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/spring-01-core/request.json`, asked by the setup agent of llm-dlc/loops/spring-01-core.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/spring-01-core/input-lock.json` (pinned, 29 entries).

### What is ready, at which level, by which receipt

- C01: landed-tests at `builds`, by receipt `verification/readiness/receipts/fef6a16acf89fffceb3ab36aba9cde4386e69dbc2d5e1d9f3ee4703a89f8bc41.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-framework@9d3ca1146f5640abbc9cce31140d13313ca73f09`, `revision:spring-framework@ecd5e5ee2e1fd50c57abe1acd762b7db945309bf`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c01-landed-tests-7be37fe0`: passed.
- C02: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/29e42d37360e4ca8a45cde833f6bcf29ab59844ebbea2fec861b5dd55135b3ab.json` (1 fetch run and 1 offline run(s), 64 test(s) executed). Lock entries: `revision:spring-framework@6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0`, `revision:spring-framework@968d10cb65b8b851b7acfb28886f912749c0a069`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c02-landed-tests-1550ab4a`: passed.
- C03: landed-tests at `builds`, by receipt `verification/readiness/receipts/edceeb04a715b937fca2354804e44b1773762cdfe8420babd931a365ed6857f3.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-framework@9b93e5f635dd6576cf049f8e1f8f623968c88047`, `revision:spring-framework@afaa8fddc869ff2b1f991720f114babc1fe49152`, `tool:gradle-9.8.0`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c03-landed-tests-bbd4fb26`: passed.
- C04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c75d851e4dcc7be56f0ecda00725a0aa907d79550c8578c80d57126c640d5d65.json` (1 fetch run and 1 offline run(s), 23 test(s) executed). Lock entries: `revision:spring-framework@42c0a9bcc6755d0938f5b4854308c5e62856bfb9`, `revision:spring-framework@d4fa386f8136d2330af1fa4f3b92d1888654e13b`, `tool:gradle-9.8.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c04-landed-tests-d9508396`: passed.
- C05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/385e7dcdb2aaeb29cf55a52799f0f341ec9c5783141c7a3af9c9e6e70811f253.json` (1 fetch run and 1 offline run(s), 96 test(s) executed). Lock entries: `revision:spring-framework@2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78`, `revision:spring-framework@4a803961bc5f80cb4f7126091f298e1e76b33020`, `tool:gradle-9.7.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c05-landed-tests-2c72a34c`: passed.
- C06: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/5db446cd98e404dabb5e69bd0d12be59ccc8446a846cc7fc79539bdcbf6c593e.json` (1 fetch run and 1 offline run(s), 54 test(s) executed). Lock entries: `revision:spring-framework@b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356`, `revision:spring-framework@f19cc58ee11496c2344bec06332c42c345b1dd26`, `tool:gradle-9.8.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c06-landed-tests-54d6100a`: passed.
- C07: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/e1fa600df1408ab49f7f5d97fdf923b49d800d790345bcb3d8cc20034819f829.json` (1 fetch run and 1 offline run(s), 20 test(s) executed). Lock entries: `revision:spring-framework@2c4183c327bf700b704cbb5d64c569df9ebfd1a5`, `revision:spring-framework@bba8142174471a8b3370bfca8cb6ddaa7514a789`, `tool:gradle-9.8.0`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c07-landed-tests-e403bdbd`: passed.
- C08: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c1d8917cbf18e189a3df5773701d08dc809b55dc52330c859c3c635547ffef19.json` (1 fetch run and 1 offline run(s), 179 test(s) executed). Lock entries: `revision:spring-framework@46c87e4577beabcaa28500948268a8b2c06df334`, `revision:spring-framework@9b14f1c0337cca18e5678dff6dc624cad1a26e90`, `tool:gradle-9.8.0`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c08-landed-tests-f3358a44`: passed.
- C09: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/2189b48d6426ba79ad9588e7c4f6299a618edb886438cd392c27125fbf5ce99f.json` (1 fetch run and 1 offline run(s), 114 test(s) executed). Lock entries: `revision:spring-framework@34ed7a5e2262a0999b41215aa8f805c32780245b`, `revision:spring-framework@6316c06a9772a88001e73f04b595eb10ee42f4cb`, `tool:gradle-9.7.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c09-landed-tests-b67605de`: queued.
- C10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7812cce3a7da57fe11e053c2d3035831503e5b33f127a8fd235a7835d8ff3405.json` (1 fetch run and 1 offline run(s), 85 test(s) executed). Lock entries: `revision:spring-framework@162f89b12a31a8a441cfc5b70a41f28a5eac716f`, `revision:spring-framework@f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-070000-spring-01-core-c10-landed-tests-988a7c80`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan By setup agent of spring-01-core (Claude Opus 5.5): The brief is queued as a Brief Workflow entry (kind pull-requests), copied unchanged from ~/code/scripts/analysis/spring-01-core.md; it has no .routing.json sibling and no file in the repository or the analysis folder holds its decision digests. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label (C01-C10) and leaves any registration to the domain run.
- J2. Every case uses the task template with the runtime closure kept: spring-core for C01-C09, spring-context for C10 By setup agent of spring-01-core (Claude Opus 5.5): The brief asks for the original module on each side with an independently compiled caller and an ordered classpath (spring-core for the first nine cases, matching spring-context dependencies for the last). The runtime closure gives each side's module jar, its sibling jars at the same pin and the resolved runtime scope by digest, so the domain agent writes its classpath with jobs/classpath.py rather than by hand.
- J3. C01: C01 and C03 are ready at the level builds, with no test named By setup agent of spring-01-core (Claude Opus 5.5): Neither landing changed a test class (C01: LinkedCaseInsensitiveMap.java only; C03: AnnotationAttributes.java only, the maintainer's tests came later in cd219151, outside the comparison). The brief names no regression to see run for them; its claims are the domain agent's JVM observations on the built jars, which builds supports.
- J4. C09: C09 runs its landed abstract test through its concrete subclasses, with no case option By setup agent of spring-01-core (Claude Opus 5.5): The landing changed AbstractMethodMetadataTests (abstract); the template runs an abstract landed class through its concrete subclasses in the same test tree (DefaultMethodMetadataTests, which reads via MetadataReaderFactory and so the class-file reader on JDK 25, and StandardMethodMetadataTests). The build runs on JDK 25, the brief's common JDK for C09.
- J5. C09: C09 names spring-core as its jar module (jarModules), so the task keeps spring-core's multi-release jar and its runtime closure at both pins By setup agent of spring-01-core (Claude Opus 5.5): The landing changed spring-core/src/main/java24/.../ClassFileMethodMetadata.java and no file under src/main/java, so the template found no main module: the first C09 task (receipt acec6919d928) ran its 114 landed tests but kept 0 jars and no runtime closure ('main modules: ;', '0 jar(s) kept'). The brief's C09 needs the actual multi-release spring-core JAR on JDK 25, whose java24 delegate selects the class-file reader. Naming the module asks the build for spring-core's jar and its runtime classpath; the lock needs no new input.

### What a domain agent may and may not rely on

**May rely on:**

- C01 landed-tests: ready at `builds` by receipt `fef6a16acf89`: the task ran through with no network on the base and the bundle the receipt names.
- C01 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C01 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write fef6a16acf89 --module MODULE`), not by hand.
- C01 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C01 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C01 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write fef6a16acf89 --module MODULE`), not by hand.
- C01 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C02 landed-tests: ready at `tests-run` by receipt `29e42d37360e`: the task ran through with no network on the base and the bundle the receipt names, and 64 test(s) executed.
- C02 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C02 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 29e42d37360e --module MODULE`), not by hand.
- C02 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C02 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C02 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C02 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 29e42d37360e --module MODULE`), not by hand.
- C02 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C02 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C03 landed-tests: ready at `builds` by receipt `edceeb04a715`: the task ran through with no network on the base and the bundle the receipt names.
- C03 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C03 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write edceeb04a715 --module MODULE`), not by hand.
- C03 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C03 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C03 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write edceeb04a715 --module MODULE`), not by hand.
- C03 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C04 landed-tests: ready at `tests-run` by receipt `c75d851e4dcc`: the task ran through with no network on the base and the bundle the receipt names, and 23 test(s) executed.
- C04 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C04 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c75d851e4dcc --module MODULE`), not by hand.
- C04 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C04 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C04 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C04 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c75d851e4dcc --module MODULE`), not by hand.
- C04 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C04 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C05 landed-tests: ready at `tests-run` by receipt `385e7dcdb2aa`: the task ran through with no network on the base and the bundle the receipt names, and 96 test(s) executed.
- C05 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C05 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 385e7dcdb2aa --module MODULE`), not by hand.
- C05 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C05 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C05 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C05 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 385e7dcdb2aa --module MODULE`), not by hand.
- C05 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C05 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C06 landed-tests: ready at `tests-run` by receipt `5db446cd98e4`: the task ran through with no network on the base and the bundle the receipt names, and 54 test(s) executed.
- C06 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C06 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5db446cd98e4 --module MODULE`), not by hand.
- C06 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C06 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C06 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C06 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5db446cd98e4 --module MODULE`), not by hand.
- C06 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C06 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C07 landed-tests: ready at `tests-run` by receipt `e1fa600df140`: the task ran through with no network on the base and the bundle the receipt names, and 20 test(s) executed.
- C07 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C07 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e1fa600df140 --module MODULE`), not by hand.
- C07 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C07 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C07 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C07 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e1fa600df140 --module MODULE`), not by hand.
- C07 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C07 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C08 landed-tests: ready at `tests-run` by receipt `c1d8917cbf18`: the task ran through with no network on the base and the bundle the receipt names, and 179 test(s) executed.
- C08 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C08 landed-tests: at the fix, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c1d8917cbf18 --module MODULE`), not by hand.
- C08 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C08 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C08 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C08 landed-tests: at the parent, the runtime closure was kept: spring-core: 23 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c1d8917cbf18 --module MODULE`), not by hand.
- C08 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C08 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C09 landed-tests: ready at `tests-run` by receipt `2189b48d6426`: the task ran through with no network on the base and the bundle the receipt names, and 114 test(s) executed.
- C10 landed-tests: ready at `tests-run` by receipt `7812cce3a7da`: the task ran through with no network on the base and the bundle the receipt names, and 85 test(s) executed.
- C10 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C10 landed-tests: at the fix, the runtime closure was kept: spring-context: 34 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-instrument-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 7812cce3a7da --module MODULE`), not by hand.
- C10 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C10 landed-tests: the job's build of the fix is bound to the build its resolution proved: 6 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- C10 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- C10 landed-tests: at the parent, the runtime closure was kept: spring-context: 34 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-instrument-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 7812cce3a7da --module MODULE`), not by hand.
- C10 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- C10 landed-tests: the job's build of the parent is bound to the build its resolution proved: 6 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- No routingIndex and no registered comparisons: the cases carry no comparison or plan (setup agent of spring-01-core (Claude Opus 5.5): The brief is queued as a Brief Workflow entry (kind pull-requests), copied unchanged from ~/code/scripts/analysis/spring-01-core.md; it has no .routing.json sibling and no file in the repository or the analysis folder holds its decision digests. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label (C01-C10) and leaves any registration to the domain run.)
- Every case uses the task template with the runtime closure kept: spring-core for C01-C09, spring-context for C10 (setup agent of spring-01-core (Claude Opus 5.5): The brief asks for the original module on each side with an independently compiled caller and an ordered classpath (spring-core for the first nine cases, matching spring-context dependencies for the last). The runtime closure gives each side's module jar, its sibling jars at the same pin and the resolved runtime scope by digest, so the domain agent writes its classpath with jobs/classpath.py rather than by hand.)
- C01: C01 and C03 are ready at the level builds, with no test named (setup agent of spring-01-core (Claude Opus 5.5): Neither landing changed a test class (C01: LinkedCaseInsensitiveMap.java only; C03: AnnotationAttributes.java only, the maintainer's tests came later in cd219151, outside the comparison). The brief names no regression to see run for them; its claims are the domain agent's JVM observations on the built jars, which builds supports.)
- C09: C09 runs its landed abstract test through its concrete subclasses, with no case option (setup agent of spring-01-core (Claude Opus 5.5): The landing changed AbstractMethodMetadataTests (abstract); the template runs an abstract landed class through its concrete subclasses in the same test tree (DefaultMethodMetadataTests, which reads via MetadataReaderFactory and so the class-file reader on JDK 25, and StandardMethodMetadataTests). The build runs on JDK 25, the brief's common JDK for C09.)
- C09: C09 names spring-core as its jar module (jarModules), so the task keeps spring-core's multi-release jar and its runtime closure at both pins (setup agent of spring-01-core (Claude Opus 5.5): The landing changed spring-core/src/main/java24/.../ClassFileMethodMetadata.java and no file under src/main/java, so the template found no main module: the first C09 task (receipt acec6919d928) ran its 114 landed tests but kept 0 jars and no runtime closure ('main modules: ;', '0 jar(s) kept'). The brief's C09 needs the actual multi-release spring-core JAR on JDK 25, whose java24 delegate selects the class-file reader. Naming the module asks the build for spring-core's jar and its runtime classpath; the lock needs no new input.)

**May not rely on:**

- C01 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the landing changed no test class. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- C03 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the landing changed no test class. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `ecd5e5ee2e1fd50c57abe1acd762b7db945309bf` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `9d3ca1146f5640abbc9cce31140d13313ca73f09` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `968d10cb65b8b851b7acfb28886f912749c0a069` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `6f5ec3a05eefe07b3c7f6f07fb806d3da543dea0` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `9b93e5f635dd6576cf049f8e1f8f623968c88047` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `afaa8fddc869ff2b1f991720f114babc1fe49152` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `42c0a9bcc6755d0938f5b4854308c5e62856bfb9` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `d4fa386f8136d2330af1fa4f3b92d1888654e13b` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `2b5229ff8fa5c7b2b117e85f2c72f6f2f1e62f78` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `4a803961bc5f80cb4f7126091f298e1e76b33020` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `f19cc58ee11496c2344bec06332c42c345b1dd26` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `2c4183c327bf700b704cbb5d64c569df9ebfd1a5` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `bba8142174471a8b3370bfca8cb6ddaa7514a789` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `46c87e4577beabcaa28500948268a8b2c06df334` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `9b14f1c0337cca18e5678dff6dc624cad1a26e90` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `34ed7a5e2262a0999b41215aa8f805c32780245b` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `6316c06a9772a88001e73f04b595eb10ee42f4cb` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `f2b1a54b5d721e06ab35fe5280cfd75ae468cdf9` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `162f89b12a31a8a441cfc5b70a41f28a5eac716f` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
