# Proof Workflow review

Check HTML attribute identity and first-wins ordering, control-character readback, Unicode selector behavior, XML name settings, namespace selection and the japicmp comparison used by the build.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**matched-domain** · The mixed tag is x-Ä with the two distinguishable attributes and text ok, and the ASCII control has its expected folded spelling and value. Under htmlDefault and preserveCase, public normalizeTag trims spaces and retains the final U+000B.

A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

- Parent — All 4 selectors observed. Property false at 0, 2, 3. Packaged checker grade `open`. Native checker grade `original JVM refutation`.
- Fix — All 4 selectors observed. Property held for every selector. Packaged checker grade `open`. Native checker grade `open`.

Remaining scope — Other deployments and histories outside this driver require separate evidence.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261205-020000-java-pr-proof-transf-matched-07-d1367456](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-07-d1367456/result.json)

**consumer-change** · The original HTML caller distinguishes the two registered non-ASCII DOM names on the fixed revision.

An ASCII-only observer can miss a non-ASCII identity change. The independent ASCII DOM lookup must still agree.

- Parent — dom_names = x-ä,x-ä · upper_lookup = upper lower · lower_lookup = upper lower
- Fix — dom_names = x-Ä,x-ä · upper_lookup = upper · lower_lookup = lower

Remaining scope — Additional histories in the original plan require their own observations.

[Collector for 20261210-010252-first-evidence-origi-case-07-afce4d43](runs/20261210-010252-first-evidence-origi-case-07-afce4d43/collector.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| ci-build | artifact-check |
| shipped-runtime | original-jvm |
| documentation | pinned-source |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e333f6b60e21`.** All 4 registered selectors were observed. The property was false at 0, 2, 3.

**Landed revision `444c5a5d9ebf`.** All 4 registered selectors were observed. The property held at each selector.

[Landed comparison](https://github.com/jhy/jsoup/compare/e333f6b60e216f31869aaad99e7146ee41dbae7b...444c5a5d9ebf958aa5e834841455bf74384b9297) · [Submitted PR](https://github.com/jhy/jsoup/pull/2595) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · matched-domain

The mixed tag is x-Ä with the two distinguishable attributes and text ok, and the ASCII control has its expected folded spelling and value. Under htmlDefault and preserveCase, public normalizeTag trims spaces and retains the final U+000B.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-07-d1367456/result.json)
- **fix** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-07-d1367456/result.json)

### Control · matched-oracle

The separately registered control agrees with the original observations on both revisions.

The mixed tag is x-Ä with the two distinguishable attributes and text ok, and the ASCII control has its expected folded spelling and value. Under htmlDefault and preserveCase, public normalizeTag trims spaces and retains the final U+000B.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-07-d1367456/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-07-d1367456/result.json)

### Intent · consumer-change

The original HTML caller distinguishes the two registered non-ASCII DOM names on the fixed revision.

Falsifier — An ASCII-only observer can miss a non-ASCII identity change. The independent ASCII DOM lookup must still agree.

Independent control — consumer-control

- **parent** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-07-afce4d43/collector.json)
- **fix** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-07-afce4d43/collector.json)

### Control · consumer-control

The separately registered control agrees with the original observations on both revisions.

The original HTML caller distinguishes the two registered non-ASCII DOM names on the fixed revision.

Falsifier — An ASCII-only observer can miss a non-ASCII identity change. The independent ASCII DOM lookup must still agree.

Independent control — consumer-control

- **parent** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-07-afce4d43/collector.json)
- **fix** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-07-afce4d43/collector.json)

## Preservation and coverage

Registered controls include matched-oracle, consumer-control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
