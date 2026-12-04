# Proof Workflow review

A filtering generator should expose the correct child filter for each array element when the caller starts an object.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `3665a997cb88`.** The original JVM returned `{"return": "[A=inherited, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}`.

**Landed revision `2c6141a99160`.** The original JVM returned `{"return": "[A=none, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/3665a997cb889329f6c263013b24344ce4f8f902...2c6141a9916040d9013e0490d0d7859b63c11f76) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1839) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent: A has a non-null inherited filter, B has TokenFilter.INCLUDE_ALL. Merge: A has null, B has INCLUDE_ALL. The output represents one empty object in a one-element array on both.

Enter empty A then empty B and record their filter states.

The pointer selects index 1. An excluded object context has no remaining descendant match; the selected second object has no further path segment to check.

Falsifier — The merged A context retains a filter, B is disabled, or either merged object changes the expected output.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/receipts/c7454b55f8b93512dfba58bf15f65d779878553b39a2fb6851ee2bab3af2715c.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A=inherited, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A=none, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)

### Variation · q2

Parent: B has the inherited filter, A has INCLUDE_ALL. Merge: B has null, A has INCLUDE_ALL. The output remains [ {} ] on both.

Reverse only the order of the two object markers.

Array selection is positional and independent of the application’s marker identity.

Falsifier — Filter assignment follows an object label instead of its current index.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/receipts/b59984d8870e5a33d07a5281cfb837e657577f3563b60aa8f5ea1603ca3a88e1.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[B=inherited, A=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)
- **fix** · finite original JVM · matched. {"return": "[B=none, A=all]|[START_ARRAY, START_OBJECT, END_OBJECT, END_ARRAY]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)

### Control · q3

Both give INCLUDE_ALL to A then B and output two empty objects in that order.

Use a root TokenFilter.INCLUDE_ALL with the original order of empty markers.

Selecting the entire array selects each element directly.

Falsifier — A child loses its filter, or an element is dropped.

Independent control — Independent expected readback: Selecting the entire array selects each element directly.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/receipts/c9d45beb1b919d221609651d50c133974b997a359c926192927b2ce10f3e9047.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A=all, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, START_OBJECT, END_OBJECT, END_ARRAY]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A=all, B=all]|[START_ARRAY, START_OBJECT, END_OBJECT, START_OBJECT, END_OBJECT, END_ARRAY]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)

### Challenge · q4

Expect the parent to omit the empty a object, while the merge returns an object with a present, empty a object, matching the no-size overload.

Exercise the size-hint overload on the included path: use INCLUDE_NON_NULL, pointer /a/x, and write an object containing an empty object under a, starting that inner object with writeStartObject(marker,0). Read the output with a fresh parser.

Supplying an accurate size hint cannot change inclusion of a live path. An independent reader can distinguish an absent property from a present empty object.

Falsifier — The merge omits a, supplies a scalar, or differs from the no-size overload.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/receipts/132ff98527f92153dbe28036c685378ccc5e7362e1cf753b0ed62cd688ccab2c.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]|[START_OBJECT, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|[START_OBJECT, a, START_OBJECT, END_OBJECT, END_OBJECT]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/observations.json)

### Formal obligation · general

A filtering generator should expose the correct child filter for each array element when the caller starts an object.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR and JsonPointerGeneratorFilteringTest identify a stale enclosing filter and three object-start overloads. The context observation checks the decision at entry, using empty elements. Merely parsing a well-formed output would miss an incorrect child filter.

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
The first useful job result arrived 26.1 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-core-1839-ccee6251/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
