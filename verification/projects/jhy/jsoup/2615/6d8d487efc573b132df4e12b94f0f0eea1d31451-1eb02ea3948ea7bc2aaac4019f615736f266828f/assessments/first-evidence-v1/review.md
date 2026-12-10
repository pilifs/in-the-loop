# Proof Workflow review

Check the template fragment's form tree, document completion and diagnostics at EOF, and ownership of disjoint controls in documents and fragments.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**matched-domain** · The two EOF documents contain head then body under html and the expected template subtree. A fragment-context template contains both nested forms. The ordinary control form owns its one input.

A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

- Parent — All 4 selectors observed. Property false at 0, 1, 2. Packaged checker grade `open`. Native checker grade `open`.
- Fix — All 4 selectors observed. Property held for every selector. Packaged checker grade `open`. Native checker grade `open`.

Remaining scope — Other deployments and histories outside this driver require separate evidence.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261205-020000-java-pr-proof-transf-matched-08-b2a30c05](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-08-b2a30c05/result.json)

**consumer-change** · The direct parser completes the registered nested-template document and the closed-template control.

Requiring the facade rejects a valid direct parser call. The closed template must retain its documented shell.

- Parent — html(head(template(template))) errors=1
- Fix — html(head(template(template)),body) errors=2

Remaining scope — Additional histories in the original plan require their own observations.

[Collector for 20261210-010252-first-evidence-call-direct-parser-0603aa59](runs/20261210-010252-first-evidence-call-direct-parser-0603aa59/collector.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `6d8d487efc57`.** All 4 registered selectors were observed. The property was false at 0, 1, 2.

**Landed revision `1eb02ea3948e`.** All 4 registered selectors were observed. The property held at each selector.

[Landed comparison](https://github.com/jhy/jsoup/compare/6d8d487efc573b132df4e12b94f0f0eea1d31451...1eb02ea3948ea7bc2aaac4019f615736f266828f) · [Submitted PR](https://github.com/jhy/jsoup/pull/2615) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · matched-domain

The two EOF documents contain head then body under html and the expected template subtree. A fragment-context template contains both nested forms. The ordinary control form owns its one input.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-08-b2a30c05/result.json)
- **fix** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-08-b2a30c05/result.json)

### Control · matched-oracle

The separately registered control agrees with the original observations on both revisions.

The two EOF documents contain head then body under html and the expected template subtree. A fragment-context template contains both nested forms. The ordinary control form owns its one input.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-08-b2a30c05/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-08-b2a30c05/result.json)

### Intent · consumer-change

The direct parser completes the registered nested-template document and the closed-template control.

Falsifier — Requiring the facade rejects a valid direct parser call. The closed template must retain its documented shell.

Independent control — consumer-control

- **parent** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-call-direct-parser-0603aa59/collector.json)
- **fix** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-call-direct-parser-0603aa59/collector.json)

### Control · consumer-control

The separately registered control agrees with the original observations on both revisions.

The direct parser completes the registered nested-template document and the closed-template control.

Falsifier — Requiring the facade rejects a valid direct parser call. The closed template must retain its documented shell.

Independent control — consumer-control

- **parent** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-call-direct-parser-0603aa59/collector.json)
- **fix** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-call-direct-parser-0603aa59/collector.json)

## Preservation and coverage

Registered controls include matched-oracle, consumer-control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
