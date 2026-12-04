# Proof Workflow review

Deduplicating a priority queue by a supplied equivalence comparator should preserve the receiver’s ordering among the retained representatives.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `5c05d6b53a80`.** The original JVM returned `{"return": "[2, 1]"}`.

**Landed revision `b4a639f20954`.** The original JVM returned `{"return": "[1, 2]"}`.

[Landed comparison](https://github.com/vavr-io/vavr/compare/5c05d6b53a805d3c52c2832c78475b22b00b8cba...b4a639f209547a80834125a67274649392fcdb32) · [Submitted PR](https://github.com/vavr-io/vavr/pull/3358) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent yields `[2,1]`. Merge yields `[1,2]`.

Deduplicate the natural-order queue by parity.

Natural iteration first encounters odd `1` and even `2`. Sorting representatives by parity puts even first, while the original queue gives priority to the smaller integer.

Falsifier — Either the representatives or their dequeue order disagree.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/receipts/0c4a2a35e0993e2b4ee9a16eece4e27940f34e7c5a0c1c01b88714830755de6d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[2, 1]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 2]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)

### Variation · q2

Both yield `[4,3]`.

Reverse only the original queue’s priority comparator. Insert the same four values in the same order and use the same parity comparator.

Descending iteration chooses `4` and `3` as the first representatives. Both even-before-odd and descending priority order these representatives as 4,3.

Falsifier — Either returns a smaller duplicate or a different order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/receipts/8a29a54f35853a435ca84558798a57f22393d0b3346fd1715d6961b70259956e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[4, 3]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[4, 3]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)

### Control · q3

Both `toList()` results are `[1,2,3,4]`.

Use natural order for both queue priority and the deduplication comparator.

All four values belong to different equivalence classes in natural order.

Falsifier — Either loses an element or changes the priority sequence.

Independent control — Independent expected readback: All four values belong to different equivalence classes in natural order.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/receipts/ae306868d2660079f3990c21673ca16fa84972d75b73268a054db7f62f59b854.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[1, 2, 3, 4]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 2, 3, 4]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)

### Challenge · q4

Before, the new queue drains `[2,1]`. After, it drains `[1,2]`. The original singleton still drains `[1]`.

Use a natural queue holding just `1`, apply `distinctBy(Comparator.reverseOrder())`, then `enqueue(2)` on the resulting queue.

The singleton has no ordering ambiguity until a later insertion. The queue is persistent and its original priority governs future elements.

Falsifier — Either later order disagrees or enqueue mutates the original.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/receipts/d11998a9f5843d17f9ce988d5b67030396af672733c0219e473e580c53eaa3bb.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[2, 1]|[1]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 2]|[1]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/observations.json)

### Formal obligation · general

Deduplicating a priority queue by a supplied equivalence comparator should preserve the receiver’s ordering among the retained representatives.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`PriorityQueueTest` checks the natural-order parity example and a singleton followed by insertion. The PR reports both regressions failing before the change. Looking only at cardinality or set membership cannot reveal comparator replacement.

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
The first useful job result arrived 47.2 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-vavr-3358-176e532a](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-vavr-3358-176e532a` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-vavr-3358-176e532a/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
