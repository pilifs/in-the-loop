# Setup of the Java fast-follow brief

The setup phase of [`java-pr-fast-follow-brief.md`](java-pr-fast-follow-brief.md), done through the
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) skill. One request covers the whole batch:
[`verification/setups/java-pr-fast-follow/request.json`](../../verification/setups/java-pr-fast-follow/request.json),
written by `make_request.py` beside it, which copies every revision from the brief's headings by command.

## What was asked

- **50 cases** over 14 repositories (Commons IO, Codec, Collections and Lang; Gson; Spring Framework; jsoup;
  Jackson Core and Databind; Vavr; AssertJ; Caffeine; Logback; JUnit). Each case is labelled `REPO-N` (a label of
  this setup, not an example id) and pins both sides the brief compares: the first parent and the landed commit.
  The submitted head and target tip are not pinned (J1).
- **Where from.** Only 7 of the 100 revisions were in this machine's mirrors, so the pin job fetches the rest
  from each project's own GitHub repository (J2). Dependencies resolve through the door: the S batch's full mirror
  on this machine first, then Maven Central and the Gradle plugin portal.
- **Toolchain.** The Temurin JDKs 8, 11, 17, 21 and 25 and Maven 3.10.0 this machine holds; each Gradle
  distribution a revision's wrapper names is added in the second stage.
- **Two stages** (J3): the pin first, so that the build files the tasks depend on can be read from the mirrors;
  then one `landed-tests` task a case at `tests-run`: the landed test classes at the fix and the parent's own
  copies at the parent, with the jars of each pin.

## What was decided

The judgment calls are numbered in the record below; in short:
- **One task a case**, `landed-tests` at `tests-run`, run by
  [`case_task.sh`](../../verification/setups/java-pr-fast-follow/case_task.sh): a shared clone of the mirror at
  each pin, the landed test classes at the fix and the parent's own copies at the parent (an abstract one through
  its concrete subclasses), the jars of the changed modules with the hash of every class compiled from a changed
  file, and for Maven builds each module's runtime class path. The fix's tests on the parent's code run in the
  consuming job and record a verdict.
- **Builds.** Maven 3.10.0 on JDK 21 (JDK 25 for AssertJ), with checks and reports skipped. Gradle at each pin's
  own wrapper version (9.7.0-rc-1 to 9.9.2, pinned and laid in the view) on JDK 25 with toolchains 17 to 25.
- **SNAPSHOT inputs.** Jackson's SNAPSHOT parents and Databind's jackson-core come from Sonatype's Central
  snapshots, which the poms declare (warned and proposed: not on the machine's list); Spring's from
  repo.spring.io. Both serve the snapshot current when resolved, not necessarily the one at the commit.
- **Caffeine** asks for a JDK 26, which this machine does not hold. Its JCache case (#2028) falls back to released
  inputs on both sides; the two simulator cases (#1982, #1990) get no task, since no release publishes the
  simulator. A JDK 26 placed on the machine would let them be set up from source.

## Progress

- Stage 1: the pin job fetched the 100 revisions into the mirrors (job `20261201-043000-java-pr-fast-follow-pin-899bd9fc`, passed).
  The gson and jackson-databind mirrors are shallow from an earlier fetch; both commits of each pair are held.
- Stage 2: the request gained the tasks, the six Gradle distributions, JDK 24 and the Caffeine fallback, and is
  pinned again (batch `java-pr-fast-follow-pin`: the pin job and two released-input jobs).
- The input lock is composed with no problems: 98 distinct revisions over 14 mirrors, the JDKs, Maven and the six
  Gradle distributions by digest. Caffeine #2028's parent matches jcache 3.3.1 and 3.3.0; its fix has no release
  (3.3.2 and 3.3.3 are not on Maven Central), so the case is withheld as a comparison (J13).
- Stage 3: the 47 task jobs and their readiness operations are submitted (batch `java-pr-fast-follow`).

## Setup record

Written by `jobs/setup.py record` from `verification/setups/java-pr-fast-follow/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- commons-io-932: landed-tests at `tests-run` (fix `8b35938f980905e35a0f5274d0afaf5f2d5e2bd9`, parent `841736875c179084964a688753c3857003e709a1`), https://github.com/apache/commons-io/pull/932
- gson-3035: landed-tests at `tests-run` (fix `fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab`, parent `c22b2dcf2a287da45d1d341dc3144cbdfa26fafc`), https://github.com/google/gson/pull/3035
- spring-framework-37593: landed-tests at `tests-run` (fix `02ae0d4790499ae81c66020f1fbaa1a5855234c4`, parent `4b0880ef1b639c24cee7e27663d6a62af73df031`), https://github.com/spring-projects/spring-framework/pull/37593
- jsoup-2596: landed-tests at `tests-run` (fix `cd22c55b4628e5bc4d02d46973df7cc57cd2493d`, parent `444c5a5d9ebf958aa5e834841455bf74384b9297`), https://github.com/jhy/jsoup/pull/2596
- commons-collections-696: landed-tests at `tests-run` (fix `95283b08ea1ec83b09b4bb8ae0c8004da5476b8d`, parent `970c4da2ad02562d82a6047088e1828e13413ca0`), https://github.com/apache/commons-collections/pull/696
- gson-3130: landed-tests at `tests-run` (fix `c616243d1d78c0466b53be39f893094ebb7c6918`, parent `6c06cbc679fc088fbc36117c9e45244b6b1fe9c4`), https://github.com/google/gson/pull/3130
- jackson-core-1818: landed-tests at `tests-run` (fix `dfd3a5f6f09810759836313530d3fcf2d36e0789`, parent `fe1625a9d56849b459501488c484343e767ac2ab`), https://github.com/FasterXML/jackson-core/pull/1818
- vavr-3387: landed-tests at `tests-run` (fix `e57be79979c946de8bb66eace3b0d6e416ee36b8`, parent `8a8e055575e649bb53b7978a0ac565e3fccee20b`), https://github.com/vavr-io/vavr/pull/3387
- commons-collections-692: landed-tests at `tests-run` (fix `eca074f6e218df3a1da6da24e302f6d50914870b`, parent `e776a1cc9ac10a968c34fac26417fe95435c3ed0`), https://github.com/apache/commons-collections/pull/692
- commons-lang-1733: landed-tests at `tests-run` (fix `aafee70bfdfc7617ed509b54e3971441a3a5f57d`, parent `c3e09d34864d434ad671944d693d67ee07206cfc`), https://github.com/apache/commons-lang/pull/1733
- spring-framework-37718: landed-tests at `tests-run` (fix `797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1`, parent `ef3426f033060917e38d519c43dc47f30c036774`), https://github.com/spring-projects/spring-framework/pull/37718
- jackson-databind-6479: landed-tests at `tests-run` (fix `66ade176743438d3b8247348465aa31eb95e24f7`, parent `b2ab08ea9d8021c2bee036951bbaae2b44402f59`), https://github.com/FasterXML/jackson-databind/pull/6479
- assertj-4280: landed-tests at `tests-run` (fix `c7c7e93047ce934f3daf575f53a4ecb47d02946d`, parent `74383c3c521fca354d3f2913d9e47b6b717f7a94`), https://github.com/assertj/assertj/pull/4280
- commons-codec-448: landed-tests at `tests-run` (fix `38087c0fc5233120a60c23de5318a4fb12ba648a`, parent `98eead1dcb3c469210f04832cfd309be46f680be`), https://github.com/apache/commons-codec/pull/448
- jsoup-2610: landed-tests at `tests-run` (fix `da752cdcf8df5e960c8d51335263424147efdddd`, parent `922ee0113abc7c450819b07c3330b865d7961b84`), https://github.com/jhy/jsoup/pull/2610
- jackson-core-1846: landed-tests at `tests-run` (fix `7083c4c1f292bd285a083f493739ee3f4e42a006`, parent `2c6141a9916040d9013e0490d0d7859b63c11f76`), https://github.com/FasterXML/jackson-core/pull/1846
- vavr-3358: landed-tests at `tests-run` (fix `b4a639f209547a80834125a67274649392fcdb32`, parent `5c05d6b53a805d3c52c2832c78475b22b00b8cba`), https://github.com/vavr-io/vavr/pull/3358
- logback-1072: landed-tests at `tests-run` (fix `564e55695d01fe9aea9c14f28997f53e79f2c610`, parent `1c6f0bd528882cfb75e760116f3c5f5f0e277ae3`), https://github.com/qos-ch/logback/pull/1072
- commons-lang-1749: landed-tests at `tests-run` (fix `98dc24990bf93234cf63ed5c5dd43a4f07847baa`, parent `1a7ffb62400e6d7a666943de7f0c81d218ea7d0c`), https://github.com/apache/commons-lang/pull/1749
- junit-framework-6046: landed-tests at `tests-run` (fix `17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94`, parent `2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08`), https://github.com/junit-team/junit-framework/pull/6046
- logback-1077: landed-tests at `tests-run` (fix `a82d3fa6e3a928a81bf01e0639c45feb362a203a`, parent `c74b5f592959c2df6740b3a3cf1c951f561d02b3`), https://github.com/qos-ch/logback/pull/1077
- junit-framework-5852: landed-tests at `tests-run` (fix `9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441`, parent `4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f`), https://github.com/junit-team/junit-framework/pull/5852
- jackson-databind-6427: landed-tests at `tests-run` (fix `d26cb644d4d9f914106462f77952e7d3e0af041c`, parent `7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb`), https://github.com/FasterXML/jackson-databind/pull/6427
- assertj-4423: landed-tests at `tests-run` (fix `ef7ca9655ec8200a072cc4bc2f81a1e1944927f3`, parent `01230a16a2812f8596974c09b4fee9a128c556c0`), https://github.com/assertj/assertj/pull/4423
- jsoup-2567: landed-tests at `tests-run` (fix `25abf40684f598f93b1fdbb7ca80a99bf8107c94`, parent `3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94`), https://github.com/jhy/jsoup/pull/2567
- commons-lang-1729: landed-tests at `tests-run` (fix `7e29cde71c6c1673c2dd1d7f88f58416582d7158`, parent `ae9c787a68a7a97aead7d2d7e02e78aed56922c9`), https://github.com/apache/commons-lang/pull/1729
- spring-framework-37586: landed-tests at `tests-run` (fix `a13ae0678b35b4d676f47ce3b05c0acae8b38163`, parent `e52815a5cbb01bc9f3a585f1425644091f38d820`), https://github.com/spring-projects/spring-framework/pull/37586
- junit-framework-6180: landed-tests at `tests-run` (fix `df9857ddc678e459e9220c19779ed1ac3c76013b`, parent `07663f0ccae40bfed632b42470c7a8456d62df30`), https://github.com/junit-team/junit-framework/pull/6180
- jackson-core-1838: landed-tests at `tests-run` (fix `2d37cb842e1dd2d02c76b8ed2f2266874891d1fb`, parent `d5111cba1d2869cd1add583da3ddee1c83617d0c`), https://github.com/FasterXML/jackson-core/pull/1838
- gson-3144: landed-tests at `tests-run` (fix `6c06cbc679fc088fbc36117c9e45244b6b1fe9c4`, parent `b8bc58254c4bc1c3ef93372c547ccc42b948dd56`), https://github.com/google/gson/pull/3144
- commons-collections-702: landed-tests at `tests-run` (fix `751a9868cb995423355ffe2d76c90109df20a7bf`, parent `4db4327796f9679b9e57f6788d1d7bb2e8459360`), https://github.com/apache/commons-collections/pull/702
- vavr-3353: landed-tests at `tests-run` (fix `6d4ac13c448599ebfe36512a4cae7c00c6f861fe`, parent `607177756008736c272fc42bd371c0761eb3ab07`), https://github.com/vavr-io/vavr/pull/3353
- logback-1051: landed-tests at `tests-run` (fix `ddc7459d0022d4c07b2800490f6e607258d1f567`, parent `42d75d76bebc4789edcd06869e8ad6f5b74c8da4`), https://github.com/qos-ch/logback/pull/1051
- jsoup-2630: landed-tests at `tests-run` (fix `37aea49902972cec9a53dc2c65023729f1c3715b`, parent `093e2f58492c531667e551e8793513a41b22443e`), https://github.com/jhy/jsoup/pull/2630
- jackson-databind-6454: landed-tests at `tests-run` (fix `b63b8749041d31159c24d46018559bdcc23dc3a9`, parent `e47547ce754ca3f2bb2d588e72f93ead778038e6`), https://github.com/FasterXML/jackson-databind/pull/6454
- commons-lang-1758: landed-tests at `tests-run` (fix `4c83821cf01bfd13314ffb6a026b9c2e96fd2b63`, parent `e0394dccff43d878051c7cbcbf3255b47858a439`), https://github.com/apache/commons-lang/pull/1758
- caffeine-2028: released inputs (fix `b9e876532a618690936c933f593911d0e3a9ce63`, parent `6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5`)
- caffeine-2028-parent-release: released inputs (fix `b9e876532a618690936c933f593911d0e3a9ce63`, parent `6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5`)
- spring-framework-37776: landed-tests at `tests-run` (fix `ee247528d86f68ec5bbd1c3321275e212e82731d`, parent `fe4f1859749febef72762b4b86e1ffff5d2d989c`), https://github.com/spring-projects/spring-framework/pull/37776
- jackson-core-1839: landed-tests at `tests-run` (fix `2c6141a9916040d9013e0490d0d7859b63c11f76`, parent `3665a997cb889329f6c263013b24344ce4f8f902`), https://github.com/FasterXML/jackson-core/pull/1839
- junit-framework-6111: landed-tests at `tests-run` (fix `eb84c3c12895b8346f6a9f2faa0f703720e199d7`, parent `6c686ef812a7830217bbd8b75e9213aa78880352`), https://github.com/junit-team/junit-framework/pull/6111
- vavr-3355: landed-tests at `tests-run` (fix `37a9398bec81f288ae789b65d974a851d25c3704`, parent `d8c77137bf2aea80fe918ef2861584725e84bf5d`), https://github.com/vavr-io/vavr/pull/3355
- commons-collections-704: landed-tests at `tests-run` (fix `6171ecbb1dc89f3e2d3bae659b6364995fbc6027`, parent `b219ccbe7b95250abd3ba3143edf340b7fad1943`), https://github.com/apache/commons-collections/pull/704
- gson-3112: landed-tests at `tests-run` (fix `698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f`, parent `115bcc7e1136f50eb89c9f7ae579e340fd27d117`), https://github.com/google/gson/pull/3112
- logback-1052: landed-tests at `tests-run` (fix `92a42fede1379244af6a6cf4a5c5a2924dba0537`, parent `f4491a53f05db4298d4e53751597837933305daa`), https://github.com/qos-ch/logback/pull/1052
- spring-framework-37585: landed-tests at `tests-run` (fix `62c0f6f59e6be8cd4f20046cceceb5b31f56f63c`, parent `393e5c4b14baa4f56692299178d1fc9b6a7088fc`), https://github.com/spring-projects/spring-framework/pull/37585
- jsoup-2616: landed-tests at `tests-run` (fix `fcdb20f8f059b86a3ce1fc39bd93c8eed5e8893e`, parent `1eb02ea3948ea7bc2aaac4019f615736f266828f`), https://github.com/jhy/jsoup/pull/2616
- junit-framework-6281: landed-tests at `tests-run` (fix `7d2f611ee153f8cf031ef03093c393c26520ad6d`, parent `d5bb51782c9c66addfdecb22b9cd7cdd1609f57b`), https://github.com/junit-team/junit-framework/pull/6281
- commons-lang-1718: landed-tests at `tests-run` (fix `3e50a7f9cf103357d781483d41ec9c9386e69e9d`, parent `034fea0a8d8b87cd3bacdf52334186d3ec74aa97`), https://github.com/apache/commons-lang/pull/1718
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/java-pr-fast-follow/request.json`, asked by the setup agent of llm-dlc/loops/java-pr-fast-follow-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/java-pr-fast-follow/input-lock.json` (pinned, 127 entries).

### What is ready, at which level, by which receipt

- caffeine-2028-parent-release: released input `com.github.ben-manes.caffeine:jcache:3.3.1` (1 of 1 changed files matched by blob id; lock entry `released:caffeine-2028-parent-release:com.github.ben-manes.caffeine:jcache:3.3.1`).
- caffeine-2028-parent-release: released input `com.github.ben-manes.caffeine:jcache:3.3.0` (1 of 1 changed files matched by blob id; lock entry `released:caffeine-2028-parent-release:com.github.ben-manes.caffeine:jcache:3.3.0`).

### What was withheld, and why

- commons-io-932: landed-tests at `tests-run`: not resolved yet
- gson-3035: landed-tests at `tests-run`: not resolved yet
- spring-framework-37593: landed-tests at `tests-run`: not resolved yet
- jsoup-2596: landed-tests at `tests-run`: not resolved yet
- commons-collections-696: landed-tests at `tests-run`: not resolved yet
- gson-3130: landed-tests at `tests-run`: not resolved yet
- jackson-core-1818: landed-tests at `tests-run`: not resolved yet
- vavr-3387: landed-tests at `tests-run`: not resolved yet
- commons-collections-692: landed-tests at `tests-run`: not resolved yet
- commons-lang-1733: landed-tests at `tests-run`: not resolved yet
- spring-framework-37718: landed-tests at `tests-run`: not resolved yet
- jackson-databind-6479: landed-tests at `tests-run`: not resolved yet
- assertj-4280: landed-tests at `tests-run`: not resolved yet
- commons-codec-448: landed-tests at `tests-run`: not resolved yet
- jsoup-2610: landed-tests at `tests-run`: not resolved yet
- jackson-core-1846: landed-tests at `tests-run`: not resolved yet
- vavr-3358: landed-tests at `tests-run`: not resolved yet
- logback-1072: landed-tests at `tests-run`: not resolved yet
- commons-lang-1749: landed-tests at `tests-run`: not resolved yet
- junit-framework-6046: landed-tests at `tests-run`: not resolved yet
- logback-1077: landed-tests at `tests-run`: not resolved yet
- junit-framework-5852: landed-tests at `tests-run`: not resolved yet
- jackson-databind-6427: landed-tests at `tests-run`: not resolved yet
- assertj-4423: landed-tests at `tests-run`: not resolved yet
- jsoup-2567: landed-tests at `tests-run`: not resolved yet
- commons-lang-1729: landed-tests at `tests-run`: not resolved yet
- spring-framework-37586: landed-tests at `tests-run`: not resolved yet
- junit-framework-6180: landed-tests at `tests-run`: not resolved yet
- jackson-core-1838: landed-tests at `tests-run`: not resolved yet
- gson-3144: landed-tests at `tests-run`: not resolved yet
- commons-collections-702: landed-tests at `tests-run`: not resolved yet
- vavr-3353: landed-tests at `tests-run`: not resolved yet
- logback-1051: landed-tests at `tests-run`: not resolved yet
- jsoup-2630: landed-tests at `tests-run`: not resolved yet
- jackson-databind-6454: landed-tests at `tests-run`: not resolved yet
- commons-lang-1758: landed-tests at `tests-run`: not resolved yet
- spring-framework-37776: landed-tests at `tests-run`: not resolved yet
- jackson-core-1839: landed-tests at `tests-run`: not resolved yet
- junit-framework-6111: landed-tests at `tests-run`: not resolved yet
- vavr-3355: landed-tests at `tests-run`: not resolved yet
- commons-collections-704: landed-tests at `tests-run`: not resolved yet
- gson-3112: landed-tests at `tests-run`: not resolved yet
- logback-1052: landed-tests at `tests-run`: not resolved yet
- spring-framework-37585: landed-tests at `tests-run`: not resolved yet
- jsoup-2616: landed-tests at `tests-run`: not resolved yet
- junit-framework-6281: landed-tests at `tests-run`: not resolved yet
- commons-lang-1718: landed-tests at `tests-run`: not resolved yet
- caffeine-2028: released inputs: withheld at the match stage (no-match): no candidate release holds every changed main source file of the revision byte for byte, with a JAR to pin: com.github.ben-manes.caffeine:jcache:3.3.2 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/com/github/ben-manes/caffeine/jcache/3.3.2/jcache-3.3.2-sources.jar: HTTP 404); com.github.ben-manes.caffeine:jcache:3.3.3 0 of 1 (unreadable: its sources artifact could not be had: absent: https://repo.maven.apache.org/maven2/com/github/ben-manes/caffeine/jcache/3.3.3/jcache-3.3.3-sources.jar: HTTP 404). Whether the nearest one is used all the same, with the pin's own changed files compiled against it, is a judgment call to record: it is then evidence about those files on that release's other classes, not a released input

### The judgment calls, and by whom

- J1. Both sides of every pair are pinned (parent and fix, as the brief compares them); the submitted head and the target tip the brief also names are not pinned By the setup agent (Claude Opus 5.5): Every claim of the brief compares the first parent with the landed commit; the head and tip are context the brief records, and pinning them would fetch fork commits no claim reads
- J2. The pins are fetched from each project's own GitHub repository into this machine's mirror: jhy/jsoup, vavr-io/vavr, assertj/assertj, ben-manes/caffeine and qos-ch/logback are not on the machine's list of sources, so their fetches are warned and proposed By the setup agent (Claude Opus 5.5): The 14 mirrors here predate these pull requests (only 7 of 100 revisions are held); each project's own repository is the one source of its commits, and the commit ids are what the lock holds them to
- J3. Setup runs in two stages: the pin job first fetches the 100 revisions, then the tasks and the Gradle distributions each revision's wrapper names are added from the trees the mirrors then hold, and pinned again By the setup agent (Claude Opus 5.5): The build files a task depends on (the Gradle wrapper of 13 Gradle cases, the Java level and the SNAPSHOT parents of the Jackson poms) can only be read once the revisions are in the mirrors, and a session does not fetch them itself
- J4. Maven builds run on Maven 3.10.0 on JDK 21 (Commons IO, Codec, Collections, Lang; Gson; jsoup; Jackson Core and Databind; Vavr; Logback) and on JDK 25 for AssertJ, in place of the Maven wrappers some revisions name (3.9.11 to 3.10.0) By the setup agent (Claude Opus 5.5): Every pom compiles at release 8 to 21 and builds on JDK 21; AssertJ's assertj-tests module asks for Java 25 at the 4.x pin (21 at the 3.x one), and JDK 25 still compiles release 8. Maven 3.10.0 is the version earlier setups built Commons IO with; the wrapper's Maven changes no compiled class
- J5. Maven builds skip the checks and reports that do not change a class: rat, checkstyle, spotbugs, pmd, japicmp, javadoc, jacoco, animal-sniffer, cyclonedx, spdx, enforcer, spotless, revapi, license, forbiddenapis, gpg, source jars, sortpom, impsort; and write each module's runtime class path (dependency:build-classpath) for the domain work By the setup agent (Claude Opus 5.5): The proof work reads the compiled classes and the landed tests; these plugins check style, licences or compatibility, or package something no claim reads, and several would need inputs or tools of their own. The class path saves each domain job from recomputing it
- J6. Gradle builds (Spring Framework spring-core and spring-aop; JUnit) run the pin's own wrapper version, unpacked from the distribution pinned in the view, on JDK 25 with toolchains 17, 21 and 25 (and 24 for JUnit, which names JDK17/21/24/25 from the environment), no daemon, no build or configuration cache, Kotlin in process; JUnit with no retries and no predictive test selection By the setup agent (Claude Opus 5.5): Both builds compile with a JDK 25 toolchain (Spring at release 17; JUnit's daemon criteria ask for 25), and this is the configuration the pr-proof-workflow setup ran JUnit with on earlier pins; caches would serve what nothing checks
- J7. Jackson builds resolve their SNAPSHOT parents (jackson-base 2.23.0, 3.1.9, 3.1.10, 3.4.0) and Databind's jackson-core SNAPSHOT through the door from Sonatype's Central snapshot repository, the one the projects' own poms declare; it is not on the machine's list of sources, so those fetches are warned and the source proposed By the setup agent (Claude Opus 5.5): No release holds a SNAPSHOT; the pins are 2 to 4 weeks old, so the repository still serves those versions. What it serves is the newest snapshot of each version on the day of resolution, which the receipts pin by checksum, and not necessarily the snapshot that existed at the commit: for jackson-core that is only a parent POM, for Databind it is also the jackson-core classes
- J8. Spring cases resolve from repo.spring.io's milestone and snapshot repositories after this machine's mirror and Maven Central By the setup agent (Claude Opus 5.5): Spring's own RepositoriesPlugin declares them and its platform names a Micrometer 1.18.1-SNAPSHOT BOM at three pins; the snapshot served is the one current when resolved, pinned by checksum
- J9. A landed test class that is abstract (Vavr's AbstractSeqTest, Commons Collections' AbstractBagTest, AssertJ's UriAssertBaseTest and UrisBaseTest) is run through its concrete subclasses in the same test tree, found by extends, transitively By the setup agent (Claude Opus 5.5): An abstract class runs no test by itself; its subclasses are where the landed assertions execute
- J10. The task runs the landed test classes at the fix and the parent's own copies at the parent; the fix's tests laid over the parent (the landed regression on the parent's code) run only in each task's consuming job, which records a verdict (fails, passes, does-not-build) and is not a gate By the setup agent (Claude Opus 5.5): A readiness run must pass to be ready; whether the fix's tests fail on the parent is evidence for the domain agent, and for a refactor or an optimisation (AssertJ #4423, Spring #37776) the landed tests may well pass there
- J11. caffeine-1982: Caffeine is not built from source here: its build asks for a JDK 26 (gradle-daemon-jvm.properties toolchainVersion=26, and its compiler toolchain is max(javaVersion, 26)) and this machine holds none (8, 11, 17, 21, 24, 25 and 27 only); the simulator cases caffeine-1982 and caffeine-1990 get no task, since no release publishes the simulator By the setup agent (Claude Opus 5.5): A JDK 26 could only be pinned by a digest from its publisher, which a session may not fetch, and the build offers no setting that avoids 26; changing the build files is not setup's to do. Placing a JDK 26 on this machine (the user's) would let a mid-proof setup.py add set them up from source
- J12. caffeine-2028: caffeine-2028 (JCache) is set up from released inputs, both sides: the fix's TypesafeConfigurator against JCache 3.3.2 and 3.3.3 from Maven Central, and the parent's (case caffeine-2028-parent-release) against 3.3.1 and 3.3.0 By the setup agent (Claude Opus 5.5): Its source build cannot be configured on this machine for want of a JDK 26 (the call before), and the standing decision of 2026-11-26 is to fall back to released inputs; the fix carries version 3.3.2-SNAPSHOT, so the first release after it is the candidate for the fix and the last before it for the parent. Whichever matches is evidence about the released classes, not a build of the revision
- J13. caffeine-2028: Caffeine #2028 is withheld as a comparison. The parent side keeps its released input (jcache 3.3.1 and 3.3.0 match the parent's TypesafeConfigurator by blob id, case caffeine-2028-parent-release). The fix side has none, and no snapshot or nearest release is used in its place. By setup agent (Claude Opus 5.5): The fix landed after the last jcache release: 3.3.2 and 3.3.3 return HTTP 404 on Maven Central (job 20261201-043000-java-pr-fast-follow-released-caffeine-20-faf22d08), and 3.3.1 and 3.3.0 hold the parent's file, not the fix's. A snapshot changes under its name and is not a release. The nearest release would be the parent's code, which cannot show any before/after claim. Building the fix from source needs a JDK 26 (J11), which this machine does not hold.

### What a domain agent may and may not rely on

**May rely on:**

- revision `8b35938f980905e35a0f5274d0afaf5f2d5e2bd9` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `c22b2dcf2a287da45d1d341dc3144cbdfa26fafc` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `c616243d1d78c0466b53be39f893094ebb7c6918` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `6c06cbc679fc088fbc36117c9e45244b6b1fe9c4` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b8bc58254c4bc1c3ef93372c547ccc42b948dd56` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `115bcc7e1136f50eb89c9f7ae579e340fd27d117` of gson: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `02ae0d4790499ae81c66020f1fbaa1a5855234c4` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ef3426f033060917e38d519c43dc47f30c036774` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ee247528d86f68ec5bbd1c3321275e212e82731d` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `62c0f6f59e6be8cd4f20046cceceb5b31f56f63c` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cd22c55b4628e5bc4d02d46973df7cc57cd2493d` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `444c5a5d9ebf958aa5e834841455bf74384b9297` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `da752cdcf8df5e960c8d51335263424147efdddd` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `25abf40684f598f93b1fdbb7ca80a99bf8107c94` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `37aea49902972cec9a53dc2c65023729f1c3715b` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `fcdb20f8f059b86a3ce1fc39bd93c8eed5e8893e` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1eb02ea3948ea7bc2aaac4019f615736f266828f` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `95283b08ea1ec83b09b4bb8ae0c8004da5476b8d` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `eca074f6e218df3a1da6da24e302f6d50914870b` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `751a9868cb995423355ffe2d76c90109df20a7bf` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `6171ecbb1dc89f3e2d3bae659b6364995fbc6027` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `dfd3a5f6f09810759836313530d3fcf2d36e0789` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7083c4c1f292bd285a083f493739ee3f4e42a006` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `2c6141a9916040d9013e0490d0d7859b63c11f76` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `2d37cb842e1dd2d02c76b8ed2f2266874891d1fb` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e57be79979c946de8bb66eace3b0d6e416ee36b8` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `8a8e055575e649bb53b7978a0ac565e3fccee20b` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b4a639f209547a80834125a67274649392fcdb32` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `5c05d6b53a805d3c52c2832c78475b22b00b8cba` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `6d4ac13c448599ebfe36512a4cae7c00c6f861fe` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `607177756008736c272fc42bd371c0761eb3ab07` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `37a9398bec81f288ae789b65d974a851d25c3704` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `d8c77137bf2aea80fe918ef2861584725e84bf5d` of vavr: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `aafee70bfdfc7617ed509b54e3971441a3a5f57d` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `98dc24990bf93234cf63ed5c5dd43a4f07847baa` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7e29cde71c6c1673c2dd1d7f88f58416582d7158` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ae9c787a68a7a97aead7d2d7e02e78aed56922c9` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `4c83821cf01bfd13314ffb6a026b9c2e96fd2b63` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `3e50a7f9cf103357d781483d41ec9c9386e69e9d` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `66ade176743438d3b8247348465aa31eb95e24f7` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b2ab08ea9d8021c2bee036951bbaae2b44402f59` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `d26cb644d4d9f914106462f77952e7d3e0af041c` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b63b8749041d31159c24d46018559bdcc23dc3a9` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e47547ce754ca3f2bb2d588e72f93ead778038e6` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `c7c7e93047ce934f3daf575f53a4ecb47d02946d` of assertj: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ef7ca9655ec8200a072cc4bc2f81a1e1944927f3` of assertj: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `38087c0fc5233120a60c23de5318a4fb12ba648a` of commons-codec: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a9454a0486cbd6e4949ff42eb2801e3b759b56fc` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ca8d5a554f31312008fb69e6f2448dc5787ec575` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b1a39030476a7667bc1b78de687d901686d93618` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `37b9bd971a122eb36f0dcd13c80deb263df1f935` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b9e876532a618690936c933f593911d0e3a9ce63` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `564e55695d01fe9aea9c14f28997f53e79f2c610` of logback: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `df9857ddc678e459e9220c19779ed1ac3c76013b` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `eb84c3c12895b8346f6a9f2faa0f703720e199d7` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `6c686ef812a7830217bbd8b75e9213aa78880352` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7d2f611ee153f8cf031ef03093c393c26520ad6d` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `d5bb51782c9c66addfdecb22b9cd7cdd1609f57b` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- caffeine-2028-parent-release: the release `com.github.ben-manes.caffeine:jcache:3.3.1` as a released input: 1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- caffeine-2028-parent-release: the release `com.github.ben-manes.caffeine:jcache:3.3.0` as a released input: 1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte. It supports claims about the behaviour of the released classes whose sources are the revision's changed files, byte for byte.
- Both sides of every pair are pinned (parent and fix, as the brief compares them); the submitted head and the target tip the brief also names are not pinned (the setup agent (Claude Opus 5.5): Every claim of the brief compares the first parent with the landed commit; the head and tip are context the brief records, and pinning them would fetch fork commits no claim reads)
- The pins are fetched from each project's own GitHub repository into this machine's mirror: jhy/jsoup, vavr-io/vavr, assertj/assertj, ben-manes/caffeine and qos-ch/logback are not on the machine's list of sources, so their fetches are warned and proposed (the setup agent (Claude Opus 5.5): The 14 mirrors here predate these pull requests (only 7 of 100 revisions are held); each project's own repository is the one source of its commits, and the commit ids are what the lock holds them to)
- Setup runs in two stages: the pin job first fetches the 100 revisions, then the tasks and the Gradle distributions each revision's wrapper names are added from the trees the mirrors then hold, and pinned again (the setup agent (Claude Opus 5.5): The build files a task depends on (the Gradle wrapper of 13 Gradle cases, the Java level and the SNAPSHOT parents of the Jackson poms) can only be read once the revisions are in the mirrors, and a session does not fetch them itself)
- Maven builds run on Maven 3.10.0 on JDK 21 (Commons IO, Codec, Collections, Lang; Gson; jsoup; Jackson Core and Databind; Vavr; Logback) and on JDK 25 for AssertJ, in place of the Maven wrappers some revisions name (3.9.11 to 3.10.0) (the setup agent (Claude Opus 5.5): Every pom compiles at release 8 to 21 and builds on JDK 21; AssertJ's assertj-tests module asks for Java 25 at the 4.x pin (21 at the 3.x one), and JDK 25 still compiles release 8. Maven 3.10.0 is the version earlier setups built Commons IO with; the wrapper's Maven changes no compiled class)
- Maven builds skip the checks and reports that do not change a class: rat, checkstyle, spotbugs, pmd, japicmp, javadoc, jacoco, animal-sniffer, cyclonedx, spdx, enforcer, spotless, revapi, license, forbiddenapis, gpg, source jars, sortpom, impsort; and write each module's runtime class path (dependency:build-classpath) for the domain work (the setup agent (Claude Opus 5.5): The proof work reads the compiled classes and the landed tests; these plugins check style, licences or compatibility, or package something no claim reads, and several would need inputs or tools of their own. The class path saves each domain job from recomputing it)
- Gradle builds (Spring Framework spring-core and spring-aop; JUnit) run the pin's own wrapper version, unpacked from the distribution pinned in the view, on JDK 25 with toolchains 17, 21 and 25 (and 24 for JUnit, which names JDK17/21/24/25 from the environment), no daemon, no build or configuration cache, Kotlin in process; JUnit with no retries and no predictive test selection (the setup agent (Claude Opus 5.5): Both builds compile with a JDK 25 toolchain (Spring at release 17; JUnit's daemon criteria ask for 25), and this is the configuration the pr-proof-workflow setup ran JUnit with on earlier pins; caches would serve what nothing checks)
- Spring cases resolve from repo.spring.io's milestone and snapshot repositories after this machine's mirror and Maven Central (the setup agent (Claude Opus 5.5): Spring's own RepositoriesPlugin declares them and its platform names a Micrometer 1.18.1-SNAPSHOT BOM at three pins; the snapshot served is the one current when resolved, pinned by checksum)
- A landed test class that is abstract (Vavr's AbstractSeqTest, Commons Collections' AbstractBagTest, AssertJ's UriAssertBaseTest and UrisBaseTest) is run through its concrete subclasses in the same test tree, found by extends, transitively (the setup agent (Claude Opus 5.5): An abstract class runs no test by itself; its subclasses are where the landed assertions execute)
- The task runs the landed test classes at the fix and the parent's own copies at the parent; the fix's tests laid over the parent (the landed regression on the parent's code) run only in each task's consuming job, which records a verdict (fails, passes, does-not-build) and is not a gate (the setup agent (Claude Opus 5.5): A readiness run must pass to be ready; whether the fix's tests fail on the parent is evidence for the domain agent, and for a refactor or an optimisation (AssertJ #4423, Spring #37776) the landed tests may well pass there)
- caffeine-2028: caffeine-2028 (JCache) is set up from released inputs, both sides: the fix's TypesafeConfigurator against JCache 3.3.2 and 3.3.3 from Maven Central, and the parent's (case caffeine-2028-parent-release) against 3.3.1 and 3.3.0 (the setup agent (Claude Opus 5.5): Its source build cannot be configured on this machine for want of a JDK 26 (the call before), and the standing decision of 2026-11-26 is to fall back to released inputs; the fix carries version 3.3.2-SNAPSHOT, so the first release after it is the candidate for the fix and the last before it for the parent. Whichever matches is evidence about the released classes, not a build of the revision)

**May not rely on:**

- commons-io-932 landed-tests: no readiness yet (not resolved yet).
- gson-3035 landed-tests: no readiness yet (not resolved yet).
- spring-framework-37593 landed-tests: no readiness yet (not resolved yet).
- jsoup-2596 landed-tests: no readiness yet (not resolved yet).
- commons-collections-696 landed-tests: no readiness yet (not resolved yet).
- gson-3130 landed-tests: no readiness yet (not resolved yet).
- jackson-core-1818 landed-tests: no readiness yet (not resolved yet).
- vavr-3387 landed-tests: no readiness yet (not resolved yet).
- commons-collections-692 landed-tests: no readiness yet (not resolved yet).
- commons-lang-1733 landed-tests: no readiness yet (not resolved yet).
- spring-framework-37718 landed-tests: no readiness yet (not resolved yet).
- jackson-databind-6479 landed-tests: no readiness yet (not resolved yet).
- assertj-4280 landed-tests: no readiness yet (not resolved yet).
- commons-codec-448 landed-tests: no readiness yet (not resolved yet).
- jsoup-2610 landed-tests: no readiness yet (not resolved yet).
- jackson-core-1846 landed-tests: no readiness yet (not resolved yet).
- vavr-3358 landed-tests: no readiness yet (not resolved yet).
- logback-1072 landed-tests: no readiness yet (not resolved yet).
- commons-lang-1749 landed-tests: no readiness yet (not resolved yet).
- junit-framework-6046 landed-tests: no readiness yet (not resolved yet).
- logback-1077 landed-tests: no readiness yet (not resolved yet).
- junit-framework-5852 landed-tests: no readiness yet (not resolved yet).
- jackson-databind-6427 landed-tests: no readiness yet (not resolved yet).
- assertj-4423 landed-tests: no readiness yet (not resolved yet).
- jsoup-2567 landed-tests: no readiness yet (not resolved yet).
- commons-lang-1729 landed-tests: no readiness yet (not resolved yet).
- spring-framework-37586 landed-tests: no readiness yet (not resolved yet).
- junit-framework-6180 landed-tests: no readiness yet (not resolved yet).
- jackson-core-1838 landed-tests: no readiness yet (not resolved yet).
- gson-3144 landed-tests: no readiness yet (not resolved yet).
- commons-collections-702 landed-tests: no readiness yet (not resolved yet).
- vavr-3353 landed-tests: no readiness yet (not resolved yet).
- logback-1051 landed-tests: no readiness yet (not resolved yet).
- jsoup-2630 landed-tests: no readiness yet (not resolved yet).
- jackson-databind-6454 landed-tests: no readiness yet (not resolved yet).
- commons-lang-1758 landed-tests: no readiness yet (not resolved yet).
- spring-framework-37776 landed-tests: no readiness yet (not resolved yet).
- jackson-core-1839 landed-tests: no readiness yet (not resolved yet).
- junit-framework-6111 landed-tests: no readiness yet (not resolved yet).
- vavr-3355 landed-tests: no readiness yet (not resolved yet).
- commons-collections-704 landed-tests: no readiness yet (not resolved yet).
- gson-3112 landed-tests: no readiness yet (not resolved yet).
- logback-1052 landed-tests: no readiness yet (not resolved yet).
- spring-framework-37585 landed-tests: no readiness yet (not resolved yet).
- jsoup-2616 landed-tests: no readiness yet (not resolved yet).
- junit-framework-6281 landed-tests: no readiness yet (not resolved yet).
- commons-lang-1718 landed-tests: no readiness yet (not resolved yet).
- revision `841736875c179084964a688753c3857003e709a1` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `4b0880ef1b639c24cee7e27663d6a62af73df031` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `a13ae0678b35b4d676f47ce3b05c0acae8b38163` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `e52815a5cbb01bc9f3a585f1425644091f38d820` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `fe4f1859749febef72762b4b86e1ffff5d2d989c` of spring-framework is pinned by its id alone: its signature is missing.
- revision `393e5c4b14baa4f56692299178d1fc9b6a7088fc` of spring-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's allowed signers; key `SHA256:PzPcZfc83Q9gHMDNz8xUseZrxdUqA5vkIbr3l5yLetQ`).
- revision `922ee0113abc7c450819b07c3330b865d7961b84` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `F42E87F9665015C9`).
- revision `3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `F42E87F9665015C9`).
- revision `093e2f58492c531667e551e8793513a41b22443e` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `F42E87F9665015C9`).
- revision `970c4da2ad02562d82a6047088e1828e13413ca0` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `e776a1cc9ac10a968c34fac26417fe95435c3ed0` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `4db4327796f9679b9e57f6788d1d7bb2e8459360` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `b219ccbe7b95250abd3ba3143edf340b7fad1943` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `fe1625a9d56849b459501488c484343e767ac2ab` of jackson-core is pinned by its id alone: its signature is missing.
- revision `d5111cba1d2869cd1add583da3ddee1c83617d0c` of jackson-core is pinned by its id alone: its signature is missing.
- revision `3665a997cb889329f6c263013b24344ce4f8f902` of jackson-core is pinned by its id alone: its signature is missing.
- revision `c3e09d34864d434ad671944d693d67ee07206cfc` of commons-lang is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `1a7ffb62400e6d7a666943de7f0c81d218ea7d0c` of commons-lang is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `e0394dccff43d878051c7cbcbf3255b47858a439` of commons-lang is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `034fea0a8d8b87cd3bacdf52334186d3ec74aa97` of commons-lang is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb` of jackson-databind is pinned by its id alone: its signature is missing.
- revision `74383c3c521fca354d3f2913d9e47b6b717f7a94` of assertj is pinned by its id alone: its signature is missing.
- revision `01230a16a2812f8596974c09b4fee9a128c556c0` of assertj is pinned by its id alone: its signature is missing.
- revision `98eead1dcb3c469210f04832cfd309be46f680be` of commons-codec is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `a9454a0486cbd6e4949ff42eb2801e3b759b56fc` of caffeine: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `ca8d5a554f31312008fb69e6f2448dc5787ec575` of caffeine: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `b1a39030476a7667bc1b78de687d901686d93618` of caffeine: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `37b9bd971a122eb36f0dcd13c80deb263df1f935` of caffeine: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `b9e876532a618690936c933f593911d0e3a9ce63` of caffeine: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.8.2-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5` of caffeine is pinned by its id alone: its signature is missing.
- revision `6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5` of caffeine: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.8.2-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `1c6f0bd528882cfb75e760116f3c5f5f0e277ae3` of logback is pinned by its id alone: its signature is missing.
- revision `a82d3fa6e3a928a81bf01e0639c45feb362a203a` of logback is pinned by its id alone: its signature is missing.
- revision `c74b5f592959c2df6740b3a3cf1c951f561d02b3` of logback is pinned by its id alone: its signature is missing.
- revision `ddc7459d0022d4c07b2800490f6e607258d1f567` of logback is pinned by its id alone: its signature is missing.
- revision `42d75d76bebc4789edcd06869e8ad6f5b74c8da4` of logback is pinned by its id alone: its signature is missing.
- revision `92a42fede1379244af6a6cf4a5c5a2924dba0537` of logback is pinned by its id alone: its signature is missing.
- revision `f4491a53f05db4298d4e53751597837933305daa` of logback is pinned by its id alone: its signature is missing.
- revision `4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f` of junit-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `85911F425EC61B51`).
- revision `07663f0ccae40bfed632b42470c7a8456d62df30` of junit-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `82E1D008D5C49EA5`).
- revision `7d2f611ee153f8cf031ef03093c393c26520ad6d` of junit-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.9.2-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `d5bb51782c9c66addfdecb22b9cd7cdd1609f57b` of junit-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.9.2-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- caffeine-2028-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- caffeine-2028-parent-release: the JAR(s) of `com.github.ben-manes.caffeine:jcache:3.3.1` are pinned by their digests alone: no signature of 1 of 1 was verified.
- caffeine-2028-parent-release: its released-input setup is not a build of the revision: its other modules, its build and its tests were not built or run from this input.
- caffeine-2028-parent-release: the JAR(s) of `com.github.ben-manes.caffeine:jcache:3.3.0` are pinned by their digests alone: no signature of 1 of 1 was verified.
- caffeine-2028: no released input: no candidate release is the revision's changed files.
- Jackson builds resolve their SNAPSHOT parents (jackson-base 2.23.0, 3.1.9, 3.1.10, 3.4.0) and Databind's jackson-core SNAPSHOT through the door from Sonatype's Central snapshot repository, the one the projects' own poms declare; it is not on the machine's list of sources, so those fetches are warned and the source proposed (the setup agent (Claude Opus 5.5): No release holds a SNAPSHOT; the pins are 2 to 4 weeks old, so the repository still serves those versions. What it serves is the newest snapshot of each version on the day of resolution, which the receipts pin by checksum, and not necessarily the snapshot that existed at the commit: for jackson-core that is only a parent POM, for Databind it is also the jackson-core classes)
- caffeine-1982: Caffeine is not built from source here: its build asks for a JDK 26 (gradle-daemon-jvm.properties toolchainVersion=26, and its compiler toolchain is max(javaVersion, 26)) and this machine holds none (8, 11, 17, 21, 24, 25 and 27 only); the simulator cases caffeine-1982 and caffeine-1990 get no task, since no release publishes the simulator (the setup agent (Claude Opus 5.5): A JDK 26 could only be pinned by a digest from its publisher, which a session may not fetch, and the build offers no setting that avoids 26; changing the build files is not setup's to do. Placing a JDK 26 on this machine (the user's) would let a mid-proof setup.py add set them up from source)
- caffeine-2028: Caffeine #2028 is withheld as a comparison. The parent side keeps its released input (jcache 3.3.1 and 3.3.0 match the parent's TypesafeConfigurator by blob id, case caffeine-2028-parent-release). The fix side has none, and no snapshot or nearest release is used in its place. (setup agent (Claude Opus 5.5): The fix landed after the last jcache release: 3.3.2 and 3.3.3 return HTTP 404 on Maven Central (job 20261201-043000-java-pr-fast-follow-released-caffeine-20-faf22d08), and 3.3.1 and 3.3.0 hold the parent's file, not the fix's. A snapshot changes under its name and is not a release. The nearest release would be the parent's code, which cannot show any before/after claim. Building the fix from source needs a JDK 26 (J11), which this machine does not hold.)
