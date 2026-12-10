# Setup of pr-jackson-core-1847-d9781829fdf3

Brief: `verification/projects/fasterxml/jackson-core/1847/e596bb432b9ad2b3527783030ab8720f0219a75f-270c08b82c722458aae5fc6d2a47085872044e42/pr-jackson-core-1847-d9781829fdf3-brief.md`.
Request: `verification/setups/pr-jackson-core-1847-d9781829fdf3/request.json` (the Proof Workflow's own, case `pr-1847`).

## What was asked

One case, jackson-core#1847 (2.x backport of #1846), parent `e596bb43` and fix `270c08b8`, through the task
template `landed-tests` with the runtime closure kept. `expand` wrote three tasks: `landed-tests` (tests-run:
the landed `BasicParserFilteringTest`), `rebuilt-inputs` (builds: the `jackson-base`/`jackson-bom`
2.24.0-SNAPSHOT parent from jackson-bom's 2.x branch) and `caller-runtime` (builds, under the name the plan's
route and its observation and compile roles use). JDK 21.0.13+9 and Maven 3.10.0 from this machine; the pins'
Maven wrapper distribution 3.9.11 is pinned as a tool. Resolution: the local S mirror, Maven Central, then
Central's snapshot repository.

## What was decided

See the judgment calls in the setup record below (J1–J4 at the start: mirror correction, build configuration,
rebuilding the parent rather than taking a served snapshot, routing and earlier work).
