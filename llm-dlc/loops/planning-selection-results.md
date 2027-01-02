# Planning selection review

The isolated review of `ccb59cf62ec068e9d817b886bb7cf5fbbdb7c2c3` found the following differences with invented files and disposable journals. Operate only on the [fixture](../../build/orchestration/pairs/selection_fixture.py).

All seven new checks failed on that implementation in quick run `2962d76caf1448b8be6af9309ddf90f5`.
They passed on the first attempt after correction in `0c3d210668b14e7d91e82fd9067bfdd1`.
The checks are in [test_planning_selection.py](../../factory/test_planning_selection.py).
No live submission or delivery was attempted.

## Unavailable prerequisites

A declined or withdrawn prerequisite let new dependent work reserve a Q. The allocation check tested the presence of a receipt alone.

The check `test_unavailable_prerequisites_do_not_reserve_a_q` compares both outcomes. Compare a missing, declined or withdrawn prerequisite with one waiting only for completion.

A prerequisite with no viable disposition holds a new dependent before allocation.

## Sealed completion

A confirmed historical completion left newly dependent work waiting forever. The resolver checked only completion of a currently accepted binding.

The check `test_verified_legacy_completion_satisfies_only_dependencies` compares both outcomes. Check direct use and use as a prerequisite independently.

Verified historical completion can satisfy a dependency without renewing work authority.

## Withdrawn amendments

Withdrawing an undecided amendment stranded its original commitment in the amending state. Withdrawal ended the pending decision without recording how to identify the previous commitment.

The check `test_withdrawn_amendment_allows_only_fresh_explicit_recovery` compares both outcomes. Withdraw a pending amendment and then try both a new edition and the stale reference.

A later explicit amendment can recover the original assignment while old references stay stale.

## Fenced examples

A comment in a fenced shell example counted as another Markdown title. The metadata expressions examined code as well as prose.

The check `test_fenced_examples_cannot_change_identity` compares both outcomes. Compare a fenced heading with a second heading outside the fence.

Fenced examples do not supply title or identity metadata.

## Explicit exclusions

A stale edition header on a deliberately excluded row stopped a valid subset. The handler for unavailable excluded files ended before header validation.

The check `test_stale_excluded_edition_is_visible_and_not_selected` compares both outcomes. Keep the declared rows fixed while changing only an excluded file.

A named subset can proceed past a stale excluded file when the cover is unambiguous.

## Hash guidance

An unhashed batch was refused because a coordination sentence mentioned SHA-256. A text search over the entire cover treated ordinary guidance as an edition check.

The check `test_coordination_prose_is_not_a_hash_claim` compares both outcomes. Compare descriptive prose with a real hash list containing a wrong digest.

Only a supplied hash or declared hash list creates a digest claim.

## Advisory wording

A passive assertion of permission did not trigger the advisory hold. It granted no permission. The advisory check recognized only active wording.

The check `test_passive_claim_is_advisory_only` compares both outcomes. Compare active and passive claims with a page naming a review requirement.

Flag a direct passive authorization claim for review without interpreting it as a grant.

## Transitive unavailability

The second review of `a9722bfc45e1373fa6c4ce0bceec92f217c68d2a` found a separate case. A new dependent received a Q when its immediate prerequisite depended on a retired binding.

Withdraw the first input of an unfinished chain and hold the first input of a completed chain. A disjoint outcome still gets the next number.

Quick run `caa3a064af7547d5bdc2729160b29b5f` accepted all three new outcomes.
With the full dependency check, run `24ba69a6783543ceb310ffc3334d4064` held both
dependent outcomes. The independent one alone received Q5.
