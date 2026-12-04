# Proof Workflow review

Exclude hidden static methods from merged annotation lookup

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `cc8f1d348de7`.** The original JVM observation was `{"return": "[i, j, base]"}`.

**Landed revision `46da05492d83`.** The original JVM observation was `{"return": "[]"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/cc8f1d348de70df2acd0c5a3c769742d81f30ee4...46da05492d831a8b8353e0f311de85d8987ce34b) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37319) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent is predicted to return ["i","j","base"]. Landed returns [].

Hierarchy with directly implemented interfaces [I,J].

The scanner visits direct interfaces in declaration order before the superclass. A static method cannot override any of these declarations.

Falsifier — The parent takes a different route or the landed scanner returns an inherited mark.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/receipts/15b209bfa3d73016541e3d49a2137b5b6e39002bbffc0376c1ba6fff399de905.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[i, j, base]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)

### Variation · q2

Parent ["j","i","base"] → landed [].

Reverse only the implements clause to [J,I] on an otherwise identical child.

Declaration order changes the old candidates' visitation but cannot turn a hidden static method into an override.

Falsifier — The landed result acquires an annotation, or parent order fails to reverse the interface pair.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/receipts/dac6552a5e4d8190f33822c685f49a4404bf87c61b5ab13b159f5c008c2b287a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[j, i, base]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)

### Control · q3

Both pins return ["base"] for the overridden method.

Use an ordinary instance override in another child and an annotated instance m in its base, no marked interfaces.

Java instance dispatch supplies a real override.

Falsifier — Fix also filters out the genuine override.

Independent control — Independent expected readback: Java instance dispatch supplies a real override.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/receipts/7bf4fa28f39de3f93661e2e5323ca78fd030e2ed8e0c00ad260c2ef8ff4ac60d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[base]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)
- **fix** · finite original JVM · matched. {"return": "[base]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)

### Challenge · q4

Parent child lookup gives ["base"] → landed []. Both direct base lookups give ["base"].

Use the original static child method but select SUPERCLASS. Independently query Base.class.getDeclaredMethod("m") with DIRECT.

Removing the parent relationship should leave the declaring method's own annotation available.

Falsifier — The merge removes the declaration's own annotation or follows an interface in SUPERCLASS mode.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/receipts/97b0e434e1585ccf123cf73a00d5c1bea640a5abca5d6249ca47eeade6075fa5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[base]|[base]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|[base]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/observations.json)

### Formal obligation · general

Exclude hidden static methods from merged annotation lookup

All supported public inputs, configurations and operation histories at this entry.

The landed tests call the package-level scanner on SUPERCLASS and TYPE_HIERARCHY. The public MergedAnnotations stream, registration-order reversal and direct declaration lookup remain predictions. Checking only the static method's own declared annotations misses the hierarchy scanner.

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

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-373-7d3fdd69/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
