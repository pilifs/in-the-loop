# Proof Workflow review

Retaining against a bag containing more copies should preserve every copy already in the receiver and report that it did not change.

**Parent.** The original JVM returned `{"return": "true,0,0,5"}`.

**Submitted revision.** The original JVM returned `{"return": "false,2,2,5"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/e776a1cc9ac10a968c34fac26417fe95435c3ed0...eca074f6e218df3a1da6da24e302f6d50914870b) · [Submitted PR](https://github.com/apache/commons-collections/pull/692) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent reports true and leaves A empty. Landed reports false and leaves both copies in A. B keeps five on both.

Apply A.retainAll(B).

Multiset intersection keeps min(2,5) = 2. No entry needs removal in A.

Falsifier — A count of zero, or a true change flag with the original merged multiplicity.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/receipts/d42fda2d9bdbeb315f75441620e0704d3732b82b614c9f901af00aea38d6bdd7.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,0,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,2,2,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)

### Variation · q2

Both report true, leaving B with two and A with two.

Reverse only the direction, calling B.retainAll(A) with the same initial bags.

min(5,2) is still two, but this receiver must lose three copies.

Falsifier — A false change flag, or either count differs from two.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/receipts/d5c6c82457e7dc1cb6bf7b9c4b6e9d3b45e85b40661ce2dc8639013d31aefbdc.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,2,2,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,2,2,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)

### Control · q3

Both report true and leave an empty receiver.

Start A with two copies and retain against an empty bag.

The intersection with zero copies has zero copies.

Falsifier — Either keeps a copy or reports false.

Independent control — Independent expected readback: The intersection with zero copies has zero copies.

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/receipts/e173b732eae2921c1b85eb8ec9ad2942b88fd28dab07dd2606eaf8869bd329b7.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,0,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)

### Challenge · q4

Parent reports true with count and size zero. Landed reports false with count and size two. The list still contains five entries.

Use an ordinary List containing five "p" values as the retainAll argument. Read A’s count and size after the call and the original list length.

The Collection overload constructs its counted argument. Supplying equal multiplicities through another public collection must agree with the bag case.

Falsifier — A result depends on the concrete type of the argument, or the argument is modified.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/receipts/4bac4ce8bfbaa1c779049ef70b56ac0fe1286e9135feb9ec4d2904bf4d15d091.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,0,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,2,2,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/observations.json)

### Formal obligation · general

Retaining against a bag containing more copies should preserve every copy already in the receiver and report that it did not change.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The pinned AbstractBagTest checks counts for two different entries with larger multiplicity in the argument. A contains-only check misses a loss of one copy or a wrong change flag.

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
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-collections-54329b19` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/receipts/d42fda2d9bdbeb315f75441620e0704d3732b82b614c9f901af00aea38d6bdd7.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-54329b19` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-54329b19.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
