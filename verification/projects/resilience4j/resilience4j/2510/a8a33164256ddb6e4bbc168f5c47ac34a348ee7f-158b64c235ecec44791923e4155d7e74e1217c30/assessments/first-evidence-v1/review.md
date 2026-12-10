# Proof Workflow review

Read both Prometheus Timer outcomes in each registration order, the counts seen by an event subscriber, the effect of a colliding custom tag, and the scope of the exporter dependency added for tests.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**matched-domain** · In the real Prometheus scrape there are exactly two local count series with identical four label names, count 1 each, success failure label empty and classified failure demo. The classifier runs once and no registration fails.

A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

- Parent — All 2 selectors observed. Property false at false, true. Packaged checker grade `open`. Native checker grade `open`.
- Fix — All 2 selectors observed. Property held for every selector. Packaged checker grade `open`. Native checker grade `open`.

Remaining scope — Other deployments and histories outside this driver require separate evidence.

Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules.

[Collector for 20261205-020000-java-pr-proof-transf-matched-10-9686d17b](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-10-9686d17b/result.json)

**consumer-change** · The public scrape exposes both outcome series in either registration order on the fixed revision.

Accepting the first registered series hides loss of the second. Reverse registration order and retain the single-failure control.

- Parent — success_first_counts = resilience4j_timer_calls_seconds_count{kind="successful",name="checkout"} 1 · failure_first_counts = resilience4j_timer_calls_seconds_count{failure="IllegalStateException",kind="failed",name="checkout"} 1 · success_first_registration_failures = 1 · failure_first_registration_failures = 1
- Fix — success_first_counts = resilience4j_timer_calls_seconds_count{failure="",kind="successful",name="checkout"} 1 | resilience4j_timer_calls_seconds_count{failure="IllegalStateException",kind="failed",name="checkout"} 1 · failure_first_counts = resilience4j_timer_calls_seconds_count{failure="",kind="successful",name="checkout"} 1 | resilience4j_timer_calls_seconds_count{failure="IllegalStateException",kind="failed",name="checkout"} 1 · success_first_registration_failures = 0 · failure_first_registration_failures = 0

Remaining scope — Additional histories in the original plan require their own observations.

[Collector for 20261210-010252-first-evidence-origi-case-10-0f343fd1](runs/20261210-010252-first-evidence-origi-case-10-0f343fd1/collector.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| repository-test | pinned-source |
| ci-build | artifact-check |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `a8a33164256d`.** All 2 registered selectors were observed. The property was false at false, true.

**Landed revision `158b64c235ec`.** All 2 registered selectors were observed. The property held at each selector.

[Landed comparison](https://github.com/resilience4j/resilience4j/compare/a8a33164256ddb6e4bbc168f5c47ac34a348ee7f...158b64c235ecec44791923e4155d7e74e1217c30) · [Submitted PR](https://github.com/resilience4j/resilience4j/pull/2510) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · matched-domain

In the real Prometheus scrape there are exactly two local count series with identical four label names, count 1 each, success failure label empty and classified failure demo. The classifier runs once and no registration fails.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-10-9686d17b/result.json)
- **fix** · finite-selector/v1 · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-10-9686d17b/result.json)

### Control · matched-oracle

The separately registered control agrees with the original observations on both revisions.

In the real Prometheus scrape there are exactly two local count series with identical four label names, count 1 each, success failure label empty and classified failure demo. The classifier runs once and no registration fails.

Falsifier — A caller that omits one branch or repeats an easy selector could appear to agree. Require exactly one readback for every value allowed by the compiled driver's registered guard.

Independent control — matched-oracle

- **parent** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-10-9686d17b/result.json)
- **fix** · original observation control · matched. [Evidence](../../../../../../../results/2026/12/05/20261205-020000-java-pr-proof-transf-matched-10-9686d17b/result.json)

### Intent · consumer-change

The public scrape exposes both outcome series in either registration order on the fixed revision.

Falsifier — Accepting the first registered series hides loss of the second. Reverse registration order and retain the single-failure control.

Independent control — consumer-control

- **parent** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-10-0f343fd1/collector.json)
- **fix** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-10-0f343fd1/collector.json)

### Control · consumer-control

The separately registered control agrees with the original observations on both revisions.

The public scrape exposes both outcome series in either registration order on the fixed revision.

Falsifier — Accepting the first registered series hides loss of the second. Reverse registration order and retain the single-failure control.

Independent control — consumer-control

- **parent** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-10-0f343fd1/collector.json)
- **fix** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-10-0f343fd1/collector.json)

## Preservation and coverage

Registered controls include matched-oracle, consumer-control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
