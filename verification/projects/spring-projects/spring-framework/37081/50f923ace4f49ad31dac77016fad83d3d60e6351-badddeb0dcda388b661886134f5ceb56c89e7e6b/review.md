# Proof Workflow review

Exclude static getter methods from instance property discovery

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `50f923ace4f4`.** The original JVM observation was `{"return": "getId|true|42"}`.

**Landed revision `badddeb0dcda`.** The original JVM observation was `{"return": "absent"}`.

The additional runtime on both original revisions passed its offline setup operation `1eeff053f4d1`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/50f923ace4f49ad31dac77016fad83d3d60e6351...badddeb0dcda388b661886134f5ceb56c89e7e6b) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37081) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns a descriptor whose read method is the static getId. Landed returns null.

Look up id.

An instance property read method in JDK beans introspection belongs to the instance.

Falsifier — The landed descriptor still invokes the static method or the parent lacks it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/receipts/99be7eb451306fa14b29706b9ebf73dd524149638dd008ec20391d37e8ab74a3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "getId|true|42"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)

### Variation · q2

Parent returns a descriptor reading the static isActive; landed returns null.

Change only the lookup name from id to active.

The boolean is-prefix should have the same static exclusion as the get-prefix.

Falsifier — A readable static boolean property survives.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/receipts/94eb3ec6a0fdc224ac66f60d6140cd9203c1666b4bd3d86fb90216331ce9a658.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "isActive|true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)

### Control · q3

Both return the instance method getLabel and the string L.

Look up label and invoke its read method on a new Bean.

The getter is a valid nonstatic zero-argument accessor.

Falsifier — Loss of label or a different receiver/result.

Independent control — Independent expected readback: The getter is a valid nonstatic zero-argument accessor.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/receipts/3b24f9145e3f68ba4b26f2f866700e01daf60a77840358e79ffd6e9d6df25faf.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "getLabel|false|L"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)
- **fix** · finite original JVM · matched. {"return": "getLabel|false|L"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)

### Challenge · q4

Parent [active,id,label] → landed [label].

Enumerate BeanUtils.getPropertyDescriptors on the same class, retaining just active,id,label in encounter order.

The basic resolver collects property names in a TreeMap. This tests agreement of enumeration and individual lookup.

Falsifier — A named lookup disappears but its descriptor survives enumeration, or the filtered order changes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/receipts/746e62f84f1084d704fe160373013a1cbab0783c24efc8d594b7a7305b422d26.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[active, id, label]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[label]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/observations.json)

### Formal obligation · general

Exclude static getter methods from instance property discovery

All supported public inputs, configurations and operation histories at this entry.

The landed test compares the package-level resolver with JDK Introspector. The PR reports that the full spring-beans tests passed. Calling the JDK introspector alone would miss whether Spring’s public descriptor cache uses the new behavior.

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
The first useful job result arrived 44.3 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-370-290779a2](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-370-290779a2` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-370-290779a2/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
