# Proof Workflow review

An ordinary expanding Java buffer copy writes only its declared range

**Primary intent — open on both revisions.** The registered ordinary successful write does not decide the complete rejection-state obligation.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`java-pr-proof-transfer-20`), 2026-12-05T02:20:22Z: Bind the existing independent preservation observation to the registered Control role. Why: The first publication check refused the preservation label and its missing control reference. The original observation, domain and falsifier stay on record. Changes: control. [Record](plan-revisions/1.json)

**Parent `d001aad20e49`.** Open. The registered ordinary successful write does not decide the complete rejection-state obligation.

**Landed revision `35faefdf1305`.** Open. The registered ordinary successful write does not decide the complete rejection-state obligation.

[Landed comparison](https://github.com/aeron-io/agrona/compare/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0...35faefdf13054e7bf284d6f9982bde51d040c682) · [Submitted PR](https://github.com/aeron-io/agrona/pull/385) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)

## Caller claims

### Intent · intent

An ordinary expanding Java buffer copy writes only its declared range

new bounds-checked ExpandableArrayBuffer capacity 4, three valid bytes at destination offset 3

public Java readback on non-native buffer

Falsifier — independent compare of every destination byte and capacity growth

Independent control — preserve

- **parent** · open · open. The registered ordinary successful write does not decide the complete rejection-state obligation.
- **fix** · open · open. The registered ordinary successful write does not decide the complete rejection-state obligation.

### Control · preserve

existing prefix survives and input bytes stay unchanged

new bounds-checked ExpandableArrayBuffer capacity 4, three valid bytes at destination offset 3

public Java readback on non-native buffer

Falsifier — independent compare of every destination byte and capacity growth

Independent control — preserve

- **parent** · open · open. Case observer receipt and independent readback are required.
- **fix** · open · open. Case observer receipt and independent readback are required.

## Preservation and coverage

Registered controls include preserve.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
