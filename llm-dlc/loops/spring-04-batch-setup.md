# Setup for spring-04-batch

The setup agent (Claude Opus 5.5) set up [`spring-04-batch.md`](spring-04-batch.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-14. It wrote no claims, examples, sidecars or
adapters, and it registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that. The
request and the jobs' outputs are in [`verification/setups/spring-04-batch/`](../../verification/setups/spring-04-batch/).

The case labels `J01`–`J10` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Build | Runtime closure kept | Landed tests |
|---|---|---|---|---|---|---|
| J01 | #5050 | `b848638e` | `d6ce9f60` | Maven 3.8.6, JDK 21 | `spring-batch-core` | `JobParameterTests` |
| J02 | #5367 | `2dd83d73` | `c91b8ac7` | Maven 3.9.9, JDK 21 | `spring-batch-core` (alone: the sample change is left out) | `ExitStatusTests` |
| J03 | #5393 | `899411a7` | `5ef9af37` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `RecordFieldSetMapperTests` |
| J04 | #4885 | `673cfe30` | `c329b9fd` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `FlatFileItemReaderBuilderTests` |
| J05 | #5046 | `114f0f31` | `63c970d4` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `MappingItemWriterTests` |
| J06 | #5282 | `ed3b2a9f` | `28b7509e` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | none changed: the case names `JsonItemReaderTests`, `GsonJsonItemReaderFunctionalTests`, `JacksonJsonItemReaderFunctionalTests` |
| J07 | #5540 | `c15bfcea` | `2c02bb78` | Maven 3.9.9, JDK 21 | `spring-batch-infrastructure` | `JpaPagingItemReaderTests` |
| J08 | #5532 | `980f8ccd` | `abb16b8b` | Maven 3.9.9, JDK 21 | `spring-batch-core` | `ChunkOrientedStepTests` |
| J09 | #3682 | `0ecc0521` | `b9fa9c37` | Gradle 6.0.1, JDK 8 | `spring-batch-infrastructure`, plus the propdeps `optional` configuration (Jackson 2.10.1) | `JsonItemReaderTests` |
| J10 | #733 | `5ee6699c` | `e5855c7e` | Gradle 4.10.3, JDK 8 | `spring-batch-infrastructure` | `FlatFileItemReaderBuilderTests` |

## What was asked

There is one request for the ten cases ([`request.json`](../../verification/setups/spring-04-batch/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-batch.git` was shallow and held none of the 20 commits. The first pin job
  (`pinNetwork: fetch`) fetched them from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`.** Each task keeps the runtime closure of
  the module that the brief's caller uses. In the Maven builds, that module's runtime scope includes its optional
  dependencies (Gson, Jackson 2 and 3, Jakarta Persistence), which J06 and J07 need.
- **Toolchain:** `expand` read it from each pin's wrapper. J01–J08 build with Maven on Temurin 21.0.13. J09–J10 build
  with the older root Gradle build on Temurin 8u512. The case sets JDK 8 because the build names no toolchain and
  Gradle 4.10.3 and 6.0.1 do not run on the template's default JDK 25. No profile for spring-batch existed, and none
  of the cases took a setting.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, behind a Maven or Gradle door. For J09–J10 the
  door also asks repo.spring.io's `plugins-release` and `release`, which their `build.gradle` names (both are under the
  allowed `https://repo.spring.io/`).
- **Keys:** the folder that the S01–S50 Spring Boot setup retained, which holds Mahmoud Ben Hassine's key and GitHub's
  web-flow key.

## What was decided

The judgment calls are in the record below. In short:

- There is no routing index and no comparison registration. The brief is a Brief Workflow entry with no routing
  record, as for spring-01 to spring-03.
- Which module's runtime closure each case keeps. J02 keeps `spring-batch-core` alone. J09 also resolves the build's
  `optional` configuration, so that Jackson 2.10.1 is on its caller's class path.
- J06's landing changed no test class, so the case names three JSON reader test classes at `tests-run`. They are
  neighbouring evidence, not a regression test of the change.
- JDK 8 for J09–J10. If `plugins-release` no longer serves their build plugins anonymously, those cases go down the
  ladder to released inputs, under the user's decision of 2026-11-26.
- J01's Maven 3.8.6 is pinned by the SHA-512 that Apache publishes in its archive. Maven Central serves no `.sha256`
  or `.sha512` beside the file, and the second pin job was blocked until the request named a digest.

## What came back

Pins: the third pin job passed. The input lock holds 27 entries with no problems. Seven of the 20 revisions are
signed and verified against the retained keys. The other 13 are unsigned and are pinned by their commit id alone.

Tasks: the ten resolutions of batch `spring-04-batch` were queued at 21:13 UTC and were waiting for the runner's shared
download capacity when this page was first written.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/spring-04-batch/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- J01: landed-tests at `tests-run` (parent `b848638e5798a19d847798891b586908426487b0`, fix `d6ce9f60c3b89076224ed6ffc016b59bf1547b7e`), https://github.com/spring-projects/spring-batch/pull/5050
- J02: landed-tests at `tests-run` (parent `2dd83d7342fe29e37147ecde4c389dacbdde906c`, fix `c91b8ac7b34b9738b2aba93ebe28b4024062545b`), https://github.com/spring-projects/spring-batch/pull/5367
- J03: landed-tests at `tests-run` (parent `899411a7bfc4da01ed8260c7c709c61d1488deac`, fix `5ef9af379755ce6d5ec34945e72f98cc085f3a13`), https://github.com/spring-projects/spring-batch/pull/5393
- J04: landed-tests at `tests-run` (parent `673cfe3013ccc3f73df4b05f894bb5e1ece48f06`, fix `c329b9fd9b4559ad1bc952119718994933db5817`), https://github.com/spring-projects/spring-batch/pull/4885
- J05: landed-tests at `tests-run` (parent `114f0f3148f6e0225b960343029dec5994645838`, fix `63c970d413508552a9c01cfeb34efa7ae4d20c1d`), https://github.com/spring-projects/spring-batch/pull/5046
- J06: landed-tests at `tests-run` (parent `ed3b2a9f55f811ce7b589559150a16626633c44e`, fix `28b7509e25bc29282a7eafc66efd51f174670457`), https://github.com/spring-projects/spring-batch/pull/5282
- J07: landed-tests at `tests-run` (parent `c15bfcea73563f46fa030e1e978c50666b422019`, fix `2c02bb783ae8461c697ce47c1966a8da01ef2278`), https://github.com/spring-projects/spring-batch/pull/5540
- J08: landed-tests at `tests-run` (parent `980f8ccd7a4371108a890c1ee9204cdac7370b2e`, fix `abb16b8b795846ce2f7661636e23bc3b19e3de98`), https://github.com/spring-projects/spring-batch/pull/5532
- J09: landed-tests at `tests-run` (parent `0ecc0521908a9892e4e18e09cee20dfd20580871`, fix `b9fa9c37867829762e61e499c1d16a20b1c9e9c9`), https://github.com/spring-projects/spring-batch/pull/3682
- J10: landed-tests at `tests-run` (parent `5ee6699ce3197878daa2ae0de18fd3b1d5958d4b`, fix `e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23`), https://github.com/spring-projects/spring-batch/pull/733
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`, `https://repo.spring.io/plugins-release/`, `https://repo.spring.io/release/`.
- The request is `verification/setups/spring-04-batch/request.json`, asked by the setup agent of llm-dlc/loops/spring-04-batch.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/spring-04-batch/input-lock.json` (pinned, 27 entries).

### What is ready, at which level, by which receipt

- J04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0ee8f651fa2212bdedd3af047f28c1e2ebbadcbc8bfd13352dfaba9ae4606411.json` (1 fetch run and 1 offline run(s), 51 test(s) executed). Lock entries: `revision:spring-batch@673cfe3013ccc3f73df4b05f894bb5e1ece48f06`, `revision:spring-batch@c329b9fd9b4559ad1bc952119718994933db5817`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.8.6-1225a081bd455be7`. Job `20261214-210208-spring-04-batch-j04-landed-tests-fc5d378d`: passed.
- J05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c8bffbecc0833bc4ed4f30b922cd044948bf718960df2f04e4e390f72a3a5f21.json` (1 fetch run and 1 offline run(s), 8 test(s) executed). Lock entries: `revision:spring-batch@114f0f3148f6e0225b960343029dec5994645838`, `revision:spring-batch@63c970d413508552a9c01cfeb34efa7ae4d20c1d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-wrapper-3.8.6-1225a081bd455be7`. Job `20261214-210208-spring-04-batch-j05-landed-tests-8aadddbd`: passed.

### What was withheld, and why

- J01: landed-tests at `tests-run`: withheld at the consumer stage (zero-tests): step fix exited 1 offline: case_task: zero-tests fix ran none of the 1 selected tests
- J02: landed-tests at `tests-run`: withheld at the consumer stage (zero-tests): step fix exited 1 offline: case_task: zero-tests fix ran none of the 1 selected tests
- J03: landed-tests at `tests-run`: withheld at the consumer stage (zero-tests): step fix exited 1 offline: case_task: zero-tests fix ran none of the 1 selected tests
- J06: landed-tests at `tests-run`: withheld at the consumer stage (zero-tests): step fix exited 1 offline: case_task: zero-tests fix ran none of the 3 selected tests
- J07: landed-tests at `tests-run`: withheld at the consumer stage (zero-tests): step fix exited 1 offline: case_task: zero-tests fix ran none of the 1 selected tests
- J08: landed-tests at `tests-run`: withheld at the consumer stage (zero-tests): step fix exited 1 offline: case_task: zero-tests fix ran none of the 1 selected tests
- J09: landed-tests at `tests-run`: withheld at the fetch stage (repository-unavailable): io.spring.gradle:spring-io-plugin:0.0.5.RELEASE: file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: no such file; https://repo.maven.apache.org/maven2/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://plugins.gradle.org/m2/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://repo.spring.io/milestone/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://repo.spring.io/snapshot/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://repo.spring.io/plugins-release/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 401; https://repo.spring.io/release/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 401
- J10: landed-tests at `tests-run`: withheld at the fetch stage (repository-unavailable): io.spring.gradle:spring-io-plugin:0.0.5.RELEASE: file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: no such file; https://repo.maven.apache.org/maven2/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://plugins.gradle.org/m2/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://repo.spring.io/milestone/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://repo.spring.io/snapshot/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 404; https://repo.spring.io/plugins-release/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 401; https://repo.spring.io/release/io/spring/gradle/spring-io-plugin/0.0.5.RELEASE/spring-io-plugin-0.0.5.RELEASE.pom: HTTP 401

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels J01-J10 By setup agent of spring-04-batch (Claude Opus 5.5): The brief is a Brief Workflow entry of kind pull-requests, the same bytes as llm-dlc/loops/spring-04-batch.md, not a Proof Workflow brief: it has no .routing.json sibling, and no file in the repository holds its decision digests (its runtime subjects are generic ids that other briefs share). Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label, as spring-01-core, spring-02-web and spring-03-boot did.
- J2. Every case uses the task template with the runtime closure of the module its brief caller uses: spring-batch-core (J01, J02, J08) and spring-batch-infrastructure (J03-J07, J09, J10) By setup agent of spring-04-batch (Claude Opus 5.5): The brief asks for the original module on each side with an independently compiled caller, the ordered classpath and artifact digests. Each case's technical notes name the module. The closure keeps the module's jar, its sibling jars at the same pin (spring-batch-infrastructure beside core for J08's step), and the resolved runtime scope by coordinates and digest. In the Maven builds that scope holds the module's optional dependencies (Gson, Jackson 2 and 3, Jakarta Persistence), which J06 and J07 need. Read a caller's class path with python3 jobs/classpath.py write RECEIPT --module MODULE, never by hand.
- J3. J02: J02 keeps the jar and closure of spring-batch-core alone (jarModules), not of spring-batch-samples, which its landing also changed By setup agent of spring-04-batch (Claude Opus 5.5): PR #5367 changed ExitStatus.java and its test in spring-batch-core, and LocalChunkingJobConfiguration.java in spring-batch-samples. The brief says the claims cover the core value object only and leaves the sample as unexamined application behavior, so building the samples module would add databases' and brokers' dependencies that no claim reads.
- J4. J06: J06's landing changed no test class, so the case names JsonItemReaderTests, GsonJsonItemReaderFunctionalTests and JacksonJsonItemReaderFunctionalTests of spring-batch-infrastructure, at tests-run By setup agent of spring-04-batch (Claude Opus 5.5): PR #5282 changed GsonJsonObjectReader.java and JacksonJsonObjectReader.java and added no test, so the template would ask only for builds. The brief names JsonItemReaderTests among its sources and says the existing wrapper tests cover neighbouring resource checks. The two functional classes exercise both changed providers on real JSON input. Running the three on each side shows the module's tests run on the prepared inputs. They are neighbouring evidence, not a regression of the change: none of them opens a resource whose stream fails.
- J5. J09 and J10 build with the older root Gradle build on JDK 8 (template jdk 8), with Gradle 6.0.1 and 4.10.3 from each pin's wrapper; their door also asks repo.spring.io/plugins-release and repo.spring.io/release, the repositories their build.gradle names, after the batch's ordinary list By setup agent of spring-04-batch (Claude Opus 5.5): At both pins of both cases build.gradle sets sourceCompatibility 1.8 and names no toolchain, and the template's default for a Gradle build (JDK 25) cannot run Gradle 4.10.3 or 6.0.1. Temurin 8u512 is on this machine. The buildscript takes propdeps-plugin 0.0.7 and spring-io-plugin 0.0.5.RELEASE from https://repo.spring.io/plugins-release, which is under the allowed https://repo.spring.io/. If that repository no longer serves them anonymously, the resolution will say so (absent), and the case goes down the ladder to released inputs under the user's decision of 2026-11-26. No credentials are looked for.
- J6. J09: J09 also resolves the propdeps configuration optional of spring-batch-infrastructure (inspectConfigurations), beside its runtime closure By setup agent of spring-04-batch (Claude Opus 5.5): The brief's J09 caller uses JacksonJsonObjectReader with Jackson Databind 2.10.1, which the 4.x Gradle build declares as optional (propdeps). propdeps adds optional dependencies to the source set's compile class path and not to runtimeClasspath, so the runtime closure alone would leave Jackson out of the caller's class path. The optional configuration is the build's own declaration, by coordinates and digest.
- J7. Signatures are checked against the keys the S01-S50 Spring Boot setup retained (Mahmoud Ben Hassine's key and GitHub's web-flow key among them); no key was looked up By setup agent of spring-04-batch (Claude Opus 5.5): ~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys is the folder a setup retained that holds the Spring Batch lead's key (fmbenhassine.gpg, which verified S24's Spring Batch revision) and web-flow.gpg.
- J8. J01: J01's Maven 3.8.6 distribution (its pins' wrapper) is pinned by the SHA-512 that Apache publishes at https://archive.apache.org/dist/maven/maven-3/3.8.6/binaries/apache-maven-3.8.6-bin.zip.sha512, written into the request By setup agent of spring-04-batch (Claude Opus 5.5): The second pin job found no checksum beside the wrapper's distribution URL on Maven Central (.sha256 HTTP 404, no .sha512), so nothing pinned it. The skill's remedy for a blocked tool is a digest from the publisher's own page: the Apache Maven project's archive states this SHA-512 for the same file name. The resolution fetches the zip from Central and holds it to that digest, so a wrong value would show as a digest mismatch, not pass silently.

**Not yet in a build profile:**

- J06: its own setting is in no build profile (tests: ['spring-batch-infrastructure:org.springframework.batch.infrastructure.item.json.JsonItemReaderTests', 'spring-batch-infrastructure:org.springframework.batch.infrastructure.item.json.GsonJsonItemReaderFunctionalTests', 'spring-batch-infrastructure:org.springframework.batch.infrastructure.item.json.JacksonJsonItemReaderFunctionalTests']). Propose the change to `jobs/profiles/spring-projects/spring-batch.json` in `profile-proposal.json` with its reason, revisions and judgment.
- J09: its own setting is in no build profile (jdk: 8). Propose the change to `jobs/profiles/spring-projects/spring-batch.json` in `profile-proposal.json` with its reason, revisions and judgment.
- J10: its own setting is in no build profile (jdk: 8). Propose the change to `jobs/profiles/spring-projects/spring-batch.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- J04 landed-tests: ready at `tests-run` by receipt `0ee8f651fa22`: the task ran through with no network on the base and the bundle the receipt names, and 51 test(s) executed.
- J04 landed-tests: at the fix, the runtime closure was kept: spring-batch-infrastructure: 69 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0ee8f651fa22 --module MODULE`), not by hand.
- J04 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- J04 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- J04 landed-tests: at the parent, the runtime closure was kept: spring-batch-infrastructure: 69 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0ee8f651fa22 --module MODULE`), not by hand.
- J04 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- J04 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- J05 landed-tests: ready at `tests-run` by receipt `c8bffbecc083`: the task ran through with no network on the base and the bundle the receipt names, and 8 test(s) executed.
- J05 landed-tests: at the fix, the runtime closure was kept: spring-batch-infrastructure: 68 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c8bffbecc083 --module MODULE`), not by hand.
- J05 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.6.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- J05 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- J05 landed-tests: at the parent, the runtime closure was kept: spring-batch-infrastructure: 68 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c8bffbecc083 --module MODULE`), not by hand.
- J05 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.6.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- J05 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- revision `d6ce9f60c3b89076224ed6ffc016b59bf1547b7e` of spring-batch: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `2dd83d7342fe29e37147ecde4c389dacbdde906c` of spring-batch: in the mirror, and its signature verifies (Mahmoud Ben Hassine <mahmoud.ben-hassine@broadcom.com>).
- revision `114f0f3148f6e0225b960343029dec5994645838` of spring-batch: in the mirror, and its signature verifies (Mahmoud Ben Hassine <mahmoud.ben-hassine@broadcom.com>).
- revision `ed3b2a9f55f811ce7b589559150a16626633c44e` of spring-batch: in the mirror, and its signature verifies (Mahmoud Ben Hassine <mahmoud.ben-hassine@broadcom.com>).
- revision `c15bfcea73563f46fa030e1e978c50666b422019` of spring-batch: in the mirror, and its signature verifies (Mahmoud Ben Hassine <mahmoud.ben-hassine@broadcom.com>).
- revision `980f8ccd7a4371108a890c1ee9204cdac7370b2e` of spring-batch: in the mirror, and its signature verifies (Mahmoud Ben Hassine <mahmoud.ben-hassine@broadcom.com>).
- revision `5ee6699ce3197878daa2ae0de18fd3b1d5958d4b` of spring-batch: in the mirror, and its signature verifies (Mahmoud Ben Hassine <mbenhassine@pivotal.io>).

**May not rely on:**

- J01 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, zero-tests).
- J02 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, zero-tests).
- J03 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, zero-tests).
- J06 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, zero-tests).
- J07 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, zero-tests).
- J08 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, zero-tests).
- J09 landed-tests: no readiness at `tests-run` (withheld at the fetch stage, repository-unavailable).
- J10 landed-tests: no readiness at `tests-run` (withheld at the fetch stage, repository-unavailable).
- revision `b848638e5798a19d847798891b586908426487b0` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `c91b8ac7b34b9738b2aba93ebe28b4024062545b` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `899411a7bfc4da01ed8260c7c709c61d1488deac` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `5ef9af379755ce6d5ec34945e72f98cc085f3a13` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `673cfe3013ccc3f73df4b05f894bb5e1ece48f06` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `c329b9fd9b4559ad1bc952119718994933db5817` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `63c970d413508552a9c01cfeb34efa7ae4d20c1d` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `28b7509e25bc29282a7eafc66efd51f174670457` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `2c02bb783ae8461c697ce47c1966a8da01ef2278` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `abb16b8b795846ce2f7661636e23bc3b19e3de98` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `0ecc0521908a9892e4e18e09cee20dfd20580871` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `b9fa9c37867829762e61e499c1d16a20b1c9e9c9` of spring-batch is pinned by its id alone: unsigned (no signature).
- revision `e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23` of spring-batch is pinned by its id alone: unsigned (no signature).
