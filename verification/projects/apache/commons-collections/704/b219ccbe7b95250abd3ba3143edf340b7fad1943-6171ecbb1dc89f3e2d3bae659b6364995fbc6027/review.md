# Proof Workflow review

Reading an integer with a default function should preserve the full 32-bit value, including when a map entry is present.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b219ccbe7b95`.** The original JVM returned `{"return": "-24,[]"}`.

**Landed revision `6171ecbb1dc8`.** The original JVM returned `{"return": "1000,[]"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/b219ccbe7b95250abd3ba3143edf340b7fad1943...6171ecbb1dc89f3e2d3bae659b6364995fbc6027) · [Submitted PR](https://github.com/apache/commons-collections/pull/704) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns −24; merge returns 1000. The callback log is empty on both.

Use one mapping k → 1000.

1000 modulo 256 is 232, which sign-extends from byte to −24. The entry already supplies the int.

Falsifier — A truncated merged return, or any call to the default function.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/receipts/c7de90ceee567af429e9ccf1e64eb6d01de26621e7d5438ecd5ba80b9bbf9210.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-24,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)
- **fix** · finite original JVM · matched. {"return": "1000,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)

### Variation · q2

Parent returns 24; merge returns −1000. Neither invokes the callback.

Change only the map value to −1000.

The low eight bits of −1000 denote signed byte 24.

Falsifier — A merged positive result or a callback invocation.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/receipts/0c9eb237023f268e9fc5fc116e3da7b42dcde8d65280d71fbae99927f0ee2205.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "24,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1000,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)

### Control · q3

Both return 127 with an empty callback log.

Use 127 as the map value.

127 fits both byte and int unchanged.

Falsifier — Either loses the value or requests a default.

Independent control — Independent expected readback: 127 fits both byte and int unchanged.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/receipts/6c04d0d212421e8f31f5b2507b41c2f74f86abb53bb28723447042956cd6e33a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "127,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)
- **fix** · finite original JVM · matched. {"return": "127,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)

### Challenge · q4

Parent returns −1; merge returns 2147483647. Both log exactly [k].

Remove the entry. Retain the recording function returning Integer.MAX_VALUE.

The callback value has low byte FF and is an already-valid full int. Its key is independently visible.

Falsifier — A repeated or wrong key, or truncation of the default on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/receipts/c44fd7a541c3a0eb0cfdcda4e5da32ecdf749105991cee5fdefd0e5d60db76c5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1,[k]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)
- **fix** · finite original JVM · matched. {"return": "2147483647,[k]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/observations.json)

### Formal obligation · general

Reading an integer with a default function should preserve the full 32-bit value, including when a map entry is present.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR and MapUtilsTest distinguish stored and default-function values. A test using key → 0 exercises the function overload while concealing its narrowing.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-collections-fadf4c27` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-fadf4c27/change-plan/receipts/8c6250612533a39cf021e1d5d14a3f1bb3d784c11565c776761d8736a11651bf.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-fadf4c27` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-fadf4c27.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-collections-9d92a478](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-9d92a478` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-collections-9d92a478/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
