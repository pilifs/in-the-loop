# Setup: pr-jackson-core-1825-0fd665985893-brief

Setup phase for [the brief](pr-jackson-core-1825-0fd665985893-brief.md) (Jackson Core #1825, which pool receives a
released recycler; assessment `pool-link-coverage-2`), through `/run-setup`.

## What was asked

The brief, its plan (`plan.json` of `pool-link-coverage-2`) and its comparison all name an existing setup request,
`verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`, case `pr-1825`, with its immutable pair
(parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`). As the setup
texts ask for a generated Proof Workflow brief that names an existing request, that request and its pair are kept,
and its offline task receipts are reused. No new request, pin or task job was written: nothing the plan names is
missing from it.

What the plan of `pool-link-coverage-2` asks, and what serves it:

| Plan task | Roles | Served by | Receipt | Level |
|---|---|---|---|---|
| `caller-runtime` | route, compile, observation, checker | the task of that name (`expand`'s copy of the template's step, with the runtime closure) | `df090069cb9c` | builds |
| `landed-tests` | upstream-test | the task of that name (the task template) | `90334fd130f2` | tests-run, 24 tests executed |

`rebuilt-inputs` (`13771c05f14b`, builds) is the reconstruction of `tools.jackson:jackson-base`/`jackson-bom`
3.3.1-SNAPSHOT from jackson-bom `7643214f68f5`, which both tasks read at their door.

## What was checked, and decided

- **The plan's role receipts are the setup's.** `plan.setup.roleReceipts` names `df090069…` for route, compile,
  observation and checker and `90334fd1…` for upstream-test, and `plan.setup.rebuiltInputs` names `13771c05…`:
  the same keys the setup record gives as ready.
- **What the plan binds is what the receipts hold.** The caller-runtime receipt's JAR inventories are
  `jackson-core-3.3.1-SNAPSHOT.jar` at `f24ef139a1c1…` (fix) and `81dd264f3391…` (parent), 283 entries each
  (`jobs/readiness.py entries`, read in full), the digests `environments.*.artifacts` names. Its resolved runtime
  scope holds `ch.randelshofer:fastdoubleparser:2.0.1` at `4242e2335299…`, the plan's `runtimeDependency`, so the
  launch order jackson-core then fastdoubleparser comes from the receipt (`python3 jobs/classpath.py write
  df090069cb9c --module .`). The JDK `tool:jdk-21.0.13-9-LTS` is in the input lock at tree
  `254e8d049c51…`, the plan's `treeSha256` for every role.
- **The handoff the landing writes passes.** `project_evidence.handoff` run read-only on this assessment's
  comparison (which names the same request and record) returns a handoff with all three tasks passed, their
  receipts shown ready, and no plan task missing or insufficient. The original artifacts and the JDK are
  recoverable from it in launch order; no build stage is missing, so none is recorded.
- **The checker role needs no project task of its own.** The strict checker of Q7 is this repository's frozen
  source `69aeb5027ec9…` (round-2 signatures), not a build of the project; its project input is the fix's
  jackson-core JAR, which caller-runtime holds.
- **The other two routing rows need no task.** `subject-ce32392dd550` (scope, `BufferRecyclerTest.java`) and
  `subject-54c12695335f` (release notes, with the brief's proposed `documentation` correction and its JAR
  inventory check) need only the pinned blobs in the bare mirror and the caller-runtime receipt's inventories.
  The EW-1 fixtures (#1695's and #1693's `PublicCaller.java`) are caller-side files in this repository.
- **No judgment call was added to the setup's own record.** `setup.py judge` writes into
  `verification/setups/pr-jackson-core-1825-c5af6af50249/`, which this phase may not change (its landing list holds
  neither that folder nor a proposal path for it), and the earlier calls J1–J6 there already cover the build
  configuration (J2), the rebuild (J3), the tasks and the plan's names (J4) and the routing index (J5). The
  decisions of this phase are the ones above.
- **The workspace.** This proof-line workspace is a sparse checkout that left out the `pool-link-coverage-1`
  folder and the `pr-jackson-core-1825-c5af6af50249-*` loop files the existing request reads (its case's
  `comparison` and its `routingIndex`); both are in the commit, and were added to the sparse patterns to read them.
  A domain agent in a workspace like this one needs the same paths.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1825: landed-tests at `tests-run` (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`), https://github.com/fasterxml/jackson-core/pull/1825
- pr-1825: rebuilt-inputs at `builds` (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`), https://github.com/fasterxml/jackson-core/pull/1825
- pr-1825: caller-runtime at `builds` (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`), https://github.com/fasterxml/jackson-core/pull/1825
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1825-c5af6af50249/input-lock.json` (pinned, 7 entries).

### What is ready, at which level, by which receipt

- pr-1825: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json` (1 fetch run and 1 offline run(s), 24 test(s) executed). Lock entries: `revision:jackson-core@a32eb36d3241d012afadad84e6dc083d2a92549f`, `revision:jackson-core@c89e614a44f956ca870b391eadf5072185860074`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261205-143930-pr-jackson-core-1825-pr-1825-landed-tests-84505c10`: passed.
- pr-1825: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/13771c05f14b1f1d4d16748c17c3f16fadd9fd8ed893c81b0beba98300683da1.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@7643214f68f5708e847c9ec8132b1dfb5cb50e6c`, `revision:jackson-core@a32eb36d3241d012afadad84e6dc083d2a92549f`, `revision:jackson-core@c89e614a44f956ca870b391eadf5072185860074`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261205-143930-pr-jackson-core-1825-pr-1825-rebuilt-inpu-d9bebbf4`: passed.
- pr-1825: caller-runtime at `builds`, by receipt `verification/readiness/receipts/df090069cb9c78ff6caca490734b3ef39b751486376cce9ac3d3f071cd2eede3.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@a32eb36d3241d012afadad84e6dc083d2a92549f`, `revision:jackson-core@c89e614a44f956ca870b391eadf5072185860074`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261205-143930-pr-jackson-core-1825-pr-1825-caller-runti-6a222a66`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1825: Kept the Proof Workflow's request and immutable pair (parent a32eb36d3241d012afadad84e6dc083d2a92549f, fix c89e614a44f956ca870b391eadf5072185860074), with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By the setup agent of llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.md (Claude Opus 5.5): That mirror already holds both pins by their commit ids, so the pin job clones nothing for jackson-core; the pins are unchanged. The submitted head 36e48464 is not needed: the brief records that all four submitted file changes match the landed range
- J2. pr-1825: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven 3.10.0 on this machine's JDK 21.0.13+9 (the build profile's JDK and the plan's version 21 for every role), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's) By the setup agent of llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.md (Claude Opus 5.5): The same configuration readied the Jackson Core #1693 and #1698 setups on this machine; both pins here are the single-module Maven build of jackson-core 3.3.1-SNAPSHOT whose root POM states Java 17 source/target, which JDK 21 compiles
- J3. pr-1825: Rebuild the parent tools.jackson:jackson-base (with tools.jackson:jackson-bom) at 3.3.1-SNAPSHOT from FasterXML/jackson-bom, branch 3.3, by the one rule (skill step 4), from the start rather than fetching whatever Central's snapshot repository serves under that version; pinNetwork stays fetch so that the pin job brings the mirror's 3.3 branch (which it lacks: it has 2.18, 3.1 and 3.x) up to date By the setup agent of llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.md (Claude Opus 5.5): Both pins name that SNAPSHOT parent and no repository on this machine holds it (the S mirror has jackson-base 3.1.x only). jackson-bom 3.3.1 is unreleased (the mirror's last 3.3 tag is jackson-bom-3.3.0), so a snapshot fetched today would be the 3.3 branch's state at fetch time, not at the fix (2026-11-22; the mirror's 3.x merged 3.3 again on 2026-11-24), and Central expires such snapshots (the profile's note, VF-097 item 12). The parent is then a reconstruction, and every record says so
- J4. pr-1825: Three tasks: landed-tests at tests-run (the landed BufferRecyclerTest at the fix, and the parent's own copy of that class as the template decides), rebuilt-inputs at builds (the parent POMs), and caller-runtime at builds with the runtime closure, written by expand under the name the registered plan uses for its route and its compile, observation and checker roles; the plan's upstream-test role names landed-tests, which is the template task of that name By the setup agent of llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.md (Claude Opus 5.5): The brief cites the upstream BufferRecyclerTest outcomes (43 tests reported, the counting pool and the concurrent tests) as evidence on the respective sides with independent replay on these pins open, so a seen run at both pins is asked for. The Proof Workflow looks each side's original jackson-core JAR and its ordered runtime closure up by the task name caller-runtime. The recording pools, the controlled schedules, the frontier checker and the PoolLinkCaller are domain work and need no prepared input beyond those JARs and the JDK
- J5. pr-1825: routingIndex names llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.routing.json by its SHA-256; no routingSubject By the setup agent of llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.md (Claude Opus 5.5): Its one position is this pair with the decision build-proof. The executable row is subject-717b9bb83eab (shipped runtime, BufferRecycler.java), which caller-runtime serves; subject-ce32392dd550 (scope, pinned-source, BufferRecyclerTest.java) and subject-54c12695335f (open, release notes) need only the pinned blobs, which the mirror holds, and no task
- J6. pr-1825: No earlier receipt reused; the EW-1 fixtures (the #1695 and #1693 PublicCaller.java files) need no setup By the setup agent of llm-dlc/loops/pr-jackson-core-1825-c5af6af50249-brief.md (Claude Opus 5.5): No receipt covers this pair (the brief's earlier-work lookup holds no replay of #1825). Both fixtures are caller-side source files in this repository that the domain agent adapts and compiles against the caller-runtime JARs, using only jackson-core's public API

### What a domain agent may and may not rely on

**May rely on:**

- pr-1825 landed-tests: ready at `tests-run` by receipt `90334fd130f2`: the task ran through with no network on the base and the bundle the receipt names, and 24 test(s) executed.
- pr-1825 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 90334fd130f2 --module MODULE`), not by hand.
- pr-1825 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1825 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 90334fd130f2 --module MODULE`), not by hand.
- pr-1825 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1825 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1825 rebuilt-inputs: ready at `builds` by receipt `13771c05f14b`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1825 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 7643214f68f5, committed 2026-11-08T02:01:57+00:00) and kept as the tree 95516428efc1 (2 file(s)), which the case's other tasks read at their door.
- pr-1825 caller-runtime: ready at `builds` by receipt `df090069cb9c`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1825 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write df090069cb9c --module MODULE`), not by hand.
- pr-1825 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1825 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write df090069cb9c --module MODULE`), not by hand.
- pr-1825 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1825 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.

**May not rely on:**

- pr-1825 landed-tests: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1825 caller-runtime: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `a32eb36d3241d012afadad84e6dc083d2a92549f` of jackson-core is pinned by its id alone: its signature is missing.
- revision `c89e614a44f956ca870b391eadf5072185860074` of jackson-core is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `7643214f68f5708e847c9ec8132b1dfb5cb50e6c` of jackson-bom is pinned by its id alone: its signature is missing.
