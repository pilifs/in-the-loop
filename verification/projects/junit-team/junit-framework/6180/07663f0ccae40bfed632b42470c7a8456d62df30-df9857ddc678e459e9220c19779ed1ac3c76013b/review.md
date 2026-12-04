# Proof Workflow review

A Jupiter locale override should restore the original general, DISPLAY and FORMAT defaults after test execution.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `07663f0ccae4`.** The original JVM returned `{"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"}`.

**Landed revision `df9857ddc678`.** The original JVM returned `{"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|0"}`.

The additional runtime on both original revisions passed its offline setup operation `39c0aab23aa6`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/junit-team/junit-framework/compare/07663f0ccae40bfed632b42470c7a8456d62df30...df9857ddc678e459e9220c19779ed1ac3c76013b) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6180) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both should expose German defaults during the test. Before, expect [US,US,US] afterward; after, [US,FRANCE,JAPAN] in ordinary/DISPLAY/FORMAT order.

Use the baseline-setting order described above.

Setting an ordinary default overwrites both categories, whereas category-specific setters can make the three defaults differ.

Falsifier — The merge loses either category or leaves the annotated locale installed.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/receipts/7d11447324035005fbd8efd0cc56aa56ae1391236318e9bbb2623fbb78eee6b1.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)

### Variation · q2

Both still see German defaults inside. Before, [US,US,US] afterward. After, [US,US,JAPAN], exactly the baseline at launch.

Reverse only the order of setDefault(US) and setDefault(DISPLAY,FRANCE), keeping the FORMAT call last.

The later ordinary setter supersedes the earlier DISPLAY setter; FORMAT remains distinct.

Falsifier — The fix restores FRANCE here or loses JAPAN.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/receipts/7db58ae1f50d406c90e3706bb69865783912e2bc43e71fca0a1858bf8be70202.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,en-US,ja-JP|0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)

### Control · q3

Both see the annotated locale during the test and all US afterward.

Start with all defaults US and apply the same annotation.

When all defaults coincide, saving the ordinary default suffices.

Falsifier — A category diverges after an otherwise successful test.

Independent control — Independent expected readback: When all defaults coincide, saving the ordinary default suffices.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/receipts/e5c9364d1e5f6b111d6a08ae5ca4023135891b3e49da2dacdba181b0f44a9ca9.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)

### Challenge · q4

Both report a failed test. Before, cleanup leaves [US,US,US]. After, cleanup restores [US,FRANCE,JAPAN].

Keep the original three distinct defaults, but make the annotated test fail intentionally after recording all three. Observe the launcher summary and process state.

Teardown must restore shared process state even after a test assertion fails.

Falsifier — The failure disappears or any landed locale leaks after execute returns.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/receipts/68f0a14fe6f0a0d099323c4611483507c8f89c41966aee558a76095714457e90.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,en-US,en-US|1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "de-DE,de-DE,de-DE|en-US,fr-FR,ja-JP|1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/observations.json)

### Formal obligation · general

A Jupiter locale override should restore the original general, DISPLAY and FORMAT defaults after test execution.

All supported inputs and caller histories at this public entry on the two pinned revisions.

DefaultLocaleTests and the release note describe restoration after @DefaultLocale. Reading only Locale.getDefault() after execution passes even when both categorical defaults were lost.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 57.0 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/fresh-builds.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-junit-framework-6180-ab56d0bb/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
