# Setup of pr-reactor-core-3707-140bd9117d4d-brief

Brief: `verification/projects/reactor/reactor-core/3707/18a2b1518557f3307d6020764b3d6c3a047c8855-b4a31a5791fecf39281b9b3f7ec75b0737a4073a/assessments/frozen-atomic-transfer-1/pr-reactor-core-3707-140bd9117d4d-brief.md`.
Request: `verification/setups/pr-reactor-core-3707-140bd9117d4d/request.json` (the one the brief names), case `pr-3707`.

## What was asked

One case, reactor/reactor-core#3707, at the parent `18a2b151` and the landing `b4a31a57` (branch 3.4.x), from
this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/reactor-core.git` (the request first named a mirror
path that does not exist; corrected). The routing index `llm-dlc/loops/pr-reactor-core-3707-140bd9117d4d-brief.routing.json`
is recorded with its SHA-256; its decision is `build-proof` (not focused), so no task names a routing subject.

The case uses the task template (`landed-tests`), with:

- `runtime: [reactor-core]`, so that each pin's reactor-core jar and its ordered runtime scope
  (reactive-streams 1.0.4 among it) are kept in the receipt for the public caller;
- `jdk: 8` for Gradle 8.6 (the 3.4.x build names no toolchain; its CI builds on 8), and `jdkExact 21: 21.0.13+9`,
  the exact Temurin the plan's observation and checker roles ask for, which this machine holds;
- `tests: [reactor-core:reactor.core.publisher.FluxReplayTest]`, since the landing changed no `src/test` class and
  the brief's R3 control cites that class's cancel test.

`expand` wrote two tasks: `landed-tests` at `tests-run`, and the plan's own `caller-runtime` (roles route,
observation, checker) at `builds`, on the same spec.

Resolution goes through a Gradle door: the S-batch Maven mirror on this machine first, then Maven Central, the
Gradle plugin portal and repo.spring.io milestone and snapshot.

## What was decided

Judgment calls J1–J5 in `verification/setups/pr-reactor-core-3707-140bd9117d4d/judgments.json`: the JDK Gradle runs
on, the exact observation JDK, the test class and runtime closure, the sources, and that nothing earlier is reused.

## Progress

- Pin job submitted: batch `pr-reactor-core-3707-140bd9117d4d-pin`.
- Pin job `20261206-041255-pr-reactor-core-3707-pin-d8312cca` passed. The input lock is `pinned` with 8 entries
  and no problems. The landing `b4a31a57` carries an OpenPGP signature by key `B5690EEEBB952194`, which is not
  among the batch's keys, so it was not checked. The parent has no signature. Both revisions are therefore pinned
  by their commit ids alone.
- Readiness jobs submitted: batch `pr-reactor-core-3707-140bd9117d4d`, rows `pr-3707-landed-tests` (`tests-run`)
  and `pr-3707-caller-runtime` (`builds`).
