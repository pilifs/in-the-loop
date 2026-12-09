# JUnit Platform #6261 on the first passed receipt

The caller ran against parent `12f007f531867169baefe4483b7d7e5dd15acc77` and landed revision `2805ce8946de27fb24add53fd842efcd9efd2940`. In the parent, a creator requesting its own unfinished key reached a wait on the task that only that creator could finish. On the landed revision, the nested call threw `PreconditionViolationException` before waiting and the same exception escaped the outer call. With a different requester, the debugger observed B waiting on A’s unfinished task. After publication both callers and a final read received the same object in each of the two directed return orders. [Original caller observations](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/observations.json)

| Registered finding | Parent | Landed revision |
|---|---|---|
| T6.7, recursively computing a key whose display throws E | Ordinary use succeeds. Recursive access waits on the creator’s own task. | Ordinary use succeeds. Formatting the recursion diagnostic throws E. The nested and outer calls expose the same E. |
| T6.12, replacing K inside its creator | The replacement X is already in the map when the creator waits on the displaced task. | The nested put and outer compute throw the same precondition violation. A subsequent public get returns X. |
| T6.13, two creators requesting one another’s keys | A waits on B’s task and B then waits on A’s task. Neither fallback runs. | The same two wait edges remain. The PR explicitly limits its guarantee to same-thread waits. |

Only the rollback question requires a maintainer’s interpretation. Should a rejected put leave K’s pending mapping in place? Both revisions install the replacement. The completed-put control on both returns the displaced value and leaves the replacement readable. [Registered claims and questions](plan.json)

## Inputs and controls

The observation domain is a fresh store, namespace `extensions`, keys K and L with the same hash and different equality, and distinct value objects. T6.2 moves the nested request across completion, T6.3 changes only the key, T6.4 directs two return orders, and T6.14 replaces an already completed value. Reuse covers the public caller, its debugger observer, the scenario sources, the runtime manifest and the original registration in `schedule-cover-1` at repository commit `e568ed1133eb9161a39d45a2aac6267186264858`. Each claim retains its own domain, control, falsifier, subject and required roles. [Public caller](../schedule-cover-1/public/caller/PublicCaller.java) · [Wait observer](../schedule-cover-1/public/caller/PendingValueRequests.java) · [Original registration](../schedule-cover-1/plan-revisions/1.plan.json) · [Frozen routing](routing.json)

The `landed-tests` receipt binds the compile, observation and checker roles to Temurin 25.0.5+8-LTS and the build to Gradle 9.9.0. On both sides the class path starts with the engine JAR, followed by opentest4j 1.3.0 and the side’s Commons JAR. The job verified the original store and supplier class bytes. Rebuilt engine and Commons JARs differed from setup only in their manifests. The native suite passed 75 tests on the parent and 79 on the fix. Transplanting the landed tests to the parent ran zero tests because its composite key was private. [Setup and role admission](handoff.json) · [Original deployment](original-deployment.json) · [Executed archive comparison](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/fresh-builds.json)

## Open schedule obligations

T6.8 asks about every registered one-actor schedule. T6.15 asks about two already-running actors and one-way publication, including at least one transient wait. In all four first attempts the explorer stopped in run 0 at `DirectMethodHandle$Holder.invokeSpecial`, instruction 11. The call to `MethodHandle.linkToSpecial` in the composite key’s equality path had no registered effect. The four side grades remain open. The directed caller histories and the separately recorded experiment with a proposed effect have their own, narrower scope.

| Claim | Parent first stop | Landed first stop |
|---|---|---|
| T6.8 | [One-actor receipt](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.8/parent/receipt.json) | [One-actor receipt](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.8/fix/receipt.json) |
| T6.15 | [Two-actor receipt](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.15/parent/receipt.json) | [Two-actor receipt](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.15/fix/receipt.json) |

## Recovering the first publication

The original job passed under registration revision 1. The historical publisher wrote its JSON and then stopped while joining Markdown lines because `priorWork` was a structured record. The later job ending in `d8901165` produced the published predecessor. This recovery used only the first job ending in `e8fa692f`. It submitted and started zero new proof jobs. [Historical first-attempt record](../schedule-cover-1/review-under-revision-1.json) · [Predecessor report](../schedule-cover-1/review.md) · [First job receipt](../../../../../../../results/2026/12/08/20261208-181053-pr-junit-framework-6-review-e8fa692f/result.json)

A separate process read the private case just before the first consumer was killed, after its exit, and immediately before retry. It saw the same 32 input files and an unpublished review each time. Both consumer processes reopened the frozen input and verified the same 42-member output manifest. After retry the reader checked every declared member and all 23 review references, including the Markdown, JSON and four schedule receipts. The byte-exact historical generation is packaged under its original paths. The successor page carries the same claims, side grades and candidates with its own publication identity. [Interruption and reader samples](recovery/interruption.json) · [Prepared manifest](recovery/prepared.json) · [Historical generation](recovery/first-generation.tar.gz) · [Provenance](recovery/provenance.json)
