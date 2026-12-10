# Proof Workflow review

The earliest complete int sub-array match in the selected half-open interval is returned and both inputs are preserved

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**checked-method** · Return the least i in [f,e] with i+T.length<=e and A[i+j]==T[j] for all 0<=j<T.length. Return -1 if none exists. Both input arrays unchanged.

A scalar search or a loop omitting the last candidate passes easy examples. Check the nested descriptor, loop body and the independently observed last-candidate control.

- Parent — Range overload absent. The legacy whole-array search satisfies its registered rule.
- Fix — The ranged overload returns the earliest match, terminates and preserves both arrays on the registered domain.

Remaining scope — Integer array ABI and guarded normal execution only. Other Guava primitive overloads and exceptional-path behavior have separate obligations.

[Collector for 20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738/result.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| repository-test | pinned-source |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `1b402e477ebd`.** Range overload absent. The legacy whole-array search satisfies its registered rule.

**Landed revision `d0eedd30a2c4`.** The ranged overload returns the earliest match, terminates and preserves both arrays on the registered domain.

[Landed comparison](https://github.com/google/guava/compare/1b402e477ebdc9b032cd1761882480a93d75224b...d0eedd30a2c4f3ac140aefff77444cd2a4beae1c) · [Submitted PR](https://github.com/google/guava/pull/8850) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · checked-method

Return the least i in [f,e] with i+T.length<=e and A[i+j]==T[j] for all 0<=j<T.length. Return -1 if none exists. Both input arrays unchanged.

Falsifier — A scalar search or a loop omitting the last candidate passes easy examples. Check the nested descriptor, loop body and the independently observed last-candidate control.

Independent control — rule-control

- **parent** · nested-search/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738/result.json)
- **fix** · nested-search/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738/result.json)

### Control · rule-control

The separately registered control agrees with the original observations on both revisions.

Return the least i in [f,e] with i+T.length<=e and A[i+j]==T[j] for all 0<=j<T.length. Return -1 if none exists. Both input arrays unchanged.

Falsifier — A scalar search or a loop omitting the last candidate passes easy examples. Check the nested descriptor, loop body and the independently observed last-candidate control.

Independent control — rule-control

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-assurance-20-a1a1d738/result.json)

## Preservation and coverage

Registered controls include rule-control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
