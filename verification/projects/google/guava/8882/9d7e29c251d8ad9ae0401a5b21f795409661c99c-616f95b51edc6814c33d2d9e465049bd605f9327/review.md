# Proof Workflow review

Report the first duplicate in a fresh Android map builder

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent iterates and returns [a=1,b=2]. Landed is predicted to return an empty map without obtaining the iterator. The parent `9d7e29c251d8` returned `[a=1, b=2]|iterated=true`. The merge `616f95b51edc` returned `[]|iterated=false`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json) · candidate [`RC-a570a45d55`](../../../../../review-candidates.md#rc-a570a45d55)

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q6` · Both are predicted to identify the last collision (b=4 and b=3) in the later exception, even on landed. Both revisions returned `IllegalArgumentException|[b=4, b=3]`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json) · candidate [`RC-61aad75aab`](../../../../../review-candidates.md#rc-61aad75aab)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `9d7e29c251d8`.** The original JVM observation was `{"return": "IllegalArgumentException|[b=4, b=3]"}`.

**Landed revision `616f95b51edc`.** The original JVM observation was `{"return": "IllegalArgumentException|[a=2, a=1]"}`.

[Landed comparison](https://github.com/google/guava/compare/9d7e29c251d8ad9ae0401a5b21f795409661c99c...616f95b51edc6814c33d2d9e465049bd605f9327) · [Submitted PR](https://github.com/google/guava/pull/8882) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both throw IllegalArgumentException. Parent identifies b=4 and b=3. Landed identifies a=2 and a=1.

Insert [a=1, a=2, b=3, b=4]

The first duplicate in encounter order is a, the last is b. The public duplicate-key exception includes both competing mappings.

Falsifier — Success, a different exception type, or identification of the opposite pair.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/c199c20fd94eb71f70b03b3181dc93b13f4cb75cf4675dc8000f5db184e370fc.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalArgumentException|[b=4, b=3]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException|[a=2, a=1]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

### Variation · q2

Parent identifies a=1 and a=2. Landed identifies b=3 and b=4. Both throw the same exception type as in the intent.

Reverse only the input list to [b=4, b=3, a=2, a=1]

The first and last collision swap while the keys and values stay fixed.

Falsifier — The diagnostic still identifies the same key as in the intent on either revision.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/fe04a63e71b2f02a75130d5121f4f5a989eae6ffb766c576a58a4254aa9259e0.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalArgumentException|[a=1, a=2]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException|[b=3, b=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

### Control · q3

Both return entries [b=3, a=1] in that order. Looking up a yields 1.

Build [b=3, a=1] with unique keys

The public builder preserves first-insertion order without a value comparator.

Falsifier — An exception, missing mapping, or reversed iteration.

Independent control — Independent expected readback: The public builder preserves first-insertion order without a value comparator.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/235b5a9ee4dea14a1dc82a350ffdc6d2a509385d0d74e36b94ecc338daec3502.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[b=3, a=1]|1"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- **fix** · finite original JVM · matched. {"return": "[b=3, a=1]|1"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

### Challenge · q4

Both return [a=2, b=4] in that order, and lookups [4,2].

Instead of a throwing build on the intent entries, use a fresh builder and call buildKeepingLast. Read entries, then look up b and a.

First occurrence determines key position and last occurrence determines value. Point lookups also exercise the compacted table.

Falsifier — Right values in the wrong iteration order, or disagreement between iteration and lookup.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/35de6d48dc2c397d79dd7b620e7403f83698ddcf4241b31bd35f4713355eb3be.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[a=2, b=4]|4,2"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- **fix** · finite original JVM · matched. {"return": "[a=2, b=4]|4,2"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

### Remaining defect · q5

Parent iterates and returns [a=1,b=2]. Landed is predicted to return an empty map without obtaining the iterator.

Copy an AbstractCollection of entries whose iterator yields [a=1,b=2] but whose reported size is 0, using the public Iterable overload

The new test exercises an underreported size of 2. The zero-size fast path returns before iteration. This is a limit of that robustness claim for inconsistent size reports, outside ordinary Collection size semantics.

Falsifier — Landed reads the two entries, or parent also returns empty.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/d74b7ab7d59d0724129d3e26ce3207d932de0cc340a876061822dc1bc9e94d83.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[a=1, b=2]|iterated=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|iterated=false"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

### Remaining defect · q6

Both are predicted to identify the last collision (b=4 and b=3) in the later exception, even on landed.

On a fresh builder holding the intent entries, first buildKeepingLast, then buildOrThrow on the same builder

The nonthrowing build caches the last duplicate. The throwing build consults the cached diagnostic first. The key chosen for a diagnostic is observable but unspecified by the public exception contract.

Falsifier — The second build on landed identifies the first collision a or succeeds.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/3f50fe7befdcb36c22eaa3e3bddc0a53a5882ead2235e4152ca2b11fd5c1852a.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalArgumentException|[b=4, b=3]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException|[b=4, b=3]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

### Formal obligation · general

Report the first duplicate in a fresh Android map builder

All supported public inputs, configurations and operation histories at this entry.

The landed regression checks ordered keep-last entries, table size tiers, and a throwing build followed by a nonthrowing build. The two reverse histories above distinguish which duplicate was detected. Merely observing an exception cannot do that. No allocation or timing result was measured.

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
The first useful job result arrived 23.0 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8882-6c823b05](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8882-6c823b05` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
