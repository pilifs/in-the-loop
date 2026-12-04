# Proof Workflow review

Serialize AutoCloseable beans before closing them on caller-owned generators

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `226e67c0c6ec`.** The original JVM observation was `{"return": "[ClassCastException, ClassCastException]|[]|[]|true"}`.

**Landed revision `fb784dfaebd3`.** The original JVM observation was `{"return": "[ok, ok]|[A, B]|[A, B]|true"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/226e67c0c6ecd63fd1aee4f7d3cc52cf24388faf...fb784dfaebd3db62cdff8623313e36afd74a7ad4) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6197) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws ClassCastException for each, emits no root values and closes neither. Landed writes objects with ids [A,B] and logs closes [A,B].

Write beans A then B.

A caller opting into close-on-write expects one close for each completed serialization. The parent casts before writing.

Falsifier — An omitted or repeated close, changed order, or a successful write without the corresponding JSON.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/receipts/6c149098635ea2392f11cb26f40b418f0e9ed4a1d97437a1aa1e3815c3ec2a18.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ClassCastException, ClassCastException]|[]|[]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ok, ok]|[A, B]|[A, B]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)

### Variation · q2

Parent repeats the two cast failures with no output or closes. Landed root ids and close log are both [B,A].

Reverse only the bean order to B then A.

Distinct public values distinguish processing order.

Falsifier — A trace or root sequence retains the first order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/receipts/3df505eba010946a12349e81df4ce117630dbf8cc9cde15bbdeed357210abd5f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ClassCastException, ClassCastException]|[]|[]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ok, ok]|[B, A]|[B, A]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)

### Control · q3

Both emit one object with id A, close A once, and leave g open.

Use mapper.writer().writeValue(g,bean) with A.

The PR reports that the ObjectWriter entry already accepted AutoCloseable.

Falsifier — Cast failure, missing JSON, missed close, or generator closure.

Independent control — Independent expected readback: The PR reports that the ObjectWriter entry already accepted AutoCloseable.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/receipts/1dc08c76a82971e93a89e54a764ec84f0ce6b15bf1f4ff095264378223449065.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ok]|[A]|[A]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ok]|[A]|[A]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)

### Challenge · q4

Parent fails the early cast and emits only S. Landed raises DatabindException after emitting A, retains the close failure as its cause, and emits S after the object.

Use a bean with id A whose close throws a checked Exception. After catching the mapper failure, write the string sentinel S to the same g.

Ownership of the generator remains with its caller. Parsing the sink distinguishes completion from premature failure.

Falsifier — An unusable generator, loss of the first landed root, wrong exception/cause, or reversed root order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/receipts/3542b5896fc18f4e617f39e712bf37e3235974681c53d456af5af6fc6ea8ba16.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ClassCastException]|[S]|[]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)
- **fix** · finite original JVM · matched. {"return": "[DatabindException:true]|[A, S]|[A]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/observations.json)

### Formal obligation · general

Serialize AutoCloseable beans before closing them on caller-owned generators

All supported public inputs, configurations and operation histories at this entry.

The PR reports the mapper/writer discrepancy. CloseAutoCloseableTest also exercises independent writer and sequence paths. Checking that an exception occurred without reading the generator or the sink misses failures at different stages.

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
The first useful job result arrived 34.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-619-c984fd45/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
