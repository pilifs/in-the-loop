# Proof Workflow review

A reverse search in a floating-point array should locate the last eligible NaN within the requested start bound.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `034fea0a8d8b`.** The original JVM returned `{"return": "-1,false"}`.

**Landed revision `3e50a7f9cf10`.** The original JVM returned `{"return": "2,true"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/034fea0a8d8b87cd3bacdf52334186d3ec74aa97...3e50a7f9cf103357d781483d41ec9c9386e69e9d) · [Submitted PR](https://github.com/apache/commons-lang/pull/1718) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns −1; merge returns 2 and the element there is NaN.

Use [NaN,4,NaN,9].

Eligible indices are 0 through 3. The largest NaN index is 2. Primitive == never matches NaN.

Falsifier — A missing or earlier match on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/receipts/608539fdc12bc218389aeb31983b626941dacb418e37777092a7deb5b5285abd.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)
- **fix** · finite original JVM · matched. {"return": "2,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)

### Variation · q2

Parent returns −1; merge returns 3.

Reverse only array order to [9,NaN,4,NaN].

The same two values are NaNs at indices 1 and 3 after reversal; backward search encounters 3 first.

Falsifier — The returned merged index is 1, −1 or outside the array.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/receipts/31c098a395732cc779b3f9948d4dd615821822051951a44d1119bf3669b0b7cf.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)
- **fix** · finite original JVM · matched. {"return": "3,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)

### Control · q3

Both return 1.

Search for finite 4 on the original array from index 3.

There is one exact ordinary match in range.

Falsifier — Either revision changes the finite match.

Independent control — Independent expected readback: There is one exact ordinary match in range.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/receipts/6e368429d6e560cc92c7296d247f64d1d0805b09287962312a75448c0bf71caf.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,false"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)

### Challenge · q4

Parent returns (−1,−1); merge returns (0,0).

Search the original array for NaN from index 1 through the double overload with tolerance 0.0, then replay its values as floats with the same integral start index.

On both representations only index 0 is a NaN in [0,1]. Zero tolerance leaves exact finite matches unchanged and the NaN path identifies NaNs explicitly.

Falsifier — The merge searches past the start index or disagrees across the float and tolerant double APIs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/receipts/12fcaeba9f8ab2f0cb9d62081ecab2705aa2c5d4a300723b374433c1d16b9828.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1,-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/observations.json)

### Formal obligation · general

A reverse search in a floating-point array should locate the last eligible NaN within the requested start bound.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports disagreement with indexOf. ArrayUtilsTest pins bounded reverse search and both infinities. Testing a single occurrence would miss forward traversal; using `0.0` instead of an int as the third argument selects a different overload.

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
The first useful job result arrived 17.3 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1718-5b1a1eb5/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
