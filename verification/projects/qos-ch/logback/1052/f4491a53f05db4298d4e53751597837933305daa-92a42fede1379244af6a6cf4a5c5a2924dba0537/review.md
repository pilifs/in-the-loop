# Proof Workflow review

Starting a layout-wrapping encoder without a layout should report that configuration error before an event needs formatting.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Both should still report true. Before, the event throws; after, it silently produces null despite the true lifecycle flag and recorded ERROR. The parent `f4491a53f05d` returned `true,0,NullPointerException`. The merge `92a42fede137` returned `true,1,null`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json) · candidate [`RC-bf2fcc49d4`](../../../../../review-candidates.md#rc-bf2fcc49d4)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `f4491a53f05d`.** The original JVM returned `{"return": "0,NullPointerException"}`.

**Landed revision `92a42fede137`.** The original JVM returned `{"return": "1,null"}`.

[Landed comparison](https://github.com/qos-ch/logback/compare/f4491a53f05db4298d4e53751597837933305daa...92a42fede1379244af6a6cf4a5c5a2924dba0537) · [Submitted PR](https://github.com/qos-ch/logback/pull/1052) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent starts without a missing-layout ERROR, then encode throws NullPointerException. Merge records a missing-layout ERROR at start; encode returns null.

Call start, read statuses, then encode.

Configuration failure can be diagnosed before traffic. An encoder with no layout has no event representation.

Falsifier — A merged exception, non-null payload or missing startup ERROR.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/receipts/25e1cc96aa3e834d2e8c90b2159286676323c74a06e5b183c1e62d2f6a37a8cf.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,NullPointerException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,null"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)

### Variation · q2

Parent throws on encode, then start adds no missing-layout ERROR. Merge returns null from encode before any missing-layout ERROR; start subsequently adds that ERROR.

Reverse only start and encode. Read statuses after each operation.

The null guard belongs to encode while reporting belongs to start. Reversing calls separates their effects.

Falsifier — An ERROR during the merged pre-start encode, a non-null result, or no ERROR on subsequent start.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/change-plan/receipts/153a360084f66556066b13e813773c65c73d1b2bf7f43258abd0871946d97044.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)
- **fix** · finite original JVM · matched. {"return": "null,0,1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)

### Control · q3

Both yield UTF-8 bytes 6F 6E 65 with no missing-layout ERROR.

Install a layout that returns the event string, then use the original call order.

The echo layout maps one to itself and the charset is fixed.

Falsifier — Different bytes, an exception or a spurious missing-layout error.

Independent control — Independent expected readback: The echo layout maps one to itself and the charset is fixed.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/receipts/f0c820a63322f5caa811c5e5bffab7680dcc886c3fb7816b8e76bd394e7eab16.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,6f6e65"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,6f6e65"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)

### Challenge · q4

Parent throws twice without a missing-layout ERROR. Merge returns null twice and has exactly one missing-layout ERROR after both events.

On the original unset receiver, call start once and encode two different events consecutively.

A single setup fault should be reported at start and each event should produce no bytes.

Falsifier — An event adds a duplicate missing-layout ERROR, emits bytes or throws on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/receipts/4aa9ea9f9ce5ee0f7d49b408c5aeb8d0c1a50c10be953c4bf4c05e4806f01225.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,NullPointerException,NullPointerException,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,null,null,1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)

### Remaining defect · q5

Both should still report true. Before, the event throws; after, it silently produces null despite the true lifecycle flag and recorded ERROR.

Call start on the invalid encoder; check isStarted(), then attempt encoding a known event whenever it reports true.

A client that treats started encoders as ready cannot rely on the flag alone. The landed error branch falls through to the unconditional started assignment.

Falsifier — The merge reports false on the invalid encoder, or a caller relying on true obtains the event bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/receipts/f807065e16dbb09ba563cd72c7b96fa2d9c623df46af57d86c8f7c017e8dd534.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,NullPointerException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,1,null"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/observations.json)

### Formal obligation · general

Starting a layout-wrapping encoder without a layout should report that configuration error before an event needs formatting.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #1046 reports logging loss in a conditional-configuration scenario. LayoutWrappingEncoderTest exercises a missing and a present layout. The startup flag is a separate prediction about what a readiness check can actually infer.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.6 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-logback-1052-209f0647` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-logback-1052-209f0647/change-plan/receipts/caee2762340d1941887ffbbfd2075c27eeab1187cc24fdf621e0d914c9de3933.json)

[`20261201-074000-java-pr-fast-follow-logback-1052-209f0647` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-logback-1052-209f0647.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-logback-1052-f8349546](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-logback-1052-f8349546` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-logback-1052-f8349546.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-logback-1052-f8349546/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
