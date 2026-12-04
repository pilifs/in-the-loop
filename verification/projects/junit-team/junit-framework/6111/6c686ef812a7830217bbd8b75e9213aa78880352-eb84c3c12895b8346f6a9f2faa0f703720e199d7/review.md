# Proof Workflow review

The pool-size validation diagnostic should identify the actual rejected dynamic maximum factor.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both should accept the factor as at least one, yet return a zero maximum with positive parallelism. Both revisions returned `0,true`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json) · candidate [`RC-42ee06baa3`](../../../../../review-candidates.md#rc-42ee06baa3)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `6c686ef812a7`.** The original JVM returned `{"return": "2,key,bound"}`.

**Landed revision `eb84c3c12895`.** The original JVM returned `{"return": "0.5,key,bound"}`.

The additional runtime on both original revisions passed its offline setup operation `cef6c155fe9c`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/junit-team/junit-framework/compare/6c686ef812a7830217bbd8b75e9213aa78880352...eb84c3c12895b8346f6a9f2faa0f703720e199d7) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6111) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both throw PreconditionViolationException naming dynamic.max-pool-size-factor and the lower bound 1. The parent reports offending factor '2'; the merge reports '0.5'.

Supply 0.5 for the maximum factor.

0.5 is the supplied value below 1. The independent dynamic.factor is positive and valid.

Falsifier — The merge names 2, omits the offending key/value, or accepts the settings.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/receipts/32434856acad2df92157dd2535f85a36db60a938c9dbe6082d9e37a703ccf672.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2,key,bound"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)
- **fix** · finite original JVM · matched. {"return": "0.5,key,bound"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)

### Variation · q2

The same exception on both. Parent still prints '2'; merge prints '0.25'.

Change only the maximum factor to 0.25.

Only the invalid argument changed. Its diagnostic must follow that change.

Falsifier — A constant or stale offending factor on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/receipts/0a450d686b504bd8c64e4b9c6d015c7fbff88617becfa43899c0a446c15878b6.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2,key,bound"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)
- **fix** · finite original JVM · matched. {"return": "0.25,key,bound"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)

### Control · q3

Both return a ParallelExecutionConfiguration whose max pool size equals its parallelism.

Change the maximum factor to exactly 1.

The maximum multiplier has an inclusive lower bound and multiplication by one leaves parallelism unchanged.

Falsifier — Boundary rejection or different max and parallel values.

Independent control — Independent expected readback: The maximum multiplier has an inclusive lower bound and multiplication by one leaves parallelism unchanged.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/receipts/0ae08fc1ed896a8ce45156591b654db26c03ff910a578d1c34fccd628a09ca02.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "equal,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)
- **fix** · finite original JVM · matched. {"return": "equal,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)

### Challenge · q4

The parent’s error changes from '2' to '3'; both merged errors identify '0.5' and the maximum-factor key.

Hold the rejected 0.5 maximum fixed while changing the valid dynamic.factor from 2 to 3.

An otherwise valid factor cannot change which maximum multiplier was rejected.

Falsifier — The merged diagnostic varies with the unrelated valid input.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/receipts/534550ed660e751fefc32af8de5e11f2ae3726fb0a790f105faf7be36be5a4d5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2,key,bound|3,key,bound"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)
- **fix** · finite original JVM · matched. {"return": "0.5,key,bound|0.5,key,bound"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)

### Remaining defect · q5

Both should accept the factor as at least one, yet return a zero maximum with positive parallelism.

Set dynamic.factor to 2 and supply 4294967296 for the maximum factor. Call the same configuration factory and compare getMaxPoolSize() with getParallelism().

Multiplying 2³² by a positive integer gives a multiple of 2³². BigDecimal.intValue() returns its low 32 bits. A positive requested maximum factor must not produce a maximum smaller than parallelism.

Falsifier — The merge rejects the unrepresentable product or returns a maximum at least equal to parallelism.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/receipts/6d434ee1a05af26862c22bca2010dcd979c6cc3e89373ca5e8e88576ff351d79.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/observations.json)

### Formal obligation · general

The pool-size validation diagnostic should identify the actual rejected dynamic maximum factor.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The changed validation expression and DefaultParallelExecutionConfigurationStrategyTests single out which BigDecimal is interpolated. Catching any initialization exception would pass on both pins.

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
The first useful job result arrived 55.0 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/fresh-builds.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-junit-framework-6111-4d0a1af6/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
