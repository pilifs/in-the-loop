# Setup: pr-jackson-core-1693-3242c3e4a84d-brief

Setup phase for [the brief](pr-jackson-core-1693-3242c3e4a84d-brief.md) (Jackson Core #1693, who closes a File or
Path input, and returns the buffer recycler, when parser construction fails), through `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-jackson-core-1693-3242c3e4a84d/request.json`,
with its immutable pair (parent `0bbc66d7d41a0f92f59316b4367fce3b94dca398`, fix
`67f2d5fea86c02ef951f1513e29c1c579419de46`) and an empty task list. That request was kept and completed (J1–J6):

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git`, which holds both
  pins (the request named a `fasterxml/` path that does not exist);
- the case `pr-1693` takes the task template (`landed-tests`, with `"runtime": true`): Maven 3.10.0 on this
  machine's JDK 21.0.13+9 and the build profile's `PackageVersion` setting; it builds both pins and runs the landed
  `FailedParserConstructionCloseTest` at the level `tests-run`;
- both pins' parent, `tools.jackson:jackson-base:3.1.7-SNAPSHOT`, is rebuilt from FasterXML/jackson-bom, branch
  `3.1`, from the start (task `rebuilt-inputs`): 3.1.7 was released 2026-09-21 and an earlier setup
  (java-pr-project-depth, #1695) already saw that coordinate answer 404 everywhere. The parent is a reconstruction;
- a third task, `caller-runtime` at `builds`, runs the same template step under the name the registered plan's
  route uses (`setupTask: caller-runtime`, observation JDK 21): each pin's jackson-core JAR and runtime closure for
  the ten public-API observations Q1–Q10;
- `routingIndex` names the generation's routing index by its SHA-256 (decision `build-proof`, one position), so no
  `routingSubject`;
- `resolveFrom`: the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's).

No earlier receipt covers this pair; EW-1 and the #1695 writer caller are caller-side source files and need no setup.

## Progress

- Pin job `20261203-223929-pr-jackson-core-1693-pin-c2d79dab` submitted (batch
  `pr-jackson-core-1693-3242c3e4a84d-pin`); it also brings the jackson-bom mirror's `3.1` branch up to date and
  chooses the rebuild's revision. Then: lock, `tasks` (the rebuild alone), and `tasks` again for `landed-tests` and
  `caller-runtime` on the kept tree.
- The pin job passed (its result is in the default line's commit `ksotymsnvtnt`). The input lock is `pinned`, seven
  entries, no problems: both jackson-core revisions (the parent's signature missing, the fix's signed by key
  `B5690EEEBB952194`, which is not among the batch's keys, so both are pinned by their ids alone), JDK 21.0.13+9,
  Maven 3.10.0, and jackson-bom `113f6a1c10d68bc7d5c68e3f32e460fb9ed3059d`, chosen by the pin job's rule (the last
  commit on `3.1` at or before the fix whose root POM states `3.1.7-SNAPSHOT`).
- `tasks` wrote the rebuild alone (operation `dc1073f2d691`, job
  `20261203-223929-pr-jackson-core-1693-pr-1693-rebuilt-inpu-fdf6992b`, batch
  `pr-jackson-core-1693-3242c3e4a84d`); `landed-tests` and `caller-runtime` wait for its receipt. VF-108 (the
  domain gate looks the plan's task up by its exact name) confirms keeping `caller-runtime` as a task of its own.
- The rebuild passed: readiness `dc1073f2d691` is `ready` at `builds`, proved with no network (its result is in
  the default line's commit `d80768ac7d36`, resolution job `20261204-070134-resolve-dc1073f2d691-pr-1693-rebuild-its`).
  `jackson-base 3.1.7-SNAPSHOT` is therefore a reconstruction from jackson-bom `113f6a1c10d6`. `tasks` then wrote
  `landed-tests` (operation `ce697eca8d95`, `tests-run`, job `…landed-tests-2e0576f6`) and `caller-runtime`
  (operation `ff3dd36589f0`, `builds`, job `…caller-runti-c43c5842`), both reading the kept tree; same batch.
- Setup is complete: both tasks came back `ready` with no network (results in the default line's commit
  `4b19d6baa013`). At the fix `FailedParserConstructionCloseTest` ran 12 tests, 0 failing; the parent is build-only (no
  landed class there), and the transplant of the landed class onto the parent failed 10 of 12. J7 takes `tests-run` and
  `builds` as enough for Q1–Q10. The record below says 3 asked, 3 ready, 0 withheld.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-jackson-core-1693-3242c3e4a84d/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1693: landed-tests at `tests-run` (parent `0bbc66d7d41a0f92f59316b4367fce3b94dca398`, fix `67f2d5fea86c02ef951f1513e29c1c579419de46`), https://github.com/fasterxml/jackson-core/pull/1693
- pr-1693: rebuilt-inputs at `builds` (parent `0bbc66d7d41a0f92f59316b4367fce3b94dca398`, fix `67f2d5fea86c02ef951f1513e29c1c579419de46`), https://github.com/fasterxml/jackson-core/pull/1693
- pr-1693: caller-runtime at `builds` (parent `0bbc66d7d41a0f92f59316b4367fce3b94dca398`, fix `67f2d5fea86c02ef951f1513e29c1c579419de46`), https://github.com/fasterxml/jackson-core/pull/1693
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/pr-jackson-core-1693-3242c3e4a84d/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-jackson-core-1693-3242c3e4a84d/input-lock.json` (pinned, 7 entries).

### What is ready, at which level, by which receipt

- pr-1693: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ce697eca8d954eba0fd390b84094849d19849caeb0ce3539302d57f53d97838b.json` (1 fetch run and 1 offline run(s), 12 test(s) executed). Lock entries: `revision:jackson-core@0bbc66d7d41a0f92f59316b4367fce3b94dca398`, `revision:jackson-core@67f2d5fea86c02ef951f1513e29c1c579419de46`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-223929-pr-jackson-core-1693-pr-1693-landed-tests-2e0576f6`: recorded-elsewhere.
- pr-1693: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/dc1073f2d6916d98869fa3ea0278bc99850dce42030dabd33bdc7154610d7a93.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@113f6a1c10d68bc7d5c68e3f32e460fb9ed3059d`, `revision:jackson-core@0bbc66d7d41a0f92f59316b4367fce3b94dca398`, `revision:jackson-core@67f2d5fea86c02ef951f1513e29c1c579419de46`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-223929-pr-jackson-core-1693-pr-1693-rebuilt-inpu-fdf6992b`: recorded-elsewhere.
- pr-1693: caller-runtime at `builds`, by receipt `verification/readiness/receipts/ff3dd36589f0ca84bc437c4df206f69976536c8fc62f538f3eb99c44ec752823.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@0bbc66d7d41a0f92f59316b4367fce3b94dca398`, `revision:jackson-core@67f2d5fea86c02ef951f1513e29c1c579419de46`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261203-223929-pr-jackson-core-1693-pr-1693-caller-runti-c43c5842`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1693: Kept the Proof Workflow's request and immutable pair (parent 0bbc66d7d41a0f92f59316b4367fce3b94dca398, fix 67f2d5fea86c02ef951f1513e29c1c579419de46), with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): That mirror already holds both pins by their commit ids, so the pin job clones nothing for jackson-core; the pins are unchanged. The submitted head 499b3a1f is not in the mirror and is not needed: it shares its tree with the landing
- J2. pr-1693: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven 3.10.0 on this machine's JDK 21.0.13+9 (the build profile's JDK and the plan's observation version 21), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's) By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): The same configuration readied the sibling Jackson Core #1698 setup (receipts dfb77acf7b3f and 1945dec9ba36) on the same machine; both pins here are a single-module Maven build whose root POMs state Java 17 source/target, which JDK 21 compiles
- J3. pr-1693: Rebuild the parent tools.jackson:jackson-base (with tools.jackson:jackson-bom) at 3.1.7-SNAPSHOT from FasterXML/jackson-bom, branch 3.1, by the one rule (skill step 4), from the start rather than after a first withheld resolution; the source jackson-bom is added with this machine's mirror, and pinNetwork stays fetch so that the pin job brings the mirror's 3.1 branch (which it lacks: it has 2.18 and 3.x) up to date By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): Both pins name that SNAPSHOT parent. jackson-bom 3.1.7 was released 2026-09-21 (tag jackson-bom-3.1.7 in the mirror), after the fix (2026-09-11), and the setup java-pr-project-depth recorded that very coordinate answering HTTP 404 at Central's snapshot repository, Maven Central and the Gradle plugin portal, with no repository on this machine holding it (#1695). Asking for it again would cost a withheld round with a known outcome. Its own parent, com.fasterxml:oss-parent:79, is a release. The parent is then a reconstruction, and every record says so
- J4. pr-1693: Three tasks: landed-tests at tests-run (the landed FailedParserConstructionCloseTest at the fix, and the parent side as the template decides), rebuilt-inputs at builds (the parent POMs), and caller-runtime at builds, the same template step on the same spec under the name the registered plan's route uses (setupTask caller-runtime, observation JDK 21) By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): The brief cites the landed test's assertions as upstream evidence to keep identifiable, so a seen run of it at the fix is asked for; the parent does not have that class (InputStreamInitTest is what it holds), so its side is build-only unless the template finds otherwise. Adapting the landed test or the toy binary backend to the parent (Q6) is domain work, not setup. The Proof Workflow looks the original JARs and ordered runtime closure up by the task name caller-runtime
- J5. pr-1693: routingIndex names llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.routing.json by its SHA-256; no routingSubject By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): Its one position is this pair with the decision build-proof. The executable row is subject-717b9bb83eab (shipped-runtime, original-jvm), which caller-runtime serves; subject-ce32392dd550 (scope, pinned-source) and subject-54c12695335f (open, release notes) need only the pinned blobs, which the mirror holds, and no task
- J6. pr-1693: No earlier receipt reused; EW-1 (examples/555-jackson-utf32-refill/caller/PublicCaller.java at 1c5d83f5) and the #1695 writer caller need no setup By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): No receipt covers this pair (the brief says so; the #1695 setup was released inputs at other pins). Both fixtures are caller-side source files the domain agent adapts and compiles against the caller-runtime JARs, using only jackson-core's public API; the small local file Q1, Q2 and Q9 need is the caller's own fixture at run time
- J7. pr-1693: Took landed-tests at tests-run (readiness ce697eca8d95) and caller-runtime at builds (readiness ff3dd36589f0) as enough for the brief's claims Q1-Q10, and asked for no further task. By the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): Both receipts are ready with an enforced no-network proof on JDK 21.0.13+9 (Adoptium), the brief's observation JVM. At the fix, FailedParserConstructionCloseTest ran 12 tests with 0 failures; the parent holds no landed test class (build only), and the transplant of the landed class onto the parent failed 10 of 12 (the json/binary File, Path and byte-array close cases), so the landed test separates the two pins. caller-runtime keeps one jackson-core 3.1.7-SNAPSHOT JAR a pin (fastdoubleparser shaded; no other runtime entry) with its member hashes, the five changed classes named and a binding control that holds. Q1-Q10 are public calls on those JARs plus caller code (failing decorators, recording pools, Q6's toy BinaryTSFactory backend adapted from the landed test), which is the domain agent's work and needs no further prepared input. Both JARs build on the reconstructed parent POM (jackson-base 3.1.7-SNAPSHOT from jackson-bom 113f6a1c10d6), so they are builds of the pinned sources, not published artifacts.

### What a domain agent may and may not rely on

**May rely on:**

- pr-1693 landed-tests: ready at `tests-run` by receipt `ce697eca8d95`: the task ran through with no network on the base and the bundle the receipt names, and 12 test(s) executed.
- pr-1693 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ce697eca8d95 --module MODULE`), not by hand.
- pr-1693 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1693 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ce697eca8d95 --module MODULE`), not by hand.
- pr-1693 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1693 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1693 rebuilt-inputs: ready at `builds` by receipt `dc1073f2d691`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1693 rebuilt-inputs: its inputs were rebuilt (jackson-bom at 113f6a1c10d6, committed 2026-08-14T19:50:39+00:00) and kept as the tree cf06300ed5de (2 file(s)), which the case's other tasks read at their door.
- pr-1693 caller-runtime: ready at `builds` by receipt `ff3dd36589f0`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1693 caller-runtime: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ff3dd36589f0 --module MODULE`), not by hand.
- pr-1693 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1693 caller-runtime: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ff3dd36589f0 --module MODULE`), not by hand.
- pr-1693 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-1693 caller-runtime: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- pr-1693: Kept the Proof Workflow's request and immutable pair (parent 0bbc66d7d41a0f92f59316b4367fce3b94dca398, fix 67f2d5fea86c02ef951f1513e29c1c579419de46), with two corrections: the source's mirror is this machine's existing bare mirror ~/.cache/in-the-loop/git-mirrors/jackson-core.git (the named fasterxml/jackson-core.git does not exist), and its url uses the FasterXML organisation as the runner's source list spells it (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): That mirror already holds both pins by their commit ids, so the pin job clones nothing for jackson-core; the pins are unchanged. The submitted head 499b3a1f is not in the mirror and is not needed: it shares its tree with the landing)
- pr-1693: Build configuration: the task template (landed-tests) with the runtime closure kept, Maven 3.10.0 on this machine's JDK 21.0.13+9 (the build profile's JDK and the plan's observation version 21), resolving from the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's) (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): The same configuration readied the sibling Jackson Core #1698 setup (receipts dfb77acf7b3f and 1945dec9ba36) on the same machine; both pins here are a single-module Maven build whose root POMs state Java 17 source/target, which JDK 21 compiles)
- pr-1693: Rebuild the parent tools.jackson:jackson-base (with tools.jackson:jackson-bom) at 3.1.7-SNAPSHOT from FasterXML/jackson-bom, branch 3.1, by the one rule (skill step 4), from the start rather than after a first withheld resolution; the source jackson-bom is added with this machine's mirror, and pinNetwork stays fetch so that the pin job brings the mirror's 3.1 branch (which it lacks: it has 2.18 and 3.x) up to date (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): Both pins name that SNAPSHOT parent. jackson-bom 3.1.7 was released 2026-09-21 (tag jackson-bom-3.1.7 in the mirror), after the fix (2026-09-11), and the setup java-pr-project-depth recorded that very coordinate answering HTTP 404 at Central's snapshot repository, Maven Central and the Gradle plugin portal, with no repository on this machine holding it (#1695). Asking for it again would cost a withheld round with a known outcome. Its own parent, com.fasterxml:oss-parent:79, is a release. The parent is then a reconstruction, and every record says so)
- pr-1693: Three tasks: landed-tests at tests-run (the landed FailedParserConstructionCloseTest at the fix, and the parent side as the template decides), rebuilt-inputs at builds (the parent POMs), and caller-runtime at builds, the same template step on the same spec under the name the registered plan's route uses (setupTask caller-runtime, observation JDK 21) (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): The brief cites the landed test's assertions as upstream evidence to keep identifiable, so a seen run of it at the fix is asked for; the parent does not have that class (InputStreamInitTest is what it holds), so its side is build-only unless the template finds otherwise. Adapting the landed test or the toy binary backend to the parent (Q6) is domain work, not setup. The Proof Workflow looks the original JARs and ordered runtime closure up by the task name caller-runtime)
- pr-1693: routingIndex names llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.routing.json by its SHA-256; no routingSubject (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): Its one position is this pair with the decision build-proof. The executable row is subject-717b9bb83eab (shipped-runtime, original-jvm), which caller-runtime serves; subject-ce32392dd550 (scope, pinned-source) and subject-54c12695335f (open, release notes) need only the pinned blobs, which the mirror holds, and no task)
- pr-1693: No earlier receipt reused; EW-1 (examples/555-jackson-utf32-refill/caller/PublicCaller.java at 1c5d83f5) and the #1695 writer caller need no setup (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): No receipt covers this pair (the brief says so; the #1695 setup was released inputs at other pins). Both fixtures are caller-side source files the domain agent adapts and compiles against the caller-runtime JARs, using only jackson-core's public API; the small local file Q1, Q2 and Q9 need is the caller's own fixture at run time)
- pr-1693: Took landed-tests at tests-run (readiness ce697eca8d95) and caller-runtime at builds (readiness ff3dd36589f0) as enough for the brief's claims Q1-Q10, and asked for no further task. (the setup agent of llm-dlc/loops/pr-jackson-core-1693-3242c3e4a84d-brief.md (Claude Opus 5.5): Both receipts are ready with an enforced no-network proof on JDK 21.0.13+9 (Adoptium), the brief's observation JVM. At the fix, FailedParserConstructionCloseTest ran 12 tests with 0 failures; the parent holds no landed test class (build only), and the transplant of the landed class onto the parent failed 10 of 12 (the json/binary File, Path and byte-array close cases), so the landed test separates the two pins. caller-runtime keeps one jackson-core 3.1.7-SNAPSHOT JAR a pin (fastdoubleparser shaded; no other runtime entry) with its member hashes, the five changed classes named and a binding control that holds. Q1-Q10 are public calls on those JARs plus caller code (failing decorators, recording pools, Q6's toy BinaryTSFactory backend adapted from the landed test), which is the domain agent's work and needs no further prepared input. Both JARs build on the reconstructed parent POM (jackson-base 3.1.7-SNAPSHOT from jackson-bom 113f6a1c10d6), so they are builds of the pinned sources, not published artifacts.)

**May not rely on:**

- pr-1693 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- pr-1693 landed-tests: an unreleased input is a reconstruction: jackson-bom at 113f6a1c10d6 (3.1.7-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree cf06300ed5de. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- pr-1693 caller-runtime: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- pr-1693 caller-runtime: an unreleased input is a reconstruction: jackson-bom at 113f6a1c10d6 (3.1.7-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree cf06300ed5de. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- revision `0bbc66d7d41a0f92f59316b4367fce3b94dca398` of jackson-core is pinned by its id alone: its signature is missing.
- revision `67f2d5fea86c02ef951f1513e29c1c579419de46` of jackson-core is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `113f6a1c10d68bc7d5c68e3f32e460fb9ed3059d` of jackson-bom is pinned by its id alone: its signature is missing.
