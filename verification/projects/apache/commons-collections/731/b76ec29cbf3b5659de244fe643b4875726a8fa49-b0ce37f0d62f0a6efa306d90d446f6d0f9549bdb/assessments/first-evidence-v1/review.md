# Proof Workflow review

Check ordered bulk insertion with a null value transformer, value-hook dispatch, nested decorators, and the two regressions in the attached test JAR.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**matched-domain** · Compare the real bulk backing with independently built single-put backing and literal keys and pairs. Mode 0 expects k:[a,b], mode 1 Tk:[va,vb], mode 2 Tk:[oa,ob]. Mode 3 uses the configured empty iterable and expects false and an empty map.

A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

- Parent — All 4 selectors observed. Property false at 0, 2. Packaged checker grade `open`. Native checker grade `original JVM refutation`.
- Fix — All 4 selectors observed. Property held for every selector. Packaged checker grade `open`. Native checker grade `open`.

Remaining scope — Other deployments and histories outside this driver require separate evidence.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261205-020000-java-pr-proof-transf-matched-05-1ba0202b](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-05-1ba0202b/result.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `b76ec29cbf3b`.** All 4 registered selectors were observed. The property was false at 0, 2.

**Landed revision `b0ce37f0d62f`.** All 4 registered selectors were observed. The property held at each selector.

[Landed comparison](https://github.com/apache/commons-collections/compare/b76ec29cbf3b5659de244fe643b4875726a8fa49...b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb) · [Submitted PR](https://github.com/apache/commons-collections/pull/731) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · matched-domain

Compare the real bulk backing with independently built single-put backing and literal keys and pairs. Mode 0 expects k:[a,b], mode 1 Tk:[va,vb], mode 2 Tk:[oa,ob]. Mode 3 uses the configured empty iterable and expects false and an empty map.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-05-1ba0202b/result.json)
- **fix** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-05-1ba0202b/result.json)

### Control · matched-oracle

The separately registered control agrees with the original observations on both revisions.

Compare the real bulk backing with independently built single-put backing and literal keys and pairs. Mode 0 expects k:[a,b], mode 1 Tk:[va,vb], mode 2 Tk:[oa,ob]. Mode 3 uses the configured empty iterable and expects false and an empty map.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-05-1ba0202b/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-05-1ba0202b/result.json)

## Preservation and coverage

Registered controls include matched-oracle.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
