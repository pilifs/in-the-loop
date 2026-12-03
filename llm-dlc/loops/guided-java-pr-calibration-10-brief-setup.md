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
  builds, JDK 25 and the wrappers' Gradle 8.14.5 (gRPC) and 9.9.0-milestone-2 (Gradle). The second pin job pins
  them.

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
