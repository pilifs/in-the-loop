# Reusing verified workspace gzip bytes across policies

The production session checker now identifies the workspace gzip once across A → B → A. Policy B opens the independently held archive copy to scan it and refuses the unpublished log. Returning to A reuses its passing session verdict. Both policies give the same errors, warnings, notes, omitted-log count and publication decision as their respective full checks. [Brief](in-the-loop-trace-byte-cache-brief.md) · [Regression](../tools/test_performance.py)

## Reproduce the acceptance test

```sh
python3 llm-dlc/tools/test_performance.py WorkspaceBytes.test_a_policy_change_reuses_verified_workspace_bytes_and_checks_its_own_literal
```

One session has one JSONL line, 26 bytes including its newline. The workspace gzip and the retained ordinary copy each occupy 46 bytes on separate inodes. The manifest names the SHA-256 of the line. Only B treats the text `orchard sample` as a finding. Each invocation constructs a fresh redactor and reopens the caches. The two full-check controls use separate cache directories. A further full check runs against the warm ordinary directory.

| Pass | Workspace gzip opens | Compressed hashes | Workspace bytes inflated for identification | Archive reads for scanning | Session verdict |
|---|---:|---:|---:|---:|---|
| A, cold | 1 | 1 | 26 | 1 | Passed, eligible |
| B, same files | 0 | 0 | 0 | 1 | Refused, one `fixture-literal` error |
| A, same files | 0 | 0 | 0 | 0 | Reused, eligible |
| A, full audit of warm state | 1 | 1 | 26 | 1 | Recomputed, eligible |

Before changing the verifier, the regression failed on B and the final A. Replaying it against `217a4717e0d8` also measured two workspace opens, one compressed hash and 26 bytes inflated on **each** ordinary invocation. The archive scan reads were 1, 1 and 0, and the final A reused its verdict on both implementations. The test observes file opens, the real digest and gzip readers, archive payload reads and calls to the session checker. It checks the reported performance counters separately.

## Cache and publication controls

| Behavior | Tests in `test_performance.py` |
|---|---|
| One changed file among two, followed by removal | `Checks.test_only_the_changed_file_is_identified_again` |
| Same-size corruption under the old mtime, a good archive copy, then loss of both copies | `WorkspaceBytes.test_same_size_corruption_is_reported_beside_a_good_archive_and_missing_bytes_invalidate_the_verdict` |
| In-place rewrite preserving inode and mtime | `Checks.test_bytes_rewritten_in_place_under_their_old_time_are_not_taken_for_the_bytes_seen_before` |
| Replacement between compressed hashing and inflation | `Checks.test_a_replacement_during_identification_records_neither_file` |
| Legacy digest migration, device identity, malformed rows and verifier versions | `Checks.test_legacy_content_needs_a_fresh_device_identity`, `Checks.test_unknown_formats_and_malformed_byte_records_are_cold_misses` |
| Concurrent saves, atomic replacement and pruning | `Checks.test_stale_writers_keep_other_workspaces_snapshots_and_prefix_lengths`, `Checks.test_a_waiting_save_reads_the_previous_writers_atomic_replacement_under_the_lock`, `Checks.test_save_prunes_missing_and_replaced_stats_and_only_unreachable_content`, `AtomicWrites` |
| Two policies and an older writer saving last | `Checks.test_save_does_not_merge_another_fingerprint` |
| Full audit with a warm cache | The acceptance test above and `Checks.test_full_check_recomputes_and_saves_only_fresh_results` |
| A mismatching encoding with a plausible identity, and a source replacement as the PUT begins | `Uploads.test_a_log_whose_bytes_do_not_match_its_name_is_not_put`, `Uploads.test_the_transport_receives_the_gzip_that_was_checked` |
| Current scan and withdrawal decisions, including a resealed successor | `Uploads.test_a_log_check_scanned_is_not_scanned_again`, `Uploads.test_a_log_on_record_as_withdrawn_is_sent_by_no_upload_whatever_this_manifest_says`, `Uploads.test_a_withdrawal_of_the_log_a_log_was_sealed_again_as_stands_for_the_log_itself` |

The byte cache binds the compressed and uncompressed hashes to the same stable read. The uploader also needed to keep the verified encoding until the transport opened its source. It now supplies a private copy for the duration of each PUT, including when the rules reseal a log. [Cache contract](../specification.md#local-caches) · [Uploader](../tools/trace_uploader.py)

## Evaluation and rollout

The affected selection ran 1,511 tests in 64 suites with zero skips and a clean receipt (`python3 lib/tools/test_costs.py run --changed`, run `9f909074ef7c48e7be43a4c619e73e59`). The queued acceptance job also passed all 22 unit tests in one Python process, with zero skips or errors. Its test step took 1.0 s and peaked at 61.8 MiB. The runner took revision `f10c2a61d3bc` before the trace stamp finished. Its product, test and job files are byte-identical to `bcea6d7e00be`. The seven changed paths are generated trace metadata. The brief specifies no independent evaluator. [Job and exact selection](../../verification/jobs/2026/12/09/20261209-045531-check-workspace-gzip-reuse-across-redact-cc4b90b833ab.json) · [Collected receipt](../../verification/results/2026/12/09/20261209-045531-check-workspace-gzip-reuse-across-redact-cc4b90b833ab/result.json)

### Checked commits on 9 December 2026

These were consecutive checked commits in the domain workspace. Both examined 987 sessions. The first established fresh file identities, could reuse compatible legacy gzip records and used a new scan fingerprint. The second incorporated the receipt and updated manifests. Wall times include the policy work each commit needed. The one-log replay above isolates the cost of identifying unchanged bytes.

| Checked commit | Session verdicts reused | Workspace byte verifications | Workspace bytes inflated for identification | Archive byte verifications | Check wall | Commit wall |
|---|---:|---:|---:|---:|---:|---:|
| First use, `bcea6d7e00be` | 0 | 8,297 | 292,752,558 | 0 | 217.14 s | 486.9 s |
| Warm receipt merge, `cf6c940ee45a` | 983 | 4 | 6,449,774 | 0 | 9.62 s | 34.6 s |

The records are available through `python3 llm-dlc/tools/sync.py perf 10 commit` at 05:18:08 and 05:26:27 UTC. The first check reported one older trace binding missing from the workspace manifest. The collector commit `4ba433939772` supplied its manifest and the acceptance receipt. The merged tree passed all 1,511 affected tests again (run `76153d83dcec4799a907c4b9a42e3e2a`) and its checked commit reported zero errors.

Seven warnings remain for review. Five historical sessions each have one model call without a model name, costed at $0. Two source proposals await a decision for `https://ajax.googleapis.com/ajax/` and `https://services.gradle.org/distributions-snapshots/`. The proposals are listed by `python3 jobs/pipeline.py sources`.
