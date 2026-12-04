# Proof Workflow review

Preserve the candidate window when masking live documents in bulk

**Primary intent — the property holds on the parent and on the merge.**

**Parent `8e3801b7655a`.** The original JVM observation was `{"return": "[0, 2, 3]|[0, 3]"}`.

**Landed revision `25c489a9babe`.** The original JVM observation was `{"return": "[0, 2, 3]|[0, 3]"}`.

[Landed comparison](https://github.com/apache/lucene/compare/8e3801b7655a01b4b47653e0e9c264a0f67cfeca...25c489a9babe1e08b76dd2a10b6d3609b0d34f39) · [Submitted PR](https://github.com/apache/lucene/pull/16593) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both give [0,2,3] then [0,3].

A then B, window based at 64

Each surviving local index i requires both a candidate bit and a live bit at 64+i. A clears local 1 and B clears local 2.

Falsifier — A cleared local bit survives or a previously cleared one reappears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/receipts/833bebdd6d76e042cc5f73007bfead3f81d3d6b371589fa73cfb6eb537960359.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 2, 3]|[0, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 2, 3]|[0, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)

### Variation · q2

Both give [0,1,3] then [0,3].

Reverse only the sequence of masks to B then A

The intermediate state records which deletion applied first. Intersections commute in the final state.

Falsifier — A reversed intermediate sequence or a different final membership.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/receipts/9978d00122d4c0e9f310156d5f601766147b1a09b8c5f0bc47888567862c6372.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 1, 3]|[0, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 1, 3]|[0, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)

### Control · q3

Both retain [0,1,2,3].

Use a mask with no deletions on the original four candidates

Applying a true mask is the identity even in the last window.

Falsifier — A trailing document is dropped or an index outside the window appears.

Independent control — Independent expected readback: Applying a true mask is the identity even in the last window.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/receipts/5dee05e0316f0333abde39aa2060b50db689e838da7ae8f255976b2201f17cf7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 1, 2, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 1, 2, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)

### Challenge · q4

Both give the two intent sequences. For each of 64..67 check get(doc) against the known deletion before applying either mask.

Replace the backing representation for A and B with SparseLiveDocs.builder(deletedBits,68).build(), each with only its respective deleted bit; retain A then B

The sparse representation stores deleted bits and the dense representation stores live bits, so a mistaken complement changes individual readback.

Falsifier — Sparse get or the resulting ordered window differs from the explicit oracle.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/receipts/56ab8a26ff2bd4c9c465e1e0395db5614536edce304d34934effff375befdf1d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[true, false, true, true]|[true, true, false, true]|[0, 2, 3]|[0, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[true, false, true, true]|[true, true, false, true]|[0, 2, 3]|[0, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/observations.json)

### Formal obligation · general

Preserve the candidate window when masking live documents in bulk

All supported public inputs, configurations and operation histories at this entry.

The PR changes dense intersection and sparse subtraction from per-candidate to bulk operations. The live-doc tests and benchmark cover implementation paths. These calls can refute a semantic regression, but supply no timing evidence.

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
The first useful job result arrived 44.2 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16593-f804511d](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16593-f804511d` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16593-f804511d.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16593-f804511d/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
