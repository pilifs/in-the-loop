# Watcher Multi-Parent Landing Topology Study (Q170)

- **Handoff:** `advisor/watcher-topology` · Edition 1
- **Base revision:** `1fa29ed1da80d02498c9d7a94112c11c6bb689f0`
- **Artifacts:** [`run_study.py`](run_study.py), [`check_topology.py`](check_topology.py), [`results.json`](results.json)
- **Production code, history schemas, and live dark-run state:** Unchanged (`0` production files modified)

## Recommendation

**Retain the current two-parent single-head writer (`Watcher-runner keeps single-revision admission`). Do not implement multi-parent landings.**

1. **Realistic traffic offers minimal grouping headroom.** In the 24-hour baseline ending 27 December 2026 at 12:25 UTC (`d24c42602dc8`), the writer recorded `246` first-parent commits: `43` projection render commits and `203` producer admissions (`114` merges and `89` direct admissions), or **1 merge every `12.6` minutes** (`757.89 s` mean interval) and **`0.212` render commits per producer admission**. `metrics` already coalesces over a 30-minute window (`METRICS_WINDOW = 1800 s` in [`writer_projections.py`](../../../llm-dlc/tools/writer_projections.py)).
2. **Simpler maintenance coalescing (Arm 2) captures all projection render savings without changing Git topology.** On an overlapping 3-head burst (`S03`), coalescing pending immediate `ProjectionRequested` deliveries (`finding-numbers`, `test-costs`, `script-inventory`, `candidate-page`) via the existing `ledger.cover` + multi-revision `because` pattern cuts renderer invocations from **`12` to `4`** (`-66.7%`), disk bytes written from **`1.68 MB` to `0.67 MB`** (`-60.1%`), and warm CPU from **`10.563 s` to `5.883 s`** (`-44.3%`), while keeping standard two-parent merges and 100% compatibility with every existing reader. Arm 3 (`4` renders) achieves **zero additional renderer reduction** beyond Arm 2. Across a modeled 24-hour day (`114` merges), Arm 3 saves only **`17.33 CPU s`** (`0.0201%` of one CPU core-day, `63.8 s` wall) over Arm 2 under realistic burst clustering, and **`55.78 CPU s`** (`0.0646%` of one core-day) even under synthetic stress bursts.
3. **Multi-parent admission degrades tail/isolation behavior on conflicts and combined-only failures.** When one member in a 3-head batch triggers a semantic failure visible only after combining changes (`S13`, zero Git textual conflicts), Arm 3 pays **`11.557 s` wall / `5.189 CPU s` / `8` combined gate checks / `1` batch rebuild** and delays the first clean sibling's admission to **`11,168.9 ms`**, whereas sequential Arm 2 admits the first clean head in **`1,732.7 ms`** (`6.4×` lower first-member latency) and finishes the whole batch in **`5.944 s` wall / `3.178 CPU s` / `3` gate checks**.
4. **Equivalence across unmodified readers is disproven across six subsystems.** Empirically running unmodified repository readers against Arm 3 commits and refs demonstrates concrete incompatibilities in [`pair_evidence.py`](../../../factory/services/pair_evidence.py), Core [`integration.rs`](../../../engine/cli/src/provenance/integration.rs), [`dark_run.py`](../../../factory/services/dark_run.py) / [`dark_box.py`](../../../factory/services/dark_box.py), [`writer_gc.py`](../../../factory/services/writer_gc.py), [`trace_publication.py`](../../../llm-dlc/tools/trace_publication.py), and `jj`'s 3-way merge tool in [`merge_resolution.py`](../../../factory/landing/merge_resolution.py).

If burst projection overhead ever grows under parallel Pairs activity, **extend `ledger.cover` coalescing in [`writer_projections.py`](../../../llm-dlc/tools/writer_projections.py) to immediate projections (Arm 2)** rather than changing merge arity.

---

## Study Design & Isolation

Before importing or calling any repository module, [`run_study.py`](run_study.py) and [`check_topology.py`](check_topology.py) allocate a disposable scratch root under `~/.cache/in-the-loop/` (never `/tmp` and never inside the checkout), strip credential and session environment variables, and redirect `HOME`, `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`, `TMPDIR`, `ITL_ORIGINALS_HOME`, `ITL_ORIGINALS_CACHE`, `ITL_ORIGINALS_STORE` (`dir:...`), `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_NOSYSTEM=1`, and `JJ_CONFIG` into that scratch directory. Quick-test selection under isolated `XDG_CACHE_HOME` copies only `~/.cache/in-the-loop/python-case-seconds.json` and verifies `--dry-run` selects zero slow/proof tests (`TopologyStudyChecks.test_02_scratch_cache_quick_test_dry_run_has_no_slow_tests`).

Each scenario seeds one colocated `git` + `jj` repository initialized with [`Authority.initialize`](../../../factory/landing/commit_writer.py), prepares identical immutable producer commits, and forks bit-for-bit identical copies into three arms:

- **Arm 1 — Sequential one-head admissions (`arm1_sequential_baseline`):** Standard two-parent [`land_candidate`](../../../factory/landing/writer_workspace.py) / [`merge_candidate`](../../../factory/landing/writer_workspace.py) / `submit` per member, running [`writer_projections.schedule`](../../../llm-dlc/tools/writer_projections.py) and draining immediate projections after each landing.
- **Arm 2 — Sequential one-head admissions with coalesced maintenance (`arm2_sequential_coalesced`):** Identical per-member two-parent admissions, checks, `CommitLanded` receipts, `Integration` v1 metadata, and `ReviewEvidenceAvailable` / `ProjectionRequested` facts, draining immediate projections once at the end of the burst against `Authority.ref(LINE)`, passing all covered revisions in `because`, and marking superseded intermediate deliveries `covered` via `ledger.cover`.
- **Arm 3 — Disposable multi-parent prototype (`arm3_multiparent_prototype`):** Confined to study scratch folders. Places the old canonical line first and every distinct admitted producer head as an ordered direct parent (`parents = [old, h_1, ..., h_k]`) of one merge commit, folds structured inputs (`manifest.json`, `findings.md`, `queue.jsonl`, `durable-brief/v1`), isolates conflicting/failing members and their dependants (`Authority.ancestor(bad, other)`) with honest rebuild charging, and performs one atomic `Authority.transaction` writing `LINE`, `JOURNAL`, `checked/<M>`, and per-member `accepted/<key>` lookup aliases (`batch_member_lookup`).

---

## Measured Three-Arm Comparison Across Scenarios

All scenarios verify final canonical Git tree equality (`arm1_vs_arm2_final_tree_equal = True`, `arm1_vs_arm3_final_tree_equal = True`, `arm2_vs_arm3_post_landing_tree_equal = True`). Full per-member latencies and raw counters are recorded in [`results.json`](results.json).

### Throughput, Cache, and Coalescing Benchmarks (`S01`–`S04`, projections executed)

| Scenario | Cache | Arm | Wall (s) | CPU (s) | Disk Written (B) | Peak Scratch (B) | Checks | Renders | Line Commits (`adm+proj`) | Git Objs | First / Mean / Max Latency (ms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `S01_singleton` (1 head) | cold | Arm 1 | 6.198 | 2.207 | 490,089 | 426,969 | 2 | 1 | `1+1` (2) | 22 | 2,973 / 2,973 / 2,973 |
| `S01_singleton` (1 head) | cold | Arm 2 | 11.229 | 2.168 | 490,090 | 426,969 | 2 | 1 | `1+1` (2) | 22 | 5,301 / 5,301 / 5,301 |
| `S01_singleton` (1 head) | cold | Arm 3 | 7.783 | 1.706 | 489,379 | 426,969 | 2 | 1 | `1+1` (2) | 21 | 3,814 / 3,814 / 3,814 |
| `S01_singleton` (1 head) | warm | Arm 1 | 9.557 | 2.254 | 477,605 | 426,969 | 2 | 1 | `1+1` (2) | 22 | 4,822 / 4,822 / 4,822 |
| `S01_singleton` (1 head) | warm | Arm 2 | 8.872 | 2.174 | 477,584 | 426,969 | 2 | 1 | `1+1` (2) | 22 | 4,452 / 4,452 / 4,452 |
| `S01_singleton` (1 head) | warm | Arm 3 | 4.639 | 1.618 | 476,884 | 426,969 | 2 | 1 | `1+1` (2) | 21 | 1,775 / 1,775 / 1,775 |
| `S02_small_no_grouping_benefit` (2 disjoint heads) | cold | Arm 1 | 14.329 | 5.276 | 632,125 | 429,527 | 6 | 4 | `2+3` (5) | 59 | 1,799 / 6,456 / 11,114 |
| `S02_small_no_grouping_benefit` (2 disjoint heads) | cold | Arm 2 | 14.178 | 5.282 | 631,913 | 429,527 | 6 | 4 | `2+3` (5) | 59 | 1,994 / 3,676 / 5,359 |
| `S02_small_no_grouping_benefit` (2 disjoint heads) | cold | Arm 3 | 10.570 | 3.885 | 621,332 | 429,527 | 5 | 4 | `1+3` (4) | 53 | 1,618 / 1,618 / 1,618 |
| `S03_burst_3_overlapping` (3 overlapping heads) | cold | Arm 1 | 36.857 | 11.174 | 1,689,261 | 427,113 | 15 | 12 | `3+7` (10) | 167 | 2,093 / 14,280 / 25,841 |
| `S03_burst_3_overlapping` (3 overlapping heads) | cold | Arm 2 | 23.577 | 6.739 | 682,111 | 427,113 | 7 | 4 | `3+3` (6) | 91 | 2,338 / 7,107 / 12,092 |
| `S03_burst_3_overlapping` (3 overlapping heads) | cold | Arm 3 | 11.682 | 4.005 | 642,070 | 427,113 | 5 | 4 | `1+3` (4) | 67 | 2,384 / 2,384 / 2,384 |
| `S03_burst_3_overlapping` (3 overlapping heads) | warm | Arm 1 | 27.129 | 10.563 | 1,676,780 | 427,113 | 15 | 12 | `3+7` (10) | 167 | 1,855 / 12,294 / 22,072 |
| `S03_burst_3_overlapping` (3 overlapping heads) | warm | Arm 2 | 18.795 | 5.883 | 669,636 | 427,113 | 7 | 4 | `3+3` (6) | 91 | 1,299 / 3,829 / 6,583 |
| `S03_burst_3_overlapping` (3 overlapping heads) | warm | Arm 3 | 9.990 | 3.443 | 629,600 | 427,113 | 5 | 4 | `1+3` (4) | 67 | 3,017 / 3,017 / 3,017 |
| `S04_burst_6_traced` (6 traced heads + CaptureStore) | cold | Arm 1 | 26.408 | 10.881 | 3,039,234 | 427,119 | 12 | 6 | `6+6` (12) | 144 | 1,806 / 12,591 / 23,826 |
| `S04_burst_6_traced` (6 traced heads + CaptureStore) | cold | Arm 2 | 22.002 | 7.331 | 770,891 | 427,119 | 7 | 1 | `6+1` (7) | 79 | 3,818 / 12,910 / 19,662 |
| `S04_burst_6_traced` (6 traced heads + CaptureStore) | cold | Arm 3 | 6.068 | 2.052 | 680,326 | 427,119 | 2 | 1 | `1+1` (2) | 25 | 2,438 / 2,438 / 2,438 |

*Note on `S02` (no-benefit small case):* When two concurrent heads trigger disjoint projections (`finding-numbers` vs `test-costs`), neither Arm 2 nor Arm 3 saves a single renderer invocation (`4` renders across all three arms) or reduces peak scratch (`429,527 B` across all three arms).

### Topology, Reconciliation, Isolation, and Retry Scenarios (`S05`–`S14`)

| Scenario | Tested Edge Case | Dispositions (All Arms Agree) | Arm 2 Wall / CPU (s) | Arm 3 Wall / CPU (s) | Arm 3 Rebuilds / Retries | Key Observation |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `S05_dependent_and_duplicate_heads` | `[A, B (child of A), A (dup)]` | `A`: accepted, `B`: accepted, `A-dup`: accepted/deduplicated | 7.658 / 2.549 | 3.045 / 0.940 | 0 / 0 | Duplicate parent deduplicated; `[old, A, B]` tree matches sequential merge. |
| `S06_already_included_member` | Already-landed ancestor + fresh sibling | `already`: satisfied, `fresh`: accepted | 2.596 / 1.210 | 1.610 / 0.731 | 0 / 0 | Satisfied head omitted from merge parents; Arm 2 admits first head in `126 ms` vs `1,236 ms` in Arm 3. |
| `S07_staggered_branch_points` | 3 heads branched at `c0`, `c1`, `c2` | All 3 accepted | 6.018 / 3.416 | 2.243 / 0.992 | 0 / 0 | Pairwise vs common base merge produces identical tree. |
| `S08_ambiguous_merge_bases` | Criss-cross history (`2` octopus bases) | `crisscross-head`: refused | 0.480 / 0.239 | 0.425 / 0.101 | 1 / 0 | [`merge_inputs`](../../../factory/landing/writer_commit.py) refuses `len(bases) != 1` (`a private merge needs one common base`). |
| `S09_renamed_and_reverted` | `docs/old_guide.md` rename + flag revert | Both accepted | 3.700 / 1.930 | 1.870 / 0.926 | 0 / 0 | Rename and deletion/revert compose identically to sequential reference. |
| `S10_structured_rule_merges_clean` | Shared-session `CaptureStore` cuts, `findings.md`, `queue.jsonl`, `durable-brief/v1` | Both accepted; exact tree parity | 4.152 / 2.384 | 2.021 / 1.041 | 0 / 0 | Clean multi-way pre-folding matches sequential 3-way merges byte-for-byte, **only** when pre-folded before `jj` snapshots conflicts. |
| `S11_ambiguous_reconciliation_refused` | Competing `VF-001` edit, mutated base `queue.jsonl`, altered `durable-brief` definition + 1 clean sibling | 3 ambiguous refused, `clean-sibling`: accepted | 3.248 / 1.957 | 4.256 / 1.991 | 1 / 0 | Ambiguous reconciliations refused without guessing; Arm 3 pays rebuild penalty (`4.256 s` vs `3.248 s`). |
| `S12_conflict_and_dependant_isolation` | Clean `c1`, authored conflict `c2`, dependant `c3`, generated `scripts.md` conflict `c4` | `c1`: accepted, `c2`: refused, `c3`: isolated-dependant, `c4`: accepted | 5.467 / 3.040 | 6.476 / 3.216 | 1 / 0 | Generated conflict auto-resolved; `c2` and dependant `c3` isolated; Arm 3 writes `998.6 KB` vs `525.0 KB` (`+90%`) and delays `c1` from `1,864 ms` to `5,990 ms` (`3.2×` slower). |
| `S13_combined_only_interaction` | `H1` renames `parse_entry_v1 -> v2`, `H2` adds caller of `v1`, `H3` clean (zero Git conflicts) | `H1`: accepted, `H2`: blocked/refused, `H3`: accepted | 5.944 / 3.178 | 11.557 / 5.189 | 1 / 0 | Combined failure invisible per-head; Arm 3 runs `8` gate checks vs `3`, takes **`1.94×` wall / `1.63×` CPU**, and delays `H1` from `1,733 ms` to `11,169 ms` (`6.4×` slower). |
| `S14_changed_base_rerun` | Concurrent `LINE` advance mid-admission (`stale` retry) | Both accepted after rerun | 11.457 / 4.003 | 7.614 / 2.624 | 0 / 1 | Both arms discard stale candidate and rebuild cleanly on new `LINE`. |

**Deterministic ordering (`deterministicOrdering` in [`results.json`](results.json)):** Permuted arrival orders `[alpha, beta]` vs `[beta, alpha]` produce identical parent lists and tree SHA (`863a07c1345003236b11e506847f1a0893eef63e`) when canonically sorted, whereas unsorted tie-breaking on equal-timestamp `queue.jsonl` entries yields a different tree (`c323d94831d12fb260ea902abef9a94cfd57c109`).

---

## Reader, Provenance, Dark-Run, Retention, and Recovery Audit (`S16`)

Running the **unmodified** repository readers and operational tools against Arm 2 (two-parent sequential) and Arm 3 (three-parent batch merge `[old, h1, h2]`) establishes the following compatibility matrix:

| Subsystem / Reader | Arm 1 & Arm 2 (2-Parent) | Arm 3 (Multi-Parent Prototype) | Concrete Evidence from Unmodified Code |
| --- | --- | --- | --- |
| **Git Tree & Changed-Test Coverage** (`Authority.changes`) | Pass (`5` changed paths) | Pass (`5` changed paths, identical tree) | Tree and `diff --name-only` from batch base match sequential reference on clean bursts. |
| **Direct Pairs Receipts** ([`pair_evidence.py:inclusion`](../../../factory/services/pair_evidence.py)) | **Pass** (`h1: accepted`, `h2: accepted`) | **Fail** (`indirect` without member aliases; `unknown` with member aliases) | Without `accepted/<key("land-candidate/"+h_i)>`, ancestry alone yields `"indirect"`. With aliases pointing to one batch descriptor, [`Authority.receipt`](../../../factory/landing/commit_writer.py) raises `WriterError("receipt does not include this submission")` because `review_aliases` only allows `review-batch/*`. |
| **Core Provenance & Collaboration** ([`integration.rs`](../../../engine/cli/src/provenance/integration.rs), `itl why REV --json=v2`, `--collaboration`) | **Pass** (`verifiedIntegrationRecords: 1`, `parentCount: 2`) | **Fail** (`verifiedIntegrationRecords: 0`, `parentCount: 3`) | `Integration` v1 (`#[serde(deny_unknown_fields)]`) stores a single scalar `incoming: Oid`, and `Integration::checked` rejects any generated merge whose ancestry slice is not `[left, right]`. |
| **Trace Custody** (`CaptureStore`, [`writer_checks.py`](../../../factory/landing/writer_checks.py)) | **Pass** (`2` bindings, all cuts restorable) | **Pass when pre-folded** (`2` bindings, all cuts restorable) | Segment verification in `Evidence.custody` works on pre-folded manifests. |
| **Trace Regeneration & `jj` Merge Tool** ([`trace_publication.py`](../../../llm-dlc/tools/trace_publication.py), [`merge_resolution.py`](../../../factory/landing/merge_resolution.py)) | **Pass** (2-sided conflicts resolved) | **Fail on `>=3`-sided conflicts** | `trace_publication.merged_manifests` returns immediately when `len(parents) != 2`. Invoking `merge_resolution._by_tool` on a 3-sided `findings.md` conflict fails in `jj` with: `The conflict at "verification/findings.md" has 3 sides. At most 2 sides are supported.` |
| **Dark-Run Feed & Invariant** ([`dark_box.py`](../../../factory/services/dark_box.py), [`dark_run.py`](../../../factory/services/dark_run.py)) | **Pass** (`3` landings, `JobReceiptObserved` matched) | **Incompatible per-member** | Emitting per-member `CommitLanded` records for one Git descriptor fails in `dark_run.answers` with `Problem: more than one CommitLanded names the same Git descriptor`. Emitting one batch `CommitLanded` preserves job-receipt detection (`20261227-121500-q170-receipt`) but drops per-member `landing/land-candidate/<sha>` items. |
| **Writer Pin Retention** ([`writer_gc.py`](../../../factory/services/writer_gc.py)) | **Pass** (`20` refs verified) | **Fail with member aliases** | `writer_gc.descriptors` raises `WriterError: unknown writer ref ownership: refs/itl/writer/v1/accepted/...` for per-member alias refs outside `review_aliases`. |
| **Paused Backup, Restore & Cut-Off Step Recovery** ([`writer_recovery.py`](../../../factory/services/writer_recovery.py), [`commit_writer.py:settle_step`](../../../factory/landing/commit_writer.py)) | **Pass** (`restored-paused`, tip & cuts verified; `0/2/4` cut-off steps settled with `0` leftover locks) | **Pass** (`restored-paused`, tip & cuts verified; `step.json` settles additional alias refs) | `writer_recovery.backup` / `restore` bundle all `refs/itl/writer/v1/*` refs agnostically, and `settle_step` repairs partial ref transactions at the cost of `k` extra lock files per step. |

---

## Pre-Existing Second-Parent Job Announcement Gap (`Q130`, `S15`)

Measured independently without modifying [`jobs/pipeline.py`](../../../jobs/pipeline.py):

- **Root cause:** `announced_jobs` in [`jobs/pipeline.py`](../../../jobs/pipeline.py) invokes:
  `git diff-tree --no-commit-id --name-only -r --diff-filter=AM <rev> -- verification/jobs/`
  without `-m --first-parent` (or explicit `<before> <after>` endpoints). By default, `git diff-tree <rev>` produces **empty output on any merge commit (`parents >= 2`)**.
- **Measured comparison against independent expected list (`git diff-tree -r --name-only --diff-filter=AM <before> <after> -- verification/jobs/`):**
  - **Fast-forward control (`1` parent):** Expected `["20261227-120000-q170-second-parent"]`, `announced_jobs` returned `["20261227-120000-q170-second-parent"]` (`0` missed).
  - **Two-parent merge (Arm 1 & Arm 2, `2` parents, job on parent 2):** Job file is present in landed tree, expected `["20261227-120000-q170-second-parent"]`, `announced_jobs` returned **`[]`** (**`1` missed**).
  - **Multi-parent merge (Arm 3, `3` parents, job on parent 3):** Job file is present in landed tree, expected `["20261227-120000-q170-second-parent"]`, `announced_jobs` returned **`[]`** (**`1` missed**).
- **Operational impact:** The runner still discovers the committed job file on disk during periodic queue rescans, but [`job_times.py`](../../../jobs/job_times.py) records no `announced` timestamp (`writtenToAnnounced` and `announcedToSeen` remain `unknown`), matching `Q130` and [`jobs/README.md`](../../../jobs/README.md).

---

## Measured vs. Modeled vs. Unavailable Quantities & Stand-Ins

- **Measured directly on isolated colocated `git` + `jj` checkouts:** Wall elapsed time (`perf_counter`), Python + child subprocess CPU (`RUSAGE_SELF` + `RUSAGE_CHILDREN`), filesystem bytes written across repository + state + originals + writer scratch workspaces before deletion, parent `/proc/self/io` `wchar` bytes, exact peak writer scratch bytes (`places.scratch` instrumentation), peak RSS, `Evidence.evaluate` check counts, combined semantic gate counts, renderer execution vs. `covered` counts, canonical admission & projection commits, created Git objects, stale-base retries, conflict-isolation rebuilds, and per-member admission latencies (`first`, `mean`, `p50`, `max`) across cold and warm caches.
- **Modeled from measured unit/burst arms and the frozen 24h baseline (`d24c42602dc8`):** 24-hour cumulative CPU, wall time, and render counts across realistic (`84` singletons, `9` clean 2-bursts, `2` clean 3-bursts, `2` conflicted/interaction 3-bursts = `114` merges) and stress (`30` singletons, `15` clean 2-bursts, `6` clean 3-bursts, `4` clean 6-bursts, `4` conflicted 3-bursts = `114` merges) arrival mixes (`workloadModel24h` in [`results.json`](results.json)).
- **Unavailable under offline/POSIX constraints:** Per-child kernel block-layer `write_bytes` after child exit (POSIX `wait4`/`getrusage` omits per-child storage byte counters; exact directory + scratch file bytes written are measured instead) and live production inter-arrival timestamps (excluded by offline-only isolation rules).
- **Stand-ins & open integration checks:** The disposable template checkout seeds a 1-test Python/Rust stand-in inventory with a minimal `test-cost-baseline/v1` `baseline.json.gz` and a local directory archive (`ITL_ORIGINALS_STORE=dir:...`) so real `test_costs.py estimate`, `script_inventory.py`, `finding_numbers.py`, `review_candidates.py`, `durable_brief.py`, `CaptureStore`, `Archive`, `dark_box`, and `itl` run offline without scanning the full repository tree or touching R2. Full-repository timing of Arm 2 immediate-projection coalescing and a separate one-line `-m --first-parent` fix for Q130 in [`jobs/pipeline.py`](../../../jobs/pipeline.py) remain open follow-up items outside this study.

---

## Versioned Contracts Required Before Any Future Multi-Parent Change

Should traffic ever grow by orders of magnitude and motivate revisiting multi-parent admission, six versioned contracts and coordinated rollouts would have to precede implementation:

1. **Writer & Landing-Record Schema (`itl-commit-writer/v2`, `itl-landing-record/v2`, `.itl/events/landings.toml`):** Generalize `review_aliases` to signed `batchMembers` attestations so `Authority.receipt("land-candidate/<sha>")` projects a member-specific view from a shared batch descriptor.
2. **Pairs Inclusion Contract ([`pair_evidence.py`](../../../factory/services/pair_evidence.py)):** Update `inclusion()` to validate member attestations inside a v2 batch receipt where `candidate` is the batch merge and `incoming` is one verified parent entry.
3. **Core Provenance Schema (`Integration` v2 in [`integration.rs`](../../../engine/cli/src/provenance/integration.rs), `timeline.rs`, `index.rs`):** Replace scalar `incoming: Oid` and the 2-parent `[left, right]` check in `Integration::checked` with ordered `incoming: Vec<Oid>` + per-parent resolution chains, shipping the updated `itl` binary before any v2 writer activation.
4. **Dark-Run Feed & Comparison Form (`FORM` `4 -> 5` in [`dark_box.py`](../../../factory/services/dark_box.py) and [`dark_run.py`](../../../factory/services/dark_run.py)):** Support 1-to-many member dispositions per Git descriptor without violating descriptor uniqueness.
5. **Writer GC Ownership ([`writer_gc.py`](../../../factory/services/writer_gc.py)):** Teach `descriptors()` to account for `accepted/<key>` member aliases generated by v2 batch landings.
6. **Multi-Sided Merge & Trace Regeneration ([`trace_publication.py`](../../../llm-dlc/tools/trace_publication.py), [`merge_resolution.py`](../../../factory/landing/merge_resolution.py)):** Lift `len(parents) != 2` in `merged_manifests` and pre-fold all structured files in Python rather than delegating `>=3`-sided conflicts to `jj resolve --tool`.

## Reproducing

```sh
python3 verification/experiments/watcher-topology/check_topology.py -v
python3 verification/experiments/watcher-topology/run_study.py --verify-only
```
