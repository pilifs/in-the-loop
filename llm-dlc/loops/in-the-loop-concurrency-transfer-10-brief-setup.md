# Setup: concurrency transfer (10)

Setup phase of [`in-the-loop-concurrency-transfer-10-brief.md`](in-the-loop-concurrency-transfer-10-brief.md), done
through `/run-setup` (`jobs/setup.py`). The request is
[`verification/setups/concurrency-transfer-10/request.json`](../../verification/setups/concurrency-transfer-10/request.json).

## What was asked

One request for the batch: the ten merged PRs of the brief (T1 Commons Pool #452, T2 Pulsar #25988, T3 RxJava #8405,
T4 Hadoop #8518, T5 Vert.x #6112, T6 JUnit #6261, X1 Flink #29386, X2 Lucene #15590, X3 Ratis #1617, X4
Resilience4j #2506), each a case of the task template `landed-tests` with its two pins from the brief's comparison
links, and `runtime: true`, so that each changed module's runtime closure is kept and a caller's class path comes
from the receipt. Where a landing added a regression test the template runs it at `tests-run` on the fix (and on the
parent where its copy exists); where it added none (Pulsar, Lucene, likely Ratis) the task is at `builds`.

Dependencies resolve from the S-batch mirror on this machine first, then Maven Central, the Gradle plugin portal and
Central's snapshot repository. The pins come from each project's GitHub repository through the pin job:
five mirrors are missing here and five are shallow without the pins.

## What was decided

The judgment calls are in the record below (J1, J2, ...). In short: runtime closures for all ten; Resilience4j on
JDK 21 as its two earlier setups found; `github.com/eclipse-vertx/` named although it is not on the machine's list
(Vert.x's own repository; its fetch is warned and the source proposed for the user); the S batch's retained keys
(GitHub's web-flow key) for signatures; a larger estimate for the pin job, which clones Hadoop, Flink and Pulsar.

No comparison or plan exists for any case yet: the brief leaves creating them to the domain run.

## How it went

The first pin job (`20261206-023956-concurrency-transfer-pin-0cc27522`) passed and cloned or deepened all ten
mirrors; the lock holds every revision. Most are verified against GitHub's web-flow key. Commons Pool's parent
is signed by a key the batch does not hold (`530AA5F25C25011F`, not looked up), and Flink's two pins and Lucene's
parent carry no signature: those revisions are pinned by their ids alone.

`expand` then read each build at its pins. Six cases run their landed tests (`tests-run`): Commons Pool, RxJava,
Hadoop, JUnit, Flink and Resilience4j. Four have no landed test class and are at `builds`: Pulsar, Vert.x, Lucene
and Ratis. The brief's properties for those are the domain agent's own observers, so no upstream test was put in
the template's place (J7–J10). Pulsar builds with Gradle at these pins; Resilience4j's build agrees with J4
(JDK 21). The tools `expand` added (Maven 3.10.0, four Gradle releases, JDK 11) are pinned by a second pin job.

That second pin job (`20261206-023956-concurrency-transfer-pin-0bb26033`) passed, and the lock was composed again
from it: 41 entries, no problems, every JDK and build tool pinned. `setup.py tasks` then wrote one readiness
operation for each of the ten `landed-tests` tasks (batch `concurrency-transfer-10`), with the default resources:
none of the ten has yet shown in a withheld log that it needs more.

Six of the ten came back ready, each with its case job passed: Commons Pool, Hadoop, JUnit and Resilience4j at
`tests-run`, Pulsar and Lucene at `builds`. None needed more than the default resources. Four were withheld:

- **RxJava** (readiness `115f3a491c55`, consumer stage): its root `build.gradle` compiles on a JDK 26 toolchain,
  which the template does not read from a root script and this machine does not hold. RxJava's new build profile
  (`jobs/profiles/reactivex/rxjava.json`) now names 26, and `expand` asks for Temurin 26 by its publisher's
  checksum (J11).
- **Vert.x** (readiness `646f660b6c32`, fetch stage, absent): the fix imports `io.vertx:vertx-dependencies` at
  `5.1.0-SNAPSHOT`, which no repository serves. That BOM and `vertx-codegen` are rebuilt from their own
  repositories (branch `master`, by the pin job's rule), as the task `rebuilt-inputs` (J12, J14, J15). They are
  reconstructions, not the snapshots Vert.x published. `vertx-docgen` is not rebuilt: the BOM manages it at the
  release 0.9.9 (J15).
- **Flink** (readiness `cbd4a2699cf0`) and **Ratis** (readiness `9e0bd7cbd53e`), both at the consumer stage: Maven
  3.10.0, the only Maven on this machine, refuses Flink's `flink-python/pom.xml` (a duplicate plugin
  declaration) and fails in Ratis's Develocity extension before anything compiles. Both projects' wrappers name
  Maven 3.9.16. No setting fixes this short of editing their build files, the ladder is for missing SNAPSHOTs, and
  the template cannot be given another Maven. So they stay withheld until this machine holds Maven 3.9.16, or the
  template honours a Maven wrapper (J13).

A third pin job (`20261206-023956-concurrency-transfer-pin-08a98dcf`) pinned Temurin 26 and cloned
`vertx-codegen` from `eclipse-vertx`, but failed on the other two: `eclipse-vertx/vertx-dependencies` and
`eclipse-vertx/vertx-docgen` are not there (GitHub asked for a user name, its answer for a repository it does not
have). Those two are taken from `vert-x3` instead (J14), and a fourth pin job
(`20261206-023956-concurrency-transfer-pin-f202ac36`) cloned both, and chose `vertx-dependencies` at
`03669e5e384e`. It blocked on `vertx-docgen` alone: no commit of its `master` states `5.1.0-SNAPSHOT`, since
`vertx-docgen` keeps its own version line (0.9.x), and the chosen BOM manages it at the release 0.9.9. So it is
not rebuilt (J15), and a fifth pin job (`20261206-023956-concurrency-transfer-pin-08368bd0`) pins the narrowed
request; the lock, the tasks and the record follow it.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/concurrency-transfer-10/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- t1-commons-pool-452: landed-tests at `tests-run` (parent `baa9891e9d05664481684c91ca087142c71bfa62`, fix `e2c3d1f7eefb972c554138867b69e7b43295ae97`), https://github.com/apache/commons-pool/pull/452
- t2-pulsar-25988: landed-tests at `builds` (parent `94de2b6806bbc39bddf9c32bde6755ee3a206716`, fix `fbcfacf324ef02c7c6fe639056fc7aa779262767`), https://github.com/apache/pulsar/pull/25988
- t3-rxjava-8405: landed-tests at `tests-run` (parent `f5ba79bb54c689918fed2345d5ba865a46b07ed4`, fix `18a771be5b165cd99535cba511d4296016171299`), https://github.com/ReactiveX/RxJava/pull/8405
- t4-hadoop-8518: landed-tests at `tests-run` (parent `fad73328b212c4b64e0bcc0bb85bc069c2282160`, fix `e33eb713c842cd399140b6e9e9c935228f8ad194`), https://github.com/apache/hadoop/pull/8518
- t5-vertx-6112: landed-tests at `builds` (parent `bbcaea29509111af4e830d6f0635a40f24582312`, fix `064ee057242bae94eb9268b26045055a7ad179de`), https://github.com/eclipse-vertx/vert.x/pull/6112
- t5-vertx-6112: rebuilt-inputs at `builds` (parent `bbcaea29509111af4e830d6f0635a40f24582312`, fix `064ee057242bae94eb9268b26045055a7ad179de`), https://github.com/eclipse-vertx/vert.x/pull/6112
- t6-junit-6261: landed-tests at `tests-run` (parent `12f007f531867169baefe4483b7d7e5dd15acc77`, fix `2805ce8946de27fb24add53fd842efcd9efd2940`), https://github.com/junit-team/junit-framework/pull/6261
- x1-flink-29386: landed-tests at `tests-run` (parent `140140a88fbf6e09ae76d37dd8da135c61e6cd1b`, fix `f63fac7fed3ca011ee0c58958695a0af7697f832`), https://github.com/apache/flink/pull/29386
- x2-lucene-15590: landed-tests at `builds` (parent `f523b6f890f7143895eaa9b106c4863c5d4a2cc6`, fix `3b8a0cdbcc6edacfd3ce1305f74c6540183d1ea8`), https://github.com/apache/lucene/pull/15590
- x3-ratis-1617: landed-tests at `builds` (parent `456f1ea49c39d2e0eda4358d50bec38b996b1e12`, fix `68d21674cc35df1078467ad19fe0975baa55b8cd`), https://github.com/apache/ratis/pull/1617
- x4-resilience4j-2506: landed-tests at `tests-run` (parent `fc5636b379e5d94247fe1ad8d7521241eb26e9ea`, fix `7e3ab5252ed380b596e25240f19376a4435570b8`), https://github.com/resilience4j/resilience4j/pull/2506
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/concurrency-transfer-10/request.json`, asked by setup agent of llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief.md; the input lock is `verification/setups/concurrency-transfer-10/input-lock.json` (not composed, 0 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- the pin: the pin job 20261206-023956-concurrency-transfer-pin-08368bd0 has written no verification/setups/concurrency-transfer-10/pins.json yet (it is uncommitted: its file is in the working copy and in no commit of the queue: commit it to queue it): wait for it (`pipeline.py wait --batch concurrency-transfer-10-pin`)

### The judgment calls, and by whom

- J1. One request for the whole batch: ten template cases (landed-tests), one per PR of the brief's cohort, each with both pins (parent and fix) as the brief's comparison links give them, and runtime: true on every case. By setup agent (Claude Opus 5.5): The brief asks for original callers that reach the changed code, replays on original Java and a production module's own bytecode for every case; the runtime closure (sibling jars at the same pin and the resolved runtime scope, by digest) is what lets the domain agent take a caller's class path from a receipt rather than listing it by hand. No case has a comparison or plan yet: the brief leaves creating them to the domain run, so no plan task names are prepared beyond the template's.
- J2. Resolve from this machine's S-batch mirror first, then Maven Central, the Gradle plugin portal, and Central's snapshot repository, behind each case's build-tool door. By setup agent (Claude Opus 5.5): Five builds are Gradle (plugins from the portal, libraries from Central) and the rest Maven; Central's snapshot repository is on the runner's list and is where a SNAPSHOT parent or BOM a pin may name (Vert.x master builds against its own snapshot BOM line) would be served. No other repository is known to be needed yet; a withheld receipt naming another source is judged then.
- J3. Five sources (pulsar, hadoop, vert.x, flink, ratis) have no mirror on this machine and the five that do are shallow and lack most pins: pinNetwork fetch lets the pin job clone or fetch each from its GitHub URL. github.com/eclipse-vertx is not on the machine's list; it is named anyway as Vert.x's own repository, so its fetch is warned and the source proposed for the user. By setup agent (Claude Opus 5.5): Nine of the ten URLs are under GitHub organisations the user allowed (apache, ReactiveX, junit-team, resilience4j); Vert.x's canonical repository is eclipse-vertx/vert.x and no mirror or other source holds PR #6112's pins. Adding the source to the list is the user's (python3 jobs/pipeline.py sources allow https://github.com/eclipse-vertx/).
- J4. x4-resilience4j-2506: Run the landed-tests build on JDK 21 (template option jdk: 21) rather than the template's Gradle default of 25. By setup agent (Claude Opus 5.5): The two earlier setups of this repository (pr-resilience4j-2507, pr-resilience4j-2510) found the build names no toolchain, sets sourceCompatibility/targetCompatibility 21 and its CI sets up JDK 21; building on 21 links the bulkhead jar against the class library a Java 21 observer uses. The pin job's tree is checked again at expand; if 7e3ab525 names a toolchain this call is superseded.
- J5. Signatures are checked against the keys the S-batch setup retained (~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys, which holds GitHub's web-flow key); no key is looked up. By setup agent (Claude Opus 5.5): Merge commits made on GitHub's web interface are signed by web-flow; other committers' keys are not retained, so their commits are pinned by id alone and recorded as not checked, which does not block.
- J6. The pin job is estimated at 2 CPUs, 3G and 60 minutes (pinResources) instead of the default 1 CPU, 1G, 5 minutes. By setup agent (Claude Opus 5.5): It clones five full mirrors this machine lacks, three of them large histories (apache/hadoop, apache/flink, apache/pulsar), and fetches the pins into five shallow mirrors; git's index-pack on those packs takes more than 1G and far more than five minutes.
- J7. t2-pulsar-25988: Accept the template's builds level for Pulsar (landed-tests with no test class to run), and name no upstream test class in its place. By setup agent (Claude Opus 5.5): The PR changed one production file and added no test, as the brief says. The brief's T2 properties (recording executor, future identity, the induction over eviction epochs) are the domain agent's own observers on RangeEntryCacheManagerImpl, so what setup owes them is both sides built with the managed-ledger module's runtime closure kept; choosing an existing Pulsar test to stand as a regression check would be a design decision the brief leaves to the domain work.
- J8. t5-vertx-6112: Accept the template's builds level for Vert.x (the landing changed no test class), and name no upstream test class in its place. By setup agent (Claude Opus 5.5): The brief's T5 property is a stack conservation history the domain agent builds on HybridJacksonPool.StripedLockFreePool itself; the PR brought no regression test to run. Both sides built with vertx-core's runtime closure kept is what a proof needs from setup. The Java 21 v3 variant is compiled in the same module, so the build covers it; whether to bind it is the brief's separate charge.
- J9. x2-lucene-15590: Accept the template's builds level for Lucene (no test added by the PR), and name no upstream test class in its place. By setup agent (Claude Opus 5.5): The brief says the PR added no regression test and asks for a serial accounting oracle and a deliberately split update as controls, which the domain agent writes. Setup's part is lucene/core built on both sides with its runtime closure kept on the pinned JDK, where the brief's byte increments are measured.
- J10. x3-ratis-1617: Accept the template's builds level for Ratis (one production file changed, no test class), and name no upstream test class in its place. By setup agent (Claude Opus 5.5): The brief's X3 property is a lock/join cycle the product derives from SegmentedRaftLog and AwaitToRun bound as they are; the PR documents stacks, not a test. Both sides built with ratis-server's runtime closure (which holds ratis-common) is what setup owes; the controls are the domain agent's.
- J11. t3-rxjava-8405: Add JDK 26 to RxJava's build profile (jobs/profiles/reactivex/rxjava.json, toolchains: [26]), so that the template gives the build the JDK its own toolchain selects; the Gradle daemon still runs on JDK 25. By setup agent (Claude Opus 5.5): Resolution 20261207-173201-resolve-115f3a491c55 (readiness 115f3a491c55) was withheld at the consumer stage: both sides stopped at ':compileJava' with 'Cannot find a Java installation ... matching {languageVersion=26}'. RxJava's build.gradle sets 'def toolchainJdk = "26"' and JavaLanguageVersion.of(toolchainJdk), with source and target VERSION_26, at both pins (18a771be5b16 and f5ba79bb54c6); the template reads a literal JavaLanguageVersion.of(N) only in buildSrc and included builds, so it did not see it. This machine holds no JDK 26, so the template asks for Temurin 26 by its publisher's checksum.
- J12. t5-vertx-6112: Rebuild Vert.x's unreleased 5.1.0-SNAPSHOT inputs from their own repositories on the branch master, in this order: io.vertx:vertx-dependencies (eclipse-vertx/vertx-dependencies), then vertx-codegen (vertx-codegen, -api, -json, the processor) and then vertx-docgen (-api, -processor), each at the revision the pin job's rule chooses. The case's build then reads these reconstructions, which are not the snapshots Vert.x's CI published. By setup agent (Claude Opus 5.5): Resolution 20261207-173201-resolve-646f660b6c32 (readiness 646f660b6c32) was withheld at the fetch stage (absent): io.vertx:vertx-dependencies:5.1.0-SNAPSHOT, which the fix's root POM imports as its BOM at ${project.version}, is in no repository the request names. vertx-core at 064ee057242b also takes vertx-codegen-api, vertx-codegen-json, vertx-docgen-api and the vertx-codegen and vertx-docgen-processor annotation processors at the versions that BOM manages, so the next resolution would ask for those as well. The skill rebuilds such inputs before any other fallback (step 4). The user allowed https://github.com/eclipse-vertx/ on 2026-12-07 for this. A later rebuild receipt may name a further input, as Jackson's did.
- J13. Leave Flink (x1-flink-29386) and Ratis (x3-ratis-1617) withheld, with no setting, no change to their build files and no fallback, and report that each needs the Maven its own wrapper names (3.9.16), which this machine does not hold. By setup agent (Claude Opus 5.5): Both resolutions stopped while Maven 3.10.0, this machine's only Maven tree and so the one the template gives every Maven case, read the projects, before anything was compiled. Flink (resolution cbd4a2699cf0): 'build.plugins.plugin.(groupId:artifactId) must be unique but found duplicate declaration of plugin maven-dependency-plugin' in flink-python/pom.xml at both pins, which the -pl/-am build still reads. Ratis (resolution 9e0bd7cbd53e): its .mvn/extensions.xml loads the Develocity Maven extension 2.5.0, which fails in afterProjectsRead (a Guice NullInjectedIntoNonNullable on pluginDescriptorCache, beside UnknownHostException develocity.apache.org). Both trees name apache-maven-3.9.16 in .mvn/wrapper/maven-wrapper.properties (Flink's with distributionSha256Sum 5af3b743dd8b...). Editing flink-python/pom.xml or removing Ratis's extensions would change files of the pin to get the build through, which the skill rules out; neither is a SNAPSHOT-gone case, so the ladder (setup.py fallback) does not apply; no released input is on this machine. Neither the template nor a profile can choose another Maven version; a Maven 3.9.16 tree on this machine, or a template that honours a Maven wrapper as it does Gradle's, is the way through, and both are outside setup.
- J14. t5-vertx-6112: Corrected the repositories of two rebuilt Vert.x inputs: vertx-dependencies and vertx-docgen are taken from https://github.com/vert-x3/ (not eclipse-vertx/), vertx-codegen stays at https://github.com/eclipse-vertx/vertx-codegen.git. By setup agent (Opus 5.5): Pin job 20261206-023956-concurrency-transfer-pin-08a98dcf could not clone https://github.com/eclipse-vertx/vertx-dependencies.git or .../vertx-docgen.git ('could not read Username', GitHub's answer for a repository that is not there), while vertx-codegen cloned from eclipse-vertx (its own POM's scm names eclipse-vertx/vertx-codegen). The other two have stayed in the vert-x3 organisation; the new pin job confirms it or reports it, since nothing was fetched inline. Corrects the sources J12 named; J12's decision to rebuild stands.
- J15. t5-vertx-6112: vertx-docgen is no longer rebuilt, and its source is removed from the request: Vert.x's rebuilt inputs are vertx-dependencies and vertx-codegen at 5.1.0-SNAPSHOT, and vertx-docgen-api and vertx-docgen-processor are resolved as the release 0.9.9 the BOM manages. This narrows J12's rebuild and J14's sources; their other parts stand. By setup agent (Opus 5.5): Pin job 20261206-023956-concurrency-transfer-pin-f202ac36 cloned vertx-docgen from vert-x3 and found no commit on master at or before the fix that states 5.1.0-SNAPSHOT: vertx-docgen keeps its own version line (0.9.x; master is at 0.9.10-SNAPSHOT, eac42e56b637). The vertx-dependencies revision that job chose, 03669e5e384e, manages vertx-docgen-api and vertx-docgen-processor (both classifiers) at 0.9.9, a release, and the vertx-codegen artifacts at ${project.version}, 5.1.0-SNAPSHOT. Read from the local mirrors the pin job made, nothing fetched.

### What a domain agent may and may not rely on

**May rely on:**

- t2-pulsar-25988: Accept the template's builds level for Pulsar (landed-tests with no test class to run), and name no upstream test class in its place. (setup agent (Claude Opus 5.5): The PR changed one production file and added no test, as the brief says. The brief's T2 properties (recording executor, future identity, the induction over eviction epochs) are the domain agent's own observers on RangeEntryCacheManagerImpl, so what setup owes them is both sides built with the managed-ledger module's runtime closure kept; choosing an existing Pulsar test to stand as a regression check would be a design decision the brief leaves to the domain work.)
- t5-vertx-6112: Accept the template's builds level for Vert.x (the landing changed no test class), and name no upstream test class in its place. (setup agent (Claude Opus 5.5): The brief's T5 property is a stack conservation history the domain agent builds on HybridJacksonPool.StripedLockFreePool itself; the PR brought no regression test to run. Both sides built with vertx-core's runtime closure kept is what a proof needs from setup. The Java 21 v3 variant is compiled in the same module, so the build covers it; whether to bind it is the brief's separate charge.)
- x2-lucene-15590: Accept the template's builds level for Lucene (no test added by the PR), and name no upstream test class in its place. (setup agent (Claude Opus 5.5): The brief says the PR added no regression test and asks for a serial accounting oracle and a deliberately split update as controls, which the domain agent writes. Setup's part is lucene/core built on both sides with its runtime closure kept on the pinned JDK, where the brief's byte increments are measured.)
- x3-ratis-1617: Accept the template's builds level for Ratis (one production file changed, no test class), and name no upstream test class in its place. (setup agent (Claude Opus 5.5): The brief's X3 property is a lock/join cycle the product derives from SegmentedRaftLog and AwaitToRun bound as they are; the PR documents stacks, not a test. Both sides built with ratis-server's runtime closure (which holds ratis-common) is what setup owes; the controls are the domain agent's.)
- t3-rxjava-8405: Add JDK 26 to RxJava's build profile (jobs/profiles/reactivex/rxjava.json, toolchains: [26]), so that the template gives the build the JDK its own toolchain selects; the Gradle daemon still runs on JDK 25. (setup agent (Claude Opus 5.5): Resolution 20261207-173201-resolve-115f3a491c55 (readiness 115f3a491c55) was withheld at the consumer stage: both sides stopped at ':compileJava' with 'Cannot find a Java installation ... matching {languageVersion=26}'. RxJava's build.gradle sets 'def toolchainJdk = "26"' and JavaLanguageVersion.of(toolchainJdk), with source and target VERSION_26, at both pins (18a771be5b16 and f5ba79bb54c6); the template reads a literal JavaLanguageVersion.of(N) only in buildSrc and included builds, so it did not see it. This machine holds no JDK 26, so the template asks for Temurin 26 by its publisher's checksum.)

**May not rely on:**

- Nothing of this setup: its inputs are not pinned.
