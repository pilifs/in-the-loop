# Setup of pr-jackson-core-1772-bce355eb3961

Setup phase for [the brief](../../verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/pr-jackson-core-1772-bce355eb3961-brief.md) (fasterxml/jackson-core#1772, `ByteArrayBuilder.write(byte[], int, int)` bounds), through `/run-setup`.

## What was asked

One request, `verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, case `pr-1772` (parent `8059e745`, fix `7dafcba8`), on the task template with the runtime closure kept:

- `landed-tests` at `tests-run`: build each pin and run the landed `ByteArrayBuilderTest`;
- `caller-runtime` at `builds`: the plan's task for its route and its compile and observation roles (each side's original root-module JAR, its runtime closure, JDK 21);
- `rebuilt-inputs` at `builds`: `tools.jackson:jackson-base`/`jackson-bom` 3.3.0-SNAPSHOT rebuilt from jackson-bom's 3.3 branch by the one rule, since no repository serves the fix-time snapshot.

Resolved from this machine's S mirror first, then Maven Central and Central's snapshots (the Jackson profile's). The routing index is recorded by path and SHA-256.

## What was decided

Judgment calls J1-J5 in the record below: the mirror correction the brief names, the build configuration of #1775, the rebuild of the SNAPSHOT parent, the routing index, and the three tasks.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1772: landed-tests at `tests-run` (parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`), https://github.com/fasterxml/jackson-core/pull/1772
- pr-1772: rebuilt-inputs at `builds` (parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`), https://github.com/fasterxml/jackson-core/pull/1772
- pr-1772: caller-runtime at `builds` (parent `8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`), https://github.com/fasterxml/jackson-core/pull/1772
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1772-bce355eb3961/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- pr-1772: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json` (1 fetch run and 1 offline run(s), 13 test(s) executed). Lock entries: `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@8059e7453b3bb578ac48d3ea7e20d786fce2294e`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-074556-pr-jackson-core-1772-pr-1772-landed-tests-4eb29130`: recorded-elsewhere.
- pr-1772: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/dab9ccad20083162a7e1adf34d21bb8b8c26dd75d096b73767956083ad7af0dc.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@204a5f43292dd0405aaad0955fbc8be80ef6dfe3`, `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@8059e7453b3bb578ac48d3ea7e20d786fce2294e`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-074556-pr-jackson-core-1772-pr-1772-rebuilt-inpu-64983fb7`: recorded-elsewhere.
- pr-1772: caller-runtime at `builds`, by receipt `verification/readiness/receipts/42a687ba234e88312c23d0286d9c0d67fe8f59b19a48313651d6a53f8b9e9ce0.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@8059e7453b3bb578ac48d3ea7e20d786fce2294e`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-074556-pr-jackson-core-1772-pr-1772-caller-runti-36a4967c`: recorded-elsewhere.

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
