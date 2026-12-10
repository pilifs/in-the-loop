# Setup of pr-jackson-core-1775-0c856beed399

The setup phase of [the brief](../../verification/projects/fasterxml/jackson-core/1775/df87d1349465a6da36d6e4c8865188436e8010b3-4841eca40fcce70900cd67a87c33d103183a894c/pr-jackson-core-1775-0c856beed399-brief.md) (Jackson Core #1775, UTF-8 string bulk copy), done through `/run-setup`.

## What was asked

One request, `verification/setups/pr-jackson-core-1775-0c856beed399/request.json` (the Proof Workflow's own, case `pr-1775`, kept with its immutable pair):

- jackson-core at parent `df87d1349465a6da36d6e4c8865188436e8010b3` and fix `4841eca40fcce70900cd67a87c33d103183a894c`, from this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git`.
- The task template `landed-tests` with the runtime closure kept. `expand` wrote three tasks: `landed-tests` (tests-run: `StringBulkCopy1680Test` at the fix; the parent lacks the class), `rebuilt-inputs` (builds), and `caller-runtime` (builds), the name the plan gives its route and its compile and observation roles (JDK 21, compatible).
- The parent POM `tools.jackson:jackson-base:3.3.0-SNAPSHOT` is rebuilt from jackson-bom, branch `3.3`, by the one rule: jackson-bom 3.3.0 was released three days after the fix, and no repository here holds the fix-time snapshot.
- JDK 21.0.13+9 (this machine's), Maven from the pins' wrapper (3.9.11) and 3.10.0. Resolved from the S mirror, Maven Central, then Central's snapshots (the Jackson profile).
- The routing index `pr-jackson-core-1775-0c856beed399-brief.routing.json` is recorded by its SHA-256, with no subject (the aggregate decision is build-proof).

## What was decided

The judgment calls are in the record below (J1 to J6). In short: the Proof Workflow's request was kept with the mirror path corrected; the #1693/#1698/#1825 configuration was reused; the SNAPSHOT parent is rebuilt from the start; and the standalone `jmh/` benchmark was not prepared, because no claim rests on it and throughput stays open. The domain agent can ask for it with `setup.py add`.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1775-0c856beed399/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1775: landed-tests at `tests-run` (parent `df87d1349465a6da36d6e4c8865188436e8010b3`, fix `4841eca40fcce70900cd67a87c33d103183a894c`), https://github.com/fasterxml/jackson-core/pull/1775
- pr-1775: rebuilt-inputs at `builds` (parent `df87d1349465a6da36d6e4c8865188436e8010b3`, fix `4841eca40fcce70900cd67a87c33d103183a894c`), https://github.com/fasterxml/jackson-core/pull/1775
- pr-1775: caller-runtime at `builds` (parent `df87d1349465a6da36d6e4c8865188436e8010b3`, fix `4841eca40fcce70900cd67a87c33d103183a894c`), https://github.com/fasterxml/jackson-core/pull/1775
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1775-0c856beed399/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1775-0c856beed399/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- pr-1775: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/cfa95d3d9eaa2a54eecc20e9bc5341b3b298d9a1305e38006833e1165f2cfaf2.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@9136ddb498610f197f4aaf0eaf61c891ad05dc8e`, `revision:jackson-core@4841eca40fcce70900cd67a87c33d103183a894c`, `revision:jackson-core@df87d1349465a6da36d6e4c8865188436e8010b3`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261210-104856-pr-jackson-core-1775-pr-1775-rebuilt-inpu-f19308c2`: recorded-elsewhere.

### What was withheld, and why

- pr-1775: landed-tests at `tests-run`: not resolved yet
- pr-1775: caller-runtime at `builds`: not resolved yet
- pr-1775: caller-runtime: withheld at the plan stage (needed-by-every-claim): the plan's task `caller-runtime` (`route`, `compile`, `observation`) is asked for and not ready (not resolved yet): the proof stage admits no claim of the plan without it (it serves `compile`, `observation`, `route`), so the setup is not complete. Make it ready, map the name to a ready task that meets the role (`setup.py map`), or revise the plan (`project_plan.py revise`)

### The judgment calls, and by whom

- J1. pr-1775: Kept the Proof Workflow's request and immutable pair (parent df87d1349465a6da36d6e4c8865188436e8010b3, fix 4841eca40fcce70900cd67a87c33d103183a894c), with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By the setup agent of llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.md (Claude Opus 5.5): That mirror already holds both pins by their commit ids (read with git cat-file), so the pin job clones nothing for jackson-core; the pins are unchanged. The submitted head 37bb3094 is not needed: the comparison records that the complete PR patch matches the single-parent landing
- J2. pr-1775: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven on this machine's JDK 21.0.13+9 (the build profile's JDK 21 and the plan's compatible version 21 for the compile and observation roles), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's) By the setup agent of llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.md (Claude Opus 5.5): The same configuration readied Jackson Core #1693, #1698 and #1825 on this machine; both pins here are the single-module Maven build of jackson-core 3.3.0-SNAPSHOT (the jmh/ folder the fix adds is a standalone POM, not a module of the root build)
- J3. pr-1775: Rebuild the parent tools.jackson:jackson-base (with tools.jackson:jackson-bom) at 3.3.0-SNAPSHOT from FasterXML/jackson-bom, branch 3.3, by the one rule (skill step 4), from the start rather than fetching whatever Central's snapshot repository serves under that version By the setup agent of llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.md (Claude Opus 5.5): Both pins name that SNAPSHOT parent and no repository on this machine holds it (the S mirror has jackson-base 3.1.x only). jackson-bom 3.3.0 was released 2026-11-07, three days after the fix (2026-11-04); the last snapshot Central served under 3.3.0-SNAPSHOT (seen by the vf097-replays setup: 20261108.015624-14) is the release-time state, and Central expires such snapshots (the profile's note, VF-097 item 12). In the bare mirror both 3.3 and 3.x resolve to 9136ddb4 (2026-11-02) at the fix's time, stating 3.3.0-SNAPSHOT, so the branch choice does not change the revision. The parent is then a reconstruction, and every record says so
- J4. pr-1775: routingIndex names llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.routing.json by its SHA-256; no routingSubject By the setup agent of llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.md (Claude Opus 5.5): Its one position is this pair with the aggregate decision build-proof. The executable row the claims Q1-Q7 need is subject-717b9bb83eab (shipped runtime, UTF8JsonGenerator.java), which caller-runtime serves; the scope rows (.gitignore, jmh/README.md, release-notes/VERSION, StringBulkCopy1680Test.java) need only the pinned blobs the mirror holds, and the test row's report comes from landed-tests
- J5. pr-1775: Three tasks: landed-tests at tests-run (StringBulkCopy1680Test at the fix; the parent lacks the class, so the template makes that side build-only), rebuilt-inputs at builds (the parent POMs), and caller-runtime at builds with the runtime closure, written by expand under the name the plan uses for its route and its compile and observation roles. Not prepared: the standalone jmh/ benchmark (packaged benchmarks.jar around each original core) for the ci-build and benchmark rows By the setup agent of llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.md (Claude Opus 5.5): The brief's claims Q1-Q7 are exact output bytes from the public JsonFactory/UTF8 generator on each side, which need each side's original jackson-core JAR, its ordered runtime closure and a JDK 21, looked up by the task name caller-runtime. The brief says a test pass needs an actual test report, which landed-tests gives. Throughput is explicitly left open and no claim rests on the packaged benchmark; building it means installing each side's core and shading JMH 1.37, a design the brief leaves to the domain work. The domain agent can ask for it mid-proof with setup.py add
- J6. pr-1775: No earlier receipt reused; the EW-1 fixture (verification/projects/fasterxml/jackson-core/1838/.../public/caller/PublicCaller.java at 2d37cb84) needs no setup By the setup agent of llm-dlc/loops/pr-jackson-core-1775-0c856beed399-brief.md (Claude Opus 5.5): No receipt covers this pair (the brief's earlier-work lookup holds no replay of #1775). The fixture is a caller-side source file in this repository that the domain agent adapts and compiles against the caller-runtime JARs, using only jackson-core's public API

### What a domain agent may and may not rely on

**May rely on:**

- pr-1775 rebuilt-inputs: ready at `builds` by receipt `cfa95d3d9eaa`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1775 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 9136ddb49861, committed 2026-11-03T01:03:50+00:00) and kept as the tree 7fe2a6f89048 (2 file(s)), which the case's other tasks read at their door.

**May not rely on:**

- pr-1775 landed-tests: no readiness yet (not resolved yet).
- pr-1775 caller-runtime: no readiness yet (not resolved yet).
- pr-1775: the plan's task `caller-runtime` (`route`, `compile`, `observation`) is asked for and not ready (not resolved yet): the proof stage admits no claim of the plan without it (it serves `compile`, `observation`, `route`), so the setup is not complete. Make it ready, map the name to a ready task that meets the role (`setup.py map`), or revise the plan (`project_plan.py revise`).
- revision `df87d1349465a6da36d6e4c8865188436e8010b3` of jackson-core is pinned by its id alone: unsigned (no signature).
- revision `4841eca40fcce70900cd67a87c33d103183a894c` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `9136ddb498610f197f4aaf0eaf61c891ad05dc8e` of jackson-bom is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `9136ddb498610f197f4aaf0eaf61c891ad05dc8e` of jackson-bom: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
