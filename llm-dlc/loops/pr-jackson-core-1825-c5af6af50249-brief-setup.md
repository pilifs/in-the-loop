# Setup of pr-jackson-core-1825-c5af6af50249-brief

The setup phase of [the brief](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-1/pr-jackson-core-1825-c5af6af50249-brief.md) (fasterxml/jackson-core#1825, parent `a32eb36d`, fix `c89e614a`), through `/run-setup`. The request is [`verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`](../../verification/setups/pr-jackson-core-1825-c5af6af50249/request.json), the one the Proof Workflow named, kept with its immutable pair.

## What was asked

- One case, `pr-1825`, on the task template (`landed-tests`, with the runtime closure kept), Maven 3.10.0 on this machine's JDK 21.0.13+9, resolving from the local S mirror, Maven Central, then Central's snapshot repository.
- Three tasks, written by `expand`: `landed-tests` at `tests-run` (the plan's `upstream-test` role: BufferRecyclerTest at both pins), `rebuilt-inputs` at `builds` (the jackson-base 3.3.1-SNAPSHOT parent, rebuilt from jackson-bom branch 3.3 by the one rule), and `caller-runtime` at `builds` (the plan's route and its compile, observation and checker roles: each pin's original jackson-core JAR and its runtime closure).
- The mirror path the Proof Workflow wrote did not exist; the request names this machine's `jackson-core.git` mirror instead, which holds both pins.

## Decisions

The judgment calls J1–J6 are in the setup record below, each with its reason: the mirror correction, the build configuration, rebuilding the SNAPSHOT parent from the start (3.3.1 is unreleased, so a snapshot fetched today would not be the fix-time parent), the three tasks, the routing index, and no earlier receipt reused.

## Progress

- 2026-12-05: request written and expanded, pin job submitted (batch `pr-jackson-core-1825-c5af6af50249-pin`).
- 2026-12-05: the pin job passed. The input lock is pinned with 7 entries and no problems. The pin job chose jackson-bom `7643214f68f5708e847c9ec8132b1dfb5cb50e6c` for the jackson-base 3.3.1-SNAPSHOT rebuild. Signatures: the parent `a32eb36d` is unsigned, so it is pinned by its id alone. The fix `c89e614a` is signed by key `B5690EEEBB952194`, which is not among the batch's keys and was not looked up, so the signature was not checked. The rebuild task's job is submitted (batch `pr-jackson-core-1825-c5af6af50249`, operation `13771c05f14b`). `landed-tests` and `caller-runtime` wait for its receipt.
- 2026-12-05: the rebuild passed (job `…-rebuilt-inpu-d9bebbf4`, and its resolution job `20261205-161156-resolve-13771c05f14b-pr-1825-rebuild-its`). The setup line was meanwhile merged and the entry set aside at `notes` for want of the `## Setup record` section, which is written once the other two tasks have receipts. `setup.py tasks`, run again, wrote `landed-tests` (operation `90334fd130f2`, tests-run) and `caller-runtime` (operation `df090069cb9c`, builds); their jobs are submitted in batch `pr-jackson-core-1825-c5af6af50249`.
