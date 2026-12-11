# Setup of pr-jackson-core-1772-bce355eb3961

Setup phase for [the brief](../../verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/pr-jackson-core-1772-bce355eb3961-brief.md) (fasterxml/jackson-core#1772, `ByteArrayBuilder.write(byte[], int, int)` bounds), through `/run-setup`.

## What was asked

One request, `verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, case `pr-1772` (parent `8059e745`, fix `7dafcba8`), on the task template with the runtime closure kept:

- `landed-tests` at `tests-run`: build each pin and run the landed `ByteArrayBuilderTest`;
- `caller-runtime` at `builds`: the plan's task for its route and its compile and observation roles (each side's original root-module JAR, its runtime closure, JDK 21);
- `rebuilt-inputs` at `builds`: `tools.jackson:jackson-base`/`jackson-bom` 3.3.0-SNAPSHOT rebuilt from jackson-bom's 3.3 branch by the one rule, since no repository serves the fix-time snapshot.

Resolved from this machine's S mirror first, then Maven Central and Central's snapshots (the Jackson profile's). The routing index is recorded by path and SHA-256.

## What was decided

Judgment calls J1-J5 in the record below: the mirror correction the brief names, the build configuration of #1775, the rebuild of the SNAPSHOT parent, the routing index, and the three tasks.
