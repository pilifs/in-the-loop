# Proof Workflow review

Recursive assertions should visit elements of ordinary Iterable implementations with the same policy controls as other containers.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent resolves the type and both public methods. Merge loses the old names, starting with `ClassNotFoundException` for the old enum. Existing code naming them requires migration. The parent `74383c3c521f` returned `both methods`. The merge `c7c7e93047ce` returned `ClassNotFoundException`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json) · candidate [`RC-d65b6c8189`](../../../../../review-candidates.md#rc-d65b6c8189)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `74383c3c521f`.** The original JVM returned `{"return": "passed,[]"}`.

**Landed revision `c7c7e93047ce`.** The original JVM returned `{"return": "items.[1],[good, bad]"}`.

[Landed comparison](https://github.com/assertj/assertj/compare/74383c3c521fca354d3f2913d9e47b6b717f7a94...c7c7e93047ce934f3daf575f53a4ecb47d02946d) · [Submitted PR](https://github.com/assertj/assertj/pull/4280) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent passes without visiting either string. Merge visits `[good,bad]` and raises `AssertionError` identifying `items.[1]` (the second element).

Traverse `good`, then `bad`.

The iterator exposes two elements, and the second alone violates the predicate. An indexed diagnostic must refer to that element.

Falsifier — The merge passes, visits a different sequence, or locates the failure at the first index.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/receipts/ad9ccecd357ef3a09198d15666b9ad21420034ab72d70f7352aaf41319f7c392.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "passed,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)
- **fix** · finite original JVM · matched. {"return": "items.[1],[good, bad]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)

### Variation · q2

Parent still passes without those visits. Merge visits `[bad,good]` and reports the first index (`[0]`).

Reverse only the iterator encounter order to `bad`, then `good`.

The predicate is unchanged. Reversal changes the location but preserves which value fails.

Falsifier — The original index is retained or the second callback never occurs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/receipts/463f067de26bd963557cb26c6bc1bff02e6ae632c55866e2d6cabcd5903ac5b3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "passed,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)
- **fix** · finite original JVM · matched. {"return": "items.[0],[bad, good]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)

### Control · q3

Both visit the strings in that order and fail at index 1.

Use an otherwise identical holder with a List<String> field containing List.of("good","bad").

A `List` is a `Collection` on both revisions and defines iteration by position.

Falsifier — The values, reported index or failure differ between revisions.

Independent control — Independent expected readback: A `List` is a `Collection` on both revisions and defines iteration by position.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/receipts/0e489a49191c7320dcc94eaa7fb9d85f349b895fe647ce405cc9e8f396636c12.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "items.[1],[good, bad]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)
- **fix** · finite original JVM · matched. {"return": "items.[1],[good, bad]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)

### Challenge · q4

Parent fails at `items`. Merge passes with the default elements-only policy.

Keep the non-Collection iterator and reject the container by identity instead of rejecting either element.

The policy’s documented distinction between testing a container and testing its elements is observable even when every element passes.

Falsifier — The merge tests the container or the parent silently skips it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/receipts/67044e10350c0f2837676bf1f6cde4a8a0631c57d0598662d250d40dfff7d4f5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "items,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)
- **fix** · finite original JVM · matched. {"return": "passed,[good, bad]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)

### Remaining defect · q5

Parent resolves the type and both public methods. Merge loses the old names, starting with `ClassNotFoundException` for the old enum. Existing code naming them requires migration.

Use public reflection to load `RecursiveAssertionConfiguration$CollectionAssertionPolicy` in the recursive assertion package and look up `withCollectionAssertionPolicy` on `RecursiveAssertionAssert` and `RecursiveAssertionConfiguration.Builder` with that enum parameter.

Both the nested type and the methods are public on the parent. The merge renames them without forwarding aliases.

Falsifier — The old enum and signatures can all still be resolved from the merged core artifact.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/receipts/da7686aadd9979ef5c9bb36e10d73e6b4568456e902b1fda630050868b884b87.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "both methods"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)
- **fix** · finite original JVM · matched. {"return": "ClassNotFoundException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/observations.json)

### Formal obligation · general

Recursive assertions should visit elements of ordinary Iterable implementations with the same policy controls as other containers.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR describes an unchanged public signature, but the landed diff renames the policy enum and its configuration methods. `RecursiveAssertionDriver_IterablePolicyTest` records failure locations internally. Checking the public assertion, encounter order and original API names tests distinct consequences.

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
The first useful job result arrived 41.2 minutes after submission.

Earlier stop in `20261201-074000-java-pr-fast-follow-assertj-4280-7af27b94`. compile the public caller and read its registered observations on both original JVMs: registered parent q5: org.assertj.core.api.Assertions did not load from assertj-core-4.0.0-SNAPSHOT.jar. 

[First failed operation](runs/20261201-074000-java-pr-fast-follow-assertj-4280-7af27b94/first-stop.json)

[`20261201-074000-java-pr-fast-follow-assertj-4280-7af27b94` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-assertj-4280-7af27b94.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-assertj-4280-98cf839b/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
