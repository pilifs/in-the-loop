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
