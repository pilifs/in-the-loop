# Proof Workflow review

The same two-element TreeList iterator remains usable after a rejected indexed edit

**Primary intent — open on both revisions.** The original iterator history is finite; arbitrary concurrent edits are outside the registered trace.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`java-pr-proof-transfer-20`), 2026-12-05T02:20:22Z: Bind the existing independent preservation observation to the registered Control role. Why: The first publication check refused the preservation label and its missing control reference. The original observation, domain and falsifier stay on record. Changes: control. [Record](plan-revisions/1.json)

**Parent `dc4d1c92c2c6`.** Open. The original iterator history is finite; arbitrary concurrent edits are outside the registered trace.

**Landed revision `fe8eb4989392`.** Open. The original iterator history is finite; arbitrary concurrent edits are outside the registered trace.

[Landed comparison](https://github.com/apache/commons-collections/compare/dc4d1c92c2c68d1e7b74d20e73991f751eec64f1...fe8eb4989392cb436438978b151aa800b70195b9) · [Submitted PR](https://github.com/apache/commons-collections/pull/716) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)

## Caller claims

### Intent · intent

The same two-element TreeList iterator remains usable after a rejected indexed edit

fresh [first,second], retain iterator, attempt add(3) or remove(2), inspect exception, list, next

upstream TreeList test and independent pre-edit list

Falsifier — evaluator-only early modCount increment; exception and size alone miss it

Independent control — preserve

- **parent** · open · open. The original iterator history is finite; arbitrary concurrent edits are outside the registered trace.
- **fix** · open · open. The original iterator history is finite; arbitrary concurrent edits are outside the registered trace.

### Control · preserve

valid edit invalidates the previously held iterator

fresh [first,second], retain iterator, attempt add(3) or remove(2), inspect exception, list, next

upstream TreeList test and independent pre-edit list

Falsifier — evaluator-only early modCount increment; exception and size alone miss it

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
