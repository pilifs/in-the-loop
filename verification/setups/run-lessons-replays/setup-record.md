# Setup record of run-lessons-replays

## Setup record

Written by `jobs/setup.py record` from `verification/setups/run-lessons-replays/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- caffeine-2010: landed-tests at `tests-run` (fix `e3fad04bc635340ffc00b328449e88a0c6bdaa4b`, parent `b26eb4a6d9453cd8075ca64e2d5ac69fbc268503`), https://github.com/ben-manes/caffeine/pull/2010
- spring-boot-52368: landed-tests at `builds` (fix `b4e4837b73228444f6437f50349ea873c1d80b92`, parent `215ec656c80b8d24852b9b9489226d2bc205b0f3`), https://github.com/spring-projects/spring-boot/pull/52368
- micronaut-core-14581: landed-tests at `tests-run` (fix `d9ef39aeed1a3c93a04a664b705a77eaedc52057`, parent `e63b92c178b05bc16a590bf53d94937ab1c5e91b`), https://github.com/micronaut-projects/micronaut-core/pull/14581
- tika-3543: landed-tests at `tests-run` (fix `5992a150a7fe4f7ee7c04420c70fa4d379095799`, parent `339693b6cf22ddcc868294d0f597b946c967b67c`), https://github.com/apache/tika/pull/3543
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/`, `https://central.sonatype.com/repository/`.
- The request is `verification/setups/run-lessons-replays/request.json`, asked by the domain agent of the run in-the-loop-run-lessons-fast-follow (the acceptance replays of its brief, llm-dlc/loops/in-the-loop-run-lessons-fast-follow-brief.md); the input lock is `verification/setups/run-lessons-replays/input-lock.json` (pinned, 21 entries).

### What is ready, at which level, by which receipt

- caffeine-2010: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ef2123d5ad537711616c269e41ecadfd7b2aad9ef4757c42e345d4dc114cb522.json` (1 fetch run and 1 offline run(s), 206 test(s) executed). Lock entries: `revision:caffeine@b26eb4a6d9453cd8075ca64e2d5ac69fbc268503`, `revision:caffeine@e3fad04bc635340ffc00b328449e88a0c6bdaa4b`, `tool:gradle-9.7.1`, `tool:jdk-11.0.33-10`, `tool:jdk-25.0.5-8-LTS`, `tool:jdk-temurin-26`, `tool:prepared-caffeine-release-for-error-prone-3.2.4`. Job `20261203-180000-run-lessons-replays-caffeine-2010-landed-c37bd677`: recorded-elsewhere.
- spring-boot-52368: landed-tests at `builds`, by receipt `verification/readiness/receipts/7bcaf9135cdc80da572598529dbfc6002d184701adfc5da7969657b7e1c2f84f.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:spring-boot@215ec656c80b8d24852b9b9489226d2bc205b0f3`, `revision:spring-boot@b4e4837b73228444f6437f50349ea873c1d80b92`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-180000-run-lessons-replays-spring-boot-52368-la-97d27d94`: recorded-elsewhere.
- micronaut-core-14581: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/69df2a0db8d34092c62d1a9ae54130b791eceb4ea54cfd9ce0f9c18bf5b81ad5.json` (1 fetch run and 1 offline run(s), 48 test(s) executed). Lock entries: `revision:micronaut-core@d9ef39aeed1a3c93a04a664b705a77eaedc52057`, `revision:micronaut-core@e63b92c178b05bc16a590bf53d94937ab1c5e91b`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-180000-run-lessons-replays-micronaut-core-14581-440390fc`: recorded-elsewhere.
- tika-3543: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/470f5f21582eeaf01c7ecbd1ed30fc259dccfef42455f158279e1a58bfd6ca48.json` (1 fetch run and 1 offline run(s), 155 test(s) executed). Lock entries: `revision:tika@339693b6cf22ddcc868294d0f597b946c967b67c`, `revision:tika@5992a150a7fe4f7ee7c04420c70fa4d379095799`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-180000-run-lessons-replays-tika-3543-landed-tes-d6a960c2`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- caffeine-2010 landed-tests: ready at `tests-run` by receipt `ef2123d5ad53`: the task ran through with no network on the base and the bundle the receipt names, and 206 test(s) executed.
- caffeine-2010 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 11.0.33+10, 25.0.5+8-LTS, 26.0.2.1+1. None was offered as another version.
- caffeine-2010 landed-tests: at the fix, the prepared file caffeine-release-for-error-prone (sha256 9d9d2cfd681f, pinned by the lock) was answered on loopback 2 time(s) where the build's own task opened https://repo1.maven.org/maven2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar: the task that fetches it by itself ran as the build has it, on those bytes.
- caffeine-2010 landed-tests: at the fix, the runtime closure was kept: caffeine: 2 entries; jcache: 11 entries, with the sibling jar(s) caffeine-3.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ef2123d5ad53 --module MODULE`), not by hand.
- caffeine-2010 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- caffeine-2010 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- caffeine-2010 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 11.0.33+10, 25.0.5+8-LTS, 26.0.2.1+1. None was offered as another version.
- caffeine-2010 landed-tests: at the parent, the prepared file caffeine-release-for-error-prone (sha256 9d9d2cfd681f, pinned by the lock) was answered on loopback 2 time(s) where the build's own task opened https://repo1.maven.org/maven2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar: the task that fetches it by itself ran as the build has it, on those bytes.
- caffeine-2010 landed-tests: at the parent, the runtime closure was kept: caffeine: 2 entries; jcache: 11 entries, with the sibling jar(s) caffeine-3.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ef2123d5ad53 --module MODULE`), not by hand.
- caffeine-2010 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- caffeine-2010 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- caffeine-2010 landed-tests: it starts from the build profile of ben-manes/caffeine (error-prone-off-without-its-download); each side's record says which of its settings applied to that tree.
- spring-boot-52368 landed-tests: ready at `builds` by receipt `7bcaf9135cdc`: the task ran through with no network on the base and the bundle the receipt names.
- spring-boot-52368 landed-tests: the job's build of the fix is bound to the build its resolution proved: 5 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- spring-boot-52368 landed-tests: the job's build of the parent is bound to the build its resolution proved: 5 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- spring-boot-52368 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- micronaut-core-14581 landed-tests: ready at `tests-run` by receipt `69df2a0db8d3`: the task ran through with no network on the base and the bundle the receipt names, and 48 test(s) executed.
- micronaut-core-14581 landed-tests: the job's build of the fix is bound to the build its resolution proved: 6 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- micronaut-core-14581 landed-tests: the job's build of the parent is bound to the build its resolution proved: 6 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- micronaut-core-14581 landed-tests: it starts from the build profile of micronaut-projects/micronaut-core (standardized-project-names); each side's record says which of its settings applied to that tree.
- tika-3543 landed-tests: ready at `tests-run` by receipt `470f5f21582e`: the task ran through with no network on the base and the bundle the receipt names, and 155 test(s) executed.
- tika-3543 landed-tests: at the fix, the runtime closure was kept: tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-microsoft-module: 34 entries, with the sibling jar(s) tika-parser-datauri-commons-4.3.0-SNAPSHOT.jar, tika-parser-html-module-4.3.0-SNAPSHOT.jar, tika-parser-text-module-4.3.0-SNAPSHOT.jar, tika-parser-xml-module-4.3.0-SNAPSHOT.jar, tika-parser-zip-commons-4.3.0-SNAPSHOT.jar; tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-pkg-module: 8 entries, with the sibling jar(s) tika-parser-zip-commons-4.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 470f5f21582e --module MODULE`), not by hand.
- tika-3543 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- tika-3543 landed-tests: at the parent, the runtime closure was kept: tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-microsoft-module: 34 entries, with the sibling jar(s) tika-parser-datauri-commons-4.3.0-SNAPSHOT.jar, tika-parser-html-module-4.3.0-SNAPSHOT.jar, tika-parser-text-module-4.3.0-SNAPSHOT.jar, tika-parser-xml-module-4.3.0-SNAPSHOT.jar, tika-parser-zip-commons-4.3.0-SNAPSHOT.jar; tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-pkg-module: 8 entries, with the sibling jar(s) tika-parser-zip-commons-4.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 470f5f21582e --module MODULE`), not by hand.
- tika-3543 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- revision `e3fad04bc635340ffc00b328449e88a0c6bdaa4b` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b26eb4a6d9453cd8075ca64e2d5ac69fbc268503` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `d9ef39aeed1a3c93a04a664b705a77eaedc52057` of micronaut-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e63b92c178b05bc16a590bf53d94937ab1c5e91b` of micronaut-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `5992a150a7fe4f7ee7c04420c70fa4d379095799` of tika: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `339693b6cf22ddcc868294d0f597b946c967b67c` of tika: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

- spring-boot-52368 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the landing changed no test class. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `b4e4837b73228444f6437f50349ea873c1d80b92` of spring-boot is pinned by its id alone: its signature is missing.
- revision `215ec656c80b8d24852b9b9489226d2bc205b0f3` of spring-boot is pinned by its id alone: its signature is missing.
