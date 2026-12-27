# Watcher Multi-Parent Landing Topology Study (Q170)

- **Handoff:** `advisor/watcher-topology` · Edition 1
- **Base revision:** `1fa29ed1da80d02498c9d7a94112c11c6bb689f0`
- **Artifacts:** [`run_study.py`](run_study.py), [`check_topology.py`](check_topology.py), [`results.json`](results.json)
- **Production code, history schemas, and live dark-run state:** Unchanged (`0` production files modified)

## Recommendation

**Retain the current two-parent single-head writer (`Watcher-runner keeps single-revision admission`). Do not implement multi-parent landings.**

1. **Modest 24-hour grouping headroom (qualified hypothetical burst bounds).** In the 24-hour window ending 27 December 2026 at 12:25 UTC (`d24c42602dc8`), the writer recorded `246` first-parent commits, `114` merges, and `43` render commits (`203` non-render first-parent commits, `757.89 s` / `12.6 min` mean interval between merges). `metrics` already coalesces over a 30-minute window (`METRICS_WINDOW = 1800 s` in [`writer_projections.py`](../../../llm-dlc/tools/writer_projections.py)). Because aggregate 24-hour totals alone cannot prove exact inter-arrival burst clustering or that every non-render commit was a distinct external producer admission, [`results.json`](results.json) models explicit **hypothetical** low-clustering and high-burst sensitivity mixes over `114` merges: Arm 3 saves only **`7.966 CPU s`** (`0.0092%` of one CPU core-day, `10.768 s` wall) over Arm 2 in the low-clustering mix, and **`27.515 CPU s`** (`0.0318%` of one core-day, `36.223 s` wall) even in the high-burst mix.
2. **Simpler maintenance coalescing (Arm 2) captures all burst projection render savings without changing Git topology.** On an overlapping 3-head `script-inventory` burst (`S03`), coalescing pending immediate `ProjectionRequested` deliveries and intermediate integration-checkout refreshes via `ledger.cover` + multi-revision `because` cuts render executions from **`3` to `1`** (`-66.7%`), causal projection commits from `3` (`because` counts `[1, 1, 1]`) to `1` (`[3]`), net footprint + scratch bytes from **`2.21 MB` to `0.84 MB`** (`-62.1%`), and cold CPU from **`3.471 s` to `2.226 s`** (`-35.9%`), while remaining compatible with all existing readers audited in `S16`. Arm 3 (`1` render, `because` count `[1]`) achieves **zero additional renderer reduction** beyond Arm 2.
3. **Multi-parent admission worsens isolation cost and first-member latency on conflicts and combined-only failures.** When one member in a 3-head batch causes a semantic break visible only after combining heads (`S13`, zero Git textual conflicts), Arm 3 pays **`4.571 s` wall / `3.324 CPU s` / `8` gate checks / `1` batch rebuild** and delays the first clean sibling's admission to **`4,290.8 ms`**, whereas sequential Arm 2 admits the first clean head in **`933.1 ms`** (`4.60×` lower first-member latency) and settles the whole batch in **`2.595 s` wall / `1.896 CPU s` / `3` gate checks**.
4. **Equivalence across unmodified readers fails across six audited subsystems (`demonstratedReaderFailures` in [`results.json`](results.json)).** Running unmodified repository code and the real `itl` CLI against Arm 3 commits and refs demonstrates concrete failures in [`pair_evidence.py`](../../../factory/services/pair_evidence.py), Core [`integration.rs`](../../../engine/cli/src/provenance/integration.rs) (`itl why`), [`test_costs.py`](../../../lib/tools/test_costs.py) (`--from` net-diff selection on touched-then-reverted inputs), [`dark_run.py`](../../../factory/services/dark_run.py) / [`dark_box.py`](../../../factory/services/dark_box.py), [`writer_gc.py`](../../../factory/services/writer_gc.py), and [`trace_publication.py`](../../../llm-dlc/tools/trace_publication.py) / `jj` 3-way merge tools in [`merge_resolution.py`](../../../factory/landing/merge_resolution.py).

If burst projection cost grows under parallel Pairs activity, **extend `ledger.cover` coalescing in [`writer_projections.py`](../../../llm-dlc/tools/writer_projections.py) to immediate projections (Arm 2)** rather than changing merge arity.

---

## Study Design, Strict Allowlist Isolation & Verified Probe Caps

Before importing or calling any repository module, [`run_study.py`](run_study.py) and [`check_topology.py`](check_topology.py) honor an existing valid `TMPDIR` (outside `/tmp` and outside the checkout) or allocate a disposable scratch root under `~/.cache/in-the-loop/`, clear `os.environ` down to a minimal safe allowlist (`PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TERM`, `TZ`, `PYTHONHASHSEED`, `Q170_KEEP_SCRATCH`), and bind `HOME`, `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`, `XDG_DATA_HOME`, `TMPDIR`, `ITL_ORIGINALS_HOME`, `ITL_ORIGINALS_CACHE`, `ITL_ORIGINALS_STORE` (`dir:...`), `ITL_TRANSFERS_HOME`, `ITL_TEST_RUNS`, `VERIFY_MACHINE_CONFIG=""`, `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_NOSYSTEM=1`, and `JJ_CONFIG` inside that scratch folder (`test_01_allowlist_isolation_and_tmpdir_honoring`). Quick-test selection under a scratch `XDG_CACHE_HOME` requires `in-the-loop/python-case-seconds.json` as the sole seeded cache file and verifies that `--dry-run` leaves `> 0.2 s` cases out via `ITL_TESTS_LEFT_OUT` (`test_02_scratch_cache_timing_file_required_and_skips_slow_rows`).

[`inspect_execution_caps`](run_study.py) strictly separates `requiredInlineProbeSettings` (`MemoryMax=4G`, `MemorySwapMax=0`, `choom -n 500`, `timeout 300`) from `observedRuntimeEnvironment` read directly from `/proc/self/cgroup`, `/sys/fs/cgroup/.../memory.{max,swap.max,peak}`, and `/proc/self/oom_score_adj`. The saved [`results.json`](results.json) (`SHA-256: 8ebe5ad04e8391b2ceba24fba49a5dd4d2d7cd488ed4e9308ef36d11e39ace1e`) was recorded from pinned [`run_study.py`](run_study.py) (`4273619d2ab06bf47c6b3bc8c16183a9e8fa76aa840adfff045d1a2cc695c0fd`) and [`check_topology.py`](check_topology.py) (`ecf7467d0eee0865ee8764ab0252902da01984ced6d964b7830c485ee2dd9634`) inside a network-isolated `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300` scope (`studyElapsedSeconds = 153.754`, `cgroupMemoryMaxRaw = "4294967296"`, `cgroupMemorySwapMaxRaw = "0"`, `cgroupMemoryPeakRaw = "409780224"`, `cgroupFourGiBCapActive = true`, `oomScoreAdj = 500`).

Each scenario prepares one deterministic colocated `git` + `jj` repository and forks bit-for-bit identical copies across three arms:

- **Arm 1 — Sequential one-head admissions (`arm1_sequential_baseline`):** Standard two-parent [`land_candidate`](../../../factory/landing/writer_workspace.py), checkout `refresh`, [`writer_projections.schedule`](../../../llm-dlc/tools/writer_projections.py), and immediate projection consumption after each landing.
- **Arm 2 — Sequential one-head admissions with coalesced maintenance (`arm2_sequential_coalesced`):** Identical per-member two-parent admissions, checks, `CommitLanded` descriptors, `Integration` v1 metadata, and `ReviewEvidenceAvailable` / `ProjectionRequested` facts, coalescing intermediate integration-checkout refreshes and draining immediate projections once at the end of the burst with all covered revisions in `because` (`ledger.cover`).
- **Arm 3 — Disposable multi-parent prototype (`arm3_multiparent_prototype`):** Confined to study scratch folders. Places `old` first and every distinct admitted producer head as an ordered direct parent (`parents = [old, h_1, ..., h_k]`) of one merge commit, folds structured inputs (`manifest.json`, `findings.md`, `queue.jsonl`, `durable-brief/v1`) using stepwise maximal common ancestors (`git merge-base --independent`), isolates failing heads and dependants (`Authority.ancestor(bad, other)`) with honest rebuild charging, and commits one atomic `Authority.transaction` across `LINE`, `JOURNAL`, `checked/<M>`, batch `accepted/`, and per-member `accepted/` aliases (`batch_member_lookup`).

---

## Measured Three-Arm Comparison Across Scenarios

All 14 scenarios (`16` scenario/cache variants) match expected member dispositions (`expectedDispositionsMatched = true`), final Git trees (`arm1_vs_arm2_final_tree_equal = true`, `arm1_vs_arm3_final_tree_equal = true`), pre-projection trees (`arm2_vs_arm3_post_landing_tree_equal = true`), and published projection views (`publishedViewsEqual = true`). Canonical commits are classified directly from `JOURNAL` descriptors into `admission_commits_on_line`, `projection_commits_on_line`, `injected_interloper_commits`, and `satisfied_descriptors`.

### Throughput, Cache, and Coalescing Scenarios (`S01`–`S04`, projections executed)

| Scenario | Cache | Arm | Wall (s) | CPU (s) | Net+Scratch Proxy (B) | Peak Single Scratch (B) | Checks | Renders (`exec/att`) | Line Commits (`adm+proj`) | Causal `because` Counts | Git Objs | First / Mean / Max Member Latency (`batch_settled_ms`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| `S01_singleton` (1 head) | cold | Arm 1 | 1.922 | 1.198 | 791,672 | 650,158 | 2 | `1/1` | `1+1` | `[1]` | 23 | 859 / 859 / 859 (`1,922`) |
| `S01_singleton` (1 head) | cold | Arm 2 | 1.826 | 1.087 | 789,070 | 650,158 | 2 | `1/1` | `1+1` | `[1]` | 22 | 983 / 983 / 983 (`1,826`) |
| `S01_singleton` (1 head) | cold | Arm 3 | 1.373 | 0.894 | 790,954 | 650,158 | 2 | `1/1` | `1+1` | `[1]` | 22 | 502 / 502 / 502 (`1,373`) |
| `S01_singleton` (1 head) | warm | Arm 1 | 1.613 | 1.093 | 779,194 | 650,158 | 2 | `1/1` | `1+1` | `[1]` | 23 | 788 / 788 / 788 (`1,613`) |
| `S01_singleton` (1 head) | warm | Arm 2 | 1.618 | 1.069 | 776,581 | 650,158 | 2 | `1/1` | `1+1` | `[1]` | 22 | 845 / 845 / 845 (`1,618`) |
| `S01_singleton` (1 head) | warm | Arm 3 | 1.335 | 0.868 | 778,478 | 650,158 | 2 | `1/1` | `1+1` | `[1]` | 22 | 476 / 476 / 476 (`1,335`) |
| `S02_small_no_grouping_benefit` (2 disjoint heads) | cold | Arm 1 | 3.825 | 2.677 | 864,191 | 652,716 | 6 | `4/4` | `2+3` (`+1 sat`) | `[1, 1, 0, 1]` | 59 | 515 / 1,697 / 2,878 (`3,825`) |
| `S02_small_no_grouping_benefit` (2 disjoint heads) | cold | Arm 2 | 3.892 | 2.620 | 858,611 | 652,716 | 6 | `4/4` | `2+3` (`+1 sat`) | `[1, 1, 1, 0]` | 57 | 504 / 862 / 1,219 (`3,892`) |
| `S02_small_no_grouping_benefit` (2 disjoint heads) | cold | Arm 3 | 3.618 | 2.285 | 854,277 | 652,716 | 5 | `4/4` | `1+3` (`+1 sat`) | `[1, 1, 1, 0]` | 53 | 587 / 587 / 587 (`3,618`) |
| `S03_burst_3_overlapping` (3 `script-inventory` heads) | cold | Arm 1 | 5.191 | 3.471 | 2,208,348 | 650,215 | 6 | `3/3` | `3+3` | `[1, 1, 1]` | 69 | 960 / 2,585 / 4,260 (`5,191`) |
| `S03_burst_3_overlapping` (3 `script-inventory` heads) | cold | Arm 2 | 3.290 | 2.226 | 835,926 | 650,215 | 4 | `1/1` | `3+1` | `[3]` | 40 | 887 / 1,723 / 2,552 (`3,290`) |
| `S03_burst_3_overlapping` (3 `script-inventory` heads) | cold | Arm 3 | 1.565 | 1.011 | 798,960 | 650,215 | 2 | `1/1` | `1+1` | `[1]` | 23 | 630 / 630 / 630 (`1,565`) |
| `S03_burst_3_overlapping` (3 `script-inventory` heads) | warm | Arm 1 | 5.815 | 3.346 | 2,195,883 | 650,215 | 6 | `3/3` | `3+3` | `[1, 1, 1]` | 69 | 843 / 2,812 / 4,981 (`5,815`) |
| `S03_burst_3_overlapping` (3 `script-inventory` heads) | warm | Arm 2 | 3.112 | 2.251 | 823,421 | 650,215 | 4 | `1/1` | `3+1` | `[3]` | 40 | 843 / 1,607 / 2,357 (`3,112`) |
| `S03_burst_3_overlapping` (3 `script-inventory` heads) | warm | Arm 3 | 1.472 | 1.029 | 786,472 | 650,215 | 2 | `1/1` | `1+1` | `[1]` | 23 | 573 / 573 / 573 (`1,472`) |
| `S04_burst_4_traced` (4 traced heads + `CaptureStore`) | cold | Arm 1 | 7.094 | 4.878 | 3,032,998 | 650,244 | 8 | `4/4` | `4+4` | `[1, 1, 1, 1]` | 98 | 857 / 3,415 / 6,099 (`7,094`) |
| `S04_burst_4_traced` (4 traced heads + `CaptureStore`) | cold | Arm 2 | 4.383 | 3.072 | 954,824 | 650,244 | 5 | `1/1` | `4+1` | `[4]` | 55 | 1,012 / 2,253 / 3,539 (`4,383`) |
| `S04_burst_4_traced` (4 traced heads + `CaptureStore`) | cold | Arm 3 | 1.883 | 1.082 | 899,331 | 650,244 | 2 | `1/1` | `1+1` | `[1]` | 25 | 826 / 826 / 826 (`1,883`) |

*Note on `S02` (no-benefit small case):* When two concurrent heads trigger disjoint projections (`finding-numbers`/`candidate-page` vs `test-costs`), neither Arm 2 nor Arm 3 saves any renderer invocations (`4` executed across all three arms) or reduces peak scratch (`652,716 B`).

### Topology, Reconciliation, Isolation, and Retry Scenarios (`S05`–`S14`)

| Scenario | Tested Edge Case | Dispositions | Arm 2 Wall / CPU (s) | Arm 3 Wall / CPU (s) | Arm 3 Rebuilds / Retries | Key Observation |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `S05_dependent_and_duplicate_heads` | `[A, B (child of A), A (dup)]` | `A`: accepted, `B`: accepted, `A-dup`: `reused-prior-receipt` (Arm 1/2) / `deduplicated-in-batch` (Arm 3) | 2.698 / 1.348 | 1.396 / 0.519 | 0 / 0 | Prior-receipt hit excluded from fresh latency; exact ordered Arm 3 merge parents `[old, A, B]` verified. |
| `S06_already_included_member` | Ancestor on `LINE` without direct receipt + fresh sibling | `already-on-line`: `satisfied`, `fresh-head`: `accepted` | 1.613 / 1.182 | 0.972 / 0.557 | 0 / 0 | Exercises genuine `SubmissionSatisfied` (`sat=1` in Arm 1/2); Arm 3 merge parents `[old, fresh]` omit already-included ancestor; Arm 2 first latency `389 ms` vs `748 ms` in Arm 3. |
| `S07_staggered_branch_points` | 3 heads branched at `c0`, `c1`, `c2` | All 3 `accepted` | 2.672 / 1.811 | 0.859 / 0.625 | 0 / 0 | Stepwise LCA folding produces identical tree across staggered branch bases. |
| `S08_ambiguous_merge_bases` | Criss-cross history (`2` octopus bases) | `crisscross-head`: `refused` | 0.302 / 0.243 | 0.315 / 0.156 | 1 / 0 | [`merge_inputs`](../../../factory/landing/writer_commit.py) refuses `len(bases) != 1`. |
| `S09_renamed_and_reverted` | `docs/old_guide.md -> new_guide.md` + flag revert | Both `accepted` | 1.845 / 1.333 | 1.069 / 0.634 | 0 / 0 | Rename and revert compose identically to sequential reference. |
| `S10_structured_rule_merges_clean` | Shared-session `CaptureStore` cuts, `findings.md`, `queue.jsonl`, `durable-brief/v1` (including `old == base` two-head edits) | Both `accepted`; exact tree parity | 2.325 / 1.709 | 0.942 / 0.639 | 0 / 0 | Stepwise Python pre-folding matches sequential 3-way merges byte-for-byte (including when `old == common_base` on `queue.jsonl` and `study-brief.md`). |
| `S11_ambiguous_reconciliation_refused` | Competing `VF-001` edit, mutated base `queue.jsonl`, altered `durable-brief` definition + clean sibling | 3 ambiguous `refused`, `clean-sibling-s11`: `accepted` | 1.461 / 1.136 | 1.487 / 1.086 | 1 / 0 | Ambiguous reconciliations refused without guessing; Arm 3 incurs `2` checks + `1` rebuild vs `1` check in Arm 2. |
| `S12_conflict_and_dependant_isolation` | Clean `c1`, authored conflict `c2`, dependant `c3`, generated `verification/scripts.md` conflict `c4` | `c1`: `accepted`, `c2`: `refused`, `c3`: `isolated-dependant`, `c4`: `accepted` | 2.321 / 1.684 | 2.696 / 2.059 | 1 / 0 | Generated `scripts.md` conflict auto-resolved; `c2` + `c3` isolated; Arm 3 writes `1,536,258 B` vs `835,668 B` (`+83.8%`) and delays `c1` from `865 ms` to `2,468 ms` (`2.85×` slower). |
| `S13_combined_only_interaction` | `H1` renames `parse_entry_v1 -> v2`, `H2` adds caller of `v1`, `H3` clean (zero Git conflicts) | `H1`: `accepted`, `H2`: `blocked`/`refused`, `H3`: `accepted` | 2.595 / 1.896 | 4.571 / 3.324 | 1 / 0 | Combined semantic break invisible per-head; Arm 3 runs `8` gate checks vs `3`, takes `1.76×` wall / `1.75×` CPU, and delays `H1` from `933 ms` to `4,291 ms` (`4.60×` slower). |
| `S14_changed_base_rerun` | Concurrent `LINE` advance mid-admission (`stale` retry; interloper commit counted separately) | Both `accepted` after rerun (`adm=2` vs `1`, `interloper=1`) | 2.448 / 1.739 | 1.827 / 1.233 | 0 / 1 | Stale candidate discarded and rebuilt cleanly on moved `LINE`. |

**Deterministic ordering (`deterministicOrdering` in [`results.json`](results.json)):** Permuted arrival orders `[alpha, beta]` vs `[beta, alpha]` produce identical ordered parent lists and canonical tree SHA (`63f36508bc6a166a5d5b6bdf2a0fc0febe10cc15`) when canonically sorted, whereas unsorted tie-breaking on equal-timestamp `queue.jsonl` entries yields a different tree (`9613aa5aa1a3c7c12a03b949aa873a76241a46c7`).

---

## Reader, Selector, Provenance, Dark-Run, Retention, and Prototype Recovery Audit (`S16`)

Compatibility findings below apply specifically to the repository readers and CLI commands exercised in `audit_readers_and_subsystems` (not an unbounded claim over uninspected external consumers), separating `demonstratedReaderFailures` from `inferredRolloutRisks`:

| Audited Subsystem / Reader | Arm 1 & Arm 2 (2-Parent) | Arm 3 (Multi-Parent Prototype) | Concrete Demonstrated Behavior |
| --- | --- | --- | --- |
| **Changed-Test Coverage** ([`test_costs.py:changed_selection`](../../../lib/tools/test_costs.py)) | **Pass** (`checks/test_slice.py` selected on both touched-then-reverted and renamed dependencies) | **Fails under `--from <before>` net-endpoint diff on touched-then-reverted input** | On a renamed dependency (`dep_input.py -> dep_renamed.py`), both rename endpoints appear and both arms select `checks/test_slice.py`. When Head 1 edits `dep_input.py` and Head 2 reverts it in the same batch, sequential per-step union selects `["checks/test_slice.py"]`, whereas a batch `--from before --to merge` net diff sees `[]` and omits `checks/test_slice.py` unless diffs are unioned across all merge parents. |
| **Direct Pairs Receipts** ([`pair_evidence.py:inclusion`](../../../factory/services/pair_evidence.py)) | **Pass** (`h1: accepted`, `h2: accepted`) | **Fail** (`indirect` without member aliases; `unknown` with member aliases) | Without `accepted/<key("land-candidate/"+h_i)>`, ancestry yields `"indirect"`. With per-member aliases pointing to one shared batch descriptor, [`Authority.receipt`](../../../factory/landing/commit_writer.py) rejects the alias because `review_aliases` only permits `review-batch/*`. |
| **Core Provenance & Collaboration** ([`integration.rs`](../../../engine/cli/src/provenance/integration.rs), real `itl why REV --json=v2`, `--origins`, `--collaboration`) | **Pass** (`modeledIntegrationV1TwoParentShapePrecondition: true`; real `itl why` `verifiedIntegrationCount: 1`) | **Fail** (`modeledIntegrationV1TwoParentShapePrecondition: false`; real `itl why` `verifiedIntegrationCount: 0`, gap `"integration-unverified"`) | Attaching a v1 `Integration` record to a 3-parent generated merge causes the real `itl why --json=v2` binary (`Integration::checked`) to reject it with `"reason": "integration-unverified"`, and v1 (`#[serde(deny_unknown_fields)]`) has no field for second or later incoming heads. |
| **Trace Custody** (`CaptureStore`, [`writer_checks.py`](../../../factory/landing/writer_checks.py)) | **Pass** (`2` bindings, all cuts restorable) | **Pass when pre-folded** (`2` bindings, all cuts restorable) | Segment verification in `Evidence.custody` succeeds on pre-folded manifests. |
| **Trace Regeneration & `jj` Merge Tool** ([`trace_publication.py`](../../../llm-dlc/tools/trace_publication.py), [`merge_resolution.py`](../../../factory/landing/merge_resolution.py)) | **Pass** (2-sided conflicts resolved) | **Fail on `>=3`-sided conflicts** | `trace_publication.merged_manifests` returns `0` items when `len(parents) != 2`. Invoking `merge_resolution._by_tool` on a 3-sided `findings.md` conflict fails in `jj` with `The conflict at "verification/findings.md" has 3 sides. At most 2 sides are supported.` |
| **Dark-Run Feed & Invariant** ([`dark_box.py`](../../../factory/services/dark_box.py), [`dark_run.py`](../../../factory/services/dark_run.py)) | **Pass** (`3` landings, `JobReceiptObserved` matched) | **Incompatible per-member** | Emitting per-member `CommitLanded` records naming one shared Git descriptor raises `Problem: more than one CommitLanded names the same Git descriptor` in `dark_run.answers`. Emitting one batch `CommitLanded` preserves job-receipt detection (`20261227-121500-q170-receipt`) but omits per-member `landing/land-candidate/<sha>` items. |
| **Writer Pin Retention** ([`writer_gc.py`](../../../factory/services/writer_gc.py)) | **Pass** (`20` refs verified) | **Fail with member aliases** | `writer_gc.descriptors` raises `WriterError: unknown writer ref ownership: refs/itl/writer/v1/accepted/...` for per-member alias refs outside `review_aliases`. |
| **Paused Backup, Restore & Prototype Interrupted Transaction Recovery** ([`writer_recovery.py`](../../../factory/services/writer_recovery.py), `_admit_multiparent_atomic` + [`settle_step`](../../../factory/landing/commit_writer.py)) | **Pass** (`restored-paused`, `20` refs verified) | **Pass** (`restored-paused`, `14` refs verified; interrupted 7-ref prototype transaction settles atomically) | Interrupting `_admit_multiparent_atomic` after `0` moved refs rolls back cleanly (`member1LookupPresent: false`, `member2LookupPresent: false`, `LINE` stays at `old_tip`), and interrupting after `2` of `7` moved refs rolls forward across `LINE`, batch receipt, both member aliases, `JOURNAL`, `checked/`, and `CHAIN` with `0` leftover `.lock` files. *(Disclosure: in [`results.json`](results.json), `lineAtCandidate` records the boolean matches-expected check `(auth.ref(LINE) == cand_sha) == expected_landed`, so `true` at `refsMovedBeforeKill: 0` indicates `LINE` stayed at `old_tip != cand_sha`, and `true` at `refsMovedBeforeKill: 2` indicates `LINE == cand_sha`.)* |

**Inferred rollout risks (`inferredRolloutRisks`):** Beyond the six demonstrated failures above, adopting multi-parent landings would require coordinated cutover across external `itl` binaries (`Integration` v2), Python writer/GC readers (`itl-commit-writer/v2`), and dark-run journal `FORM` (`4 -> 5`) across standing watcher and Pairs workspaces, while exposing bursts to higher tail latency under conflict/interaction rebuilds.

---

## Pre-Existing Second-Parent Job Announcement Gap (`Q130`, `S15`)

Measured on both **flat** (`verification/jobs/20261227-120000-q170-flat-job.json`) and **date-sharded** (`verification/jobs/2026/12/27/20261227-120001-q170-sharded-job.json`) job files without modifying [`jobs/pipeline.py`](../../../jobs/pipeline.py):

- **Root cause:** `announced_jobs` in [`jobs/pipeline.py`](../../../jobs/pipeline.py) runs `git diff-tree --no-commit-id --name-only -r --diff-filter=AM <rev> -- verification/jobs/` without `-m --first-parent`. Git `diff-tree` outputs zero paths on any merge commit (`parents >= 2`).
- **Measured results against independent `<before> <after>` diff-tree expected list:**
  - **Fast-forward control (`1` parent):** Both flat and sharded jobs announced (`missedJobs = []`).
  - **Two-parent merge (Arm 1 & Arm 2, `2` parents, jobs on parent 2):** Both files present in landed tree; `announced_jobs` returned `[]` (**`2` missed:** `20261227-120000-q170-flat-job`, `20261227-120001-q170-sharded-job`).
  - **Multi-parent merge (Arm 3, `3` parents, jobs on parent 3):** Both files present in landed tree; `announced_jobs` returned `[]` (**`2` missed:** `20261227-120000-q170-flat-job`, `20261227-120001-q170-sharded-job`).

---

## Measured, Proxy, Modeled, and Unavailable Quantities & Stand-Ins

- **Measured directly:** `wall_seconds`, `batch_settled_ms`, `getrusage` `cpu_self_seconds` / `cpu_children_seconds` / `cpu_total_seconds`, study driver `/proc/self/io` `wchar` delta, `Evidence.evaluate` `verification_checks`, `combined_gate_checks`, `renderer_attempts_total` / `renderer_invocations_total` (plus executed, covered, and failed per-kind maps), descriptor-classified `admission_commits_on_line` / `projection_commits_on_line` / `injected_interloper_commits` / `satisfied_descriptors`, `projection_causal_because_counts`, `git_objects_created`, `retries`, `rebuilds`, and `per_member_admission_latency_ms`.
- **Measured proxies with explicit limitations:**
  - `net_footprint_plus_scratch_bytes`: net directory size delta across repository/state/originals plus sum of exited `places.scratch` directory sizes (does not count intermediate files unlinked inside a single subprocess).
  - `peak_single_scratch_dir_bytes`: largest single `places.scratch` directory sampled at context exit (not a concurrent multi-directory sum).
  - `cumulative_process_maxrss_kb`: `getrusage` lifetime high-water RSS across the study driver and waited children (not reset between arms; cgroup v2 peak memory for the entire run was `409,780,224 B` / `390.8 MiB`).
- **Modeled:** `modeledIntegrationV1TwoParentShapePrecondition` (`len(parents) == 2`, paired with real `itl why` CLI attribution) and `workloadModel24h` hypothetical 24-hour sensitivity mixes anchored to the `d24c42602dc8` aggregate counts.
- **Unavailable:** Per-child kernel block-write byte counters (`wait4` omits storage I/O byte totals) and live production inter-arrival timestamps / producer identities (excluded by offline isolation rules).
- **Stand-ins:** Disposable colocated `git` + `jj` template seeded with a 1-test Python/Rust stand-in inventory (`checks/test_slice.py` importing `checks/dep_input.py`), minimal `test-cost-baseline/v1` `baseline.json.gz`, and local `ITL_ORIGINALS_STORE=dir:...`.

---

## Versioned Contracts Required Before Any Future Multi-Parent Implementation

1. **Writer & Landing-Record Batch Receipts (`itl-commit-writer/v2`, `itl-landing-record/v2`, `.itl/events/landings.toml`):** Generalize `review_aliases` to signed `batchMembers` attestations so `Authority.receipt("land-candidate/<sha>")` projects a verified member receipt from one batch descriptor.
2. **Pairs Inclusion Reader ([`pair_evidence.py`](../../../factory/services/pair_evidence.py)):** Validate member entries inside v2 batch receipts instead of requiring `candidate == after` on a 1-head submission.
3. **Core Provenance `Integration` v2 ([`integration.rs`](../../../engine/cli/src/provenance/integration.rs), `timeline.rs`, `index.rs`):** Replace scalar `incoming: Oid` and 2-parent `[left, right]` checking in `Integration::checked` with ordered `incoming: Vec<Oid>` + per-parent resolution chains.
4. **Changed-Test Selector Per-Parent Union ([`test_costs.py`](../../../lib/tools/test_costs.py)):** Union per-parent diffs when selecting pre-merge tests across multi-parent batches so touched-then-reverted dependencies are not skipped.
5. **Dark-Run Feed & Comparison Form (`FORM` `4 -> 5` in [`dark_box.py`](../../../factory/services/dark_box.py), [`dark_run.py`](../../../factory/services/dark_run.py)):** Represent 1-to-many member outcomes per Git descriptor without violating descriptor uniqueness.
6. **Writer GC Ownership ([`writer_gc.py`](../../../factory/services/writer_gc.py)) & Multi-Sided Merge Tools ([`trace_publication.py`](../../../llm-dlc/tools/trace_publication.py), [`merge_resolution.py`](../../../factory/landing/merge_resolution.py)):** Account for v2 member alias refs in `descriptors()`, lift `len(parents) != 2` in `merged_manifests`, and pre-fold structured files in Python rather than invoking 2-sided `jj resolve --tool`.

---

## Reproducing Within the Inline Probe Budget & Open Pipeline Benchmark

Run inline verification checks inside the prescribed `300 s`, `4 GiB` cgroup v2 probe cap:

```sh
# Fast isolated unit & saved-record integrity suite
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 verification/experiments/watcher-topology/check_topology.py -v

# Capped quick representative slice verification (~60-90s) against saved results.json
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 verification/experiments/watcher-topology/run_study.py --quick-verify

# Full bounded 14-scenario + audit verification (~154s on quiet host; do not repeat inline if host load pushes past 300s)
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 verification/experiments/watcher-topology/run_study.py --verify-only
```

*Scope of `--verify-only`:* Although `--verify-only` re-executes `audit_readers_and_subsystems` and prints `"verified 14 scenarios and all reader/audit checks..."`, `verify_against_saved()` compares top-level metadata, `recommendation`, `deterministicOrdering`, `secondParentJobGapQ130`, and all `14` `scenarios` — it does **not** compare `readerAndSubsystemAudit` fields against the saved JSON. Maintainers re-verifying reader parity should compare `readerAndSubsystemAudit` separately (and run `check_topology.py -v`, whose `test_05` asserts the Pairs inclusion, changed-test selector, `writer_gc`, and interrupted prototype cut-off invariants directly).

**Open over-limit benchmark (not run inline; no pipeline job submitted):** The `565–610 s` durations observed during initial development came from earlier uncapped disposable draft exercises (multi-cascade 6-head bursts with working-copy `jj` fixture commits), **not** from a full-repository or production measurement. Any larger multi-cascade stress sweep or full-repository checkout timing (including full-repository timing of Arm 2 `ledger.cover` coalescing) exceeds the `300 s` inline probe budget and remains **open with no job submitted** (`python3 jobs/pipeline.py submit --purpose measurement ...`, estimated `2` CPUs, `2 GiB` RAM, `10–15 min`), alongside a separate repair brief for `Q130` in [`jobs/pipeline.py`](../../../jobs/pipeline.py).
