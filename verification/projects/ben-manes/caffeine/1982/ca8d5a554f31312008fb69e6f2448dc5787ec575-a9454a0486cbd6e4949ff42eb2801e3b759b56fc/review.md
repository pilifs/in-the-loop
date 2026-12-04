# Proof Workflow review

Weighted eviction accounting should keep the full sum when individually valid item weights together exceed the signed-int limit.

**Primary intent — open on both revisions.**

**Parent `ca8d5a554f31`.** Open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

**Landed revision `a9454a0486cb`.** Open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

[Landed comparison](https://github.com/ben-manes/caffeine/compare/ca8d5a554f31312008fb69e6f2448dc5787ec575...a9454a0486cbd6e4949ff42eb2801e3b759b56fc) · [Submitted PR](https://github.com/ben-manes/caffeine/pull/1982) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-fast-follow/setup-record.json)

## Caller claims

### Intent · q1

For both policies the parent cumulative counts are `[0,0,0,0]`. On the merge they are `[0,0,0,1]`.

Record keys `[0,1,2,3]`.

Three entries exactly fill the budget. Admitting the fourth needs precisely one equal-weight eviction. A signed `int` wraps before the comparison.

Falsifier — Either series differs, including an eviction on the third access.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Variation · q2

Both policies give `[0,0,0,0]` before and `[0,0,0,1]` after in this encounter order too.

Reverse only the key sequence to `[3,2,1,0]`, starting from empty policies.

Four distinct keys with the same weights require the same eviction schedule in either direction.

Falsifier — The merge’s first eviction changes position or count when only key order changes.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Control · q3

Both policies and both revisions yield `[0,0,0,0]`.

Set the uniform weight to `100` with the same four keys and capacity.

Their total weight is 400, far below the budget.

Falsifier — An eviction occurs on this non-overflow trace.

Independent control — Independent expected readback: Their total weight is 400, far below the budget.

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Challenge · q4

Before, CAMP throws `IllegalStateException` when checking the resident sum and GD-Wheel returns normally despite zero evictions. On the merge both return normally after one eviction.

From fresh policies, run the original four events then call public `finished()`.

CAMP already summed resident weights in a long. The parent GD-Wheel sum and size both wrap together, so a passing self-check need not mean the budget held.

Falsifier — The reported shutdown behavior or the associated eviction counts differ.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Remaining defect · q5

Both pins are predicted to evict only one older unit entry, leaving resident weight 4, and throw `IllegalStateException` on completion.

On CAMP alone use capacity 3, insert keys `[0,1,2]` of weight 1, then hit key `2` with weight 3. Call `finished()`.

The hit moves key 2 to the back of its equal-cost queue. Increasing it by two requires eviction of both older unit entries. The hit path calls `evict()` only once.

Falsifier — CAMP finishes within the bound or the readback contradicts the predicted single eviction.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

### Formal obligation · general

Weighted eviction accounting should keep the full sum when individually valid item weights together exceed the signed-int limit.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`WeightedSizeOverflowTest` checks that both policies evict at least once. The PR reports CAMP’s shutdown failure and GD-Wheel’s silent over-retention. The exact counter sequence and small growing-hit trace are independent predictions.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. The public-input obligation remains open.
- **fix** · open · open. Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain. The public-input obligation remains open.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Configure the pinned Caffeine build with its required JDK 26. Setup recorded no matching local toolchain.

- [Input lock](../../../../../setups/java-pr-fast-follow/input-lock.json)
- [Setup decisions and withheld inputs](../../../../../setups/java-pr-fast-follow/setup-record.json)

[Job states, qualified conclusions and reproduction details](review.json)
