# Setup record of vf097-replays-jdks

## Setup record

Written by `jobs/setup.py record` from `verification/setups/vf097-replays-jdks/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- caffeine-1982: landed-tests at `tests-run` (fix `a9454a0486cbd6e4949ff42eb2801e3b759b56fc`, parent `ca8d5a554f31312008fb69e6f2448dc5787ec575`), https://github.com/ben-manes/caffeine/pull/1982
- guava-8921: landed-tests at `tests-run` (fix `9d7e29c251d8ad9ae0401a5b21f795409661c99c`, parent `0934bda08fa75a2d3bfb30ba721904b436dd82d3`), https://github.com/google/guava/pull/8921
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/vf097-replays-jdks/request.json`, asked by the domain agent of the run in-the-loop-vf097-runner-and-setup-lessons (the acceptance replays of its brief); the input lock is `verification/setups/vf097-replays-jdks/input-lock.json` (pinned, 14 entries).

### What is ready, at which level, by which receipt

- guava-8921: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0c4161ca95427d4b34a41670309843131e5937d9e36835628114e048c4d29792.json` (1 fetch run and 1 offline run(s), 80 test(s) executed). Lock entries: `revision:guava@0934bda08fa75a2d3bfb30ba721904b436dd82d3`, `revision:guava@9d7e29c251d8ad9ae0401a5b21f795409661c99c`, `tool:jdk-11.0.33-10`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`, `tool:jdk-temurin-17.0.10-7`, `tool:jdk-temurin-27`, `tool:maven-3.10.0`. Job `20261203-000000-vf097-replays-jdks-guava-8921-landed-te-4ff0cd31`: recorded-elsewhere.

### What was withheld, and why

- caffeine-1982: landed-tests at `tests-run`: withheld at the consumer stage (undiagnosed): step fix exited 1 offline and named nothing it lacks: "build-only", "said": "the parent holds none of the landed test classes", "why": "absent"}, "profile": []}, "errors": 0, "failing": [], "failures": 0, "landedClasses": [], "reports": 0, "revision": "ca8d5a554f31312008fb69e6f2448dc5787ec575", "skipped": 0, "step": "parent", "tests": 0} 0 jar(s) kept; changed classes found: 0

### The judgment calls, and by whom

Nothing.

### What a domain agent may and may not rely on

**May rely on:**

- guava-8921 landed-tests: ready at `tests-run` by receipt `0c4161ca9542`: the task ran through with no network on the base and the bundle the receipt names, and 80 test(s) executed.
- guava-8921 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 11.0.33+10, 17.0.10+7, 21.0.13+9-LTS, 25.0.5+8-LTS, 27.0.1.1+4. None was offered as another version.
- guava-8921 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- guava-8921 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- guava-8921 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 11.0.33+10, 17.0.10+7, 21.0.13+9-LTS, 25.0.5+8-LTS, 27.0.1.1+4. None was offered as another version.
- guava-8921 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- guava-8921 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- guava-8921 landed-tests: it starts from the build profile of google/guava (this-case); each side's record says which of its settings applied to that tree.
- revision `a9454a0486cbd6e4949ff42eb2801e3b759b56fc` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ca8d5a554f31312008fb69e6f2448dc5787ec575` of caffeine: in the mirror, and its signature verifies (GitHub <noreply@github.com>).

**May not rely on:**

- caffeine-1982 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, undiagnosed).
- revision `9d7e29c251d8ad9ae0401a5b21f795409661c99c` of guava is pinned by its id alone: its signature is missing.
- revision `0934bda08fa75a2d3bfb30ba721904b436dd82d3` of guava is pinned by its id alone: its signature is missing.
