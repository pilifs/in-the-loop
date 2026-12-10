# Proof Workflow review

Check the charge and cause that a generic-array caller receives, the old fixed allowance at a small list boundary, the documented limit setting and the two test-JAR member lookups.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**matched-domain** · In the ordinary in-budget domain, the array factory is called once with n, the returned array length is n, and a separately created empty list accepts its first value.

A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

- Parent — All 2 selectors observed. Property held for every selector. Packaged checker grade `open`. Native checker grade `open`.
- Fix — All 2 selectors observed. Property held for every selector. Packaged checker grade `open`. Native checker grade `open`.

Remaining scope — Other deployments and histories outside this driver require separate evidence.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261205-020000-java-pr-proof-transf-matched-11-26b3df49](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-11-26b3df49/result.json)

[Previous assessment](../../review.md)

**Primary intent — open on both revisions.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

## Maintainer input

- Should the list budget include the parent's fixed 24-byte allowance, or only the per-slot charge? At capacity three the answer determines whether the change in admission is a regression.

**Parent `a85663ccd025`.** Open. The registered readback measures preservation alone.

**Landed revision `ff516035f24a`.** Open. The registered readback measures preservation alone.

[Landed comparison](https://github.com/apache/commons-imaging/compare/a85663ccd025ffaf487f1e651a6429568eb46d0a...ff516035f24a8b791fd612c11e8f7ac613d3e665) · [Submitted PR](https://github.com/apache/commons-imaging/pull/551) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · central

Check the charge and cause that a generic-array caller receives, the old fixed allowance at a small list boundary, the documented limit setting and the two test-JAR member lookups.

The original change question.

Original independent Transfer-20 question.

Falsifier — An observation of the actual policy or ordering on the original deployment.

Independent control — matched-oracle

- **parent** · open · open. The registered readback measures preservation alone.
- **fix** · open · open. The registered readback measures preservation alone.

### Preservation · matched-domain

In the ordinary in-budget domain, the array factory is called once with n, the returned array length is n, and a separately created empty list accepts its first value.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-11-26b3df49/result.json)
- **fix** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-11-26b3df49/result.json)

### Control · matched-oracle

The separately registered control agrees with the original observations on both revisions.

In the ordinary in-budget domain, the array factory is called once with n, the returned array length is n, and a separately created empty list accepts its first value.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-11-26b3df49/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-11-26b3df49/result.json)

## Preservation and coverage

Registered controls include matched-oracle.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
