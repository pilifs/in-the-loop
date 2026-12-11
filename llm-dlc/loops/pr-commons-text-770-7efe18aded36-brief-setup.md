# Setup: pr-commons-text-770-7efe18aded36-brief

This page records the setup phase of [the brief](../../verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/single-character-registered/pr-commons-text-770-7efe18aded36-brief.md)
for Commons Text #770 (assessment `single-character-registered`): q1–q8 and `accent-score-is-zero` on
`DamerauLevenshteinDistance`, both pins. The setup was done through `/run-setup` by a setup session (Claude Opus 5.5)
on 2026-12-11.

## What was asked

Nothing new. The brief and the comparison (`setup.created: false`) name the existing project setup request
[`verification/setups/pr-commons-text-770-f21c1d94a919/request.json`](../../verification/setups/pr-commons-text-770-f21c1d94a919/request.json),
case `pr-770`, with its immutable pair: parent `52c1e545be7c0c0fad766e4133a055706f4a222d` and fix
`14657580972a27e504d08c1057699aaa31e0e6bc`. This setup reuses that request, its pair and its offline task
receipts. It wrote no request and submitted no job. It changed nothing in the request's folder, which this phase
may not land.

The plan names two tasks: `attached-test-jar` (the route's `setupTask`, and the role `compile`) and
`caller-runtime` (the roles `observation` and `checker`). Each role pins JDK feature 21 (`compatible`). Both tasks are
in the request under those names, and each is ready by a receipt with an offline run that passed:

| Task | Serves | Level | Receipt |
|---|---|---|---|
| `attached-test-jar` | route, compile (q6, q7: subject `subject-a01f163e392e`) | `builds`: each pin's main JAR and `-tests` JAR with member inventories, and the ordered test class path | `62b8f72e4402` |
| `caller-runtime` | observation, checker (q1–q5, q8, `accent-score-is-zero`: subject `subject-35d5acf78d59`) | `builds`, runtime closure kept on both sides | `4ed259a23b00` |
| `landed-tests` | no role in this plan; the landed regression | `tests-run`, 886 tests executed | `2dbc4f53acb6` |

All three ran on Maven 3.10.0 and Temurin 21.0.13+9 (`tool:jdk-21.0.13-9-LTS`), which meets every role's
`compatible 21` pin.

## What was checked, and decided

- **`expand` would change the reused request. I put it back.** `expand` rewrote one field of the shared
  `request.json`: the task template's digest (`b1168c7e…` on file, `b2e9b243…` now), because `jobs/case_task.py`
  changed after the request was filed. Taking that edit would mean pinning and running the tasks again, in a folder
  this phase may not land, and would make the current receipts stale for nothing this brief needs. So I restored
  the file with `jj restore` and kept the request as filed. A second `expand` reports `changed: false`,
  `planTasksItLacks: []`, and lists this plan's three JDK pins under `leftAsFiled`. They are the same pins the
  request already carries (`planPins`).
- **The receipts hold what this brief relies on.** Every JAR digest in this assessment's runtime manifest
  (`public/runtime.json`, SHA-256 `c398c1b6…`, the digest the plan's `route.runtimeSha256` names) is named in the
  receipts. The main JARs (fix `7bf3598c…`, parent `771b64d6…`), `commons-lang3-3.20.0.jar` (`69e5c9fa…`) and
  `junit-jupiter-params-5.14.4.jar` are in all three. The tests JARs (fix `acd9173a…`, parent `09f0c29a…`) are in
  `attached-test-jar`'s. The earlier setup's J5 gives the class digests of
  `DamerauLevenshteinDistance.class` in those main JARs as parent `9a158f75…` and fix `6892f393…`, the same as the
  brief. `python3 jobs/readiness.py entries` reads and checks every list of all three receipts on this machine
  (exit 0 for each).
- **No task re-run, added or mapped.** Both names the plan uses are tasks of the request, ready at the level their
  roles need. No role runs tests, so `builds` is enough for `compile`, `observation` and `checker`. No build stage
  is missing, so nothing is recorded with `setup.py add`, `map` or a plan revision.
- **Routing index.** This brief's routing file is `llm-dlc/loops/pr-commons-text-770-7efe18aded36-brief.routing.json`,
  SHA-256 `5759d533a0f2d145d5ef450075c12f1a464a368078627d4bf5e7ae1b740db58d`. The reused request's `routingIndex`
  names the first brief's file, `pr-commons-text-770-f21c1d94a919-brief.routing.json` (`2847d155…`). The two
  differ only in their `author` block. Their positions, rows, subjects and decision (`build-proof`, comparison
  digest `bce1c44f…`) are the same. The request can't record this file because its folder is not this phase's, so
  this page records it. Subject `subject-35d5acf78d59` (callers of the shipped API) is served by `caller-runtime`.
  Subject `subject-a01f163e392e` (consumers of the attached tests JAR) is served by `attached-test-jar`.
- **Judgment calls are recorded on this page, not with `setup.py judge`.** `judge` writes into the reused
  request's folder (`judgments.json`, `judgment-events/`), which this phase may not land. The record below
  therefore repeats the first setup's J1–J5, which still hold for this assessment. The calls above are this
  setup's own.
- **Reuse for the results page.** No earlier fixture was reused by the setup. The inputs reused are the request,
  lock and three receipts of `verification/setups/pr-commons-text-770-f21c1d94a919/` at its committed state. The
  brief names the existing fixture reader `PackagedDistanceCases.java` under the comparison's `public/caller/` as
  the domain agent's to reuse.

Limits the domain agent keeps (from the first setup's J5): pair each tests JAR with the main JAR and class path from
the same `attached-test-jar` artifacts file (archives staged under `SIDE/main/` and `SIDE/tests/`, named in each
row's `staged`). Take q1–q5's class path from the `caller-runtime` receipt (`python3 jobs/classpath.py write
4ed259a23b00 --module .`). Both revisions are pinned by commit id alone: their signing keys are not among the
batch's keys. Whether the observation JVM gives distinct boxes for é is the domain agent's to record, as the brief
asks.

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
- pr-770 caller-runtime: ready at `builds` by receipt `4ed259a23b00`: the task ran through with no network on the base and the bundle the receipt names.
- pr-770 attached-test-jar: ready at `builds` by receipt `62b8f72e4402`: the task ran through with no network on the base and the bundle the receipt names.
- pr-770: Keep the Proof Workflow's request and immutable pair (parent 52c1e545be7c, fix 14657580972a) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-text.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-text.git; routingIndex names llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.routing.json by its SHA-256. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The path the generated request named does not exist here; the existing mirror is the one the merge-intake-hardening-trees setup pinned text-770 from, and it holds both pins as commits, so the revisions are unchanged. The routing file is the brief's .routing.json sibling (decision build-proof, digest bce1c44fbc07...); the comparison folder's routing.json is a different rendering and is not the index named.)
- pr-770: Three tasks: landed-tests at tests-run (the task template, runtime closure kept), caller-runtime at builds (the template step on the same spec, under the plan's route/observation/checker task name, routing subject subject-35d5acf78d59), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile task, routing subject subject-a01f163e392e, focused artifact check), replacing the template step expand first wrote under that name. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The landing changes DamerauLevenshteinDistance.java and DamerauLevenshteinDistanceTest.java, which exists at the parent, so the template runs the landed test class at the fix and the parent's own copy at the parent: the regression seen to run on landed code and the parent's. 770.1-770.5 and 770.8 need each pin's original main JAR and ordered runtime closure on JDK 21, which caller-runtime's inventory gives. The template keeps no -tests.jar (jobs/case_task.py:1133 leaves it out), so 770.6-770.7's original tests classifier, its members and the test class path with JUnit's parameterized-test dependencies come from a step of the setup's own, the #731 step unchanged but for the case and a per-row staged path (main/NAME, tests/NAME) the proof stage reads; it packages each pin's own test tree (no overlay) and decides no claim.)
- pr-770: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 release, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The plan pins feature 21 (compatible) for observation, compile and checker, and the brief asks for OpenJDK 21; expand found 21.0.13 on this machine. There is no commons-text build profile yet; the pinned POM's parent is commons-parent 104 and it binds the jar plugin's test-jar goal, the same parent and configuration on which the commons-collections #731 setup became ready in one round. -DskipTests still runs test-jar. Central is the project's own repository for its releases and for commons-parent; no unlisted source is named.)
- pr-770: No earlier receipt or fixture reused for setup. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no prior behavioral result for this API and no shared fixture; the text-770 row of merge-intake-hardening-trees supplies the same source pins but no ready or withheld task, and examples 308 and 349 do not exercise DamerauLevenshteinDistance.)
- pr-770: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt 2dbc4f53acb6) for the build and the landed regression; caller-runtime at builds (4ed259a23b00) for 770.1-770.5, 770.8 and the formal attempt, each pin's original main JAR and its runtime scope (commons-lang3 3.20.0) on JDK 21.0.13; attached-test-jar at builds (62b8f72e4402) for 770.6-770.7, each pin's own commons-text-1.15.1-SNAPSHOT-tests.jar and main JAR with member inventories and the ordered 32-entry test class path (junit-jupiter-params 5.14.4 among them). No fallback, no released input and no further task. (setup agent of llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.md (Claude Opus 5.5): All three resolutions ran through in one round, then offline with the network namespace enforced and the door closed, fetching nothing from outside the two named sources; each task job then passed on the prepared inputs (landed-tests: 886 tests executed). The tests JARs carry org/apache/commons/text/similarity/DamerauLevenshteinDistanceTest.class on both sides with different digests (fix 08aaaf0e5645..., parent fb1444a9a3d8...), and the main JARs DamerauLevenshteinDistance.class (fix 6892f393138b..., parent 9a158f753f4e...), so the consumer for 770.6-770.7 can load each side's packaged provider; which tuples it yields is the domain agent's observation. Limits to keep: each task built its own JARs, so pair the tests JAR with the main JAR and class path from the same attached-test-jar artifacts file (archives staged under SIDE/main/ and SIDE/tests/, named in each row's staged), and take 770.1-770.5's class path from the caller-runtime receipt (jobs/classpath.py write). Both revisions are pinned by commit id alone: their signing keys are not among the batch's keys. Whether the observation JVM returns distinct boxes for Character.valueOf of the CJK fixtures is for the domain agent to record, as the brief asks.)

**May not rely on:**

- revision `52c1e545be7c0c0fad766e4133a055706f4a222d` of commons-text is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `14657580972a27e504d08c1057699aaa31e0e6bc` of commons-text is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
