# Setup for boot-u01-u05-archives

The setup agent (Claude Opus 5.5) set up [`boot-u01-u05-archives.md`](boot-u01-u05-archives.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u01-u05-archives/`](../../verification/setups/boot-u01-u05-archives/).

The case labels `U01`–`U05` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source |
|---|---|---|---|---|
| U01 | #52253 | `f1bbcc46` | `686fa06c` | `ZipContent.java` |
| U02 | #52299 | `1ddecc2a` | `b6f10bcb` | `ZipContent.java` |
| U03 | #52298 | `e0b90288` | `0ca82d92` | `ZipContent.java` |
| U04 | #52254 | `0ca82d92` | `1ddecc2a` | `ZipContent.java` |
| U05 | #52255 | `5b1c53df` | `7814f532` | `ZipEndOfCentralDirectoryRecord.java` |

Two commits are shared between cases: U03's fix is U04's parent (`0ca82d92`), and U04's fix is U02's parent
(`1ddecc2a`). The five cases have eight distinct commits. Each case is still built in its own task.

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u01-u05-archives/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` held one of the eight commits (`7814f532`), so the pin
  job (`pinNetwork: fetch`) fetches the rest from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of
  `loader/spring-boot-loader`: each side's original module jar and its resolved runtime scope by digest. Each landing
  changed `ZipContentTests`, which the template runs at the fix and, where the parent holds it, at the parent.
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json)) and
  from each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons:

- no routing index and no comparison registration, because the brief is a Brief Workflow entry with no routing
  record (J1);
- one runtime closure, `loader/spring-boot-loader`, and `tests-run` for every case (J2);
- which signature keys were used; all eight commits are unsigned and pinned by id (J3);
- the five receipts are accepted as they stand, including an empty runtime closure: the loader's only main
  dependency is `compileOnly` spring-core at all eight pins, so its runtime scope is empty, and the module jar
  itself is bound by its bytes (J4).

## Where it stands

**Setup is complete: all five cases are ready at `tests-run`, and nothing was withheld.** Both pin jobs passed and
the input lock is pinned (11 entries). Each case's resolution job fetched its build's inputs once through the door,
then its task job ran offline on that bundle and passed, at the fix and at the parent. The tests executed were 61 for U01, 73 for U02, 65 for U03, 69 for U04 and 87 for U05. All
ten sides bind the `spring-boot-loader` jar the job built to the one its resolution proved.

For the domain agent:

- Build a caller's class path from the receipt: `python3 jobs/classpath.py write KEY --module loader/spring-boot-loader`.
  The keys are U01 `c6ce7d34aa23`, U02 `cfb2bd879573`, U03 `680e9ab354f5`, U04 `6b745a1c8477` and U05 `29f25ece4696`.
- The class path is the module jar alone, because the loader has no runtime dependencies.
- The receipts and the jobs' outputs were collected on another line (result commit `898741a7cc88`). The record
  below was read from there.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u01-u05-archives/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U01: landed-tests at `tests-run` (parent `f1bbcc46885e5355368e45b8786538004328d666`, fix `686fa06c0e1d285a87dc13c8669f04b1fb7716f3`), https://github.com/spring-projects/spring-boot/pull/52253
- U02: landed-tests at `tests-run` (parent `1ddecc2ae6b619886f44021a713df4e568d61dfe`, fix `b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c`), https://github.com/spring-projects/spring-boot/pull/52299
- U03: landed-tests at `tests-run` (parent `e0b90288665c06d4bead5624c61a32c2fa495895`, fix `0ca82d92a8be36c463f562d0739e5fa8952cf7bc`), https://github.com/spring-projects/spring-boot/pull/52298
- U04: landed-tests at `tests-run` (parent `0ca82d92a8be36c463f562d0739e5fa8952cf7bc`, fix `1ddecc2ae6b619886f44021a713df4e568d61dfe`), https://github.com/spring-projects/spring-boot/pull/52254
- U05: landed-tests at `tests-run` (parent `5b1c53df9816de2afbab721bcdbb6f7f092d5c0b`, fix `7814f5327a8ee30be2012969b579c64eb18d6355`), https://github.com/spring-projects/spring-boot/pull/52255
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u01-u05-archives/request.json`, asked by the setup agent of llm-dlc/loops/boot-u01-u05-archives.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u01-u05-archives/input-lock.json` (pinned, 11 entries).

### What is ready, at which level, by which receipt

- U01: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c6ce7d34aa23ea1a51ddafd53607eb00603c8977b6ef8dcbab74eebd07c74981.json` (1 fetch run and 1 offline run(s), 61 test(s) executed). Lock entries: `revision:spring-boot@686fa06c0e1d285a87dc13c8669f04b1fb7716f3`, `revision:spring-boot@f1bbcc46885e5355368e45b8786538004328d666`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-060922-boot-u01-u05-archive-u01-landed-tests-0319a2a5`: passed.
- U02: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/cfb2bd879573a1ce98138b8b20711d74f552e0d3420c1b5314be058c5f0cdffc.json` (1 fetch run and 1 offline run(s), 73 test(s) executed). Lock entries: `revision:spring-boot@1ddecc2ae6b619886f44021a713df4e568d61dfe`, `revision:spring-boot@b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-060922-boot-u01-u05-archive-u02-landed-tests-c06574e6`: passed.
- U03: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/680e9ab354f5e67660de0f9b887fd1a662f8c22a990a76a05cc8aeee5b21f187.json` (1 fetch run and 1 offline run(s), 65 test(s) executed). Lock entries: `revision:spring-boot@0ca82d92a8be36c463f562d0739e5fa8952cf7bc`, `revision:spring-boot@e0b90288665c06d4bead5624c61a32c2fa495895`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-060922-boot-u01-u05-archive-u03-landed-tests-a1c828ed`: passed.
- U04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6b745a1c8477217cbe8bf5d23f0ff13491a6dc2fb954f4739cec7cee260d7ef7.json` (1 fetch run and 1 offline run(s), 69 test(s) executed). Lock entries: `revision:spring-boot@0ca82d92a8be36c463f562d0739e5fa8952cf7bc`, `revision:spring-boot@1ddecc2ae6b619886f44021a713df4e568d61dfe`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-060922-boot-u01-u05-archive-u04-landed-tests-1a87c7b6`: passed.
- U05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/29f25ece46967535926f14f0fdcb18237097b8a7d85b2822626e40f21c2fbb54.json` (1 fetch run and 1 offline run(s), 87 test(s) executed). Lock entries: `revision:spring-boot@5b1c53df9816de2afbab721bcdbb6f7f092d5c0b`, `revision:spring-boot@7814f5327a8ee30be2012969b579c64eb18d6355`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261215-060922-boot-u01-u05-archive-u05-landed-tests-77718002`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U01-U05 By setup agent of boot-u01-u05-archives (Claude Opus 5.5): The brief is a Brief Workflow entry of kind pull-requests (queue journal 2026-12-14T13:15:08Z, added with generate=none), identical to the run input ac477575, not a Proof Workflow brief or an imported whole brief: it has no .routing.json sibling in the repository, and the pack's optional whole-brief import (boot-u01-u05-archives.import.json) was not used. Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label, as spring-03-boot did.
- J2. Every case uses the task template at tests-run with the runtime closure of loader/spring-boot-loader By setup agent of boot-u01-u05-archives (Claude Opus 5.5): All five landings change org.springframework.boot.loader.zip (ZipContent, and for U05 ZipEndOfCentralDirectoryRecord) in loader/spring-boot-loader, and each changes ZipContentTests, so the template runs a landed regression class at the fix and, where the parent holds it, at the parent. The brief asks for the original module on each side with an independently compiled caller, the ordered classpath and artifact digests; the closure keeps the module jar and its resolved runtime scope by digest. Read a caller's class path with python3 jobs/classpath.py write RECEIPT --module loader/spring-boot-loader, never by hand. U03's fix and U04's parent are the same commit (0ca82d92), as are U04's fix and U02's parent (1ddecc2a); each case is still built in its own task, as the brief asks reuse only where pins and inputs match.
- J3. Signatures are checked against the keys the S01-S50 Spring Boot setup retained; no key was looked up By setup agent of boot-u01-u05-archives (Claude Opus 5.5): ~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys is the folder a Spring Boot batch's setup retained, as spring-03-boot used. The pin job found all eight distinct revisions unsigned (signature state missing), so each is pinned by its commit id alone; none failed to verify.
- J4. The five receipts are accepted at tests-run as they stand, including a runtime closure of 0 entries for loader/spring-boot-loader on every side By setup agent of boot-u01-u05-archives (Claude Opus 5.5): At each of the eight pins the module's main dependencies are compileOnly(org.springframework:spring-core) alone (loader/spring-boot-loader/build.gradle at 686fa06c, read from the local mirror), so its resolved runtime scope is empty: 0 entries is the module's real closure, not a missing one. The module jar itself (spring-boot-loader-4.0.10-SNAPSHOT.jar at the fix of U01) is bound to the build each resolution proved, by its bytes, and the binding control on ZipContent$Entry.class holds. A caller's class path for the brief's observations is that jar plus the caller's own classes, written with python3 jobs/classpath.py write KEY --module loader/spring-boot-loader. Each job passed with tests that ran at the fix and at the parent (61, 73, 65, 69 and 87 tests executed for U01-U05), so no case needs a fallback or a released-input stand-in.

### What a domain agent may and may not rely on

**May rely on:**

- U01 landed-tests: ready at `tests-run` by receipt `c6ce7d34aa23`: the task ran through with no network on the base and the bundle the receipt names, and 61 test(s) executed.
- U01 landed-tests: at the fix, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c6ce7d34aa23 --module MODULE`), not by hand.
- U01 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U01 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U01 landed-tests: at the parent, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c6ce7d34aa23 --module MODULE`), not by hand.
- U01 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U01 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U01 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U02 landed-tests: ready at `tests-run` by receipt `cfb2bd879573`: the task ran through with no network on the base and the bundle the receipt names, and 73 test(s) executed.
- U02 landed-tests: at the fix, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write cfb2bd879573 --module MODULE`), not by hand.
- U02 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U02 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U02 landed-tests: at the parent, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write cfb2bd879573 --module MODULE`), not by hand.
- U02 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U02 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U02 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U03 landed-tests: ready at `tests-run` by receipt `680e9ab354f5`: the task ran through with no network on the base and the bundle the receipt names, and 65 test(s) executed.
- U03 landed-tests: at the fix, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 680e9ab354f5 --module MODULE`), not by hand.
- U03 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U03 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U03 landed-tests: at the parent, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 680e9ab354f5 --module MODULE`), not by hand.
- U03 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U03 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U03 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U04 landed-tests: ready at `tests-run` by receipt `6b745a1c8477`: the task ran through with no network on the base and the bundle the receipt names, and 69 test(s) executed.
- U04 landed-tests: at the fix, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6b745a1c8477 --module MODULE`), not by hand.
- U04 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U04 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U04 landed-tests: at the parent, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6b745a1c8477 --module MODULE`), not by hand.
- U04 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U04 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U04 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U05 landed-tests: ready at `tests-run` by receipt `29f25ece4696`: the task ran through with no network on the base and the bundle the receipt names, and 87 test(s) executed.
- U05 landed-tests: at the fix, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 29f25ece4696 --module MODULE`), not by hand.
- U05 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U05 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U05 landed-tests: at the parent, the runtime closure was kept: loader/spring-boot-loader: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 29f25ece4696 --module MODULE`), not by hand.
- U05 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- U05 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- U05 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- The five receipts are accepted at tests-run as they stand, including a runtime closure of 0 entries for loader/spring-boot-loader on every side (setup agent of boot-u01-u05-archives (Claude Opus 5.5): At each of the eight pins the module's main dependencies are compileOnly(org.springframework:spring-core) alone (loader/spring-boot-loader/build.gradle at 686fa06c, read from the local mirror), so its resolved runtime scope is empty: 0 entries is the module's real closure, not a missing one. The module jar itself (spring-boot-loader-4.0.10-SNAPSHOT.jar at the fix of U01) is bound to the build each resolution proved, by its bytes, and the binding control on ZipContent$Entry.class holds. A caller's class path for the brief's observations is that jar plus the caller's own classes, written with python3 jobs/classpath.py write KEY --module loader/spring-boot-loader. Each job passed with tests that ran at the fix and at the parent (61, 73, 65, 69 and 87 tests executed for U01-U05), so no case needs a fallback or a released-input stand-in.)

**May not rely on:**

- revision `f1bbcc46885e5355368e45b8786538004328d666` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `686fa06c0e1d285a87dc13c8669f04b1fb7716f3` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `1ddecc2ae6b619886f44021a713df4e568d61dfe` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e0b90288665c06d4bead5624c61a32c2fa495895` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `0ca82d92a8be36c463f562d0739e5fa8952cf7bc` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `5b1c53df9816de2afbab721bcdbb6f7f092d5c0b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `7814f5327a8ee30be2012969b579c64eb18d6355` of spring-boot is pinned by its id alone: unsigned (no signature).
