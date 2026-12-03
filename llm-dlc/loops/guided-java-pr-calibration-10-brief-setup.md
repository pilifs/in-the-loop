# Setup of the guided Java PR calibration: ten merged pull requests

The setup phase of [`guided-java-pr-calibration-10-brief.md`](guided-java-pr-calibration-10-brief.md), done through
`/run-setup` (`jobs/setup.py`). One request for the ten cases:
[`verification/setups/guided-java-pr-calibration-10/request.json`](../../verification/setups/guided-java-pr-calibration-10/request.json).
The brief names no existing project setup request and has no `.routing.json` sibling, so there is nothing to reuse
or index.

## What was asked

- Every case is a merged pull request with both sides pinned by full commit id, the fix's first parent as the
  brief's table gives it.
- Commons CLI #453 is pinned with no build task: the brief asks for a documentation-only disposition with zero
  upstream builds, which needs the pinned sources alone.
- The other nine use the task template `landed-tests`: both pins built offline on prepared inputs, the landed test
  classes run at the fix (`tests-run`), the parent build-only where it has none of them. Cases 2 to 9 keep their
  runtime closure (`runtime`), since each claim of the brief is a JVM observation through a caller on the built
  artifacts. Gradle #39630 is a build-cache experiment on the build's own tasks, not a class-path observation.
- Sources: none of the ten pins is in a mirror here. Commons CLI, SQLite JDBC, Arrow Java, Maven and Gradle have
  shallow mirrors that lack them, which the pin job fetches into. Commons Numbers, Hop, Jackson Dataformats Binary,
  gRPC Java and XTable have none, which the pin job clones. `github.com/apache/` and `github.com/FasterXML/` are
  allowed; `github.com/xerial/`, `github.com/grpc/` and `github.com/gradle/` are not on the machine's list, and are
  named because each is the project's own repository: those fetches are warned and the folders proposed.
- Dependencies resolve through the door from this machine's S-batch mirror first, then Maven Central, the Gradle
  plugin portal, central.sonatype.com, and Gradle's own `repo.gradle.org/gradle/libs-releases/` (not on the list;
  named because Gradle's build resolves its internal libraries there).

- The first pin job (20261203-170600-guided-java-pr-calib-pin-90085505) passed and brought all twenty pins into the
  mirrors. `expand` then read each build from them and added its tools: JDK 21 and Maven 3.10.0 for the seven Maven
  builds, JDK 25 and the wrappers' Gradle 8.14.5 (gRPC) and 9.9.0-milestone-2 (Gradle). The second pin job
  (20261203-170600-guided-java-pr-calib-pin-997de36f) passed and pinned them: the lock has 35 entries and no problems.
- `setup.py tasks` then wrote one readiness operation a case and batch `guided-java-pr-calibration-10` of nine jobs:
  seven at `tests-run`, XTable and Gradle at `builds`. Each waits for its resolution job's receipt.
- Six came back ready (Commons Numbers, Hop, SQLite JDBC, Arrow Java, XTable, Maven). Three were withheld at the
  fetch stage: Jackson Dataformats Binary because its parent `tools.jackson:jackson-base:3.4.0-SNAPSHOT` is in no
  repository; gRPC Java because `com.android.tools:r8:8.1.44` is in none of the request's; Gradle because Gradle's
  own signature check asked for `.asc` files Maven Central serves with no checksum, after its build had stopped for
  want of a JDK 17 toolchain. Jackson took the first step of the ladder (`setup.py fallback`: the task
  `exact-sources`); gRPC and Gradle got build profiles. Gradle's tools changed (JDK 17), so a third pin job
  (20261203-170600-guided-java-pr-calib-pin-9ec608f5) pins them before `lock` and `tasks` run again.
- That pin job passed: the lock has 36 entries and no problems. `tasks` kept the six ready operations under the
  same keys, so their receipts stand, and wrote three new ones with their jobs: Jackson's `exact-sources`
  (20261203-170600-guided-java-pr-calib-jackson-dataformats-b59bac1c), gRPC Java
  (…-grpc-java-13083-land-683dc61c) and Gradle (…-gradle-39630-landed-798a1587), the last two superseding the
  blocked jobs of the first round. Jackson's `landed-tests` stays withheld (its operation is unchanged and its
  SNAPSHOT still gone); its job stays blocked, and the `exact-sources` task stands in for it.
- All three came back withheld:
  - **Jackson's `exact-sources`** (b628117db151) was withheld at the consumer stage as undiagnosed. javac stopped on
    2,097 errors, beginning with `JsonParser` not found: jackson-core is a SNAPSHOT of the same line and has gone
    too. A second `setup.py fallback` took the ladder's next step (J12) and added released inputs:
    `jackson-dataformat-avro` 3.4.0 and 3.4.1 for both sides, the parent side as the case
    `jackson-dataformats-binary-905-parent-release`. Released inputs are pinned, so the request was pinned
    again.
  - **gRPC Java** (36f0613541f7) was withheld at the fetch stage as unverifiable: `r8-8.1.44.pom` is in
    `https://storage.googleapis.com/r8-releases/raw/` with no `.sha1` beside it. I didn't route round the door's
    checksum rule. Instead the profile now deletes the one `settings.gradle` line that asks for `r8` (J13, which
    supersedes J9), and the case no longer names that repository.
  - **Gradle** (476504afab56) was withheld at the fetch stage as absent: `gradle:gradle:9.9.0-20261024023353`.
    This is the baseline distribution that both of the brief's tasks compare against. Gradle's build resolves it
    from an Ivy repository on `services.gradle.org`, and the door doesn't redirect Ivy repositories. I stopped
    there (J14).
- The fourth pin job (20261203-170600-guided-java-pr-calib-pin-fb3acfe2) and two released-input jobs (…-cd83099c
  for the fix, …-226ed3eb for the parent) are in batch `guided-java-pr-calibration-10-pin`. After them come
  `lock`, then `tasks` (a new gRPC operation, and none for Jackson's released inputs beyond the match), then the
  record.

## What I decided

Where the template could not read a case from its diff alone, the case says what it needs:

- **gRPC Java** runs on JDK 21, since its Gradle 8.14.5 does not run on 25. Its projects are named `grpc-FOLDER`,
  and its codegen and Android projects are skipped.
- **Gradle** names the brief's two architecture-test tasks, since the landing changed a build-logic script and no
  module. Its task is ready at `builds`; what the build cache does is the domain work's experiment.
- **XTable** keeps the `xtable-utilities` bundle, the jar the brief inspects, since the landing changed one line of
  its POM.
- **Maven** keeps `maven-core` and the `apache-maven` distribution module, each with its runtime closure, from which
  a Maven of each pin is assembled. The older consumer is the machine's Maven 3.10.0, a pinned tool.
- **SQLite JDBC**: nothing is fetched for the independent reader; Python's own SQLite is on the machine.

After the first receipts:

- **Jackson Dataformats Binary** is built from its exact pinned sources with javac (`exact-sources`, J8), since
  the SNAPSHOT parent is gone. Only if that is withheld too does a second `fallback` take released inputs.
- **gRPC Java** resolves `r8` from the project's own `https://storage.googleapis.com/r8-releases/raw/`, which
  its `settings.gradle` names and the machine's list does not (J9). Its JDK and settings from J3 moved into the
  new profile [`jobs/profiles/grpc/grpc-java.json`](../../jobs/profiles/grpc/grpc-java.json).
- **Gradle** gets a JDK 17 toolchain and a 10 GiB, 90-minute estimate (J10), and runs with
  `--dependency-verification=off` (J11): every file the door stages is still held to its repository's `.sha1`,
  but no claim may say Gradle verified its build dependencies. These and J4's isolated-projects switch are in the
  new profile [`jobs/profiles/gradle/gradle.json`](../../jobs/profiles/gradle/gradle.json); the case keeps only
  the two task names the brief needs.

Each call, with its full reason, is in the record below (`setup.py judge`).

## Setup record

Written by `jobs/setup.py record` from `verification/setups/guided-java-pr-calibration-10/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- commons-numbers-225: landed-tests at `tests-run` (fix `1e98cfad5931f9a024d9ad34e1a2face9c43146c`, parent `b839749b5cbba8960925774ad5574e4fea3ce75b`), https://github.com/apache/commons-numbers/pull/225
- hop-9538: landed-tests at `tests-run` (fix `e4602eca94bec2a89788b90252ec2c0903402449`, parent `bd9aed9af4ed272216d198495b50122d58ced3b1`), https://github.com/apache/hop/pull/9538
- sqlite-jdbc-1486: landed-tests at `tests-run` (fix `201218fa2e0aa974529bc9b283d9a33b54289f9f`, parent `77ea1b1a9b6238f3c7c64fc46e90af2f7206c286`), https://github.com/xerial/sqlite-jdbc/pull/1486
- jackson-dataformats-binary-905: landed-tests at `tests-run` (fix `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`, parent `bf62063ba958ab87da720d80b207988b9d054572`), https://github.com/FasterXML/jackson-dataformats-binary/pull/905
- jackson-dataformats-binary-905: exact-sources at `builds` (fix `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`, parent `bf62063ba958ab87da720d80b207988b9d054572`), https://github.com/FasterXML/jackson-dataformats-binary/pull/905
- jackson-dataformats-binary-905: released inputs (fix `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`, parent `bf62063ba958ab87da720d80b207988b9d054572`)
- jackson-dataformats-binary-905-parent-release: released inputs (fix `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`, parent `bf62063ba958ab87da720d80b207988b9d054572`)
- arrow-java-1459: landed-tests at `tests-run` (fix `1c571606649af3065d3352a8499d7ab811ac9670`, parent `1ba29db6142f94329e3db8367b1e3fd4e48b6f30`), https://github.com/apache/arrow-java/pull/1459
- grpc-java-13083: landed-tests at `tests-run` (fix `b73115867acdc501984e037440702a01498cffaa`, parent `a74c3982e3d547ce6dc481d9f9e6489c1ce61810`), https://github.com/grpc/grpc-java/pull/13083
- xtable-906: landed-tests at `builds` (fix `fdf9ac21f730288e434dd6ac6c1f9259d15e15c7`, parent `dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f`), https://github.com/apache/incubator-xtable/pull/906
- maven-12744: landed-tests at `tests-run` (fix `dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a`, parent `24d371b52b97387854771c9cfcd009474bce2086`), https://github.com/apache/maven/pull/12744
- gradle-39630: landed-tests at `builds` (fix `bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55`, parent `edc867e695aa0b086c1444f2d3c2cefbe32fccfb`), https://github.com/gradle/gradle/pull/39630
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://central.sonatype.com/repository/`, `https://repo.gradle.org/gradle/libs-releases/`.
- The request is `verification/setups/guided-java-pr-calibration-10/request.json`, asked by the setup agent of llm-dlc/loops/guided-java-pr-calibration-10-brief.md (Claude Opus 5.5); the input lock is `verification/setups/guided-java-pr-calibration-10/input-lock.json` (not composed, 0 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- the pin: the pin job 20261203-170600-guided-java-pr-calib-pin-fb3acfe2 has written no verification/setups/guided-java-pr-calibration-10/pins.json yet (it is uncommitted: its file is in the working copy and in no commit of the queue: commit it to queue it): wait for it (`pipeline.py wait --batch guided-java-pr-calibration-10-pin`)

### The judgment calls, and by whom

- J1. commons-cli-453: Pin Commons CLI #453 with no build task By setup agent (Claude Opus 5.5): The brief asks for a documentation-only disposition with zero runtime claims and zero upstream builds; the two pinned trees and their blob ids are all the disposition needs, and the mirror gives them.
- J2. Name github.com/xerial/, github.com/grpc/, github.com/gradle/ and repo.gradle.org/gradle/libs-releases/, which are not on the machine's list By setup agent (Claude Opus 5.5): Each is the project's own repository (SQLite JDBC, gRPC Java, Gradle) or the repository Gradle's own build resolves its internal libraries from; there is no mirror on this machine holding the pins. Under fetch_unlisted = warn their fetches are warned and the sources proposed for the user.
- J3. grpc-java-13083: gRPC Java is built on JDK 21 (template option jdk: 21), with its projects named grpc-FOLDER and -PskipCodegen=true -PskipAndroid=true (case set) By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Its wrapper names Gradle 8.14.5, which runs on Java up to 24, so the template's default of 25 for a Gradle build with no daemon JVM criteria would not start; 21 is on this machine. settings.gradle maps :grpc-core to core/ and builds the C++ codegen and the Android projects unless the two switches are set; RetriableStream and its test are in grpc-core and need neither.
- J4. gradle-39630: Gradle's task names :architecture-test:checkBinaryCompatibility and :architecture-test:checkSinceForNonPublicApi (case set gradleFlags), with -Dorg.gradle.isolated-projects=false; it is ready at the level builds, with no runtime closure By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The landing changed only build-logic/binary-compatibility/src/main/groovy/gradlebuild.binary-compatibility.gradle: no module jar or landed test names a task, and the brief's experiment is on these two tasks at both pins. gradle.properties turns isolated projects on, which needs the configuration cache the template's step turns off. A receipt shows the tasks ran offline at both pins; it shows nothing about build-cache reuse, which is the domain work's experiment (the step runs with --no-build-cache).
- J5. xtable-906: XTable keeps the jar of xtable-utilities (jarModules), at the level builds By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The landing is one line of xtable-utilities/pom.xml (a ServicesResourceTransformer in the shade plugin), so no production class changed and the template would build the whole reactor and keep no jar. The shade plugin replaces the module's main jar with the bundle (original-*.jar is not kept), which is the artifact the brief inspects at each pin. The landing changed no test, so the task builds and runs none.
- J6. maven-12744: Maven keeps impl/maven-core and apache-maven (jarModules), each with its runtime closure; the older consumer is the machine's Maven 3.10.0 tree, already a pinned tool of the request By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The brief needs a runnable Maven at each pin. apache-maven is the distribution's pom module: building it with -am builds every module of the distribution, and its runtime closure lists each one's jar at the pin and every other lib entry by digest, from which the domain work assembles the Maven of that pin; its zip is not kept (the step keeps jars). Maven 3.10.0 is older than 4.1.0-SNAPSHOT at both pins and is the one Maven this machine holds, pinned by the lock as a tool.
- J7. sqlite-jdbc-1486: No SQLite reader is fetched: this machine has no sqlite3 command, and Python's sqlite3 module (SQLite 3.46.1) is the independent reader at hand By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The brief asks for a fixed independent reader after reopening. Python's standard library links its own SQLite, separate from the driver's bundled native library; choosing it or another reader is the domain work's, and nothing for it needs to be prepared.
- J8. jackson-dataformats-binary-905: jackson-dataformats-binary-905 is built from its exact pinned sources (the task exact-sources), since its build cannot be configured: evidence about the module's own classes as javac compiles them, not about the project's build, its plugins or the artifact it publishes By python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone): its landed-tests task was withheld at the fetch stage: tools.jackson:jackson-base:3.4.0-SNAPSHOT is gone from every repository the request names, and the pin's sources, resources and version template need no parent to compile (the first step of the ladder, before any release)
- J9. ~~withdrawn, replaced by J13~~ grpc-java-13083: Name https://storage.googleapis.com/r8-releases/raw/, which is not on the machine's list, as gRPC Java's repository (profile jobs/profiles/grpc/grpc-java.json, asked after the request's resolveFrom), and move J3's JDK and settings from the case into that profile By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Readiness afaf376f17a0 was withheld at the fetch stage: com.android.tools:r8:8.1.44 is in none of the request's repositories. settings.gradle at both pins puts it on the settings class path unconditionally (pluginManagement buildscript), from this repository, which the project names itself; -PskipAndroid=true does not avoid it. Under fetch_unlisted = warn its fetches are warned and the source proposed for the user. If the repository serves no .sha1 beside r8's files, the next receipt says unverifiable, and that is reported, not routed round.
- J10. gradle-39630: Give Gradle's build a JDK 17 toolchain (the machine's 17.0.21, profile toolchains) and a task estimate of 4 CPUs, 10 GiB and 90 minutes (profile resources), and move J4's -Dorg.gradle.isolated-projects=false into the profile By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Readiness 627198827963: both pins' fetch runs stopped on 'Cannot find a Java installation ... matching languageVersion=17' (:process-services-base:compileTestGroovy; that module's build compiles multi-release classes for 17), which the template does not read from the pin. The resolution peaked at 9.0 GiB, at the default cap of one and a half times 6 GiB, and its fetch run took 33 minutes.
- J11. gradle-39630: Run Gradle's build with --dependency-verification=off (profile setting dependency-verification-off) By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): gradle/verification-metadata.xml verifies signatures, so Gradle asks for each dependency's .asc; Maven Central serves them with no .sha1, so the door marks them unverifiable and never stages them, and readiness 627198827963 was withheld for kotlin-gradle-plugin-annotations-2.4.20.pom.asc (590 such files). With it off Gradle asks for none, and every staged file is still held to its repository's .sha1. Condition: Gradle's own signature and checksum check of its build dependencies is not run, so no claim may say it was; the brief's experiment (task cache keys of two architecture-test tasks) does not depend on it, and a domain agent running Gradle on the bundle passes the same flag.
- J12. jackson-dataformats-binary-905: jackson-dataformats-binary-905 is set up from released inputs (tools.jackson.dataformat:jackson-dataformat-avro:3.4.0, tools.jackson.dataformat:jackson-dataformat-avro:3.4.1; the parent side against tools.jackson.dataformat:jackson-dataformat-avro:3.4.0, tools.jackson.dataformat:jackson-dataformat-avro:3.4.1): a release whose sources hold the pin's changed files is a released input, and is not a build of the revision By python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone): tools.jackson:jackson-base:3.4.0-SNAPSHOT is gone, and the exact-sources build was withheld as well (undiagnosed): the second step of the ladder, under the user's standing decision of 2026-11-26: a pin whose build cannot be configured from public sources is set up from released inputs
- J13. grpc-java-13083: Build gRPC Java with the one line of settings.gradle that puts com.android.tools:r8:8.1.44 on the settings class path deleted (profile setting drop-r8-settings-classpath, a prepare step), and stop asking https://storage.googleapis.com/r8-releases/raw/ By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Readiness 36f0613541f7 was withheld at the fetch stage as unverifiable: r8-8.1.44.pom is in that repository with no .sha1 beside it, so nothing vouches for it, and no other repository the request names has the artifact (afaf376f17a0, absent). The line only replaces AGP 7.4's D8/R8 for the Android projects, which -PskipAndroid=true (J3) already leaves out; dropping it removes the need for the unverified file rather than fetching it. Condition: at both pins the built tree differs from the pinned settings.gradle by that line, so no claim may rest on this build about the Android modules, D8/R8, or the settings class path; the module RetriableStream lives in (grpc-core) and its tests are untouched. Replaces J9.
- J14. gradle-39630: Stop Gradle #39630's setup at the withheld receipt 476504afab56 and report it; try no narrower task By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Both tasks the brief names (:architecture-test:checkBinaryCompatibility and :architecture-test:checkSinceForNonPublicApi) compare against a baseline distribution, gradle:gradle:9.9.0-20261024023353 (released-versions.json's latest nightly), which build-logic/binary-compatibility resolves from an Ivy repository at https://services.gradle.org/distributions-snapshots/. The door redirects Maven repositories only (jobs/README.md: an Ivy repository is not redirected), so the fetch run asked for a Maven POM nobody has (absent at every source), and no profile setting can change that without a change to jobs/ code. A narrower task would not exercise the brief's two tasks; the brief allows a normalization fixture at fixture level, which a domain agent can ask for mid-proof (setup.py add). Nothing about these two tasks may be claimed from this setup.

**Not yet in a build profile:**

- gradle-39630: its own setting is in no build profile (gradleFlags: :architecture-test:checkBinaryCompatibility :architecture-test:checkSinceForNonPublicApi): the landing changed only build-logic's gradlebuild.binary-compatibility.gradle, so no module's jar or test names the task; the brief's experiment is on :architecture-test:checkBinaryCompatibility and :architecture-test:checkSinceForNonPublicApi, which these name (the build's own settings are in jobs/profiles/gradle/gradle.json). Put it into `jobs/profiles/gradle/gradle.json` with its reason, the revisions it was seen at and the judgment call, in the same commit as this record: the next setup of the project starts from the profile, not from this case.

### What a domain agent may and may not rely on

**May rely on:**

- commons-cli-453: Pin Commons CLI #453 with no build task (setup agent (Claude Opus 5.5): The brief asks for a documentation-only disposition with zero runtime claims and zero upstream builds; the two pinned trees and their blob ids are all the disposition needs, and the mirror gives them.)
- Name github.com/xerial/, github.com/grpc/, github.com/gradle/ and repo.gradle.org/gradle/libs-releases/, which are not on the machine's list (setup agent (Claude Opus 5.5): Each is the project's own repository (SQLite JDBC, gRPC Java, Gradle) or the repository Gradle's own build resolves its internal libraries from; there is no mirror on this machine holding the pins. Under fetch_unlisted = warn their fetches are warned and the sources proposed for the user.)
- gradle-39630: Give Gradle's build a JDK 17 toolchain (the machine's 17.0.21, profile toolchains) and a task estimate of 4 CPUs, 10 GiB and 90 minutes (profile resources), and move J4's -Dorg.gradle.isolated-projects=false into the profile (the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Readiness 627198827963: both pins' fetch runs stopped on 'Cannot find a Java installation ... matching languageVersion=17' (:process-services-base:compileTestGroovy; that module's build compiles multi-release classes for 17), which the template does not read from the pin. The resolution peaked at 9.0 GiB, at the default cap of one and a half times 6 GiB, and its fetch run took 33 minutes.)
- gradle-39630: Run Gradle's build with --dependency-verification=off (profile setting dependency-verification-off) (the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): gradle/verification-metadata.xml verifies signatures, so Gradle asks for each dependency's .asc; Maven Central serves them with no .sha1, so the door marks them unverifiable and never stages them, and readiness 627198827963 was withheld for kotlin-gradle-plugin-annotations-2.4.20.pom.asc (590 such files). With it off Gradle asks for none, and every staged file is still held to its repository's .sha1. Condition: Gradle's own signature and checksum check of its build dependencies is not run, so no claim may say it was; the brief's experiment (task cache keys of two architecture-test tasks) does not depend on it, and a domain agent running Gradle on the bundle passes the same flag.)

**May not rely on:**

- Nothing of this setup: its inputs are not pinned.
- jackson-dataformats-binary-905: jackson-dataformats-binary-905 is built from its exact pinned sources (the task exact-sources), since its build cannot be configured: evidence about the module's own classes as javac compiles them, not about the project's build, its plugins or the artifact it publishes (python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone): its landed-tests task was withheld at the fetch stage: tools.jackson:jackson-base:3.4.0-SNAPSHOT is gone from every repository the request names, and the pin's sources, resources and version template need no parent to compile (the first step of the ladder, before any release))
- jackson-dataformats-binary-905: jackson-dataformats-binary-905 is set up from released inputs (tools.jackson.dataformat:jackson-dataformat-avro:3.4.0, tools.jackson.dataformat:jackson-dataformat-avro:3.4.1; the parent side against tools.jackson.dataformat:jackson-dataformat-avro:3.4.0, tools.jackson.dataformat:jackson-dataformat-avro:3.4.1): a release whose sources hold the pin's changed files is a released input, and is not a build of the revision (python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone): tools.jackson:jackson-base:3.4.0-SNAPSHOT is gone, and the exact-sources build was withheld as well (undiagnosed): the second step of the ladder, under the user's standing decision of 2026-11-26: a pin whose build cannot be configured from public sources is set up from released inputs)
- grpc-java-13083: Build gRPC Java with the one line of settings.gradle that puts com.android.tools:r8:8.1.44 on the settings class path deleted (profile setting drop-r8-settings-classpath, a prepare step), and stop asking https://storage.googleapis.com/r8-releases/raw/ (the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Readiness 36f0613541f7 was withheld at the fetch stage as unverifiable: r8-8.1.44.pom is in that repository with no .sha1 beside it, so nothing vouches for it, and no other repository the request names has the artifact (afaf376f17a0, absent). The line only replaces AGP 7.4's D8/R8 for the Android projects, which -PskipAndroid=true (J3) already leaves out; dropping it removes the need for the unverified file rather than fetching it. Condition: at both pins the built tree differs from the pinned settings.gradle by that line, so no claim may rest on this build about the Android modules, D8/R8, or the settings class path; the module RetriableStream lives in (grpc-core) and its tests are untouched.)
- gradle-39630: Stop Gradle #39630's setup at the withheld receipt 476504afab56 and report it; try no narrower task (the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Both tasks the brief names (:architecture-test:checkBinaryCompatibility and :architecture-test:checkSinceForNonPublicApi) compare against a baseline distribution, gradle:gradle:9.9.0-20261024023353 (released-versions.json's latest nightly), which build-logic/binary-compatibility resolves from an Ivy repository at https://services.gradle.org/distributions-snapshots/. The door redirects Maven repositories only (jobs/README.md: an Ivy repository is not redirected), so the fetch run asked for a Maven POM nobody has (absent at every source), and no profile setting can change that without a change to jobs/ code. A narrower task would not exercise the brief's two tasks; the brief allows a normalization fixture at fixture level, which a domain agent can ask for mid-proof (setup.py add). Nothing about these two tasks may be claimed from this setup.)
