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

- pr-2615: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/acac9f076c1a663c3f46aac3eda095c7add1f4dfb1921af7db2ee1dc6e5feb84.json` (1 fetch run and 1 offline run(s), 582 test(s) executed). Lock entries: `revision:jsoup@1eb02ea3948ea7bc2aaac4019f615736f266828f`, `revision:jsoup@6d8d487efc573b132df4e12b94f0f0eea1d31451`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224225-pr-jsoup-2615-cc9e90-pr-2615-landed-tests-02ae750c`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-2615: Kept the generated request and its immutable pair (parent 6d8d487e, fix 1eb02ea3) and corrected only its source mirror to ~/.cache/in-the-loop/git-mirrors/jsoup.git By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): The generated request named ~/.cache/in-the-loop/git-mirrors/jhy/jsoup.git, which does not exist on this machine; the jsoup.git mirror holds both commits by id (read locally with git cat-file) and is the one the fast-follow setup used for #2616 and #2630.
- J2. pr-2615: One task, the landed-tests template with runtime: true, at tests-run; the plan's compile and observation environments both name it, on JDK 21 (Temurin 21.0.13+9) and Maven 3.10.0, as expand read them; the task carries routingSubject subject-edc1f49c109d (shipped-runtime, build-proof) By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): The brief asks for a landed-tests receipt with runtime: true for the root module, both original artifacts (org.jsoup:jsoup:1.24.1-SNAPSHOT), classpath order and the resolved JVM identity, and plan.json's environments compile/observation both use task landed-tests at version 21. The other two routing rows (CHANGES.md, HtmlParserTest.java) are scope rows read from pinned source and need no setup task. The six landed tests in HtmlParserTest must be seen to run at the fix, and at the parent where its copies run.
- J3. pr-2615: Resolve from this machine's S-batch Maven mirror first, then Maven Central only; no snapshot repository By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): jsoup's root POM builds a single module from released plugins and dependencies; the fast-follow setup's #2616 receipt, at the overlapping revision 1eb02ea3 as its parent, resolved from the same two sources. The version 1.24.1-SNAPSHOT is the artifact the build itself makes, not an input.
- J4. pr-2615: Receipt acac9f076c1a (tests-run, ready, one round, offline proof passed) is enough for the brief's twelve runtime claims; setup stops here with nothing withheld and no fallback By setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): The brief asks for the original root Maven JAR org.jsoup:jsoup:1.24.1-SNAPSHOT at each pin, its ordered runtime classpath and the JVM identity on JDK 21, and the six landed HtmlParserTest tests. The receipt holds both: at the fix 294 HtmlParserTest tests ran with 0 failures, at the parent its own copy ran 288 with 0 failures, and the fix's test class transplanted onto the parent fails exactly the six landed tests (deeplyNestedTemplatesCloseAtEof, formEndInTemplateFragmentUsesScope, formInTableUsesTemplateRules, formsInTemplateFragmentIgnoreFormPointer, nestedTemplatesCloseAtEof, tableModeEofClosesTemplate). Each pin's runtime scope is its own jsoup-1.24.1-SNAPSHOT.jar plus com.google.re2j:re2j:1.8 (no siblings), built and tested on Temurin 21.0.13+9-LTS (Eclipse Adoptium, digest-verified read). The caller's class path is taken from the receipt with jobs/classpath.py write RECEIPT --module . (the -examples.jar beside it is not the root JAR). No source outside the list was fetched (unlisted: none), so nothing waits for the user.

### What a domain agent may and may not rely on

**May rely on:**

- pr-2615 landed-tests: ready at `tests-run` by receipt `acac9f076c1a`: the task ran through with no network on the base and the bundle the receipt names, and 582 test(s) executed.
- pr-2615 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write acac9f076c1a --module MODULE`), not by hand.
- pr-2615 landed-tests: the job's build of the fix is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-2615 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write acac9f076c1a --module MODULE`), not by hand.
- pr-2615 landed-tests: the job's build of the parent is bound to the build its resolution proved: 2 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-2615: Receipt acac9f076c1a (tests-run, ready, one round, offline proof passed) is enough for the brief's twelve runtime claims; setup stops here with nothing withheld and no fallback (setup agent of pr-jsoup-2615-cc9e90192da1-brief (Claude Opus 5.5): The brief asks for the original root Maven JAR org.jsoup:jsoup:1.24.1-SNAPSHOT at each pin, its ordered runtime classpath and the JVM identity on JDK 21, and the six landed HtmlParserTest tests. The receipt holds both: at the fix 294 HtmlParserTest tests ran with 0 failures, at the parent its own copy ran 288 with 0 failures, and the fix's test class transplanted onto the parent fails exactly the six landed tests (deeplyNestedTemplatesCloseAtEof, formEndInTemplateFragmentUsesScope, formInTableUsesTemplateRules, formsInTemplateFragmentIgnoreFormPointer, nestedTemplatesCloseAtEof, tableModeEofClosesTemplate). Each pin's runtime scope is its own jsoup-1.24.1-SNAPSHOT.jar plus com.google.re2j:re2j:1.8 (no siblings), built and tested on Temurin 21.0.13+9-LTS (Eclipse Adoptium, digest-verified read). The caller's class path is taken from the receipt with jobs/classpath.py write RECEIPT --module . (the -examples.jar beside it is not the root JAR). No source outside the list was fetched (unlisted: none), so nothing waits for the user.)

**May not rely on:**

- revision `6d8d487efc573b132df4e12b94f0f0eea1d31451` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `1eb02ea3948ea7bc2aaac4019f615736f266828f` of jsoup is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
