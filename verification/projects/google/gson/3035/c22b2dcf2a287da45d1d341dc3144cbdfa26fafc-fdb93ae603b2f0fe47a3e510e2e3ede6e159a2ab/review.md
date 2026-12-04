# Proof Workflow review

Tree serialization should accept finite BigDecimal and BigInteger values even when converting them to double would overflow.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict both revisions accept the finite numeric literal on the text path and reject it on the tree path. Both revisions returned `rejected,true`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json) · candidate [`RC-c92d0807fa`](../../../../../review-candidates.md#rc-c92d0807fa)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `c22b2dcf2a28`.** The original JVM returned `{"return": "rejected"}`.

**Landed revision `fdb93ae603b2`.** The original JVM returned `{"return": "true,true,1E+400"}`.

[Landed comparison](https://github.com/google/gson/compare/c22b2dcf2a287da45d1d341dc3144cbdfa26fafc...fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab) · [Submitted PR](https://github.com/google/gson/pull/3035) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws IllegalArgumentException during the write. Landed returns a numeric primitive exactly equal in value to 10⁴⁰⁰, with text `1E+400`.

Pass `new BigDecimal("1E400")` to the adapter.

The decimal is finite by construction. Only its double conversion is infinite.

Falsifier — Rejection on the merge, a quoted string, or any loss of magnitude.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/receipts/4d795f185ca25a17e07a3fe5ed75feeac9d773d9ccc0c5187df2528999bc006e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "rejected"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,true,1E+400"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)

### Variation · q2

Both return a number with text `1E+308` and the exact decimal magnitude.

Change only the exponent from 400 to 308.

10³⁰⁸ fits within the finite double range.

Falsifier — Either pin rejects or returns a rounded decimal.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/receipts/5a44ae2f0af5af9c490005ad83ef84553cf3cab38bcee32cb830c99bdd4cf163.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true,true,1E+308"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,true,1E+308"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)

### Control · q3

Both throw IllegalArgumentException.

Supply Double.POSITIVE_INFINITY in STRICT mode.

Infinity has no JSON number literal.

Falsifier — Either call returns a tree number.

Independent control — Independent expected readback: Infinity has no JSON number literal.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/receipts/87e5369fff8e93b9565e54f96a362d7216bca60237e96d0c7d762868a6e0c447.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "rejected"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)
- **fix** · finite original JVM · matched. {"return": "rejected"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)

### Challenge · q4

The text path preserves the integer on both. The parent tree rejects it. On the merge both readbacks equal the original integer.

Use BigInteger.TEN.pow(400). Write it through both the tree and text APIs and parse the resulting numbers as BigInteger.

Integer exponentiation supplies the exact reader-independent oracle.

Falsifier — The merged tree returns a string or differs from the integer parsed from the text.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/receipts/01f6a9a185f9d6e2d679640d66ed93b462a86faf4c27952c6fdfb7700ce3fdc4.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "rejected,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)
- **fix** · finite original JVM · matched. {"return": "true,true,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)

### Remaining defect · q5

Predict both revisions accept the finite numeric literal on the text path and reject it on the tree path.

Use a custom Number with mathematical value 10⁴⁰⁰, `toString()` returning `"1e400"`, and doubleValue returning positive infinity. Compare strict text and tree writes.

The streaming writer validates other Number subclasses by their textual grammar. The tree exemption names just two classes.

Falsifier — The tree accepts the custom number or the strict text writer rejects this valid literal.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/receipts/656aa2e31083d307ff1ed590f02f8d569f02a550c6e1637897938620302ee8ec.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "rejected,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)
- **fix** · finite original JVM · matched. {"return": "rejected,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/observations.json)

### Formal obligation · general

Tree serialization should accept finite BigDecimal and BigInteger values even when converting them to double would overflow.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The submitted tests instantiate the internal JsonTreeWriter and cover BigDecimal and BigInteger. The public adapter dispatch and custom Number comparison extend their scope. A rendered string alone cannot distinguish a numeric tree node from a string containing digits.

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

[Change-plan attempt 20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-gson-3035-1e4bae91/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
