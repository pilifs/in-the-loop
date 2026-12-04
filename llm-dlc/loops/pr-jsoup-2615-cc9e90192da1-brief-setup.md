# Setup: pr-jsoup-2615-cc9e90192da1

The setup phase of [`pr-jsoup-2615-cc9e90192da1-brief.md`](pr-jsoup-2615-cc9e90192da1-brief.md) (jhy/jsoup#2615,
template fragments, form ownership and EOF), done through `/run-setup`.

## What was asked

One request, the brief's own: [`verification/setups/pr-jsoup-2615-cc9e90192da1/request.json`](../../verification/setups/pr-jsoup-2615-cc9e90192da1/request.json),
case `pr-2615`, its immutable pair unchanged (parent `6d8d487efc573b132df4e12b94f0f0eea1d31451`, fix
`1eb02ea3948ea7bc2aaac4019f615736f266828f`).

- The task template `landed-tests` with `runtime: true`, at the level `tests-run`: each pin's root module built into
  its original `org.jsoup:jsoup:1.24.1-SNAPSHOT` JAR with its resolved runtime scope in order, the JVM identified, and
  the landed `HtmlParserTest` classes run at the fix (and at the parent where its copies run). The plan's compile and
  observation environments both name this task, on JDK 21.
- Tools as `expand` read them from the mirror: Temurin 21.0.13+9 and Maven 3.10.0, both on this machine.
- Resolution from this machine's S-batch Maven mirror first, then Maven Central.
- The routing index `llm-dlc/loops/pr-jsoup-2615-cc9e90192da1-brief.routing.json` (decision `build-proof`) by its
  SHA-256; the task names its subject `subject-edc1f49c109d` (shipped-runtime). The two `scope` rows (CHANGES.md,
  HtmlParserTest.java as pinned source) need no task.

## What was decided

J1 to J3 in [`judgments.json`](../../verification/setups/pr-jsoup-2615-cc9e90192da1/judgments.json): the request's
mirror path corrected to the one this machine holds (`git-mirrors/jsoup.git`; the generated `git-mirrors/jhy/jsoup.git`
does not exist); one runtime landed-tests task on JDK 21; Central and the local mirror only (the POM has no parent
and names no repository).
