# Proof Workflow review

Keep the enum default and declaration order through an IDL round trip

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `87212a6d4724`.** The original JVM observation was `{"return": "[ACTIVE, INACTIVE]|null|false"}`.

**Landed revision `326950f40c11`.** The original JVM observation was `{"return": "[ACTIVE, INACTIVE]|ACTIVE|true"}`.

The additional runtime on both original revisions passed its offline setup operation `091f2727f27e`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/avro/compare/87212a6d47247a30dff247d16386d722c56d4390...326950f40c1172f7564c757b0e51c39883721083) · [Submitted PR](https://github.com/apache/avro/pull/3822) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both retain that symbol order. Parent default null → landed ACTIVE. The landed declaration ends with `} = ACTIVE;`.

Use symbols [ACTIVE,INACTIVE].

Symbol position and default are independent parts of an Avro enum schema.

Falsifier — Default lost or changed, or ordered symbols change after parsing.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/receipts/50f88dd7b06a4b1ba0f096a087b43fe91a8747b95f628a225826da8de0804c28.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ACTIVE, INACTIVE]|null|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ACTIVE, INACTIVE]|ACTIVE|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)

### Variation · q2

Both read that reversed order. Parent still gives null, landed still gives ACTIVE, now the second symbol.

Reverse only the symbol list to [INACTIVE,ACTIVE].

A default is selected by declared symbol, not inferred from ordinal zero.

Falsifier — Landed picks INACTIVE or normalizes the symbols into a different order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/receipts/7774e6fa780fd5384aa66a23bf435cf08a085db9443f7e6c8b555d364ef8d4b0.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[INACTIVE, ACTIVE]|null|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[INACTIVE, ACTIVE]|ACTIVE|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)

### Control · q3

Both yield [ACTIVE,INACTIVE] and a null default, with no default suffix.

Use the no-default createEnum overload with the original symbols.

Omitting a default in the schema must not invent one.

Falsifier — A synthesized default or reordered declaration.

Independent control — Independent expected readback: Omitting a default in the schema must not invent one.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/receipts/7483976158b23791304c79129bd568a80ec99ce72e1c00052e13b5fda6419b6e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ACTIVE, INACTIVE]|null|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ACTIVE, INACTIVE]|null|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)

### Challenge · q4

Both retain [ACTIVE,INACTIVE]. Parent again loses the default; landed returns ACTIVE.

On the original input use IdlUtils.writeIdlSchema, parse the result, then inspect getMainSchema().

Standalone schema output must carry the same enum metadata as a protocol declaration.

Falsifier — One output form preserves the fallback and the other loses it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/receipts/a82ba05501652d5f4a443d6f3c3218ac2b1c6a879d44cd3f59655bb29ea834c4.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ACTIVE, INACTIVE]|null|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ACTIVE, INACTIVE]|ACTIVE|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/observations.json)

### Formal obligation · general

Keep the enum default and declaration order through an IDL round trip

All supported public inputs, configurations and operation histories at this entry.

The test checks both the textual clause and re-reading named schemas. The PR describes the loss in the previous writer. Finding ACTIVE somewhere in the file is insufficient because it already occurs in the symbols.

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
The first useful job result arrived 38.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-avro-3822-b7f465e9](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-avro-3822-b7f465e9` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-avro-3822-b7f465e9/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
