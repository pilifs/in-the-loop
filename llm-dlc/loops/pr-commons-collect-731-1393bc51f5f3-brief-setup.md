# Setup: pr-commons-collect-731-1393bc51f5f3-brief

Setup phase for [the brief](pr-commons-collect-731-1393bc51f5f3-brief.md) (Commons Collections #731: what
`putAll(key, values)` stores in a transforming multimap, and whether the attached test JAR carries the new Jupiter
tests), done with `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-commons-collect-731-1393bc51f5f3/request.json`,
case `pr-731`, with its immutable pair (parent `b76ec29cbf3b5659de244fe643b4875726a8fa49`, fix
`b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`) and an empty task list. I kept that request and completed it (J1–J4):

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/commons-collections.git`, which already
  holds both pins. The request had named an `apache/` path that does not exist;
- `routingIndex` names `llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.routing.json` by its SHA-256
  (decision `build-proof`, two subjects);
- three tasks, all on Maven 3.10.0 and Temurin JDK 21.0.13 (the plan's JDK feature 21):
  - `landed-tests` at `tests-run`: the task template, with the runtime closure kept. It runs the landed
    `TransformedMultiValuedMapTest` on the fix, and the parent's own copy of that class on the parent;
  - `caller-runtime` at `builds`: the same template step under the plan's observation task name (subject
    `subject-723e8c871630`). It gives each pin's original main JAR and its ordered runtime scope for Q1–Q5;
  - `attached-test-jar` at `builds`: the plan's compile task (subject `subject-76beb519ebb5`, focused /
    artifact-check), with its own step `attached_test_jar.py` beside the request. The template does not keep a
    `-tests.jar`. At each pin, with that pin's own test tree, the step:
    - runs `mvn -DskipTests package`;
    - writes the effective POM;
    - runs `build-classpath -DincludeScope=test`;
    - records the main JAR and the `tests` classifier JAR with their members and SHA-256, and the ordered test
      class path, in `artifacts-SIDE.json`. This is what Q6–Q7 read.
- `resolveFrom`: this machine's S-batch Maven mirror, then Maven Central, behind a Maven door.

No earlier receipt was reused: the earlier-work lookup found none for this pair.

## Progress

- Pin job `20261203-224012-pr-commons-collect-7-pin-2b7ed7c2` passed. The input lock is `pinned` with 5 entries and
  no problems. Both revisions carry OpenPGP signatures whose keys (`530AA5F25C25011F` on the parent,
  `B5690EEEBB952194` on the fix) are not among the batch's keys. They are therefore not checked, and each revision is
  pinned by its commit id alone.
- Task jobs submitted (batch `pr-commons-collect-731-1393bc51f5f3`), one job a task: `landed-tests`,
  `caller-runtime`, `attached-test-jar`.
- **Setup is complete: 3 tasks asked, 3 ready, none withheld** (J5). Each resolution ran through in one round with
  no network and fetched nothing from outside the allowed sources, and each task job then passed:
  - `landed-tests` at `tests-run` (receipt `e03e03dc5a52`). 147 tests on the fix and 145 on the parent, with no
    failures. The landed `TransformedMultiValuedMapTest` transplanted onto the parent fails exactly
    `testPutAllIterableWithNullTransformers` and `testPutAllIterableAppliesTransformValueOverride`, with
    `NullPointerException`.
  - `caller-runtime` at `builds` (receipt `083778389cdb`): each pin's main JAR and runtime closure, for Q1–Q5.
  - `attached-test-jar` at `builds` (receipt `245177b3fa44`), for Q6–Q7. It gives each pin's own
    `commons-collections4-4.6.1-SNAPSHOT-tests.jar` (fix `f759738ddf11…`, 704 members; parent `6fb457f2016c…`, 703
    members), its main JAR, and the ordered 31-entry test class path, in
    `verification/setups/pr-commons-collect-731-1393bc51f5f3/out/pr-731/attached-test-jar/artifacts-{fix,parent}.json`.
    Both tests JARs hold `TransformedMultiValuedMapTest.class`.
- The receipts and the task jobs' results were recorded on another line, in commit `815e5714aad9` (change
  `omuumqmtnutz`), which this working copy is not on. `setup.py record` read them from there. A domain agent
  working from this line needs that line merged first.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-collect-731-1393bc51f5f3/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-731: landed-tests at `tests-run` (parent `b76ec29cbf3b5659de244fe643b4875726a8fa49`, fix `b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`), https://github.com/apache/commons-collections/pull/731
- pr-731: caller-runtime at `builds` (parent `b76ec29cbf3b5659de244fe643b4875726a8fa49`, fix `b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`), https://github.com/apache/commons-collections/pull/731
- pr-731: attached-test-jar at `builds` (parent `b76ec29cbf3b5659de244fe643b4875726a8fa49`, fix `b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`), https://github.com/apache/commons-collections/pull/731
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-commons-collect-731-1393bc51f5f3/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-collect-731-1393bc51f5f3/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-731: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/e03e03dc5a524a525a222b8846134a7742041903b7649d8c9f639ed52a96df47.json` (1 fetch run and 1 offline run(s), 712 test(s) executed). Lock entries: `revision:commons-collections@b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`, `revision:commons-collections@b76ec29cbf3b5659de244fe643b4875726a8fa49`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224012-pr-commons-collect-7-pr-731-landed-tests-8e6fb247`: recorded-elsewhere.
- pr-731: caller-runtime at `builds`, by receipt `verification/readiness/receipts/083778389cdb677ebaac9570c404e02eba31a095ea8e87834fb6f81e7607a8de.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-collections@b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`, `revision:commons-collections@b76ec29cbf3b5659de244fe643b4875726a8fa49`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224012-pr-commons-collect-7-pr-731-caller-runtim-9f785098`: recorded-elsewhere.
- pr-731: attached-test-jar at `builds`, by receipt `verification/readiness/receipts/245177b3fa44f1b0165797a47dce3f46cc164b33462be47f308bbf521f9bcdc4.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-collections@b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`, `revision:commons-collections@b76ec29cbf3b5659de244fe643b4875726a8fa49`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224012-pr-commons-collect-7-pr-731-attached-test-6e268262`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-731: Keep the Proof Workflow's request and immutable pair (parent b76ec29cbf3b, fix b0ce37f0d62f) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-collections.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-collections.git. By setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The path the generated request named does not exist on this machine; the existing mirror is the one the #742 and #704 setups used, and it already holds both pins as commits, so the revisions themselves are unchanged. routingIndex names llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.routing.json by its SHA-256 (decision build-proof).
- J2. pr-731: Three tasks: landed-tests at tests-run (the task template, with the runtime closure kept), caller-runtime at builds (the same template step on the same spec, under the registered plan's observation setupTask name, routing subject subject-723e8c871630), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile setupTask, routing subject subject-76beb519ebb5, focused / artifact-check). By setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The landing changes TransformedMultiValuedMap.java and adds two tests to TransformedMultiValuedMapTest, which exists at the parent too, so the template runs that landed class at the fix and the parent's own copy at the parent: the regressions seen to run on the landed code and the parent's. Q1-Q5 need each pin's original main JAR and ordered runtime closure, which caller-runtime's inventory gives. The template keeps no -tests.jar (case_task.py leaves attached jars out), so Q6-Q7's original tests classifier, its members and the test class path come from a step of the setup's own, adapted from the #742 step that was made ready on the same Maven and JDK; it packages each pin's own test tree (no overlay, as the brief requires) and decides no claim.
- J3. pr-731: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 source and target, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. By setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The plan selects JDK feature 21 for both environments and the expand step found 21.0.13 on this machine; there is no commons-collections build profile yet and the #742 setup became ready in one round with this configuration on the same project. -DskipTests still runs the jar plugin's test-jar goal (only maven.test.skip skips it). Pinning the plugin versions keeps the queries off a moving version index. Central is the project's own repository for every release and for commons-parent 104.
- J4. pr-731: No earlier receipt or fixture reused for setup. By setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no prior run of this overload at these pins and proposed no shared fixture; Example 539's and #696's public callers are patterns for the domain agent's caller, which need no setup of their own.
- J5. pr-731: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt e03e03dc5a52) for the build and the landed regressions; caller-runtime at builds (083778389cdb) for Q1-Q5, each pin's original main JAR and ordered runtime scope on JDK 21.0.13; attached-test-jar at builds (245177b3fa44) for Q6-Q7, each pin's own commons-collections4-4.6.1-SNAPSHOT-tests.jar, its main JAR, member inventories with SHA-256 and the ordered 31-entry test class path. No fallback, no released input and no further task. By setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): All three resolutions ran through in one round offline (network namespace enforced) with nothing new asked and nothing fetched from outside the allowed sources; each task job then passed on the prepared inputs. Landed tests: 147 tests on the fix and 145 on the parent, 0 failures; the landed TransformedMultiValuedMapTest transplanted onto the parent fails exactly testPutAllIterableWithNullTransformers and testPutAllIterableAppliesTransformValueOverride with NullPointerException, matching the brief's parent prediction. The attached-test-jar step built each pin from its own test tree (no overlay): both tests JARs carry org/apache/commons/collections4/multimap/TransformedMultiValuedMapTest.class (fix f759738ddf11..., 704 members; parent 6fb457f2016c..., 703 members, the fix alone adding TransformedMultiValuedMapTest$1.class), so Q7's control is not failed by a missing class entry and Q6's lookups can be made by a consumer. Whether the named methods are present and annotated is the domain agent's observation, not setup's. Limits the domain agent should keep: each task built its own JARs, so the main JAR digests differ between tasks (attached-test-jar fix 61c095767bc5..., parent 5d27ac7c702d...); Q6-Q7 should pair the tests JAR with the main JAR and class path from the same attached-test-jar artifacts file, and Q1-Q5 should take its class path from the caller-runtime receipt (jobs/classpath.py write). The step's effective POM and raw class-path text were written in its work tree but not declared outputs; artifacts-SIDE.json records the class path entries and the class-path output's SHA-256 instead. Both revisions are pinned by commit id alone: their signature keys (530AA5F25C25011F, B5690EEEBB952194) are not among the batch's keys.

### What a domain agent may and may not rely on

**May rely on:**

- pr-731 landed-tests: ready at `tests-run` by receipt `e03e03dc5a52`: the task ran through with no network on the base and the bundle the receipt names, and 712 test(s) executed.
- pr-731 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e03e03dc5a52 --module MODULE`), not by hand.
- pr-731 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-731 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-731 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e03e03dc5a52 --module MODULE`), not by hand.
- pr-731 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-731 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-731 caller-runtime: ready at `builds` by receipt `083778389cdb`: the task ran through with no network on the base and the bundle the receipt names.
- pr-731 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 083778389cdb --module MODULE`), not by hand.
- pr-731 caller-runtime: at the fix, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-731 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-731 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 083778389cdb --module MODULE`), not by hand.
- pr-731 caller-runtime: at the parent, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-731 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-731 attached-test-jar: ready at `builds` by receipt `245177b3fa44`: the task ran through with no network on the base and the bundle the receipt names.
- pr-731: Keep the Proof Workflow's request and immutable pair (parent b76ec29cbf3b, fix b0ce37f0d62f) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-collections.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-collections.git. (setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The path the generated request named does not exist on this machine; the existing mirror is the one the #742 and #704 setups used, and it already holds both pins as commits, so the revisions themselves are unchanged. routingIndex names llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.routing.json by its SHA-256 (decision build-proof).)
- pr-731: Three tasks: landed-tests at tests-run (the task template, with the runtime closure kept), caller-runtime at builds (the same template step on the same spec, under the registered plan's observation setupTask name, routing subject subject-723e8c871630), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile setupTask, routing subject subject-76beb519ebb5, focused / artifact-check). (setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The landing changes TransformedMultiValuedMap.java and adds two tests to TransformedMultiValuedMapTest, which exists at the parent too, so the template runs that landed class at the fix and the parent's own copy at the parent: the regressions seen to run on the landed code and the parent's. Q1-Q5 need each pin's original main JAR and ordered runtime closure, which caller-runtime's inventory gives. The template keeps no -tests.jar (case_task.py leaves attached jars out), so Q6-Q7's original tests classifier, its members and the test class path come from a step of the setup's own, adapted from the #742 step that was made ready on the same Maven and JDK; it packages each pin's own test tree (no overlay, as the brief requires) and decides no claim.)
- pr-731: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 source and target, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. (setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The plan selects JDK feature 21 for both environments and the expand step found 21.0.13 on this machine; there is no commons-collections build profile yet and the #742 setup became ready in one round with this configuration on the same project. -DskipTests still runs the jar plugin's test-jar goal (only maven.test.skip skips it). Pinning the plugin versions keeps the queries off a moving version index. Central is the project's own repository for every release and for commons-parent 104.)
- pr-731: No earlier receipt or fixture reused for setup. (setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no prior run of this overload at these pins and proposed no shared fixture; Example 539's and #696's public callers are patterns for the domain agent's caller, which need no setup of their own.)
- pr-731: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt e03e03dc5a52) for the build and the landed regressions; caller-runtime at builds (083778389cdb) for Q1-Q5, each pin's original main JAR and ordered runtime scope on JDK 21.0.13; attached-test-jar at builds (245177b3fa44) for Q6-Q7, each pin's own commons-collections4-4.6.1-SNAPSHOT-tests.jar, its main JAR, member inventories with SHA-256 and the ordered 31-entry test class path. No fallback, no released input and no further task. (setup agent of llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.md (Claude Opus 5.5): All three resolutions ran through in one round offline (network namespace enforced) with nothing new asked and nothing fetched from outside the allowed sources; each task job then passed on the prepared inputs. Landed tests: 147 tests on the fix and 145 on the parent, 0 failures; the landed TransformedMultiValuedMapTest transplanted onto the parent fails exactly testPutAllIterableWithNullTransformers and testPutAllIterableAppliesTransformValueOverride with NullPointerException, matching the brief's parent prediction. The attached-test-jar step built each pin from its own test tree (no overlay): both tests JARs carry org/apache/commons/collections4/multimap/TransformedMultiValuedMapTest.class (fix f759738ddf11..., 704 members; parent 6fb457f2016c..., 703 members, the fix alone adding TransformedMultiValuedMapTest$1.class), so Q7's control is not failed by a missing class entry and Q6's lookups can be made by a consumer. Whether the named methods are present and annotated is the domain agent's observation, not setup's. Limits the domain agent should keep: each task built its own JARs, so the main JAR digests differ between tasks (attached-test-jar fix 61c095767bc5..., parent 5d27ac7c702d...); Q6-Q7 should pair the tests JAR with the main JAR and class path from the same attached-test-jar artifacts file, and Q1-Q5 should take its class path from the caller-runtime receipt (jobs/classpath.py write). The step's effective POM and raw class-path text were written in its work tree but not declared outputs; artifacts-SIDE.json records the class path entries and the class-path output's SHA-256 instead. Both revisions are pinned by commit id alone: their signature keys (530AA5F25C25011F, B5690EEEBB952194) are not among the batch's keys.)

**May not rely on:**

- revision `b76ec29cbf3b5659de244fe643b4875726a8fa49` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
