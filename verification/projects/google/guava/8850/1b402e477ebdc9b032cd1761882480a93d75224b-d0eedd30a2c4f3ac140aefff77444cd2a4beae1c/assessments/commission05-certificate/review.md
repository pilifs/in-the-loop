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

### Checked inputs for `checked-method`

Method rule `nested-search/v1`. Witness reader `checked-method-witnesses/v1`.

- Parent `com/google/common/primitives/Ints.indexOf:([I[III)I` (absent from declaration table). Class SHA-256 `f739836be35acb582874d7b52bd9f46619020b9f68e7f4181137a17d692dacb9`. JAR SHA-256 `ca47ebf92bde3a1fe4e4d0f70af8ae5628cc19047ee16f628489d1063761c3ec`. Non-null int[] A,T, any Java int elements. A and T may be the same array. f=0, e=n=A.length for the legacy overload.
  Assumptions — Single thread, no external mutation, redefinition or instrumentation. VM classes initialized and linked. · JVM int/array, control-flow and invocation semantics · javap decoding of the exact recorded class bytes · reviewed two-loop induction rule in this file
- Fix `com/google/common/primitives/Ints.indexOf:([I[III)I` (whole code and exception table). Class SHA-256 `78d8eb2572b8c18520d1d28eb870cd383dfb5bdbf0e601f0a54d8eff38a63430`. JAR SHA-256 `542c679bc96fc102e618143c1900bdea7e8d493a041b492844125cb85a1f2d36`. Normalized method SHA-256 `b077cc556716fe4006475277899fc029c32ebd249329749759bf4e237408ee0f`. Non-null int[] A,T, any Java int elements. A and T may be the same array. 0 <= f <= e <= n=A.length.
  Assumptions — Single thread, no external mutation, redefinition or instrumentation. VM classes initialized and linked. · JVM int/array, control-flow and invocation semantics · javap decoding of the exact recorded class bytes · reviewed two-loop induction rule in this file

Bounded JVM witness `20261205-020000-java-pr-proof-transf-guided-20-b6374762`. The earliest complete int sub-array match in the selected half-open interval is returned and both inputs are preserved

Caller classes — `P20.class` (`1c58f9366dd8ea29c1d1efc90060a037b57b5389ce6fe4b6d8c5b8b64f94d264`)

Collector SHA-256 `171462984dd0fff87e9e11e6a6b66fc751a89d653cd9dd8a1bfcb4e2c2125177`. Measurement SHA-256 `4435e430523decff0241a1fa9d166f8490533952b17f38e44ae07afd8a7da245`.

Parent

    ranged=false
    legacy=480
    slices=0
    aliases=15
    mismatches=0

Fix

    ranged=true
    legacy=480
    slices=5376
    aliases=15
    mismatches=0


Bounded JVM witness `20261205-020000-java-pr-proof-transf-reproduction-20-30a9dd56`. Generate all binary haystacks of lengths 0 through 4 and independent targets of lengths 0 through 3. Add same-object targets for all haystacks satisfying both bounds, lengths 0 through 3. For each pair examine all legal half-open intervals. The oracle searches a detached boxed list slice with JDK Collections.indexOfSubList and converts the local match to its absolute index. Both input arrays must match their original snapshots after every actual call.

Caller classes — `R20.class` (`cb6d54829c8b5b841358add6fd9efa447bd918dcb3dca566bc5fc20691c2f49e`)

Collector SHA-256 `6b61b599792d2b0128b36d0925b5fea0454c24eac2d694ce18df6a8179f6a62a`. Measurement SHA-256 `3d50111ed03e7fa626f68b2c30e8e67d6b39d2e03c38698f9d79bd7d69f993d6`.

Parent

    R20 side=parent rangedSignature=absent legacyCalls=480 rangedCalls=0 oracleIntervals=5376 aliasIntervals=111 oracleFound=912 rangeBlindDifferences=1784 frames=preserved

Fix

    R20 witness hay=010 target=0 from=1 to=3 legacy=0 ranged=2
    R20 side=merge rangedSignature=present legacyCalls=480 rangedCalls=5376 oracleIntervals=5376 aliasIntervals=111 oracleFound=912 rangeBlindDifferences=1784 frames=preserved

[Previous assessment](../first-evidence-v1/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Archive-only review of the two original JRE providers and two already collected bounded callers. Independent first-attempt scores remain sealed.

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
