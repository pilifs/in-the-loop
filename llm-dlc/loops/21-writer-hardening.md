---
queue.kind: product
queue.generate: none
queue.setup: none
queue.client: codex
queue.model: gpt-6.3-astra
queue.effort: max
queue.session: new
queue.proofMode: single-parent
---

# 21 · Harden the local commit writer, producer merges, operator deliveries, and mid-run isolation

**Commission.** Close the remaining architectural, operational, and ergonomic gaps in the gen-2 local commit writer (`refs/itl/writer/v1/`, `.git/itl-writer-v1/events.sqlite`) surfaced during its first 24 hours of live operation (13–14 December 2026) across `VF-131`, `VF-132`, `main:0` (`cla-watcher`), and `main:12` (`writer-maintenance`). Deliver cut-aware manifest merging and atomic non-integration admission, eliminate orphaned operator deliveries and stuck commands, close remaining pre-landing review and `next --finished` edge cases, make mid-run private workspace workflows (result visibility, staged review publication, same-run Lean model reuse, pre-landing tests) first-class, and add ledger/ref GC and incremental capture hygiene.

**Placement and scope.** Commissioned as numbered product brief 21, authored in workspace `writer-unblock` alongside the urgent Phase 0 + Phase 1 unblock fixes for the watcher to merge and then add to the brief queue on the operator's order. This run uses `single-parent` mode with Codex Astra 6.3 (`gpt-6.3-astra`) at `max` effort on a fresh `new` session, no separate generation or setup agent, and the default `product` pre-landing review.

**Already delivered in Phase 0 + Phase 1 (do NOT duplicate; recheck on HEAD at kickoff):**
- **Setup & multi-leg private continuation + stale `"recorded"` leg supersession (`writer_runs.py`):** non-review continued phases (`setup`, `generate`, `review=none` `domain`, whole-brief) with unlanded private commits continue via `privateHead`; stale unreserved `"recorded"` commands whose `parent`/`envelope`/`continuation` changed are cancelled and superseded automatically.
- **Host-budget reservation release (`writer_runs.py`, `single_run.py`, `brief_queue.py` — closes VF-131 #11):** Brief Workflow `setup`/`generate`/`domain` reservations in `verification/.state/assembly-budget.json` are released on leg end, stop/cancel, failure before spawn, landing, `give_back`, `remove`, and `set_aside`. A lost spawn acknowledgement keeps the reservation until reconciliation. Replaying a completion cannot release the next leg’s slot.
- **Integration checkout refresh & stale retries (`writer_workspace.py`, `writer_commit.py`, `sync_commands/writer.py`, `single_run.py`, `brief_queue.py`, `queue_state.py`, `landing.py` — closes VF-131 #10):** `refresh()` handles byte/mode-identical overlaps cleanly; `writer submit`/`resume` auto-refresh the integration checkout; integration `sync.py commit` and `single_run.py land` retry on `stale` (abandoning stale candidates); `checkpoint`, `Landed`, `merged_in`, and `onto_line` read canonical `LINE`.
- **Cleanup of temporary `jj` heads & `Concurrent checkout` serialization (`writer_commit.py`, `writer_projections.py`, `writer_outputs.py`, `sync_commands/writer.py`):** `preparation(..., abandon=True)` takes `sync_lock` on `workspace add`, forgets/abandons with `--ignore-working-copy`, `writer_outputs.publish()` discards its own stale output and preserves blocked candidates for resume. `sync.py writer prune-heads [--dry-run]` targets unpinned, unnamed, empty single-parent heads outside working copies and the admitted line.
- **Staged-result race & `pipeline.py view` latency (`jobs/pipeline.py`, `queue_keeping.py`):** `collect --keep-staged` + `--release-staged` keeps staged results visible until canonical admission completes; `recorded_on_heads()` caches immutable per-head result sets on disk; `committed_jobs()` batches write-once paths and checks repeated paths against their own history, including merges; `tend()` avoids redundant `view` scans.
- **Maintenance daemon hardening (`writer_ledger.py`, `writer_effects.py`, `sync_commands/writer.py`):** workers renew their 300 s lease during long deliveries; `KeyboardInterrupt`/`SIGTERM` releases active leases immediately (`release_lease`); `writer retry --include-leased` rescues stranded leases while workers are idle; consecutive non-transient failures cap at `MAX_RETRIES = 20` (`state="blocked"`); `writer serve` emits flushed timestamped status lines; each maintenance tick requests one metrics delivery. Verify burst coverage in Workstream 4.
- **Earlier live fixes already on `develop`:** VF-131 #1 (`gzip_bytes: null` in `render_summary`), #2 (`/tmp` in writer scratch), #3 (non-integration `prepared` message), #5 (batched `CaptureIndex`), #8 core (private domain commits + review handoff `76575108`..`441ada34`), #9a (`layout.result_id_of` for nested `result.json`), and VF-132 #5 (`test_review_phase.py` loop guard in `8ae43b09`).

## Evidence from live writer operation (13–14 December 2026)

Across the first 21 hours of active gen-2 writer operation (`6c545ae5` → `3cf13753`, 220 admitted commits, 894 deliveries, 335 attempts in `.git/itl-writer-v1/events.sqlite`):

1. **Cut-unaware manifest merges & manual tip-chasing for non-integration workspaces (VF-131 #7):** Brief 19's revalidation candidate (`qpnqvxpr`, attempt `db3ff60e`) was blocked (`missing prior binding fd6bbba7...`) because `merge_resolution.py` and `trace_publication.merged_manifests()` still call `trace_publication.union()` without `retain_bindings=True`, dropping cut-only logs (`url: null`, no commit row). On 14 Dec, both `viewer-snapshot` (`65243370`, 12:18Z, 58 commits stale) and `dead-letter-archive` (`b573e49e`, 12:28Z, conflicted `manifest.json`) had to manually re-prepare private merges against a `LINE` advancing every 1–5 minutes.
2. **Unbounded operator-delivery & uncompleted-command accumulation (VF-131 #9b):** **58 `pending` (`tries=0`) operator deliveries** (`24 review-intake`, `14 launch`, `10 wake-queue`, `10 poll`) and **19 stuck `recorded` commands** (`10 OrdinaryPollDue`, `4 FinishRun`, `3 ContinueRun`, `2 ApproveBriefGeneration`) accumulated in 21 hours. `single_run.py:cmd_start` and `writer_runs.py:ended` enqueue `launch`/`wake-queue`/`poll` deliveries and then execute synchronously without settling them. `viewer_snapshot/snapshot_cut.py` embeds every `state != 'done'` delivery in every snapshot, growing without bound, while replaying backlogged rows later risks duplicate launches or historical attention storms.
3. **Review-gate & `next --finished` rough edges:** Bare `brief_queue.py next --finished` always fails on the writer line (`writer_runs.py:_finish` ignores boolean `finished=True`), contradicting every watcher prompt; partial finish after `domain-land` marks `FinishRun` `"completed"` even if `checkpoint`/`cleanup` fails; dead-PID `started` domain legs block `review-start` until manually stopped; and `check_owners` inspects only exact `candidates/<rev>/*` SHAs, leaving a rewrite bypass via integration `writer submit`.
4. **Mid-run private workspace isolation friction (VF-132 #1–#4):** `brief_queue.py project-publish` fails pre-landing (`awaiting canonical case ... at TIP`); `review-intake`/`review` never run automatically even after landing; `route.lean.reuseModel` cannot bind a model validated earlier in the same run (forcing Brief 12c to re-run the Lean kernel on lz4-java); multi-stage runs (`12c`) must manually `jj rebase -r @ -d @- -d TIP` to read collected results into stage-2 jobs while `single_run.py:cmd_jobs` still advises illegal `single_run.py land`; and `jobs/test_script_inventory.py` / `sync.py check` fail pre-landing on post-landing projections.
5. **Hygiene & scaling debt:** **336 `attempts/`/`submissions/`/`candidates/`** and **166 `prepared/`** Git refs (85 non-accepted) accumulate permanently and bloat every `writer_recovery.backup()`; `writer init` fails on an orphan `events.sqlite-shm` without db/wal; `trace_publisher.rendered_again()` omits `measured_manifest()`; three minor `/tmp` fallbacks remain; and `CaptureStore._capture()` re-reads and re-normalizes full transcripts from byte 0 on every commit (~10–20 s), widening CAS race windows.

## Watcher review on 14 December

The watcher admitted the previous fixes at `192389765a45`. The clean run on that exact tree passed
132 selected suites with 2,446 tests, zero skips and no retries. Maintenance restarted at 14:16 UTC.
Use the following cases as controls for this brief.

- **Continuation and capacity.** Spring-02 started on `03f299f46eb8`, before the updated controller
  was available. Its first leg completed with its private setup work intact. Replaying that exact completion
  returned two CPUs and 8 GiB without changing the launch or completion record. Preserve ordinary
  `jobs` followed by `start NAME` after the line advances. A stopped setup needs no forced parent,
  invented leg ID or early landing. Recheck an old controller finishing across an upgrade and a late
  completion arriving after its successor reserves the same slot. Delivery leases and controller capacity
  are separate resources.
- **Workstream 1.** Replay stale attempt `0ae52679` against the later line. The replacement on
  `534f2fb125d8` had a single producer-manifest conflict. Its parents held 359 and 360 bindings, with
  361 distinct digests. The writer kept every one and added its new cut. Cover a previously prepared
  two-parent merge as input. A plain resume must keep the original frozen inputs. Link any regenerated
  attempt to its predecessor and keep the same admission and ownership checks.
- **Workstream 3.** Spring-01 landed at `03f299f46eb8`. Queue handover attempt `a70478ce`
  lost a separate race to `0e4d1162ff`. Verify the phase receipt and pending journal independently.
  Recover the outstanding queue update without repeating a successful landing. Also replay admission
  followed by a failed checkout refresh.
- **Workstream 4.** Five outputs from the repeated Spring-01 pin and C09 tests conflicted with existing
  files. All five were recovered byte-for-byte from Git using `jobs/setup.py`'s result reader, including
  four stored via the recorded diff. Preserve the refusal to overwrite differing files. Verify that
  a downstream job uses the matching receipt and can distinguish a retained copy from an applied output.
  Recheck that a runner exiting between a view and launch leaves completed jobs for collection.
  The default Gradle template now includes modules changed only under `src/main/java24` in its JAR list.
- **Trace checks.** `sync.py check --trace-inputs --json` on `d06aa685539e` found zero problems
  and warnings across 1,273 sessions. This check excludes rendered pages. Reproduce the separate
  pre-landing publication errors with a delayed projection and verify that they clear on convergence.
  A missing cut or failed digest must still block admission.

## Boundaries for every slice

Exercise admission, retries, backlog reconciliation, retention and restore on isolated writers with local stand-ins.
Keep live maintenance, the queue, publish decisions and remote refs untouched. Use synthetic capture inputs.
A dry run must leave refs, workspace files, the ledger, receipts and external destinations unchanged.
Recheck the observed generation, head and ownership under the write lock before acting. Prove that the
same request after a lost acknowledgement returns its original receipt.

## Workstream 1 · Cut-aware manifest merging & atomic non-integration admission (P0)

| # | Area & location | Current bug / gap | Required change |
|---|---|---|---|
| **1.1** | **Cut-aware manifest union & regeneration** ([`trace_publication.py`][tp-union], [`merge_resolution.py`][mr-manifest], [`writer_checks.py`][wc-manifest]) | `trace_publication.union()` drops cut-only logs (`cutId` present, `url: null`, not in `commits`) unless `retain_bindings=True`. `reconcile()` rejects entries carrying `cutId`/`stream`/`generation`. `merge_resolution.merged_manifest()` and `trace_publication.merged_manifests()` (invoked via `sync.py regenerate`) omit `retain_bindings=True`, silently dropping cut-only logs even on non-conflicting manifests. `merge_resolution.MANIFEST` and `trace_publication.py` match UUID session IDs only, narrower than `writer_checks.MANIFEST`. | Make `trace_publication.union()` always retain entries with `info.get("cutId")`, make `reconcile()` handle cut metadata cleanly, pass `retain_bindings=True` in `merge_resolution.merged_manifest()` and `trace_publication.merged_manifests()`, and unify the manifest session-ID regex across `merge_resolution.py`, `trace_publication.py`, and `writer_checks.py`. Closes VF-131 #7. |
| **1.2** | **Atomic `sync.py writer land-candidate`** ([`sync_commands/writer.py`][sc-writer], [`writer_workspace.py`][ww-merge], [`writer_commit.py`][wc-merge]) | Non-integration workspaces (`main:2`, web, ad-hoc) must manually create a 2-parent merge against exact `LINE`, race maintenance commits, and paste an attempt ID to `writer resume`. Any `LINE` advance makes the candidate `stale`. | Add `sync.py writer land-candidate <workspace\|rev> [--message ...] [--dry-run]` runnable from the integration checkout (refusing review-owned or `proof-line-*` workspaces so review/phase gates stay enforced). Under bounded retries on `stale` (abandoning stale merge commits), build a 2-parent merge against current `LINE` with cut-aware manifest union (`merge_inputs`) and generated-file regeneration, run `Evidence.evaluate`, admit, and refresh the integration checkout. |
| **1.3** | **Generated-file & manifest conflict handling in `writer_workspace.land`** ([`writer_workspace.py`][ww-merge]) | `merge_candidate()` aborts on *any* merge conflict, including conflicts in authored findings and generated files (`scripts.{json,md}`, `costs.json`, `review-candidates.md`, `llm-dlc/index.json`) and shared-session `manifest.json` during `domain-land` / `setup-land`. | Join shared-session manifests with both sides’ verified cut bindings. Stop on contradictory metadata. Regenerate only known derived files from the merged inputs. Use the existing resolver for authored findings by VF heading and the frozen queue journal. Stop on competing edits to one heading or any unresolved source conflict. |

Test additions to separate headings and conflicting edits to the same heading. Verify that failed admission
leaves the producer’s commits visible. Pin its incoming revision once across retries, and check its identity
again before admission. One stale retry may discard only the merge it prepared itself.

## Workstream 2 · Close operator-delivery & uncompleted-command accumulation (P0)

| # | Area & location | Current bug / gap | Required change |
|---|---|---|---|
| **2.1** | **Settle inline-executed `launch` and `wake-queue` deliveries** ([`single_run.py`][sr-start], [`writer_runs.py`][wr-ended], [`writer_polls.py`][wp-trigger]) | `single_run.cmd_start` calls `writer_runs.register()` (enqueuing `launch`) then invokes `writer_runs.drive()` directly without claiming/settling the `launch` delivery. `writer_runs.ended()` enqueues `wake-queue` and then synchronously calls `writer_polls.from_end()` (which enqueues an unserved `poll` delivery too), leaving 3 orphan `pending` rows per run. | When `cmd_start` drives a command synchronously (not `--queue-leg`), execute through `writer_effects.work(authority, "launch", ..., event=...)` (or settle the delivery row atomically with `drive()`). In `writer_runs.ended()`, settle `wake-queue` synchronously when invoking `from_end()` directly, and in `watcher-only` mode settle or omit redundant unserved `poll` deliveries instead of leaving perpetual `pending` rows. |
| **2.2** | **Define & wire `review-intake`, `review`, and `site` consumption** ([`writer_effects.py`][we-maint], [`writer_reviews.py`][wrev-intake]) | `review-intake` (24 pending) and `review` are omitted from `MAINTENANCE_CONSUMERS`; `brief_queue.py project-publish` bypasses `review-intake` directly. `site` is never drained by maintenance either. | Wire `review-intake` -> `review` cleanly into maintenance (or an explicit queue-safe consumer tier) so once a case lands on `LINE`, its `ReviewEvidenceAvailable` deliveries settle without looping on `"awaiting canonical case"` (use explicit waiting/re-wake on `CommitLanded` instead of hot retry); ensure manual `project-publish` marks matching pending `review-intake` deliveries `done`/`covered`. Clarify `site` consumer ownership in `ARCHITECTURE.md`. Closes VF-131 #9b. |
| **2.3** | **Safe backlog reconciliation command** ([`sync_commands/writer.py`][sc-writer], [`writer_ledger.py`][wl-core]) | The live ledger already holds 58 historical `pending` operator deliveries and 19 stuck `recorded` commands that bloat `viewer_snapshot/snapshot_cut.py` and keep `settledThrough: null`. | Add `sync.py writer reconcile-backlog [--dry-run]` that inspects historical `launch`, `wake-queue`, `poll`, and `review-intake` deliveries and obsolete `recorded` commands whose runs/entries have already completed, landed, or been superseded, settling them cleanly as `done` (`{"state": "superseded-backlog"}`) / `cancelled` with zero side effects (no agent spawns, no attention storms). Require evidence for each superseded generation, preserve the reason and successor receipt, and list uncertain or live work separately. Never settle a live lease, an ambiguous launch or a review that is still due. |

## Workstream 3 · Pre-landing review & `next --finished` edge cases (P1)

1. **Fix bare `brief_queue.py next --finished` on the writer line ([`writer_runs.py`][wr-finish], [`brief_queue.py`][bq-next]):**
   - When `finished` is `True` (bare `--finished` without a run name), resolve the sole active Brief Workflow entry's stopped current-stage run (including `review`, `domain`, `setup`, `generate`) instead of checking only `entry.get("waiting")`.
   - When the caller passes an entry name whose active run name differs, resolve consistently between `writer_runs._finish` and `brief_queue.finished_entry`.
2. **Make `FinishRun` resumable past partial post-land failures ([`writer_runs.py`][wr-finish]):**
   - Do not mark `FinishRun` `"completed"` merely because `"domain-land"` is in `done` if `checkpoint` or `cleanup` failed; record stage progress so retrying `next --finished` finishes remaining steps cleanly instead of returning `alreadyFinished`.
3. **Auto-reconcile dead-PID domain legs & skipped-review retries ([`brief_queue.py`][bq-review], [`writer_runs.py`][wr-origin]):**
   - In `_start_review_step`, if the domain leg is `started` in the ledger, first match controller identity and launch intent, then confirm that its process has ended and the loop lock is free. Only then invoke `writer_runs.stop(authority, domain_run)` to reconcile its completion receipt before calling `review_origin()`.
   - Extend `retry-review` (`brief_queue.py:3613-3616`) to re-verify workspace head for `"skipped"` reviews as well as `"warning"`/`"waived"`, so late commits added after a skip cannot land unreviewed.
4. **Harden review-ownership enforcement against commit rewrites ([`sync_commands/writer.py`][sc-owners], [`brief_queue.py`][bq-start]):**
   - Flush `queue.json` (`state="domain"`, `runs["domain"]`) before spawning the detached domain controller so there is zero launch-race window where `review_owner()` returns `None`.
   - Bind `check_owners()` to the private changes and their rewrite history for the selected run and generation. Cover `jj describe`, squash and rebase. Sharing a starting commit cannot confer ownership. As a control, an unrelated maintenance change from that same base must still land.
   - Tolerate harmless amend/squash within review leg 1 when starting review leg 2 if the domain base ancestry and ownership remain intact (or give an explicit recovery message).

## Workstream 4 · Mid-run private workspace workflow (`VF-132` #1–#4) & collector churn (P1)

1. **Supported mid-run result access for private workspaces (`VF-132` #4 — [`jobs/pipeline.py`][pipe-view], [`single_run.py`][sr-jobs]):**
   - Add a supported, non-conflicting workflow so private workspaces whose stage-2 jobs read stage-1 collected results (e.g., Brief 12c kernel jobs reading arm records) can either materialize canonical collected result trees into the job export automatically (by pinned canonical commit + receipt digest) or pull them via a dedicated `pipeline.py sync-results` helper without manual `jj rebase -r @ -d @- -d TIP` merges.
   - Update `single_run.py:cmd_jobs` (`L1831-1834`) and `jobs/README.md` so they never advise `single_run.py land` for review-owned or incomplete setup workspaces.
2. **Staged pre-landing review validation & same-run `route.lean.reuseModel` (`VF-132` #1 & #3 — [`project_review.py`][pr-pub], [`writer_reviews.py`][wrev-reg], [`project_lean.py`][pl-val], [`lean_reuse.py`][lr-ret]):**
   - Add `brief_queue.py project-publish --stage` (or automatic private staging when run inside a non-integration private workspace): validates the case from the workspace's prepared commit + canonical collected job receipts (from `LINE`), writes verified staged `review.json` / `proofs/models/<sha>.json` privately, and allows `route.lean.reuseModel` in subsequent jobs of the same run to bind that verified model receipt (verifying digest + kernel receipt against `sourceCommit` and canonical job receipt).
   - Once the run lands on `LINE`, `review-intake` -> `review` (Workstream 2.2) automatically promotes the canonical review onto `LINE` without requiring manual post-landing `project-publish` commands.
3. **Writer-aware pre-landing tests & checks ([`jobs/test_script_inventory.py`][test-si], [`sync.py`][sync-check]):**
   - Make `test_script_inventory.py` recognize when running in a non-integration workspace on a writer-active line (where `script-inventory` is rendered post-landing) or provide a clean opt-in pre-landing check mode so adding scripts under `verification/` does not break `test_costs.py run --changed` before landing.
   - Ensure `sync.py check` in a private workspace on an active writer line classifies the workspace's own `prepared` cuts as `note` (pending canonical admission) rather than `ERROR` ("no verified copy yet" / missing `metrics.json`), while continuing to report real redaction or custody errors as `ERROR`.
4. **Reduce `collect` + `Render metrics` tip churn ([`queue_keeping.py`][qk-collect], [`writer_effects.py`][we-maint]):**
   - Keep job receipts pinned through admission, including after an interrupted release. Verify wrong-byte and older-attempt controls, and keep readiness jobs that unblock another step off the delay path.
   - Add a bounded batch-settle window in `queue_keeping.collect()` (e.g., when a batch still has running jobs finishing rapidly, coalesce nearby finishes into one collect commit while committing immediately once a batch settles or exceeds a max age such as 120 s) and debounce `metrics` projection scheduling slightly (e.g., 30–60 s quiet window) so rapid bursts of collect/queue commits trigger one `Render metrics` commit instead of a 1:1 lockstep commit pair every 2–4 minutes.

## Workstream 5 · Hygiene, ref GC, capture scaling & minor fixes (P2)

1. **Orphan `events.sqlite-shm` recovery in `writer init` ([`writer_migration.py`][wm-prep]):**
   - When `events.sqlite` and `events.sqlite-wal` do not exist and no process holds an orphan `events.sqlite-shm`, move the orphan `-shm` into the `retired-*/` directory automatically instead of refusing `writer init`.
2. **Bounded ref & object retention (`sync.py writer gc [--dry-run]` — [`commit_writer.py`][cw-req], [`writer_recovery.py`][wrec-bkp]):**
   - Start from a verified recoverable backup. Compute reachability from live workspaces, outstanding deliveries, prepared producers, active attempts, the journal and retained receipts. Check all aliases before removing a ref. Require the same selection at apply time, refuse unknown ownership, and restore a post-cleanup backup into an empty fixture to prove recovery.
   - Add `sync.py writer gc [--dry-run] [--keep-days N]` to prune obsolete `prepared/*` refs (already admitted or abandoned) and `attempts/`/`submissions/`/`candidates/` refs for `stale` / superseded attempts older than the retention window (never touching `accepted/`, `checked/`, `line`, `journal`, `base`, `control`, or active `recorded`/`blocked` attempts), bounding `refs/itl/writer/v1/*` growth and `writer_recovery.backup()` size.
3. **Incremental `CaptureStore._capture()` ([`capture_store.py`][cs-cap], [`capture_index.py`][ci-idx]):**
   - Measure reading, hashing, normalization and redaction separately. Reuse verified segments and parser state only when the prefix is proven unchanged under the same policy and decisions. For mutable source files, rehash the prefix or use an equally strong check. Size, timestamps and edge samples cannot establish this. Compare a full capture with the incremental path after appends, an incomplete final line, truncation, replacement, a same-size middle edit with restored timestamps, and a policy change. Preserve generation changes, original custody and identical redacted output. Target under 3 s for warm standing-session commits and report any remaining cost.
4. **Minor cleanups:**
   - Update `trace_publisher.rendered_again()` ([`trace_publisher.py`][tpub-again]) to overlay `measured_manifest()` so `sync.py regenerate` preserves compressed gzip sizes instead of writing `"compressed size pending"`.
   - Replace the 3 remaining `/tmp` fallbacks (`sync.py:4738`, `merge_resolution.py:357-359`, `artifacts.py:2882`) with `writer_workspace.scratch()` / host cache paths.
   - Update `writer_attention.py:108` to use `layout.result_id_of()` instead of a hand-rolled regex so `verification/results/undated/<job>/result.json` is recognized consistently.

## Implementation order and acceptance gates

Deliver in four independently tested, committed slices (`python3 lib/tools/test_costs.py run --changed` and `python3 lib/tools/test_costs.py lint` clean on every slice; update `ARCHITECTURE.md` and `verification/findings.md` in the same commits where responsibilities or commands change):

1. **Slice 1 — Cut-aware merges & atomic non-integration admission (Workstream 1).** Ship cut-preserving `trace_publication.union()` / `merge_resolution.py` / `merged_manifests()`, `sync.py writer land-candidate`, and generated-file handling in `writer_workspace.merge_candidate()`.
2. **Slice 2 — Operator delivery closure & review-gate edge cases (Workstreams 2 & 3).** Ship inline settlement of `launch`/`wake-queue`, `review-intake` -> `review` automation, `sync.py writer reconcile-backlog`, bare `next --finished`, resumable `FinishRun`, dead-PID domain reconciliation, and hardened `check_owners`.
3. **Slice 3 — Mid-run private workspace workflow & collect coalescing (Workstream 4).** Ship mid-run result visibility, staged `project-publish --stage` + same-run `route.lean.reuseModel`, writer-aware `test_script_inventory.py` / `sync.py check`, and coalesced collect/metrics debouncing.
4. **Slice 4 — Hygiene, ref GC, incremental capture & docs (Workstream 5).** Ship orphan `-shm` handling, `sync.py writer gc`, incremental `CaptureStore._capture()`, `rendered_again()` gzip overlay, `/tmp` cleanup, and full updates to `ARCHITECTURE.md`, `llm-dlc/specification.md`, `jobs/README.md`, and `verification/findings.md`.

### Acceptance gates

| Gate | Concrete workload & expected evidence |
|---|---|
| **Cut-aware merge & `land-candidate`** | Replay a conflicted 2-parent merge and a `merge_resolution.resolve()` / `sync.py regenerate` on a writer-era session manifest carrying cut-only logs (`url: null`, `cutId` set): 0 dropped bindings, admission passes with 0 integrity errors. Exercise `sync.py writer land-candidate` against a moving `LINE` (simulated concurrent projection advance): retries cleanly on `stale`, abandons stale merge candidate, admits and refreshes integration checkout, and refuses review-owned / `proof-line-*` workspaces. |
| **Operator deliveries & backlog** | Run a complete Brief Workflow `setup` -> `domain` -> `review` -> `land` lifecycle on an isolated staging writer: verify every expected delivery has a matching terminal receipt and no unexpected pending, retry, leased or blocked rows remain for the exercised consumers (`launch`, `wake-queue`, `poll`, `review-intake`, `review`) and **0** stuck `recorded` commands. Rehearse `reconcile-backlog --dry-run` and execute against a synthetic backlog matching the observed 58 pending deliveries and 19 recorded commands. Start zero agents, send zero notifications, preserve a live control and show the settled cursor stops at that gap. Repeating the command changes nothing. |
| **Review-gate & `next --finished`** | Verify: (1) bare `brief_queue.py next --finished` lands a stopped Brief Workflow phase on the writer line; (2) simulated `checkpoint` failure after `domain-land` allows retrying `next --finished` to complete `checkpoint`/`cleanup`; (3) dead-PID `started` domain leg auto-reconciles into `review-start`; (4) `jj describe` + integration `writer submit` of a review-owned commit is refused by `check_owners`. |
| **Mid-run isolation (`VF-132`)** | On an isolated staging writer: (1) stage-2 job in a private workspace reads stage-1 canonical collected output without manual `jj rebase`; (2) `project-publish --stage` validates a case pre-landing and a second case in the same run binds it via `route.lean.reuseModel` without re-running the Lean kernel, then landing auto-publishes both canonical reviews via `review-intake` -> `review`; (3) `test_script_inventory.py` and `sync.py check` pass cleanly in a private workspace with newly added verification scripts and prepared cuts. |
| **Hygiene, GC & incremental capture** | Verify: (1) `writer init` recovers an orphan `events.sqlite-shm` cleanly; (2) `writer gc --dry-run` and `writer gc` prune stale/obsolete refs while preserving all `accepted/`/`checked/`/active refs and passing `writer_recovery.verify_backup()`; (3) benchmark warm standing-session `CaptureStore._capture()` before vs after (verifying byte-identical cut digests and substantial speedup); (4) `rendered_again()` emits archive gzip sizes and zero `/tmp` writes occur in writer/merge paths. |

## Stopping point

Publish `llm-dlc/loops/21-writer-hardening-results.md` containing:

- Starting SHA and prepared change IDs for the implementation slices, all queued job IDs (if any), and updated documentation links (`ARCHITECTURE.md`, `llm-dlc/specification.md`, `jobs/README.md`, `verification/findings.md`).
- A per-workstream verification table covering Workstreams 1–5 with concrete before/after measurements (including warm capture latency, dangling/stale ref counts, and end-to-end staging-writer delivery settlement).
- Evidence for each item in `VF-131` and `VF-132`. Leave unverified items open.
- Explicit disposition of any item intentionally deferred.

The worker hands the tested private line and results to the watcher for pre-landing review and admission.
The watcher records the actual landed SHA and verifies the first live deliveries. Close each finding only
when all of its items have evidence, the changes have landed on `develop`, the cost lint passes and the
affected suites are green.

## Changelog

| Date (UTC) | Revision | Change |
|---|---|---|
| 2026-12-14 | 3 | Added the Spring rollout and handover cases, with separate checks for controller capacity and delivery leases. |
| 2026-12-14 | 2 | Added recovery, concurrent ownership and capture controls. Separated private verification from landing. |
| 2026-12-14 | 1 | Commissioned brief 21 in workspace `writer-unblock` alongside the Phase 0 + Phase 1 unblock fixes, covering Phases 2 and 3 of the local-commit-writer remediation plan (`VF-131`, `VF-132`, and live ledger audit at `0c767e550720`). |

[tp-union]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/trace_publication.py#L137-L211
[mr-manifest]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/merge_resolution.py#L311-L323
[wc-manifest]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_checks.py#L17
[sc-writer]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/sync_commands/writer.py#L213-L235
[sc-owners]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/sync_commands/writer.py#L31-L56
[ww-merge]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_workspace.py#L174-L270
[wc-merge]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_commit.py#L64-L95
[sr-start]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/single_run.py#L518-L540
[sr-jobs]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/single_run.py#L1810-L1840
[wr-ended]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_runs.py#L614-L650
[wr-finish]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_runs.py#L875-L953
[wr-origin]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_runs.py#L232-L251
[wp-trigger]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_polls.py#L52-L105
[we-maint]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_effects.py#L34-L81
[wrev-intake]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_reviews.py#L277-L314
[wrev-reg]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_reviews.py#L34-L169
[wl-core]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_ledger.py#L211-L286
[bq-next]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/brief_queue.py#L3330-L3350
[bq-review]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/brief_queue.py#L2077-L2254
[bq-start]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/brief_queue.py#L2500-L2530
[pipe-view]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/jobs/pipeline.py#L3780-L3915
[pr-pub]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/project_review.py#L941-L979
[pl-val]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/project_lean.py#L77-L87
[lr-ret]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/lib/python/lean_reuse.py#L11-L28
[test-si]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/jobs/test_script_inventory.py#L26-L30
[sync-check]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/sync.py
[qk-collect]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/queue_keeping.py#L95-L153
[wm-prep]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_migration.py#L227-L230
[cw-req]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/commit_writer.py#L264-L284
[wrec-bkp]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/writer_recovery.py#L70-L154
[cs-cap]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/capture_store.py#L177-L258
[ci-idx]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/capture_index.py#L68-L118
[tpub-again]: https://github.com/pilifs/in-the-loop/blob/0c767e5507208795be28e220f573f22e10e66c2f/llm-dlc/tools/trace_publisher.py#L825-L832

## Review & Fixer Notes

Pre-landing review of `6785e8560b97..9ecc980efd28` (`qquvuuwq`..`mynwvotx`).

- **Fixes applied:**
  - `vxrotyqu` (`6a341453ba3b`) — *Fast-forward land-candidate descendants and recover pending finish journals* (`llm-dlc/tools/writer_workspace.py`, `llm-dlc/tools/writer_runs.py`, `llm-dlc/tools/test_writer_merges.py`, `llm-dlc/tools/test_writer_gates.py`, `jobs/test_script_inventory.py`, `llm-dlc/tools/test_writer_staging.py`):
    - **Fast-forward in `writer_workspace.land_candidate()`:** Added the missing `not authority.ancestor(old, incoming)` guard (matching `land()`) so direct descendants of `LINE` fast-forward cleanly instead of calling `merge_candidate()` and creating a degenerate two-parent triangle merge `[old, incoming]` with an empty diff (or leaving that scratch commit behind on blocked admission). Updated `test_two_parent_producer_survives_a_stale_merge_and_lost_acknowledgment` in `llm-dlc/tools/test_writer_merges.py` to advance `LINE` before attempt 1 so genuine stale-merge abandonment is exercised, and added a fast-forward admission check.
    - **Pending journal recovery in `writer_runs._finish()` & explicit consumer filter in `drive_inline()`:** Trigger `brief_queue.commit_log()` on retry whenever the prior `FinishRun` answer recorded `journalPending=True` (including `wholeBrief` and `project` entries, which previously bypassed `commit_log()` and marked `FinishRun` `"completed"` while leaving `queue-journal/` uncommitted), and scoped `drive_inline()`'s fallback ledger check to `consumer="launch"`. Added a `wholeBrief` `logNotCommitted` recovery check in `llm-dlc/tools/test_writer_gates.py`.
    - **Test path & import hygiene:** Removed duplicate `cost_tier` imports in `jobs/test_script_inventory.py` and `llm-dlc/tools/test_writer_staging.py`, switched `jobs/test_script_inventory.py`'s `pending_scripts()` and test helper from mocked `ROOT` to unpatched `HERE.parent` when adding `llm-dlc/tools` to `sys.path`, and compared `queue_state.watcher_root(root).resolve() == root.resolve()`.
    - **Verification:** `jobs/test_script_inventory.py` (9/9), `jobs/test_view.py` (24/24), `llm-dlc/tools` unittest across `test_writer_merges`, `test_writer_gates`, `test_writer_backlog`, `test_writer_staging`, `test_writer_runs`, `test_writer_unblock`, `test_writer_gc`, `test_writer_private`, `test_writer_review`, and `test_architecture` (44/44), `python3 lib/tools/test_costs.py lint`, `python3 llm-dlc/tools/retired.py check` (0 problems), `python3 llm-dlc/tools/finding_numbers.py check`, and `python3 llm-dlc/tools/sync.py check` (0 errors, 0 warnings across 1,275 sessions). Also verified the full pre-fix baseline across `test_capture_store`, `test_writer_cutover`, `test_workspaces`, `test_merge_resolution`, `test_review_phase`, `test_commit_writer`, `test_writer_workflows`, `test_queue_keeping`, `test_project_lean`, `test_landing`, `jobs/test_assembly_publication.py`, and `jobs/test_template.py` (all green) plus all Markdown links added in `llm-dlc/loops/21-writer-hardening-results.md`, `ARCHITECTURE.md`, `llm-dlc/specification.md`, `jobs/README.md`, and `verification/findings.md`.
- **Notes / follow-ups:**
  - **Live operational acceptance remains with the watcher (`llm-dlc/loops/21-writer-hardening-results.md`, `verification/findings.md`):** As recorded in the results report, `VF-131` and `VF-132` rightly remain open until canonical landing and live checks on the host writer: `sync.py writer reconcile-backlog --dry-run`/apply against the live ledger, first live `review-intake` -> `review` auto-publication of the Codec/lz4-java/gRPC reviews, first live `writer gc`, and live standing-session commit wall-time measurement against the `< 3 s` target.
  - **Blocked merge candidates created by `land-candidate` (`llm-dlc/tools/writer_workspace.py`):** When `LINE` has diverged and `land-candidate` builds a two-parent merge commit whose admission returns `"blocked"` (for example, producer head moved during `Evidence.evaluate`), the merge commit is intentionally kept on disk so `sync.py writer resume` can inspect/retry the frozen attempt; if the operator does not resume it, cleanup relies on `writer gc` once superseded or manual `jj abandon`.
  - **Strict generation type matching in `writer_backlog.py` (`llm-dlc/tools/writer_backlog.py`):** `Inspection.terminal()` compares `(entry.get("generation") or 0) != generation` without string coercion, whereas `writer_runs._finish()` compares stringified generations (`str(...)`). Keeping strict equality in `writer_backlog.py` is conservatively safe (never retires an ambiguous record); if any historical command stored an integer generation where `queue.json` stores a stringified generation (or vice versa), `reconcile-backlog --dry-run` will surface it under `preserved` for human review.
  - **Raw `jj commit` vs `sync.py commit` for private staged reviews (`llm-dlc/tools/writer_staging.py`):** `writer_staging.stage()` and `requalify()` require a single `SubmissionRecorded` owner (`candidates/<rev>/*` or `events.sqlite`) on both the staged and consumer commits. Private commits made via `sync.py commit` (or the post-commit hook) always record this; a raw `jj commit` without `sync.py commit` is intentionally refused until prepared through `sync.py commit`.
