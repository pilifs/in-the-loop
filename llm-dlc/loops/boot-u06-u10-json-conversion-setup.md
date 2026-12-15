# Setup for boot-u06-u10-json-conversion

The setup agent (Claude Opus 5.5) set up [`boot-u06-u10-json-conversion.md`](boot-u06-u10-json-conversion.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u06-u10-json-conversion/`](../../verification/setups/boot-u06-u10-json-conversion/).

The case labels `U06`–`U10` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source (core/spring-boot) |
|---|---|---|---|---|
| U06 | #52179 | `686fa06c` | `a6332d94` | `json/BasicJsonParser.java` |
| U07 | #52182 | `14793c32` | `ff4b7a2f` | `json/BasicJsonParser.java` |
| U08 | #52843 | `e3f7b5b6` | `936fa10b` | `json/JsonValueWriter.java` |
| U09 | #51464 | `61a62d56` | `30f54169` | `json/AppendableByteArray.java` |
| U10 | #51892 | `9e935889` | `e4b2ecf9` | `convert/PeriodStyle.java` |

U06's parent `686fa06c` is also U01's fix in boot-u01-u05-archives. U06's fix (`a6332d94`) and U07's parent
(`14793c32`) differ. Each case is built in its own task.

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u06-u10-json-conversion/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` held five of the ten commits (`686fa06c`, `e3f7b5b6`,
  `936fa10b`, `61a62d56`, `30f54169`), so the pin job (`pinNetwork: fetch`) fetches the rest from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of
  `core/spring-boot`: each side's original module jar and its resolved runtime scope by digest. Each landing changed
  a test class beside its main class, which the template runs at the fix and, where the parent holds it, at the
  parent (the abstract `AbstractJsonParserTests` through its concrete subclasses).
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json), with
  its conditional `-x :buildSrc:test` rule) and from each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`, with the runtime closure of `core/spring-boot`.
- **J3:** the first pin job (`…-pin-d108a336`) passed, but `setup.py lock` refused its output. The runner's newer
  `setup.py` (change `ouzystkp`, not on develop) recorded the mirror it unshallowed as `how: unshallowed`, which
  `jobs/schema/input-lock.schema.json` does not list. Setup changes nothing under `jobs/` and did not write the lock
  by hand; the defect is reported. After that job the mirror held all ten pins and was no longer shallow, so the
  second pin (`…-pin-3b3cd063`), which `expand`'s tools needed anyway, recorded it as `held`, and its lock was
  written: pinned, 15 entries.
- **J4:** `tests-run` is enough for setup on every case. All five task jobs passed offline. The landed classes pass
  at the fix and at the parent. Run against the parent's main code (the template's transplant step), they fail on
  exactly the landed regressions. The brief's own rows (U06.4's 2^53+1, U07.5's escaped brace, U08's name
  processor, U09's reversed surrogates and stream path, U10's annotated field) are left to the domain agent's
  observations on the kept jars.
- **J5:** U06 and U07 (Boot 4.0.10-SNAPSHOT) resolved SNAPSHOT dependencies as repo.spring.io serves them today.
  Only reactor-netty 1.3.8-SNAPSHOT (2026-10-22) postdates the pins, and BasicJsonParser does not use it. The
  domain agent should still report the spring-core 7.0.10 snapshot on its classpath. U08 to U10 use released
  Spring Framework jars (7.0.11 for U08, 7.0.9 for U09 and U10).

`expand` read JDK 25.0.5 from the profile and each pin's Gradle wrapper: 9.8.1 for U06 and U07, 9.9.2 for U08, and
9.7.0 for U09 and U10. It set the profile's `skip-buildsrc-tests` for every case.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u06-u10-json-conversion/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U06: landed-tests at `tests-run` (parent `686fa06c0e1d285a87dc13c8669f04b1fb7716f3`, fix `a6332d94a1f07bbe302db96c7e03022f95f238c9`), https://github.com/spring-projects/spring-boot/pull/52179
- U07: landed-tests at `tests-run` (parent `14793c32c8e17333b38dbc52b751054ed1ad0951`, fix `ff4b7a2f6004207d08693c8115dacb47a9e1f758`), https://github.com/spring-projects/spring-boot/pull/52182
- U08: landed-tests at `tests-run` (parent `e3f7b5b6192dd66b724a2b1149aadb0595229de7`, fix `936fa10b9e23e4f001fb7d47435021fb7be9c860`), https://github.com/spring-projects/spring-boot/pull/52843
- U09: landed-tests at `tests-run` (parent `61a62d56d8a59f45da2b6365246cfe2928c7cf67`, fix `30f5416951eb81f71c28a4b20756afd268f20ef5`), https://github.com/spring-projects/spring-boot/pull/51464
- U10: landed-tests at `tests-run` (parent `9e93588936652588e8ed399c7a9741e0ec3db4e9`, fix `e4b2ecf93423f99f8224768b7e981be7e462300d`), https://github.com/spring-projects/spring-boot/pull/51892
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u06-u10-json-conversion/request.json`, asked by the setup agent of llm-dlc/loops/boot-u06-u10-json-conversion.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u06-u10-json-conversion/input-lock.json` (pinned, 15 entries).

### What is ready, at which level, by which receipt

- U06: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ede5db7d02c5c6687625e957aa8adfa154e35dec08a7fcd69c27f9384c05a708.json` (1 fetch run and 1 offline run(s), 214 test(s) executed). Lock entries: `revision:spring-boot@686fa06c0e1d285a87dc13c8669f04b1fb7716f3`, `revision:spring-boot@a6332d94a1f07bbe302db96c7e03022f95f238c9`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-061451-boot-u06-u10-json-co-u06-landed-tests-1ffd709c`: passed.
- U07: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/962fe1d90efeacdbd6fab4b715ae46e74def72e347ee16452cb8dfac3da45050.json` (1 fetch run and 1 offline run(s), 244 test(s) executed). Lock entries: `revision:spring-boot@14793c32c8e17333b38dbc52b751054ed1ad0951`, `revision:spring-boot@ff4b7a2f6004207d08693c8115dacb47a9e1f758`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-061451-boot-u06-u10-json-co-u07-landed-tests-9b8ad733`: passed.
- U08: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9cf93d2118431a138402a2cba549c69ed19248596a7fe6443e6616cbe1cf5d7c.json` (1 fetch run and 1 offline run(s), 175 test(s) executed). Lock entries: `revision:spring-boot@936fa10b9e23e4f001fb7d47435021fb7be9c860`, `revision:spring-boot@e3f7b5b6192dd66b724a2b1149aadb0595229de7`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-061451-boot-u06-u10-json-co-u08-landed-tests-cc0d77b3`: passed.
- U09: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0b30dc55733f81832ee37e58ac2ed25d8a454915e8212f9ef2e8e2aadaf797ec.json` (1 fetch run and 1 offline run(s), 42 test(s) executed). Lock entries: `revision:spring-boot@30f5416951eb81f71c28a4b20756afd268f20ef5`, `revision:spring-boot@61a62d56d8a59f45da2b6365246cfe2928c7cf67`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-061451-boot-u06-u10-json-co-u09-landed-tests-368a6eed`: passed.
- U10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6d6090ad43abe3041cf21daccf23187e8f5b136d9102575659839f9fb6d363fc.json` (1 fetch run and 1 offline run(s), 76 test(s) executed). Lock entries: `revision:spring-boot@9e93588936652588e8ed399c7a9741e0ec3db4e9`, `revision:spring-boot@e4b2ecf93423f99f8224768b7e981be7e462300d`, `tool:gradle-9.7.0`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-061451-boot-u06-u10-json-co-u10-landed-tests-4b197fe7`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U06-U10 By setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief: it has no .routing.json sibling in the repository (briefs/accepted and llm-dlc/loops hold only the .md), and no whole-brief import file exists. Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label, as boot-u01-u05-archives and spring-03-boot did.
- J2. Every case uses the task template at tests-run with the runtime closure of core/spring-boot By setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): All five landings change one main class in core/spring-boot (BasicJsonParser for U06 and U07, JsonValueWriter for U08, AppendableByteArray for U09, PeriodStyle for U10) and each changes a test class beside it (AbstractJsonParserTests, which the template runs through its concrete subclasses BasicJsonParserTests, JacksonJsonParserTests and GsonJsonParserTests; JsonWriterTests; WritableJsonTests and AppendableByteArrayTests; PeriodStyleTests and PeriodToStringConverterTests), so the template runs a landed regression at the fix and, where the parent holds it, at the parent. Every claim targets shipped-runtime with the original module, ordered dependencies and an observation JVM; the closure keeps each side's core/spring-boot jar and its resolved runtime scope (spring-core's conversion support for U10's ApplicationConversionService) by digest. Read a caller's class path with python3 jobs/classpath.py write RECEIPT --module core/spring-boot, never by hand. U06's parent (686fa06c) is U01's fix in boot-u01-u05-archives; each case is still built in its own task.
- J3. The first pin's lock was refused, not written by hand; setup went on with expand and a second pin, whose lock is the one relied on By setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): Pin job 20261215-061451-boot-u06-u10-json-co-pin-d108a336 passed, but setup.py lock refused what it composed: entries/0/how 'unshallowed' is not one of ['held', 'cloned', 'fetched']. The runner's checkout (~/code/in-the-loop at change ouzystkp, aca4df77, Slice 3.3, not on develop) unshallows a shallow mirror and records how='unshallowed', while jobs/schema/input-lock.schema.json in both that checkout and this workspace (develop 700fee8a) still lists only held, cloned and fetched. That is a defect in jobs/, which setup does not change; it is reported for whoever owns the slice. Reading the mirror afterwards (git rev-parse --is-shallow-repository: false) shows it now holds all ten pins, so the second pin, which expand's new tools require anyway, should find every pin held. If its lock is refused the same way, the pin step stops and is reported.
- J4. tests-run is enough for setup on every case: each landed regression is seen to fail on the parent's code and pass on the fix, and the 21 claims themselves are left to the domain agent's own observations By setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): All five task jobs passed offline (receipts ede5db7d02c5, 962fe1d90efe, 9cf93d211843, 0b30dc55733f, 6d6090ad43ab). At each fix the landed classes passed with no failure (U06 116 tests, U07 128, U08 88, U09 23, U10 39) and at each parent its own tests passed (98, 116, 87, 19, 37). The template's transplant step, the fix's test classes on the parent's main code, failed on exactly the landed regressions: U06 the BasicJsonParserTests whitespace-before/after-comma tests, U07 the quoted brace and bracket tests including stringContainingClosingBraceWithNestedMap, U08 JsonWriterTests$PathFilterTests.filteringMemberAfterEmptyNameSiblingInNestedMap, U09 the AppendableByteArrayTests surrogate tests and WritableJsonTests toByteArray, U10 PeriodStyleTests.printSimpleWhenZeroWithUnitShouldPrintInUnit and both PeriodToStringConverterTests variants (per-side summaries in verification/setups/boot-u06-u10-json-conversion/out/CASE/landed-tests/tests-{fix,parent,transplant}.json of the job results). So each case's build, both sides' core/spring-boot jars and their runtime closures are proved usable, and the landed change is shown to be the one the PR describes. The brief's rows go beyond the upstream tests (U06.4's 2^53+1 value, U07.5's escaped brace, U08's name processor and root city, U09's reversed surrogates and stream path, U10's annotated-field conversion): those are the domain agent's observations on the kept jars, through python3 jobs/classpath.py write RECEIPT --module core/spring-boot, with a caller compiled once; setup ran none of them and claims nothing about them.
- J5. U06: U06 and U07 resolved SNAPSHOT dependencies as repo.spring.io serves them now; only reactor-netty postdates the pins, and it is outside the classes the brief observes By setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): Both builds (Boot 4.0.x maintenance line at the pins) declare SNAPSHOT versions, and the receipts' snapshotDrift lists 39 modules timestamped 2026-10-12 to 2026-10-26: Spring Framework 7.0.10-SNAPSHOT (spring-core, spring-beans, spring-context) at 2026-10-16T10:43:57Z, micrometer 1.16.8-SNAPSHOT at 10-15, reactor-core 3.8.8-SNAPSHOT at 10-16, spring-data 4.0.8-SNAPSHOT at 10-14, all before U06's parent (686fa06c, 2026-10-20T17:09Z) and U07's (14793c32, 2026-10-21T07:16Z). Only reactor-netty-core and reactor-netty-http 1.3.8-SNAPSHOT (2026-10-22T06:19Z) are newer than both pins. BasicJsonParser has no dependency on them, so the snapshot set does not change what U06 and U07 observe; the domain agent should still record the spring-core snapshot (7.0.10-20261016.104357-125) on the classpath it reports, as the brief asks for any dependency mismatch. U08 (936fa10b), U09 and U10 resolved released Spring Framework jars (U08: 7.0.11 from the local s-full-mirror) and carry no snapshot drift.

### What a domain agent may and may not rely on

**May rely on:**

- U06 landed-tests: ready at `tests-run` by receipt `ede5db7d02c5`: the task ran through with no network on the base and the bundle the receipt names, and 214 test(s) executed.
- U06 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ede5db7d02c5 --module MODULE`), not by hand.
- U06 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U06 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U06 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write ede5db7d02c5 --module MODULE`), not by hand.
- U06 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U06 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U06 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U07 landed-tests: ready at `tests-run` by receipt `962fe1d90efe`: the task ran through with no network on the base and the bundle the receipt names, and 244 test(s) executed.
- U07 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 962fe1d90efe --module MODULE`), not by hand.
- U07 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U07 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U07 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 962fe1d90efe --module MODULE`), not by hand.
- U07 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U07 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U07 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U08 landed-tests: ready at `tests-run` by receipt `9cf93d211843`: the task ran through with no network on the base and the bundle the receipt names, and 175 test(s) executed.
- U08 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 9cf93d211843 --module MODULE`), not by hand.
- U08 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U08 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U08 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 9cf93d211843 --module MODULE`), not by hand.
- U08 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U08 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U08 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U09 landed-tests: ready at `tests-run` by receipt `0b30dc55733f`: the task ran through with no network on the base and the bundle the receipt names, and 42 test(s) executed.
- U09 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0b30dc55733f --module MODULE`), not by hand.
- U09 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U09 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U09 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0b30dc55733f --module MODULE`), not by hand.
- U09 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U09 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U09 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U10 landed-tests: ready at `tests-run` by receipt `6d6090ad43ab`: the task ran through with no network on the base and the bundle the receipt names, and 76 test(s) executed.
- U10 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6d6090ad43ab --module MODULE`), not by hand.
- U10 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U10 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U10 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6d6090ad43ab --module MODULE`), not by hand.
- U10 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U10 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U10 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- The first pin's lock was refused, not written by hand; setup went on with expand and a second pin, whose lock is the one relied on (setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): Pin job 20261215-061451-boot-u06-u10-json-co-pin-d108a336 passed, but setup.py lock refused what it composed: entries/0/how 'unshallowed' is not one of ['held', 'cloned', 'fetched']. The runner's checkout (~/code/in-the-loop at change ouzystkp, aca4df77, Slice 3.3, not on develop) unshallows a shallow mirror and records how='unshallowed', while jobs/schema/input-lock.schema.json in both that checkout and this workspace (develop 700fee8a) still lists only held, cloned and fetched. That is a defect in jobs/, which setup does not change; it is reported for whoever owns the slice. Reading the mirror afterwards (git rev-parse --is-shallow-repository: false) shows it now holds all ten pins, so the second pin, which expand's new tools require anyway, should find every pin held. If its lock is refused the same way, the pin step stops and is reported.)
- tests-run is enough for setup on every case: each landed regression is seen to fail on the parent's code and pass on the fix, and the 21 claims themselves are left to the domain agent's own observations (setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): All five task jobs passed offline (receipts ede5db7d02c5, 962fe1d90efe, 9cf93d211843, 0b30dc55733f, 6d6090ad43ab). At each fix the landed classes passed with no failure (U06 116 tests, U07 128, U08 88, U09 23, U10 39) and at each parent its own tests passed (98, 116, 87, 19, 37). The template's transplant step, the fix's test classes on the parent's main code, failed on exactly the landed regressions: U06 the BasicJsonParserTests whitespace-before/after-comma tests, U07 the quoted brace and bracket tests including stringContainingClosingBraceWithNestedMap, U08 JsonWriterTests$PathFilterTests.filteringMemberAfterEmptyNameSiblingInNestedMap, U09 the AppendableByteArrayTests surrogate tests and WritableJsonTests toByteArray, U10 PeriodStyleTests.printSimpleWhenZeroWithUnitShouldPrintInUnit and both PeriodToStringConverterTests variants (per-side summaries in verification/setups/boot-u06-u10-json-conversion/out/CASE/landed-tests/tests-{fix,parent,transplant}.json of the job results). So each case's build, both sides' core/spring-boot jars and their runtime closures are proved usable, and the landed change is shown to be the one the PR describes. The brief's rows go beyond the upstream tests (U06.4's 2^53+1 value, U07.5's escaped brace, U08's name processor and root city, U09's reversed surrogates and stream path, U10's annotated-field conversion): those are the domain agent's observations on the kept jars, through python3 jobs/classpath.py write RECEIPT --module core/spring-boot, with a caller compiled once; setup ran none of them and claims nothing about them.)
- U06: U06 and U07 resolved SNAPSHOT dependencies as repo.spring.io serves them now; only reactor-netty postdates the pins, and it is outside the classes the brief observes (setup agent of boot-u06-u10-json-conversion (Claude Opus 5.5): Both builds (Boot 4.0.x maintenance line at the pins) declare SNAPSHOT versions, and the receipts' snapshotDrift lists 39 modules timestamped 2026-10-12 to 2026-10-26: Spring Framework 7.0.10-SNAPSHOT (spring-core, spring-beans, spring-context) at 2026-10-16T10:43:57Z, micrometer 1.16.8-SNAPSHOT at 10-15, reactor-core 3.8.8-SNAPSHOT at 10-16, spring-data 4.0.8-SNAPSHOT at 10-14, all before U06's parent (686fa06c, 2026-10-20T17:09Z) and U07's (14793c32, 2026-10-21T07:16Z). Only reactor-netty-core and reactor-netty-http 1.3.8-SNAPSHOT (2026-10-22T06:19Z) are newer than both pins. BasicJsonParser has no dependency on them, so the snapshot set does not change what U06 and U07 observe; the domain agent should still record the spring-core snapshot (7.0.10-20261016.104357-125) on the classpath it reports, as the brief asks for any dependency mismatch. U08 (936fa10b), U09 and U10 resolved released Spring Framework jars (U08: 7.0.11 from the local s-full-mirror) and carry no snapshot drift.)

**May not rely on:**

- revision `686fa06c0e1d285a87dc13c8669f04b1fb7716f3` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a6332d94a1f07bbe302db96c7e03022f95f238c9` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `14793c32c8e17333b38dbc52b751054ed1ad0951` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `ff4b7a2f6004207d08693c8115dacb47a9e1f758` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e3f7b5b6192dd66b724a2b1149aadb0595229de7` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `936fa10b9e23e4f001fb7d47435021fb7be9c860` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `61a62d56d8a59f45da2b6365246cfe2928c7cf67` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `30f5416951eb81f71c28a4b20756afd268f20ef5` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9e93588936652588e8ed399c7a9741e0ec3db4e9` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e4b2ecf93423f99f8224768b7e981be7e462300d` of spring-boot is pinned by its id alone: unsigned (no signature).
