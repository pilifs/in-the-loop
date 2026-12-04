# Proof Workflow review

Distinguish signed zero from a nonnegative SPL score

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent is predicted to yield −0 and landed +0, although the real-valued SPL formula gives approximately ln(2). The parent `372b1db88a56` returned `8000000000000000`. The merge `81b810d73f33` returned `0`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json) · candidate [`RC-82f853ebee`](../../../../../review-candidates.md#rc-82f853ebee)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `372b1db88a56`.** The original JVM observation was `{"return": "8000000000000000"}`.

**Landed revision `81b810d73f33`.** The original JVM observation was `{"return": "0"}`.

[Landed comparison](https://github.com/apache/lucene/compare/372b1db88a5614ba3f0a927ab05e858e5087782e...81b810d73f33367e466c8d2810ee19d6fb736d53) · [Submitted PR](https://github.com/apache/lucene/pull/16139) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent negative zero (raw sign bit set) → landed positive zero (all bits clear).

tfn = 1e−30, lambda = 0.25.

In binary64, 1+tfn rounds to 1 and q becomes exactly zero. The power is 1, the logarithm of the resulting unit fraction is +0 and unary minus changes its sign.

Falsifier — Different zero bits or any nonzero result.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/receipts/2738530f30b341fccd562bda0baef3e54dd9c3256a04ae0eacd0be50bf82f5e2.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "8000000000000000"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)

### Variation · q2

Both scores are ln(3) to within 1e−14.

Change only tfn from 1e−30 to 1.

q becomes 1/2, sqrt(0.25)=0.5, and the fraction is 1/3.

Falsifier — Either revision clamps the ordinary positive score or changes it outside the tolerance.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/receipts/54fa67a627b2d9f97330fad801578a2261f8ad35cf961f7171829e232af7c965.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)

### Control · q3

Both score ln(1.5) to within 1e−14.

Use tfn=1 and lambda=4.

The fraction is (2−4)/(1−4)=2/3.

Falsifier — A negative score or an inaccurate positive score.

Independent control — Independent expected readback: The fraction is (2−4)/(1−4)=2/3.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/receipts/34b2e9015bcd75c5dfdc819509c054c8aab0c1bc17e16f69cd7b00dcf1ff9c00.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)

### Challenge · q4

Both reproduce their own intent result bit for bit.

Change only the supplied BasicStats field, boost and corpus counts as a group, keeping the intent tfn and lambda.

This public distribution’s formula consumes the already normalized frequency and lambda, independently of the supplied corpus totals.

Falsifier — Changing stats changes the zero sign or yields a nonzero score.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/receipts/e75c505bca153928272003a608e265711b87e192d651f15c08a8df3696b3ab2a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "8000000000000000"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)

### Remaining defect · q5

Parent is predicted to yield −0 and landed +0, although the real-valued SPL formula gives approximately ln(2).

tfn=1 and lambda=Math.nextUp(1.0).

At q=1/2, algebra reduces the fraction to sqrt(lambda)/(1+sqrt(lambda)), near one half. Binary64 subtraction around one loses that distinction.

Falsifier — Landed returns a positive value close to ln(2) for this adjacent-to-one input.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/receipts/df18f6c3f0a124d7c930e0c9a68895e50658e7a0bdc81899e88291fcc1439501.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "8000000000000000"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/observations.json)

### Formal obligation · general

Distinguish signed zero from a nonnegative SPL score

All supported public inputs, configurations and operation histories at this entry.

Issue #16137 reports a negative score from a seeded index test. The new scalar test uses score >= 0, which also accepts negative zero. The signed-zero fixture here is an independently calculated distinction on the actual code. A strictly negative finite parent score at the reported index configuration remains unmeasured.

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
The first useful job result arrived 38.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16139-627dece1](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16139-627dece1` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16139-627dece1.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16139-627dece1/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
