# Proof Workflow review

Difference and intersection results should remain usable as persistent ordered sets through subsequent removals and unions.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `d8c77137bf2a`.** The original JVM returned `{"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|IllegalStateException"}`.

**Landed revision `37a9398bec81`.** The original JVM returned `{"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"}`.

[Landed comparison](https://github.com/vavr-io/vavr/compare/d8c77137bf2aea80fe918ef2861584725e84bf5d...37a9398bec81f288ae789b65d974a851d25c3704) · [Submitted PR](https://github.com/vavr-io/vavr/pull/3355) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both initially enumerate [6,10,11,20,23,28,31,42,56]. The PR reports IllegalStateException during removal before the fix. The merge completes with zero elements.

Take A minus B, then remove each value encountered in the difference.

A and B are disjoint. Removing each member once must exhaust the result without damaging the original.

Falsifier — Different traversal, an exception on the merge, or any remaining element.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/receipts/1eec9148c3af9ea89992fd002e4e6a111f5c95f017c1336f91b646b3fd23eb4b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|IllegalStateException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)

### Variation · q2

Expect both revisions to enumerate [19,32] and reach empty. The smaller result avoids the malformed nine-element tree in the reported direction.

Reverse only the difference operands to B minus A, preserving insertion histories, comparator and removal procedure.

The same disjoint-set identity now retains precisely B, whose comparator orders 19 before 32.

Falsifier — Losing a member, returning them out of order, or failing while removing them.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/receipts/7df2f609c9a77bf67adcf1d04559dd8a0101fe4860b947862213a8e1a45948c9.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[19, 32]|true|[19, 32]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[19, 32]|true|[19, 32]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)

### Control · q3

Both enumerate [6,10,11,20,23,28,31,42,56], end empty and leave the original A intact.

Run the same removal history on A directly.

The immutable set’s ordinary insertion/removal operations do not construct a difference.

Falsifier — Any change to A or a failure deleting its values.

Independent control — Independent expected readback: The immutable set’s ordinary insertion/removal operations do not construct a difference.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/receipts/615d5ac2f273b38d1bad9828165465e0538f0aed8a637584733f0c97a312f3a0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[6, 10, 11, 20, 23, 28, 31, 42, 56]|true|[6, 10, 11, 20, 23, 28, 31, 42, 56]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)

### Challenge · q4

The PR reports ClassCastException before. The merge gives [0,6,10,11,20,23,28,31,42,56] and the receiver still has the original nine in order. The PR also reports a parent ClassCastException on intersection with that singleton. The merge should produce an empty set.

From a fresh A.diff(B) call `union(TreeSet.of(c,0))`, then enumerate both the union and its receiver. Independently call intersect(TreeSet.of(c,0)) on another freshly constructed difference.

Zero is absent, so the intersection is empty. The union adds exactly one first member under this comparator; persistent union leaves its operand unchanged.

Falsifier — The merge throws, mutates its receiver or gives a different sequence.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/receipts/6a09aced9139527f0999691826eafbf9e77fd375358b802425b091ef26f8eaa1.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "ClassCastException|[6, 10, 11, 20, 23, 28, 31, 42, 56]|ClassCastException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 6, 10, 11, 20, 23, 28, 31, 42, 56]|[6, 10, 11, 20, 23, 28, 31, 42, 56]|[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/observations.json)

### Formal obligation · general

Difference and intersection results should remain usable as persistent ordered sets through subsequent removals and unions.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR gives the insertion order, removal exception and subsequent union failure. RedBlackTreeTest also checks internal invariants. Iteration of the initial difference alone already yields the right elements on the broken revision.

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
The first useful job result arrived 34.8 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-vavr-3355-2661a22b/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
