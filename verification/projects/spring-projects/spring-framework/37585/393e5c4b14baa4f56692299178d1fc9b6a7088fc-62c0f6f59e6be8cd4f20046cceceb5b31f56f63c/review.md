# Proof Workflow review

Resolving an alias to a different target should validate the new binding through the registry’s existing alias check.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict X returns final but Y returns middle on both pins, despite exactly the same pre-call binding. X visits alias a twice after the prior successful target-only rewrite. Both revisions returned `final,middle`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json) · candidate [`RC-b071d62a7c`](../../../../../review-candidates.md#rc-b071d62a7c)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `393e5c4b14ba`.** The original JVM returned `{"return": "[],bean,bean,false"}`.

**Landed revision `62c0f6f59e6b`.** The original JVM returned `{"return": "[bean/a],bean,bean,false"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/393e5c4b14baa4f56692299178d1fc9b6a7088fc...62c0f6f59e6be8cd4f20046cceceb5b31f56f63c) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37585) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent installs the target without invoking the hook. Merge records exactly [(bean,a)] before installation. Both canonical names become bean.

Register the two bindings in that order and rewrite the target.

A target rewrite changes the registered edge into bean→a in registerAlias argument order. A subclass can observe whether it receives the new pair for validation.

Falsifier — Wrong or repeated arguments, no merged call, or either canonical read losing the bean binding.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/receipts/ca91702ac13d5f5dce9d482858930e160282b766b6f2f7b39600594210388b66.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[],bean,bean,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)
- **fix** · finite original JVM · matched. {"return": "[bean/a],bean,bean,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)

### Variation · q2

Parent trace is still empty; merged trace remains [(bean,a)]. Both yield bean for a and b.

Reverse only the registration calls, clear the log at the same point and repeat.

The two registrations lead to the same starting mapping; a is the only alias whose target needs replacement.

Falsifier — Registration order changes validation, its arguments or the terminal name.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/receipts/fdebd54facd4453354699cb755ce3122c27635cd3fa892afb6ea0ea36ab3392e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[],bean,bean,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)
- **fix** · finite original JVM · matched. {"return": "[bean/a],bean,bean,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)

### Control · q3

Both record exactly [(bean,a)] and return bean.

On a fresh instance register (bean,a) directly and read canonicalName(a).

The existing public registration path validates a new target/name binding before storing it.

Falsifier — Either pin skips or duplicates validation, or reports a different canonical name.

Independent control — Independent expected readback: The existing public registration path validates a new target/name binding before storing it.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/receipts/80286df9eec57303503f4837b81029bacb93a80d8d1ee06130a3093b42c7f998.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[bean/a],bean"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)
- **fix** · finite original JVM · matched. {"return": "[bean/a],bean"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)

### Challenge · q4

The parent installs bean without the hook and both reads yield bean. The merge propagates the identical veto before mutation and both reads still yield slot.

Use the same acyclic original bindings with a subclass that throws a fixture-specific veto only on (bean,a). Catch that exception from resolveAliases, then read canonicalName(a) and canonicalName(b).

A validation veto can show precisely when the proposed binding becomes externally visible.

Falsifier — The merge swallows the veto, replaces the binding despite it or reports a different terminal name.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/receipts/756c7ddec3e7617b177dfb22e346614dfeb73609f973aa2e8ecd0dd06d2e1470.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[],bean,bean,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)
- **fix** · finite original JVM · matched. {"return": "[bean/a],slot,slot,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)

### Remaining defect · q5

Predict X returns final but Y returns middle on both pins, despite exactly the same pre-call binding. X visits alias a twice after the prior successful target-only rewrite.

Compare two one-alias registries. In X resolve (slot,a) to (bean,a). In Y register (bean,a) directly. On each make one resolveAliases call with the same deterministic resolver mapping bean→middle, middle→final and all other strings to themselves; then call canonicalName(a).

The target-change path appends the already registered alias to the traversal list. The second visit resolves the intermediate result again within one public call.

Falsifier — Both registries finish at middle on the merge, or X never visits the intermediate target.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/receipts/bf4d77272fb1e92c1c6b3e91ee05fe72e366cfa1a2ab5937a25810ffef37e1a2.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "final,middle"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)
- **fix** · finite original JVM · matched. {"return": "final,middle"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/observations.json)

### Formal obligation · general

Resolving an alias to a different target should validate the new binding through the registry’s existing alias check.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The merged SimpleAliasRegistryTests cover validation of a target-only rewrite. The public callback trace and controlled veto extend that evidence to the argument order and post-call binding. Checking only the final bean name on successful resolution would miss the change.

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
The first useful job result arrived 32.5 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-1b1091b8/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
