# Setup for brief 13, the proof backlog sweep

Setup phase of [`13-proof-backlog-sweep.md`](13-proof-backlog-sweep.md), run on 2026-12-13 by its setup agent
(Claude Opus 5.5) through `/run-setup`. One request for the whole brief:
[`verification/setups/proof-backlog-sweep/request.json`](../../verification/setups/proof-backlog-sweep/request.json).
The brief is not generated and has no `.routing.json` sibling, so no routing index is recorded. The request asks
only for what no qualifying receipt covers; every other roster item is reused or held by a judgment call (J1, J2,
J5), with zero preparation submissions.

## The fourteen roster items

| Item | Setup decision | Receipt (full ids in J1 and the record) | New preparation |
|---|---|---|---|
| Jackson Dataformats Binary #905 | **reuse** | rebuilt-inputs `50f09edc537b` (tree `6766416eebf0`), landed-tests `49ab5418b7bd` (tests-run; parent build-only) | none |
| Gradle #39630 | **reuse at builds** | landed-tests `2f1731b20a44` (builds; Ivy nightly, Java 8/17/25) | none |
| Commons CLI #443 | **reuse** | original-jars `ac3ecfb51729` | none |
| Arrow Java #1459 | **reuse** | landed-tests `d509b39b1f85` (tests-run, 16 archives) | none |
| JUnit #6046 | **reuse** | caller-runtime `1e954b02dc92` | none |
| Agrona #385 | **reuse** (Java deployment only) | landed-tests `fd31e2051785` (JDK 25.0.5+8) | none |
| Commons Lang #1519 | **reuse** (close by receipt) | Transfer-20 P15 `d075f0f87669` | none |
| Reactor Core #4440 | **reuse** (manifests to inspect) | Transfer-20 P18 `58d72512b4ef` | none |
| gRPC Java #13083 | **held** (VF-105, J2) | `82e04fb3505e` retained | none |
| Caffeine #1982 | **prepared** | this batch, `landed-tests` | yes (J3) |
| Caffeine #1990 | **prepared** | this batch, `landed-tests` | yes (J3) |
| Caffeine #2028 | **prepared** | this batch, `landed-tests` | yes (J3) |
| Jackson Databind #6048 | **prepared on a reconstruction** | this batch, `rebuilt-inputs`, then `landed-tests` and `source-runtime` | yes (J4) |
| Example 109 | **no setup** (J5) | historical job `20261108-024648-vf-015-example-109-revisited-hex-todigit` | none |

## What was checked for reuse

From this session, reading only what the machine holds: `jobs/readiness.py status` says each reused receipt is
satisfied; each bundle folder is present under `~/.cache/in-the-loop/readiness/bundles/`; and `jobs/readiness.py
entries` read every recorded archive with its entry list held to its digest. That is not a consumer run: the
brief's checks of loaded class bytes, ordered providers and caller work keys are made in the domain agent's own
jobs (J1 says which).

## What was asked, and what was decided

- **Caffeine** (J3): each pair on its exact pins through the task template with its runtime closure. The build
  profile's prepared `downloadCaffeine` jar is pinned by Maven Central's sha256 and served on loopback (3.2.4 for
  #1982 and #1990, 3.3.1 for #2028), so Error Prone runs as the build has it. #2010's earlier success went
  without the download and validates the profile only. JDK 26 is the held Temurin 26.0.2.1+1 tree, unpacked by
  `hold-jdks` from an archive pinned by Adoptium's checksum; 25 serves the build logic and 11 starts the tests.
- **Databind #6048** (J4): `tools.jackson:jackson-base` and `tools.jackson.core:jackson-core` at 3.1.5-SNAPSHOT
  are rebuilt from their own repositories' branch `3.1`. The rule chose jackson-bom `1d54604f` (the 3.1.4
  post-release bump, 2026-05-29) and jackson-core `42c673cd`. Both are unsigned (recorded, does not block). The
  plan's `source-runtime` task is written under its own name. This is a reconstruction: the published-SNAPSHOT
  obligation stays open.
- **gRPC #13083** (J2): the r8 host was allowed on 2026-12-05, but VF-105's trust-on-first-use question for the
  two r8 8.1.44 digests is still open for the user, so the row is held.

## Waits for the user

- **VF-105**: accept or replace the first-receipt r8 pins in `jobs/profiles/grpc/grpc-java.json` (lifts gRPC's hold).
- **Gradle #39630's two unanswered sources**: `python3 jobs/pipeline.py sources allow https://ajax.googleapis.com/ajax/`
  and `... https://services.gradle.org/distributions-snapshots/`, or a reason not to. They go into that row's
  provenance and don't block its reuse.
