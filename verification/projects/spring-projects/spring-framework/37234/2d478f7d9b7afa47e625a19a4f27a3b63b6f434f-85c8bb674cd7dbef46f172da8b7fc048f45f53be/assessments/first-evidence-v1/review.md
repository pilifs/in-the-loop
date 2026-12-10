# Proof Workflow review

Compare clearing and restoring a Spring JDK client read timeout at execute() and while reading the response body.

## Receipt qualification

Qualifier `first-attempt-evidence/v1`.

**consumer-change** · Both public zero-timeout setters allow the calibrated delayed GET to complete on the fixed revision.

A fixture returning immediately could hide an immediate timeout. Preserve the independent positive-timeout result.

- Parent — zero_int = error=java.net.http.HttpTimeoutException · zero_duration = error=java.net.http.HttpTimeoutException
- Fix — zero_int = status=200,body=ok · zero_duration = status=200,body=ok

Remaining scope — Additional histories in the original plan require their own observations.

[Collector for 20261210-010252-first-evidence-origi-case-01-815f7a52](runs/20261210-010252-first-evidence-origi-case-01-815f7a52/collector.json)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Disclosed successor assessment. Original first attempts retain their frozen scores.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `2d478f7d9b7a`.** zero_int = error=java.net.http.HttpTimeoutException · zero_duration = error=java.net.http.HttpTimeoutException

**Landed revision `85c8bb674cd7`.** zero_int = status=200,body=ok · zero_duration = status=200,body=ok

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/2d478f7d9b7afa47e625a19a4f27a3b63b6f434f...85c8bb674cd7dbef46f172da8b7fc048f45f53be) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37234) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · consumer-change

Both public zero-timeout setters allow the calibrated delayed GET to complete on the fixed revision.

Falsifier — A fixture returning immediately could hide an immediate timeout. Preserve the independent positive-timeout result.

Independent control — consumer-control

- **parent** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-01-815f7a52/collector.json)
- **fix** · bound-call/v1 · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-01-815f7a52/collector.json)

### Control · consumer-control

The separately registered control agrees with the original observations on both revisions.

Both public zero-timeout setters allow the calibrated delayed GET to complete on the fixed revision.

Falsifier — A fixture returning immediately could hide an immediate timeout. Preserve the independent positive-timeout result.

Independent control — consumer-control

- **parent** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-01-815f7a52/collector.json)
- **fix** · original observation control · matched. [Evidence](runs/20261210-010252-first-evidence-origi-case-01-815f7a52/collector.json)

## Preservation and coverage

Registered controls include consumer-control.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Job states, qualified conclusions and reproduction details](review.json)
