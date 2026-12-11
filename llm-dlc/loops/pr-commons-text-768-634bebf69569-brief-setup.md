# Setup of pr-commons-text-768-634bebf69569 (recording-matcher)

Brief: `verification/projects/apache/commons-text/768/a6cbba814422a06a0366468b2346f52aaacf8f3d-81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81/assessments/recording-matcher/pr-commons-text-768-634bebf69569-brief.md`.

## What was asked and decided

- This assessment's comparison record names the existing setup request
  `verification/setups/pr-commons-text-768-6142adec02c9/request.json`, case `pr-768`, with `setup.created: false`.
  As the brief's technical notes say, that request and its immutable pair (parent `a6cbba814422`, fix
  `81de4f7a7c7d`) are used as they are: no new request, pin or task job was written.
- The plan beside this assessment names two tasks: `attached-test-jar` (the route's `setupTask` and the `compile`
  role) and `caller-runtime` (the `observation` and `checker` roles), each pinned to a compatible JDK 21. The
  reused request already has both tasks under those names, ready at `builds` on Temurin 21.0.13, plus
  `landed-tests` at `tests-run`. `expand` reports no plan task the request lacks.
- `expand` printed this plan's pins as `leftAsFiled`, which is expected for a reused request. It also rewrote one
  `templateSha256` in the reused request because `jobs/case_task.py` has changed since. That edit was
  restored and not committed: this phase may not land the reused request's folder. Whether the existing receipts
  still count is read by `record` below.
- Routing: this brief's sibling `llm-dlc/loops/pr-commons-text-768-634bebf69569-brief.routing.json` has SHA-256
  `b4234f3af85754b1fec89a768fb4d1a428cd470af77e868b8e06f6778a1162e3`, with frozen decision digest `be1c8efa2fb9...`.
  It covers subject `subject-35d5acf78d59` (shipped runtime, served by `caller-runtime`) and `subject-a01f163e392e`
  (published test tooling, served by `attached-test-jar`). The reused request's `routingIndex` names the first
  brief's routing file. It cannot be edited from this phase, so the sibling's path and digest are recorded here
  and in a judgment call.

## Decisions (not on the request's judgment list)

`setup.py judge` writes into the reused request's folder, which this phase may not land (its scope names no setup
folder), so the call below is kept here and its files were restored, not landed:

- pr-768: reuse the setup request as filed for this assessment. No new pin, task or job. The plan's tasks are
  `attached-test-jar` (route and `compile` role) and `caller-runtime` (`observation` and `checker`). They are
  served under the plan's own names by the receipts the reused setup's record lists:
  `bc39f23399165bbbfa2ddc052fb35bcd6e50bd10148643dc0ae7f535ab631aaf` and
  `46e359015d6289ca1d039ebbb3798bcf0a297068a5b0e78ec723baf8531fc01c`, both `ready` at `builds` on Temurin 21.0.13.
  That meets the plan's compatible-21 pins. `landed-tests` is ready at `tests-run`
  (`5d25dcc988e8dfe4d49c2d510bb5005938fe3df18ca91fbf8a11f079199710fa`, 4 tests executed at the fix). Why: the
  comparison record names the request with `setup.created: false`, the brief says to use it, and `expand` finds no
  plan task it lacks. Nothing for this brief (claims 768.1-768.11) needs a task beyond those three.

## Setup record not written from this checkout

`python3 jobs/setup.py record ... --into` cannot give a true record from this worker's narrowed checkout. It
needs two things the view hides:

1. The reused setup's batch maps, `verification/batches/pr-commons-text-768-6142adec02c9.json` and `-pin.json`.
   The tool composes the input lock from them. Without them it writes "Nothing ready" and withholds "the pin", while
   the three receipts above are present and `ready` here.
2. The request's routing index, `llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.routing.json`
   (SHA-256 `315ba220ea5c...`). This run's watch state was given no routing index, and this brief's own sibling has
   other bytes (`b4234f3af857...`, the same decision digest `be1c8efa2fb9...`).

`llm-dlc/tools/worker_view.py` names this as a known failure of narrowed views ("a reused setup's record could not
be written from the narrowed checkout"). So the misleading section and the `member-setup.json`/`.md` it wrote
were not committed. The record should be written from the whole line, where both files are present. This is what
`brief_queue.write_setup_record` runs:

    ITL_SETUP_COMPARISON=verification/projects/apache/commons-text/768/a6cbba814422a06a0366468b2346f52aaacf8f3d-81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81/assessments/recording-matcher/comparison.json \
      python3 jobs/setup.py record verification/setups/pr-commons-text-768-6142adec02c9/request.json \
      --into llm-dlc/loops/pr-commons-text-768-634bebf69569-brief-setup.md

### Second cycle (2026-12-11)

The run was continued with the checkout unchanged. No setup job of this assessment was pending, and none had come
back: none was submitted, because the reused receipts serve the plan. `setup.py check` on the request passes.
`setup.py record ... --into` is refused again before it writes anything (exit 2): the request's routing index is not
in this checkout, and this brief's sibling holds other bytes. The run's watch state still gives no routing index.
The three batch maps (`pr-commons-text-768-6142adec02c9{,-pin,-proof}.json`) and the first brief's files are in this
line's tree but outside the workspace's sparse patterns.

Decision: this setup does not widen its own sparse checkout or copy the hidden files out of the tree to satisfy
`record`. The narrowing is the `assisted-assets` view's boundary (`worker_view.py`, "WHAT ITS CHECKOUT HIDES"), so
moving it is for the watcher or a person to decide. The record is owed from the whole line, with the command above,
or from this workspace once its view is widened. Until then setup is not complete.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-text-768-6142adec02c9/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-768: landed-tests at `tests-run` (parent `a6cbba814422a06a0366468b2346f52aaacf8f3d`, fix `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`), https://github.com/apache/commons-text/pull/768
- pr-768: caller-runtime at `builds` (parent `a6cbba814422a06a0366468b2346f52aaacf8f3d`, fix `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`), https://github.com/apache/commons-text/pull/768
- pr-768: attached-test-jar at `builds` (parent `a6cbba814422a06a0366468b2346f52aaacf8f3d`, fix `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`), https://github.com/apache/commons-text/pull/768
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-commons-text-768-6142adec02c9/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-text-768-6142adec02c9/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-768: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/5d25dcc988e8dfe4d49c2d510bb5005938fe3df18ca91fbf8a11f079199710fa.json` (1 fetch run and 1 offline run(s), 4 test(s) executed). Lock entries: `revision:commons-text@81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`, `revision:commons-text@a6cbba814422a06a0366468b2346f52aaacf8f3d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-111155-pr-commons-text-768-pr-768-landed-tests-195f852b`: passed.
- pr-768: caller-runtime at `builds`, by receipt `verification/readiness/receipts/46e359015d6289ca1d039ebbb3798bcf0a297068a5b0e78ec723baf8531fc01c.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-text@81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`, `revision:commons-text@a6cbba814422a06a0366468b2346f52aaacf8f3d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-111155-pr-commons-text-768-pr-768-caller-runtim-2f639b3c`: passed.
- pr-768: attached-test-jar at `builds`, by receipt `verification/readiness/receipts/bc39f23399165bbbfa2ddc052fb35bcd6e50bd10148643dc0ae7f535ab631aaf.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-text@81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81`, `revision:commons-text@a6cbba814422a06a0366468b2346f52aaacf8f3d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261211-111155-pr-commons-text-768-pr-768-attached-test-a596572e`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-768: Keep the Proof Workflow's request and immutable pair (parent a6cbba814422, fix 81de4f7a7c7d) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-text.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-text.git; routingIndex names llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.routing.json by its SHA-256 (315ba220ea5c...). By setup agent of llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md (Claude Opus 5.5): The path the generated request named does not exist here; the existing mirror holds both pins as commits (the same mirror the #770 setup and the merge-intake-hardening-trees text-768 row pinned from), so the revisions are unchanged. The routing file is the brief's .routing.json sibling; the comparison folder's routing.json is a different rendering (digest be1c8efa2fb9..., named in the brief as its decision digest).
- J2. pr-768: Three tasks: landed-tests at tests-run (the task template, runtime closure kept), caller-runtime at builds (the template step on the same spec under the plan's route/observation/checker name, routing subject subject-35d5acf78d59), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile task, routing subject subject-a01f163e392e), replacing the template step expand first wrote under that name. By setup agent of llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md (Claude Opus 5.5): The landing changes StringMatcher.java and adds StringMatcherTest.java, which the parent lacks, so the template runs the landed test class at the fix and builds the parent only: the landed regression seen to run on the landed code (the parent cannot run a class it does not have; its absence there is claim 768.5's parent expectation). 768.1-768.4 and the formal attempt need each pin's original main JAR and ordered runtime closure (commons-lang3) on JDK 21, which caller-runtime's inventory gives. The template keeps no -tests.jar, so 768.5-768.6's original tests classifier, its members and the test class path a consumer needs to load and invoke StringMatcherTest (JUnit Jupiter among the test-scope dependencies) come from the #770 step, unchanged but for the case; it packages each pin's own test tree (no overlay) and decides no claim.
- J3. pr-768: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 release, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. By setup agent of llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md (Claude Opus 5.5): The plan pins feature 21 (compatible) for compile, observation and checker; expand found 21.0.13 on this machine. There is no commons-text build profile; the pinned POM's parent is commons-parent 104, the same as at #770, where this configuration became ready in one round. Central is the project's own repository for its releases and commons-parent; no unlisted source is named.
- J4. pr-768: No earlier receipt or fixture reused for setup. By setup agent of llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no prior matcher observation or shared fixture; the text-768 row of merge-intake-hardening-trees supplies the same pins but no prepared task, the #770 receipts are at other revisions, and examples 308 and 349 concern other APIs. Only the #770 step script is reused, adapted to these pins.
- J5. pr-768: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt 5d25dcc988e8) for the build and the landed regression; caller-runtime at builds (46e359015d62) for 768.1-768.4 and the formal attempt, each pin's original main JAR and its runtime scope (commons-lang3 3.20.0) on JDK 21.0.13; attached-test-jar at builds (bc39f2339916) for 768.5-768.6, each pin's own commons-text-1.15.1-SNAPSHOT-tests.jar and main JAR with member inventories (staged tests/ and main/ per row of artifacts-SIDE.json) and the ordered 32-entry test class path, the same on both sides (commons-lang3 3.20.0 first, JUnit Jupiter 5.14.4). No fallback, no released input and no further task. By setup agent of llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md (Claude Opus 5.5): All three resolutions ran through offline behind the closed door, fetching nothing outside the two named sources, and each task job then passed on the prepared inputs (landed-tests: 4 tests executed at the fix; the parent side is build-only because StringMatcherTest is absent there). The fix's tests JAR holds org/apache/commons/text/matcher/StringMatcherTest.class (0eae418b8263...) and its nested StringMatcherTest$RecordingMatcher.class (256cf2750c9f...); the parent's holds neither, which is what 768.5 predicts and is the domain agent's to observe. Both tests JARs hold org/apache/commons/text/matcher/StringMatcherFactoryTest.class with the same bytes (4e3bab32b295...), the control of 768.6. The main JARs differ in StringMatcher.class (fix 5cc91b2b925a..., parent 1b10a539ed16...). Limits to keep: each task built its own JARs, so pair a tests JAR with the main JAR of the same task and side; both revisions are pinned by id alone (signing keys not held).

### What a domain agent may and may not rely on

**May rely on:**

- pr-768 landed-tests: ready at `tests-run` by receipt `5d25dcc988e8`: the task ran through with no network on the base and the bundle the receipt names, and 4 test(s) executed.
- pr-768 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5d25dcc988e8 --module MODULE`), not by hand.
- pr-768 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.13.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-768 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-768 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5d25dcc988e8 --module MODULE`), not by hand.
- pr-768 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-768 caller-runtime: ready at `builds` by receipt `46e359015d62`: the task ran through with no network on the base and the bundle the receipt names.
- pr-768 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 46e359015d62 --module MODULE`), not by hand.
- pr-768 caller-runtime: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.13.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-768 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-768 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 46e359015d62 --module MODULE`), not by hand.
- pr-768 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-768 attached-test-jar: ready at `builds` by receipt `bc39f2339916`: the task ran through with no network on the base and the bundle the receipt names.
- pr-768: Each of the three receipts is enough for the claims it serves, and setup stops here: landed-tests at tests-run (receipt 5d25dcc988e8) for the build and the landed regression; caller-runtime at builds (46e359015d62) for 768.1-768.4 and the formal attempt, each pin's original main JAR and its runtime scope (commons-lang3 3.20.0) on JDK 21.0.13; attached-test-jar at builds (bc39f2339916) for 768.5-768.6, each pin's own commons-text-1.15.1-SNAPSHOT-tests.jar and main JAR with member inventories (staged tests/ and main/ per row of artifacts-SIDE.json) and the ordered 32-entry test class path, the same on both sides (commons-lang3 3.20.0 first, JUnit Jupiter 5.14.4). No fallback, no released input and no further task. (setup agent of llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md (Claude Opus 5.5): All three resolutions ran through offline behind the closed door, fetching nothing outside the two named sources, and each task job then passed on the prepared inputs (landed-tests: 4 tests executed at the fix; the parent side is build-only because StringMatcherTest is absent there). The fix's tests JAR holds org/apache/commons/text/matcher/StringMatcherTest.class (0eae418b8263...) and its nested StringMatcherTest$RecordingMatcher.class (256cf2750c9f...); the parent's holds neither, which is what 768.5 predicts and is the domain agent's to observe. Both tests JARs hold org/apache/commons/text/matcher/StringMatcherFactoryTest.class with the same bytes (4e3bab32b295...), the control of 768.6. The main JARs differ in StringMatcher.class (fix 5cc91b2b925a..., parent 1b10a539ed16...). Limits to keep: each task built its own JARs, so pair a tests JAR with the main JAR of the same task and side; both revisions are pinned by id alone (signing keys not held).)

**May not rely on:**

- pr-768 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- pr-768 caller-runtime: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `a6cbba814422a06a0366468b2346f52aaacf8f3d` of commons-text is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81` of commons-text is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
