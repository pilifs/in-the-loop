# Setup: pr-jackson-core-1825-10df6e5d680b-brief

This page records the setup phase of [the brief](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/intake-07-serial-lifecycle/pr-jackson-core-1825-10df6e5d680b-brief.md)
for Jackson Core #1825: S1–S5 cover one release and the next borrower, on a serial history over
`JsonRecyclerPools.newConcurrentDequePool()`, on both pins (assessment `intake-07-serial-lifecycle`). The setup
was done through `/run-setup`.

## What was asked

Nothing new. The brief, its plan (`plan.setupRequest`) and its comparison (`setup.created: false`) all name the
existing project setup request
[`verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`](../../verification/setups/pr-jackson-core-1825-c5af6af50249/request.json),
case `pr-1825`, with its immutable pair: parent `a32eb36d3241d012afadad84e6dc083d2a92549f` and fix
`c89e614a44f956ca870b391eadf5072185860074`. This setup reuses that request, its pair and its offline task
receipts. It wrote no request and submitted no job. It changed nothing in the request's folder, which this phase
may not land.

The plan names one task, `caller-runtime`. It serves the route (`public-comparison`, module `.`, provider
`tools.jackson.core.util.BufferRecycler`) and the roles `compile` and `observation`. Both roles are pinned to
Temurin `21.0.13+9-LTS` (exact, `tool:jdk-21.0.13-9-LTS`, tree `254e8d04…`) and name the original JARs: parent
`81dd264f…` and fix `f24ef139…`. Unlike rounds 5–8, the plan has no `upstream-test` role. It does not ask for
`landed-tests`, though that task is still ready.

| Task | Serves | Level | Receipt |
|---|---|---|---|
| `caller-runtime` | route, compile, observation | `builds`, runtime closure kept on both sides | `df090069cb9c` |
| `landed-tests` | (no role in this plan) | `tests-run`, 24 tests executed | `90334fd130f2` |
| `rebuilt-inputs` | the jackson-base/BOM 3.3.1-SNAPSHOT parent that both sides read (a reconstruction from jackson-bom `7643214f68f5`) | `builds` | `13771c05f14b` |

## What was checked, and decided

- **`expand` would now change the reused request. I put it back.** This time, `expand` rewrote
  `request.json` and `cases/pr-1825.json` in the reused folder. Round 8's setup saw `changed: false`. The reason is
  that the task template has changed since the request was filed. It now names the Maven distribution the
  parent's wrapper states as a tool (`maven-wrapper-3.9.11-0a8e45f9de5adff0`, Apache Maven 3.9.11, `mavenBySide`).
  It also records a new template digest (`b1168c7e…` where the request has `c098a2b1…`). Taking that edit would
  mean pinning again and running the tasks again, in a folder this phase may not land. It would also make the
  current lock and receipts stale. The receipts already prove both pins built offline with Maven 3.10.0 on the
  pinned JDK. So I restored the two files to what is committed (`jj restore --from @-`) and kept the request as
  filed. A second `expand` on the restored request reports `changed: false` and `planTasksItLacks: []`. It lists
  the plan's two JDK pins under `leftAsFiled`. If a later setup wants builds made with the wrapper's own
  distribution, that is a new setup of this pair for whoever owns the request's folder. This brief does not need
  one.
- **The receipts still hold what this brief relies on.** `caller-runtime` (`df090069…`) names the parent JAR
  `81dd264f…`, the fix JAR `f24ef139…` and the JDK tree `254e8d04…`, the same as the plan's `artifacts` and
  `treeSha256`. `python3 jobs/readiness.py entries` reads and checks every list of all three receipts on this
  machine (exit 0 for each).
- **No task re-run, added or mapped.** The plan's one name, `caller-runtime`, is a task of the request. It is
  ready by a receipt with an offline run that passed. No build stage is missing.
- **Routing index.** This brief's routing file is
  `llm-dlc/loops/pr-jackson-core-1825-10df6e5d680b-brief.routing.json`, SHA-256
  `f1e1f51e4f34cb65a6e97f149c4ec832431f247163ad893b9409307551211003` (comparison decision `49d4e377…`). The
  reused request's `routingIndex` names the first brief's file, `476bf4a1…` (decision `956d6d79…`). The two
  differ in one row only. The release-note file was `subject-54c12695335f` (unresolved, open) and is now
  `subject-4ad396ecf24c` (documentation, scope, pinned-source, minimum input "changed source blobs"). The request
  can't record this file because its folder is not this phase's, so this page records it. The decision is still
  `build-proof` over the whole pair, so there is no `routingSubject`.
  - `subject-717b9bb83eab` (shipped runtime) is served by `caller-runtime`.
  - `subject-4ad396ecf24c` (documentation) and `subject-ce32392dd550` (repository test) need only the pinned
    blobs. The bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git` holds both pins.
- **What this brief asks needs no prepared input beyond `caller-runtime`.** S1–S5 call only jackson-core's
  public API (`newConcurrentDequePool`, `acquireAndLinkPooled`, `releaseToPool`, `acquirePooled`,
  `releasePooled`, `pooledCount`, `isLinkedWithPool`) on one thread. The new caller compiles against each side's
  JAR from that receipt and runs with FastDoubleParser 2.0.1 after it, on the pinned JDK, in the order
  [`original-deployment.json`](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8/original-deployment.json)
  gives. The EW-1 fixture (the #1695 ordered recorder) is source in this repository. The caller, the ordered
  observations and the second deque are domain work.
- **No judgment call added to the request's record.** `setup.py judge` writes into the reused folder, which this
  phase may not land. J1–J6 there already cover the build configuration, the rebuild, the tasks, the plan's
  names and the routing index. This page records this phase's own decisions, listed above.

Nothing waits for the user: no source was proposed, no stand-in was needed, and no signature failed.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1825: landed-tests at `tests-run` (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`), https://github.com/fasterxml/jackson-core/pull/1825
- pr-1825: rebuilt-inputs at `builds` (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`), https://github.com/fasterxml/jackson-core/pull/1825
- pr-1825: caller-runtime at `builds` (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix `c89e614a44f956ca870b391eadf5072185860074`), https://github.com/fasterxml/jackson-core/pull/1825
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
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
- revision `a32eb36d3241d012afadad84e6dc083d2a92549f` of jackson-core is pinned by its id alone: unsigned (no signature).
- revision `c89e614a44f956ca870b391eadf5072185860074` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `7643214f68f5708e847c9ec8132b1dfb5cb50e6c` of jackson-bom is pinned by its id alone: unsigned (no signature).
