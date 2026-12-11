# Setup of pr-json-java-1083-fdd889a05ba3

Setup agent: Claude Opus 5.5, 2026-12-11. Request: `verification/setups/pr-json-java-1083-fdd889a05ba3/request.json`, case `pr-1083`.

## What was asked

- stleary/json-java#1083, parent `b55c69e65034e0531f643ae5670d645b15a1f721`, fix `18e8ef6e610108be1558bfbfa148744d00d88f25`, both pinned from the bare mirror on this machine.
- The task template (`landed-tests`, `runtime: true`, JDK 8) on the json-java build profile (Maven 3.10.0), which `expand` turned into two tasks: the plan's `caller-runtime` (route, compile, observation, checker) at `builds`, and `landed-tests` (the landed `JSONPointerTest` at both pins) at `tests-run`.
- Tools: Temurin JDK 1.8.0_512 and Maven 3.10.0, both trees this machine holds. The plan pins JDK 8 (compatible) for all three roles.
- Resolve from the S-batch mirror on this machine first, then Maven Central (the #1078 setup's sources). Routing index: the frozen `llm-dlc/loops/pr-json-java-1083-fdd889a05ba3-brief.routing.json` (decision `build-proof`, so no single routing subject is named).

## What was decided

- J1: build both pins afresh with Maven on JDK 8, and do not reuse the #1078 setup's parent-side archive; the reason is in the record below.
