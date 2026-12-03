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

Each call, with its full reason, is in the record below (`setup.py judge`).

## Setup record

Written by `jobs/setup.py record` from `verification/setups/guided-java-pr-calibration-10/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- commons-numbers-225: landed-tests at `tests-run` (fix `1e98cfad5931f9a024d9ad34e1a2face9c43146c`, parent `b839749b5cbba8960925774ad5574e4fea3ce75b`), https://github.com/apache/commons-numbers/pull/225
- hop-9538: landed-tests at `tests-run` (fix `e4602eca94bec2a89788b90252ec2c0903402449`, parent `bd9aed9af4ed272216d198495b50122d58ced3b1`), https://github.com/apache/hop/pull/9538
- sqlite-jdbc-1486: landed-tests at `tests-run` (fix `201218fa2e0aa974529bc9b283d9a33b54289f9f`, parent `77ea1b1a9b6238f3c7c64fc46e90af2f7206c286`), https://github.com/xerial/sqlite-jdbc/pull/1486
- jackson-dataformats-binary-905: landed-tests at `tests-run` (fix `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`, parent `bf62063ba958ab87da720d80b207988b9d054572`), https://github.com/FasterXML/jackson-dataformats-binary/pull/905
- arrow-java-1459: landed-tests at `tests-run` (fix `1c571606649af3065d3352a8499d7ab811ac9670`, parent `1ba29db6142f94329e3db8367b1e3fd4e48b6f30`), https://github.com/apache/arrow-java/pull/1459
- grpc-java-13083: landed-tests at `tests-run` (fix `b73115867acdc501984e037440702a01498cffaa`, parent `a74c3982e3d547ce6dc481d9f9e6489c1ce61810`), https://github.com/grpc/grpc-java/pull/13083
- xtable-906: landed-tests at `builds` (fix `fdf9ac21f730288e434dd6ac6c1f9259d15e15c7`, parent `dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f`), https://github.com/apache/incubator-xtable/pull/906
- maven-12744: landed-tests at `tests-run` (fix `dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a`, parent `24d371b52b97387854771c9cfcd009474bce2086`), https://github.com/apache/maven/pull/12744
- gradle-39630: landed-tests at `builds` (fix `bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55`, parent `edc867e695aa0b086c1444f2d3c2cefbe32fccfb`), https://github.com/gradle/gradle/pull/39630
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://central.sonatype.com/repository/`, `https://repo.gradle.org/gradle/libs-releases/`.
- The request is `verification/setups/guided-java-pr-calibration-10/request.json`, asked by the setup agent of llm-dlc/loops/guided-java-pr-calibration-10-brief.md (Claude Opus 5.5); the input lock is `verification/setups/guided-java-pr-calibration-10/input-lock.json` (pinned, 35 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- commons-numbers-225: landed-tests at `tests-run`: not resolved yet
- hop-9538: landed-tests at `tests-run`: not resolved yet
- sqlite-jdbc-1486: landed-tests at `tests-run`: not resolved yet
- jackson-dataformats-binary-905: landed-tests at `tests-run`: not resolved yet
- arrow-java-1459: landed-tests at `tests-run`: not resolved yet
- grpc-java-13083: landed-tests at `tests-run`: not resolved yet
- xtable-906: landed-tests at `builds`: not resolved yet
- maven-12744: landed-tests at `tests-run`: not resolved yet
- gradle-39630: landed-tests at `builds`: not resolved yet

### The judgment calls, and by whom

- J1. commons-cli-453: Pin Commons CLI #453 with no build task By setup agent (Claude Opus 5.5): The brief asks for a documentation-only disposition with zero runtime claims and zero upstream builds; the two pinned trees and their blob ids are all the disposition needs, and the mirror gives them.
- J2. Name github.com/xerial/, github.com/grpc/, github.com/gradle/ and repo.gradle.org/gradle/libs-releases/, which are not on the machine's list By setup agent (Claude Opus 5.5): Each is the project's own repository (SQLite JDBC, gRPC Java, Gradle) or the repository Gradle's own build resolves its internal libraries from; there is no mirror on this machine holding the pins. Under fetch_unlisted = warn their fetches are warned and the sources proposed for the user.
- J3. grpc-java-13083: gRPC Java is built on JDK 21 (template option jdk: 21), with its projects named grpc-FOLDER and -PskipCodegen=true -PskipAndroid=true (case set) By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): Its wrapper names Gradle 8.14.5, which runs on Java up to 24, so the template's default of 25 for a Gradle build with no daemon JVM criteria would not start; 21 is on this machine. settings.gradle maps :grpc-core to core/ and builds the C++ codegen and the Android projects unless the two switches are set; RetriableStream and its test are in grpc-core and need neither.
- J4. gradle-39630: Gradle's task names :architecture-test:checkBinaryCompatibility and :architecture-test:checkSinceForNonPublicApi (case set gradleFlags), with -Dorg.gradle.isolated-projects=false; it is ready at the level builds, with no runtime closure By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The landing changed only build-logic/binary-compatibility/src/main/groovy/gradlebuild.binary-compatibility.gradle: no module jar or landed test names a task, and the brief's experiment is on these two tasks at both pins. gradle.properties turns isolated projects on, which needs the configuration cache the template's step turns off. A receipt shows the tasks ran offline at both pins; it shows nothing about build-cache reuse, which is the domain work's experiment (the step runs with --no-build-cache).
- J5. xtable-906: XTable keeps the jar of xtable-utilities (jarModules), at the level builds By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The landing is one line of xtable-utilities/pom.xml (a ServicesResourceTransformer in the shade plugin), so no production class changed and the template would build the whole reactor and keep no jar. The shade plugin replaces the module's main jar with the bundle (original-*.jar is not kept), which is the artifact the brief inspects at each pin. The landing changed no test, so the task builds and runs none.
- J6. maven-12744: Maven keeps impl/maven-core and apache-maven (jarModules), each with its runtime closure; the older consumer is the machine's Maven 3.10.0 tree, already a pinned tool of the request By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The brief needs a runnable Maven at each pin. apache-maven is the distribution's pom module: building it with -am builds every module of the distribution, and its runtime closure lists each one's jar at the pin and every other lib entry by digest, from which the domain work assembles the Maven of that pin; its zip is not kept (the step keeps jars). Maven 3.10.0 is older than 4.1.0-SNAPSHOT at both pins and is the one Maven this machine holds, pinned by the lock as a tool.
- J7. sqlite-jdbc-1486: No SQLite reader is fetched: this machine has no sqlite3 command, and Python's sqlite3 module (SQLite 3.46.1) is the independent reader at hand By the setup agent of guided-java-pr-calibration-10 (Claude Opus 5.5): The brief asks for a fixed independent reader after reopening. Python's standard library links its own SQLite, separate from the driver's bundled native library; choosing it or another reader is the domain work's, and nothing for it needs to be prepared.

**Not yet in a build profile:**

- grpc-java-13083: its own setting is in no build profile (gradleProject: grpc-{folder}; gradleFlags: -PskipCodegen=true -PskipAndroid=true): gRPC's settings.gradle names each project grpc-FOLDER (core is :grpc-core), and builds the C++ protoc plugin and the Android projects unless skipCodegen and skipAndroid are set (its own message: 'To avoid building Android projects, set -PskipAndroid=true'); neither is needed for grpc-core's jar and RetriableStreamTest. Put it into `jobs/profiles/grpc/grpc-java.json` with its reason, the revisions it was seen at and the judgment call, in the same commit as this record: the next setup of the project starts from the profile, not from this case.
- gradle-39630: its own setting is in no build profile (gradleFlags: :architecture-test:checkBinaryCompatibility :architecture-test:checkSinceForNonPublicApi -Dorg.gradle.isolated-projects=false): the landing changed only build-logic's gradlebuild.binary-compatibility.gradle, so no module's jar or test names the task; the brief's experiment is on :architecture-test:checkBinaryCompatibility and :architecture-test:checkSinceForNonPublicApi, which these name. gradle.properties turns isolated projects on, which needs the configuration cache the step turns off (--no-configuration-cache), so it is turned off for this run. Put it into `jobs/profiles/gradle/gradle.json` with its reason, the revisions it was seen at and the judgment call, in the same commit as this record: the next setup of the project starts from the profile, not from this case.

### What a domain agent may and may not rely on

**May rely on:**

- revision `8d48071cf5c9b1050799ed4663fcfa9b7d342464` of commons-cli: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1e98cfad5931f9a024d9ad34e1a2face9c43146c` of commons-numbers: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e4602eca94bec2a89788b90252ec2c0903402449` of hop: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `bd9aed9af4ed272216d198495b50122d58ced3b1` of hop: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `201218fa2e0aa974529bc9b283d9a33b54289f9f` of sqlite-jdbc: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc` of jackson-dataformats-binary: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1c571606649af3065d3352a8499d7ab811ac9670` of arrow-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1ba29db6142f94329e3db8367b1e3fd4e48b6f30` of arrow-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b73115867acdc501984e037440702a01498cffaa` of grpc-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a74c3982e3d547ce6dc481d9f9e6489c1ce61810` of grpc-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fdf9ac21f730288e434dd6ac6c1f9259d15e15c7` of incubator-xtable: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f` of incubator-xtable: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a` of maven: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `24d371b52b97387854771c9cfcd009474bce2086` of maven: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55` of gradle: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `edc867e695aa0b086c1444f2d3c2cefbe32fccfb` of gradle: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- commons-cli-453: Pin Commons CLI #453 with no build task (setup agent (Claude Opus 5.5): The brief asks for a documentation-only disposition with zero runtime claims and zero upstream builds; the two pinned trees and their blob ids are all the disposition needs, and the mirror gives them.)
- Name github.com/xerial/, github.com/grpc/, github.com/gradle/ and repo.gradle.org/gradle/libs-releases/, which are not on the machine's list (setup agent (Claude Opus 5.5): Each is the project's own repository (SQLite JDBC, gRPC Java, Gradle) or the repository Gradle's own build resolves its internal libraries from; there is no mirror on this machine holding the pins. Under fetch_unlisted = warn their fetches are warned and the sources proposed for the user.)

**May not rely on:**

- commons-numbers-225 landed-tests: no readiness yet (not resolved yet).
- hop-9538 landed-tests: no readiness yet (not resolved yet).
- sqlite-jdbc-1486 landed-tests: no readiness yet (not resolved yet).
- jackson-dataformats-binary-905 landed-tests: no readiness yet (not resolved yet).
- arrow-java-1459 landed-tests: no readiness yet (not resolved yet).
- grpc-java-13083 landed-tests: no readiness yet (not resolved yet).
- xtable-906 landed-tests: no readiness yet (not resolved yet).
- maven-12744 landed-tests: no readiness yet (not resolved yet).
- gradle-39630 landed-tests: no readiness yet (not resolved yet).
- revision `03b21f541501ef8c13cb3ad4a2aa96dd600d2b45` of commons-cli is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `b839749b5cbba8960925774ad5574e4fea3ce75b` of commons-numbers is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `77ea1b1a9b6238f3c7c64fc46e90af2f7206c286` of sqlite-jdbc is pinned by its id alone: its signature is missing.
- revision `bf62063ba958ab87da720d80b207988b9d054572` of jackson-dataformats-binary is pinned by its id alone: its signature is missing.
