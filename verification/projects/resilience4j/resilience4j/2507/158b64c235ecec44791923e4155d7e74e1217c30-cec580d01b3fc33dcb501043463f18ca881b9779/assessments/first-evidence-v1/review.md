# Proof Workflow review

Check whether a derived thread-pool bulkhead config isolates its base and sibling, preserves its ordered strategy instances, and duplicates a registration when its builder is reused.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**matched-domain** · Base queue remains 3 before and after build; derived queue equals q and both config and propagator-list references differ. Pool sizes, duration, writable flag and handler are preserved.

A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

- Parent — All 2 selectors observed. Property false at 1, 5. Packaged checker grade `original JVM refutation`. Native checker grade `open`.
- Fix — All 2 selectors observed. Property held for every selector. Packaged checker grade `refutation rejected on original JVM`. Native checker grade `open`.

Remaining scope — Other deployments and histories outside this driver require separate evidence.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261205-020000-java-pr-proof-transf-matched-09-cac25b6f](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-09-cac25b6f/result.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- Is repeated build() on a configured ThreadPoolBulkheadConfig.Builder supported? Its Javadoc gives no reuse guarantee.

**Parent `158b64c235ec`.** All 2 registered selectors were observed. The property was false at 1, 5.

**Landed revision `cec580d01b3f`.** All 2 registered selectors were observed. The property held at each selector.

[Landed comparison](https://github.com/resilience4j/resilience4j/compare/158b64c235ecec44791923e4155d7e74e1217c30...cec580d01b3fc33dcb501043463f18ca881b9779) · [Submitted PR](https://github.com/resilience4j/resilience4j/pull/2507) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · matched-domain

Base queue remains 3 before and after build; derived queue equals q and both config and propagator-list references differ. Pool sizes, duration, writable flag and handler are preserved.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-09-cac25b6f/result.json)
- **fix** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-09-cac25b6f/result.json)

### Control · matched-oracle

The separately registered control agrees with the original observations on both revisions.

Base queue remains 3 before and after build; derived queue equals q and both config and propagator-list references differ. Pool sizes, duration, writable flag and handler are preserved.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-09-cac25b6f/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-09-cac25b6f/result.json)

## Preservation and coverage

Registered controls include matched-oracle.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
