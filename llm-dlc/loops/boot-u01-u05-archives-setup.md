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
- which signature keys were used; all eight commits are unsigned and pinned by id (J3).

## Where it stands

Both pin jobs passed and the input lock is pinned (11 entries). The five task jobs (batch `boot-u01-u05-archives`)
wait for their resolution jobs, which the watcher admits with `python3 jobs/pipeline.py resolve`. The record below
is written again when the receipts are in.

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

Nothing.

### What was withheld, and why

- U01: landed-tests at `tests-run`: waiting: readiness c6ce7d34aa23 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- U02: landed-tests at `tests-run`: waiting: readiness cfb2bd879573 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- U03: landed-tests at `tests-run`: waiting: readiness 680e9ab354f5 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- U04: landed-tests at `tests-run`: waiting: readiness 6b745a1c8477 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)
- U05: landed-tests at `tests-run`: waiting: readiness 29f25ece4696 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U01-U05 By setup agent of boot-u01-u05-archives (Claude Opus 5.5): The brief is a Brief Workflow entry of kind pull-requests (queue journal 2026-12-14T13:15:08Z, added with generate=none), identical to the run input ac477575, not a Proof Workflow brief or an imported whole brief: it has no .routing.json sibling in the repository, and the pack's optional whole-brief import (boot-u01-u05-archives.import.json) was not used. Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label, as spring-03-boot did.
- J2. Every case uses the task template at tests-run with the runtime closure of loader/spring-boot-loader By setup agent of boot-u01-u05-archives (Claude Opus 5.5): All five landings change org.springframework.boot.loader.zip (ZipContent, and for U05 ZipEndOfCentralDirectoryRecord) in loader/spring-boot-loader, and each changes ZipContentTests, so the template runs a landed regression class at the fix and, where the parent holds it, at the parent. The brief asks for the original module on each side with an independently compiled caller, the ordered classpath and artifact digests; the closure keeps the module jar and its resolved runtime scope by digest. Read a caller's class path with python3 jobs/classpath.py write RECEIPT --module loader/spring-boot-loader, never by hand. U03's fix and U04's parent are the same commit (0ca82d92), as are U04's fix and U02's parent (1ddecc2a); each case is still built in its own task, as the brief asks reuse only where pins and inputs match.
- J3. Signatures are checked against the keys the S01-S50 Spring Boot setup retained; no key was looked up By setup agent of boot-u01-u05-archives (Claude Opus 5.5): ~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys is the folder a Spring Boot batch's setup retained, as spring-03-boot used. The pin job found all eight distinct revisions unsigned (signature state missing), so each is pinned by its commit id alone; none failed to verify.

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- U01 landed-tests: no readiness yet (waiting).
- U02 landed-tests: no readiness yet (waiting).
- U03 landed-tests: no readiness yet (waiting).
- U04 landed-tests: no readiness yet (waiting).
- U05 landed-tests: no readiness yet (waiting).
- revision `f1bbcc46885e5355368e45b8786538004328d666` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `686fa06c0e1d285a87dc13c8669f04b1fb7716f3` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `1ddecc2ae6b619886f44021a713df4e568d61dfe` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e0b90288665c06d4bead5624c61a32c2fa495895` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `0ca82d92a8be36c463f562d0739e5fa8952cf7bc` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `5b1c53df9816de2afbab721bcdbb6f7f092d5c0b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `7814f5327a8ee30be2012969b579c64eb18d6355` of spring-boot is pinned by its id alone: unsigned (no signature).
