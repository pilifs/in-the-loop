# Setup of the Java project-depth brief

The setup phase of [`java-pr-project-depth-brief.md`](java-pr-project-depth-brief.md), done through the
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) skill. One request covers the whole batch:
[`verification/setups/java-pr-project-depth/request.json`](../../verification/setups/java-pr-project-depth/request.json),
written by `make_request.py` beside it, which copies every revision from the brief's case paragraphs by command
(both of the brief's forms: `Compare parent … with landed …` and `Landed comparison [P → F]`).

The brief names no existing setup request and no comparison record, and none of its 50 pull requests is a case of
an earlier setup request here, so there is no receipt to reuse: every case is set up afresh.

## What was asked

- **50 cases** over 8 repositories: Commons IO (6), Lucene (10), Avro (5), parquet-java (6), Jackson Databind (6),
  Jackson Core (5), Spring Framework (7), Log4j 2 (5). Each case is labelled `REPO-N` (a label of this setup, not
  an example id) and pins both sides the brief compares: the parent and the landed commit. The submitted head and
  target tip are not pinned: no claim compares them.
- **Where from.** 82 of the 100 revisions are not in this machine's mirrors (all of them shallow), so the pin job
  fetches them from each project's own GitHub repository. Dependencies are to resolve through the door: the S
  batch's full mirror on this machine first, then Maven Central and the Gradle plugin portal.
- **Two stages**, as in the fast-follow setup: the pin first, so that the build files the tasks depend on (each
  Gradle wrapper's version, each Maven build's modules and toolchain) can be read from the mirrors; then one
  `landed-tests` task a case at `tests-run`.

## What was decided

The judgment calls are numbered in the record below; in short:
- **One task a buildable case**, `landed-tests` at `tests-run`, run by
  [`case_task.sh`](../../verification/setups/java-pr-project-depth/case_task.sh), adapted from the fast-follow
  setup's (47 of 47 ready there): each pin fetched by its id from the mirror into a repository of the step's own;
  the landed test classes at the fix and the parent's own copies at the parent (an abstract one through its
  concrete subclasses: Lucene's `BaseKnnVectorQueryTestCase`); the jars of the changed modules with the hash of
  every class compiled from a changed file, and each Maven module's runtime class path. The fix's tests on the
  parent's code run in the consuming job and record a verdict.
- **Builds.** Maven 3.10.0 on JDK 21 for Commons IO, Jackson (2.x and 3.x), Avro (with toolchains 11, 17 and 21,
  which its root POM demands) and Log4j 2 (2.x line), with checks and reports skipped. Gradle at each pin's own
  wrapper version (9.6.1 to 9.9.2, pinned and laid in the view) on JDK 25 for Lucene (whose `minJava` is 25) and
  Spring; Lucene's `gradle.properties` is written by its own generator, as its `gradlew` does.
- **SNAPSHOT inputs.** Jackson's SNAPSHOT parents come from Sonatype's Central snapshots, which the POMs declare
  (not on the machine's list: warned, and already proposed for the user); Spring's from repo.spring.io.
- **parquet-java** cannot be built from what this machine may use: every module depends on
  `parquet-format-structures`, whose build runs a `thrift` 0.25.0 executable this machine does not hold, and the
  pins' 1.19.0-SNAPSHOT siblings are not published. Its six cases fall back to released inputs on both sides
  (1.19.0, 1.18.3, 1.18.2, 1.18.1 by git blob id of the changed files), with no task.

## Progress

- Stage 1: the pin job fetched the 100 revisions into the mirrors (job
  `20261201-100000-java-pr-project-dept-pin-af55a312`, passed) and the lock composed with no problems. Signatures:
  79 verified against the batch's keys, 9 missing, 11 not checked (a key not among the batch's), none failed,
  over 99 distinct revisions (parquet #3886's fix is #3950's parent).
- Stage 2: the request gained the 44 tasks, the JDKs, Maven, the seven Gradle distributions and the parquet
  fallback, and is pinned again (batch `java-pr-project-depth-pin`: the pin job and 12 released-input jobs). The
  pin job passed and the lock composed again with no problems (125 entries). Of the parquet sides, only the
  parents of #3867, #3870 and #3915 match a release (1.18.1 and 1.18.2); no landed side matches one, and the
  sources of 1.19.0 and 1.18.3 are not on Maven Central (J11).
- Stage 3: the 44 `landed-tests` tasks submitted as batch `java-pr-project-depth`.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/java-pr-project-depth/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- commons-io-874: landed-tests at `tests-run` (fix `a49c6036ee0eff901238c117712d860ede36df60`, parent `1902a0836dd358e95aab9c043c58b42572e65153`), https://github.com/apache/commons-io/pull/874
- lucene-16382: landed-tests at `tests-run` (fix `0c64c02c63d70b6addbf14bdf201dc49d85cf200`, parent `263c3a4765f031c41eab7395473b7cf677eb4d67`), https://github.com/apache/lucene/pull/16382
- avro-3813: landed-tests at `tests-run` (fix `912ab25169ab829d5c523fd231b5abb286c4dbe1`, parent `4bec628b057d2c55447e8e228ceb20158b1c91a4`), https://github.com/apache/avro/pull/3813
- parquet-java-3870: released inputs (fix `eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e`, parent `567c0ec92533ef34f87b8bd9005f10e3c9fdc83d`)
- parquet-java-3870-parent-release: released inputs (fix `eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e`, parent `567c0ec92533ef34f87b8bd9005f10e3c9fdc83d`)
- jackson-databind-6048: landed-tests at `tests-run` (fix `f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625`, parent `93a315d523ce8e065595984bad86e9547658245a`), https://github.com/FasterXML/jackson-databind/pull/6048
- spring-framework-37394: landed-tests at `tests-run` (fix `891f9f94dbd6dd4edcc8c6a86fd5907f0262b206`, parent `055766eb50bb8aef0f92f8a274840134047ffb58`), https://github.com/spring-projects/spring-framework/pull/37394
- jackson-core-1674: landed-tests at `tests-run` (fix `b3dcdf6352b5955b46f9df743d76182a9cf1b407`, parent `1c360ab05ec5bd851961419e7b69cd87a47ec660`), https://github.com/FasterXML/jackson-core/pull/1674
- logging-log4j2-4474: landed-tests at `tests-run` (fix `140ff0af9c1b56268bf42af2e48503fe1a6ae99a`, parent `a2ff4fa45e29be1df3fd25b8bb4bd866825fec4c`), https://github.com/apache/logging-log4j2/pull/4474
- commons-io-905: landed-tests at `tests-run` (fix `c2114db0c6abc7a6454787653291d3576317a265`, parent `b35bb9a9a4079fde3eafd9f87965c759e9de6bc8`), https://github.com/apache/commons-io/pull/905
- lucene-17045: landed-tests at `tests-run` (fix `b5a4546a59645cf1d4280f84d58d4845e668c458`, parent `1a59f96fc6de143c32ac0a8c610f3d470f62d407`), https://github.com/apache/lucene/pull/17045
- parquet-java-3886: released inputs (fix `0902b0105b62fdc43d80abe3d3a059b0e8369010`, parent `89e01ee32ade7add1a7202e84772b3a831a9904b`)
- parquet-java-3886-parent-release: released inputs (fix `0902b0105b62fdc43d80abe3d3a059b0e8369010`, parent `89e01ee32ade7add1a7202e84772b3a831a9904b`)
- jackson-databind-6197: landed-tests at `tests-run` (fix `fb784dfaebd3db62cdff8623313e36afd74a7ad4`, parent `226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf`), https://github.com/FasterXML/jackson-databind/pull/6197
- spring-framework-37401: landed-tests at `tests-run` (fix `e47c6c4ddc9f88c901a93497dd225b21d20e8d80`, parent `9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5`), https://github.com/spring-projects/spring-framework/pull/37401
- jackson-core-1636: landed-tests at `tests-run` (fix `a983197a26f9279f64bbafcc6d26799ff5a008b3`, parent `a599dc31b38fb1d7764661df2b36459244e96c64`), https://github.com/FasterXML/jackson-core/pull/1636
- logging-log4j2-4245: landed-tests at `tests-run` (fix `abcb38f9ccbe52542b660f939cef4066b6012c66`, parent `668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c`), https://github.com/apache/logging-log4j2/pull/4245
- avro-3908: landed-tests at `tests-run` (fix `cb1ebc20506c30eb652b565847bf77dd97b75893`, parent `a7e0078d22191f48f752950f3647cb3e5b292ce1`), https://github.com/apache/avro/pull/3908
- lucene-16582: landed-tests at `tests-run` (fix `a4d32c044e06430dd9ad452cc41ff4f6550073ef`, parent `bc9adc96cc58d1e20761d961a2ab865eaede3962`), https://github.com/apache/lucene/pull/16582
- commons-io-887: landed-tests at `tests-run` (fix `a3fa2e73455b38b678fbba4ffe8a1702e3438a14`, parent `e92868f9f146e15a42133ad7c84b17e69a5dc758`), https://github.com/apache/commons-io/pull/887
- parquet-java-3915: released inputs (fix `7b7840097ea5d26332d4290a07479d2c23c1ce54`, parent `e6079db9ab9cded591550b9d5953043b41872061`)
- parquet-java-3915-parent-release: released inputs (fix `7b7840097ea5d26332d4290a07479d2c23c1ce54`, parent `e6079db9ab9cded591550b9d5953043b41872061`)
- jackson-databind-6462: landed-tests at `tests-run` (fix `1019408ac599fe3a283791a64fad6f2f5cb58b3c`, parent `03bfcb7481207dc53e6d09be6389bad77576f0e4`), https://github.com/FasterXML/jackson-databind/pull/6462
- spring-framework-37599: landed-tests at `tests-run` (fix `a5e9021c0c1b0814f6e56f36a79d7169895cc29c`, parent `b34ac80089f828a65a86a8453eb95d2e206fee5e`), https://github.com/spring-projects/spring-framework/pull/37599
- lucene-16593: landed-tests at `tests-run` (fix `25c489a9babe1e08b76dd2a10b6d3609b0d34f39`, parent `8e3801b7655a01b4b47653e0e9c264a0f67cfeca`), https://github.com/apache/lucene/pull/16593
- logging-log4j2-4420: landed-tests at `tests-run` (fix `0abfa7ded449895129656ad80b946b3bb2869606`, parent `5077b39cefdd83aaddff50d01a4d737ccb318e07`), https://github.com/apache/logging-log4j2/pull/4420
- avro-3822: landed-tests at `tests-run` (fix `326950f40c1172f7564c757b0e51c39883721083`, parent `87212a6d47247a30dff247d16386d722c56d4390`), https://github.com/apache/avro/pull/3822
- jackson-core-1695: landed-tests at `tests-run` (fix `05ad83b681e60f5724c1a72094065d28a2069f74`, parent `bed91e176ec56a132c08bf55e8377954fdd79670`), https://github.com/FasterXML/jackson-core/pull/1695
- commons-io-868: landed-tests at `tests-run` (fix `774079888218e1c4e433699a9391a6abaa74bb2d`, parent `274cd956de35dc664a2caca200c2d73b2b37efdc`), https://github.com/apache/commons-io/pull/868
- jackson-databind-6235: landed-tests at `tests-run` (fix `3bd91d4aa031b4e610156aee9d116fea0a3b3023`, parent `c59ce26302bb9cfdc8084ffee1e1318ad1db3d99`), https://github.com/FasterXML/jackson-databind/pull/6235
- lucene-17001: landed-tests at `tests-run` (fix `a20960887bdb3fd760e04e7d60da5ce18251ae9a`, parent `cebd99d6c9455d186023f1b6824028b69a355a51`), https://github.com/apache/lucene/pull/17001
- parquet-java-3950: released inputs (fix `14475eb186aff42b9f2154d86e74587c82d2f0f3`, parent `0902b0105b62fdc43d80abe3d3a059b0e8369010`)
- parquet-java-3950-parent-release: released inputs (fix `14475eb186aff42b9f2154d86e74587c82d2f0f3`, parent `0902b0105b62fdc43d80abe3d3a059b0e8369010`)
- spring-framework-37081: landed-tests at `tests-run` (fix `badddeb0dcda388b661886134f5ceb56c89e7e6b`, parent `50f923ace4f49ad31dac77016fad83d3d60e6351`), https://github.com/spring-projects/spring-framework/pull/37081
- logging-log4j2-4469: landed-tests at `tests-run` (fix `ea28f5a78b22c342fa11087adec1d34f356f7f8d`, parent `df88b41665bdd92287dbf203eb40fb5139992fb2`), https://github.com/apache/logging-log4j2/pull/4469
- avro-3726: landed-tests at `tests-run` (fix `bb72c294b1c9a6290b6b190edef75fb51340bc2e`, parent `e1386c1b12d3b8abbe4a8f46e42ef3d88f2ced0c`), https://github.com/apache/avro/pull/3726
- jackson-databind-6453: landed-tests at `tests-run` (fix `e47547ce754ca3f2bb2d588e72f93ead778038e6`, parent `688115ba39635c3d57e59500b3c76b2d01c6b653`), https://github.com/FasterXML/jackson-databind/pull/6453
- lucene-16530: landed-tests at `tests-run` (fix `7fbd268187fbac24853291acb098f03e65233ba1`, parent `e40b4b188e1fdea79c32c4f3d27b6eb01cbc4d60`), https://github.com/apache/lucene/pull/16530
- jackson-core-1619: landed-tests at `tests-run` (fix `479765ba7abd52c283e81ed7a47aee0f09ba3032`, parent `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`), https://github.com/FasterXML/jackson-core/pull/1619
- commons-io-877: landed-tests at `tests-run` (fix `065ae5a56fc30d92caeae2d938f7cd34cc598a99`, parent `ef5024aea7b37c8ee5044d6e74b0cf3b623c5d89`), https://github.com/apache/commons-io/pull/877
- parquet-java-3867: released inputs (fix `1193f42ac4391705f142e4879f80c04c08f786c8`, parent `a415da956ff6c2ff072338dd1c683c95dc20d040`)
- parquet-java-3867-parent-release: released inputs (fix `1193f42ac4391705f142e4879f80c04c08f786c8`, parent `a415da956ff6c2ff072338dd1c683c95dc20d040`)
- spring-framework-37319: landed-tests at `tests-run` (fix `46da05492d831a8b8353e0f311de85d8987ce34b`, parent `cc8f1d348de70df2acd0c5a3c769742d81f30ee4`), https://github.com/spring-projects/spring-framework/pull/37319
- lucene-16139: landed-tests at `tests-run` (fix `81b810d73f33367e466c8d2810ee19d6fb736d53`, parent `372b1db88a5614ba3f0a927ab05e858e5087782e`), https://github.com/apache/lucene/pull/16139
- jackson-databind-6241: landed-tests at `tests-run` (fix `a95ad4fc2e30708bfae411e4b313129852d47c51`, parent `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44`), https://github.com/FasterXML/jackson-databind/pull/6241
- avro-3765: landed-tests at `tests-run` (fix `4502c1ba1c453702fd26966a5e5c10441e0d1384`, parent `e1894b397b1d86c398165a8d31e1a58114498e28`), https://github.com/apache/avro/pull/3765
- commons-io-875: landed-tests at `tests-run` (fix `b86c46b9df7f86032f8e01344e4a4e4038c2f366`, parent `f9d4c7567f91ac43d50b86116f74ded39efe1165`), https://github.com/apache/commons-io/pull/875
- lucene-16271: landed-tests at `tests-run` (fix `4b982fffe24f06aed4228645e705afdb1a7b2c80`, parent `8f47440d629058ae1ed85a033eeee702f2e83475`), https://github.com/apache/lucene/pull/16271
- spring-framework-37445: landed-tests at `tests-run` (fix `ab937eebd11aca7d9561b643e81900d233bd49ca`, parent `b29f36d1da6b6d52874396547593b35aa34526f0`), https://github.com/spring-projects/spring-framework/pull/37445
- jackson-core-1821: landed-tests at `tests-run` (fix `895a149e0da49568e367ac221ed3f078ddc0acbf`, parent `9b1561f7d1eae3c85cce0f39d1b2903e0d510323`), https://github.com/FasterXML/jackson-core/pull/1821
- logging-log4j2-4419: landed-tests at `tests-run` (fix `37374d9facd9460a7c3eb0954fa9dbee3942572b`, parent `3b80d405578ac732cbc28aca3cc21491acc07fe7`), https://github.com/apache/logging-log4j2/pull/4419
- lucene-17067: landed-tests at `tests-run` (fix `85db434b000b1a938f475e8eda353d532796688f`, parent `b1099362566b3c68bc7acb0d71f70ca75811566a`), https://github.com/apache/lucene/pull/17067
- spring-framework-37192: landed-tests at `tests-run` (fix `2028eb3694babca20cbcb95a966b50b3e6fe71ca`, parent `ee19b96ee9a6ba9264194268e28ebaf9705ff59d`), https://github.com/spring-projects/spring-framework/pull/37192
- parquet-java-3805: released inputs (fix `b8cd05b7a83200b9412ca87bf94463a47e57b6bb`, parent `f045e39bcf7c5f36ee63b20c367b4b101f8734d4`)
- parquet-java-3805-parent-release: released inputs (fix `b8cd05b7a83200b9412ca87bf94463a47e57b6bb`, parent `f045e39bcf7c5f36ee63b20c367b4b101f8734d4`)
- lucene-16989: landed-tests at `tests-run` (fix `fa859ba65f605856c39991bbb37016cf37110448`, parent `fb76d84770a876284d8b722764e18620a1f01d6d`), https://github.com/apache/lucene/pull/16989
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/java-pr-project-depth/request.json`, asked by the setup agent of llm-dlc/loops/java-pr-project-depth-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/java-pr-project-depth/input-lock.json` (pinned, 125 entries).

### What is ready, at which level, by which receipt

- parquet-java-3867-parent-release: released input `org.apache.parquet:parquet-column:1.18.2` (1 of 1 changed files matched by blob id; lock entry `released:parquet-java-3867-parent-release:org.apache.parquet:parquet-column:1.18.2`).
- parquet-java-3867-parent-release: released input `org.apache.parquet:parquet-column:1.18.1` (1 of 1 changed files matched by blob id; lock entry `released:parquet-java-3867-parent-release:org.apache.parquet:parquet-column:1.18.1`).
- parquet-java-3870-parent-release: released input `org.apache.parquet:parquet-common:1.18.2` (2 of 2 changed files matched by blob id; lock entry `released:parquet-java-3870-parent-release:org.apache.parquet:parquet-common:1.18.2`).
- parquet-java-3870-parent-release: released input `org.apache.parquet:parquet-common:1.18.1` (2 of 2 changed files matched by blob id; lock entry `released:parquet-java-3870-parent-release:org.apache.parquet:parquet-common:1.18.1`).
- parquet-java-3915-parent-release: released input `org.apache.parquet:parquet-column:1.18.2` (1 of 1 changed files matched by blob id; lock entry `released:parquet-java-3915-parent-release:org.apache.parquet:parquet-column:1.18.2`).
- parquet-java-3915-parent-release: released input `org.apache.parquet:parquet-column:1.18.1` (1 of 1 changed files matched by blob id; lock entry `released:parquet-java-3915-parent-release:org.apache.parquet:parquet-column:1.18.1`).

### What was withheld, and why

- commons-io-874: landed-tests at `tests-run`: waiting: readiness 1e196a4429f7 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16382: landed-tests at `tests-run`: waiting: readiness 7553f89aa1c9 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- avro-3813: landed-tests at `tests-run`: waiting: readiness 11a2013e9a34 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-databind-6048: landed-tests at `tests-run`: waiting: readiness 8ea4418a6362 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37394: landed-tests at `tests-run`: waiting: readiness 38596700d735 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-core-1674: landed-tests at `tests-run`: waiting: readiness 35246afe00a4 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- logging-log4j2-4474: landed-tests at `tests-run`: waiting: readiness a69db36fc36a has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- commons-io-905: landed-tests at `tests-run`: waiting: readiness a7d33fd980e3 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-17045: landed-tests at `tests-run`: waiting: readiness c63434dee14d has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-databind-6197: landed-tests at `tests-run`: waiting: readiness 3a72b199de45 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37401: landed-tests at `tests-run`: waiting: readiness 0e9852a8cdfb has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-core-1636: landed-tests at `tests-run`: waiting: readiness 28c2aab2ffa5 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- logging-log4j2-4245: landed-tests at `tests-run`: waiting: readiness 073b0471db17 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- avro-3908: landed-tests at `tests-run`: waiting: readiness e41704c3a9d1 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16582: landed-tests at `tests-run`: waiting: readiness f27e891720b4 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- commons-io-887: landed-tests at `tests-run`: waiting: readiness 0f1589080b37 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-databind-6462: landed-tests at `tests-run`: waiting: readiness 658d081a31e9 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37599: landed-tests at `tests-run`: waiting: readiness 45e1f74ed3b3 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16593: landed-tests at `tests-run`: waiting: readiness 145ae530d467 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- logging-log4j2-4420: landed-tests at `tests-run`: waiting: readiness bc7d40b585fa has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- avro-3822: landed-tests at `tests-run`: waiting: readiness 52d81845e8ef has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-core-1695: landed-tests at `tests-run`: waiting: readiness 7eb2de810b59 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- commons-io-868: landed-tests at `tests-run`: waiting: readiness a321d664470f has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-databind-6235: landed-tests at `tests-run`: waiting: readiness 123138f2be2e has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-17001: landed-tests at `tests-run`: waiting: readiness 997eee26b1e0 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37081: landed-tests at `tests-run`: waiting: readiness 6a01c1a5c304 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- logging-log4j2-4469: landed-tests at `tests-run`: waiting: readiness d761490b8373 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- avro-3726: landed-tests at `tests-run`: waiting: readiness 9581b2d9e711 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-databind-6453: landed-tests at `tests-run`: waiting: readiness 5b5a3b7ad2ac has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16530: landed-tests at `tests-run`: waiting: readiness a13cdeea7fde has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-core-1619: landed-tests at `tests-run`: waiting: readiness b4f90595d171 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- commons-io-877: landed-tests at `tests-run`: waiting: readiness 44601a14e2fd has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37319: landed-tests at `tests-run`: waiting: readiness bbdf9ce172a8 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16139: landed-tests at `tests-run`: waiting: readiness 4db9e0f84fa8 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-databind-6241: landed-tests at `tests-run`: waiting: readiness ba184d42c65c has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- avro-3765: landed-tests at `tests-run`: waiting: readiness e5b83a4af650 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- commons-io-875: landed-tests at `tests-run`: waiting: readiness 2421dd0e18b8 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16271: landed-tests at `tests-run`: waiting: readiness ef85860ff533 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37445: landed-tests at `tests-run`: waiting: readiness 5ddf4c3b225e has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- jackson-core-1821: landed-tests at `tests-run`: waiting: readiness c75dbdb967d1 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- logging-log4j2-4419: landed-tests at `tests-run`: waiting: readiness ee41ebea6777 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-17067: landed-tests at `tests-run`: waiting: readiness 22739364850f has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- spring-framework-37192: landed-tests at `tests-run`: waiting: readiness 0b9e6b696599 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- lucene-16989: landed-tests at `tests-run`: waiting: readiness 4b0a215c673a has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- parquet-java-3805: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-hadoop:1.19.0 0 of 3 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-hadoop/1.19.0/parquet-hadoop-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-hadoop:1.18.3 0 of 3 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-hadoop/1.18.3/parquet-hadoop-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-hadoop:1.18.2 0 of 3 (no-match); org.apache.parquet:parquet-hadoop:1.18.1 0 of 3 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3805-parent-release: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-hadoop:1.19.0 0 of 3 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-hadoop/1.19.0/parquet-hadoop-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-hadoop:1.18.3 0 of 3 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-hadoop/1.18.3/parquet-hadoop-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-hadoop:1.18.2 2 of 3 (partial); org.apache.parquet:parquet-hadoop:1.18.1 1 of 3 (partial). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3867: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-column:1.19.0 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.19.0/parquet-column-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.3 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.18.3/parquet-column-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.2 0 of 1 (no-match); org.apache.parquet:parquet-column:1.18.1 0 of 1 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3870: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-common:1.19.0 0 of 2 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-common/1.19.0/parquet-common-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-common:1.18.3 0 of 2 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-common/1.18.3/parquet-common-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-common:1.18.2 0 of 2 (no-match); org.apache.parquet:parquet-common:1.18.1 0 of 2 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3886: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-column:1.19.0 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.19.0/parquet-column-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.3 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.18.3/parquet-column-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.2 0 of 1 (no-match); org.apache.parquet:parquet-column:1.18.1 0 of 1 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3886-parent-release: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-column:1.19.0 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.19.0/parquet-column-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.3 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.18.3/parquet-column-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.2 0 of 1 (no-match); org.apache.parquet:parquet-column:1.18.1 0 of 1 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3915: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-column:1.19.0 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.19.0/parquet-column-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.3 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.18.3/parquet-column-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.2 0 of 1 (no-match); org.apache.parquet:parquet-column:1.18.1 0 of 1 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3950: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-column:1.19.0, org.apache.parquet:parquet-hadoop:1.19.0 0 of 6 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.19.0/parquet-column-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.3, org.apache.parquet:parquet-hadoop:1.18.3 0 of 6 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.18.3/parquet-column-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.2, org.apache.parquet:parquet-hadoop:1.18.2 0 of 6 (no-match); org.apache.parquet:parquet-column:1.18.1, org.apache.parquet:parquet-hadoop:1.18.1 0 of 6 (no-match). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input
- parquet-java-3950-parent-release: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: org.apache.parquet:parquet-column:1.19.0, org.apache.parquet:parquet-hadoop:1.19.0 0 of 6 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.19.0/parquet-column-1.19.0-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.3, org.apache.parquet:parquet-hadoop:1.18.3 0 of 6 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/org/apache/parquet/parquet-column/1.18.3/parquet-column-1.18.3-sources.jar: HTTP 404); org.apache.parquet:parquet-column:1.18.2, org.apache.parquet:parquet-hadoop:1.18.2 2 of 6 (partial); org.apache.parquet:parquet-column:1.18.1, org.apache.parquet:parquet-hadoop:1.18.1 2 of 6 (partial). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input

### The judgment calls, and by whom

- J1. Pin both sides each case compares, the parent and the landed commit, and not the submitted head or the reported target tip By the setup agent (Claude Opus 5.5): Every claim of the brief is a before-and-after comparison of the landed history; the brief records the submitted head and target tip separately and compares no claim on them
- J2. Fetch the 82 revisions not in this machine's (shallow) mirrors from each project's own GitHub repository in the pin job By the setup agent (Claude Opus 5.5): The mirrors are the only local source and lacked them; apache, FasterXML and spring-projects on GitHub are on the machine's allowed list, and the pin job holds every revision to its id
- J3. Set the batch up in two stages: the pins first, then the tasks, Gradle distributions and released candidates read from the pinned trees By the setup agent (Claude Opus 5.5): The build each task needs (each Gradle wrapper's version, Lucene's minJava, Avro's toolchains, parquet's thrift requirement) could only be read once the pins were in the mirrors
- J4. One task a buildable case, landed-tests at tests-run: the jars and the landed test classes at the fix, the parent's own copies at the parent, and the fix's tests on the parent's code (transplant) in the consuming job as evidence, not as a gate By the setup agent (Claude Opus 5.5): The brief compares public behaviour at the two pins and names each landed regression; this is the task shape with which the fast-follow setup brought 47 of 47 tasks to tests-run, and it gives the domain agent each pin's jars, class path and the landed test seen to run on both sides
- J5. Maven builds (Commons IO, Jackson Core and Databind 2.x and 3.x, Avro, Log4j 2) run Maven 3.10.0 on JDK 21 with style, licence, API-baseline (bnd), signing and report plugins skipped; Avro's steps name JDK toolchains 11, 17 and 21 in a toolchains file of the step's own By the setup agent (Claude Opus 5.5): JDK 21 builds every one of these POMs' Java levels (Commons IO 8, Avro 11 with a JDK 21 build toolchain, Jackson and Log4j 2 17); Avro's root POM selects toolchains 11, 17 and 21 and fails fast without them; the skipped plugins check style and compatibility and produce nothing a claim reads
- J6. Gradle builds (Lucene, Spring Framework) run each pin's own wrapper version (9.6.1 to 9.9.2, pinned and laid in the view) on JDK 25 with toolchains 17, 21 and 25, an emptied Gradle home each run, and up to 16 resolution rounds By the setup agent (Claude Opus 5.5): Lucene's minJava is 25 at every pin and its build refuses a Gradle other than the wrapper's; Spring built so in the fast-follow setup, where two Spring cases needed more than 6 rounds and a kept Gradle home remembered misses
- J7. For Lucene, write gradle.properties from gradle/template.gradle.properties with Lucene's own generator before the build, as its gradlew does By the setup agent (Claude Opus 5.5): The step calls the pinned Gradle directly, not gradlew, and Lucene's gradlew generates that file on a first build; running the same generator the same way keeps the build as upstream runs it
- J8. Resolve Jackson's SNAPSHOT parents and siblings from Sonatype's Central snapshots, and Spring's from repo.spring.io, after the S-batch mirror and Maven Central By the setup agent (Claude Opus 5.5): Those are the repositories the projects' own builds declare for those modules; Sonatype's is not on the machine's list (it was proposed after the fast-follow setup and waits for the user), so its fetches are warned. A snapshot served now is not necessarily the one current at the commit
- J9. parquet-java-3870: Set the six parquet-java cases up from released inputs (each side against 1.19.0, 1.18.3, 1.18.2 and 1.18.1 by git blob id), with no task By the setup agent (Claude Opus 5.5): Every parquet module depends, through parquet-common, on parquet-format-structures, whose build runs a thrift 0.25.0 executable (checked by version) that this machine does not hold, and the pins' 1.19.0-SNAPSHOT siblings are not published; the user's standing decision of 2026-11-26 is to set such a case up from released inputs
- J10. lucene-17001: Give Lucene #17001's task 8G, 4 CPUs and 2 hours By the setup agent (Claude Opus 5.5): Its landed TestRandomChains lives in lucene/analysis.tests, which builds every analysis module
- J11. parquet-java: no landed (fix) side of the six cases is set up, and no nearest release stands in for one. The parent sides of #3867, #3870 and #3915 are released inputs (1.18.1 and 1.18.2 each hold every file their diffs change, by git blob id); the parent sides of #3805 (2 of 3 files), #3886 (0 of 1) and #3950 (2 of 6) match no release and are withheld too. By the setup agent of llm-dlc/loops/java-pr-project-depth-brief.md (Claude Opus 5.5): The released-input jobs found no candidate holding a fix side's changed files: 1.18.2 and 1.18.1 hold the parents' versions, and the sources of 1.19.0 and 1.18.3 are not on Maven Central (HTTP 404), so those candidates were unreadable. A release that does not hold the landed files cannot show the landed behaviour, and one that holds only some of a parent's files is not that parent, so using the nearest would be no released input. Building the pins stays out of reach (thrift 0.25.0, J9). Every parquet claim compares the two sides, so none has both sides prepared; a parent-side released input supports only an observation of the parent's behaviour, and it is a release, not a build of the revision.

### What a domain agent may and may not rely on

**May rely on:**

- revision `a49c6036ee0eff901238c117712d860ede36df60` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `c2114db0c6abc7a6454787653291d3576317a265` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a3fa2e73455b38b678fbba4ffe8a1702e3438a14` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `774079888218e1c4e433699a9391a6abaa74bb2d` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `065ae5a56fc30d92caeae2d938f7cd34cc598a99` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b86c46b9df7f86032f8e01344e4a4e4038c2f366` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0c64c02c63d70b6addbf14bdf201dc49d85cf200` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `263c3a4765f031c41eab7395473b7cf677eb4d67` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b5a4546a59645cf1d4280f84d58d4845e668c458` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1a59f96fc6de143c32ac0a8c610f3d470f62d407` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a4d32c044e06430dd9ad452cc41ff4f6550073ef` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `bc9adc96cc58d1e20761d961a2ab865eaede3962` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `25c489a9babe1e08b76dd2a10b6d3609b0d34f39` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `8e3801b7655a01b4b47653e0e9c264a0f67cfeca` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a20960887bdb3fd760e04e7d60da5ce18251ae9a` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cebd99d6c9455d186023f1b6824028b69a355a51` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7fbd268187fbac24853291acb098f03e65233ba1` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e40b4b188e1fdea79c32c4f3d27b6eb01cbc4d60` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `81b810d73f33367e466c8d2810ee19d6fb736d53` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `372b1db88a5614ba3f0a927ab05e858e5087782e` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `4b982fffe24f06aed4228645e705afdb1a7b2c80` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `8f47440d629058ae1ed85a033eeee702f2e83475` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `85db434b000b1a938f475e8eda353d532796688f` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b1099362566b3c68bc7acb0d71f70ca75811566a` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fa859ba65f605856c39991bbb37016cf37110448` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fb76d84770a876284d8b722764e18620a1f01d6d` of lucene: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `912ab25169ab829d5c523fd231b5abb286c4dbe1` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `4bec628b057d2c55447e8e228ceb20158b1c91a4` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cb1ebc20506c30eb652b565847bf77dd97b75893` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a7e0078d22191f48f752950f3647cb3e5b292ce1` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `87212a6d47247a30dff247d16386d722c56d4390` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e1386c1b12d3b8abbe4a8f46e42ef3d88f2ced0c` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `4502c1ba1c453702fd26966a5e5c10441e0d1384` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e1894b397b1d86c398165a8d31e1a58114498e28` of avro: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `567c0ec92533ef34f87b8bd9005f10e3c9fdc83d` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0902b0105b62fdc43d80abe3d3a059b0e8369010` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `89e01ee32ade7add1a7202e84772b3a831a9904b` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7b7840097ea5d26332d4290a07479d2c23c1ce54` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e6079db9ab9cded591550b9d5953043b41872061` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `14475eb186aff42b9f2154d86e74587c82d2f0f3` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1193f42ac4391705f142e4879f80c04c08f786c8` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a415da956ff6c2ff072338dd1c683c95dc20d040` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b8cd05b7a83200b9412ca87bf94463a47e57b6bb` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f045e39bcf7c5f36ee63b20c367b4b101f8734d4` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `93a315d523ce8e065595984bad86e9547658245a` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fb784dfaebd3db62cdff8623313e36afd74a7ad4` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1019408ac599fe3a283791a64fad6f2f5cb58b3c` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `03bfcb7481207dc53e6d09be6389bad77576f0e4` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `3bd91d4aa031b4e610156aee9d116fea0a3b3023` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e47547ce754ca3f2bb2d588e72f93ead778038e6` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `688115ba39635c3d57e59500b3c76b2d01c6b653` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a95ad4fc2e30708bfae411e4b313129852d47c51` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `891f9f94dbd6dd4edcc8c6a86fd5907f0262b206` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e47c6c4ddc9f88c901a93497dd225b21d20e8d80` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a5e9021c0c1b0814f6e56f36a79d7169895cc29c` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b34ac80089f828a65a86a8453eb95d2e206fee5e` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `badddeb0dcda388b661886134f5ceb56c89e7e6b` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `46da05492d831a8b8353e0f311de85d8987ce34b` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ab937eebd11aca7d9561b643e81900d233bd49ca` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b3dcdf6352b5955b46f9df743d76182a9cf1b407` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1c360ab05ec5bd851961419e7b69cd87a47ec660` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a983197a26f9279f64bbafcc6d26799ff5a008b3` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a599dc31b38fb1d7764661df2b36459244e96c64` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `05ad83b681e60f5724c1a72094065d28a2069f74` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `479765ba7abd52c283e81ed7a47aee0f09ba3032` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `895a149e0da49568e367ac221ed3f078ddc0acbf` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `140ff0af9c1b56268bf42af2e48503fe1a6ae99a` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a2ff4fa45e29be1df3fd25b8bb4bd866825fec4c` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `abcb38f9ccbe52542b660f939cef4066b6012c66` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0abfa7ded449895129656ad80b946b3bb2869606` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `5077b39cefdd83aaddff50d01a4d737ccb318e07` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ea28f5a78b22c342fa11087adec1d34f356f7f8d` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `df88b41665bdd92287dbf203eb40fb5139992fb2` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `37374d9facd9460a7c3eb0954fa9dbee3942572b` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `3b80d405578ac732cbc28aca3cc21491acc07fe7` of logging-log4j2: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- parquet-java-3867-parent-release: the release `org.apache.parquet:parquet-column:1.18.2` as a released input: 1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- parquet-java-3867-parent-release: the release `org.apache.parquet:parquet-column:1.18.1` as a released input: 1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- parquet-java-3870-parent-release: the release `org.apache.parquet:parquet-common:1.18.2` as a released input: 2 of 2 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- parquet-java-3870-parent-release: the release `org.apache.parquet:parquet-common:1.18.1` as a released input: 2 of 2 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- parquet-java-3915-parent-release: the release `org.apache.parquet:parquet-column:1.18.2` as a released input: 1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- parquet-java-3915-parent-release: the release `org.apache.parquet:parquet-column:1.18.1` as a released input: 1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- Pin both sides each case compares, the parent and the landed commit, and not the submitted head or the reported target tip (the setup agent (Claude Opus 5.5): Every claim of the brief is a before-and-after comparison of the landed history; the brief records the submitted head and target tip separately and compares no claim on them)
- Fetch the 82 revisions not in this machine's (shallow) mirrors from each project's own GitHub repository in the pin job (the setup agent (Claude Opus 5.5): The mirrors are the only local source and lacked them; apache, FasterXML and spring-projects on GitHub are on the machine's allowed list, and the pin job holds every revision to its id)
- Set the batch up in two stages: the pins first, then the tasks, Gradle distributions and released candidates read from the pinned trees (the setup agent (Claude Opus 5.5): The build each task needs (each Gradle wrapper's version, Lucene's minJava, Avro's toolchains, parquet's thrift requirement) could only be read once the pins were in the mirrors)
- One task a buildable case, landed-tests at tests-run: the jars and the landed test classes at the fix, the parent's own copies at the parent, and the fix's tests on the parent's code (transplant) in the consuming job as evidence, not as a gate (the setup agent (Claude Opus 5.5): The brief compares public behaviour at the two pins and names each landed regression; this is the task shape with which the fast-follow setup brought 47 of 47 tasks to tests-run, and it gives the domain agent each pin's jars, class path and the landed test seen to run on both sides)
- Maven builds (Commons IO, Jackson Core and Databind 2.x and 3.x, Avro, Log4j 2) run Maven 3.10.0 on JDK 21 with style, licence, API-baseline (bnd), signing and report plugins skipped; Avro's steps name JDK toolchains 11, 17 and 21 in a toolchains file of the step's own (the setup agent (Claude Opus 5.5): JDK 21 builds every one of these POMs' Java levels (Commons IO 8, Avro 11 with a JDK 21 build toolchain, Jackson and Log4j 2 17); Avro's root POM selects toolchains 11, 17 and 21 and fails fast without them; the skipped plugins check style and compatibility and produce nothing a claim reads)
- Gradle builds (Lucene, Spring Framework) run each pin's own wrapper version (9.6.1 to 9.9.2, pinned and laid in the view) on JDK 25 with toolchains 17, 21 and 25, an emptied Gradle home each run, and up to 16 resolution rounds (the setup agent (Claude Opus 5.5): Lucene's minJava is 25 at every pin and its build refuses a Gradle other than the wrapper's; Spring built so in the fast-follow setup, where two Spring cases needed more than 6 rounds and a kept Gradle home remembered misses)
- For Lucene, write gradle.properties from gradle/template.gradle.properties with Lucene's own generator before the build, as its gradlew does (the setup agent (Claude Opus 5.5): The step calls the pinned Gradle directly, not gradlew, and Lucene's gradlew generates that file on a first build; running the same generator the same way keeps the build as upstream runs it)
- lucene-17001: Give Lucene #17001's task 8G, 4 CPUs and 2 hours (the setup agent (Claude Opus 5.5): Its landed TestRandomChains lives in lucene/analysis.tests, which builds every analysis module)

**May not rely on:**

- commons-io-874 landed-tests: no readiness yet (waiting).
- lucene-16382 landed-tests: no readiness yet (waiting).
- avro-3813 landed-tests: no readiness yet (waiting).
- jackson-databind-6048 landed-tests: no readiness yet (waiting).
- spring-framework-37394 landed-tests: no readiness yet (waiting).
- jackson-core-1674 landed-tests: no readiness yet (waiting).
- logging-log4j2-4474 landed-tests: no readiness yet (waiting).
- commons-io-905 landed-tests: no readiness yet (waiting).
- lucene-17045 landed-tests: no readiness yet (waiting).
- jackson-databind-6197 landed-tests: no readiness yet (waiting).
- spring-framework-37401 landed-tests: no readiness yet (waiting).
- jackson-core-1636 landed-tests: no readiness yet (waiting).
- logging-log4j2-4245 landed-tests: no readiness yet (waiting).
- avro-3908 landed-tests: no readiness yet (waiting).
- lucene-16582 landed-tests: no readiness yet (waiting).
- commons-io-887 landed-tests: no readiness yet (waiting).
- jackson-databind-6462 landed-tests: no readiness yet (waiting).
- spring-framework-37599 landed-tests: no readiness yet (waiting).
- lucene-16593 landed-tests: no readiness yet (waiting).
- logging-log4j2-4420 landed-tests: no readiness yet (waiting).
- avro-3822 landed-tests: no readiness yet (waiting).
- jackson-core-1695 landed-tests: no readiness yet (waiting).
- commons-io-868 landed-tests: no readiness yet (waiting).
- jackson-databind-6235 landed-tests: no readiness yet (waiting).
- lucene-17001 landed-tests: no readiness yet (waiting).
- spring-framework-37081 landed-tests: no readiness yet (waiting).
- logging-log4j2-4469 landed-tests: no readiness yet (waiting).
- avro-3726 landed-tests: no readiness yet (waiting).
- jackson-databind-6453 landed-tests: no readiness yet (waiting).
- lucene-16530 landed-tests: no readiness yet (waiting).
- jackson-core-1619 landed-tests: no readiness yet (waiting).
- commons-io-877 landed-tests: no readiness yet (waiting).
- spring-framework-37319 landed-tests: no readiness yet (waiting).
- lucene-16139 landed-tests: no readiness yet (waiting).
- jackson-databind-6241 landed-tests: no readiness yet (waiting).
- avro-3765 landed-tests: no readiness yet (waiting).
- commons-io-875 landed-tests: no readiness yet (waiting).
- lucene-16271 landed-tests: no readiness yet (waiting).
- spring-framework-37445 landed-tests: no readiness yet (waiting).
- jackson-core-1821 landed-tests: no readiness yet (waiting).
- logging-log4j2-4419 landed-tests: no readiness yet (waiting).
- lucene-17067 landed-tests: no readiness yet (waiting).
- spring-framework-37192 landed-tests: no readiness yet (waiting).
- lucene-16989 landed-tests: no readiness yet (waiting).
- revision `1902a0836dd358e95aab9c043c58b42572e65153` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `b35bb9a9a4079fde3eafd9f87965c759e9de6bc8` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `e92868f9f146e15a42133ad7c84b17e69a5dc758` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `274cd956de35dc664a2caca200c2d73b2b37efdc` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `ef5024aea7b37c8ee5044d6e74b0cf3b623c5d89` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `f9d4c7567f91ac43d50b86116f74ded39efe1165` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `fa859ba65f605856c39991bbb37016cf37110448` of lucene: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.8.1-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `fb76d84770a876284d8b722764e18620a1f01d6d` of lucene: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.8.1-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `326950f40c1172f7564c757b0e51c39883721083` of avro is pinned by its id alone: its signature is missing.
- revision `bb72c294b1c9a6290b6b190edef75fb51340bc2e` of avro is pinned by its id alone: its signature is missing.
- revision `c59ce26302bb9cfdc8084ffee1e1318ad1db3d99` of jackson-databind is pinned by its id alone: its signature is missing.
- revision `b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44` of jackson-databind is pinned by its id alone: its signature is missing.
- revision `055766eb50bb8aef0f92f8a274840134047ffb58` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `badddeb0dcda388b661886134f5ceb56c89e7e6b` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `50f923ace4f49ad31dac77016fad83d3d60e6351` of spring-framework is pinned by its id alone: its signature is missing.
- revision `50f923ace4f49ad31dac77016fad83d3d60e6351` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `cc8f1d348de70df2acd0c5a3c769742d81f30ee4` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `b29f36d1da6b6d52874396547593b35aa34526f0` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `2028eb3694babca20cbcb95a966b50b3e6fe71ca` of spring-framework is pinned by its id alone: its signature is missing.
- revision `2028eb3694babca20cbcb95a966b50b3e6fe71ca` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `ee19b96ee9a6ba9264194268e28ebaf9705ff59d` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `ee19b96ee9a6ba9264194268e28ebaf9705ff59d` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `bed91e176ec56a132c08bf55e8377954fdd79670` of jackson-core is pinned by its id alone: its signature is missing.
- revision `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca` of jackson-core is pinned by its id alone: its signature is missing.
- revision `9b1561f7d1eae3c85cce0f39d1b2903e0d510323` of jackson-core is pinned by its id alone: its signature is missing.
- parquet-java-3867-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- parquet-java-3867-parent-release: the JAR(s) of `org.apache.parquet:parquet-column:1.18.2` are pinned by their digests alone: no signature of 1 of 1 was verified.
- parquet-java-3867-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- parquet-java-3867-parent-release: the JAR(s) of `org.apache.parquet:parquet-column:1.18.1` are pinned by their digests alone: no signature of 1 of 1 was verified.
- parquet-java-3870-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- parquet-java-3870-parent-release: the JAR(s) of `org.apache.parquet:parquet-common:1.18.2` are pinned by their digests alone: no signature of 1 of 1 was verified.
- parquet-java-3870-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- parquet-java-3870-parent-release: the JAR(s) of `org.apache.parquet:parquet-common:1.18.1` are pinned by their digests alone: no signature of 1 of 1 was verified.
- parquet-java-3915-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- parquet-java-3915-parent-release: the JAR(s) of `org.apache.parquet:parquet-column:1.18.2` are pinned by their digests alone: no signature of 1 of 1 was verified.
- parquet-java-3915-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- parquet-java-3915-parent-release: the JAR(s) of `org.apache.parquet:parquet-column:1.18.1` are pinned by their digests alone: no signature of 1 of 1 was verified.
- parquet-java-3805: no released input: no candidate release is the revision's changed files.
- parquet-java-3805-parent-release: no released input: no candidate release is the revision's changed files.
- parquet-java-3867: no released input: no candidate release is the revision's changed files.
- parquet-java-3870: no released input: no candidate release is the revision's changed files.
- parquet-java-3886: no released input: no candidate release is the revision's changed files.
- parquet-java-3886-parent-release: no released input: no candidate release is the revision's changed files.
- parquet-java-3915: no released input: no candidate release is the revision's changed files.
- parquet-java-3950: no released input: no candidate release is the revision's changed files.
- parquet-java-3950-parent-release: no released input: no candidate release is the revision's changed files.
- Resolve Jackson's SNAPSHOT parents and siblings from Sonatype's Central snapshots, and Spring's from repo.spring.io, after the S-batch mirror and Maven Central (the setup agent (Claude Opus 5.5): Those are the repositories the projects' own builds declare for those modules; Sonatype's is not on the machine's list (it was proposed after the fast-follow setup and waits for the user), so its fetches are warned. A snapshot served now is not necessarily the one current at the commit)
- parquet-java-3870: Set the six parquet-java cases up from released inputs (each side against 1.19.0, 1.18.3, 1.18.2 and 1.18.1 by git blob id), with no task (the setup agent (Claude Opus 5.5): Every parquet module depends, through parquet-common, on parquet-format-structures, whose build runs a thrift 0.25.0 executable (checked by version) that this machine does not hold, and the pins' 1.19.0-SNAPSHOT siblings are not published; the user's standing decision of 2026-11-26 is to set such a case up from released inputs)
- parquet-java: no landed (fix) side of the six cases is set up, and no nearest release stands in for one. The parent sides of #3867, #3870 and #3915 are released inputs (1.18.1 and 1.18.2 each hold every file their diffs change, by git blob id); the parent sides of #3805 (2 of 3 files), #3886 (0 of 1) and #3950 (2 of 6) match no release and are withheld too. (the setup agent of llm-dlc/loops/java-pr-project-depth-brief.md (Claude Opus 5.5): The released-input jobs found no candidate holding a fix side's changed files: 1.18.2 and 1.18.1 hold the parents' versions, and the sources of 1.19.0 and 1.18.3 are not on Maven Central (HTTP 404), so those candidates were unreadable. A release that does not hold the landed files cannot show the landed behaviour, and one that holds only some of a parent's files is not that parent, so using the nearest would be no released input. Building the pins stays out of reach (thrift 0.25.0, J9). Every parquet claim compares the two sides, so none has both sides prepared; a parent-side released input supports only an observation of the parent's behaviour, and it is a release, not a build of the revision.)
