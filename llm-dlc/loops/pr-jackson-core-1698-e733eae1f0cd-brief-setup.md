# Setup: pr-jackson-core-1698-e733eae1f0cd-brief

Setup phase for [the brief](pr-jackson-core-1698-e733eae1f0cd-brief.md) (Jackson Core #1698, bounded error-token
text and exact short-token spelling in `UTF8DataInputJsonParser`), through `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-jackson-core-1698-e733eae1f0cd/request.json`,
with its immutable pair (parent `e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, fix
`211cf2c5d91abbec38067f37efc1363cd4e88ee3`) and an empty task list. That request was kept and completed:

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git`, which already holds
  both pins (the request named a `fasterxml/` path that does not exist);
- the case `pr-1698` takes the task template (`landed-tests`, with `"runtime": true`): Maven 3.10.0 on this machine's
  JDK 21.0.13+9, the build profile's `PackageVersion` template setting; it builds both pins and runs the landed test
  classes (`ErrorReportConfigurationTest`, `ParserErrorHandlingTest`) at the level `tests-run`;
- a second task, `caller-runtime` at `builds`, runs the same template step on the same spec under the name the
  registered plan's route uses (`setupTask: caller-runtime`, observation JDK 21): its `artifacts-*.json` give each
  pin's jackson-core JAR and runtime closure for the seven public-API observations;
- `routingIndex` names the generation's routing index by its SHA-256 (decision `build-proof`, one position), so no
  `routingSubject`;
- `resolveFrom`: the local S mirror, Maven Central, then Central's snapshot repository, which the Jackson profile
  names for the `jackson-base:2.18.11-SNAPSHOT` parent. All on the runner's list.

No earlier receipt covers this pair; EW-1 is a caller-side source file and needs no setup.

## Progress

- Pin job `20261203-223850-pr-jackson-core-1698-pin-47c57711` passed; the input lock is `pinned` with no problems
  (both revisions in the mirror by id, no signature to check; the JDK and Maven trees by their digests).
- The operation's shared base is the empty `/usr/share/base-files` (no earlier campaign's cache), as the other
  template setups use; the case was expanded again for it.
- Task jobs submitted (batch `pr-jackson-core-1698-e733eae1f0cd`): `landed-tests` (operation `8d05196e18d3`, tests-run)
  and `caller-runtime` (operation `c46c024ed5e0`, builds), each waiting for its resolution.
- Both resolutions were withheld at `fetch`, `absent`: `jackson-base-2.18.11-SNAPSHOT.pom` is served by none of
  the three repositories (the S mirror, Central, Central's snapshots); 2.18.11 was released 2026-09-20.
- Skill step 4 (J6): the case now rebuilds `jackson-bom` and `jackson-base` at `2.18.11-SNAPSHOT` from
  FasterXML/jackson-bom, branch `2.18`, by the one rule (last commit at or before the fix's commit time stating
  that version). Its own parent, `jackson-parent:2.18.4`, is a release. `expand` added the task `rebuilt-inputs`;
  a new pin job (`20261203-223850-pr-jackson-core-1698-pin-678f6e81`) brings the mirror's `2.18` branch up to date
  and chooses the revision. Then: lock, `tasks` (the rebuild alone), and `tasks` again for `landed-tests` and
  `caller-runtime` on the kept tree. The parent is then a reconstruction, and every record says so.
- The pin job `…-pin-678f6e81` passed; the lock is `pinned`, 7 entries, no problems. By the rule it chose jackson-bom
  `51eb4657b141f598bb285763ac42492bd23a1da3` ("Post-release dep version bump", 2026-08-16; branch `2.18` at
  `7ef2959ba676`), unsigned and pinned by its id. The rebuild task `rebuilt-inputs` (operation `6092cf345d1c`) is
  submitted alone; `landed-tests` and `caller-runtime` wait for its receipt, then `tasks` runs again.
- `rebuilt-inputs` (operation `6092cf345d1c`) is ready: a kept tree of 2 files (`6fed3c72…`), the POMs of
  `jackson-bom` and `jackson-base` at `51eb4657`, a reconstruction. `tasks` then wrote `landed-tests` (operation
  `dfb77acf7b3f`, tests-run) and `caller-runtime` (operation `1945dec9ba36`, builds) reading it at their door; their
  jobs `…-landed-tests-fab60574` and `…-caller-runti-0a7d397b` supersede the two that were blocked.
- Both receipts came back ready (J7): `landed-tests` at tests-run (fix: 19 tests, 0 failures, including
  `errorTokenLengthBoundedInAllModes` and `shortErrorTokenReportedExactlyInAllModes`; parent: 17, all passing) and
  `caller-runtime` at builds (each pin's jackson-core JAR; its runtime scope is that JAR alone, FastDoubleParser being
  shaded). No unlisted source, no fallback. Setup is complete.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1698-e733eae1f0cd/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1698: landed-tests at `tests-run` (parent `e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, fix `211cf2c5d91abbec38067f37efc1363cd4e88ee3`), https://github.com/fasterxml/jackson-core/pull/1698
- pr-1698: rebuilt-inputs at `builds` (parent `e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, fix `211cf2c5d91abbec38067f37efc1363cd4e88ee3`), https://github.com/fasterxml/jackson-core/pull/1698
- pr-1698: caller-runtime at `builds` (parent `e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, fix `211cf2c5d91abbec38067f37efc1363cd4e88ee3`), https://github.com/fasterxml/jackson-core/pull/1698
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1698-e733eae1f0cd/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1698-e733eae1f0cd/input-lock.json` (pinned, 7 entries).

### What is ready, at which level, by which receipt

- pr-1698: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/dfb77acf7b3f5e153039eee99d5e4171e2b9e294e6a14c9a6e94a1c3ba2cd328.json` (1 fetch run and 1 offline run(s), 36 test(s) executed). Lock entries: `revision:jackson-core@211cf2c5d91abbec38067f37efc1363cd4e88ee3`, `revision:jackson-core@e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-223850-pr-jackson-core-1698-pr-1698-landed-tests-fab60574`: recorded-elsewhere.
- pr-1698: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/6092cf345d1c72921edf72bc4c1d049f3d9446e73c9456338816e88a31c6d515.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@51eb4657b141f598bb285763ac42492bd23a1da3`, `revision:jackson-core@211cf2c5d91abbec38067f37efc1363cd4e88ee3`, `revision:jackson-core@e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-223850-pr-jackson-core-1698-pr-1698-rebuilt-inpu-7793d8a3`: recorded-elsewhere.
- pr-1698: caller-runtime at `builds`, by receipt `verification/readiness/receipts/1945dec9ba36e91de8ce65d966c67ffdc2a17cbda0d777a6372b9e0d7d384582.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@211cf2c5d91abbec38067f37efc1363cd4e88ee3`, `revision:jackson-core@e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-223850-pr-jackson-core-1698-pr-1698-caller-runti-0a7d397b`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1698: Kept the Proof Workflow's request and immutable pair, with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): That mirror already holds both pins (e7acd64c and 211cf2c5) by their commit ids, so the pin job clones nothing; the pins themselves are unchanged
- J2. pr-1698: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven 3.10.0 on this machine's JDK 21.0.13+9 (the build profile's JDK and the plan's observation version), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the profile's) for jackson-base 2.18.11-SNAPSHOT By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Both pins declare jackson-base:2.18.11-SNAPSHOT as parent. jackson-bom 2.18.11 was released 2026-09-20, so that snapshot was last published about 75 days ago and may still be served; try the project's own snapshot repository first, and only if the resolution is withheld as absent rebuild jackson-base/jackson-bom from the jackson-bom mirror (step 4) before any released-input fallback
- J3. pr-1698: Two tasks: landed-tests at tests-run (the landed ErrorReportConfigurationTest and ParserErrorHandlingTest run at the fix, and at the parent where it has them) and caller-runtime at builds, the same template step on the same spec under the name the registered plan's route uses (setupTask caller-runtime, observation JDK 21) By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): The brief asks for a named, passing landed-revision test result for the configured-maximum assertion (tests-run), and the Proof Workflow looks the original JARs and ordered runtime closure up by the task name caller-runtime; the template only names its task landed-tests, so the second task costs one more small Maven resolution but lets the domain run start without a mid-proof add
- J4. pr-1698: routingIndex names llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.routing.json by its SHA-256; no routingSubject By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Its one position is this pair with the decision build-proof, so no task is stopped; the executable row is subject-717b9bb83eab (shipped-runtime), the other two rows are scope and open and need no setup task (pinned source only)
- J5. pr-1698: No earlier receipt reused; EW-1 (examples/365-jackson-async-token-offsets/adapter/campaign/AsyncTokens.java) needs no setup By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): No receipt covers this pair (the brief says so, and the project-depth Jackson setups are other pins). EW-1 is a caller-side source file the domain agent compiles against the caller-runtime JARs; it uses only jackson-core's public API
- J6. pr-1698: Rebuild the parent com.fasterxml.jackson:jackson-base (with jackson-bom) at 2.18.11-SNAPSHOT from FasterXML/jackson-bom, branch 2.18, by the one rule (skill step 4), before any fallback; the source jackson-bom is added to the request with this machine's mirror, and pinNetwork stays fetch so that the pin job brings the mirror's 2.18 branch up to date (the mirror holds the 2.18 tags but no 2.18 branch). By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Both resolutions (8d05196e18d3 landed-tests, c46c024ed5e0 caller-runtime) were withheld at fetch, absent, for jackson-base-2.18.11-SNAPSHOT.pom at all three repositories of resolveFrom: 2.18.11 was released 2026-09-20, after the fix (2026-09-11), and its snapshots are gone. The input comes from the project's own unreleased line, so the skill's ladder rebuilds it first. jackson-bom's 2.18 line names a released parent, jackson-parent 2.18.4, so nothing else needs rebuilding. The parent is a reconstruction: the build of the pins on it is not the build FasterXML ran in September.
- J7. pr-1698: The two receipts are enough for the brief: landed-tests (readiness dfb77acf7b3f, tests-run) for the named landed-revision test result it asks for, and caller-runtime (readiness 1945dec9ba36, builds) for the per-pin JARs and runtime closure the seven public-API observations Q1-Q7 run on, on JDK 21.0.13+9 (Temurin). Setup is complete with no fallback. By the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Both resolutions passed offline in one round with the door closed, no unlisted source. In landed-tests, the fix side ran 19 tests in ErrorReportConfigurationTest and ParserErrorHandlingTest with 0 failures, 0 errors, 0 skipped, including errorTokenLengthBoundedInAllModes and shortErrorTokenReportedExactlyInAllModes; the parent side ran 17 of them, all passing. caller-runtime builds both pins; the runtime scope of jackson-core is the JAR alone (FastDoubleParser is shaded into it), so the caller's class path is that JAR plus the JDK. Condition: both pins were built against jackson-base/jackson-bom 2.18.11-SNAPSHOT rebuilt from jackson-bom 51eb4657 (J6), a reconstruction of build configuration only; the jackson-core classes are compiled from the exact pinned sources, so the observations are about those revisions' code, not about any artifact FasterXML published.

### What a domain agent may and may not rely on

**May rely on:**

- pr-1698 landed-tests: ready at `tests-run` by receipt `dfb77acf7b3f`: the task ran through with no network on the base and the bundle the receipt names, and 36 test(s) executed.
- pr-1698 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write dfb77acf7b3f --module MODULE`), not by hand.
- pr-1698 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1698 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write dfb77acf7b3f --module MODULE`), not by hand.
- pr-1698 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1698 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1698 rebuilt-inputs: ready at `builds` by receipt `6092cf345d1c`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1698 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 51eb4657b141, committed 2026-08-16T03:10:00+00:00) and kept as the tree 6fed3c72d9e3 (2 file(s)), which the case's other tasks read at their door.
- pr-1698 caller-runtime: ready at `builds` by receipt `1945dec9ba36`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1698 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 1945dec9ba36 --module MODULE`), not by hand.
- pr-1698 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1698 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 1945dec9ba36 --module MODULE`), not by hand.
- pr-1698 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1698 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1698: Kept the Proof Workflow's request and immutable pair, with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): That mirror already holds both pins (e7acd64c and 211cf2c5) by their commit ids, so the pin job clones nothing; the pins themselves are unchanged)
- pr-1698: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven 3.10.0 on this machine's JDK 21.0.13+9 (the build profile's JDK and the plan's observation version), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the profile's) for jackson-base 2.18.11-SNAPSHOT (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Both pins declare jackson-base:2.18.11-SNAPSHOT as parent. jackson-bom 2.18.11 was released 2026-09-20, so that snapshot was last published about 75 days ago and may still be served; try the project's own snapshot repository first, and only if the resolution is withheld as absent rebuild jackson-base/jackson-bom from the jackson-bom mirror (step 4) before any released-input fallback)
- pr-1698: Two tasks: landed-tests at tests-run (the landed ErrorReportConfigurationTest and ParserErrorHandlingTest run at the fix, and at the parent where it has them) and caller-runtime at builds, the same template step on the same spec under the name the registered plan's route uses (setupTask caller-runtime, observation JDK 21) (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): The brief asks for a named, passing landed-revision test result for the configured-maximum assertion (tests-run), and the Proof Workflow looks the original JARs and ordered runtime closure up by the task name caller-runtime; the template only names its task landed-tests, so the second task costs one more small Maven resolution but lets the domain run start without a mid-proof add)
- pr-1698: routingIndex names llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.routing.json by its SHA-256; no routingSubject (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Its one position is this pair with the decision build-proof, so no task is stopped; the executable row is subject-717b9bb83eab (shipped-runtime), the other two rows are scope and open and need no setup task (pinned source only))
- pr-1698: No earlier receipt reused; EW-1 (examples/365-jackson-async-token-offsets/adapter/campaign/AsyncTokens.java) needs no setup (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): No receipt covers this pair (the brief says so, and the project-depth Jackson setups are other pins). EW-1 is a caller-side source file the domain agent compiles against the caller-runtime JARs; it uses only jackson-core's public API)
- pr-1698: Rebuild the parent com.fasterxml.jackson:jackson-base (with jackson-bom) at 2.18.11-SNAPSHOT from FasterXML/jackson-bom, branch 2.18, by the one rule (skill step 4), before any fallback; the source jackson-bom is added to the request with this machine's mirror, and pinNetwork stays fetch so that the pin job brings the mirror's 2.18 branch up to date (the mirror holds the 2.18 tags but no 2.18 branch). (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Both resolutions (8d05196e18d3 landed-tests, c46c024ed5e0 caller-runtime) were withheld at fetch, absent, for jackson-base-2.18.11-SNAPSHOT.pom at all three repositories of resolveFrom: 2.18.11 was released 2026-09-20, after the fix (2026-09-11), and its snapshots are gone. The input comes from the project's own unreleased line, so the skill's ladder rebuilds it first. jackson-bom's 2.18 line names a released parent, jackson-parent 2.18.4, so nothing else needs rebuilding. The parent is a reconstruction: the build of the pins on it is not the build FasterXML ran in September.)
- pr-1698: The two receipts are enough for the brief: landed-tests (readiness dfb77acf7b3f, tests-run) for the named landed-revision test result it asks for, and caller-runtime (readiness 1945dec9ba36, builds) for the per-pin JARs and runtime closure the seven public-API observations Q1-Q7 run on, on JDK 21.0.13+9 (Temurin). Setup is complete with no fallback. (the setup agent of llm-dlc/loops/pr-jackson-core-1698-e733eae1f0cd-brief.md (Claude Opus 5.5): Both resolutions passed offline in one round with the door closed, no unlisted source. In landed-tests, the fix side ran 19 tests in ErrorReportConfigurationTest and ParserErrorHandlingTest with 0 failures, 0 errors, 0 skipped, including errorTokenLengthBoundedInAllModes and shortErrorTokenReportedExactlyInAllModes; the parent side ran 17 of them, all passing. caller-runtime builds both pins; the runtime scope of jackson-core is the JAR alone (FastDoubleParser is shaded into it), so the caller's class path is that JAR plus the JDK. Condition: both pins were built against jackson-base/jackson-bom 2.18.11-SNAPSHOT rebuilt from jackson-bom 51eb4657 (J6), a reconstruction of build configuration only; the jackson-core classes are compiled from the exact pinned sources, so the observations are about those revisions' code, not about any artifact FasterXML published.)

**May not rely on:**

- pr-1698 landed-tests: an unreleased input is a reconstruction: jackson-bom at 51eb4657b141 (2.18.11-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6fed3c72d9e3. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1698 caller-runtime: an unreleased input is a reconstruction: jackson-bom at 51eb4657b141 (2.18.11-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6fed3c72d9e3. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `e7acd64cc99bd346704423dc2bfea1ab0a08ddff` of jackson-core is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `211cf2c5d91abbec38067f37efc1363cd4e88ee3` of jackson-core is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `51eb4657b141f598bb285763ac42492bd23a1da3` of jackson-bom is pinned by its id alone: its signature is missing.
