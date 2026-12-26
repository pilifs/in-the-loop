# Reports after partial work

MAT and ma-r · mat-4 · 26 December 2026 · starting revision `224688f36c1a741a3efb0dddc7fb49aaafca1baf`

Two findings from use lacked records. Two review records lacked evidence tied to the exact test.
Five of the checks below already existed. The recorded times of two of them kept them out of ordinary
commits, so the review added a quick check for each. No production behavior, finding disposition or test
tier changed.

Each comparison ran the named test with invented inputs under `lib/tools/experiment.py`.
Only the historical functions or modules named below were loaded from Git. The surrounding fixtures
came from this change. Times are elapsed milliseconds for the final bounded comparison on this host,
excluding imports. The quick run on the working tree verifies execution separately.

## Queued review

[VF-111](../../verification/findings.md#vf-111-a-reviews-publication-fails-to-format-a-queued-job-that-has-no-status-reason) was observed on 4 December. The initial failing
head and introducing change remain unknown. The finding closed on 9 December. The two changes below
protect different calls.

- `llm-dlc/tools/test_project_routing.py::Routes.test_a_job_without_a_receipt_leaves_both_sides_open_and_says_why`
  is new and runs with each commit that reaches the collector. With `collect` and `public_reason` of
  `25b3944cd8a5` it failed with `TypeError` for null, queued or staged, while a missing, empty and supplied
  reason passed (4.7 ms). With those of `ecf0e9251cf4` all seven rows passed (3.3 ms).
- `llm-dlc/tools/test_review_preparation.py::ReviewPreparation.test_queued_null_then_collected_receipt_and_retried_private_render`
  ran with the corresponding `collect` and `public_reason` functions. At `25b3944cd8a5` (11.9 ms)
  explicit null raised `TypeError` before collection. At `ecf0e9251cf4` (24.8 ms, integrated as
  `d3fee0b1f1af` on 9 December) null produced the pending explanation. Both sides stayed open. A failed
  private render preserved the installed review. After retry the collected receipt replaced the queued
  attempt. The job passed, yet both sides explained that it produced no execution record. The pending
  text was gone.
- `llm-dlc/tools/test_project_routing.py::Routes.test_public_reason_accepts_none_and_strips_signed_queries`
  called the formatter directly. `f092a2e3100d` raised `TypeError` on null (3.3 ms).
  `a9a3653bb6ae` returned empty text and removed the query while preserving the surrounding
  explanation (0.1 ms, integrated as `f229247d0b93` on 10 December).

## Absent job outputs

[VF-130](../../verification/findings.md#vf-130-a-failed-job-that-wrote-none-of-its-declared-outputs-is-counted-as-a-job-outputs-original-with-custody-missing_input) was observed on `76d884bd4061` on 11 December.
Fourteen outputs counted as missing even though the jobs recorded no output and the preview had no
blockers. The inventory gained separate receipt verification in `4e591f4dceb8` on 19 December.
The count changed in `460fc620a16f`, integrated as `0900dc46c241` on 24 December, the closure date.

`llm-dlc/tools/test_writer_publication.py::Transfers.test_a_source_only_job_needs_verified_evidence_of_the_same_empty_failure`
ran with the historical `originals` function. The comparison supplied a frozen commit and
verification states in an isolated temporary database. It used the receipt query, compressed
fixture bytes and inventory code. No remote transfer or release was needed.

| Inventory observation | `edaceecc8853` (259 ms) | `460fc620a16f` (276 ms) |
|---|---|---|
| Matching empty failure | Recorded absent | Recorded absent |
| Verified result with the wrong attempt ID | Open, unexplained missing input | Open, unexplained missing input |
| Count of outputs | Two missing | One never produced, one missing |

Both archive rows kept `missing_input`. Only the matching result supplied a reusable receipt.
Damaging that result left both rows open, with a reason for each and no absence receipt.

The original observation held failed jobs and one that ran out of memory. The table above has only a
failed job whose result the archive holds. The quick check
`llm-dlc/tools/test_artifacts.py::EmptyFailures.test_a_promotion_counts_an_output_as_never_produced_only_by_that_attempts_own_failure`
adds the missing cases in a temporary archive, with verification states set by hand. It covers both failures,
for a result in the promoted commits and for one in the archive, and thirteen gaps that must stay
unexplained. With `originals` and `_failed_attempt` of `edaceecc8853` every row was right and the count
still said 17 missing (54.3 ms). With those of `460fc620a16f` it said four never produced and 13 missing (38.6 ms).

## Pairs catch-up

`factory/operational/test_pairs_store.py::Publication.test_follow_services_pairs_between_writer_transitions`
ran with each historical `follow.ingest`. The invented reader took one second. Each backlog
advanced one event per second for 50 seconds. Both paths reported failures separately.

| Follower | Writer | Briefing | One-shot |
|---|---|---|---|
| `1a056a778ef8` (47 ms) | One version | One version | One observation |
| `751d751cd0f7` (19 ms) | Four versions | One version | One observation |
| `76d0796e27d7` (20 ms) | Four versions | Four versions | One observation |

The second publication was visible at second 16. The next two arrived by seconds 31 and 46.
The [earlier independent reads](pairs-provider-mat-3-results.md#a-busy-writer) checked availability
at 41 and 50 seconds. The changes reached the line through `398427ae21` on 25 December.

This clock measures progress between events. A single blocked operation may still interrupt
publication. The [separate rehearsal](../../factory/operational/pairs.md#rehearse-with-invented-data)
distinguishes startup from two scheduled starts under load. No live measurement is claimed here.

## Withdrawal during preparation

`llm-dlc/tools/test_capture_store.py::Cuts.test_full_render_rechecks_before_writing_or_caching`
ran with the historical `trace_publisher` module. The [original observation](age-5-results.md#withdrawal-during-rendering)
withdrew during a read. This test withdraws during metrics calculation or summary formatting,
with an earlier page and cache entry already present.

At `60532d27d239` (9.4 ms), both renderers attempted a write after parent withdrawal and
both omitted the child withdrawal marker. The two healthy controls passed. At `36ee549d3eaf`
(5.2 ms) all six cases passed. Parent withdrawal made no write and preserved the page and cache.
Child withdrawal replaced both with the changed view. Unchanged inputs produced fresh output
without a withdrawal marker. The fix reached the line through `74d2bf0696` on 25 December.

## Quick tests left out on a busy host

The complete review test takes 23 to 32 ms by itself. When this round was reviewed, its last three times
were 0.565, 0.611 and 0.48 s, because each of the three tests in that file carries a third of an import that
was slow under load. The quick run leaves out a test whose three times all exceed 0.2 s, and a test left out
gets no new time. It ran again only because this round changed its text, took 0.062 s and is back for now.
Among the tests left out today, 28 were once recorded at less than 0.1 s. This is
[recorded](../regressions/esc-c31b58c80e764430acb5762472fd30e8.json) and not repaired in this round.

## Planted faults

Each of 37 faults was planted alone in an exported copy, 9 around the queued review, 19 in the inventory, 5 in
the renderers and 4 in the follower. The quick guards noticed all 37. The three of them that existed before
notice 11.
