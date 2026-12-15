# Proof Workflow review

Spring Batch #5367 · Combining statuses must leave an existing reference intact

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `J02.5` · Predict both return `("STOPPED","d",null)` while `b` retains `e`. The promised preservation of the other properties would require `e` in the result. Both revisions returned `STOPPED(d,null) / a=FAILED(d,null) / b=FAILED(d,e)`. [Claim](#remaining-defect--j025) · [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json) · candidate [`RC-352996179f`](../../../../../review-candidates.md#rc-352996179f)
- `J02.6` · Predict FAILED, description ‘d; detail’ and no exception on both revisions. The original b should retain e. The documented same-properties contract requires e on the returned status too. Both revisions returned `FAILED(d; detail,null) / a=FAILED(d,null) / b=FAILED(d,e)`. [Claim](#remaining-defect--j026) · [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json) · candidate [`RC-5481539ce2`](../../../../../review-candidates.md#rc-5481539ce2)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `2dd83d7342fe`.** The original JVM observation was `{"return": "FAILED(d,e) / a=FAILED(d,e) / b=FAILED(d,e)"}`.

**Landed revision `c91b8ac7b34b`.** The original JVM observation was `{"return": "FAILED(d,e) / a=FAILED(d,null) / b=FAILED(d,e)"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/2dd83d7342fe29e37147ecde4c389dacbdde906c...c91b8ac7b34b9738b2aba93ebe28b4024062545b) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5367) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J02.1

Result has `("FAILED","d",e)` on both. The alias to `a` changes from carrying `e` on the parent to retaining `null` on the merge. `b` keeps `e` on both.

Combine `a.and(b)` with duplicate descriptions.

An immutable status must preserve all existing aliases. Equal descriptions need no concatenation.

Falsifier — The merge contaminates `a`, loses `e` or duplicates the description.

Alternative implementation — The merge contaminates `a`, loses `e` or duplicates the description.

Distinguishing public observation — Combine `a.and(b)` with duplicate descriptions. Result has `("FAILED","d",e)` on both. The alias to `a` changes from carrying `e` on the parent to retaining `null` on the merge. `b` keeps `e` on both.

Independent control — J02.3 — Call `a.and(null)`. The null identity rule is explicit in `and` documentation.

Independent control — J02.3

- **parent** · finite original JVM · matched. {"return": "FAILED(d,e) / a=FAILED(d,e) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)
- **fix** · finite original JVM · matched. {"return": "FAILED(d,e) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)

### Variation · J02.2

Both yield `("FAILED","d",e)` with `b` still carrying `e` and `a` still clear.

Reverse only the operands to `b.and(a)`.

The second operand contributes neither a new description nor a failure.

Falsifier — A missing failure or a change to either operand.

Alternative implementation — A missing failure or a change to either operand.

Distinguishing public observation — Reverse only the operands to `b.and(a)`. Both yield `("FAILED","d",e)` with `b` still carrying `e` and `a` still clear.

Independent control — J02.3 — Call `a.and(null)`. The null identity rule is explicit in `and` documentation.

Independent control — J02.3

- **parent** · finite original JVM · matched. {"return": "FAILED(d,e) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)
- **fix** · finite original JVM · matched. {"return": "FAILED(d,e) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)

### Control · J02.3

Both return the same `a` with `("FAILED","d",null)`.

Call `a.and(null)`.

The null identity rule is explicit in `and` documentation.

Falsifier — Replacement or any changed field.

Alternative implementation — Replacement or any changed field.

Distinguishing public observation — Call `a.and(null)`. Both return the same `a` with `("FAILED","d",null)`.

Independent control — Call `a.and(null)`. The null identity rule is explicit in `and` documentation.

Independent control — J02.3

- **parent** · finite original JVM · matched. {"return": "FAILED(d,null), same=true / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)
- **fix** · finite original JVM · matched. {"return": "FAILED(d,null), same=true / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)

### Challenge · J02.4

`first.getExitException()` changes to `f` on the parent → still `e` on the merge. The second result carries `f` on both.

Compute `first = a.and(b)`, then combine the original `a` with a fresh twin of `b` carrying a different exception `f`.

A later operation on a shared input must leave an earlier immutable result usable.

Falsifier — The merge rewrites `first` or returns the old failure in the second result.

Alternative implementation — The merge rewrites `first` or returns the old failure in the second result.

Distinguishing public observation — Compute `first = a.and(b)`, then combine the original `a` with a fresh twin of `b` carrying a different exception `f`. `first.getExitException()` changes to `f` on the parent → still `e` on the merge. The second result carries `f` on both.

Independent control — J02.3 — Call `a.and(null)`. The null identity rule is explicit in `and` documentation.

Independent control — J02.3

- **parent** · finite original JVM · matched. {"return": "first=FAILED(d,e) then FAILED(d,f), second=FAILED(d,f) / a=FAILED(d,f) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=FAILED(d,e) then FAILED(d,e), second=FAILED(d,f) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)

### Remaining defect · J02.5

Predict both return `("STOPPED","d",null)` while `b` retains `e`. The promised preservation of the other properties would require `e` in the result.

On a fresh `b`, read `b.replaceExitCode("STOPPED")`.

The public replacement contract preserves other properties, but both revisions call the two-argument constructor.

Falsifier — Either replacement retains `e`, or the observed state differs from the prediction.

Alternative implementation — Either replacement retains `e`, or the observed state differs from the prediction.

Distinguishing public observation — On a fresh `b`, read `b.replaceExitCode("STOPPED")`. Predict both return `("STOPPED","d",null)` while `b` retains `e`. The promised preservation of the other properties would require `e` in the result.

Independent control — J02.3 — Call `a.and(null)`. The null identity rule is explicit in `and` documentation.

Independent control — J02.3

- **parent** · finite original JVM · matched. {"return": "STOPPED(d,null) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)
- **fix** · finite original JVM · matched. {"return": "STOPPED(d,null) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)

### Remaining defect · J02.6

Predict FAILED, description ‘d; detail’ and no exception on both revisions. The original b should retain e. The documented same-properties contract requires e on the returned status too.

On a fresh b with failure e, call addExitDescription with the distinct string detail. Read the result and both aliases.

Only the description is being extended. The public contract preserves the other properties, but both branches for new text construct a two-argument status.

Falsifier — Either returned status preserves e, the text differs, or an input changes.

Alternative implementation — Either returned status preserves e, the text differs, or an input changes.

Distinguishing public observation — On a fresh b with failure e, call addExitDescription with the distinct string detail. Read the result and both aliases. Predict FAILED, description ‘d; detail’ and no exception on both revisions. The original b should retain e. The documented same-properties contract requires e on the returned status too.

Independent control — J02.3 — Call `a.and(null)`. The null identity rule is explicit in `and` documentation.

Independent control — J02.3

- **parent** · finite original JVM · matched. {"return": "FAILED(d; detail,null) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)
- **fix** · finite original JVM · matched. {"return": "FAILED(d; detail,null) / a=FAILED(d,null) / b=FAILED(d,e)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json)

## Preservation and coverage

Registered controls include J02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.7 minutes after submission.

[`20261215-000136-spring-04-batch-obse-j02-29565841` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j02-29565841.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-000136-spring-04-batch-obse-j02-29565841/fresh-builds.json)

- fix spring-batch-core-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-batch-infrastructure-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-core-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-infrastructure-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j02-29565841/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
