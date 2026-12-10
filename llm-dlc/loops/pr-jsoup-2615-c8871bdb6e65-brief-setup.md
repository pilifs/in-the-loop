# Setup of pr-jsoup-2615-c8871bdb6e65-brief (assessment commission05-parser)

Setup agent: Claude Opus 5.5, 2026-12-10, through `/run-setup` (`jobs/setup.py`).

## What was asked

The brief is a directed reassessment of jhy/jsoup#2615 (parent `6d8d487efc573b132df4e12b94f0f0eea1d31451`, fix
`1eb02ea3948ea7bc2aaac4019f615736f266828f`). It names the existing setup request
`verification/setups/pr-jsoup-2615-cc9e90192da1/request.json`, case `pr-2615`. The assessment's comparison record
says the same with `setup.created: false`. So this setup files no new request. It reads that request for this
assessment, as the run-setup page's step 1 says for a request that is reused.

The plan (`assessments/commission05-parser/plan.json`) names one task: `landed-tests`, as `route.setupTask` and as
the task of both roles, `compile` and `observation`. Each role pins Eclipse Adoptium 21.0.13+9-LTS exactly (tree
`254e8d04…`). Each names the original root JAR `jsoup-1.24.1-SNAPSHOT.jar` of each side: parent `364cded8…`, fix
`5099abdb…`.

## What I did and decided

- `setup.py expand` on the reused request, run as this assessment's worker, reports `planTasksItLacks: []`. The
  plan's two JDK pins match the request's `jdk-21.0.13-9-LTS` (`leftAsFiled`). No pin job and no task job were
  needed. Nothing was submitted.
- `expand` did rewrite one value in the reused request: the `templateSha256` of `jobs/case_task.py` (`c098a2b1…` to
  `b1168c7e…`; the template changed after 2026-12-03). I restored the file and committed nothing in
  `verification/setups/pr-jsoup-2615-cc9e90192da1/`, for two reasons. That folder is not this phase's to land. And a
  new template digest would describe another operation than the one receipt `acac9f07…` proved. The receipt is
  reused as filed. The fact that `expand` rewrites a reused request's template digest is a tooling gap, for the
  integration writer: `expand` is meant to write nothing into a reused request.
- Receipt `verification/readiness/receipts/acac9f076c1a663c3f46aac3eda095c7add1f4dfb1921af7db2ee1dc6e5feb84.json`
  is `ready` at `tests-run`. It holds both plan-pinned JAR digests, and the JDK tree digest the plan pins. Its
  record shows 294 `HtmlParserTest` tests at the fix and 288 at the parent, and the fix's class on the parent failing
  exactly the six landed tests. That is enough for every claim of this brief, which uses public calls on in-memory
  strings against the original JARs. No new build stage is missing, so nothing was added. See the judgment calls
  below.
- The routing index: this brief's own `llm-dlc/loops/pr-jsoup-2615-c8871bdb6e65-brief.routing.json` (SHA-256
  `2d9152a7…`) has other bytes than the index the reused request pins
  (`llm-dlc/loops/pr-jsoup-2615-cc9e90192da1-brief.routing.json`, `eb4afc50…`). That index is in this checkout, and
  the request stands under it. Both agree on the one runtime row the task serves, `subject-edc1f49c109d`
  (shipped-runtime, build-proof). The request is not rewritten to name the new index, because its folder is not
  this phase's to land. See K2 below.

## This assessment's judgment calls (not in the generated record)

`setup.py judge` writes `judgments.json` and a file under `judgment-events/` inside the reused request's folder
(`verification/setups/pr-jsoup-2615-cc9e90192da1/`). This phase may not land that folder: its comparison says
`setup.created: false`, and the landing's list of permitted files has no setup folder. Recording a call with `judge`
would make the whole landing refuse. So the calls below are this page's own text. The generated section lists J1–J4
of the first setup, unchanged. That `judge` has nowhere to write for a reused request is a tooling gap, for the
integration writer, beside the `expand` gap above.

- K1. pr-2615: reuse receipt `acac9f07…` (`landed-tests`, `tests-run`, ready) as filed for all three of the plan's
  uses of `landed-tests`. No pin again, no new task, no fallback. *Why:* `expand` lists no plan task the request
  lacks, and `record` reports the plan complete. The receipt's archive rows carry the exact JAR digests the plan's
  roles pin: parent `364cded82bae…`, fix `5099abdb8292…`. Those match
  `verification/experiments/first-attempt-evidence-hardening/inputs/jsoup-2615.json`. Its JDK read is the tree the
  plan pins: `254e8d049c51…`, Temurin 21.0.13+9-LTS. The brief's twelve rows are public calls on in-memory strings
  against those original JARs, with `re2j` 1.8 second on the class path. The receipt keeps that runtime closure.
  Nothing the brief asks needs another build stage. (Rely: may.)
- K2. pr-2615: leave the reused request under its own routing index (`pr-jsoup-2615-cc9e90192da1-brief.routing.json`,
  `eb4afc50…`) and don't write this brief's index (`2d9152a7…`) into it. *Why:* the folder is not this phase's to
  land. The old index is in the checkout, so `record` reads the request under it. Both indexes list the same three
  subjects, and the one task serves the same runtime subject `subject-edc1f49c109d`. (Rely: may, for the task's
  routing; the frozen classification of this brief is the one in its own routing file.)
- K3. Stop here: setup is complete. *Why:* nothing is withheld, nothing was fetched from a source outside the list,
  and no job was submitted, so nothing waits for the user or the runner.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jsoup-2615-cc9e90192da1/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-2615: landed-tests at `tests-run` (parent `6d8d487efc573b132df4e12b94f0f0eea1d31451`, fix `1eb02ea3948ea7bc2aaac4019f615736f266828f`), https://github.com/jhy/jsoup/pull/2615
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-jsoup-2615-cc9e90192da1/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jsoup-2615-cc9e90192da1/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-2615: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/acac9f076c1a663c3f46aac3eda095c7add1f4dfb1921af7db2ee1dc6e5feb84.json` (1 fetch run and 1 offline run(s), 582 test(s) executed). Lock entries: `revision:jsoup@1eb02ea3948ea7bc2aaac4019f615736f266828f`, `revision:jsoup@6d8d487efc573b132df4e12b94f0f0eea1d31451`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-224225-pr-jsoup-2615-cc9e90-pr-2615-landed-tests-02ae750c`: passed.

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

- revision `6d8d487efc573b132df4e12b94f0f0eea1d31451` of jsoup is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `1eb02ea3948ea7bc2aaac4019f615736f266828f` of jsoup is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
