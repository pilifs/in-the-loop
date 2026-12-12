# Setup: pr-commons-text-770-14083ddc97d3 (packaged-caller-qualification)

The brief is `verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/packaged-caller-qualification/pr-commons-text-770-14083ddc97d3-brief.md`.

## What was asked

This assessment's comparison record has `setup.created: false` and names the original setup request
`verification/setups/pr-commons-text-770-f21c1d94a919/request.json`, case `pr-770`. The pair is the same: parent
`52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`. This setup reuses
that request as it is. It writes no new request, submits no pin or task job, and does not change the folder.

The plan beside this assessment names two tasks: `attached-test-jar` (route `setupTask`, role `compile`) and
`caller-runtime` (roles `observation` and `checker`). Each role pins JDK feature 21 (`compatible`). Both tasks are
tasks of the reused request under those names. `expand` lists none under `planTasksItLacks`, and `record` exits 0,
so the plan is fully accounted for.

## What was decided

These are setup-phase decisions about the reused request. They are not filed with `setup.py judge`, because that
command writes into the reused request's own folder, which this phase may not land.

1. **Reuse, no new jobs.** The three original receipts are all ready and nothing was withheld. Each passed an
   offline run on this machine:
   - `landed-tests` at `tests-run`, receipt `2dbc4f53acb6`, 886 tests executed;
   - `caller-runtime` at `builds`, receipt `4ed259a23b00`;
   - `attached-test-jar` at `builds`, receipt `62b8f72e4402`.

   `jobs/readiness.py entries` reads and checks all three receipts here, and
   `jobs/classpath.py write 4ed259a23b00 --module .` gives each side's class path. The brief asks for this reuse
   ("Use the original collector receipts for the six archive inventories").
2. **The request stays as filed.** `expand` rewrote one value in the reused request, `templateSha256` of
   `landed-tests`, because `jobs/case_task.py` has changed since 2026-12-11. That edit was restored. The receipts
   were made under the template as it was then, and a later assessment may not land that folder.
3. **Routing index.** The reused request pins `llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.routing.json`
   (sha256 `2847d155…`), which is still in the checkout. This brief's own copy,
   `llm-dlc/loops/pr-commons-text-770-14083ddc97d3-brief.routing.json` (sha256 `5759d533…`), holds different
   bytes. It still has the same decision digest `bce1c44f…` and the same two subjects: `subject-35d5acf78d59` →
   `caller-runtime`, and `subject-a01f163e392e` → `attached-test-jar`. Under `assessment_index`, the request's own
   index stands. The request cannot take this brief's index without being changed, so neither `routingIndex` nor
   `routingSubject` was rewritten.
4. **The receipts are enough for the brief's claims.** No released inputs and no fallback are needed:
   - `caller-runtime` gives each pin's original main JAR and its runtime closure (commons-lang3 3.20.0) on Temurin
     21.0.13. That covers 770.1–770.5, 770.8 and the formal attempt `accent-score-is-zero`.
   - `attached-test-jar` gives each pin's own tests JAR, main JAR, member inventories and the ordered test class
     path. That covers 770.6–770.7.
   - The packaged reader in this assessment's `public/caller` has the SHA-256 the brief states (`57c384e3…`), the
     same as the sibling assessment's.
   - The plan's JDK pin (feature 21, compatible) is met by `jdk-21.0.13-9-LTS`
     (`~/.sdkman/candidates/java/21.0.13.0+9-tem`, present).
5. **Left to the domain agent:** the first native parent and fix receipts, the numbered target and its digest maps,
   the checker attempt (unwind 32, maximum array length 96), and all observations. None of these is setup work.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-text-770-f21c1d94a919/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-770: landed-tests at `tests-run` (parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`), https://github.com/apache/commons-text/pull/770
- pr-770: caller-runtime at `builds` (parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`), https://github.com/apache/commons-text/pull/770
- pr-770: attached-test-jar at `builds` (parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`), https://github.com/apache/commons-text/pull/770
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-commons-text-770-f21c1d94a919/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-text-770-f21c1d94a919/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-770: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/2dbc4f53acb654e3de5745339fc31ff275ec4597980724f0b5688db8a439d03f.json` (1 fetch run and 1 offline run(s), 886 test(s) executed). Lock entries: `revision:commons-text@14657580972a27e504d08c1057699aaa31e0e6bc`, `revision:commons-text@52c1e545be7c0c0fad766e4133a055706f4a222d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-074705-pr-commons-text-770-pr-770-landed-tests-1e39d4c9`: passed.
- pr-770: caller-runtime at `builds`, by receipt `verification/readiness/receipts/4ed259a23b008e9c526c54e645aebc5406d77e150193c01a085433f385e28f12.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-text@14657580972a27e504d08c1057699aaa31e0e6bc`, `revision:commons-text@52c1e545be7c0c0fad766e4133a055706f4a222d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-074705-pr-commons-text-770-pr-770-caller-runtim-8b624612`: passed.
- pr-770: attached-test-jar at `builds`, by receipt `verification/readiness/receipts/62b8f72e4402c0a199d9f6b17bdd7f2bb7545b337a33a66e4664062aec0b0d2a.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-text@14657580972a27e504d08c1057699aaa31e0e6bc`, `revision:commons-text@52c1e545be7c0c0fad766e4133a055706f4a222d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-074705-pr-commons-text-770-pr-770-attached-test-211fa331`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-770: Keep the Proof Workflow's request and immutable pair (parent 52c1e545be7c, fix 14657580972a) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-text.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-text.git; routingIndex names llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.routing.json by its SHA-256. By setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The path the generated request named does not exist here; the existing mirror is the one the merge-intake-hardening-trees setup pinned text-770 from, and it holds both pins as commits, so the revisions are unchanged. The routing file is the brief's .routing.json sibling (decision build-proof, digest bce1c44fbc07...); the comparison folder's routing.json is a different rendering and is not the index named.
- J2. pr-770: Three tasks: landed-tests at tests-run (the task template, runtime closure kept), caller-runtime at builds (the template step on the same spec, under the plan's route/observation/checker task name, routing subject subject-35d5acf78d59), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile task, routing subject subject-a01f163e392e, focused artifact check), replacing the template step expand first wrote under that name. By setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The landing changes DamerauLevenshteinDistance.java and DamerauLevenshteinDistanceTest.java, which exists at the parent, so the template runs the landed test class at the fix and the parent's own copy at the parent: the regression seen to run on landed code and the parent's. 770.1-770.5 and 770.8 need each pin's original main JAR and ordered runtime closure on JDK 21, which caller-runtime's inventory gives. The template keeps no -tests.jar (jobs/case_task.py:1133 leaves it out), so 770.6-770.7's original tests classifier, its members and the test class path with JUnit's parameterized-test dependencies come from a step of the setup's own, the #731 step unchanged but for the case and a per-row staged path (main/NAME, tests/NAME) the proof stage reads; it packages each pin's own test tree (no overlay) and decides no claim.
- J3. pr-770: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 release, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. By setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The plan pins feature 21 (compatible) for observation, compile and checker, and the brief asks for OpenJDK 21; expand found 21.0.13 on this machine. There is no commons-text build profile yet; the pinned POM's parent is commons-parent 104 and it binds the jar plugin's test-jar goal, the same parent and configuration on which the commons-collections #731 setup became ready in one round. -DskipTests still runs test-jar. Central is the project's own repository for its releases and for commons-parent; no unlisted source is named.
- J4. pr-770: No earlier receipt or fixture reused for setup. By setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no prior behavioral result for this API and no shared fixture; the text-770 row of merge-intake-hardening-trees supplies the same source pins but no ready or withheld task, and examples 308 and 349 do not exercise DamerauLevenshteinDistance.
- J5. pr-770: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt 2dbc4f53acb6) for the build and the landed regression; caller-runtime at builds (4ed259a23b00) for 770.1-770.5, 770.8 and the formal attempt, each pin's original main JAR and its runtime scope (commons-lang3 3.20.0) on JDK 21.0.13; attached-test-jar at builds (62b8f72e4402) for 770.6-770.7, each pin's own commons-text-1.15.1-SNAPSHOT-tests.jar and main JAR with member inventories and the ordered 32-entry test class path (junit-jupiter-params 5.14.4 among them). No fallback, no released input and no further task. By setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): All three resolutions ran through in one round, then offline with the network namespace enforced and the door closed, fetching nothing from outside the two named sources; each task job then passed on the prepared inputs (landed-tests: 886 tests executed). The tests JARs carry org/apache/commons/text/similarity/DamerauLevenshteinDistanceTest.class on both sides with different digests (fix 08aaaf0e5645..., parent fb1444a9a3d8...), and the main JARs DamerauLevenshteinDistance.class (fix 6892f393138b..., parent 9a158f753f4e...), so the consumer for 770.6-770.7 can load each side's packaged provider; which tuples it yields is the domain agent's observation. Limits to keep: each task built its own JARs, so pair the tests JAR with the main JAR and class path from the same attached-test-jar artifacts file (archives staged under SIDE/main/ and SIDE/tests/, named in each row's staged), and take 770.1-770.5's class path from the caller-runtime receipt (jobs/classpath.py write). Both revisions are pinned by commit id alone: their signing keys are not among the batch's keys. Whether the observation JVM returns distinct boxes for Character.valueOf of the CJK fixtures is for the domain agent to record, as the brief asks.

### What a domain agent may and may not rely on

**May rely on:**

- pr-770 landed-tests: ready at `tests-run` by receipt `2dbc4f53acb6`: the task ran through with no network on the base and the bundle the receipt names, and 886 test(s) executed.
- pr-770 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2dbc4f53acb6 --module MODULE`), not by hand.
- pr-770 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-770 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2dbc4f53acb6 --module MODULE`), not by hand.
- pr-770 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-770 caller-runtime: ready at `builds` by receipt `4ed259a23b00`: the task ran through with no network on the base and the bundle the receipt names.
- pr-770 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 4ed259a23b00 --module MODULE`), not by hand.
- pr-770 caller-runtime: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-770 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 4ed259a23b00 --module MODULE`), not by hand.
- pr-770 caller-runtime: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.10.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-770 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-770 attached-test-jar: ready at `builds` by receipt `62b8f72e4402`: the task ran through with no network on the base and the bundle the receipt names.
- pr-770: Keep the Proof Workflow's request and immutable pair (parent 52c1e545be7c, fix 14657580972a) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-text.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-text.git; routingIndex names llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.routing.json by its SHA-256. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The path the generated request named does not exist here; the existing mirror is the one the merge-intake-hardening-trees setup pinned text-770 from, and it holds both pins as commits, so the revisions are unchanged. The routing file is the brief's .routing.json sibling (decision build-proof, digest bce1c44fbc07...); the comparison folder's routing.json is a different rendering and is not the index named.)
- pr-770: Three tasks: landed-tests at tests-run (the task template, runtime closure kept), caller-runtime at builds (the template step on the same spec, under the plan's route/observation/checker task name, routing subject subject-35d5acf78d59), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile task, routing subject subject-a01f163e392e, focused artifact check), replacing the template step expand first wrote under that name. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The landing changes DamerauLevenshteinDistance.java and DamerauLevenshteinDistanceTest.java, which exists at the parent, so the template runs the landed test class at the fix and the parent's own copy at the parent: the regression seen to run on landed code and the parent's. 770.1-770.5 and 770.8 need each pin's original main JAR and ordered runtime closure on JDK 21, which caller-runtime's inventory gives. The template keeps no -tests.jar (jobs/case_task.py:1133 leaves it out), so 770.6-770.7's original tests classifier, its members and the test class path with JUnit's parameterized-test dependencies come from a step of the setup's own, the #731 step unchanged but for the case and a per-row staged path (main/NAME, tests/NAME) the proof stage reads; it packages each pin's own test tree (no overlay) and decides no claim.)
- pr-770: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 release, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The plan pins feature 21 (compatible) for observation, compile and checker, and the brief asks for OpenJDK 21; expand found 21.0.13 on this machine. There is no commons-text build profile yet; the pinned POM's parent is commons-parent 104 and it binds the jar plugin's test-jar goal, the same parent and configuration on which the commons-collections #731 setup became ready in one round. -DskipTests still runs test-jar. Central is the project's own repository for its releases and for commons-parent; no unlisted source is named.)
- pr-770: No earlier receipt or fixture reused for setup. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no prior behavioral result for this API and no shared fixture; the text-770 row of merge-intake-hardening-trees supplies the same source pins but no ready or withheld task, and examples 308 and 349 do not exercise DamerauLevenshteinDistance.)
- pr-770: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt 2dbc4f53acb6) for the build and the landed regression; caller-runtime at builds (4ed259a23b00) for 770.1-770.5, 770.8 and the formal attempt, each pin's original main JAR and its runtime scope (commons-lang3 3.20.0) on JDK 21.0.13; attached-test-jar at builds (62b8f72e4402) for 770.6-770.7, each pin's own commons-text-1.15.1-SNAPSHOT-tests.jar and main JAR with member inventories and the ordered 32-entry test class path (junit-jupiter-params 5.14.4 among them). No fallback, no released input and no further task. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): All three resolutions ran through in one round, then offline with the network namespace enforced and the door closed, fetching nothing from outside the two named sources; each task job then passed on the prepared inputs (landed-tests: 886 tests executed). The tests JARs carry org/apache/commons/text/similarity/DamerauLevenshteinDistanceTest.class on both sides with different digests (fix 08aaaf0e5645..., parent fb1444a9a3d8...), and the main JARs DamerauLevenshteinDistance.class (fix 6892f393138b..., parent 9a158f753f4e...), so the consumer for 770.6-770.7 can load each side's packaged provider; which tuples it yields is the domain agent's observation. Limits to keep: each task built its own JARs, so pair the tests JAR with the main JAR and class path from the same attached-test-jar artifacts file (archives staged under SIDE/main/ and SIDE/tests/, named in each row's staged), and take 770.1-770.5's class path from the caller-runtime receipt (jobs/classpath.py write). Both revisions are pinned by commit id alone: their signing keys are not among the batch's keys. Whether the observation JVM returns distinct boxes for Character.valueOf of the CJK fixtures is for the domain agent to record, as the brief asks.)

**May not rely on:**

- revision `52c1e545be7c0c0fad766e4133a055706f4a222d` of commons-text is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `14657580972a27e504d08c1057699aaa31e0e6bc` of commons-text is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
