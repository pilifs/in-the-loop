# Proof Workflow review

A relative :has() selector should find a descendant of a following sibling and preserve document order in the selection.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `922ee0113abc`.** The original JVM returned `{"return": "[]"}`.

**Landed revision `da752cdcf8df`.** The original JVM returned `{"return": "[a]"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/922ee0113abc7c450819b07c3330b865d7961b84...da752cdcf8df5e960c8d51335263424147efdddd) · [Submitted PR](https://github.com/jhy/jsoup/pull/2610) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns `[]`. Merge returns `[a]`.

Use the fixture in the stated sibling order.

`+ div` chooses the next element sibling of `a`. Its descendant `span` satisfies the rest of the relative selector.

Falsifier — The parent selects `a`, or the merge misses or duplicates it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/receipts/b7fb6c2e95ef9b018db62bd6dc588dbef4aae9c062837c1291c6887f39d9a31d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[a]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)

### Variation · q2

Both return `[]`.

Reverse only the two top-level elements.

The only `div` is now a preceding sibling.

Falsifier — Either revision selects `a`.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/receipts/e20db361009ff8692c34c3ad0f0d0b2469992c1b425a6678b4b29fa56590c125.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)

### Control · q3

Both return `[a]`.

On the original DOM remove only the descendant term from the query and select `article:has(+ div)`.

The adjacent sibling itself satisfies the existing simple relative selector.

Falsifier — The simple selector misses `a` on either revision.

Independent control — Independent expected readback: The adjacent sibling itself satisfies the existing simple relative selector.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/receipts/607d377c44cbe0f32bffcd79fd21f7a69d38e168d84e23fdd69fbd439e99bbe1.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[a]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[a]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)

### Challenge · q4

Parent is predicted to return `[]` for both queries. Merge must return `[a,b]` for both in document order.

Append another identical pair with anchor ID `b`. Select using `article:has(> missing, + div span)`, then reuse the query with its two alternatives exchanged.

A disjunction gains no witness from `> missing`. The matching article precedes its own neighbor in each pair. Reversing selector alternatives cannot reorder results.

Falsifier — Either merged result loses a branch match, orders IDs differently, or emits a duplicate.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/receipts/562cfd858b74b0b6744b803044c4e09a7ac92612ae442f8b053975428a806716.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]|[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)
- **fix** · finite original JVM · matched. {"return": "[a, b]|[a, b]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/observations.json)

### Formal obligation · general

A relative :has() selector should find a descendant of a following sibling and preserve document order in the selection.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`SelectorTest` includes an adjacent-sibling descendant, reversed selector alternatives, and false witnesses in preceding siblings. The old `StructuralEvaluator.Has` visits siblings and the target’s descendants without traversing each sibling subtree. A descendant entirely inside the article would miss the change. The brief makes no timing prediction.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.4 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-jsoup-2610-a448763b` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-a448763b/change-plan/receipts/0987eb363b7c2a66b466218774cde5f2a65fb1bfad6fc2ece41e8e7a9117f56e.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2610-a448763b` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2610-a448763b.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jsoup-2610-6e832c5b/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
