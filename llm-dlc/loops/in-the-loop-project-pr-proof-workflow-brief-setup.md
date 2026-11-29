# Setup: From a Java PR link to a formal proof

The setup phase of [`in-the-loop-project-pr-proof-workflow-brief.md`](in-the-loop-project-pr-proof-workflow-brief.md),
done through `/run-setup` (`jobs/setup.py`). Request, task script, lock and record:
[`verification/setups/pr-proof-workflow/`](../../verification/setups/pr-proof-workflow/).

## What was asked

The brief is a Brief Workflow run that builds the Proof Workflow. Of its four exercises, two name a pull request
whose pins are known, and these are the batch:

- **commons-io-879**, [Commons IO #879](https://github.com/apache/commons-io/pull/879): parent
  `16bcc65a493123dfc1eeba7b3943a69acf03e47c`, fix `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce` (the pins of
  `examples/338-commons-io-bom-reset`, whose historic receipts are the brief's comparison oracle). Maven 3.10.0 on
  JDK 21, as 338's captured builds ran it. One task at `tests-run`: package the jar and run the landed
  `BOMInputStreamTest`, at the fix and at the parent; the job that consumes it also lays the fix's test file over
  the parent and expects it to fail.
- **junit-5839**, [JUnit #5839](https://github.com/junit-team/junit-framework/pull/5839): parent
  `f8686f1e6482e41bd40548fd08c5340f414b968f`, fix `7e7183fe2989400b98c8ef06981ab0ae3e62d6d8` (the pins of
  `examples/586-junit-dynamic-suite-leaves`). Gradle 9.6.1 (both wrappers' distribution, run unpacked) on JDK 25
  with toolchains 17, 21, 24 and 25, the configuration the R01-R50 setup's job ran for the same pins (R49). One
  task at `tests-run`: build the eight platform and jupiter jars and run the landed `SuiteEngineTests` and
  `BeforeAndAfterSuiteTests`, at the fix and at the parent; the consumer lays the fix's test files over the parent
  and expects `SuiteEngineTests#dynamicSuite` to fail, as R49's job saw.

Both trees come from the bare mirrors on this machine, which hold both pins (the JUnit one as `refs/pins/SIDE-SHA`,
cloned depth 1 because its build runs `git rev-parse HEAD`). Dependencies go through the door: the S batch's full
mirror on this machine first, then Maven Central and the Gradle plugin portal, both on the machine's list. Each
fix and parent step also writes `artifacts-STEP.json`: the sha256 of every jar it built and of every class compiled
from the revision's changed production files, for the domain agent's original-artifact table.

## What the jobs showed

The first two resolution jobs (`20261129-231953-resolve-…`) ran at a commit that did not yet hold `case_task.sh`
and failed at once; the watcher admitted them again on the landed line (`20261129-232505-resolve-…`), and both
passed. The consuming jobs' outputs are in their `changes.diff` under `verification/results/2026/11/29/`:

| Case | Fix | Parent | Fix's tests on the parent |
|---|---|---|---|
| commons-io-879 | 61 tests, 0 failed | 56 tests, 0 failed | 61 tests, 5 failed: `testResetWithoutMark`, `testResetWithoutMarkShortStream` |
| junit-5839 | 59 tests, 0 failed | 59 tests, 0 failed | 59 tests, 1 failed: `SuiteEngineTests.dynamicSuite()`, as R49 saw |

`artifacts-fix.json` and `artifacts-parent.json` list the jars by sha256 (1 for Commons IO, 8 for JUnit), and the
classes compiled from `BOMInputStream` (3) and `SuiteTestDescriptor` (4). The jars themselves were not kept (J6).
The JUnit fetch followed 22 redirects from the Gradle plugin portal to its artifact host. Neither receipt has a
warning, and no source waits for the user.

## Left for the domain agent

- The **previously unworked PR** is not set up here. The brief asks for it to be chosen and recorded, with the
  reason, before any result is seen, and taken from the documented entry on an empty profile: picking it, or
  preparing it in advance, would both decide for the domain work and spoil the exercise. Its setup is the Proof
  Workflow's own, or a mid-proof `setup.py add`.
- The **project blocker and product regression** exercise starts from a receipt the project run produces, so it has
  nothing to prepare yet.
- No claims, examples, adapters or route changes: the brief's three implementation cuts are the domain work.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-proof-workflow/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- commons-io-879: landed-tests at `tests-run` (fix `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`, parent `16bcc65a493123dfc1eeba7b3943a69acf03e47c`), https://github.com/apache/commons-io/pull/879
- junit-5839: landed-tests at `tests-run` (fix `7e7183fe2989400b98c8ef06981ab0ae3e62d6d8`, parent `f8686f1e6482e41bd40548fd08c5340f414b968f`), https://github.com/junit-team/junit-framework/pull/5839
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/pr-proof-workflow/request.json`, asked by the setup agent of llm-dlc/loops/in-the-loop-project-pr-proof-workflow-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/pr-proof-workflow/input-lock.json` (pinned, 12 entries).

### What is ready, at which level, by which receipt

- commons-io-879: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/e5c8629b9dd36a9f522dd98f8ac174c7742901bbe59d2d77a7d185ee3a2fe991.json` (1 fetch run and 1 offline run(s), 115 test(s) executed). Lock entries: `revision:commons-io@16bcc65a493123dfc1eeba7b3943a69acf03e47c`, `revision:commons-io@4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261129-231500-pr-proof-workflow-commons-io-879-lande-ba62e626`: passed.
- junit-5839: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/bc9d931e70f7415a34eb5f49ffcfbfc4ee582c3258e559625d086525de705c15.json` (1 fetch run and 1 offline run(s), 118 test(s) executed). Lock entries: `revision:junit-framework@7e7183fe2989400b98c8ef06981ab0ae3e62d6d8`, `revision:junit-framework@f8686f1e6482e41bd40548fd08c5340f414b968f`, `tool:gradle-9.6.1`, `tool:jdk-17`, `tool:jdk-21`, `tool:jdk-24`, `tool:jdk-25`. Job `20261129-231500-pr-proof-workflow-junit-5839-landed-te-f21612e9`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. commons-io-879: Build configuration: Maven 3.10.0 on JDK 21, package with the landed BOMInputStreamTest selected, rat, checkstyle, spotbugs, pmd, japicmp, javadoc, jacoco, animal-sniffer, cyclonedx and spdx skipped; each tree from git archive of the pin By the setup agent (Claude Opus 5.5): It is the configuration examples/338's captured builds (records/build-parent.json, build-fix.json) used for these two pins, with tests now run; the skipped plugins check or report and change no class the proof reads
- J2. junit-5839: Build configuration: Gradle 9.6.1 unpacked, on JDK 25 with toolchains 17, 21, 24 and 25 (JDK 24 the earlier setup's checked Temurin 24.0.2+12), no build cache, no retries, no predictive test selection, a standalone depth-1 clone of the mirror's refs/pins/SIDE-SHA By the setup agent (Claude Opus 5.5): It is what the R01-R50 setup's job 20261126-172339-setup-build-junit-at-both-pins-of-5839-a ran on these exact pins (59 tests passing at each pin, SuiteEngineTests#dynamicSuite failing with the fix's tests on the parent); the build runs git rev-parse HEAD, so a git archive tree would not configure
- J3. Dependencies through the door alone, from the S batch's full mirror on this machine, then Maven Central and the Gradle plugin portal; no Maven repository or Gradle cache of an earlier campaign is held By the setup agent (Claude Opus 5.5): Each file is then verified against its repository's checksum and the receipt says where it came from; an old cache would serve files nothing checks and hide a missing input. The pool reuses what earlier resolutions fetched
- J4. The previously unworked PR and the blocker exercise are not set up here By the setup agent (Claude Opus 5.5): The brief asks that PR to be chosen, with its reason recorded, before any result is seen, and started from the documented entry on an empty profile: choosing or preparing it here would decide for the domain work and spoil the exercise. The blocker exercise starts from a receipt the project run produces. Their setup is the Proof Workflow's own or a mid-proof setup.py add
- J5. tests-run is the level asked for both tasks, and it is setup evidence only By the setup agent (Claude Opus 5.5): It shows each pin builds offline on prepared inputs and its landed tests ran (and, in the consuming job, that the fix's tests fail on the parent). It is not a formal result, a finite JVM observation for a claim, or a replay of the historic receipts of examples 338 and 586; the brief requires those to stay distinguishable
- J6. The jars each fix and parent step built are not kept: the consuming jobs wrote them to their own private /tmp, and what lasts is artifacts-STEP.json (each jar's name, size and sha256, and the sha256 of every class compiled from the changed production file), in the jobs' changes.diff under verification/results/2026/11/29/ By the setup agent (Claude Opus 5.5): Nine jars a case pair do not belong in a commit, and the readiness bundle lets any job rebuild them offline: a domain job that needs the bytes runs the task on its receipt (--needs-readiness) and compares the hashes. That the build is byte-reproducible has not been shown; until a rebuild matches, the hashes identify these builds and no other

### What a domain agent may and may not rely on

**May rely on:**

- commons-io-879 landed-tests: ready at `tests-run` by receipt `e5c8629b9dd3`: the task ran through with no network on the base and the bundle the receipt names, and 115 test(s) executed.
- junit-5839 landed-tests: ready at `tests-run` by receipt `bc9d931e70f7`: the task ran through with no network on the base and the bundle the receipt names, and 118 test(s) executed.
- revision `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7e7183fe2989400b98c8ef06981ab0ae3e62d6d8` of junit-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- commons-io-879: Build configuration: Maven 3.10.0 on JDK 21, package with the landed BOMInputStreamTest selected, rat, checkstyle, spotbugs, pmd, japicmp, javadoc, jacoco, animal-sniffer, cyclonedx and spdx skipped; each tree from git archive of the pin (the setup agent (Claude Opus 5.5): It is the configuration examples/338's captured builds (records/build-parent.json, build-fix.json) used for these two pins, with tests now run; the skipped plugins check or report and change no class the proof reads)
- junit-5839: Build configuration: Gradle 9.6.1 unpacked, on JDK 25 with toolchains 17, 21, 24 and 25 (JDK 24 the earlier setup's checked Temurin 24.0.2+12), no build cache, no retries, no predictive test selection, a standalone depth-1 clone of the mirror's refs/pins/SIDE-SHA (the setup agent (Claude Opus 5.5): It is what the R01-R50 setup's job 20261126-172339-setup-build-junit-at-both-pins-of-5839-a ran on these exact pins (59 tests passing at each pin, SuiteEngineTests#dynamicSuite failing with the fix's tests on the parent); the build runs git rev-parse HEAD, so a git archive tree would not configure)
- Dependencies through the door alone, from the S batch's full mirror on this machine, then Maven Central and the Gradle plugin portal; no Maven repository or Gradle cache of an earlier campaign is held (the setup agent (Claude Opus 5.5): Each file is then verified against its repository's checksum and the receipt says where it came from; an old cache would serve files nothing checks and hide a missing input. The pool reuses what earlier resolutions fetched)

**May not rely on:**

- revision `16bcc65a493123dfc1eeba7b3943a69acf03e47c` of commons-io is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `f8686f1e6482e41bd40548fd08c5340f414b968f` of junit-framework is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `82E1D008D5C49EA5`).
- The previously unworked PR and the blocker exercise are not set up here (the setup agent (Claude Opus 5.5): The brief asks that PR to be chosen, with its reason recorded, before any result is seen, and started from the documented entry on an empty profile: choosing or preparing it here would decide for the domain work and spoil the exercise. The blocker exercise starts from a receipt the project run produces. Their setup is the Proof Workflow's own or a mid-proof setup.py add)
- tests-run is the level asked for both tasks, and it is setup evidence only (the setup agent (Claude Opus 5.5): It shows each pin builds offline on prepared inputs and its landed tests ran (and, in the consuming job, that the fix's tests fail on the parent). It is not a formal result, a finite JVM observation for a claim, or a replay of the historic receipts of examples 338 and 586; the brief requires those to stay distinguishable)
- The jars each fix and parent step built are not kept: the consuming jobs wrote them to their own private /tmp, and what lasts is artifacts-STEP.json (each jar's name, size and sha256, and the sha256 of every class compiled from the changed production file), in the jobs' changes.diff under verification/results/2026/11/29/ (the setup agent (Claude Opus 5.5): Nine jars a case pair do not belong in a commit, and the readiness bundle lets any job rebuild them offline: a domain job that needs the bytes runs the task on its receipt (--needs-readiness) and compares the hashes. That the build is byte-reproducible has not been shown; until a rebuild matches, the hashes identify these builds and no other)
