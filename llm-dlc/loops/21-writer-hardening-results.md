# Brief 21 · Local commit writer hardening

The private line starts at `6785e8560b9732e10098cf776308a0bae0285bc0`. The watcher owns product review,
admission, the landed SHA and verification of the first live deliveries. Both findings remain open for those checks.
The controls below use disposable local writers, synthetic provider input and local stand-ins. The rehearsals left live
maintenance, queue state, publication decisions and remote refs untouched. The normal private commits record their own prepared attempts.

[Architecture](../../ARCHITECTURE.md#which-record-answers-which-question) ·
[Writer contract](../specification.md#local-commit-writer) ·
[Collected inputs](../../jobs/README.md#collected-inputs-in-a-private-workspace) ·
[Findings register](../../verification/findings.md)

## Prepared revisions and verification

Each row names a prepared jj change and its immutable Git revision. Each passed
`python3 lib/tools/test_costs.py run --changed` with parallel Python workers and
`python3 lib/tools/test_costs.py lint`. The counts refer to the final frozen selection per slice,
with zero retries. Cargo reported 19 ignored tests in the third selection. They are excluded
from the executed count. The Python suites reported zero skips. The selections overlap. There were no queued jobs or proof attempts.
The Lean control exercises the verifier's receipt reader with synthetic diagnostics and guards against
a second kernel invocation.

| Slice | jj change | Prepared Git revision | Changed suites | Executed tests | Test run |
| --- | --- | --- | ---: | ---: | --- |
| 1 · Merges | `qquvuuwqutrrmtzmsnvtrwmprowqmrpn` | `6b5411d9c1d2407b39a65368398289f5ba16a560` | 133 | 2,455 | `38bb5a4c3235499684db2d8b556f1d1f` |
| 2 · Deliveries and review | `kuquwxsmoxqqzqyvlpzzvwmyypskzsrq` | `1428189aa8c072dac40e8560eb0a85b42e4c7417` | 137 | 2,488 | `31be0a344bd54ce2aaa7416ae3334b5b` |
| 3 · Private workflow | `zmxnupsvvoupuxyyvnksqlwylnqzzxrp` | `48587664675fe24925853bcf84835e5011d0df5f` | 208 | 3,507 | `852fe13de0f74744a4eb170beff57e22` |
| 4 · Hygiene | `tomlmuykommznwvmsxpnwxlnxooxwklx` | `cb412dd25514297974e77444a7927f24f5b3a8f3` | 147 | 2,556 | `a9fbd1c126574e3da7c634b51b3cefca` |

An early run overlapped edits and a viewer fixture encountered a transient repository marker
in shared temporary storage. The clean selections used dedicated disk scratch. The queue ownership
test caught a direct lifecycle write during development. The queue store now publishes the reservation.
The private check fixture also needed its own loop-summary and session-note directories. A Rust stand-in failed to start once and passed on retry. The final gate used three Rust binaries at a time with four test threads. A delayed-setup
test exposed a claim disappearing between directory listing and receipt lookup. The [view control](../../jobs/test_view.py)
covers that race, with separate refusals for an unreadable claim and a broken link.

## Workstream evidence

| Workstream | Before | Private result and control |
| --- | --- | --- |
| 1 · [Producer merges](../tools/test_writer_merges.py) | VF-131 recorded 29 of 36 bindings after a conflicted rebase. A moving tip required manual preparation. | The simulation of stale attempt `0ae52679` joined 359 and 360 bindings into all 361 distinct digests. A separate two-parent producer survived one simulated projection advance. The successor linked to the stale attempt and replay returned the same descriptor. The conflicted index and synthetic captures landed with zero integrity errors. Competing edits to a heading stopped while separate additions both survived. |
| 2 · [Operator deliveries](../tools/test_writer_backlog.py) | 58 pending deliveries and 19 recorded commands in the reported backlog. | The rehearsal retired 24 review intakes, 14 launches, 10 wakes and 10 polls plus 19 provably obsolete commands. Six controls remained. The settled cursor stopped before the live lease. Repetition changed nothing, with zero launches and attention events. A separate setup, domain, review and landing sequence settled 3 launches, 3 wakes, 3 polls, 1 intake and 1 review. All 11 had receipts, with zero recorded commands remaining. |
| 3 · [Review and finish](../tools/test_writer_gates.py) | Bare finishes had no run, a failed checkpoint could consume the finish and a rewritten private SHA could lose its owner. | A bare setup finish selected the stopped run. Checkpoint failure and stale journal recovery used one landing, one successful checkpoint and one cleanup. The next leg after handover received a fresh finish. A lost checkout refresh recovered with the same admission descriptor. A mismatched launch and held loop lock prevented dead-PID reconciliation. Describe, rebase and squash retained the review gate. An independent change from the same base landed. |
| 4 · [Private exports](../tools/test_writer_staging.py) and [delayed projections](../tools/test_writer_private.py) | Two reviews awaited manual publication. A second comparison repeated the kernel. Private results needed a merge. | A downstream export read the admitted receipt and preserved 5 conflicting files, reconstructing 4 outputs from diffs and 1 from retained bytes. Maintenance published two comparisons, with 0 kernel calls for reuse. Four rapid input commits produced 1 metrics render and 3 covered receipts. Batch timing controls checked 45 seconds of quiet and 120 seconds maximum age, including immediate resolution handling. |
| 5 · [Retention](../tools/test_writer_gc.py) and [capture](../tools/test_capture_store.py) | A paused fixture had 28 writer refs and a 6,511-byte Git bundle. Baseline warm capture median was 1.0171 seconds. | Explicit zero-day retention left 23 refs and a 5,347-byte bundle in the measured fixture. Warm median fell to 0.3196 seconds. [Cutover tests](../tools/test_writer_cutover.py) held a shared-memory reader open, then verified retirement of the orphan bytes after close. Undated result attention ignored a nested result name. Regenerating the summary preserved the measured gzip size. |

### Capture workload and limits

A synthetic Codex standing session contained 1,600 turns, 12,802 records and 74,341,497 source bytes.
Three appends added 303 bytes and two records each. The baseline took 1.0171, 1.0424 and 0.9414 seconds.
The incremental reader took 0.3196, 0.3305 and 0.3132 seconds with plain bytes returned. It normalized
and redacted two records per append. All four successive redacted log digests matched between versions.
The full reader on the new code took 6.0587 seconds on the final input and produced the same bytes and
cut ID as incremental capture. A normalizer version change can change descriptor IDs across versions.

| Warm component | Median ms |
| --- | ---: |
| Source read | 9.09 |
| Source hash | 31.18 |
| Verify retained records | 200.93 |
| Normalize suffix | 0.574 |
| Redact suffix | 0.412 |

The final 67,661,810-byte public log has SHA-256
`2533bd1dd5fab9ca15255d4aa6dce7e65318f9e0eeeada2dc14d70fc54185274`.
Its cut ID is `717062e038a2f48f791a0e80e914778220180330b799b26987ce0f4157839edb`.
The full-prefix read, digest and segment verification remain linear. These are capture timings.
The three-second target for an entire live standing-session commit remains unmeasured. Tests cover
partial UTF-8, pending provider records, truncation, replacement, restored timestamps after a same-size
interior edit, changed policy, damaged parser state and corrupted retained segments. An additional
synthetic differential run compared 1,800 Codex and 1,800 Antigravity append boundaries with full parsing.

### Retention and recovery

Preview left the fixture files, refs and backup destination unchanged. Prepared pins fell from 3 to 1
and each of the attempt, submission and candidate groups from 6 to 5. Both accepted refs and the checked
ref remained. Before and after backups passed verification. An empty writer restored the retained receipts,
recorded and blocked attempts and canonical line without the abandoned commit. Replaying after an interrupted acknowledgement
returned the original receipt. A changed alias or new outstanding delivery stopped collection. Historical
descriptors lack a trustworthy creation time, so the default seven days start on first observed eligibility.
The operator decides when to pause and apply. Physical object expiry stays with Git and jj.

## Finding disposition

| Item | Evidence and remaining check |
| --- | --- |
| VF-131 1–2 | The earlier live pilot recorded size recovery. Merge rendering now uses archive measurements too. Writer, merge and archive scratch use disk or host cache. All 18 merge, admission and retention tests passed under a Python audit hook. It observed 3,981 write-related path events across five interpreters and zero under `/tmp`. This measurement excludes native subprocess internals. |
| VF-131 3 | Each private commit printed `prepared` and `awaiting canonical admission and integrity checks`. The watcher supplies the final admission receipt. |
| VF-131 4 | The register records the earlier maintenance pilot. The isolated lifecycle and burst tests above cover automatic work. The release operator retains the site consumer. |
| VF-131 5 | The prior batching fix remains in use. The warm-prefix benchmark and corruption controls above cover incremental work. |
| VF-131 6 | Private preparation reports pending integrity. The disposable writer's acceptance includes an integrity count of zero errors. The watcher still needs to check the first live admission. |
| VF-131 7 | [Regeneration](../tools/test_workspaces.py), [merge rules](../tools/test_merge_resolution.py) and the 361-binding control preserve cut-only entries. Missing bindings, failed custody and contradictory metadata still block. |
| VF-131 8 | [Review phase](../tools/test_review_phase.py) and the rewrite controls exercise private continuation, launch recovery and scoped landing. The watcher owns the first live review. |
| VF-131 9a–b | Nested outputs are excluded by the shared layout reader. [Review tests](../tools/test_writer_review.py) and the synthetic backlog cover delayed registrations, maintenance and receipt-based closure. Historical live rows have not been touched. |
| VF-131 10 | Projection races, failed checkout refresh and independent journal retry are exercised above. The control modeled the separate Spring-01 phase receipt at `03f299f46eb8` and handover race `a70478ce` on isolated refs. |
| VF-131 11 | [Unblock controls](../tools/test_writer_unblock.py) replay an older controller's completion through jobs, preserve its receipt and leave the next reservation intact. Delivery leases are tested separately. |
| VF-132 1–2 | Two synthetic cases reached canonical review via maintenance. The original Codec, lz4-java and gRPC reviews still need the watcher's live verification against their project records. |
| VF-132 3 | Staged reuse checked producer generation, source, model and collector digests. The private cache corruption control rederived the proof from Git. |
| VF-132 4 | The export controls above and [staged admission tests](../../jobs/test_view.py) distinguish competing bytes and interrupted release. [Older attempts](../../jobs/test_assembly_publication.py), [runner exit](../tools/test_queue_keeping.py) and [Java 24 templates](../../jobs/test_template.py) retain their earlier controls. |
| VF-132 5 | The starting line already carried the loop guard fix. The affected review phase suite passed again inside this run. |

## Handoff and limits

The simulations used the recorded inventory counts and race ordering. They did not reuse the live
writer database or original provider material. A review continuation whose original head was rewritten
stops with an explicit recovery instruction to restore the selected ancestor or request fresh review.
The rewrite controls apply to admission independently of that recovery choice.

No operational finding is closed by this private report. The watcher records the landed revision and first
live receipts after review, including any unresolved backlog controls. No recovery or retention command
was run against the host writer.
