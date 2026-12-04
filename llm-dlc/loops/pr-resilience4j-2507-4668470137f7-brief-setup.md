# Setup: pr-resilience4j-2507-4668470137f7

The setup phase of [`pr-resilience4j-2507-4668470137f7-brief.md`](pr-resilience4j-2507-4668470137f7-brief.md)
(resilience4j/resilience4j#2507, `ThreadPoolBulkheadConfig.from(base)` isolating its overrides), done through
`/run-setup`.

## What was asked

One request, the brief's own: [`verification/setups/pr-resilience4j-2507-4668470137f7/request.json`](../../verification/setups/pr-resilience4j-2507-4668470137f7/request.json),
case `pr-2507`, its immutable pair unchanged (parent `158b64c235ecec44791923e4155d7e74e1217c30`, fix
`cec580d01b3fc33dcb501043463f18ca881b9779`).

- The task template `landed-tests` with `runtime: true`, at the level `tests-run`: each pin's
  `resilience4j-bulkhead` built into its original JAR, with its sibling `resilience4j-core` JAR at the same pin and
  the resolved runtime scope in order, and the landed `ThreadPoolBulkheadConfigTest` run at the fix and at the
  parent. The plan's compile and observation environments both name this task, on Java 21.
- Tools as `expand` reads them from the mirror once the pins are in it (the Gradle wrapper's distribution, the JDKs
  the toolchain names).
- Resolution behind a Gradle door: this machine's S-batch mirror first, then Maven Central and the Gradle plugin
  portal.
- The routing index `llm-dlc/loops/pr-resilience4j-2507-4668470137f7-brief.routing.json` (decision `build-proof`)
  by its SHA-256; the task is for subject `subject-af0190bfc1b8` (shipped-runtime). The `scope` row
  `subject-c40c0dab7f39` (the test file as pinned source) needs no task.

## What was decided

J1 to J3 in [`judgments.json`](../../verification/setups/pr-resilience4j-2507-4668470137f7/judgments.json): the
request's mirror path corrected to the one this machine holds (`git-mirrors/resilience4j.git`, which ends in 2023
and lacks both pins, so the pin job fetches them from the allowed `github.com/resilience4j/`); one runtime
landed-tests task on Java 21; the S-batch mirror, Central and the plugin portal only. J4: the build has no
toolchain (source and target 21 on whichever JDK runs Gradle), so the template's Gradle default of JDK 25 was
replaced by `jdk: 21`, the plan's compile and observation version; `expand` then named Temurin 21.0.13+9 and the
Gradle 9.4.1 distribution of the parent's wrapper, and the pins were taken again with those tools.

## Earlier evidence

None reused by the setup. The #2510 request (`pr-resilience4j-2510-508c5babb80c`) has no lock or receipt yet.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-resilience4j-2507-4668470137f7/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-2507: landed-tests at `tests-run` (parent `158b64c235ecec44791923e4155d7e74e1217c30`, fix `cec580d01b3fc33dcb501043463f18ca881b9779`), https://github.com/resilience4j/resilience4j/pull/2507
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/pr-resilience4j-2507-4668470137f7/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-resilience4j-2507-4668470137f7/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- pr-2507: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- J1. pr-2507: The request's mirror path corrected to the bare mirror this machine holds, ~/.cache/in-the-loop/git-mirrors/resilience4j.git; the pin job brings both pins into it from github.com/resilience4j (an allowed source) By setup agent (Claude Opus 5.5): The generated path git-mirrors/resilience4j/resilience4j.git does not exist; the existing mirror (origin https://github.com/resilience4j/resilience4j.git) ends in 2023 and lacks both 158b64c2 and cec580d0, so the pin step's fetch is needed.
- J2. pr-2507: One task from the template landed-tests with runtime: true, at tests-run, for the routing subject subject-af0190bfc1b8 (shipped-runtime); the scope row subject-c40c0dab7f39 (repository test, pinned source) gets no task By setup agent (Claude Opus 5.5): The plan's compile and observation environments both name landed-tests on Java 21, and the brief asks for the original resilience4j-bulkhead and resilience4j-core outputs of each pin with their ordered runtime dependencies; runtime: true keeps the changed module's sibling jars (core) and its resolved runtime scope. The landed ThreadPoolBulkheadConfigTest exists at both pins, so the regressions are seen to run on the landed code and on the parent's.
- J3. pr-2507: Resolve from this machine's S-batch mirror first, then Maven Central and the Gradle plugin portal, behind a Gradle door By setup agent (Claude Opus 5.5): A Gradle build (wrapper 9.4.1 per the brief) needs its plugins from the portal and its libraries from Central, both on the runner's list; no other repository is known to be needed yet. A withheld receipt naming another source will be judged then.
- J4. pr-2507: Run the landed-tests build on JDK 21 (template option jdk: 21) instead of the template's Gradle default of 25. By setup agent (Claude Opus 5.5): The build names no toolchain: build.gradle sets sourceCompatibility/targetCompatibility 21 at both pins and compiles on whatever JDK runs Gradle. The brief's plan names Java 21 for both the compile and the observation environment, and Gradle 9.4.1 runs on 21; building on 21 links the jars against the JDK 21 class library the observer uses. The machine holds 21.0.13+9 (Temurin).

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- pr-2507 landed-tests: no readiness yet (not resolved yet).
- revision `158b64c235ecec44791923e4155d7e74e1217c30` of resilience4j is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `cec580d01b3fc33dcb501043463f18ca881b9779` of resilience4j is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
