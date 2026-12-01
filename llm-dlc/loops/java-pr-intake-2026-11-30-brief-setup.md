# Setup of the Java PR intake brief of 30 November 2026

The setup phase of [`java-pr-intake-2026-11-30-brief.md`](java-pr-intake-2026-11-30-brief.md), done through the
`/run-setup` skill (`jobs/setup.py`). One request for the whole batch:
[`verification/setups/java-pr-intake-2026-11-30/request.json`](../../verification/setups/java-pr-intake-2026-11-30/request.json),
written by `make_request.py` beside it, which copies every revision from the brief.

## What was asked

- **Cases.** The brief's ten pull requests, each a case labelled REPO-N (a label of this setup, not an example id):
  kafka-24444, kafka-24425, kafka-24438, kafka-24440, lucene-16982, guava-8922, guava-8882, guava-8921,
  guava-8919, guava-8920. Both sides of each landed pair are pinned (`parent`, `fix`). The submitted head and
  target tip are not: no claim compares them.
- **Sources.** The bare mirrors of apache/kafka, apache/lucene and google/guava under
  `~/.cache/in-the-loop/git-mirrors/`. The brief names no existing setup request, so none is reused. The earlier
  project-depth setup made Lucene tasks ready, but at other pins, so none of its receipts match.
- **Stage 1: pins alone.** Thirteen of the fourteen distinct revisions were not in this machine's mirrors. The
  pin job fetched them from each project's own GitHub repository, whose organisations the machine allows; the
  input lock had 22 entries and no problems. A second pin job (`…-pin-3e4d1498`) added the stage-2 Gradle
  distributions: the lock now has 25 entries and no problems.
- **Stage 2: one task a buildable case.** Nine cases have a `landed-tests` task at `tests-run`, run by
  [`case_task.sh`](../../verification/setups/java-pr-intake-2026-11-30/case_task.sh) at the fix and at the parent:
  the jars of the changed modules, and the test classes (the landed ones, or the existing ones the brief names
  where the landing changed no test). kafka-24438 changes GitHub workflow files alone and has no task: its pinned
  trees are its inputs. The Gradle distributions the wrappers name (8.10.2 for Kafka's 3.9 line, 9.9.3 for Kafka
  trunk, 9.9.1 for Lucene) are pinned tools; Guava builds with Maven 3.10.0.
- **Resolve from.** This machine's S-batch mirror first, then Maven Central and the Gradle plugin portal.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/java-pr-intake-2026-11-30/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- kafka-24444: landed-tests at `tests-run` (fix `fdad93e630bf00062b36bbee5c6f94d87eac15e4`, parent `a6615d4a795f1e5c4525bce20c871e9e86a17c88`), https://github.com/apache/kafka/pull/24444
- lucene-16982: landed-tests at `tests-run` (fix `99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6`, parent `a20960887bdb3fd760e04e7d60da5ce18251ae9a`), https://github.com/apache/lucene/pull/16982
- guava-8922: landed-tests at `tests-run` (fix `369c3f82fa110b7bd70470bfc495dab005d05ce8`, parent `616f95b51edc6814c33d2d9e465049bd605f9327`), https://github.com/google/guava/pull/8922
- kafka-24425: landed-tests at `tests-run` (fix `23d53d245fbabf46a820258f6c0245e5a047c08d`, parent `9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f`), https://github.com/apache/kafka/pull/24425
- guava-8882: landed-tests at `tests-run` (fix `616f95b51edc6814c33d2d9e465049bd605f9327`, parent `9d7e29c251d8ad9ae0401a5b21f795409661c99c`), https://github.com/google/guava/pull/8882
- guava-8921: landed-tests at `tests-run` (fix `9d7e29c251d8ad9ae0401a5b21f795409661c99c`, parent `0934bda08fa75a2d3bfb30ba721904b436dd82d3`), https://github.com/google/guava/pull/8921
- guava-8919: landed-tests at `tests-run` (fix `0934bda08fa75a2d3bfb30ba721904b436dd82d3`, parent `16a9447acdc549fd23866bb1af2d2077f03c7e7b`), https://github.com/google/guava/pull/8919
- guava-8920: landed-tests at `tests-run` (fix `16a9447acdc549fd23866bb1af2d2077f03c7e7b`, parent `cdb3863e02e9e728848727b3c132f94f8c22cd26`), https://github.com/google/guava/pull/8920
- kafka-24440: landed-tests at `tests-run` (fix `b96f096fb2a355c57f1cb978b357f2e1f917d48e`, parent `8cdab7aace97151927a14ad99899979bf418cb02`), https://github.com/apache/kafka/pull/24440
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/java-pr-intake-2026-11-30/request.json`, asked by the setup agent of llm-dlc/loops/java-pr-intake-2026-11-30-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/java-pr-intake-2026-11-30/input-lock.json` (pinned, 25 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- kafka-24444: landed-tests at `tests-run`: not resolved yet
- lucene-16982: landed-tests at `tests-run`: not resolved yet
- guava-8922: landed-tests at `tests-run`: not resolved yet
- kafka-24425: landed-tests at `tests-run`: not resolved yet
- guava-8882: landed-tests at `tests-run`: not resolved yet
- guava-8921: landed-tests at `tests-run`: not resolved yet
- guava-8919: landed-tests at `tests-run`: not resolved yet
- guava-8920: landed-tests at `tests-run`: not resolved yet
- kafka-24440: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- J1. Pin both sides each case compares, the parent and the landed commit, and not the submitted head or the reported target tip By the setup agent (Claude Opus 5.5): Every claim of the brief is a before-and-after (or both-pins) observation of the landed pair; the brief records the submitted head and target tip separately and compares no claim on them
- J2. Fetch the 13 revisions not in this machine's mirrors from each project's own GitHub repository in the pin job, and set the batch up in two stages (pins, then tasks) By the setup agent (Claude Opus 5.5): The mirrors are the only local source and lacked all but Lucene's parent; github.com/apache and github.com/google are on the machine's allowed list, and the pin job holds every revision to its id. Each task's build (the Gradle wrapper versions, Kafka's two lines, Guava's toolchains, the test layouts) could only be read from the pinned trees
- J3. One task a buildable case, landed-tests at tests-run: the jars and the test classes at the fix and at the parent; in the job that consumes it, the fix's changed tests laid over the parent where the landing changed a test beside production code (kafka-24425, kafka-24440, guava-8882) By the setup agent (Claude Opus 5.5): The brief's claims compare public observations at both pins; a domain agent needs both sides built and a test runner shown to work on each. A transplant where the landing changed only tests (kafka-24444) would rebuild the fix itself, and where it changed none there is nothing to lay over
- J4. kafka-24438: No task for kafka-24438: its two pinned trees are its inputs By the setup agent (Claude Opus 5.5): The landing removes one line of .github/workflows/build.yml and the brief's claims read that file and ci-complete.yml at the two pins; no build or test of Kafka reads them. A YAML reader, if the domain agent's harness needs one, is theirs to choose and to ask for with setup.py add
- J5. lucene-16982: lucene-16982 at tests-run on two existing lucene/core classes, TestTimeLimitingBulkScorer and TestConstantScoreScorer, rather than at builds By the setup agent (Claude Opus 5.5): The landing adds five Javadoc lines and changes no test. The brief's scenario uses lucene/core's ScorerSupplier, ConstantScoreScorer and BulkScorer windows; the PR cites TimeLimitingBulkScorer's windowed use. Running those two classes shows the test framework and its dependencies resolve and run at both pins, which builds alone would not
- J6. Where the landing changed no test, run the existing classes the brief names: guava-8922 FarmHashFingerprint64Test, guava-8921 ThrowablesTest, guava-8920 ImmutableListMultimapTest; guava-8919 OpenJdk6MapTest, the guava-testlib test that runs the map suites over java.util's maps By the setup agent (Claude Opus 5.5): The brief cites those classes as the existing regressions; guava-8919's changed MapRemoveTester is suite code (guava-testlib/src) that only runs through a suite, and OpenJdk6MapTest builds them over LinkedHashMap among others, so the three new order tests run at the fix and are absent at the parent
- J7. Guava flavor: JRE (guava, guava-tests, guava-testlib) for guava-8922, guava-8921 and guava-8919; Android (android/pom.xml) for guava-8882 and guava-8920. The other flavor's copy of a changed file is pinned but not built By the setup agent (Claude Opus 5.5): guava-8882 and guava-8920 change Android files alone and the brief says to use the Android flavor; 8922, 8921 and 8919 change both copies identically in intent, and the brief's technical notes and scenarios cite the JRE module. Building both flavors would double the task for no claim; a domain agent who needs the other flavor asks for it with setup.py add
- J8. Guava's POMs select a JDK toolchain of version 27 (maven-toolchains-plugin, and org.mvnsearch's toolchains-maven-plugin, which downloads a Temurin JDK it does not find): the step's toolchains.xml offers this machine's Temurin JDK 25.0.5+8 as that version 27, beside 25, 21, 17 and 11 under their own versions By the setup agent (Claude Opus 5.5): No JDK 27 is on this machine, and no allowed source serves one (the plugin would ask foojay/Adoptium, not on the list). Guava's own POM says a Java 11+ JDK builds it, and the sources compile at -source 1.8 / release 9, which JDK 25's javac supports. So the jars are compiled by javac 25, not 27: a domain agent may not say they were built with the toolchain the project selects
- J9. guava-8921: guava-8921 runs ThrowablesTest on Temurin 17.0.21+9 (Surefire's toolchain 17), not the 'stock OpenJDK 17.0.10+7' the brief's scenario names By the setup agent (Claude Opus 5.5): 17.0.10+7 is not on this machine and no allowed source with a digest pins it; 17.0.21+9 is the JDK 17 the machine holds and the lock pins by its tree. The brief's observations depend on JDK 17's Class.forName permission check and SecurityManager, which the 17 update line keeps; a domain agent must label results as on 17.0.21+9 and may not claim them for 17.0.10+7
- J10. kafka-24425: kafka-24425 runs the landed ShareSessionCacheTest (server) and SharePartitionManagerTest (core) and leaves out the landed ShareConsumerTest (clients/clients-integration-tests) By the setup agent (Claude Opus 5.5): ShareConsumerTest is a whole-cluster suite of the share consumer (well over a hundred broker-backed tests); the brief's claims rest on the session cache and the manager, and it says that test's sequential redelivery cannot show which connection won. Nothing about ShareConsumerTest is shown to run: a domain agent who needs it asks with setup.py add
- J11. kafka-24444: kafka-24444's parent step records the failures of the parent's own LeaderElectionCommandTest instead of failing on them (CASE_PARENT_FAILURES=allowed); the fix step still fails on any failure By the setup agent (Claude Opus 5.5): The landing scopes an intermittently failing integration test (the PR attributes it to unsynchronized internal partitions after a restart); a failure of the parent's copy is the defect, not a broken setup. The parent step still requires the build, the tools jar and tests that ran
- J12. JDKs: Kafka's two lines (3.9 with Gradle 8.10.2, trunk with Gradle 9.9.3) on Temurin 17.0.21+9; Lucene on 25.0.5+8 with 17, 21 and 25 as Gradle's toolchains; Guava's Maven on 25.0.5+8 with Surefire on 25 (17 for guava-8921) By the setup agent (Claude Opus 5.5): Kafka 3.9's Gradle 8.10.2 runs on JDK 17 and its build applies spotless only on 11 or 17; trunk's non-client modules need 17 and its CI matrix is 17 and 25, so one JDK serves both lines. Lucene's build needs 25 (as the project-depth setup found). Guava builds with a recent JDK (see the toolchain call)

### What a domain agent may and may not rely on

**May rely on:**

- revision `fdad93e630bf00062b36bbee5c6f94d87eac15e4` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `23d53d245fbabf46a820258f6c0245e5a047c08d` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b96f096fb2a355c57f1cb978b357f2e1f917d48e` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `8cdab7aace97151927a14ad99899979bf418cb02` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a20960887bdb3fd760e04e7d60da5ce18251ae9a` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- Pin both sides each case compares, the parent and the landed commit, and not the submitted head or the reported target tip (the setup agent (Claude Opus 5.5): Every claim of the brief is a before-and-after (or both-pins) observation of the landed pair; the brief records the submitted head and target tip separately and compares no claim on them)
- Fetch the 13 revisions not in this machine's mirrors from each project's own GitHub repository in the pin job, and set the batch up in two stages (pins, then tasks) (the setup agent (Claude Opus 5.5): The mirrors are the only local source and lacked all but Lucene's parent; github.com/apache and github.com/google are on the machine's allowed list, and the pin job holds every revision to its id. Each task's build (the Gradle wrapper versions, Kafka's two lines, Guava's toolchains, the test layouts) could only be read from the pinned trees)
- One task a buildable case, landed-tests at tests-run: the jars and the test classes at the fix and at the parent; in the job that consumes it, the fix's changed tests laid over the parent where the landing changed a test beside production code (kafka-24425, kafka-24440, guava-8882) (the setup agent (Claude Opus 5.5): The brief's claims compare public observations at both pins; a domain agent needs both sides built and a test runner shown to work on each. A transplant where the landing changed only tests (kafka-24444) would rebuild the fix itself, and where it changed none there is nothing to lay over)
- kafka-24438: No task for kafka-24438: its two pinned trees are its inputs (the setup agent (Claude Opus 5.5): The landing removes one line of .github/workflows/build.yml and the brief's claims read that file and ci-complete.yml at the two pins; no build or test of Kafka reads them. A YAML reader, if the domain agent's harness needs one, is theirs to choose and to ask for with setup.py add)
- lucene-16982: lucene-16982 at tests-run on two existing lucene/core classes, TestTimeLimitingBulkScorer and TestConstantScoreScorer, rather than at builds (the setup agent (Claude Opus 5.5): The landing adds five Javadoc lines and changes no test. The brief's scenario uses lucene/core's ScorerSupplier, ConstantScoreScorer and BulkScorer windows; the PR cites TimeLimitingBulkScorer's windowed use. Running those two classes shows the test framework and its dependencies resolve and run at both pins, which builds alone would not)
- Where the landing changed no test, run the existing classes the brief names: guava-8922 FarmHashFingerprint64Test, guava-8921 ThrowablesTest, guava-8920 ImmutableListMultimapTest; guava-8919 OpenJdk6MapTest, the guava-testlib test that runs the map suites over java.util's maps (the setup agent (Claude Opus 5.5): The brief cites those classes as the existing regressions; guava-8919's changed MapRemoveTester is suite code (guava-testlib/src) that only runs through a suite, and OpenJdk6MapTest builds them over LinkedHashMap among others, so the three new order tests run at the fix and are absent at the parent)
- Guava flavor: JRE (guava, guava-tests, guava-testlib) for guava-8922, guava-8921 and guava-8919; Android (android/pom.xml) for guava-8882 and guava-8920. The other flavor's copy of a changed file is pinned but not built (the setup agent (Claude Opus 5.5): guava-8882 and guava-8920 change Android files alone and the brief says to use the Android flavor; 8922, 8921 and 8919 change both copies identically in intent, and the brief's technical notes and scenarios cite the JRE module. Building both flavors would double the task for no claim; a domain agent who needs the other flavor asks for it with setup.py add)
- kafka-24444: kafka-24444's parent step records the failures of the parent's own LeaderElectionCommandTest instead of failing on them (CASE_PARENT_FAILURES=allowed); the fix step still fails on any failure (the setup agent (Claude Opus 5.5): The landing scopes an intermittently failing integration test (the PR attributes it to unsynchronized internal partitions after a restart); a failure of the parent's copy is the defect, not a broken setup. The parent step still requires the build, the tools jar and tests that ran)
- JDKs: Kafka's two lines (3.9 with Gradle 8.10.2, trunk with Gradle 9.9.3) on Temurin 17.0.21+9; Lucene on 25.0.5+8 with 17, 21 and 25 as Gradle's toolchains; Guava's Maven on 25.0.5+8 with Surefire on 25 (17 for guava-8921) (the setup agent (Claude Opus 5.5): Kafka 3.9's Gradle 8.10.2 runs on JDK 17 and its build applies spotless only on 11 or 17; trunk's non-client modules need 17 and its CI matrix is 17 and 25, so one JDK serves both lines. Lucene's build needs 25 (as the project-depth setup found). Guava builds with a recent JDK (see the toolchain call))

**May not rely on:**

- kafka-24444 landed-tests: no readiness yet (not resolved yet).
- lucene-16982 landed-tests: no readiness yet (not resolved yet).
- guava-8922 landed-tests: no readiness yet (not resolved yet).
- kafka-24425 landed-tests: no readiness yet (not resolved yet).
- guava-8882 landed-tests: no readiness yet (not resolved yet).
- guava-8921 landed-tests: no readiness yet (not resolved yet).
- guava-8919 landed-tests: no readiness yet (not resolved yet).
- guava-8920 landed-tests: no readiness yet (not resolved yet).
- kafka-24440 landed-tests: no readiness yet (not resolved yet).
- revision `a6615d4a795f1e5c4525bce20c871e9e86a17c88` of kafka is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `72E522CC9FCBBAC9`).
- revision `369c3f82fa110b7bd70470bfc495dab005d05ce8` of guava is pinned by its id alone: its signature is missing.
- revision `616f95b51edc6814c33d2d9e465049bd605f9327` of guava is pinned by its id alone: its signature is missing.
- revision `9d7e29c251d8ad9ae0401a5b21f795409661c99c` of guava is pinned by its id alone: its signature is missing.
- revision `0934bda08fa75a2d3bfb30ba721904b436dd82d3` of guava is pinned by its id alone: its signature is missing.
- revision `16a9447acdc549fd23866bb1af2d2077f03c7e7b` of guava is pinned by its id alone: its signature is missing.
- revision `cdb3863e02e9e728848727b3c132f94f8c22cd26` of guava is pinned by its id alone: its signature is missing.
- Guava's POMs select a JDK toolchain of version 27 (maven-toolchains-plugin, and org.mvnsearch's toolchains-maven-plugin, which downloads a Temurin JDK it does not find): the step's toolchains.xml offers this machine's Temurin JDK 25.0.5+8 as that version 27, beside 25, 21, 17 and 11 under their own versions (the setup agent (Claude Opus 5.5): No JDK 27 is on this machine, and no allowed source serves one (the plugin would ask foojay/Adoptium, not on the list). Guava's own POM says a Java 11+ JDK builds it, and the sources compile at -source 1.8 / release 9, which JDK 25's javac supports. So the jars are compiled by javac 25, not 27: a domain agent may not say they were built with the toolchain the project selects)
- guava-8921: guava-8921 runs ThrowablesTest on Temurin 17.0.21+9 (Surefire's toolchain 17), not the 'stock OpenJDK 17.0.10+7' the brief's scenario names (the setup agent (Claude Opus 5.5): 17.0.10+7 is not on this machine and no allowed source with a digest pins it; 17.0.21+9 is the JDK 17 the machine holds and the lock pins by its tree. The brief's observations depend on JDK 17's Class.forName permission check and SecurityManager, which the 17 update line keeps; a domain agent must label results as on 17.0.21+9 and may not claim them for 17.0.10+7)
- kafka-24425: kafka-24425 runs the landed ShareSessionCacheTest (server) and SharePartitionManagerTest (core) and leaves out the landed ShareConsumerTest (clients/clients-integration-tests) (the setup agent (Claude Opus 5.5): ShareConsumerTest is a whole-cluster suite of the share consumer (well over a hundred broker-backed tests); the brief's claims rest on the session cache and the manager, and it says that test's sequential redelivery cannot show which connection won. Nothing about ShareConsumerTest is shown to run: a domain agent who needs it asks with setup.py add)
