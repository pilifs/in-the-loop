# Proof Workflow review

A suite containing only two successful dynamic leaves should itself succeed. An empty dynamic container must still fail the no-tests check.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent.** The original JVM returned `{"return": "leaves=[A, B],unique=2,suite=FAILED/NoTestsDiscoveredException"}`.

**Submitted revision.** The original JVM returned `{"return": "leaves=[A, B],unique=2,suite=SUCCESSFUL"}`.

[Landed comparison](https://github.com/junit-team/junit-framework/compare/f8686f1e6482e41bd40548fd08c5340f414b968f...7e7183fe2989400b98c8ef06981ab0ae3e62d6d8) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/5839) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · junit-team/junit-framework#5839.1

Execute the suite with two dynamic leaves.

Three concrete dynamic-suite histories observed by a Launcher listener in fresh JVMs.

Two successful test-finished events with distinct IDs establish that tests ran. The pinned SuiteEngineTests separately requires both child successes and the suite success.

- **parent** · finite original JVM · matched. {"return": "leaves=[A, B],unique=2,suite=FAILED/NoTestsDiscoveredException"} [Evidence](runs/20261130-001446-pr-junit-framework-5-review-256113fe/observations.json)
- **fix** · finite original JVM · matched. {"return": "leaves=[A, B],unique=2,suite=SUCCESSFUL"} [Evidence](runs/20261130-001446-pr-junit-framework-5-review-256113fe/observations.json)

### Control · junit-team/junit-framework#5839.2

Return an empty stream from the only factory, with failIfNoTests=true.

Three concrete dynamic-suite histories observed by a Launcher listener in fresh JVMs.

The annotation defaults to requiring tests, and the pinned emptyDynamicSuiteFails case checks this policy.

- **parent** · finite original JVM · matched. {"return": "leaves=[],unique=0,suite=FAILED/NoTestsDiscoveredException"} [Evidence](runs/20261130-001446-pr-junit-framework-5-review-256113fe/observations.json)
- **fix** · finite original JVM · matched. {"return": "leaves=[],unique=0,suite=FAILED/NoTestsDiscoveredException"} [Evidence](runs/20261130-001446-pr-junit-framework-5-review-256113fe/observations.json)

### Challenge · junit-team/junit-framework#5839.3

Wrap the same A and B factories’ dynamic leaves in a single DynamicContainer. Repeat with that container empty.

Three concrete dynamic-suite histories observed by a Launcher listener in fresh JVMs.

A container is registered dynamically too. Its node groups children, while the two finished leaves independently establish the count.

- **parent** · finite original JVM · observed only. {"return": "leaves=[A, B],unique=2,suite=FAILED/NoTestsDiscoveredException / leaves=[],unique=0,suite=FAILED/NoTestsDiscoveredException"} [Evidence](runs/20261130-001446-pr-junit-framework-5-review-256113fe/observations.json)
- **fix** · finite original JVM · matched. {"return": "leaves=[A, B],unique=2,suite=SUCCESSFUL / leaves=[],unique=0,suite=FAILED/NoTestsDiscoveredException"} [Evidence](runs/20261130-001446-pr-junit-framework-5-review-256113fe/observations.json)

## Preservation and coverage

Registered controls include junit-team/junit-framework#5839.2.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.4 minutes after submission.

Earlier stop in `20261130-001446-pr-junit-framework-5-review-2f7f4665`. the rebuilt fix junit-jupiter-api-6.2.0-SNAPSHOT.jar differs from setup; compare the two builds

[`20261130-001446-pr-junit-framework-5-review-2f7f4665` job specification](../../../../../jobs/2026/11/30/20261130-001446-pr-junit-framework-5-review-2f7f4665.json)

[`20261130-001446-pr-junit-framework-5-review-256113fe` job specification](../../../../../jobs/2026/11/30/20261130-001446-pr-junit-framework-5-review-256113fe.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261130-001446-pr-junit-framework-5-review-256113fe/fresh-builds.json)

[Execution record and original classpath](runs/20261130-001446-pr-junit-framework-5-review-256113fe/execution.json)

Reuses example 586’s original public caller, independent predictions, runtime dependency order and provider checks. The prepared build supplies the bytes for this run. The first rebuild differed in whole-JAR hashes. The retry records the full hashes of its own two fresh builds and checks changed classes against setup before the listener launches.

[Job states, qualified conclusions and reproduction details](review.json)
