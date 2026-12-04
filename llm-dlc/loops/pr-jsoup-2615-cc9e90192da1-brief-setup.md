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

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jsoup-2615-cc9e90192da1/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-2615: landed-tests at `tests-run` (parent `6d8d487efc573b132df4e12b94f0f0eea1d31451`, fix `1eb02ea3948ea7bc2aaac4019f615736f266828f`), https://github.com/jhy/jsoup/pull/2615
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-jsoup-2615-cc9e90192da1/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jsoup-2615-cc9e90192da1/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- pr-2615: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- J1. pr-2615: Kept the generated request and its immutable pair (parent 6d8d487e, fix 1eb02ea3) and corrected only its source mirror to ~/.cache/in-the-loop/git-mirrors/jsoup.git By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): The generated request named ~/.cache/in-the-loop/git-mirrors/jhy/jsoup.git, which does not exist on this machine; the jsoup.git mirror holds both commits by id (read locally with git cat-file) and is the one the fast-follow setup used for #2616 and #2630.
- J2. pr-2615: One task, the landed-tests template with runtime: true, at tests-run; the plan's compile and observation environments both name it, on JDK 21 (Temurin 21.0.13+9) and Maven 3.10.0, as expand read them; the task carries routingSubject subject-edc1f49c109d (shipped-runtime, build-proof) By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): The brief asks for a landed-tests receipt with runtime: true for the root module, both original artifacts (org.jsoup:jsoup:1.24.1-SNAPSHOT), classpath order and the resolved JVM identity, and plan.json's environments compile/observation both use task landed-tests at version 21. The other two routing rows (CHANGES.md, HtmlParserTest.java) are scope rows read from pinned source and need no setup task. The six landed tests in HtmlParserTest must be seen to run at the fix, and at the parent where its copies run.
- J3. pr-2615: Resolve from this machine's S-batch Maven mirror first, then Maven Central only; no snapshot repository By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): jsoup's root POM builds a single module from released plugins and dependencies; the fast-follow setup's #2616 receipt, at the overlapping revision 1eb02ea3 as its parent, resolved from the same two sources. The version 1.24.1-SNAPSHOT is the artifact the build itself makes, not an input.

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- pr-2615 landed-tests: no readiness yet (not resolved yet).
- revision `6d8d487efc573b132df4e12b94f0f0eea1d31451` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `1eb02ea3948ea7bc2aaac4019f615736f266828f` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
