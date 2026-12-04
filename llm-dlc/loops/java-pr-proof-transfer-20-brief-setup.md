# Setup: java-pr-proof-transfer-20

The setup phase of [`java-pr-proof-transfer-20-brief.md`](java-pr-proof-transfer-20-brief.md), through
`/run-setup`. One request covers the batch:
[`verification/setups/java-pr-proof-transfer-20/request.json`](../../verification/setups/java-pr-proof-transfer-20/request.json).

## What was asked

- **Positions 1–12** were already set up by their own Proof Workflow runs, which the brief's step 2 says ran
  before this brief (batch `ad6115c7…`). Eleven of those setups are complete, and every task they asked for is
  ready. This request does not ask for them again, so that arms A, B and C get the same pinned artifacts the first
  attempts used (judgment call J1):
  `pr-spring-framewo-37234-7a405fbcacf2`, `pr-jackson-core-1698-e733eae1f0cd`, `pr-jackson-core-1693-3242c3e4a84d`,
  `pr-commons-collect-731-1393bc51f5f3`, `pr-commons-collect-742-22b415755218`, `pr-jsoup-2595-a2efbe9387fa`,
  `pr-jsoup-2615-cc9e90192da1`, `pr-resilience4j-2507-4668470137f7`, `pr-resilience4j-2510-508c5babb80c`,
  `pr-commons-imaging-551-f04bd1e4ad54`, `pr-commons-imaging-558-db574b819c7c` (each under `verification/setups/`).
- **Position 2** (Spring #37003, which only removes a TODO comment from a test) had no setup, because its Proof
  Workflow review took the `pinned-source` route. It is in this request (`p02-spring-37003`, landed tests at
  `tests-run`), so that the matched arms have a build for all 12 rows.
- **Positions 13–20**, the guided cases: each is a merged PR, set up with the task template `landed-tests` at
  `tests-run` and its runtime closure (`runtime: true`), because every one of them names a caller-visible runtime
  observation. Cases `p13-lang-1875` … `p20-guava-8850`.
- Where to resolve from: this machine's S-batch mirror first, then Maven Central, the Gradle plugin portal and
  repo.spring.io.

## What was decided

- Five merge commits (Commons Lang #1875 and #1519, Agrona #385, Reactor #4440, H2 #4572) are not in this
  machine's mirrors, so their parents could not be read here. The first pin job fetches them by id. After it
  runs, each parent is taken from the merge commit's first parent, the case gets the template, and the request is
  pinned again.
- Agrona's repository has moved to `https://github.com/aeron-io/agrona`, which is not on the machine's source list.
  It is the project's own repository, so it is named anyway: the pin job's fetch from it is warned, and the source
  is proposed for a person to allow.
- The first pin job (`20261204-230517-java-pr-proof-transf-pin-d22bd169`) passed and fetched the five merges. Their
  first parents were read from the mirrors (four squash merges; H2's is a true merge, and its first parent is the
  target branch), the five cases took the template, and the request was pinned again (J8).
- H2 builds from the `h2/` folder of its tree (template option `base`, J5). Its landed test `TestMVStore` runs from
  a main method under H2's own `TestBase`, not as a JUnit class, so its task may be withheld at `tests-not-shown`
  (J6).
- Reactor's two-actor jcstress fixture is not prepared by setup. The landed JUnit tests are; running the fixture is
  case 18's own observation, to be asked for mid-proof (J7).
- The second pin job (`20261204-230517-java-pr-proof-transf-pin-22287853`) passed: 35 entries, no problems, the five
  parents and Gradle 9.9.1 among them. The input lock was composed from it, and the nine cases' `landed-tests`
  tasks were submitted as batch `java-pr-proof-transfer-20`.
- In that batch, six tasks came back ready at `tests-run`: Spring #37003 (70 tests executed), Lang #1875 (30),
  Collections #716 (135), Lang #1519 (9), Maven #12237 (1) and Guava #8850 (814). Their results are recorded in
  commit `321489f27811` (change `vmmprkxq`), on another head. Three were withheld at the consumer stage, each for a
  build reason read from its offline log:
  - Agrona #385 (readiness `cf2b6bf5d207`): `:agrona:test` depends on the JNI library, whose `bootstrapZig` task
    downloads Zig from ziglang.org with curl. No door sees that download.
  - Reactor #4440 (`ff9c63192d48`): the build asks for JDK toolchains 8, 11, 17 and 21, and only 25 was offered.
  - H2 #4572 (`82a5fcad27b2`): it built, but Surefire ran 0 tests, as J6 expected.
- Third round, for those three: each fix is a build profile (new files `jobs/profiles/aeron-io/agrona.json`,
  `reactor/reactor-core.json` and `h2database/h2database.json`), plus the H2 case's test option (J9–J11).
  - Agrona: the native-library tasks are left out. Its jars then lack the JNI library, and no claim about native code
    may rely on them.
  - Reactor: it is given this machine's JDKs 8, 11, 17 and 21.
  - H2: it runs its own JUnit bridge `TestAllJunit`, which runs `TestAll ci` (`TestMVStore` included), with a longer
    timeout.
  - The request was pinned again (job `20261204-230517-java-pr-proof-transf-pin-8a515954`). The record below shows
    nothing ready until that pin is locked and the tasks are written again. The six receipts above still stand. If
    `tasks` writes their operations unchanged, they are ready, and nothing new is asked for them.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/java-pr-proof-transfer-20/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- p02-spring-37003: landed-tests at `tests-run` (parent `29602e95b6e5ee6b948e65141c036ed1d2613dda`, fix `0de56c41df6c1ac3c179457004e1c6dc6165963d`), https://github.com/spring-projects/spring-framework/pull/37003
- p13-lang-1875: landed-tests at `tests-run` (parent `9e964a88ebb3249ec5a144d7cf2020eeea99f402`, fix `8fb5908762d48add7c2666dab9daffd1a63a6f97`), https://github.com/apache/commons-lang/pull/1875
- p14-collections-716: landed-tests at `tests-run` (parent `dc4d1c92c2c68d1e7b74d20e73991f751eec64f1`, fix `fe8eb4989392cb436438978b151aa800b70195b9`), https://github.com/apache/commons-collections/pull/716
- p15-lang-1519: landed-tests at `tests-run` (parent `d4cb5926ad85e592c22834f219710d31415e9f87`, fix `eefe5c88bc54a164380652f8c48c375c0ed2fa31`), https://github.com/apache/commons-lang/pull/1519
- p16-agrona-385: landed-tests at `tests-run` (parent `d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0`, fix `35faefdf13054e7bf284d6f9982bde51d040c682`), https://github.com/aeron-io/agrona/pull/385
- p17-maven-12237: landed-tests at `tests-run` (parent `3f908024ad180d128df3e3c81db12dc535819776`, fix `123b43ad1a52783a6a8f825ee62ced6ed31486f5`), https://github.com/apache/maven/pull/12237
- p18-reactor-4440: landed-tests at `tests-run` (parent `23630dfe55bc874ff4e2f375f04380d228f8ec46`, fix `4879646289bab14c87c9704fa518b1f1cd55152a`), https://github.com/reactor/reactor-core/pull/4440
- p19-h2-4572: landed-tests at `tests-run` (parent `98ceee4b768979d54e8fc9dfa195ec48b1ebb641`, fix `9c0bd44d741215871a8600bb7dad21aa7304e687`), https://github.com/h2database/h2database/pull/4572
- p20-guava-8850: landed-tests at `tests-run` (parent `1b402e477ebdc9b032cd1761882480a93d75224b`, fix `d0eedd30a2c4f3ac140aefff77444cd2a4beae1c`), https://github.com/google/guava/pull/8850
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/java-pr-proof-transfer-20/request.json`, asked by setup agent of llm-dlc/loops/java-pr-proof-transfer-20-brief.md; the input lock is `verification/setups/java-pr-proof-transfer-20/input-lock.json` (not composed, 0 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- the pin: the pin job 20261204-230517-java-pr-proof-transf-pin-8a515954 has written no verification/setups/java-pr-proof-transfer-20/pins.json yet (it is uncommitted: its file is in the working copy and in no commit of the queue: commit it to queue it): wait for it (`pipeline.py wait --batch java-pr-proof-transfer-20-pin`)

### The judgment calls, and by whom

- J1. Positions 1 and 3-12 are not asked for again: their own Proof Workflow setups (pr-spring-framewo-37234-7a405fbcacf2, pr-jackson-core-1698-e733eae1f0cd, pr-jackson-core-1693-3242c3e4a84d, pr-commons-collect-731-1393bc51f5f3, pr-commons-collect-742-22b415755218, pr-jsoup-2595-a2efbe9387fa, pr-jsoup-2615-cc9e90192da1, pr-resilience4j-2507-4668470137f7, pr-resilience4j-2510-508c5babb80c, pr-commons-imaging-551-f04bd1e4ad54, pr-commons-imaging-558-db574b819c7c) are complete, and every task they asked for is ready by receipt; the matched arms take their pinned artifacts from those receipts By setup agent (Opus 5.5): The brief asks for the same neutral pinned artifacts for arms A, B and C. The first attempts were built from these receipts, and asking again would build the same pins a second time, possibly with different bytes
- J2. p02-spring-37003: Position 2 (Spring #37003) is set up here with the template's landed tests at tests-run, although its Proof Workflow review took the pinned-source route with no setup By setup agent (Opus 5.5): The landing only removes a TODO comment from a test class. The brief's matched arms and the arm A row still need a build and the landed test, seen to run on both sides, for all 12 positions
- J3. p16-agrona-385: Agrona is pinned from https://github.com/aeron-io/agrona.git, which is outside the machine's source list; the fetch is warned and the source proposed By setup agent (Opus 5.5): It is the project's own repository, where PR #385 was merged. The mirror on this machine stops in 2020 (the real-logic era) and lacks the merge
- J4. Cases p13, p15, p16, p18 and p19 are pinned in two rounds: first the merge commit alone, fetched by id, then the parent read from the merge commit's first parent, with the template and a second pin By setup agent (Opus 5.5): The mirrors here lack these merges, so their comparison parents cannot be read without the fetch, and no fetch is done inline
- J5. p19-h2-4572: Build H2 from the h2/ folder of its tree (template option base: h2), with the merge's first parent 98ceee4b as the parent pin By setup agent (Opus 5.5): H2's repository keeps its Maven build in h2/pom.xml, not at the root, so the template found no build until it was told the folder. #4572 landed as a true merge commit (parents 98ceee4b and 4304b04a); the first parent is the branch the PR merged into, as for the other cases.
- J6. p19-h2-4572: Expect the H2 landed-tests task may be withheld at tests-not-shown, and submit it unchanged By setup agent (Opus 5.5): The landed test, org.h2.test.store.TestMVStore, extends H2's own TestBase and runs from a main method; H2's Surefire configuration runs only TestAllJunit (the whole CI suite). Surefire may therefore select TestMVStore and run no test. The template is tried first because its build and runtime closure are what case 19 needs anyway, and a withheld receipt says exactly where it stopped. Until a receipt shows tests that ran, a domain agent may rely on the built jars only, not on the upstream test having been seen to run.
- J7. p18-reactor-4440: Leave Reactor's jcstress fixture (src/jcstress/.../FluxRefCountStressTest) out of setup; the landed-tests task covers FluxRefCountTest and FluxRefCountGraceTest By setup agent (Opus 5.5): The template runs the landed JUnit classes under src/test; the two-actor fixture is a jcstress source set (plugin io.github.reyerizo.gradle.jcstress 1.0.0, jcstress-core 0.16, run by :reactor-core:jcstress, which the build says takes hours and is not part of check). Running it is case 18's own observation. The plugin is applied by the build, so it is resolved with the landed tests; jcstress-core itself is resolved only when its configuration is asked for. A domain agent must not assume the fixture is built: ask for it mid-proof with setup.py add (a task building :reactor-core:jcstressJar or running the one test).
- J8. Second round: the five fetched merges take their first parent as the parent pin (lang 1875: 9e964a88, lang 1519: d4cb5926, agrona 385: d001aad2, reactor 4440: 23630dfe, h2 4572: 98ceee4b), the template expanded, and the request pinned again By setup agent (Opus 5.5): The first pin job (20261204-230517-java-pr-proof-transf-pin-d22bd169, passed) fetched the five merges into the mirrors; their parents were read there with git log. Four are squash merges with one parent; H2's is a merge commit whose first parent is the target branch. This completes J4.
- J9. p18-reactor-4440: Third round for Reactor #4440: offer the build JDKs 8, 11, 17 and 21 beside the 25 (this machine's Temurin trees), through a new profile jobs/profiles/reactor/reactor-core.json (toolchains), and pin again By setup agent (Opus 5.5): Readiness ff9c63192d48 was withheld at the consumer stage: configuring :benchmarks failed with 'Cannot find a Java installation matching languageVersion=8', since only JDK 25 was offered. build.gradle sets toolchain 8 for every subproject, JavaConventions compiles java11/java21 source sets with compilers of those versions, and reactor-tools and javadoc use 17 (read from the mirror at 4879646). The tests then run on the toolchain the build chooses (8 for the main test task), as upstream runs them. A project setting, so it is in the profile, not the case.
- J10. p16-agrona-385: Third round for Agrona #385: leave out :agrona-native-lib:bootstrapZig and :compileNative (profile setting native-library-left-out in jobs/profiles/aeron-io/agrona.json); the Java classes and tests build and run as the project has them, without the bundled JNI library By setup agent (Opus 5.5): Readiness cf2b6bf5d207 was withheld: :agrona:test depends on compileNative, whose bootstrapZig downloads Zig 0.16.0 from ziglang.org with curl (scripts/install-zig.sh), outside Gradle and outside any JVM, so the door cannot see it and a profile's prepared file cannot answer it (served to JVMs only, and never unpacked). Case 16 is about AbstractMutableDirectBuffer's Java copy and capacity checks, which do not use the native library. A domain agent may rely on the jars and tests for the Java buffer code, and may not cite anything about Agrona's native library or a path that loads it: the built jar lacks native/ resources.
- J11. p19-h2-4572: Third round for H2 #4572: name org.h2.test.TestAllJunit as the case's test (template option tests), which runs H2's own ci suite (TestAll ci, TestMVStore among its store tests) at both pins; profile jobs/profiles/h2database/h2database.json gives the task 90 minutes and a 7200 s timeout. Replaces the expectation of J6, which stays on record By setup agent (Opus 5.5): Readiness 82a5fcad27b2 was withheld at the consumer stage: the build succeeded but Surefire ran 0 tests, because TestMVStore extends TestBase and runs from main; h2/pom.xml has Surefire include TestAllJunit.java alone, a single JUnit test calling TestAll.main("ci"). The template has no way to make the task ready at builds while the landing changed a test class, so the project's own JUnit bridge is the way to tests-run. A domain agent may rely on the receipt as 'H2's ci suite passed at that pin' (one executed JUnit test; the step's log names the classes run), and may not read it as a JUnit report of TestMVStore's new test alone.

### What a domain agent may and may not rely on

**May rely on:**

- Positions 1 and 3-12 are not asked for again: their own Proof Workflow setups (pr-spring-framewo-37234-7a405fbcacf2, pr-jackson-core-1698-e733eae1f0cd, pr-jackson-core-1693-3242c3e4a84d, pr-commons-collect-731-1393bc51f5f3, pr-commons-collect-742-22b415755218, pr-jsoup-2595-a2efbe9387fa, pr-jsoup-2615-cc9e90192da1, pr-resilience4j-2507-4668470137f7, pr-resilience4j-2510-508c5babb80c, pr-commons-imaging-551-f04bd1e4ad54, pr-commons-imaging-558-db574b819c7c) are complete, and every task they asked for is ready by receipt; the matched arms take their pinned artifacts from those receipts (setup agent (Opus 5.5): The brief asks for the same neutral pinned artifacts for arms A, B and C. The first attempts were built from these receipts, and asking again would build the same pins a second time, possibly with different bytes)
- p02-spring-37003: Position 2 (Spring #37003) is set up here with the template's landed tests at tests-run, although its Proof Workflow review took the pinned-source route with no setup (setup agent (Opus 5.5): The landing only removes a TODO comment from a test class. The brief's matched arms and the arm A row still need a build and the landed test, seen to run on both sides, for all 12 positions)
- p16-agrona-385: Agrona is pinned from https://github.com/aeron-io/agrona.git, which is outside the machine's source list; the fetch is warned and the source proposed (setup agent (Opus 5.5): It is the project's own repository, where PR #385 was merged. The mirror on this machine stops in 2020 (the real-logic era) and lacks the merge)
- Cases p13, p15, p16, p18 and p19 are pinned in two rounds: first the merge commit alone, fetched by id, then the parent read from the merge commit's first parent, with the template and a second pin (setup agent (Opus 5.5): The mirrors here lack these merges, so their comparison parents cannot be read without the fetch, and no fetch is done inline)
- p19-h2-4572: Build H2 from the h2/ folder of its tree (template option base: h2), with the merge's first parent 98ceee4b as the parent pin (setup agent (Opus 5.5): H2's repository keeps its Maven build in h2/pom.xml, not at the root, so the template found no build until it was told the folder. #4572 landed as a true merge commit (parents 98ceee4b and 4304b04a); the first parent is the branch the PR merged into, as for the other cases.)
- Second round: the five fetched merges take their first parent as the parent pin (lang 1875: 9e964a88, lang 1519: d4cb5926, agrona 385: d001aad2, reactor 4440: 23630dfe, h2 4572: 98ceee4b), the template expanded, and the request pinned again (setup agent (Opus 5.5): The first pin job (20261204-230517-java-pr-proof-transf-pin-d22bd169, passed) fetched the five merges into the mirrors; their parents were read there with git log. Four are squash merges with one parent; H2's is a merge commit whose first parent is the target branch. This completes J4.)
- p18-reactor-4440: Third round for Reactor #4440: offer the build JDKs 8, 11, 17 and 21 beside the 25 (this machine's Temurin trees), through a new profile jobs/profiles/reactor/reactor-core.json (toolchains), and pin again (setup agent (Opus 5.5): Readiness ff9c63192d48 was withheld at the consumer stage: configuring :benchmarks failed with 'Cannot find a Java installation matching languageVersion=8', since only JDK 25 was offered. build.gradle sets toolchain 8 for every subproject, JavaConventions compiles java11/java21 source sets with compilers of those versions, and reactor-tools and javadoc use 17 (read from the mirror at 4879646). The tests then run on the toolchain the build chooses (8 for the main test task), as upstream runs them. A project setting, so it is in the profile, not the case.)

**May not rely on:**

- Nothing of this setup: its inputs are not pinned.
- p19-h2-4572: Expect the H2 landed-tests task may be withheld at tests-not-shown, and submit it unchanged (setup agent (Opus 5.5): The landed test, org.h2.test.store.TestMVStore, extends H2's own TestBase and runs from a main method; H2's Surefire configuration runs only TestAllJunit (the whole CI suite). Surefire may therefore select TestMVStore and run no test. The template is tried first because its build and runtime closure are what case 19 needs anyway, and a withheld receipt says exactly where it stopped. Until a receipt shows tests that ran, a domain agent may rely on the built jars only, not on the upstream test having been seen to run.)
- p18-reactor-4440: Leave Reactor's jcstress fixture (src/jcstress/.../FluxRefCountStressTest) out of setup; the landed-tests task covers FluxRefCountTest and FluxRefCountGraceTest (setup agent (Opus 5.5): The template runs the landed JUnit classes under src/test; the two-actor fixture is a jcstress source set (plugin io.github.reyerizo.gradle.jcstress 1.0.0, jcstress-core 0.16, run by :reactor-core:jcstress, which the build says takes hours and is not part of check). Running it is case 18's own observation. The plugin is applied by the build, so it is resolved with the landed tests; jcstress-core itself is resolved only when its configuration is asked for. A domain agent must not assume the fixture is built: ask for it mid-proof with setup.py add (a task building :reactor-core:jcstressJar or running the one test).)
- p16-agrona-385: Third round for Agrona #385: leave out :agrona-native-lib:bootstrapZig and :compileNative (profile setting native-library-left-out in jobs/profiles/aeron-io/agrona.json); the Java classes and tests build and run as the project has them, without the bundled JNI library (setup agent (Opus 5.5): Readiness cf2b6bf5d207 was withheld: :agrona:test depends on compileNative, whose bootstrapZig downloads Zig 0.16.0 from ziglang.org with curl (scripts/install-zig.sh), outside Gradle and outside any JVM, so the door cannot see it and a profile's prepared file cannot answer it (served to JVMs only, and never unpacked). Case 16 is about AbstractMutableDirectBuffer's Java copy and capacity checks, which do not use the native library. A domain agent may rely on the jars and tests for the Java buffer code, and may not cite anything about Agrona's native library or a path that loads it: the built jar lacks native/ resources.)
- p19-h2-4572: Third round for H2 #4572: name org.h2.test.TestAllJunit as the case's test (template option tests), which runs H2's own ci suite (TestAll ci, TestMVStore among its store tests) at both pins; profile jobs/profiles/h2database/h2database.json gives the task 90 minutes and a 7200 s timeout. Replaces the expectation of J6, which stays on record (setup agent (Opus 5.5): Readiness 82a5fcad27b2 was withheld at the consumer stage: the build succeeded but Surefire ran 0 tests, because TestMVStore extends TestBase and runs from main; h2/pom.xml has Surefire include TestAllJunit.java alone, a single JUnit test calling TestAll.main("ci"). The template has no way to make the task ready at builds while the landing changed a test class, so the project's own JUnit bridge is the way to tests-run. A domain agent may rely on the receipt as 'H2's ci suite passed at that pin' (one executed JUnit test; the step's log names the classes run), and may not read it as a JUnit report of TestMVStore's new test alone.)
