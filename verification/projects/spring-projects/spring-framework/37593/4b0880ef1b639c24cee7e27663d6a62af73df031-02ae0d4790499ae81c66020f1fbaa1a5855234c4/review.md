# Proof Workflow review

Profile expressions missing an operand or an operator should fail during construction, before they can select a component.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict both accept and match. The landed parser deliberately accepts the doubled operator, but the same branch also admits a third adjacent operator. Both revisions returned `true`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json) · candidate [`RC-3a85a7e334`](../../../../../review-candidates.md#rc-3a85a7e334)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `4b0880ef1b63`.** The original JVM returned `{"return": "true,false"}`.

**Landed revision `02ae0d479049`.** The original JVM returned `{"return": "rejected,0"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/4b0880ef1b639c24cee7e27663d6a62af73df031...02ae0d4790499ae81c66020f1fbaa1a5855234c4) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37593) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent constructs a predicate with results [true,false]. Landed rejects the expression during construction.

Use `"dev &"`.

A binary conjunction requires a right operand. The parent merges a single parsed predicate unchanged.

Falsifier — A landed predicate, or a parent predicate with a different truth table.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/receipts/1d3a8865391c10bc4af2c93b1e6e02ae8f5c40e7957a9a4df4e56ec3d012b16d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)
- **fix** · finite original JVM · matched. {"return": "rejected,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)

### Variation · q2

Parent again yields [true,false]. Landed rejects the missing left operand at construction.

Reverse only the token order to `"& dev"`.

Moving the same operator exchanges the missing operand’s side.

Falsifier — Either revision treats the reversed case differently from this prediction.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/receipts/1397a554ea1309c8762acb579247c53b5f62fb942ec151050a490641e2e379af.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)
- **fix** · finite original JVM · matched. {"return": "rejected,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)

### Control · q3

Both construct a predicate and yield [true,false]. With dev and prod both active it returns false.

Use `"dev & !prod"`.

The truth table follows conjunction and negation.

Falsifier — Rejection or any different truth value.

Independent control — Independent expected readback: The truth table follows conjunction and negation.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/receipts/78e64d607183aad8f587207ffc823ea7183b461e9b309825f81bd8b10464ebd8.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,false,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,false,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)

### Challenge · q4

Parent returns true because it implicitly combines alternatives. Landed rejects before the supplied predicate can be called.

Use `"dev !prod"`, then, if constructed, pass a predicate that never reports an active profile.

With both names false, dev OR NOT prod is true. An explicit operator is required between operands.

Falsifier — The merged expression participates in selection or the parent yields false.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/receipts/315e00fe6ab1bb5d8955938301ef3203f9d77587179bf748c97a513184284891.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)
- **fix** · finite original JVM · matched. {"return": "rejected,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)

### Remaining defect · q5

Predict both accept and match. The landed parser deliberately accepts the doubled operator, but the same branch also admits a third adjacent operator.

Use `"dev &&& prod"`, with both names active.

Three ampersands exceed both the documented single operator and the doubled spelling covered by the test.

Falsifier — A construction-time rejection on the merge refutes this residual grammar prediction.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/receipts/e271011ab6c0a3d1a1458771a6d251e2f9614a168e54979069c03d9696717514.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/observations.json)

### Formal obligation · general

Profile expressions missing an operand or an operator should fail during construction, before they can select a component.

All supported inputs and caller histories at this public entry on the two pinned revisions.

ProfilesTests records malformed leading, trailing and adjacent terms, and covers doubled operators. The triple-operator outcome is inferred from the repeated AND branch. A valid profile fixture alone cannot distinguish the parsers.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.9 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-4c53b2dd/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
