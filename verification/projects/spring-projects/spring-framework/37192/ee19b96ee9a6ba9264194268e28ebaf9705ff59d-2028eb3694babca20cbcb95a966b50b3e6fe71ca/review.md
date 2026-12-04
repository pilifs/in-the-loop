# Proof Workflow review

Make charset and quality parameter names case-insensitive

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to emit text/plain;q=0.1234 unchanged. RFC 9110 permits a sender at most three digits after the decimal point. Both revisions returned `text/plain;q=0.1234`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json) · candidate [`RC-26a122a30d`](../../../../../review-candidates.md#rc-26a122a30d)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `ee19b96ee9a6`.** The original JVM observation was `{"return": "false|-1|false"}`.

**Landed revision `2028eb3694ba`.** The original JVM observation was `{"return": "true|0|true"}`.

The additional runtime on both original revisions passed its offline setup operation `d7f322fa2b22`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/ee19b96ee9a6ba9264194268e28ebaf9705ff59d...2028eb3694babca20cbcb95a966b50b3e6fe71ca) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37192) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent [false,negative,unequal hashes] → landed [true,zero,equal hashes].

Compare A to B.

Parameter names and charset identifiers are case-insensitive. Equal keys must have equal hash codes. The parent compares these particular unquoted spellings lexically when A is the receiver.

Falsifier — Asymmetric classification, nonzero comparison or unequal hashes on the landed values.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/receipts/4ba3ae2de0c364413a1831ce9cd008dd956de6bad3203dd1472e73ff1a7c7fa1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false|-1|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|0|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)

### Variation · q2

Parent [true,zero,unequal hashes] → landed [true,zero,equal hashes].

Reverse only the direction and compare B to A.

The parent chooses the charset branch from its lowercase receiver key. Equality must be symmetric and sorting consistent in both directions.

Falsifier — Changing the receiver changes the landed result.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/receipts/65d4888fb3a389591c2b61d5b22036dae6bf303f09a7868bbcb8cbb1358b4a72.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|0|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|0|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)

### Control · q3

Both report unequal; the first compares less than the second.

Use ordinary parameter pairs text/plain;profile=A and text/plain;PROFILE=B.

These ordinary parameter values keep their case-sensitive lexical meaning.

Falsifier — The implementation folds ordinary values along with parameter names.

Independent control — Independent expected readback: These ordinary parameter values keep their case-sensitive lexical meaning.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/receipts/9c068aa4a440ddcda92f5590c1f9f8426fe56c69788597d5587ab631197d830c.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)

### Challenge · q4

Parent copy still has "0.5" and quality 0.5 and accepts 1.1. Landed copy has no q and quality 1.0, and rejects 1.1 with InvalidMediaTypeException. The original remains 0.5 on both.

Parse MediaType text/plain;Q=0.5, call removeQualityValue, then inspect getParameter("q"), getQualityValue() and the original. Separately parse text/plain;Q=1.1.

Quality lookup already ignores key case. Removal should restore the absent default; the accepted interval ends at 1.

Falsifier — A stale uppercase parameter, unexpected mutation, or rejection during a valid parse.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/receipts/b7ebd831a9f03bceedfc145b332ffa36c7200c8f21366586e4b4e6fd59c02059.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0.5|0.5|0.5|accepted"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)
- **fix** · finite original JVM · matched. {"return": "null|1.0|0.5|InvalidMediaTypeException"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)

### Remaining defect · q5

Both are predicted to emit text/plain;q=0.1234 unchanged. RFC 9110 permits a sender at most three digits after the decimal point.

Construct new MediaType("text","plain",Map.of("q","0.1234")) and use toString as an outgoing Accept field value.

The constructor checks the parsed double’s range only; exact serialization tests the sender-side requirement independently of parser tolerance.

Falsifier — Construction prevents an over-precision value or the emitted weight uses at most three fractional digits.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/receipts/f4b24ebfa5771a7460d8ab0903dac90161601442e3468064809fc3243c89d704.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "text/plain;q=0.1234"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)
- **fix** · finite original JVM · matched. {"return": "text/plain;q=0.1234"} [Evidence](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/observations.json)

### Formal obligation · general

Make charset and quality parameter names case-insensitive

All supported public inputs, configurations and operation histories at this entry.

The PR reports the mixed-case inconsistency and the Q validation gap. MimeTypeTests covers equality, hashes and ordering; MediaTypeTests covers removal and rejection. Testing only the canonical lowercase spelling misses the discrepancy. The four-digit sender prediction is independent of any obligation to reject received fields.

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
The first useful job result arrived 63.2 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-spring-framework-371-9c164e2a/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
