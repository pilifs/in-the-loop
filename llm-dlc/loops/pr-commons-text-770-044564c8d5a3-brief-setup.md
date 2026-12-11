# Setup of pr-commons-text-770-044564c8d5a3 (single-character)

Brief: `verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/single-character/pr-commons-text-770-044564c8d5a3-brief.md`.

## What was asked

Nothing new. The brief and the comparison record (`setup.created: false`) name the existing request
`verification/setups/pr-commons-text-770-f21c1d94a919/request.json`, case `pr-770`, and its immutable pair
(parent `52c1e545be7c0c0fad766e4133a055706f4a222d`, fix `14657580972a27e504d08c1057699aaa31e0e6bc`). This setup reuses
that request as filed. Its three tasks, all ready in the first setup, are:

- `caller-runtime` at `builds`. The plan names it for the observation and checker roles (q1–q5, q8 and the formal
  attempt `accent-score-is-zero`).
- `attached-test-jar` at `builds`. The plan names it for the route's `setupTask` and the compile role (q6–q7, the
  packaged tests JAR consumer).
- `landed-tests` at `tests-run`. It runs the landed regression on the landed code and the parent's copy of the test
  on the parent.

This assessment's routing index is its own copy, `llm-dlc/loops/pr-commons-text-770-044564c8d5a3-brief.routing.json`
(SHA-256 `5759d533a0f2d145d5ef450075c12f1a464a368078627d4bf5e7ae1b740db58d`, decision digest `bce1c44f…`). The
request was filed under the first brief's copy (`…-f21c1d94a919-brief.routing.json`, SHA-256 `2847d155…`), and that
file is not in this checkout.

## What was decided

- **Reuse the request unchanged; no pin, task or job submitted.** `expand` reports that this assessment's plan names
  no task the request lacks (`planTasksItLacks: []`). It pins feature 21 (`compatible`) for the observation, compile
  and checker roles, and the request's tool for each is `jdk-21.0.13-9-LTS`, the Temurin 21.0.13+9-LTS release
  the brief names for observations.
- **`expand`'s rewrite of the request was reverted.** Run on the reused request, `expand` rewrote one field: the
  `templateSha256` of `landed-tests`, because the shared `jobs/case_task.py` has changed since the first setup. That
  folder belongs to another assessment's setup, so this phase may not land changes to it. The rewrite would also
  have made the request disagree with the receipts it is bound to. I restored the file with `jj restore`. The
  receipts stay as they are: they record the template bytes they actually ran with.
- **No `judge` calls were made.** `jobs/setup.py judge` writes into the reused request's own folder
  (`verification/setups/pr-commons-text-770-f21c1d94a919/judgments.json`), which this phase may not land. The decisions
  above are therefore kept on this page. The first setup's judgment calls J1–J5 still apply as filed.
- **Reuse means reusing bytes.** Each receipt names the jobs that built its archives. The prior producer the brief
  names for the attached archives is `20261211-074705-pr-commons-text-770-pr-770-attached-test-211fa331`. The domain
  agent should reuse those bytes rather than rebuild them, and should record a rebuild and its reason if one is
  needed, as the brief asks.

- **The `## Setup record` section is left to the queue.** This setup ran in a narrowed worker checkout (view
  `single-character`, `assisted-assets`). Its sparse patterns hide the reused batch's files: they are in the commit
  but not on disk (`verification/batches/pr-commons-text-770-f21c1d94a919{,-pin,-proof}.json` and their history),
  and so are the first brief's routing copy. I ran `python3 jobs/setup.py record
  verification/setups/pr-commons-text-770-f21c1d94a919/request.json --into` this page, with this assessment's own
  routing index. It took the routing index through `ITL_SETUP_ROUTING_INDEX`:
  `llm-dlc/loops/pr-commons-text-770-044564c8d5a3-brief.routing.json`, SHA-256 `5759d533…`. That copy differs from
  the first brief's (`2847d155…`) only in the classifier's `implementationSha256`; its positions, rows and decision
  are the same. Without that index, `record` refused. With it, `record` found no pin map, so it reported "Nothing
  ready" and listed the pin as withheld. The cause is the view, not the setup: the first setup's record shows all
  three receipts ready, and the three receipt files are on disk here. This is the failure `llm-dlc/tools/worker_view.py`
  describes ("a reused setup's record could not be written from the narrowed checkout"). I did not widen the sparse
  checkout to get past it, because that would breach the view's boundary. I did not commit the wrong section or its
  `member-setup.*` files, because the queue writes a setup record (`brief_queue.write_setup_record`, from a whole
  checkout, for this assessment's comparison) only when this page holds none.

## What waits for the user

A person or the watcher must write this page's `## Setup record` from a whole checkout, with
`ITL_SETUP_COMPARISON` set to this assessment's `comparison.json` and `ITL_SETUP_ROUTING_INDEX` set to this brief's
routing copy (or from a checkout that holds the first brief's copy):
`python3 jobs/setup.py record verification/setups/pr-commons-text-770-f21c1d94a919/request.json --into llm-dlc/loops/pr-commons-text-770-044564c8d5a3-brief-setup.md`.
The watcher should also know that shared `jobs/case_task.py` now has another digest (`b2e9b243…`) than the one
the reused request's template tasks were filed with (`b1168c7e…`). The receipts were made with the older template;
whether the proof stage still accepts them is not for this setup to decide.

## Continued: the record still owed (2026-12-11)

The queue continued this setup because the page has no `## Setup record` (`run_record.setup_record_owed` reads it in
this checkout before the landing). The queue's own `write_setup_record` would write it from a whole checkout, but it
runs only after the landing, so the setup and the queue each wait for the other.

- **What I could not do: write a true record from this checkout.** I ran `record` again, into a scratch copy of this
  page, with this brief's routing index. It still says *Nothing ready*, with the pin withheld because "the batch
  pr-commons-text-770-f21c1d94a919-pin has no map here". `jobs/batch.py` `read_map` reads batch maps from disk
  alone, and the view hides them. `llm-dlc/tools/worker_view.py` `hidden()` hides a batch map that changed after the
  view's snapshot unless its name is this entry's own. The reused request's maps are named for the first
  assessment's entry (`pr-commons-text-770-f21c1d94a919`), so they are hidden, while `verification/setups/` and the
  receipts are shown. That record would tell the domain agent the setup is empty, and once the page held it, the
  queue would never write the right one. So I did not commit it, and I deleted the `member-setup.*` files it wrote. I did not widen the
  checkout, and I did not read the hidden maps another way, such as `jj file show` or an export.
- **What I left instead: a proposal for the integration writer:**
  `verification/projects/apache/commons-text/770/52c1e545be7c0c0fad766e4133a055706f4a222d-14657580972a27e504d08c1057699aaa31e0e6bc/assessments/single-character/proposals/4fec842a6ade8046141f08bfd6bda9fb17b26c89084190ad413f528d1b37c898/`
  (`proof-line-patch/v1`, base `0b97db2aa638`, one file: `llm-dlc/tools/worker_view.py`). It treats the
  batch and pin-batch maps of a setup request that the comparison reuses (`setup.created: false`) as the worker's own,
  so a narrowed view shows them. The first assessment's `-proof` batch stays hidden. The patch parses. I did not run it or
  its tests: this phase runs none, and a view made from it is the only real test. It cannot help this checkout, whose
  view was made before it.
- **The setup itself is unchanged:** all three tasks are ready by their receipts and nothing is withheld, as the first
  setup's record (`verification/setups/pr-commons-text-770-f21c1d94a919/setup-record.md`) shows. Only the rendering
  of that fact on this page is missing.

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
