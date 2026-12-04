# Proof Workflow review

Make equality symmetric for a composite map's visible entries

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `9bcdf1ad352a`.** The original JVM observation was `{"return": "false"}`.

**Landed revision `e47c6c4ddc9f`.** The original JVM observation was `{"return": "true"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/9bcdf1ad352a3700eb2718dd71f6f56d8dac8de5...e47c6c4ddc9f88c901a93497dd225b21d20e8d80) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37401) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent false → landed true.

c.equals(e)

Maps are equal exactly when they have the same key/value mappings. The objects were allocated independently.

Falsifier — Landed rejects the equal ordinary map or parent already accepts it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/receipts/76b2f09647dc43e6cb9628f70543e010a2ff471c7faccaaaa41640de073024a8.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)

### Variation · q2

True on both.

Reverse only the receiver and argument to e.equals(c)

The regular map checks the composite's visible key/value lookups.

Falsifier — Direction still changes the landed answer.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/receipts/e9007815e6411acf61982c3d2975faa02209d4c56fa98254d804e90929413203.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)

### Control · q3

Both return false for c.equals(e).

Change e's value at b from 2 to 3

Equal keys and sizes do not compensate for differing values.

Falsifier — Landed ignores the changed value.

Independent control — Independent expected readback: Equal keys and sizes do not compensate for differing values.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/receipts/2d418aac3a52c49773c5a62c44b4c061a67de306460effcdab461c5a58d799b0.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)
- **fix** · finite original JVM · matched. {"return": "false"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)

### Challenge · q4

Parent [true,true], size 2. Landed [true,false], size 1, with hash 192.

Add e, then c, to an initially empty HashSet. Record both add results and size. Also read c.hashCode()

A map's hash is the sum of key/value XOR hashes: (97 XOR 1)+(98 XOR 2)=192. Parent identity equality ensures distinct entries even in the event of a hash collision.

Falsifier — Equal maps occupy two slots on landed, or its hash differs from 192.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/receipts/8e8f9077988d9bdf8df2c3b389089f7cf4b5348bd67783650c0650d4554cbd96.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true|2"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|false|1|192"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/observations.json)

### Formal obligation · general

Make equality symmetric for a composite map's visible entries

All supported public inputs, configurations and operation histories at this entry.

The PR reports the asymmetric parent result. Landed tests include null values and a colliding hidden key. Comparing only the ordinary map to the composite would pass the parent. Readback through HashSet tests the joint equality and hash contract.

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
The first useful job result arrived 49.6 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-374-f330902d](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-374-f330902d` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-374-f330902d/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
