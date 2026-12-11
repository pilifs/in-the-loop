# Setup of pr-jackson-core-1769-eeec870d9d0e

Setup agent: Claude Opus 5.5, 2026-12-11. Request:
[`verification/setups/pr-jackson-core-1769-eeec870d9d0e/request.json`](../../verification/setups/pr-jackson-core-1769-eeec870d9d0e/request.json).

## What was asked

One case, `pr-1769` (FasterXML/jackson-core#1769), parent `7dafcba852a8d331cb9dc51dd644a05189fb06da`, fix
`db41da2847bb84169e9f9f35562ccc8eec4de386`, on the task template `landed-tests` with the runtime closure kept.
`expand` wrote three tasks: `landed-tests` (`tests-run`: `MergedStreamTest` and `ByteSourceBootstrapper1768Test`),
`rebuilt-inputs` (`builds`: the `jackson-base` 3.3.0-SNAPSHOT parent rebuilt from jackson-bom's 3.3 branch by the
one rule) and `caller-runtime` (`builds`, the name the plan's route and its compile, observation and checker roles
look up, each pinned to a compatible JDK 21). Maven on this machine's JDK 21.0.13+9, resolving from the local
S-batch mirror, then Maven Central, then Central's snapshot repository. The routing index is the frozen
`pr-jackson-core-1769-eeec870d9d0e-brief.routing.json`.

## What was decided

- The configuration is the one that readied #1772 earlier today, whose fix is this case's parent.
- The mirror named by the Proof Workflow (`git-mirrors/fasterxml/jackson-core.git`) does not exist; the machine's
  `git-mirrors/jackson-core.git` holds both pins.
- #1772's `caller-runtime` receipt is not mapped in: it has no side at the fix, and the parent is rebuilt here. The
  brief leaves the comparison of #1772's fix-side JAR with this parent-side JAR to the domain agent.

The judgment calls, with their reasons, are in the setup record below.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1769-eeec870d9d0e/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1769: landed-tests at `tests-run` (parent `7dafcba852a8d331cb9dc51dd644a05189fb06da`, fix `db41da2847bb84169e9f9f35562ccc8eec4de386`), https://github.com/fasterxml/jackson-core/pull/1769
- pr-1769: rebuilt-inputs at `builds` (parent `7dafcba852a8d331cb9dc51dd644a05189fb06da`, fix `db41da2847bb84169e9f9f35562ccc8eec4de386`), https://github.com/fasterxml/jackson-core/pull/1769
- pr-1769: caller-runtime at `builds` (parent `7dafcba852a8d331cb9dc51dd644a05189fb06da`, fix `db41da2847bb84169e9f9f35562ccc8eec4de386`), https://github.com/fasterxml/jackson-core/pull/1769
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1769-eeec870d9d0e/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1769-eeec870d9d0e/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- pr-1769: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a333b9b3db8cbd18c7060e215e340a802a00561c4a379b952ecbb542c0d1b332.json` (1 fetch run and 1 offline run(s), 7 test(s) executed). Lock entries: `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@db41da2847bb84169e9f9f35562ccc8eec4de386`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-111040-pr-jackson-core-1769-pr-1769-landed-tests-cb19f2c4`: recorded-elsewhere.
- pr-1769: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/c949cd2e5722a80b8a6fbbd1c91d26b6fb602029e714c44a5a7a06be05d04c99.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@204a5f43292dd0405aaad0955fbc8be80ef6dfe3`, `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@db41da2847bb84169e9f9f35562ccc8eec4de386`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-111040-pr-jackson-core-1769-pr-1769-rebuilt-inpu-53da7ac8`: recorded-elsewhere.
- pr-1769: caller-runtime at `builds`, by receipt `verification/readiness/receipts/50977fb46972beaebf10a5b9181358441edc62b35feb2b054a54162e50073bca.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@7dafcba852a8d331cb9dc51dd644a05189fb06da`, `revision:jackson-core@db41da2847bb84169e9f9f35562ccc8eec4de386`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.11-0a8e45f9de5adff0`. Job `20261211-111040-pr-jackson-core-1769-pr-1769-caller-runti-6650f45b`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1769: Kept the Proof Workflow's request and immutable pair (parent 7dafcba852a8d331cb9dc51dd644a05189fb06da, fix db41da2847bb84169e9f9f35562ccc8eec4de386), with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): That mirror holds both pins by their commit ids (read with git cat-file), so the pin job clones nothing for jackson-core; #1772's setup made the same correction. The submitted head 84eebe4a is not needed: the comparison records that the complete PR patch matches the single-parent landing
- J2. pr-1769: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven on this machine's JDK 21.0.13+9 (the build profile's JDK 21 and the plan's compatible version 21 for the compile, observation and checker roles), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's) By setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): The same configuration readied #1772 (whose fix is this case's parent, 7dafcba8) earlier today, and #1693, #1698, #1775 and #1825 before it; both pins are the single-module Maven build of tools.jackson.core:jackson-core 3.3.0-SNAPSHOT, and the landing changes five files of the root module only (MergedStream.java, ByteSourceJsonBootstrapper.java, two test classes, release-notes/VERSION), so no jarModules limit is needed
- J3. pr-1769: Rebuild the parent tools.jackson:jackson-base (with tools.jackson:jackson-bom) at 3.3.0-SNAPSHOT from FasterXML/jackson-bom, branch 3.3, by the one rule (skill step 4), from the start rather than fetching whatever Central's snapshot repository serves under that version By setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): Both pins name that SNAPSHOT parent and no repository on this machine holds it; jackson-bom 3.3.0 was released 2026-11-07, after the fix (2026-10-13), and Central expires and replaces such snapshots (VF-097 item 12). #1772 rebuilt it by the same rule (jackson-bom 204a5f43); the pin job chooses this case's revision by the rule. The parent POM is then a reconstruction, and every record says so
- J4. pr-1769: routingIndex names llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.routing.json by its SHA-256 (22c3372b...); no routingSubject By setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): Its one position is this pair with the aggregate decision build-proof (decision 413def1f...), not focused. The executable row the claims Q1-Q7 need is subject-717b9bb83eab (shipped runtime: MergedStream.java, ByteSourceJsonBootstrapper.java), which caller-runtime serves for the plan's route and its compile, observation and checker roles; the scope rows (release-notes/VERSION, MergedStreamTest.java, ByteSourceBootstrapper1768Test.java) need only the pinned blobs the mirror holds, and the test row's report comes from landed-tests
- J5. pr-1769: Three tasks: landed-tests at tests-run (MergedStreamTest and ByteSourceBootstrapper1768Test at the fix and, where the parent's copies run, at the parent: the template decides), rebuilt-inputs at builds (the parent POMs), and caller-runtime at builds with the runtime closure, written by expand under the name the plan uses for its route and its compile, observation and checker roles. #1772's caller-runtime receipt (42a687ba), whose fix side is this case's parent 7dafcba8, is not mapped in: both sides are built afresh in this request By setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): The claims Q1-Q7 are call outcomes from public MergedStream, IOContext and ByteSourceJsonBootstrapper on each side, which need each side's original jackson-core JAR, its ordered runtime closure and a JDK 21, looked up by the plan's task name caller-runtime for both sides; a mapping can only name a task of this request, and #1772's receipt has no side at db41da28. Rebuilding the parent is one more Maven build. The brief asks the domain agent to compare #1772's fix-side JAR (artifacts-fix.json of receipt 42a687ba) with this setup's parent-side JAR by loaded-class digests and record reuse; that comparison is theirs
- J6. pr-1769: Setup is complete at these three receipts and stops here: caller-runtime (50977fb46972, builds) serves the plan's route and its compile, observation and checker roles for Q1-Q7 on both sides; landed-tests (a333b9b3db8c, tests-run) serves the test row; nothing further is asked, and #1772's caller-runtime receipt is still not mapped in By setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): Both receipts ran their offline proof with no network (bwrap, loopback only) on JDK 21.0.13+9 (the plan's version 21) and Maven 3.10.0, against the rebuilt jackson-bom tree 0dc36e0de6b1; their fetch runs took all 1021 files from the door's listed sources, with no unlisted source and no redirect. caller-runtime kept the runtime closure at the parent and at the fix, each side's archive bound by its bytes to the build the resolution proved, so a caller's class path comes from classpath.py write 50977fb46972. landed-tests executed 7 tests in 3 JUnit reports, none failed or skipped (MergedStreamTest and ByteSourceBootstrapper1768Test at the fix; at the parent the new bootstrap test does not exist, so only MergedStreamTest's report is there). setup.py record reports the plan complete (caller-runtime ready under the plan's name). Comparing #1772's fix-side JAR with this parent side's by loaded-class digests is the domain agent's, as the brief asks

### What a domain agent may and may not rely on

**May rely on:**

- pr-1769 landed-tests: ready at `tests-run` by receipt `a333b9b3db8c`: the task ran through with no network on the base and the bundle the receipt names, and 7 test(s) executed.
- pr-1769 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write a333b9b3db8c --module MODULE`), not by hand.
- pr-1769 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1769 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write a333b9b3db8c --module MODULE`), not by hand.
- pr-1769 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1769 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1769 rebuilt-inputs: ready at `builds` by receipt `c949cd2e5722`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1769 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 204a5f43292d, committed 2026-10-01T19:48:50+00:00) and kept as the tree 0dc36e0de6b1 (2 file(s)), which the case's other tasks read at their door.
- pr-1769 caller-runtime: ready at `builds` by receipt `50977fb46972`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1769 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 50977fb46972 --module MODULE`), not by hand.
- pr-1769 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1769 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 50977fb46972 --module MODULE`), not by hand.
- pr-1769 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1769 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1769: Setup is complete at these three receipts and stops here: caller-runtime (50977fb46972, builds) serves the plan's route and its compile, observation and checker roles for Q1-Q7 on both sides; landed-tests (a333b9b3db8c, tests-run) serves the test row; nothing further is asked, and #1772's caller-runtime receipt is still not mapped in (setup agent of llm-dlc/loops/pr-jackson-core-1769-eeec870d9d0e-brief.md (Claude Opus 5.5): Both receipts ran their offline proof with no network (bwrap, loopback only) on JDK 21.0.13+9 (the plan's version 21) and Maven 3.10.0, against the rebuilt jackson-bom tree 0dc36e0de6b1; their fetch runs took all 1021 files from the door's listed sources, with no unlisted source and no redirect. caller-runtime kept the runtime closure at the parent and at the fix, each side's archive bound by its bytes to the build the resolution proved, so a caller's class path comes from classpath.py write 50977fb46972. landed-tests executed 7 tests in 3 JUnit reports, none failed or skipped (MergedStreamTest and ByteSourceBootstrapper1768Test at the fix; at the parent the new bootstrap test does not exist, so only MergedStreamTest's report is there). setup.py record reports the plan complete (caller-runtime ready under the plan's name). Comparing #1772's fix-side JAR with this parent side's by loaded-class digests is the domain agent's, as the brief asks)

**May not rely on:**

- pr-1769 landed-tests: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1769 caller-runtime: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `7dafcba852a8d331cb9dc51dd644a05189fb06da` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `db41da2847bb84169e9f9f35562ccc8eec4de386` of jackson-core is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` of jackson-bom is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` of jackson-bom: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
