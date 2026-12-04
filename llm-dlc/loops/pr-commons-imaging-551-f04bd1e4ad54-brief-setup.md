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
