# Setup record of vf097-replays

## Setup record

Written by `jobs/setup.py record` from `verification/setups/vf097-replays/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- spring-framework-37593: landed-tests at `tests-run` (fix `02ae0d4790499ae81c66020f1fbaa1a5855234c4`, parent `4b0880ef1b639c24cee7e27663d6a62af73df031`), https://github.com/spring-projects/spring-framework/pull/37593
- spring-framework-37718: landed-tests at `tests-run` (fix `797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1`, parent `ef3426f033060917e38d519c43dc47f30c036774`), https://github.com/spring-projects/spring-framework/pull/37718
- junit-framework-5852: landed-tests at `tests-run` (fix `9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441`, parent `4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f`), https://github.com/junit-team/junit-framework/pull/5852
- jackson-databind-6241: landed-tests at `tests-run` (fix `a95ad4fc2e30708bfae411e4b313129852d47c51`, parent `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44`), https://github.com/FasterXML/jackson-databind/pull/6241
- jackson-core-1636: landed-tests at `tests-run` (fix `a983197a26f9279f64bbafcc6d26799ff5a008b3`, parent `a599dc31b38fb1d7764661df2b36459244e96c64`), https://github.com/FasterXML/jackson-core/pull/1636
- avro-3822: landed-tests at `tests-run` (fix `326950f40c1172f7564c757b0e51c39883721083`, parent `87212a6d47247a30dff247d16386d722c56d4390`), https://github.com/apache/avro/pull/3822
- lucene-16382: landed-tests at `tests-run` (fix `0c64c02c63d70b6addbf14bdf201dc49d85cf200`, parent `263c3a4765f031c41eab7395473b7cf677eb4d67`), https://github.com/apache/lucene/pull/16382
- logging-log4j2-4245: landed-tests at `tests-run` (fix `abcb38f9ccbe52542b660f939cef4066b6012c66`, parent `668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c`), https://github.com/apache/logging-log4j2/pull/4245
- jackson-core-1619: landed-tests at `tests-run` (fix `479765ba7abd52c283e81ed7a47aee0f09ba3032`, parent `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`), https://github.com/FasterXML/jackson-core/pull/1619
- jackson-core-1619: exact-sources at `builds` (fix `479765ba7abd52c283e81ed7a47aee0f09ba3032`, parent `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`), https://github.com/FasterXML/jackson-core/pull/1619
- kafka-24440: landed-tests at `tests-run` (fix `b96f096fb2a355c57f1cb978b357f2e1f917d48e`, parent `8cdab7aace97151927a14ad99899979bf418cb02`), https://github.com/apache/kafka/pull/24440
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/vf097-replays/request.json`, asked by the domain agent of the run in-the-loop-vf097-runner-and-setup-lessons (the acceptance replays of its brief); the input lock is `verification/setups/vf097-replays/input-lock.json` (pinned, 40 entries).

### What is ready, at which level, by which receipt

- spring-framework-37593: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/f535b8b55aa08d9fb8cc0f66f2666b69abbc7f4d79ecf5592fd3ccb7999b707a.json` (1 fetch run and 1 offline run(s), 94 test(s) executed). Lock entries: `revision:spring-framework@02ae0d4790499ae81c66020f1fbaa1a5855234c4`, `revision:spring-framework@4b0880ef1b639c24cee7e27663d6a62af73df031`, `tool:gradle-9.8.2`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-spring-framework-375-373dc9eb`: recorded-elsewhere.
- spring-framework-37718: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c7b41a8b5fc91bbecca0c4b5d45006d3ce63032b55b53397a30ef2b23636c073.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-framework@797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1`, `revision:spring-framework@ef3426f033060917e38d519c43dc47f30c036774`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-spring-framework-377-457b452d`: recorded-elsewhere.
- junit-framework-5852: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/4a00810ea1ecd799a50d59b9ecf13630d1aba612dc7d640eed18d4560429a8c0.json` (1 fetch run and 1 offline run(s), 104 test(s) executed). Lock entries: `revision:junit-framework@4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f`, `revision:junit-framework@9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441`, `tool:gradle-9.7.0-rc-1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-24.0.2-12`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-junit-framework-5852-d3e2cf90`: passed.
- jackson-databind-6241: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a28c97beb8f2b750cbe5fe4f3ef74634770bbf7e28aae4d851e6599617797924.json` (1 fetch run and 1 offline run(s), 9706 test(s) executed). Lock entries: `revision:jackson-databind@a95ad4fc2e30708bfae411e4b313129852d47c51`, `revision:jackson-databind@b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-jackson-databind-624-4ba8e8bf`: recorded-elsewhere.
- jackson-core-1636: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6268a6e378388ad1da1d91f7012ebb508dfde4bb365927e9f847bb383fa56c78.json` (1 fetch run and 1 offline run(s), 32 test(s) executed). Lock entries: `revision:jackson-core@a599dc31b38fb1d7764661df2b36459244e96c64`, `revision:jackson-core@a983197a26f9279f64bbafcc6d26799ff5a008b3`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-jackson-core-1636-la-6617081a`: recorded-elsewhere.
- avro-3822: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a524a56760de3ee4832ad4ebcf90759204ea99f81b297b8d97ce7d028611f263.json` (1 fetch run and 1 offline run(s), 22 test(s) executed). Lock entries: `revision:avro@326950f40c1172f7564c757b0e51c39883721083`, `revision:avro@87212a6d47247a30dff247d16386d722c56d4390`, `tool:jdk-11.0.33-10`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-avro-3822-landed-tes-23d2ec2f`: recorded-elsewhere.
- lucene-16382: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9a3b6ff990028d6564073ec0d1494d568deb760f50dd652445d40859c0084e8c.json` (1 fetch run and 1 offline run(s), 25 test(s) executed). Lock entries: `revision:lucene@0c64c02c63d70b6addbf14bdf201dc49d85cf200`, `revision:lucene@263c3a4765f031c41eab7395473b7cf677eb4d67`, `tool:gradle-9.6.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-lucene-16382-landed-47989b9e`: recorded-elsewhere.
- logging-log4j2-4245: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9f0c53821bcf99e7e998a5d829b00a981afe890f5449f35f1e1b5f1d9e25ce34.json` (1 fetch run and 1 offline run(s), 30 test(s) executed). Lock entries: `revision:logging-log4j2@668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c`, `revision:logging-log4j2@abcb38f9ccbe52542b660f939cef4066b6012c66`, `tool:jdk-1.8.0_512`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-logging-log4j2-4245-9b244b75`: recorded-elsewhere.
- jackson-core-1619: exact-sources at `builds`, by receipt `verification/readiness/receipts/cccf3b06a58ee860fe471b42cf00a1e0150e241c0d58316fc9bb202b14a9ed2c.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`, `revision:jackson-core@479765ba7abd52c283e81ed7a47aee0f09ba3032`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-jackson-core-1619-ex-c85a27ca`: recorded-elsewhere.
- kafka-24440: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6ecf0433036ad5213304513b4e23f5f9ba06a23e464d5f662deeb8a8193752cd.json` (1 fetch run and 1 offline run(s), 270 test(s) executed). Lock entries: `revision:kafka@8cdab7aace97151927a14ad99899979bf418cb02`, `revision:kafka@b96f096fb2a355c57f1cb978b357f2e1f917d48e`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-kafka-24440-landed-t-c94202e3`: recorded-elsewhere.

### What was withheld, and why

- jackson-core-1619: landed-tests at `tests-run`: withheld at the fetch stage (absent): tools.jackson:jackson-base:3.1.5-SNAPSHOT: file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: no such file; https://repo.maven.apache.org/maven2/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: HTTP 404; https://plugins.gradle.org/m2/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: HTTP 404; https://central.sonatype.com/repository/maven-snapshots/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: HTTP 404

### The judgment calls, and by whom

- J1. jackson-core-1619: jackson-core-1619 is built from its exact pinned sources (the task exact-sources), since its build cannot be configured: evidence about the module's own classes as javac compiles them, not about the project's build, its plugins or the artifact it publishes By python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone): its landed-tests task was withheld at the fetch stage: tools.jackson:jackson-base:3.1.5-SNAPSHOT is gone from every repository the request names, and the pin's sources, resources and version template need no parent to compile (the first step of the ladder, before any release)

### What a domain agent may and may not rely on

**May rely on:**

- spring-framework-37593 landed-tests: ready at `tests-run` by receipt `f535b8b55aa0`: the task ran through with no network on the base and the bundle the receipt names, and 94 test(s) executed.
- spring-framework-37593 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- spring-framework-37593 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- spring-framework-37593 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- spring-framework-37593 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- spring-framework-37718 landed-tests: ready at `tests-run` by receipt `c7b41a8b5fc9`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- spring-framework-37718 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- spring-framework-37718 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- spring-framework-37718 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- spring-framework-37718 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- junit-framework-5852 landed-tests: ready at `tests-run` by receipt `4a00810ea1ec`: the task ran through with no network on the base and the bundle the receipt names, and 104 test(s) executed.
- junit-framework-5852 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- junit-framework-5852 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- junit-framework-5852 landed-tests: it starts from the build profile of junit-team/junit-framework (no-retries-no-test-selection, isolated-projects-off); each side's record says which of its settings applied to that tree.
- jackson-databind-6241 landed-tests: ready at `tests-run` by receipt `a28c97beb8f2`: the task ran through with no network on the base and the bundle the receipt names, and 9706 test(s) executed.
- jackson-databind-6241 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- jackson-databind-6241 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- jackson-databind-6241 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- jackson-databind-6241 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- jackson-databind-6241 landed-tests: it starts from the build profile of fasterxml/jackson-databind (package-version-template); each side's record says which of its settings applied to that tree.
- jackson-core-1636 landed-tests: ready at `tests-run` by receipt `6268a6e37838`: the task ran through with no network on the base and the bundle the receipt names, and 32 test(s) executed.
- jackson-core-1636 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- jackson-core-1636 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- jackson-core-1636 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- avro-3822 landed-tests: ready at `tests-run` by receipt `a524a56760de`: the task ran through with no network on the base and the bundle the receipt names, and 22 test(s) executed.
- avro-3822 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- avro-3822 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- lucene-16382 landed-tests: ready at `tests-run` by receipt `9a3b6ff99002`: the task ran through with no network on the base and the bundle the receipt names, and 25 test(s) executed.
- lucene-16382 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- lucene-16382 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- lucene-16382 landed-tests: it starts from the build profile of apache/lucene (gradle-properties-generated, gradle-tmp-in-tree); each side's record says which of its settings applied to that tree.
- logging-log4j2-4245 landed-tests: ready at `tests-run` by receipt `9f0c53821bcf`: the task ran through with no network on the base and the bundle the receipt names, and 30 test(s) executed.
- logging-log4j2-4245 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- logging-log4j2-4245 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- logging-log4j2-4245 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- logging-log4j2-4245 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- logging-log4j2-4245 landed-tests: it starts from the build profile of apache/logging-log4j2 (skip-changelog-validation, java9-modules); each side's record says which of its settings applied to that tree.
- jackson-core-1619 exact-sources: ready at `builds` by receipt `cccf3b06a58e`: the task ran through with no network on the base and the bundle the receipt names.
- jackson-core-1619 exact-sources: the job's build of the fix is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- jackson-core-1619 exact-sources: the job's build of the parent is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- kafka-24440 landed-tests: ready at `tests-run` by receipt `6ecf0433036a`: the task ran through with no network on the base and the bundle the receipt names, and 270 test(s) executed.
- kafka-24440 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- kafka-24440 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- kafka-24440 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- kafka-24440 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- kafka-24440 landed-tests: it starts from the build profile of apache/kafka (one-test-jvm-two-scalac-threads); each side's record says which of its settings applied to that tree.
- revision `87212a6d47247a30dff247d16386d722c56d4390` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a983197a26f9279f64bbafcc6d26799ff5a008b3` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a599dc31b38fb1d7764661df2b36459244e96c64` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `479765ba7abd52c283e81ed7a47aee0f09ba3032` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a95ad4fc2e30708bfae411e4b313129852d47c51` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b96f096fb2a355c57f1cb978b357f2e1f917d48e` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `8cdab7aace97151927a14ad99899979bf418cb02` of kafka: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `abcb38f9ccbe52542b660f939cef4066b6012c66` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0c64c02c63d70b6addbf14bdf201dc49d85cf200` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `263c3a4765f031c41eab7395473b7cf677eb4d67` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `02ae0d4790499ae81c66020f1fbaa1a5855234c4` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ef3426f033060917e38d519c43dc47f30c036774` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

- junit-framework-5852 landed-tests: the job's build of the fix is not the build its resolution proved: junit-jupiter-params-6.2.0-SNAPSHOT.jar: its entries differ (223 against 223 entries, digests 9347825406c0 and 1fdb900c92fc).
- junit-framework-5852 landed-tests: the job's build of the parent is not the build its resolution proved: junit-jupiter-params-6.2.0-SNAPSHOT.jar: its entries differ (222 against 222 entries, digests 7c3644948dc9 and 1946103ec5f1).
- jackson-core-1636 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent's copies of the landed test classes ran no test. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- avro-3822 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- jackson-core-1619 landed-tests: no readiness at `tests-run` (withheld at the fetch stage, absent).
- jackson-core-1619 exact-sources: its fix is an exact-sources build: the project's own build did not run: its parent POM is not read, and no plugin of it ran (no shading or relocation, no annotation processing, no generated source but the version template).
- jackson-core-1619 exact-sources: its fix is an exact-sources build: the archive is this step's own packing of the compiled classes and the module's resources, not the artifact the project publishes.
- jackson-core-1619 exact-sources: its parent is an exact-sources build: the project's own build did not run: its parent POM is not read, and no plugin of it ran (no shading or relocation, no annotation processing, no generated source but the version template).
- jackson-core-1619 exact-sources: its parent is an exact-sources build: the archive is this step's own packing of the compiled classes and the module's resources, not the artifact the project publishes.
- revision `326950f40c1172f7564c757b0e51c39883721083` of avro is pinned by its id alone: its signature is missing.
- revision `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca` of jackson-core is pinned by its id alone: its signature is missing.
- revision `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44` of jackson-databind is pinned by its id alone: its signature is missing.
- revision `4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f` of junit-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `85911F425EC61B51`).
- revision `4b0880ef1b639c24cee7e27663d6a62af73df031` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- jackson-core-1619: jackson-core-1619 is built from its exact pinned sources (the task exact-sources), since its build cannot be configured: evidence about the module's own classes as javac compiles them, not about the project's build, its plugins or the artifact it publishes (python3 jobs/setup.py fallback (the built-in ladder for a SNAPSHOT parent that has gone): its landed-tests task was withheld at the fetch stage: tools.jackson:jackson-base:3.1.5-SNAPSHOT is gone from every repository the request names, and the pin's sources, resources and version template need no parent to compile (the first step of the ladder, before any release))
