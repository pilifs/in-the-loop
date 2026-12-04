# Proof Workflow review

Collection serialization should consider the runtime adapter when the declared element type is a wildcard.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Predict both pins honor the adapter on the concrete declaration. On both the wildcard declaration still produces an object instead of the registered string. Both revisions returned `"custom",true`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json) · candidate [`RC-5c75406928`](../../../../../review-candidates.md#rc-5c75406928)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `115bcc7e1136`.** The original JVM returned `{"return": "[{},{}]"}`.

**Landed revision `698ba9ebfdbf`.** The original JVM returned `{"return": "[\"s\",\"t\"]"}`.

[Landed comparison](https://github.com/google/gson/compare/115bcc7e1136f50eb89c9f7ae579e340fd27d117...698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f) · [Submitted PR](https://github.com/google/gson/pull/3112) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The PR reports two empty JSON objects before. Expect two JSON strings ["s","t"] after.

Serialize the list in the order [String(s), StringBuilder(t)].

Both runtime types have built-in text adapters. A wildcard upper bound does not change the two values or list order.

Falsifier — An object, missing element or incorrect string in either merged slot.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/receipts/bbe43314bd5b2e359fbfdb24a3bfed87aa100dac3012b82263d684b55ec748fb.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[{},{}]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"s\",\"t\"]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)

### Variation · q2

Before, expect two empty objects again. After, expect ["t","s"].

Reverse only the two list elements.

A JSON array preserves encounter order and both elements remain text.

Falsifier — The merge changes the strings’ order or loses the second runtime type.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/receipts/c883d8beee54b8507f2b6745266b3d55dfda5ec1100d76eb9c2272bfe03520a1.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[{},{}]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"t\",\"s\"]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)

### Control · q3

Both return ["s","t"].

Keep the original values and give toJson the explicit type List<CharSequence>.

A plain declared bound already permits dispatch to the same runtime adapters.

Falsifier — Any empty object or text mismatch.

Independent control — Independent expected readback: A plain declared bound already permits dispatch to the same runtime adapters.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/receipts/12f66df58b014655e3d60ae6853592678aa6dfdfbad931967c3df627f11bfe18.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[\"s\",\"t\"]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"s\",\"t\"]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)

### Challenge · q4

Parent should omit extra and retain base=1. Merge should expose both named integers.

Pass a map with a single key `k` and a subclass instance with numeric fields base=1, extra=2; declare its type as Map<String, ? extends Base>. Parse the value at k and read the named extra member.

Map values carry their own declared type. The runtime object has both fields under ordinary reflection and no field-exclusion policy.

Falsifier — The list case passes but the mapped subclass field is absent or wrong.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/receipts/0a76e14c04b0b0ebc77d206adb6bdc689fe269be6af38e7eebb9ea494680e7c2.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,null"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)

### Remaining defect · q5

Predict both pins honor the adapter on the concrete declaration. On both the wildcard declaration still produces an object instead of the registered string.

Register an exact TypeAdapter<Base> writing the string `custom`; serialize the same Sub value through List<Base> and List<? extends Base>.

The PR explicitly leaves exact-bound adapter lookup unresolved. The concrete declaration with the same value separates lookup from adapter execution.

Falsifier — The wildcard list emits ["custom"] on the merge, or the concrete control fails to use the adapter.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/receipts/9df01a5a81dda9dccaf439eaef487bf9fdc0c7418608a7502843753186958e1b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "\"custom\",true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "\"custom\",true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/observations.json)

### Formal obligation · general

Collection serialization should consider the runtime adapter when the declared element type is a wildcard.

All supported inputs and caller histories at this public entry on the two pinned revisions.

Issue #1870 describes a missing subclass field. The PR gives the two CharSequence outputs and separately identifies the registered-adapter limitation. Deserializing into the base type could conceal lost subclass data; inspect the JSON itself.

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
The first useful job result arrived 21.3 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-gson-3112-b6c9e7ae/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
