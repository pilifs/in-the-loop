# Setup: pr-spring-framewo-37234-7a405fbcacf2-brief

Setup phase for [the brief](pr-spring-framewo-37234-7a405fbcacf2-brief.md) (Spring Framework #37234, zero read
timeout in `JdkClientHttpRequestFactory`), through `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/request.json`,
with its immutable pair (parent `2d478f7d9b7afa47e625a19a4f27a3b63b6f434f`, fix
`85c8bb674cd7dbef46f172da8b7fc048f45f53be`) and an empty task list. That request was kept and completed:

- the case `pr-37234` takes the task template (`landed-tests`) with `"runtime": ["spring-web"]`, so the task builds
  both pins, runs the landed test class `JdkClientHttpRequestFactoryTests` (level `tests-run`) and keeps the
  `spring-web` JAR with its ordered runtime closure at each pin: the original-JVM observation (`caller-runtime` in the
  plan) needs exactly that, and the JDK 25 the plan selects;
- `routingIndex` names the generation's routing index (`llm-dlc/loops/pr-spring-framewo-37234-7a405fbcacf2-brief.routing.json`)
  by its SHA-256; its decision is `build-proof`, so no `routingSubject` is needed;
- `resolveFrom`: this machine's S-batch mirror first, then Maven Central, the Gradle plugin portal and repo.spring.io
  (milestone, snapshot), as the Spring build profile and earlier Spring setups did. All are on the runner's list.

No earlier receipt matches these pins (the #37445 receipt covers other revisions), so nothing was reused.

## Progress

- Pin job submitted (batch `pr-spring-framewo-37234-7a405fbcacf2-pin`); `expand` runs again once the pin job has
  brought both pins into the mirror (the request's mirror path does not exist yet on this machine, and the older
  shallow `spring-framework.git` mirror lacks the parent).
- The first pin job ran (its result is recorded in `qlmmsxqq`, on another line). `expand` then read both pins:
  Gradle 9.7.1 from the wrapper, toolchains 17, 21 and 25 (this machine's Temurin 17.0.21, 21.0.13 and 25.0.5,
  the last the case's JDK, matching the plan's feature 25), no profile settings, runtime closure of `spring-web`.
  The request's tools changed, so a second pin job was submitted (`…-pin-44ad3620`, superseding `…-pin-5a3fcba6`).
