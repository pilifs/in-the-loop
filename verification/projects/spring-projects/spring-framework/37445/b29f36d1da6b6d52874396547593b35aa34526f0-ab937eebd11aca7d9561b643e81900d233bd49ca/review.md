# Proof Workflow review

Destroy filters in reverse registration order and preserve the first failure

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b29f36d1da6b`.** The original JVM observation was `{"return": "[C]|c|[]"}`.

**Landed revision `ab937eebd11a`.** The original JVM observation was `{"return": "[C, B, A]|c|[a]"}`.

The additional runtime on both original revisions passed its offline setup operation `1107e11c82b4`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/b29f36d1da6b6d52874396547593b35aa34526f0...ab937eebd11aca7d9561b643e81900d233bd49ca) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37445) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent calls [C], throws c with no suppressed exceptions. Landed calls [C,B,A], throws the same c with suppressed [a].

Register [A,B,C].

Destruction is reverse registration order. First failure remains primary and subsequent failures retain encounter order.

Falsifier — Missing B, a new wrapper, a different primary or missing suppressed a.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/receipts/8baac080ea381b4c083fea6f30247dc541c71e0af606a79cf6bbaf0f2a4d7d7f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[C]|c|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[C, B, A]|c|[a]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)

### Variation · q2

Parent [A], throws a alone. Landed [A,B,C], throws a with suppressed [c].

Reverse only registration to [C,B,A].

The first failing callback is now A.

Falsifier — The landed primary stays c or B is skipped.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/receipts/cb193bba49c9afd041399478d09152fc4bb9fb73093300acd8713de3ea1772f2.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A]|a|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A, B, C]|a|[c]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)

### Control · q3

Both call [C,B,A] exactly once and return normally.

All three destroy callbacks succeed, registered [A,B,C].

Previous lifecycle order is preserved on the success path.

Falsifier — Changed order, duplicate callback or thrown exception.

Independent control — Independent expected readback: Previous lifecycle order is preserved on the success path.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/receipts/2b7b3aeb29544a0429a0c434e3b68f93d6affb93517acbe8eae00093bcd79f71.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[C, B, A]|ok"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[C, B, A]|ok"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)

### Challenge · q4

Parent calls only C, rethrows c alone. Landed calls [C,B,A], rethrows c and exposes suppressed [b,a].

For [A,B,C] let all three throw distinct exceptions a,b,c. Also check the actual suppression array's object identities.

The secondary failure order is observable independently of mere callback completion.

Falsifier — Suppressed order is swapped, contains c, or contains wrapper objects.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/receipts/e0205fcc043089b33284b249bbc2f3d21cef5343ebd51e974a5b2dd4fb68c0fc.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[C]|c|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[C, B, A]|c|[b, a]"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/observations.json)

### Formal obligation · general

Destroy filters in reverse registration order and preserve the first failure

All supported public inputs, configurations and operation histories at this entry.

The pinned tests assert reverse destruction, propagation across RuntimeException and Error, suppression ordering, and skipping self-suppression for the same throwable. Merely catching the first error cannot establish that B released its resources.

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
The first useful job result arrived 44.5 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-374-1fff1f6e/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
