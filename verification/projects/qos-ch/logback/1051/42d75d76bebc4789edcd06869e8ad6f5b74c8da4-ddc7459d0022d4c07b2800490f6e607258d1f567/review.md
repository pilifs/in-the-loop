# Proof Workflow review

An AM/PM date pattern should advance the next rollover to its half-day boundary.

## What this review found

**Changed by the merge, and registered as a defect — 3.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Before, expect next local midnight. After, predict 13:00 EDT (17:00Z), one hour late for local noon (16:00Z). The parent `42d75d76bebc` returned `2026-03-09T04:00:00Z`. The merge `ddc7459d0022` returned `2026-03-08T17:00:00Z`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json) · candidate [`RC-27294a1f4e`](../../../../../review-candidates.md#rc-27294a1f4e)
- `q6` · Before, expect a future date under daily periodicity. After, predict the exact input midnight again. The parent `42d75d76bebc` returned `later`. The merge `ddc7459d0022` returned `same`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json) · candidate [`RC-b15711fd2f`](../../../../../review-candidates.md#rc-b15711fd2f)
- `q7` · Both format the same filename component twice. Parent predicts false for the collision-free flag. The merge predicts true. The parent `42d75d76bebc` returned `false,true`. The merge `ddc7459d0022` returned `true,true`. [Claim](#remaining-defect--q7) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json) · candidate [`RC-aa7aef84d7`](../../../../../review-candidates.md#rc-aa7aef84d7)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `42d75d76bebc`.** The original JVM returned `{"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"}`.

**Landed revision `ddc7459d0022`.** The original JVM returned `{"return": "HALF_DAY,2026-01-02T12:00:00Z"}`.

[Landed comparison](https://github.com/qos-ch/logback/compare/42d75d76bebc4789edcd06869e8ad6f5b74c8da4...ddc7459d0022d4c07b2800490f6e607258d1f567) · [Submitted PR](https://github.com/qos-ch/logback/pull/1051) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect TOP_OF_DAY and January 3 00:00Z. After, expect HALF_DAY and January 2 12:00Z.

Start at 2026-01-02T11:59:59Z.

The formatted AM/PM token changes at noon before the date changes.

Falsifier — A landed trigger skips noon, fires early or has the wrong periodicity.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/daf5895895e6f6c5461d7131bd590fda89fa219c27a9536b0bd51b4f0b093b56.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "HALF_DAY,2026-01-02T12:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Variation · q2

Before, expect TOP_OF_DAY and January 3 00:00Z. After, HALF_DAY and January 3 00:00Z.

Change only the start instant to 2026-01-02T12:00:00Z, exactly on the boundary.

The next change after noon is midnight, not noon again.

Falsifier — The returned boundary is at or before the input, or after midnight.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/30302c15ece127a8a598139d2216013fe16e52e1730ca6ff04b6dc3f5028a2d6.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "HALF_DAY,2026-01-03T00:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Control · q3

Both select TOP_OF_DAY and January 3 00:00Z.

Use pattern yyyy-MM-dd with the original morning instant.

A date-only pattern has no noon distinction.

Falsifier — Either pin promotes a date-only pattern to half-day.

Independent control — Independent expected readback: A date-only pattern has no noon distinction.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/16e36a2bb46c636c145a225d320730cc4749caa40ad7979a0f95f8cbd43c9fc7.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "TOP_OF_DAY,2026-01-03T00:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Challenge · q4

Before, expect one daily barrier. After, expect three in order: January 2 noon, January 3 midnight, January 3 noon. The public count must be three.

Use the AM/PM pattern. Call periodBarriersCrossed on January 2 00:00Z to January 3 12:00Z and independently enumerate the successive triggers.

The interval spans 36 hours in UTC and includes exactly these format changes.

Falsifier — The count differs from the three enumerated boundaries or any trigger moves.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/bd06820019cbbd74c9935ca1078611e4338ee2e05b275dc3bea7d6aba3c561f5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,[2026-01-03T00:00:00Z]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "3,[2026-01-02T12:00:00Z, 2026-01-03T00:00:00Z, 2026-01-03T12:00:00Z]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Remaining defect · q5

Before, expect next local midnight. After, predict 13:00 EDT (17:00Z), one hour late for local noon (16:00Z).

Use America/New_York, the same AM/PM pattern, and 2026-03-08T05:00Z, local midnight on the spring-forward day. Read the next trigger in local time.

Civil noon is when the AM/PM marker changes. Adding twelve elapsed hours to this local midnight crosses a one-hour clock advance.

Falsifier — The merge returns the actual local noon, 16:00Z.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/0e71cd22784e3a8891c8cbc553000c38308f413b141af940f4f49404465b13ae.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2026-03-09T04:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-03-08T17:00:00Z"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Remaining defect · q6

Before, expect a future date under daily periodicity. After, predict the exact input midnight again.

At 2026-01-02T00:00Z, call getEndOfNextNthPeriod(start, 1_073_741_824) with the AM/PM pattern.

HALF_DAY multiplies the int period count by 12 before adding hours. For this count that product is three times 2^32, which wraps to zero. A positive future period cannot end at the input.

Falsifier — The merge returns a strictly later instant consistent with the requested half-days.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/47c5a96d280cd965a804659993a706eb78fce6abca4835ac9b62d6a23752d8e0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "later"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "same"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Remaining defect · q7

Both format the same filename component twice. Parent predicts false for the collision-free flag. The merge predicts true.

Construct RollingCalendar("EEE-a", UTC, Locale.US). Read isCollisionFree() and independently format two consecutive Mondays at 09:00 UTC with the same Java date pattern.

The parent’s daily branch checks a seven-day displacement. The merged half-day branch checks one day, which toggles the weekday but cannot detect a weekly repeat.

Falsifier — The merge reports the collision, or the two Monday names differ under the stated pattern.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/receipts/d0e7e9da4acd180f1d5c5df1d9ea8aefc3e3b854752b8062d2ceac93d2ba9c88.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/observations.json)

### Formal obligation · general

An AM/PM date pattern should advance the next rollover to its half-day boundary.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #976 reports daily rollover with the AM/PM pattern. RollingCalendarTest covers detection, boundaries and collisions. Matching only the enum leaves the computed time untested. The daylight-saving prediction goes beyond the reported UTC examples.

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
The first useful job result arrived 26.7 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-logback-1051-02718f61](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-logback-1051-02718f61` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-logback-1051-02718f61.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-logback-1051-02718f61/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
