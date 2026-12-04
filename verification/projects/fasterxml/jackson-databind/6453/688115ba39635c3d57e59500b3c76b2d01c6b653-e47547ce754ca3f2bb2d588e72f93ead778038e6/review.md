# Proof Workflow review

Reuse a converted value’s delegate once per type and property

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent is predicted to write ["00:00","02:00"]; landed ["00:00","00:00"]. The PR explicitly describes the first writer’s timezone remaining in effect. The parent `688115ba3963` returned `{"stamp":"00:00"}|{"stamp":"02:00"}`. The merge `e47547ce754c` returned `{"stamp":"00:00"}|{"stamp":"00:00"}`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json) · candidate [`RC-34e0b326a8`](../../../../../review-candidates.md#rc-34e0b326a8)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `688115ba3963`.** The original JVM observation was `{"return": "[\"A\",\"A\",\"B\"]|[A, A, B]"}`.

**Landed revision `e47547ce754c`.** The original JVM observation was `{"return": "[\"A\",\"A\",\"B\"]|[A, B]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/688115ba39635c3d57e59500b3c76b2d01c6b653...e47547ce754ca3f2bb2d588e72f93ead778038e6) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6453) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both emit ["A","A","B"]. Parent contextualization callbacks [A,A,B] → landed [A,B].

Serialize a list wrapping [A,A,B] with writeValueAsString.

The two As share an output class and property context. A B needs a separate delegate.

Falsifier — A wrong JSON sequence, a redundant landed A callback or reuse of A for B.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/receipts/d21a351507f64d34d5059f5c4821a20ce82c5dbf3f7963298d660c7cb5b69cfb.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[\"A\",\"A\",\"B\"]|[A, A, B]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"A\",\"A\",\"B\"]|[A, B]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)

### Variation · q2

Both emit ["B","A","A"]. Parent callbacks [B,A,A] → landed [B,A].

Reverse only the list to [B,A,A].

First encounter determines contextualization order, repeated output types can reuse the result.

Falsifier — JSON or callbacks preserve the forward order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/receipts/743a3a64c6ca0be4fe465c9daa53ad3a9be0f5f5db2dd0468cffb2e6f0941916.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[\"B\",\"A\",\"A\"]|[B, A, A]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"B\",\"A\",\"A\"]|[B, A]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)

### Control · q3

Both emit [null,"A",null] with one A contextualization.

Wrap [null,A,null] as three non-null Input instances.

A conversion result of null has no runtime class to resolve.

Falsifier — Contextualization for a null result, lost positions, or extra calls.

Independent control — Independent expected readback: A conversion result of null has no runtime class to resolve.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/receipts/d95efc5ace53c4521ab9df61eee1109dd3ec331725d3c0e7539dc4aad01033fb.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[null,\"A\",null]|[A]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "[null,\"A\",null]|[A]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)

### Challenge · q4

Both emit two objects with those two "A" fields in that order. Parent makes four A contextualizations, landed two, one per property.

Use the same counting A serializer for two named Input properties first and second on two successive beans, explicitly ordering the properties first,second.

Reuse within a property must preserve property-specific context.

Falsifier — A single delegate shared across both properties or four repeated landed resolutions.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/receipts/93d943b4b0b73034dd76049b2e7b44320704ea9fe52ec0cb71be8f6cdae15883.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[{\"first\":\"A\",\"second\":\"A\"},{\"first\":\"A\",\"second\":\"A\"}]|[A:first, A:second, A:first, A:second]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "[{\"first\":\"A\",\"second\":\"A\"},{\"first\":\"A\",\"second\":\"A\"}]|[A:first, A:second]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)

### Remaining defect · q5

Parent is predicted to write ["00:00","02:00"]; landed ["00:00","00:00"]. The PR explicitly describes the first writer’s timezone remaining in effect.

On one mapper, write the Unix epoch via a Date-to-Object converter on a Date property patterned HH:mm. Use a UTC ObjectWriter then a GMT+02:00 ObjectWriter, inspecting the same property in order.

Two writer-level timezones at the same instant differ by two hours, even when the output class and property match.

Falsifier — Landed honors the second writer’s zone or parent also reuses the first zone.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/receipts/34f872ddd4719da043b773164c8111f9b71c7d077cca90ac1fa9498bd6c2c8c8.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "{\"stamp\":\"00:00\"}|{\"stamp\":\"02:00\"}"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)
- **fix** · finite original JVM · matched. {"return": "{\"stamp\":\"00:00\"}|{\"stamp\":\"00:00\"}"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/observations.json)

### Formal obligation · general

Reuse a converted value’s delegate once per type and property

All supported public inputs, configurations and operation histories at this entry.

The PR reports counts 21/5 → 1/1 for its two-type fixture and identifies the writer-timezone limitation. The landed regression also checks null, NON_EMPTY and cross-mapper isolation. Equal JSON on repeated writes does not establish delegate reuse.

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
The first useful job result arrived 38.8 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-645-ee27f6bb/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
