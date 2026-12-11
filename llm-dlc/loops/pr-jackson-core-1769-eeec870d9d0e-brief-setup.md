# Setup of pr-jackson-core-1769-eeec870d9d0e

Setup agent: Claude Opus 5.5, 2026-12-11. Request:
[`verification/setups/pr-jackson-core-1769-eeec870d9d0e/request.json`](../../verification/setups/pr-jackson-core-1769-eeec870d9d0e/request.json).

## What was asked

One case, `pr-1769` (FasterXML/jackson-core#1769), parent `7dafcba852a8d331cb9dc51dd644a05189fb06da`, fix
`db41da2847bb84169e9f9f35562ccc8eec4de386`, on the task template `landed-tests` with the runtime closure kept.
`expand` wrote three tasks: `landed-tests` (`tests-run`: `MergedStreamTest` and `ByteSourceBootstrapper1768Test`),
`rebuilt-inputs` (`builds`: the `jackson-base` 3.3.0-SNAPSHOT parent rebuilt from jackson-bom's 3.3 branch by the
one rule) and `caller-runtime` (`builds`, the name the plan's route and its compile, observation and checker roles
look up, each pinned to a compatible JDK 21). Maven on this machine's JDK 21.0.13+9, resolving from the local
S-batch mirror, then Maven Central, then Central's snapshot repository. The routing index is the frozen
`pr-jackson-core-1769-eeec870d9d0e-brief.routing.json`.

## What was decided

- The configuration is the one that readied #1772 earlier today, whose fix is this case's parent.
- The mirror named by the Proof Workflow (`git-mirrors/fasterxml/jackson-core.git`) does not exist; the machine's
  `git-mirrors/jackson-core.git` holds both pins.
- #1772's `caller-runtime` receipt is not mapped in: it has no side at the fix, and the parent is rebuilt here. The
  brief leaves the comparison of #1772's fix-side JAR with this parent-side JAR to the domain agent.

The judgment calls, with their reasons, are in the setup record below.
