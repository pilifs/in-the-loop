# Proof Workflow review

Moving URI assertions to the shared base class should preserve fragment matching, assertion failures and the returned chaining receiver.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent exposes a protected field of type org.assertj.core.internal.Uris. Predict NoSuchFieldException on the merge. Subclasses referring to that inherited member lose that access. The parent `01230a16a281` returned `true,org.assertj.core.internal.Uris`. The merge `ef7ca9655ec8` returned `absent`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json) · candidate [`RC-6b7ade14aa`](../../../../../review-candidates.md#rc-6b7ade14aa)

**Primary intent — the property holds on the parent and on the merge.**

**Parent `01230a16a281`.** The original JVM returned `{"return": "absence,true"}`.

**Landed revision `ef7ca9655ec8`.** The original JVM returned `{"return": "absence,true"}`.

[Landed comparison](https://github.com/assertj/assertj/compare/01230a16a2812f8596974c09b4fee9a128c556c0...ef7ca9655ec8200a072cc4bc2f81a1e1944927f3) · [Submitted PR](https://github.com/assertj/assertj/pull/4423) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both pins return the same receiver from the first call, then throw AssertionError on the second.

Call hasFragment("part") followed by hasNoFragment() on the returned receiver.

The JDK URI reports fragment "part"; successful fluent assertions continue with the same object.

Falsifier — The positive check throws, the fluent chain loses its receiver or the absence check passes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/receipts/d0a9b5e450143c988500d708b7e7aa46538491017a64f63716f98bbe06d92ca3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absence,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)
- **fix** · finite original JVM · matched. {"return": "absence,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)

### Variation · q2

Both throw on hasNoFragment() first. The positive assertion is never reached.

Reverse only the order of those two assertions on a fresh equivalent receiver.

Sequential assertion chains stop on their first failure.

Falsifier — The second call executes, the first succeeds or either revision throws a different exception type.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/receipts/07ad8079c945cde4bc53cf487050546574b2b947d9a571c5e41c8ae940984fbf.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absence,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)
- **fix** · finite original JVM · matched. {"return": "absence,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)

### Control · q3

Both return the same assertion object.

Use the same URI without the #part suffix and call hasNoFragment().

URI.getFragment() is null for an omitted fragment.

Falsifier — The assertion fails or returns a different receiver.

Independent control — Independent expected readback: URI.getFragment() is null for an omitted fragment.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/receipts/d9e946c17a0b3037c8d73a80f526637422fe2c4f3c4b53134d0774365a82f899.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "same=true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)
- **fix** · finite original JVM · matched. {"return": "same=true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)

### Challenge · q4

Both accept "part" and reject "%70art" with AssertionError.

Hold the decoded fragment fixed and encode its p as %70. Call hasFragment("part") and hasFragment("%70art") independently.

URI.getFragment() decodes escaped octets, while getRawFragment() exposes the spelling.

Falsifier — The raw spelling is accepted, or only one pin accepts the decoded spelling.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/receipts/3afa673eafacfffb05e62531f953af1e2ca55abfa414838d3de5e5f1a861ff87.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "decoded=true,raw rejected"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)
- **fix** · finite original JVM · matched. {"return": "decoded=true,raw rejected"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)

### Remaining defect · q5

Parent exposes a protected field of type org.assertj.core.internal.Uris. Predict NoSuchFieldException on the merge. Subclasses referring to that inherited member lose that access.

Read AbstractUriAssert.class.getDeclaredField("uris") and inspect its modifiers and declared type when it exists.

The move removes the field and its internal support class. The parent marked the field VisibleForTesting. This is a subclass compatibility risk outside the supported fluent-method claim.

Falsifier — The protected member still resolves on the merge with the same declaring class, name and descriptor.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/receipts/ea90aff88ba30e9d685308b0d3a6800aa6b9ac5b832ecfaa9b3942b5be32ed1b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,org.assertj.core.internal.Uris"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/observations.json)

### Formal obligation · general

Moving URI assertions to the shared base class should preserve fragment matching, assertion failures and the returned chaining receiver.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR relocates URI checks and their tests. UriAssert_hasFragment_Test and UriAssert_hasNoFragment_Test illustrate the public contract. Calling an internal helper would miss a broken fluent bridge. Percent encoding and call order are independent extensions.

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
The first useful job result arrived 21.4 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-assertj-4423-a1a64b22/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
