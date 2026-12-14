---
queue.kind: product
queue.client: claude
queue.model: claude-fable-5-2
queue.effort: xhigh
queue.session: new
queue.proofMode: single-parent
queue.prompt: aspirational-product
queue.setup: none
queue.generate: none
---

# 12c · Prove the XXH32 stripe boundary on Commons Codec and transfer it to lz4-java

**Successor to [12 · proof-follow-ups](proof-follow-ups-brief.md) and [12b](12b-proof-follow-ups-2.md), at the user's word (2026-12-13, about 23:10 UTC): "assign Fable 5.2 xhigh to 12 and 13".**
- Brief 12's domain run was stopped by the provider's filter at 13:07 UTC on 2026-12-13 (VF-061, stop 21), and its entry stays held.
- 12b then finished everything else of 12 on JVM evidence alone.
- This brief does the **held remainder only**, in a **new** Claude Fable 5.2 session. Sending it to another client after a filter stop is the user's own decision, recorded in VF-061.

## What to do

Brief 12 is the plan. Read its sections 1 and 2 there; they are not repeated here.

1. **12's section 1, *Establish the stripe boundary on Commons Codec*.**
   - The relation between the consumed byte prefix and `XXHash32(int)`'s receiver state.
   - Its Lean kernel obligations, through the shared Lean kernel step (`jobs/lean.py`, extending `lean_application.py`'s binder map with the XXH32 correspondence).
   - The release-specific bytecode binding on Codec 1.13 and 1.14.
   - The rejected mutations and the certificate.
2. **12's section 2, the proof part only.**
   - The transfer of that relation to lz4-java 1.7.1 and 1.8.0 under the **warm-factory premise** (a registered warm successor to example 649).
   - The XXH32 transition checker, and its matched monolithic-versus-transition comparison.
   - The mutations section 2 names.

## What already landed, and is cited, not redone

- `e6f6587239b1` (`qxuxomxn`), *Register Codec XXH32 histories and controls*: the JVM census. On Codec 1.13 there are 65,536 mismatches, all at exactly 16 bytes. Codec 1.14 matched the scalar on all 262,144 histories. These are the histories the proof is about.
- 12b's results page, `llm-dlc/loops/proof-follow-ups-2-results.md`, and its two published reviews:
  - **lz4-java #181**: the `Checksum` view and the default block format, on JVM evidence.
  - **Jackson Core #1818** `release-confirm-1`, and VF-065 entry 30.
- Do not repeat that JVM work, the Jackson confirmation or the lz4 block-format cross-reads. Where the proof needs a JVM witness, cite the landed one by commit and path.

## How to work (VF-061)

- **Name the property.** Name files, claims and assessments for what they establish (stripe-boundary equivalence, finalization, unsigned widening), not for the defect.
- **Keep raw listings in files.** Keep disassembly, class bytes, hex dumps and whole diffs in files, named by path and SHA-256 (`python3 llm-dlc/tools/case_material.py keep --to FILE -- COMMAND`). Don't print them into the session.
- **Leave the stopped sessions alone.** Do not open, resume, fork or read the transcripts, handovers or run summaries of `d338b519-2940-401f-ae58-7a6af38bc9dc`, `abaf5e8b-2258-41fb-b177-52fb6a14dcb7` or `2ab7c9c1`. What carries over is what landed on the line.
- **If the filter stops this run**, it is recorded and the case is left: it is neither retried nor rerouted.

## Inputs

**No setup phase.** Use 12's setup record and receipts (in `proof-follow-ups-brief.md`, *Setup record*) as they stand. A case that reaches something setup never prepared asks for it through `/run-setup`.

## Stopping point

Stop when both proofs are qualified and published in the ordinary review path, each with its exact revisions, premise and replay command. Also stop when a proof meets a blocker that needs the user: say which, and what would lift it.

Publish the results page at `llm-dlc/loops/proof-follow-ups-3-results.md`. It should give, for each claim: established, refuted (with the witness) or open (with why), under which bounds and premise, and the cost.

Land nothing yourself: commit with `sync.py commit` and leave admission and landing to the watcher. Filing anything upstream is the user's call.

## Review & Fixer Notes

Pre-landing review of `4e716b012020..3b96394d4033` (focusing on `proof-follow-ups-3` product commits `skqpwwwq`, `qvpsonkn`, `yswszlov`, `mtylpsqn` on top of the merged integration line `qprxnnps`).

- **Fixes applied:**
  - `xvmtwpuu` (`26f0d7841e39`) — *Fix kernel peak GiB figures and clean up stripe tests*:
    - **`llm-dlc/loops/proof-follow-ups-3-results.md`:** Corrected kernel job peak memory from `3.1 GiB` / `3.3 GiB` (MiB divided by 1,000) to `3.0 GiB` / `3.2 GiB` in the Cost table and *Left open* note, matching the collector receipts (`3,268,452,352` B = `3.04 GiB` for `stripe-boundary-codec` and `3,413,291,008` B = `3.18 GiB` for `stripe-boundary-lz4-warm`).
    - **`verification/experiments/proof-follow-ups/test_stripe_stream.py`:** Removed duplicate `from cost_tier import cost` and out-of-repo `sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))` (lines 20 and 24 already append `ROOT / "lib/tools"` and import `cost`).
    - **`llm-dlc/tools/test_stripe_application.py`:** Removed unused `other_class` helper inside `test_a_changed_premise_is_refused_and_says_which` and added lz4 refusal subtests for `"a stale release record not told apart"` (`staleRecord.mismatch = None`) and `"a prologue observation that stayed open"` (`observation.status = "open"`).
    - **Verification:** `test_stripe_stream.py` (20/20), `test_stripe_application.py` (7/7), `test_project_lean.py` (20/20), `python3 lib/tools/test_costs.py lint`, `python3 lib/tools/test_costs.py run --changed` (2/2, 27/27), `test_architecture.py` (6/6), `retired.py check` (0 problems), and `finding_numbers.py check`. Also verified `project_lean.validate_attempt` on both collected kernel jobs (shared model `c5c5d0e0b696`, 61/61 foundational declarations, 4 qualified sides), `examples/tools/test_build.py` + `test_targets_contract.py` + `targets/test_claim_history.py` (216 tests OK), `stripe_tables.py` row parity, `stripe_arm.registration()` / `stripe_plan.plan()` generator parity, and `jobs/lean.py find` / `plan`.
- **Notes / follow-ups:**
  - **Post-landing publication & expected pre-landing workspace failures (`verification/findings.md`, `VF-NEW-proof-follow-ups-3-review-publication`):** Both comparisons (`stripe-boundary-codec`, `stripe-boundary-lz4-warm`) are qualified and pass `project_lean.validate_attempt`, awaiting landing plus the two `brief_queue.py project-publish` calls from the integration checkout to write `review.md`/`review.json`. `jobs/test_script_inventory.py` fails pre-landing as expected until landing renders `verification/scripts.md`/`scripts.json` (`llm-dlc/operating-notes.md`), and `llm-dlc/tools/test_review_phase.py` (`test_dirty_zero_commit_workspace_midrun_review_none_and_waiver_while_held`, from merged integration commit `tpozvtnl`) fails inside a loop (already tracked as item 5 of `VF-NEW-proof-follow-ups-3-review-publication`).
  - **Defensive checks left untouched to preserve hash-pinned receipts (`stripe.json`, `xxh32-stripe-stream.lean-recipe.json`) and `binderSha256`:**
    - `lib/python/lean_application.py` (`stripe_classes`, line 398) accepts `origin == "jdk:java.base"` without re-checking `cls.startswith(("java/", "jdk/", "sun/"))`, and checks `prologue["otherReceiver"]["mismatch"]` only indirectly via `prologue["observation"]["status"] == "established"` (safe on collected offline runs pinned by `workerSha256`; tighten only on a future `lean_application.py` revision so `binderSha256` stays unchanged).
    - `verification/experiments/proof-follow-ups/stream_machine.py` (`Words.ext`, lines 401–402) returns `self.signed(x, bits)` for concrete `int`s regardless of `"sext"` vs `"zext"` (harmless here because all `"zext"` call sites guard `isinstance(..., Sym)`). `Obj.fields` is keyed by unqualified field name (sound for Codec `XXHash32` and lz4 `StreamingXXHash32JavaSafe`, which have no shadowed fields), and `invokespecial`/`monitorenter`/`monitorexit` do not explicitly check for a `null` receiver.
    - `verification/experiments/proof-follow-ups/stripe_arm.py` (line 350): the `"violated"` -> `"violation"` fix in `qvpsonkn` applies to future runs, while the already-collected `monolith-codec-1-13` `attempt.json` keeps `"status": "open"` beside `"verdict": "violation"` (handled in `stripe_tables.py` and documented in `llm-dlc/loops/proof-follow-ups-3-results.md`).
