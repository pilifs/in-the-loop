# Proof Workflow review

Retaining against a bag containing more copies should preserve every copy already in the receiver and report that it did not change.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e776a1cc9ac1`.** The original JVM returned `{"return": "true,0,0,5"}`.

**Landed revision `eca074f6e218`.** The original JVM returned `{"return": "false,2,2,5"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/e776a1cc9ac10a968c34fac26417fe95435c3ed0...eca074f6e218df3a1da6da24e302f6d50914870b) · [Submitted PR](https://github.com/apache/commons-collections/pull/692) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent reports true and leaves A empty. Landed reports false and leaves both copies in A. B keeps five on both.

Apply A.retainAll(B).

Multiset intersection keeps min(2,5) = 2. No entry needs removal in A.

Falsifier — A count of zero, or a true change flag with the original merged multiplicity.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/receipts/af99736748072a95b77737406d380d29e945a94c5440f484a68227846430370a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,0,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,2,2,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)

### Variation · q2

Both report true, leaving B with two and A with two.

Reverse only the direction, calling B.retainAll(A) with the same initial bags.

min(5,2) is still two, but this receiver must lose three copies.

Falsifier — A false change flag, or either count differs from two.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/receipts/510f238bd0ecb58bd8f19bc5eb50d84c9493e7df4f0a98bea28fdc9b52a91346.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,2,2,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,2,2,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)

### Control · q3

Both report true and leave an empty receiver.

Start A with two copies and retain against an empty bag.

The intersection with zero copies has zero copies.

Falsifier — Either keeps a copy or reports false.

Independent control — Independent expected readback: The intersection with zero copies has zero copies.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/receipts/b5b5d53d8e1efad75f178e84c902b5ccb7380aa34dd50b85a0dacab67d8024f6.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,0,0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)

### Challenge · q4

Parent reports true with count and size zero. Landed reports false with count and size two. The list still contains five entries.

Use an ordinary List containing five "p" values as the retainAll argument. Read A’s count and size after the call and the original list length.

The Collection overload constructs its counted argument. Supplying equal multiplicities through another public collection must agree with the bag case.

Falsifier — A result depends on the concrete type of the argument, or the argument is modified.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/receipts/ff9aa239b8b1e72f6a21dfa7f9b0d11acd8145b5537e3d36dac4849100f01ea8.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,0,0,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)
- **fix** · finite original JVM · matched. {"return": "false,2,2,5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/observations.json)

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

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-collections-54329b19` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-collections-54329b19/change-plan/receipts/d42fda2d9bdbeb315f75441620e0704d3732b82b614c9f901af00aea38d6bdd7.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-54329b19` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-54329b19.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-collections-cef1b07c/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
