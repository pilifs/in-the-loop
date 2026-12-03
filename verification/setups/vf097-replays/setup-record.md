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
- kafka-24440: landed-tests at `tests-run` (fix `b96f096fb2a355c57f1cb978b357f2e1f917d48e`, parent `8cdab7aace97151927a14ad99899979bf418cb02`), https://github.com/apache/kafka/pull/24440
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/vf097-replays/request.json`, asked by the domain agent of the run in-the-loop-vf097-runner-and-setup-lessons (the acceptance replays of its brief); the input lock is `verification/setups/vf097-replays/input-lock.json` (pinned, 40 entries).

### What is ready, at which level, by which receipt

- spring-framework-37718: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c7b41a8b5fc91bbecca0c4b5d45006d3ce63032b55b53397a30ef2b23636c073.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-framework@797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1`, `revision:spring-framework@ef3426f033060917e38d519c43dc47f30c036774`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-spring-framework-377-457b452d`: running.
- jackson-databind-6241: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a28c97beb8f2b750cbe5fe4f3ef74634770bbf7e28aae4d851e6599617797924.json` (1 fetch run and 1 offline run(s), 9706 test(s) executed). Lock entries: `revision:jackson-databind@a95ad4fc2e30708bfae411e4b313129852d47c51`, `revision:jackson-databind@b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-jackson-databind-624-4ba8e8bf`: recorded-elsewhere.
- jackson-core-1636: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6268a6e378388ad1da1d91f7012ebb508dfde4bb365927e9f847bb383fa56c78.json` (1 fetch run and 1 offline run(s), 32 test(s) executed). Lock entries: `revision:jackson-core@a599dc31b38fb1d7764661df2b36459244e96c64`, `revision:jackson-core@a983197a26f9279f64bbafcc6d26799ff5a008b3`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-jackson-core-1636-la-6617081a`: recorded-elsewhere.
- avro-3822: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a524a56760de3ee4832ad4ebcf90759204ea99f81b297b8d97ce7d028611f263.json` (1 fetch run and 1 offline run(s), 22 test(s) executed). Lock entries: `revision:avro@326950f40c1172f7564c757b0e51c39883721083`, `revision:avro@87212a6d47247a30dff247d16386d722c56d4390`, `tool:jdk-11.0.33-10`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-avro-3822-landed-tes-23d2ec2f`: recorded-elsewhere.
- lucene-16382: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9a3b6ff990028d6564073ec0d1494d568deb760f50dd652445d40859c0084e8c.json` (1 fetch run and 1 offline run(s), 25 test(s) executed). Lock entries: `revision:lucene@0c64c02c63d70b6addbf14bdf201dc49d85cf200`, `revision:lucene@263c3a4765f031c41eab7395473b7cf677eb4d67`, `tool:gradle-9.6.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-lucene-16382-landed-47989b9e`: running.
- logging-log4j2-4245: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9f0c53821bcf99e7e998a5d829b00a981afe890f5449f35f1e1b5f1d9e25ce34.json` (1 fetch run and 1 offline run(s), 30 test(s) executed). Lock entries: `revision:logging-log4j2@668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c`, `revision:logging-log4j2@abcb38f9ccbe52542b660f939cef4066b6012c66`, `tool:jdk-1.8.0_512`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-logging-log4j2-4245-9b244b75`: running.
- kafka-24440: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6ecf0433036ad5213304513b4e23f5f9ba06a23e464d5f662deeb8a8193752cd.json` (1 fetch run and 1 offline run(s), 270 test(s) executed). Lock entries: `revision:kafka@8cdab7aace97151927a14ad99899979bf418cb02`, `revision:kafka@b96f096fb2a355c57f1cb978b357f2e1f917d48e`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-000000-vf097-replays-kafka-24440-landed-t-c94202e3`: running.

### What was withheld, and why

- spring-framework-37593: landed-tests at `tests-run`: waiting: resolution job 20261203-073133-resolve-f535b8b55aa0-spring-framework-37 for readiness f535b8b55aa0 has not finished
- junit-framework-5852: landed-tests at `tests-run`: waiting: resolution job 20261203-073133-resolve-4a00810ea1ec-junit-framework-585 for readiness 4a00810ea1ec has not finished
- jackson-core-1619: landed-tests at `tests-run`: withheld at the fetch stage (absent): tools.jackson:jackson-base:3.1.5-SNAPSHOT: file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: no such file; https://repo.maven.apache.org/maven2/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: HTTP 404; https://plugins.gradle.org/m2/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: HTTP 404; https://central.sonatype.com/repository/maven-snapshots/tools/jackson/jackson-base/3.1.5-SNAPSHOT/jackson-base-3.1.5-SNAPSHOT.pom: HTTP 404

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- spring-framework-37718 landed-tests: ready at `tests-run` by receipt `c7b41a8b5fc9`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- jackson-databind-6241 landed-tests: ready at `tests-run` by receipt `a28c97beb8f2`: the task ran through with no network on the base and the bundle the receipt names, and 9706 test(s) executed.
- jackson-databind-6241 landed-tests: it starts from the build profile of fasterxml/jackson-databind (package-version-template); which of its settings apply to a tree is decided by the step.
- jackson-core-1636 landed-tests: ready at `tests-run` by receipt `6268a6e37838`: the task ran through with no network on the base and the bundle the receipt names, and 32 test(s) executed.
- jackson-core-1636 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); which of its settings apply to a tree is decided by the step.
- avro-3822 landed-tests: ready at `tests-run` by receipt `a524a56760de`: the task ran through with no network on the base and the bundle the receipt names, and 22 test(s) executed.
- lucene-16382 landed-tests: ready at `tests-run` by receipt `9a3b6ff99002`: the task ran through with no network on the base and the bundle the receipt names, and 25 test(s) executed.
- lucene-16382 landed-tests: it starts from the build profile of apache/lucene (gradle-properties-generated, gradle-tmp-in-tree); which of its settings apply to a tree is decided by the step.
- logging-log4j2-4245 landed-tests: ready at `tests-run` by receipt `9f0c53821bcf`: the task ran through with no network on the base and the bundle the receipt names, and 30 test(s) executed.
- logging-log4j2-4245 landed-tests: it starts from the build profile of apache/logging-log4j2 (skip-changelog-validation, java9-modules); which of its settings apply to a tree is decided by the step.
- kafka-24440 landed-tests: ready at `tests-run` by receipt `6ecf0433036a`: the task ran through with no network on the base and the bundle the receipt names, and 270 test(s) executed.
- kafka-24440 landed-tests: it starts from the build profile of apache/kafka (one-test-jvm-two-scalac-threads); which of its settings apply to a tree is decided by the step.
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

- spring-framework-37593 landed-tests: no readiness yet (waiting).
- junit-framework-5852 landed-tests: no readiness yet (waiting).
- jackson-core-1619 landed-tests: no readiness at `tests-run` (withheld at the fetch stage, absent).
- revision `326950f40c1172f7564c757b0e51c39883721083` of avro is pinned by its id alone: its signature is missing.
- revision `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca` of jackson-core is pinned by its id alone: its signature is missing.
- revision `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44` of jackson-databind is pinned by its id alone: its signature is missing.
- revision `4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f` of junit-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `85911F425EC61B51`).
- revision `4b0880ef1b639c24cee7e27663d6a62af73df031` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
