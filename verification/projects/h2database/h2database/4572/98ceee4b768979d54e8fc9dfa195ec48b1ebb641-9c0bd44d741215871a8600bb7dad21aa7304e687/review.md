# Proof Workflow review

Two committed versions reopen with the final value and an unchanged sentinel

**Primary intent — open on both revisions.** A clean readback alone cannot establish ordering over retired extents or power-failure durability.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`java-pr-proof-transfer-20`), 2026-12-05T02:20:22Z: Bind the existing independent preservation observation to the registered Control role. Why: The first publication check refused the preservation label and its missing control reference. The original observation, domain and falsifier stay on record. Changes: control. [Record](plan-revisions/1.json)

**Parent `98ceee4b7689`.** Open. A clean readback alone cannot establish ordering over retired extents or power-failure durability.

**Landed revision `9c0bd44d7412`.** Open. A clean readback alone cannot establish ordering over retired extents or power-failure durability.

[Landed comparison](https://github.com/h2database/h2database/compare/98ceee4b768979d54e8fc9dfa195ec48b1ebb641...9c0bd44d741215871a8600bb7dad21aa7304e687) · [Submitted PR](https://github.com/h2database/h2database/pull/4572) · [Registered plan](plan.json)

## Caller claims

### Intent · intent

Two committed versions reopen with the final value and an unchanged sentinel

single private MVStore file; fresh write process and new read-only JVM

public map reads independent of writer JVM

Falsifier — separate synthetic write/force overlap timeline can fail despite correct clean readback

Independent control — preserve

- **parent** · open · open. A clean readback alone cannot establish ordering over retired extents or power-failure durability.
- **fix** · open · open. A clean readback alone cannot establish ordering over retired extents or power-failure durability.

### Control · preserve

second unchanged key survives both commits

single private MVStore file; fresh write process and new read-only JVM

public map reads independent of writer JVM

Falsifier — separate synthetic write/force overlap timeline can fail despite correct clean readback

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
