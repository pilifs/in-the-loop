# Setup of pr-jackson-core-1772-b7ba8f1855be (Jackson Core #1772, empty-builder-registered assessment)

The brief is `verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder-registered/pr-jackson-core-1772-b7ba8f1855be-brief.md`.

## What was asked

This is a later assessment of a comparison that is already set up. Its comparison record names the existing request
`verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, case `pr-1772`, with `setup.created: false`.
The brief's technical notes name the same request and case. So no new request was written. The request is read for
this assessment on the same immutable pair: parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix
`7dafcba852a8d331cb9dc51dd644a05189fb06da`. The submitted head `fb21d574` is not needed, because the complete PR
patch matches the single-parent landing.

The plan (`plan.json` beside this assessment's comparison) names one task, `caller-runtime`. It is the route's
`setupTask` and the task of all three roles (`compile`, `observation`, `checker`). Each role asks for JDK 21 with
`match: compatible`. `expand` finds that task in the request (`planTasksItLacks: []`). Its only addition beyond the
request as filed is the `checker` role's pin, which names the same task and JDK as the other two roles.

## What was decided

These calls are recorded here in prose, not with `setup.py judge`. That command writes into the reused request's
folder (`judgments.json`, `judgment-events/`), and this phase may not land that folder. The judgment section of the
record below therefore shows the first setup's J1–J5. All five still apply to this pair. One caveat: J4 and J5
speak of the first brief's claims Q1–Q8. This brief's claims are Q1–Q6 and `negative-length-on-empty`.

- **No new request, pin or task job.** The reused request's three receipts are ready, and `record` holds them to
  this plan, which it finds complete (`caller-runtime`: `ready` for `route`, `compile`, `observation`, `checker`):
  - `landed-tests` at `tests-run`, receipt `a610eaca6311…`, with 13 tests executed;
  - `rebuilt-inputs` at `builds`, receipt `dab9ccad2008…`;
  - `caller-runtime` at `builds`, receipt `42a687ba234e…`.
  The jobs that ran on them passed (`verification/results/2026/12/11/20261211-074556-pr-jackson-core-1772-*`).
- **The reused request is left as filed.** `expand` updated the request's `templateSha256` for `jobs/case_task.py`
  (`b1168c7e…` → `b2e9b243…`), because that file has changed since the first setup. I reverted that edit, for two
  reasons. A later assessment may not land changes to the reused request's folder. And the receipts are bound to
  the step that actually ran.
- **The receipts meet the plan's JDK pin and the registered classpath.** `caller-runtime` built each side on
  Temurin 21.0.13+9 (`jdk-21.0.13-9-LTS` in the lock), which meets "compatible 21" for all three roles.
  `jobs/readiness.py entries` reads its two archives in full:
  - fix: `jackson-core-3.3.0-SNAPSHOT.jar`, `e3331ec48cae…`, 278 entries;
  - parent: `jackson-core-3.3.0-SNAPSHOT.jar`, `2116a53417cf…`, 278 entries.

  These are the same digests that this assessment's registered `public/runtime.json` names for `fix/` and `parent/`.
  That file puts `fastdoubleparser-2.0.1.jar` second on each side.
- **The `checker` role needs nothing new.** It names the same task and JDK as `compile` and `observation`. The
  separately compiled predicate, its replays at offsets 0 and 1, and the class digests the brief asks for are the
  domain agent's work, on these receipts.
- **Routing index.** This brief's own copy is `llm-dlc/loops/pr-jackson-core-1772-b7ba8f1855be-brief.routing.json`,
  SHA-256 `430c6d664b00a6cfd82fde596a7e274464a75eb56670335474627f96b1db3111`. It is an aggregate with one position:
  this pair, with the decision digest `39424d62…`, which is `build-proof`. So it is not focused and needs no
  `routingSubject`. The reused request pins the first brief's copy,
  `llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.routing.json` (`73f2be9f…`). That copy is in this checkout,
  and `record` reads it. The two copies have the same input digest and the same decision digest; only the
  classifier's implementation digest differs. Both point to the same executable row, `subject-717b9bb83eab`
  (shipped runtime, `ByteArrayBuilder.java`), which `caller-runtime` serves. The two scope rows (`VERSION` and the
  test file) need only the pinned blobs. The reused request's `routingIndex` stays as its own setup recorded it,
  because this phase cannot edit it.
- **Both sides rest on a reconstruction.** Both builds use the rebuilt jackson-bom / jackson-base
  `3.3.0-SNAPSHOT` (jackson-bom `204a5f43…`). The first setup's J3 explains why, and the record below says so.
- Nothing was withheld. No source outside the machine's list was named, no stand-in was proposed, and no signature
  failed (the pins carry key `B5690EEEBB952194`, which is not held, so each is pinned by its id alone).

The record below was written by `python3 jobs/setup.py record verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into` this page.
It also wrote this assessment's `member-setup.json` and `member-setup.md`, and left the request's own
`setup-record.*` as filed.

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
- pr-1772 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); which of its settings apply to a tree is decided by the step.
- pr-1772 rebuilt-inputs: ready at `builds` by receipt `dab9ccad2008`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1772 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 204a5f43292d, committed 2026-10-01T19:48:50+00:00) and kept as the tree 0dc36e0de6b1 (2 file(s)), which the case's other tasks read at their door.
- pr-1772 caller-runtime: ready at `builds` by receipt `42a687ba234e`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1772 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); which of its settings apply to a tree is decided by the step.

**May not rely on:**

- pr-1772 landed-tests: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1772 caller-runtime: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `8059e7453b3bb578ac48d3ea7e20d786fce2294e` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `7dafcba852a8d331cb9dc51dd644a05189fb06da` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` of jackson-bom is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` of jackson-bom: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
