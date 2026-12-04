# Proof Workflow review

Count nanoseconds on the negative side of the epoch

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `4bec628b057d`.** The original JVM observation was `{"return": "998999999"}`.

**Landed revision `912ab25169ab`.** The original JVM observation was `{"return": "-1"}`.

[Landed comparison](https://github.com/apache/avro/compare/4bec628b057d2c55447e8e228ceb20158b1c91a4...912ab25169ab829d5c523fd231b5abb286c4dbe1) · [Submitted PR](https://github.com/apache/avro/pull/3813) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent 998999999L → landed −1L.

Instant.EPOCH.minusNanos(1)

The instant is exactly one nanosecond before zero. The PR gives the historical value.

Falsifier — A different signed long on either pin.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/receipts/23a24141e3fa1fcfdb9edf20e6abf899c398a6d9a97e60a78bb5b83b21a6cc65.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "998999999"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)

### Variation · q2

Both return 1L.

Change only the offset from −1 ns to +1 ns.

Positive epoch seconds plus the nanosecond field need no negative adjustment.

Falsifier — Either returns zero, a negative value, or a different scale.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/receipts/50a42dd59d8f5a04e89b8abec32de7b6b6f95f78db87523d065de6fdbfb3265e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)
- **fix** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)

### Control · q3

Both return −1000000000L.

Use Instant.ofEpochSecond(-1) with no fractional part.

One whole second contains one billion nanoseconds.

Falsifier — A microsecond count or a value of the wrong sign.

Independent control — Independent expected readback: One whole second contains one billion nanoseconds.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/receipts/4fa2f690f1a29969a7eca4af0eb7d24885e01ab2b63509a5e47489392c700050.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1000000000"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1000000000"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)

### Challenge · q4

Parent returns EPOCH + 998999999 ns. Landed returns the original EPOCH − 1 ns exactly.

Pass the intent result to fromLong.

The decoder takes a quotient and remainder in nanoseconds and Instant normalizes the remainder.

Falsifier — The written number looks correct but its decoded Instant differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/receipts/f78a7d60bbcab90eb44796ae3cbafb6bdfab99d134a214289177981311d70e0f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "998999999|0|998999999"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1|-1|999999999"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/observations.json)

### Formal obligation · general

Count nanoseconds on the negative side of the epoch

All supported public inputs, configurations and operation histories at this entry.

The PR reports the parent result. TestTimeConversions asserts the two directions separately. Constructing only a Java Instant never exercises Avro’s conversion. The proposed round trip remains unmeasured.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.4 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-avro-3813-40cd7c34](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-avro-3813-40cd7c34` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-avro-3813-40cd7c34/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
