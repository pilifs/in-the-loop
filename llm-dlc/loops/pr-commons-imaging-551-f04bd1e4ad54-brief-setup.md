# Setup: pr-commons-imaging-551-f04bd1e4ad54-brief

Setup phase for [the brief](pr-commons-imaging-551-f04bd1e4ad54-brief.md) (Commons Imaging #551: which byte count
`Allocator` enforces and reports for generic arrays and lists, and whether the attached test JAR carries the new
`AllocatorTest`), done with `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-commons-imaging-551-f04bd1e4ad54/request.json`,
case `pr-551`, with its immutable pair (parent `a85663ccd025ffaf487f1e651a6429568eb46d0a`, fix
`ff516035f24a8b791fd612c11e8f7ac613d3e665`) and an empty task list. I kept that request and completed it (J1–J4):

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/commons-imaging.git`. The request had
  named an `apache/` path that does not exist. The mirror holds only example 433's pins, so the pin job fetches
  both #551 pins into it by commit id;
- `routingIndex` names `llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.routing.json` by its SHA-256
  (decision `build-proof`, two subjects);
- three tasks, all on Maven 3.10.0 and Temurin JDK 21.0.13 (the plan's JDK feature 21):
  - `landed-tests` at `tests-run`: the task template, with the runtime closure kept. It runs the landed
    `AllocatorTest` on the fix; the parent has no copy of it, so the template decides the parent side;
  - `caller-runtime` at `builds`: the same template step under the plan's observation task name (subject
    `subject-6228bf3b8855`). It gives each pin's original main JAR and its ordered runtime scope for 551.1–551.8;
  - `attached-test-jar` at `builds`: the plan's compile task (subject `subject-3ff066a3b9a9`, focused /
    artifact-check), with its own step `attached_test_jar.py` beside the request, the #731 step with only the case,
    pins, module name and variable prefix changed. At each pin, with its own test tree, it packages with
    `-DskipTests`, writes the effective POM and the test class path, and records the main JAR and the `tests`
    classifier JAR with their members and SHA-256 in `artifacts-SIDE.json`. This is what 551.9–551.10 read.
- `resolveFrom`: this machine's S-batch Maven mirror, then Maven Central, behind a Maven door.

No earlier receipt was reused: the earlier-work lookup found none for this pair.

## Progress

- Pin job submitted (batch `pr-commons-imaging-551-f04bd1e4ad54-pin`). After it: `expand` (the template needs the
  pins in the mirror), add `caller-runtime`, pin again, `lock`, `tasks`.
- The pin job `20261203-224444-pr-commons-imaging-5-pin-1142da85` passed (its result is recorded on the watcher's
  line). `lock` composed `input-lock.json`: pinned, 5 entries, no problems. `expand` wrote `cases/pr-551.json` and
  the `landed-tests` task and added no tool, so no second pin was needed (J5); `caller-runtime` was then added.
- `tasks` wrote three readiness operations and the manifest; the three jobs are submitted as batch
  `pr-commons-imaging-551-f04bd1e4ad54` (`landed-tests` at `tests-run`, `caller-runtime` and `attached-test-jar`
  at `builds`). After they run: read the receipts, then `setup.py record` writes the `## Setup record` below.
- The batch and its three resolutions ran; their results are recorded on the watcher's line (commit
  `cc1264efe807`). All three receipts are ready, none withheld, no unlisted source: `landed-tests` at `tests-run`
  (2 tests executed at the fix, the parent build-only), `caller-runtime` and `attached-test-jar` at `builds`, each
  with `artifacts-fix.json` and `artifacts-parent.json`. J6 records that these levels suffice. Setup is complete.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-commons-imaging-551-f04bd1e4ad54/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-551: landed-tests at `tests-run` (parent `a85663ccd025ffaf487f1e651a6429568eb46d0a`, fix `ff516035f24a8b791fd612c11e8f7ac613d3e665`), https://github.com/apache/commons-imaging/pull/551
- pr-551: caller-runtime at `builds` (parent `a85663ccd025ffaf487f1e651a6429568eb46d0a`, fix `ff516035f24a8b791fd612c11e8f7ac613d3e665`), https://github.com/apache/commons-imaging/pull/551
- pr-551: attached-test-jar at `builds` (parent `a85663ccd025ffaf487f1e651a6429568eb46d0a`, fix `ff516035f24a8b791fd612c11e8f7ac613d3e665`), https://github.com/apache/commons-imaging/pull/551
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-commons-imaging-551-f04bd1e4ad54/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-commons-imaging-551-f04bd1e4ad54/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-551: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/94c364fd27aeff43e9dbc1b2030bf8187cca0e16faf95e9d577ec64c68fc796f.json` (1 fetch run and 1 offline run(s), 2 test(s) executed). Lock entries: `revision:commons-imaging@a85663ccd025ffaf487f1e651a6429568eb46d0a`, `revision:commons-imaging@ff516035f24a8b791fd612c11e8f7ac613d3e665`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224444-pr-commons-imaging-5-pr-551-landed-tests-85d72682`: recorded-elsewhere.
- pr-551: caller-runtime at `builds`, by receipt `verification/readiness/receipts/f7e3abd51368b3a1cb5e23c50ff0837c339b197dacb2eecfc6ef80ba29721490.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-imaging@a85663ccd025ffaf487f1e651a6429568eb46d0a`, `revision:commons-imaging@ff516035f24a8b791fd612c11e8f7ac613d3e665`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224444-pr-commons-imaging-5-pr-551-caller-runtim-ad13383e`: recorded-elsewhere.
- pr-551: attached-test-jar at `builds`, by receipt `verification/readiness/receipts/2cac701336aad011ba5d5e20e5f986d75c6dfd8a6be5a9168fb69381e8b994d6.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-imaging@a85663ccd025ffaf487f1e651a6429568eb46d0a`, `revision:commons-imaging@ff516035f24a8b791fd612c11e8f7ac613d3e665`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224444-pr-commons-imaging-5-pr-551-attached-test-a01fb04f`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-551: Keep the Proof Workflow's request and immutable pair (parent a85663ccd025, fix ff516035f24a) and point its source at this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/commons-imaging.git in place of ~/.cache/in-the-loop/git-mirrors/apache/commons-imaging.git; routingIndex names llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.routing.json by its SHA-256 (decision build-proof, two subjects). By setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): The path the generated request named does not exist on this machine; the existing mirror is the one example 433 used for this repository. It holds only 433's pins today, so the pin job (pinNetwork fetch) brings both #551 pins into it by commit id from the request's url; the revisions themselves are unchanged.
- J2. pr-551: Three tasks: landed-tests at tests-run (the task template, with the runtime closure kept), caller-runtime at builds (the same template step on the same spec, under the registered plan's observation setupTask name, routing subject subject-6228bf3b8855), and attached-test-jar at builds with its own step attached_test_jar.py beside the request (the plan's compile setupTask, routing subject subject-3ff066a3b9a9, focused / artifact-check). By setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): The landing changes Allocator.java and adds AllocatorTest.java, which the parent lacks, so the template runs the landed class on the landed code and decides the parent side (build-only, or the landed class transplanted). 551.1-551.8 need each pin's original main JAR and ordered runtime closure on JDK 21, which caller-runtime's inventory gives. The template keeps no -tests.jar, so 551.9-551.10's tests classifier and its members come from a step of the setup's own: the #731 step, made ready on the same Maven and JDK for the same plan shape, with only the case, pins, module name and variable prefix changed. It packages each pin's own test tree and decides no claim.
- J3. pr-551: Build configuration: Maven 3.10.0 (sdkman tree) on Temurin JDK 21.0.13 for every task and both pins, the POM's own Java 8 source and target, the project's checks left on; attached-test-jar runs mvn -B -e --no-transfer-progress -DskipTests package, maven-help-plugin 3.5.1:effective-pom and maven-dependency-plugin 3.8.1:build-classpath -DincludeScope=test. Resolve through a Maven door from this machine's S-batch mirror first, then Maven Central. By setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): The plan selects JDK feature 21 for both environments (observation and compile) and this machine holds 21.0.13. There is no commons-imaging build profile; the #731 setup became ready in one round with this configuration on another Commons project with a commons-parent POM. -DskipTests still runs the jar plugin's test-jar goal (only maven.test.skip skips it). Central is the project's own repository for every release and for commons-parent 102.
- J4. pr-551: No earlier receipt or fixture reused for setup. By setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): The brief's earlier-work lookup found no setup receipts, results page or shared fixture for these pins; example 433 (TIFF pixels at other pins) and the #558 setup (a Commons Lang upgrade on another pair, an empty request) supply neither an allocator fixture nor an archive inventory.
- J5. pr-551: After the pin job passed (lock: pinned, 5 entries, no problems), expand wrote the case spec and the landed-tests task; caller-runtime was added as a copy of that task (same steps, spec, outputs and resources) at the level builds, without the template's consumer and test-report promise, with describes.role naming the plan's observation setupTask and routingSubject subject-6228bf3b8855. The pin was not run a second time. By setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): expand added no tool (toolsAdded empty: the request already listed JDK 21.0.13 and Maven 3.10.0) and adding a task changes nothing pinned, so the lock stands for the tasks; setup.py tasks accepted it. caller-runtime follows the #731 setup, whose identical task became ready at builds in one round: its artifacts-SIDE.json give each pin's original main JAR and resolved runtime scope by coordinates and digest, which is what the observation environment of 551.1-551.8 needs; the landed tests' own result stays with landed-tests at tests-run.
- J6. pr-551: The three receipts' levels suffice for the brief's prerequisites, and setup stops here: landed-tests ready at tests-run (2 tests executed: the two landed AllocatorTest Jupiter methods at the fix; the parent side build-only by the template); caller-runtime ready at builds, giving each pin's original main JAR and its kept runtime closure (2 entries) for 551.1-551.8; attached-test-jar ready at builds, giving each pin's main JAR and -tests classifier JAR with members and SHA-256 in artifacts-fix.json and artifacts-parent.json for 551.9-551.10. No fallback, no profile setting and no further task was needed. By setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): The brief's claims are runtime observations of public Allocator calls and lookups in the packaged tests JAR, neither of which needs the project's own tests to run beyond the landed-tests evidence; builds is the level that yields the original jars, closure and classifier inventory, and each receipt shows an offline run that passed on its bundle with no unlisted source and nothing withheld. The parent's tests-run side is build-only because the parent has no AllocatorTest, which the brief already states (551.9 predicts its absence).

### What a domain agent may and may not rely on

**May rely on:**

- pr-551 landed-tests: ready at `tests-run` by receipt `94c364fd27ae`: the task ran through with no network on the base and the bundle the receipt names, and 2 test(s) executed.
- pr-551 landed-tests: at the fix, the runtime closure was kept: .: 2 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 94c364fd27ae --module MODULE`), not by hand.
- pr-551 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-551 landed-tests: at the parent, the runtime closure was kept: .: 2 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 94c364fd27ae --module MODULE`), not by hand.
- pr-551 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-551 caller-runtime: ready at `builds` by receipt `f7e3abd51368`: the task ran through with no network on the base and the bundle the receipt names.
- pr-551 caller-runtime: at the fix, the runtime closure was kept: .: 2 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write f7e3abd51368 --module MODULE`), not by hand.
- pr-551 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-551 caller-runtime: at the parent, the runtime closure was kept: .: 2 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write f7e3abd51368 --module MODULE`), not by hand.
- pr-551 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-551 attached-test-jar: ready at `builds` by receipt `2cac701336aa`: the task ran through with no network on the base and the bundle the receipt names.
- pr-551: After the pin job passed (lock: pinned, 5 entries, no problems), expand wrote the case spec and the landed-tests task; caller-runtime was added as a copy of that task (same steps, spec, outputs and resources) at the level builds, without the template's consumer and test-report promise, with describes.role naming the plan's observation setupTask and routingSubject subject-6228bf3b8855. The pin was not run a second time. (setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): expand added no tool (toolsAdded empty: the request already listed JDK 21.0.13 and Maven 3.10.0) and adding a task changes nothing pinned, so the lock stands for the tasks; setup.py tasks accepted it. caller-runtime follows the #731 setup, whose identical task became ready at builds in one round: its artifacts-SIDE.json give each pin's original main JAR and resolved runtime scope by coordinates and digest, which is what the observation environment of 551.1-551.8 needs; the landed tests' own result stays with landed-tests at tests-run.)
- pr-551: The three receipts' levels suffice for the brief's prerequisites, and setup stops here: landed-tests ready at tests-run (2 tests executed: the two landed AllocatorTest Jupiter methods at the fix; the parent side build-only by the template); caller-runtime ready at builds, giving each pin's original main JAR and its kept runtime closure (2 entries) for 551.1-551.8; attached-test-jar ready at builds, giving each pin's main JAR and -tests classifier JAR with members and SHA-256 in artifacts-fix.json and artifacts-parent.json for 551.9-551.10. No fallback, no profile setting and no further task was needed. (setup agent of llm-dlc/loops/pr-commons-imaging-551-f04bd1e4ad54-brief.md (Claude Opus 5.5): The brief's claims are runtime observations of public Allocator calls and lookups in the packaged tests JAR, neither of which needs the project's own tests to run beyond the landed-tests evidence; builds is the level that yields the original jars, closure and classifier inventory, and each receipt shows an offline run that passed on its bundle with no unlisted source and nothing withheld. The parent's tests-run side is build-only because the parent has no AllocatorTest, which the brief already states (551.9 predicts its absence).)

**May not rely on:**

- pr-551 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- pr-551 caller-runtime: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `a85663ccd025ffaf487f1e651a6429568eb46d0a` of commons-imaging is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `ff516035f24a8b791fd612c11e8f7ac613d3e665` of commons-imaging is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
