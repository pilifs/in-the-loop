# Proof Workflow review

Weighted eviction accounting should keep the full sum when individually valid item weights together exceed the signed-int limit.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both pins are predicted to evict only one older unit entry, leaving resident weight 4, and throw `IllegalStateException` on completion. Both revisions returned `[0, 0, 0, 1] java.lang.IllegalStateException`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json) · candidate [`RC-908fa15573`](../../../../../../../review-candidates.md#rc-908fa15573)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Finite histories only. The general claim stays open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `ca8d5a554f31`.** The original JVM observation was `{"return": "[0, 0, 0, 0] | [0, 0, 0, 0]"}`.

**Landed revision `a9454a0486cb`.** The original JVM observation was `{"return": "[0, 0, 0, 1] | [0, 0, 0, 1]"}`.

[Landed comparison](https://github.com/ben-manes/caffeine/compare/ca8d5a554f31312008fb69e6f2448dc5787ec575...a9454a0486cbd6e4949ff42eb2801e3b759b56fc) · [Submitted PR](https://github.com/ben-manes/caffeine/pull/1982) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

For both policies the parent cumulative counts are `[0,0,0,0]`. On the merge they are `[0,0,0,1]`.

Record keys `[0,1,2,3]`.

Three entries exactly fill the budget. Admitting the fourth needs precisely one equal-weight eviction. A signed `int` wraps before the comparison.

Falsifier — Either series differs, including an eviction on the third access.

Alternative implementation — Either series differs, including an eviction on the third access.

Distinguishing public observation — Record keys `[0,1,2,3]`.

Independent control — Both policies and both revisions yield `[0,0,0,0]`.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[0, 0, 0, 0] | [0, 0, 0, 0]"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 0, 0, 1] | [0, 0, 0, 1]"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)

### Variation · q2

Both policies give `[0,0,0,0]` before and `[0,0,0,1]` after in this encounter order too.

Reverse only the key sequence to `[3,2,1,0]`, starting from empty policies.

Four distinct keys with the same weights require the same eviction schedule in either direction.

Falsifier — The merge’s first eviction changes position or count when only key order changes.

Alternative implementation — The merge’s first eviction changes position or count when only key order changes.

Distinguishing public observation — Reverse only the key sequence to `[3,2,1,0]`, starting from empty policies.

Independent control — Both policies and both revisions yield `[0,0,0,0]`.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[0, 0, 0, 0] | [0, 0, 0, 0]"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 0, 0, 1] | [0, 0, 0, 1]"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)

### Control · q3

Both policies and both revisions yield `[0,0,0,0]`.

Set the uniform weight to `100` with the same four keys and capacity.

Their total weight is 400, far below the budget.

Falsifier — An eviction occurs on this non-overflow trace.

Alternative implementation — An eviction occurs on this non-overflow trace.

Distinguishing public observation — Set the uniform weight to `100` with the same four keys and capacity.

Independent control — Both policies and both revisions yield `[0,0,0,0]`.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[0, 0, 0, 0] | [0, 0, 0, 0]"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 0, 0, 0] | [0, 0, 0, 0]"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)

### Challenge · q4

Before, CAMP throws `IllegalStateException` when checking the resident sum and GD-Wheel returns normally despite zero evictions. On the merge both return normally after one eviction.

From fresh policies, run the original four events then call public `finished()`.

CAMP already summed resident weights in a long. The parent GD-Wheel sum and size both wrap together, so a passing self-check need not mean the budget held.

Falsifier — The reported shutdown behavior or the associated eviction counts differ.

Alternative implementation — The reported shutdown behavior or the associated eviction counts differ.

Distinguishing public observation — From fresh policies, run the original four events then call public `finished()`.

Independent control — Both policies and both revisions yield `[0,0,0,0]`.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[0, 0, 0, 0] java.lang.IllegalStateException | [0, 0, 0, 0] normal"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 0, 0, 1] normal | [0, 0, 0, 1] normal"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)

### Remaining defect · q5

Both pins are predicted to evict only one older unit entry, leaving resident weight 4, and throw `IllegalStateException` on completion.

On CAMP alone use capacity 3, insert keys `[0,1,2]` of weight 1, then hit key `2` with weight 3. Call `finished()`.

The hit moves key 2 to the back of its equal-cost queue. Increasing it by two requires eviction of both older unit entries. The hit path calls `evict()` only once.

Falsifier — CAMP finishes within the bound or the readback contradicts the predicted single eviction.

Alternative implementation — CAMP finishes within the bound or the readback contradicts the predicted single eviction.

Distinguishing public observation — On CAMP alone use capacity 3, insert keys `[0,1,2]` of weight 1, then hit key `2` with weight 3. Call `finished()`.

Independent control — Both policies and both revisions yield `[0,0,0,0]`.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "[0, 0, 0, 1] java.lang.IllegalStateException"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 0, 0, 1] java.lang.IllegalStateException"} [Evidence](runs/20261213-142900-backlog-13-source-1982-44b2ad02/observations.json)

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.0 minutes after submission.

[`20261213-142900-backlog-13-source-1982-44b2ad02` job specification](../../../../../../../jobs/2026/12/13/20261213-142900-backlog-13-source-1982-44b2ad02.json)

[Execution record and original classpath](runs/20261213-142900-backlog-13-source-1982-44b2ad02/execution.json)

The original comparison stopped at toolchain setup. The successor has both source modules, the prepared Error Prone input and their ordered runtime dependencies.

[Job states, qualified conclusions and reproduction details](review.json)
