# Setup of pr-json-java-1078-88baa33522f2

Brief: `verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/pr-json-java-1078-88baa33522f2-brief.md`.
Request: `verification/setups/pr-json-java-1078-88baa33522f2/request.json` (the one the comparison record names, `setup.created: true`).

## What was asked

One case, `pr-1078`: stleary/json-java at parent `4f822e02928307e8388699f43c9579a510baea32` and fix
`b55c69e65034e0531f643ae5670d645b15a1f721`, from the bare mirror `~/.cache/in-the-loop/git-mirrors/stleary/json-java.git`
(both commits present), using the task template (`landed-tests`) with the runtime closure kept and JDK 8.

- `routingIndex`: `llm-dlc/loops/pr-json-java-1078-88baa33522f2-brief.routing.json`. The routing decision is
  `build-proof`, not focused, so no `routingSubject` was set.
- The plan names one task, `caller-runtime` (route, compile, observation, checker). Every role is pinned to a
  `compatible` JDK 8. `expand` wrote it at `builds`, beside `landed-tests` at `tests-run`, which runs the landed
  `JSONPointerTest` on both pins.
- Tools: this machine's Temurin `1.8.0_512` and the Gradle 6.3 distribution the pins' wrapper names.
- `resolveFrom`: this machine's S-batch Maven mirror first, then Maven Central. The build's test-scope dependencies
  are junit 4.13.2, json-path 2.9.0 and mockito-core 4.2.0, plus Gradle's jacoco agent.

## What was decided

- J1: build with the repository's Gradle 6.3 build on JDK 8, not its Maven pom. The template picks Gradle when a
  tree has both builds, and only a build profile under `jobs/profiles/`, which this phase may not land, could pick
  Maven. Gradle 6.3 needs a JDK no newer than 14, and 8 is the plan's release. Both builds compile the same
  sources with source level 1.8. The jar is the Gradle build's, not the published Maven bundle (no moditect
  module-info, no OSGi manifest), which the claims' public calls do not observe.
