# Independent campaign evidence checks

## Review of the first submission

Review of `86593c620c0efa3597614a991b0a4a0229f6e138` identified the following failures in the
independent readback. Each guard uses a disposable or invented record.
It reads observations without repeating any campaign action.

| Guard in [Boundaries](../../factory/test_campaign_evidence_review.py) | Observation on the submitted code | Control |
| --- | --- | --- |
| `test_round_inputs_follow_the_journal` | A valid round was rejected when the branch sorted before the member. | Compare both lexical orders with one substituted dependency. |
| `test_git_uses_the_resolved_scratch_directory` | An otherwise valid disposable Git copy failed when TMPDIR was unset. | Use the runtime temporary root without the variable and reject an external path. |
| `test_an_extra_unreferenced_effect_conflicts_with_a_complete_record` | An added effect and admission without references escaped the extra fact check. | Add two claims without references with and without an independent capture. |
| `test_only_withdrawn_deliveries_can_be_replaced` | The verifier rejected withdrawal after an offer and a replacement after withdrawal. | Follow a withdrawn attempt through a retry and compare a retry on a live delivery. |
| `test_a_pause_preserves_the_frozen_subject` | The verifier rejected a review during a pause and the later observation of a writer attempt sent before a pause. | Keep the subject fixed across a pause and compare a new attempt during the pause. |
| `test_retirement_belongs_to_the_dispatcher` | The verifier rejected branch retirement by the dispatcher after release. | Compare dispatcher retirement with a manager and a retained team. |
| `test_coordination_is_not_a_pair_assignment` | A recorded summary to the advisor failed because it had no assignment. | Follow a summary and a parent exchange and reject a mismatched recipient. |
| `test_revocation_names_the_active_grant` | A revocation with a different journal input was accepted. | Change only the input, namespace, format or active grant. |
| `test_a_branch_observation_must_match_the_git_paths` | An invented changed path agreed with a copied observation and passed the Git check. | Compare a recorded edit with a made-up path on one disposable revision. |

## Comparison

I added the nine guards to the submitted implementation before changing
the production rules. Quick run `68ac1b1f75564f479dc61d89d928b902` failed
all nine. The journal order, exchange, temporary directory and withdrawal
cases produced errors. The other five returned wrong decisions or failed
to reject an invalid control. With the corrections, quick run
`b2a1c339ec6d4efcb097d04d753ba262` passed all nine and the original 14
tests with no skips.

To repeat after inspecting the quick selection, use
`python3 lib/tools/test_costs.py run factory/test_campaign_evidence.py factory/test_campaign_evidence_review.py`.
The [readback guide](../../factory/campaign-evidence.md) gives the limits
on observed facts, substitutions and the final run boundary.

## Later dated reports

At `0f7fc9c91b6329dddb52767c63366fc5a9fc2def` a separate format comparison
found an incompatibility with the first twelve joint reports. They count
writer events separately and include new observations. The earlier reader
and judge could not interpret that format. A conflict reported on that
basis alone says nothing about the underlying behavior. A synthetic
two-stream guard isolates the distinction from the separate joint review.

The new guard failed on that submission in
`ca5a0c487eb145c8b642b8137efaac8f` and passed with all 24 targeted tests
in `2e927426fdbb428c82dd522024a04a48`. The separate disposable format
comparison found intact orders and references in all twelve dated reports.
Four reports contain a step that a component refused. Their supplied
checksums identify the copies for comparison. They do not constitute
independent custody or establish the reported behavior. No joint report
counts as independently supported here.
