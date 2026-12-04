# Proof Workflow review

Return no conversion when a registered Java class has no logical type

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `a7e0078d2219`.** The original JVM observation was `{"return": "NullPointerException"}`.

**Landed revision `cb1ebc20506c`.** The original JVM observation was `{"return": "null"}`.

[Landed comparison](https://github.com/apache/avro/compare/a7e0078d22191f48f752950f3647cb3e5b292ce1...cb1ebc20506c30eb652b565847bf77dd97b75893) · [Submitted PR](https://github.com/apache/avro/pull/3908) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws NullPointerException → landed returns null.

Registered BigDecimal.class with null logical type

With no logical type there is no name to select. The parent reaches getName() only when it finds the class registration.

Falsifier — Landed throws or returns a conversion.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/receipts/0eed90ac8647891e9b37364597b45e7d6436517d5215aacb72049d71a40ff558.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)
- **fix** · finite original JVM · matched. {"return": "null"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)

### Variation · q2

Both return the same instance d.

Change only the logical-type argument to decimal(8,2)

The registration is keyed by both the class identity and the logical type's name.

Falsifier — Null, an exception or a different object.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/receipts/367c47dc9913605edf31e0b350883e8717d102e8bda7e552f2df7e52e1a05686.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "same"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)
- **fix** · finite original JVM · matched. {"return": "same"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)

### Control · q3

Both return null.

A locally declared empty marker class with no registration, null type

There is no conversion map for the marker, so the old path never consults the logical type.

Falsifier — Either revision throws for an absent registration.

Independent control — Independent expected readback: There is no conversion map for the marker, so the old path never consults the logical type.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/receipts/fff9f35b0edd2554a23dc03fea5dc0c227223a2033a4ea18bb2f46d7ba694dd7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)
- **fix** · finite original JVM · matched. {"return": "null"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)

### Challenge · q4

Both return d then null.

After the intent lookup (catch the parent's exception), read getConversionFor(decimal(8,2)) and then getConversionFor(null) on that same data model

The independently indexed name-based lookup is public and the failed or empty query should leave registration intact.

Falsifier — The valid registration disappears or the second result is non-null.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/receipts/30ff0129b363901736feefc29c68587d64808f9a0d31728685bb13722f2806b7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/observations.json)

### Formal obligation · general

Return no conversion when a registered Java class has no logical type

All supported public inputs, configurations and operation histories at this entry.

The landed regression uses ReflectData.get() and its default BigDecimal registration. Explicit registration removes service-discovery differences from the public GenericData case. An unregistered datum alone never reaches the changed branch.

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

[Change-plan attempt 20261201-142000-java-pr-project-dept-avro-3908-254d17f1](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-avro-3908-254d17f1` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-avro-3908-254d17f1.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-avro-3908-254d17f1/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
