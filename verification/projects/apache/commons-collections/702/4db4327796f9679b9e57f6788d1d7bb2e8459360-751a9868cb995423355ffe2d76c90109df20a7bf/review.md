# Proof Workflow review

An ordered properties object should keep its key enumeration consistent with its mappings when a computation removes a key.

## What this review found

**Left in place by the pull request — 4.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict both revisions return null and size one yet enumerate [a,b], leaving the same stale key through a different Map operation. Both revisions returned `null,null,1,[a, b]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json) · candidate [`RC-35a410f2eb`](../../../../../review-candidates.md#rc-35a410f2eb)
- `q6` · Predict both revisions report removal from the key set and enumerate [b], but get("a") still returns its original value and size stays two. Both revisions returned `true,A,2,[b]`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json) · candidate [`RC-6e47ddf73f`](../../../../../review-candidates.md#rc-6e47ddf73f)
- `q7` · Predict both return a fresh view that still contains a followed by b, with get("a") still present. Both revisions returned `A,[a=A, b=B]`. [Claim](#remaining-defect--q7) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json) · candidate [`RC-22a93466ee`](../../../../../review-candidates.md#rc-22a93466ee)
- `q8` · On both, predict NullPointerException, no mapping for c, yet enumeration [a,b,c]. Both revisions returned `NullPointerException,null,[a, b, c]`. [Claim](#remaining-defect--q8) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json) · candidate [`RC-56af25c8ca`](../../../../../review-candidates.md#rc-56af25c8ca)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `4db4327796f9`.** The original JVM returned `{"return": "null,null,1,[a, b],[a, b]"}`.

**Landed revision `751a9868cb99`.** The original JVM returned `{"return": "null,null,1,[b],[b, a]"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/4db4327796f9679b9e57f6788d1d7bb2e8459360...751a9868cb995423355ffe2d76c90109df20a7bf) · [Submitted PR](https://github.com/apache/commons-collections/pull/702) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both remove the mapping and return null. Before, predict enumeration [a,b] immediately after removal and [a,b] after reinsertion. After, expect [b], then [b,a].

Start with [a,b]. Remove a by null computation, then put("a","new").

A removed and reinserted key is a new insertion after all surviving entries.

Falsifier — The landed enumeration ever contains a missing mapping or places the new a first.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/a2c78937451af7ef73bf38bb759501cfa5ae6ccc0f42087df507618cd427df7d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null,null,1,[a, b],[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "null,null,1,[b],[b, a]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Variation · q2

Before, predict stale [b,a] after removal and [b,a] after reinsertion. After, [b] then [b,a].

Reverse only the original insertion order to [b,a].

Even when final ordering coincides, intermediate enumeration must match live mappings.

Falsifier — The landed intermediate enumeration contains a or a survivor disappears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/4cdb84793e4a11035fc0cbc06a7c3ac33aeea50fdd84b3e5eb676b5857da1019.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null,null,1,[b, a],[b, a]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "null,null,1,[b],[b, a]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Control · q3

Both return the replacement and retain [a,b], with a mapped to the returned value.

Start with [a,b] and compute a non-null replacement on a.

Replacing a present value does not create a new key position.

Falsifier — A key moves, disappears or retains its old value.

Independent control — Independent expected readback: Replacing a present value does not create a new key position.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/5aa987c1000c58df840816ef2cd5fa03343563fafdbbc6a1188fbc8dadfdbea0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "new,new,[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "new,new,[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Challenge · q4

Both remove the backing mapping. Before, the PR reports NullPointerException in toString() and predicts [a,b] from keys(). After, expect a printable single mapping b and [b].

Start with [a,b], remove a using merge("a","x",(old,x) -> null) and call toString() and list(keys()).

A map with a single live non-null property must be printable without consulting a removed key.

Falsifier — The merged string mentions a or throws, or enumeration differs from [b].

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/f7345442d997817db5cef652999fa53c072dfd3510769a50dbc93790a57701ea.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null,null,1,[a, b],NullPointerException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "null,null,1,[b],{b=B}"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Remaining defect · q5

Predict both revisions return null and size one yet enumerate [a,b], leaving the same stale key through a different Map operation.

From [a,b], instead remove a with computeIfPresent("a",(k,v) -> null). Read get, size and enumeration immediately.

The inherited computeIfPresent removes a mapping; the ordered enumeration should contain [b].

Falsifier — Enumeration is [b] on the merge and agrees with the live mapping throughout.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/76e2c29b89dbf61b3cac2b32950319242bdbd9b5e0374cb61d9e6fbd3664e47b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "null,null,1,[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "null,null,1,[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Remaining defect · q6

Predict both revisions report removal from the key set and enumerate [b], but get("a") still returns its original value and size stays two.

Start from [a,b] and call keySet().remove("a"). Read get("a"), size() and enumeration.

A backed Map key view must remove the corresponding mapping. This class returns its orderedKeys set directly.

Falsifier — The landed map actually loses a and every view agrees with size one.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/cbdb659a2eaaaa0b1928ef5abc1412e0f5b9d8e79edd9f8524fd67898ded8251.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,A,2,[b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,A,2,[b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Remaining defect · q7

Predict both return a fresh view that still contains a followed by b, with get("a") still present.

From [a,b], take entrySet(), remove its entry for a via the iterator, then obtain a fresh entrySet().

Map.entrySet() is backed by the map; this implementation materializes a separate LinkedHashSet of entries.

Falsifier — The landed iterator removal deletes the live mapping and the fresh view shows [b].

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/282e7ca0b2a79787875a5d8b431f01eef0746ea9babca4850eb42222b676f98e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A,[a=A, b=B]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "A,[a=A, b=B]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Remaining defect · q8

On both, predict NullPointerException, no mapping for c, yet enumeration [a,b,c].

From [a,b], call putAll with a LinkedHashMap whose only entry is c mapped to null. Catch the null-value rejection and read keys() and get("c").

No Properties mapping can hold null. A failed single-entry insertion must not expose a key whose mapping never existed.

Falsifier — On the merge c is absent from both enumeration and backing map after the exception.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/receipts/c7f54772c1bb0e47b795d1a37b5753b8864ba2fa7c577030c3d9d1575ba66471.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException,null,[a, b, c]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)
- **fix** · finite original JVM · matched. {"return": "NullPointerException,null,[a, b, c]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/observations.json)

### Formal obligation · general

An ordered properties object should keep its key enumeration consistent with its mappings when a computation removes a key.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports the compute/merge inconsistency and names toString as a consumer. OrderedPropertiesTest exercises their null results. An assertion on size() alone cannot detect a stale ordered key. The neighboring computeIfPresent prediction requires separate observation.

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

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-collections-592ba80c](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-592ba80c` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-collections-592ba80c/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
