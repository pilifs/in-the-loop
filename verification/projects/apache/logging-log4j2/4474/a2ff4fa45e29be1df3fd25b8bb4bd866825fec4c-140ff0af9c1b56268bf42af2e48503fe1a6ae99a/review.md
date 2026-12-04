# Proof Workflow review

Reject unusable configuration keys at construction

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `a2ff4fa45e29`.** The original JVM observation was `{"return": "null|v"}`.

**Landed revision `140ff0af9c1b`.** The original JVM observation was `{"return": "IllegalArgumentException"}`.

The additional runtime on both original revisions passed its offline setup operation `1b212c82f63b`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/logging-log4j2/compare/a2ff4fa45e29be1df3fd25b8bb4bd866825fec4c...140ff0af9c1b56268bf42af2e48503fe1a6ae99a) · [Submitted PR](https://github.com/apache/logging-log4j2/pull/4474) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent constructs a pair returning (null,"v"). Landed throws IllegalArgumentException at construction.

Null key

The public entry represents a named configuration attribute and the landed constructor specifies the empty-key check.

Falsifier — Construction succeeds after landing or fails on the parent.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/receipts/084708f200b5e6e4c33f11b3db8c8a7ba7cab3b0e8cdc448259cd619d6591a82.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null|v"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)

### Variation · q2

Parent returns ("","v"). Landed throws IllegalArgumentException.

Change only the key to the empty string.

Empty and absent names share the same validation boundary.

Falsifier — The landed constructor distinguishes the two cases by accepting the empty key.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/receipts/ecef6848c8d7608e749616a556cf78f1a41fe2982bd51ca2b443b12d75e718aa.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "|v"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)

### Control · q3

Both return (" ",null) exactly.

A one-space key and null value

Whitespace is a nonempty name, and the value is nullable.

Falsifier — The key is trimmed, the value is replaced, or construction throws.

Independent control — Independent expected readback: Whitespace is a nonempty name, and the value is nullable.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/receipts/f129bdd3845eab599e2067f2e01b5a60dd315c9360817b274fff127282145178.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": " |null"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)
- **fix** · finite original JVM · matched. {"return": " |null"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)

### Challenge · q4

Parent returns a component builder. Landed throws IllegalArgumentException at the factory call.

Pass the original null key and "v" to ConfigurationBuilderFactory.newConfigurationBuilder().newKeyValuePair.

The configuration API is a separate public route to the same attribute.

Falsifier — An invalid component survives the landed factory even though direct construction rejects it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/receipts/c987bd2bb5eb26e67a4ed5231396c827f99688058cd866b79bebd2da051b7490.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "component"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/observations.json)

### Formal obligation · general

Reject unusable configuration keys at construction

All supported public inputs, configurations and operation histories at this entry.

The issue describes XML with an unusable key. The landed tests express the constructor and configuration-factory expectations. The PR says its local test runner was unavailable. A positive valid-key case alone misses the failure boundary.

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
The first useful job result arrived 39.0 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4474-85fcd9bf/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
