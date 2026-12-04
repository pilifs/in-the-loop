# Proof Workflow review

Determining whether a pointcut applies should reuse class-filter results within a method scan and preserve the result of the union.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `fe4f1859749f`.** The original JVM returned `{"return": "false,per-method"}`.

**Landed revision `ee247528d86f`.** The original JVM returned `{"return": "false,[A, A, B]"}`.

The additional runtime on both original revisions passed its offline setup operation `9232ebef5fc4`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/fe4f1859749febef72762b4b86e1ffff5d2d989c...ee247528d86f68ec5bbd1c3321275e212e82731d) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37776) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return false. The parent’s class-filter trace is [A] followed by m repetitions of [A,B], with m at least four. The merged trace is exactly [A,A,B].

Compose A then B.

The disjunction of two false method matches is false. Class eligibility is constant for the target; the outer union may also check class eligibility.

Falsifier — Any true result, or either merged filter called once per declared method.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/receipts/f36b3e307074d40ff82e68127ed0523ec40011069a7f0a4a89dc7ae446e7705c.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false,per-method"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,[A, A, B]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)

### Variation · q2

Both return false. The parent’s trace is [B] followed by m repetitions of [B,A]; the merged trace is [B,B,A].

Reverse only the operands to `Pointcuts.union(B,A)`.

Exchanging pure branches preserves disjunction. The outer class-filter short circuit now starts with B.

Falsifier — Order changes applicability, or per-method class checks return in the reversed union.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/receipts/336699f69e88c2bd408f049bfffd56b8be3abbd8ae569f2105fc5d032a9fb1cb.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false,per-method"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,[B, B, A]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)

### Control · q3

Both return false and query A’s class filter once.

Use A alone with its original class and method predicates.

A single pointcut first admits the class and then tests its methods.

Falsifier — A false method predicate yields true, or A’s class filter runs more than once.

Independent control — Independent expected readback: A single pointcut first admits the class and then tests its methods.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/receipts/fb50a00a7406419e3f6398ad3be94869771e5d38284b77dd3bf3daf7f057d7c1.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false,[A]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,[A]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)

### Challenge · q4

For both revisions the two results, in order, are false then true.

Keep both method predicates rejecting except A matches method `hit`; compare a call with A’s class filter false to a second call with it true, on the same target declaring `hit`. B stays eligible and never matches.

A method contributes only when its own branch’s class filter accepts. B’s class admission cannot lend eligibility to A.

Falsifier — A false positive with A ineligible or failure to find `hit` with A eligible.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/receipts/bd50d7d7a95897a05bb18fd7d3db7cd2d8d1a0823b741ecd35449853c602977f.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/observations.json)

### Formal obligation · general

Determining whether a pointcut applies should reuse class-filter results within a method scan and preserve the result of the union.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR attributes repeated class-filter evaluations to MethodMatchers within the method scan. Its application startup measurements do not determine results for this fixture. Returning the same boolean without counting filter calls would miss the optimization.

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
The first useful job result arrived 67.1 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-spring-framework-377-0b62508e/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
