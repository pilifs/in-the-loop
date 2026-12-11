# Setup of pr-jackson-core-1772-599cbe6511f8 (Jackson Core #1772, empty-builder assessment)

The brief is `verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder/pr-jackson-core-1772-599cbe6511f8-brief.md`.

## What was asked

This is a later assessment of a comparison already set up. Its comparison record names the existing request
`verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, case `pr-1772`, with `setup.created: false`,
and the brief's technical notes say to reuse its `caller-runtime` receipt. So no new request was written. The
request is read for this assessment as it is filed, on the same immutable pair: parent
`8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`.

The plan (`plan.json` beside this assessment's comparison) names one task, `caller-runtime`. It is the route's
`setupTask` and the task of all three roles (`compile`, `observation`, `checker`). Each role asks for a JDK 21,
`compatible`. `expand` lists that task among what the request has (`planTasksItLacks: []`). Beyond the request as
filed, its only addition is the `checker` role's pin, which is the same task and JDK as the other two roles.

## What was decided

- No new request, pin or task job. The reused request's three receipts (`landed-tests` at `tests-run`,
  `rebuilt-inputs` and `caller-runtime` at `builds`) are ready, and the record below holds them to this plan.
- `expand` updated the request's `templateSha256` for `jobs/case_task.py`, which has changed since the first setup.
  That edit was reverted: a later assessment may not land changes to the reused request's folder, and the receipts
  are bound to the step that actually ran.
- Routing index: this brief's own copy, `llm-dlc/loops/pr-jackson-core-1772-599cbe6511f8-brief.routing.json`
  (SHA-256 `430c6d664b00a6cfd82fde596a7e274464a75eb56670335474627f96b1db3111`), is an aggregate with one position.
  It covers this pair, with the decision `build-proof`, so it is not focused and needs no `routingSubject`. Its bytes
  differ from the index the reused request pins (`llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.routing.json`,
  `73f2be9f…`), but the decision and the executable row are the same: `subject-717b9bb83eab` (shipped runtime,
  `ByteArrayBuilder.java`), which `caller-runtime` serves. The reused request cannot be edited from this phase, so
  its `routingIndex` stays as its own setup recorded it. This run was given no routing index (its `watch.json` has
  no `setup.routingIndex`).
- The reused receipts meet the plan. `caller-runtime` is `ready` at `builds` by receipt `42a687ba234e…`. It holds each
  side's original root jackson-core JAR and its kept runtime closure, both built on JDK 21.0.13+9 (Temurin), which
  is "compatible 21" for all three roles. `landed-tests` is `ready` at `tests-run` by `a610eaca6311…`, with 13 tests
  executed. Both rest on the rebuilt jackson-base/jackson-bom 3.3.0-SNAPSHOT (jackson-bom `204a5f43…`), which is a
  reconstruction. The `checker` role is the same task and JDK as the other two roles, so nothing new is asked.
- Judgment calls are recorded here in prose, not with `setup.py judge`: that command writes into the reused
  request's folder (`judgments.json`), which this phase may not land. The record's judgment section therefore
  shows the first setup's J1–J5, all of which still apply to this pair.

## Why this page has no `## Setup record` section yet

`python3 jobs/setup.py record verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into` this page
fails in this worker's narrowed checkout (exit 2). The first time it said: "the setup request's routing index
llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.routing.json is not in this checkout, and the copy beside this
assessment's brief (...599cbe6511f8-brief.routing.json) holds other bytes than the request pins".

A diagnostic run wrote to a scratch page outside the checkout and was not kept. It was handed this brief's own
index, and it found the next gap: "the batch pr-jackson-core-1772-bce355eb3961-pin has no map here". The reused
batch's maps (`verification/batches/pr-jackson-core-1772-bce355eb3961*.json`) are in the commit but outside this
worker's sparse view.

This worker's checkout is narrowed by its view (`empty-builder`, mode `assisted-assets`). The narrowing hides every
record added after the view's snapshot. That includes the reused setup's own batch maps, its jobs, its results and
the first brief's routing index, all written on 2026-12-11 from 07:45 onwards. `llm-dlc/tools/worker_view.py` names
this failure in its docstring ("a reused setup's record could not be written from the narrowed checkout").

The queue's full checkout holds all of those files, and the routing index there has the pinned digest `73f2be9f…`.
The section is the tool's to write, never by hand, and the worker view and the routing index the run is given are
the watcher's. So neither was changed here.

For the watcher, either of these writes the section:

- From the full checkout:
  `ITL_SETUP_COMPARISON=verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder/comparison.json python3 jobs/setup.py record verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into llm-dlc/loops/pr-jackson-core-1772-599cbe6511f8-brief-setup.md`.
  This is what `write_setup_record` in `llm-dlc/tools/brief_queue.py` runs at the notes step. It also writes
  `member-setup.json` and `member-setup.md` in the assessment folder.
- Land this phase as it is (`brief_queue.py next --finish`). The notes step then has the tool write the record from
  the full checkout. Without that, `phase_rules.setup_owes` reads the missing section from this checkout and
  continues this run up to `OWED_LIMIT` (2) times, and a continuation cannot write it either.

Expected content: the diagnostic run above saw only what this view hides. On the receipts and the first setup's
record, all three tasks are ready and nothing is withheld. The plan's one task, `caller-runtime`, is ready under
its own name for the route and for the `compile`, `observation` and `checker` roles, on JDK 21.0.13+9 (needed: 21,
compatible).

Product signals, for the integration writer, not acted on here:

- On a reused request, `setup.py expand` rewrote the request's `templateSha256`, because `jobs/case_task.py` has
  changed since the receipts were made. The reused request's folder is one this phase may not land.
- `setup.py judge` writes into the reused request's folder too, so a later assessment's setup cannot record a
  judgment call the tools read.

## Continuation after the missing record

The queue continued this run once because the page had no `## Setup record` section. I checked the brief again
(unchanged) and the assessment's folder, which holds no `setup-stop.json` and no `handoff.json`. No job came
back for this phase, which submitted none. `python3 jobs/setup.py record
verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into
llm-dlc/loops/pr-jackson-core-1772-599cbe6511f8-brief-setup.md` was refused again with exit 2, in the same words
quoted above. The run's environment gives no routing index (only `ITL_PROOF_SCOPE`), and the view still hides the
first brief's index. Nothing about the inputs has changed. One more continuation would run into the same refusal.
The section can be written only from the full checkout, by the queue's notes step when this phase lands or by the
command above.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1772: landed-tests at `tests-run` (parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`), https://github.com/fasterxml/jackson-core/pull/1772
- pr-1772: rebuilt-inputs at `builds` (parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`), https://github.com/fasterxml/jackson-core/pull/1772
- pr-1772: caller-runtime at `builds` (parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`), https://github.com/fasterxml/jackson-core/pull/1772
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1772-bce355eb3961/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- pr-1772: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json` (1 fetch run and 1 offline run(s), 13 test(s) executed). Lock entries: `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@8059e7453b3bb578ac48d3ea7e20d786fce2294e`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-074556-pr-jackson-core-1772-pr-1772-landed-tests-4eb29130`: passed.
- pr-1772: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/dab9ccad20083162a7e1adf34d21bb8b8c26dd75d096b73767956083ad7af0dc.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@204a5f43292dd0405aaad0955fbc8be80ef6dfe3`, `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@8059e7453b3bb578ac48d3ea7e20d786fce2294e`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-074556-pr-jackson-core-1772-pr-1772-rebuilt-inpu-64983fb7`: passed.
- pr-1772: caller-runtime at `builds`, by receipt `verification/readiness/receipts/42a687ba234e88312c23d0286d9c0d67fe8f59b19a48313651d6a53f8b9e9ce0.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@8059e7453b3bb578ac48d3ea7e20d786fce2294e`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-074556-pr-jackson-core-1772-pr-1772-caller-runti-36a4967c`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1772: Kept the Proof Workflow's request and immutable pair (parent 8059e7453b3bb578ac48d3ea7e20d786fce2294e, fix 7dafcba852a8d331cb9dc51dd644a05189fb06da), with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By setup agent of llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.md (Claude Opus 5.5): That mirror holds both pins by their commit ids (read with git cat-file), so the pin job clones nothing for jackson-core; the brief names the same correction from #1775. The submitted head fb21d574 is not needed: the comparison records that the complete PR patch matches the single-parent landing
- J2. pr-1772: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven on this machine's JDK 21.0.13+9 (the build profile's JDK 21 and the plan's compatible version 21 for the compile and observation roles), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's) By setup agent of llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.md (Claude Opus 5.5): The same configuration readied Jackson Core #1693, #1698, #1775 and #1825 on this machine; both pins here are the single-module Maven build of tools.jackson.core:jackson-core 3.3.0-SNAPSHOT, and the landing changes three files of the root module only (ByteArrayBuilder.java, ByteArrayBuilderTest.java, release-notes/VERSION), so no jarModules limit is needed
- J3. pr-1772: Rebuild the parent tools.jackson:jackson-base (with tools.jackson:jackson-bom) at 3.3.0-SNAPSHOT from FasterXML/jackson-bom, branch 3.3, by the one rule (skill step 4), from the start rather than fetching whatever Central's snapshot repository serves under that version By setup agent of llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.md (Claude Opus 5.5): Both pins name that SNAPSHOT parent and no repository on this machine holds it (the S mirror has jackson-base 3.1.x only, as #1775's setup found). jackson-bom 3.3.0 was released 2026-11-07, after the fix (2026-10-13), and Central expires and replaces such snapshots (the profile's note, VF-097 item 12). In the bare mirror both 3.3 and 3.x resolve at the fix's time to 204a5f43 (2026-10-01), stating 3.3.0-SNAPSHOT, so the branch choice does not change the revision; the pin job chooses it by the rule. The parent is then a reconstruction, and every record says so
- J4. pr-1772: routingIndex names llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.routing.json by its SHA-256 (73f2be9f...); no routingSubject By setup agent of llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.md (Claude Opus 5.5): Its one position is this pair with the aggregate decision build-proof, not focused. The executable row the claims Q1-Q8 need is subject-717b9bb83eab (shipped runtime, ByteArrayBuilder.java), which caller-runtime serves for the plan's route, compile and observation roles; the scope rows (release-notes/VERSION, ByteArrayBuilderTest.java) need only the pinned blobs the mirror holds, and the test row's report comes from landed-tests
- J5. pr-1772: Three tasks: landed-tests at tests-run (ByteArrayBuilderTest at the fix and, where the parent's copy runs, at the parent: the template decides), rebuilt-inputs at builds (the parent POMs), and caller-runtime at builds with the runtime closure, written by expand under the name the plan uses for its route and its compile and observation roles. No earlier receipt reused By setup agent of llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.md (Claude Opus 5.5): The claims Q1-Q8 are call outcomes, size() and toByteArray() readbacks from the public ByteArrayBuilder on each side, which need each side's original jackson-core JAR, its ordered runtime closure and a JDK 21, looked up by the plan's task name caller-runtime. The brief asks for the landed regression to be seen to run, which landed-tests gives. #1775's receipts are of another pair (df87d134/4841eca4) and the earlier-work lookup proposes no fixture for these slice histories

### What a domain agent may and may not rely on

**May rely on:**

- pr-1772 landed-tests: ready at `tests-run` by receipt `a610eaca6311`: the task ran through with no network on the base and the bundle the receipt names, and 13 test(s) executed.
- pr-1772 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write a610eaca6311 --module MODULE`), not by hand.
- pr-1772 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1772 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write a610eaca6311 --module MODULE`), not by hand.
- pr-1772 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1772 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1772 rebuilt-inputs: ready at `builds` by receipt `dab9ccad2008`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1772 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 204a5f43292d, committed 2026-10-01T19:48:50+00:00) and kept as the tree 0dc36e0de6b1 (2 file(s)), which the case's other tasks read at their door.
- pr-1772 caller-runtime: ready at `builds` by receipt `42a687ba234e`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1772 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 42a687ba234e --module MODULE`), not by hand.
- pr-1772 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1772 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 42a687ba234e --module MODULE`), not by hand.
- pr-1772 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1772 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.

**May not rely on:**

- pr-1772 landed-tests: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1772 caller-runtime: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `8059e7453b3bb578ac48d3ea7e20d786fce2294e` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `7dafcba852a8d331cb9dc51dd644a05189fb06da` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` of jackson-bom is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` of jackson-bom: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
