# A suite containing only two successful dynamic leaves should itself succeed

## Project comparison

A suite containing only two successful dynamic leaves should itself succeed. An empty dynamic container must still fail the no-tests check. [Submitted PR](https://github.com/junit-team/junit-framework/pull/5839) · [Pinned pair](https://github.com/junit-team/junit-framework/compare/f8686f1e6482e41bd40548fd08c5340f414b968f...7e7183fe2989400b98c8ef06981ab0ae3e62d6d8)

Compare `f8686f1e6482e41bd40548fd08c5340f414b968f` with `7e7183fe2989400b98c8ef06981ab0ae3e62d6d8`. Use setup request `verification/setups/pr-proof-workflow/request.json`.

| Claim | Public behavior | Domain and independent control |
|---|---|---|
| junit-team/junit-framework#5839.1 · Intent | Execute the suite with two dynamic leaves. | Three concrete dynamic-suite histories observed by a Launcher listener in fresh JVMs. Two successful test-finished events with distinct IDs establish that tests ran. The pinned SuiteEngineTests separately requires both child successes and the suite success. |
| junit-team/junit-framework#5839.2 · Control | Return an empty stream from the only factory, with failIfNoTests=true. | Three concrete dynamic-suite histories observed by a Launcher listener in fresh JVMs. The annotation defaults to requiring tests, and the pinned emptyDynamicSuiteFails case checks this policy. |
| junit-team/junit-framework#5839.3 · Challenge | Wrap the same A and B factories’ dynamic leaves in a single DynamicContainer. Repeat with that container empty. | Three concrete dynamic-suite histories observed by a Launcher listener in fresh JVMs. A container is registered dynamically too. Its node groups children, while the two finished leaves independently establish the count. |

Reuses example 586’s original public caller, independent predictions, runtime dependency order and provider checks. The prepared build supplies the bytes for this run.
