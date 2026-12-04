# Proof Workflow review

Building a predicate switch should preserve the caller’s map, including its null-key fallback and the priority of its ordinary entries.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent iterates both ordered keys and returns "first". Predict the merge returns "second" because copying into LinkedHashMap coalesces these keys. The parent `970c4da2ad02` returned `first`. The merge `95283b08ea1e` returned `second`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json) · candidate [`RC-754380be4d`](../../../../../review-candidates.md#rc-754380be4d)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `970c4da2ad02`.** The original JVM returned `{"return": "A,D,AB,false"}`.

**Landed revision `95283b08ea1e`.** The original JVM returned `{"return": "A,D,ABD,true"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/970c4da2ad02562d82a6047088e1828e13413ca0...95283b08ea1ec83b09b4bb8ae0c8004da5476b8d) · [Submitted PR](https://github.com/apache/commons-collections/pull/696) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both produce ["A","D"]. The parent leaves keys [A,B]. The merge leaves [A,B,null] with the identical default transformer.

Insert entries in order A, B, null.

LinkedHashMap preserves insertion order. A switch dispatches to the first match and treats null as the fallback.

Falsifier — A different selection, missing merged entry or replaced fallback.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/receipts/97c5ce8c3d49fea64b424c789197f9498741da5b24f75e31844084445c3d5a5e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A,D,AB,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)
- **fix** · finite original JVM · matched. {"return": "A,D,ABD,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)

### Variation · q2

Results become ["B","D"] on both. Keys after construction are [B,A] on the parent and [B,A,null] on the merge.

Reverse only the order of the two ordinary entries.

Only first-match priority changed.

Falsifier — B fails to win or the merged map changes order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/receipts/a20ce939cc53c0eaba71c00149f5732a03137d1c8f08238d6772e3a02b7fe57c.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "B,D,BA,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)
- **fix** · finite original JVM · matched. {"return": "B,D,BAD,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)

### Control · q3

Both construct a transformer returning null on "x", leaving the map empty.

Use an empty mutable LinkedHashMap.

There is neither a selected case nor a default.

Falsifier — An exception, an added entry, or a non-null result.

Independent control — Independent expected readback: There is neither a selected case nor a default.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/receipts/b4766f7183c60df9669ad4f8188d53f79516b34afe927af565e57751b25a0b37.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null,null,,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)
- **fix** · finite original JVM · matched. {"return": "null,null,,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)

### Challenge · q4

Parent throws UnsupportedOperationException during construction. Merged construction and both transformations succeed and the underlying keys remain [A,B,null].

Pass Collections.unmodifiableMap over the original ordered map.

Changing writability changes neither mapping nor iteration order.

Falsifier — The merge requires remove support, or accepts the map but loses its default.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/receipts/a3702a2ca4ecf0444c4c6ddccdc2edbacd441fc18acace5b98301157781b485b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "UnsupportedOperationException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)
- **fix** · finite original JVM · matched. {"return": "A,D,ABD,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)

### Remaining defect · q5

Parent iterates both ordered keys and returns "first". Predict the merge returns "second" because copying into LinkedHashMap coalesces these keys.

Use a TreeMap with a null-safe comparator sorting two distinct predicates by ID 1 then 2. Both match "x" and compare equal by Object.equals/hashCode. Entries map to "first" and "second".

TreeMap identifies keys by its comparator and defines that iteration order even when inconsistent with equals. Hash-based copies use equals.

Falsifier — Both original mappings survive switch construction and the merged call returns "first".

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/receipts/1eb8a6cb20b79bb4c49263b7fd353d0c69c6ab989f18d85568aa0f0aed6c7c9a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "first"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)
- **fix** · finite original JVM · matched. {"return": "second"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/observations.json)

### Formal obligation · general

Building a predicate switch should preserve the caller’s map, including its null-key fallback and the priority of its ordinary entries.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The pinned regression checks map size. The landed implementation copies the entries into a LinkedHashMap, then removes the default from the copy. The dispatch, read-only view and comparator-key predictions test effects beyond size.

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
The first useful job result arrived 21.5 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-collections-41af706f](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-41af706f` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-41af706f.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-collections-41af706f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
