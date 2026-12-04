# Proof Workflow review

Freeze handler selectors when a predicate is built

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b34ac80089f8`.** The original JVM observation was `{"return": "true|true"}`.

**Landed revision `a5e9021c0c1b`.** The original JVM observation was `{"return": "false|true"}`.

The additional runtime on both original revisions passed its offline setup operation `adea63d2be91`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/b34ac80089f828a65a86a8453eb95d2e206fee5e...a5e9021c0c1b0814f6e56f36a79d7169895cc29c) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37599) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent [p(String),q(String)] = [true,true] → landed [false,true].

Perform B then M.

Only the later predicate was built with a package matching java.lang.String.

Falsifier — Both landed predicates change together or the newly built one cannot see the added package.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/receipts/8f57270d26d7e3996635c1f8c82585dbf7f88131deba2ec540695d4795d3c7b5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)

### Variation · q2

Both give [true,true].

Reverse only the operations to M then B.

Both builds now follow the builder mutation.

Falsifier — The retained predicate fails to include a selector present at its construction.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/receipts/e3ab111d7aafceb6359e4ca2236f9f0707d90f80389a23d4acab47e60ba18e25.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)

### Control · q3

Both p and q match on both revisions.

Perform B then M but test a concrete org.example.api.Controller fixture.

The original package was included throughout.

Falsifier — Earlier selectors disappear when the builder gains a package.

Independent control — Independent expected readback: The original package was included throughout.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/receipts/f658a0e5582298b3976cbe9801d49122646667258b8dc2937d6030614bec7931.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)

### Challenge · q4

Parent gives [true,true], landed [false,true].

With B then M use a fresh second builder mutation assignableType(Runnable.class). Test a fixture outside both packages implementing Runnable against the same p and a new build.

Selector sources are disjunctive and share the same snapshot boundary.

Falsifier — A package-only defensive copy leaves the earlier predicate matching the added type.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/receipts/d2624e5257eb41aaf6b045ab500daf5372e7dbb8d97c8cef9adccc348b61f9a1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/observations.json)

### Formal obligation · general

Freeze handler selectors when a predicate is built

All supported public inputs, configurations and operation histories at this entry.

The PR reports a failing assertion before the change. HandlerTypePredicateTests exercises all three collections. Testing only the newest build misses mutation of predicates already in use.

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
The first useful job result arrived 49.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-375-0272724b](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-375-0272724b` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-375-0272724b/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
