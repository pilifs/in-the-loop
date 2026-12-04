# Proof Workflow review

Compare decoded JSON Pointer prefixes in their direction of travel

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `a599dc31b38f`.** The original JVM observation was `{"return": "[a/b, 0]|[a/b]|true|absent"}`.

**Landed revision `a983197a26f9`.** The original JVM observation was `{"return": "[a/b, 0]|[a/b]|true|true"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/a599dc31b38fb1d7764661df2b36459244e96c64...a983197a26f9279f64bbafcc6d26799ff5a008b3) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1636) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent lacks the member (NoSuchMethodException at lookup). The common traversal returns true. Landed member returns true.

Long pointer startsWith short pointer

The decoded segments are ["a/b","0"] and ["a/b"].

Falsifier — The new member rejects this prefix or exposes a different segment sequence.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/receipts/92893f0e4ff9ed3809f616e7ca4d240f7723762eea291d6a0402e8135a47255b.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[a/b, 0]|[a/b]|true|absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)
- **fix** · finite original JVM · matched. {"return": "[a/b, 0]|[a/b]|true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)

### Variation · q2

Lookup is still absent on the parent and traversal returns false. Landed returns false.

Reverse only the receiver and argument pointers.

A one-segment pointer cannot start with a two-segment pointer.

Falsifier — True for the reversal on the landed API.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/receipts/275ec59969c50d520ecb0d31051197ea4aa9ea6d188d184a8d4d4b9b399010bd.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[a/b]|[a/b, 0]|false|absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)
- **fix** · finite original JVM · matched. {"return": "[a/b]|[a/b, 0]|false|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)

### Control · q3

Getters return abc and ab. The common prefix oracle rejects the pair. The landed member also returns false.

On both revisions compile /abc and /ab and read the first matching property of each.

Prefixes match entire segments.

Falsifier — Either decoded value is damaged or the new API accepts a partial segment.

Independent control — Independent expected readback: Prefixes match entire segments.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/receipts/0a722871025df6de5056d89735ed22747987e344c1028c1ccdbfa72262c2a1a9.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[abc]|[ab]|false|absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)
- **fix** · finite original JVM · matched. {"return": "[abc]|[ab]|false|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)

### Challenge · q4

Both strings decode to ~x and equals is false on both. The landed member returns true in both directions.

On the landed pin compare /~0x and /~x in both directions. On both pins first read their property strings and their equals result.

The documented permissive treatment of an unrecognized escape lets different spellings denote the same property.

Falsifier — Representation equality and logical-prefix comparison become indistinguishable.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/receipts/5172e3c1120c1b0d16be24258aaa65c7195c241403484d300de42b5e37ce1ece.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[~x]|[~x]|true|absent|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)
- **fix** · finite original JVM · matched. {"return": "[~x]|[~x]|true|true,true|false"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/observations.json)

### Formal obligation · general

Compare decoded JSON Pointer prefixes in their direction of travel

All supported public inputs, configurations and operation histories at this entry.

The landed JsonPointerStartsWithTest and API documentation distinguish segment identity from raw string identity. Looking only for the new signature cannot establish either order sensitivity or logical comparison.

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
The first useful job result arrived 33.9 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-core-1636-44a99900/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
