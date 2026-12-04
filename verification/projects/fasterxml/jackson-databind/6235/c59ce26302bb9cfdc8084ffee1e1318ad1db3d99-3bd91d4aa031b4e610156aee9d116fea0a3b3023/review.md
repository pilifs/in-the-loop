# Proof Workflow review

Emit enum names for string-shaped Month values

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `c59ce26302bb`.** The original JVM observation was `{"return": "[0,11]|[JANUARY, DECEMBER]"}`.

**Landed revision `3bd91d4aa031`.** The original JVM observation was `{"return": "[\"JANUARY\",\"DECEMBER\"]|[JANUARY, DECEMBER]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/c59ce26302bb9cfdc8084ffee1e1318ad1db3d99...3bd91d4aa031b4e610156aee9d116fea0a3b3023) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6235) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent writes integer tokens [0,11]. Landed writes strings ["JANUARY","DECEMBER"] and reads those months in order.

Write [JANUARY,DECEMBER].

The explicit shape requests text, and Month.name() is independent of locale and numeric indexing.

Falsifier — Numeric output, localized labels, or a readback with different months.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/receipts/d582ad178e84b576a6354632b54f2e572eb61cd2ea12e0ed076420811134d296.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0,11]|[JANUARY, DECEMBER]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"JANUARY\",\"DECEMBER\"]|[JANUARY, DECEMBER]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)

### Variation · q2

Parent [11,0] → landed ["DECEMBER","JANUARY"], with that same readback order.

Reverse only the input array.

Array serialization preserves encounter order.

Falsifier — Reversal is ignored or enum names become their ordinals.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/receipts/70c4681bf818fecb83cfa6e1f665f258b25222b10c106d73f3a9e77b337914e7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[11,0]|[DECEMBER, JANUARY]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"DECEMBER\",\"JANUARY\"]|[DECEMBER, JANUARY]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)

### Control · q3

Both emit [0,11] for the original two months.

Remove the string override, keep ONE_BASED_MONTHS disabled.

The default Month representation at these pins is a numeric index.

Falsifier — A string leaks into default output or the origin changes to one.

Independent control — Independent expected readback: The default Month representation at these pins is a numeric index.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/receipts/1293d6e112ccf3016e7d8d91d7aff87e2695c340f0d3ab27c2bd2035ecb049d3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0,11]|[JANUARY, DECEMBER]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0,11]|[JANUARY, DECEMBER]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)

### Challenge · q4

Parent advertises the date-time string format and supplies no enum list. Landed calls enumTypes with names in Month.values() order, JANUARY through DECEMBER, each exactly once.

Keep the STRING override and use acceptJsonFormatVisitor on Month.class with a recording JsonStringFormatVisitor.

Every listed spelling can be compared with the serializer’s public output for the corresponding month.

Falsifier — A misleading format marker or any missing, duplicated, or reordered advertised name.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/receipts/ff7e2d37b84249f2e87c8cdecc67511dfe0272c0c27249c1a17c4b76c7bd1cf1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[date-time]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)
- **fix** · finite original JVM · matched. {"return": "[JANUARY, FEBRUARY, MARCH, APRIL, MAY, JUNE, JULY, AUGUST, SEPTEMBER, OCTOBER, NOVEMBER, DECEMBER]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/observations.json)

### Formal obligation · general

Emit enum names for string-shaped Month values

All supported public inputs, configurations and operation histories at this entry.

MonthSerializerTest covers annotated and configuration overrides across all months and index settings. DateTimeSchemasTest observes the visitor. Token-only parsing as text can hide a numeric representation.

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
The first useful job result arrived 38.6 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-623-e68fe982/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
