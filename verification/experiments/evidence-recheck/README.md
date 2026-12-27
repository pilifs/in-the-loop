# Offline Evidence Recheck for Landed Q114 and Q118 Results (`Q143` · `java/evidence-recheck`)

Offline, zero-execution invalidation analyzer comparing the landed **Q114** Lean proof receipt
([results.json](../lean-trial-lean/results.json), landed at `3a400fa58ec8bd3dba675951aa698dbf6d37660c`)
and **Q118** differential JVM comparison receipt ([results.json](../lean-trial-jvm/results.json),
landed at `ba5139737f9b219dea8e98a9abdd51d914f2997a`), both anchored to common trial reference
revision `3452baff566016cbe55e4701094d2ba9606e7d02`.

Rather than trusting either receipt to vouch for its own dependency completeness or returning
“rerun everything” on every edit, [`recheck_evidence.py`](recheck_evidence.py) reads the saved
artifacts strictly as data, derives an independent expectation from the real repository source
routes (`lib/Cargo.toml`, Rust `mod` / `use` / `include_bytes!` / `include_str!` module graph via
`lib/tools/cost_inventory.py`, Lean recipe module & import DAG via `lib/python/lean_kernel.py` and
`jobs/immutable.py`, and Java reflection boundaries in `CycleReference.java`), and decides
slice-by-slice what survives on new inputs, what remains retainable as historical evidence, and
which minimal check settles any invalidated slice.

## Five Evidence Slices Evaluated Separately

| Slice | Saved Artifact Coverage | Checked Declaration / Compilation Boundary | Required Tool Identities |
|---|---|---|---|
| `q114.math_model` | 11 `CycleEncoding.*` theorems + falsification control in [`cycle-encoding.lean-recipe.json`](../lean-trial-lean/cycle-encoding.lean-recipe.json) (`2^64` proof on abstract `EmittedCircuit`) | `CycleEncoding` (`imports: []`), [`CycleEncoding.lean`](../lean-trial-lean/CycleEncoding.lean), [`foundational-v1.json`](../../../lib/lean/foundational-v1.json), [`Inspect.lean`](../../../lib/lean/Inspect.lean), [`lean_kernel.py`](../../../lib/python/lean_kernel.py), [`toolchain.json`](../../../lib/lean/toolchain.json), [`input-lock.json`](../../setups/formal-verification-opportunities/input-lock.json) (`tool:lean-4.36.0`) | `lean` (`tool:lean-4.36.0`) |
| `q114.export_binding` | 5 `ExportedBridge.rust_export_*` theorems + `disposableRust.{uninstrumented,branchProbe}` parameter, branch & refusal bindings | `ExportedBridge` (`imports: ["CycleEncoding"]`) + [`check_trial.py`](../lean-trial-lean/check_trial.py) + 24-file core `Blaster::cycled` Rust route (conservatively coupled to the 229-file monolithic `jvmcontract` Cargo compilation unit) | `lean`, `rustc`, `satSolver` |
| `q114.sampled_gates` | 2 `ExportedBridge.rust_dag_five_points_*` theorems over the 803-gate Boolean DAGs in [`ExportedBridge.lean`](../lean-trial-lean/ExportedBridge.lean) at 5 boundary points (`MIN, -1, 0, 1, MAX`) | Same `ExportedBridge` (`imports: ["CycleEncoding"]`) + 803-gate exporter route (scope limited to 5 boundary witnesses, not all `2^64` inputs) | `lean`, `rustc`, `satSolver` |
| `q118.direct_samples` | 451-point (`451 / 2^64`) `Blaster::cycled` vs [`CycleReference.java`](../lean-trial-jvm/CycleReference.java) arbitrary-precision JVM comparison (`offset = 0` & `offset = i64::MAX`) | Standalone `CycleReference` (`candidates`/`reference` modes; zero static or reflective load of `Whole` or `Cycles`) + [`probe_driver.rs`](../lean-trial-jvm/probe_driver.rs) (`run_direct`) + [`run_trial.py`](../lean-trial-jvm/run_trial.py) + 24-file core Rust route (conservatively coupled to the 229-file `jvmcontract` crate) | `rustc`, `javac`, `jdk`, `satSolver` |
| `q118.whole_caller` | [`Whole.java`](../../../lib/tests/fixtures/arithmetic/Whole.java) & [`Cycles.java`](../../../lib/tests/fixtures/arithmetic/Cycles.java) real-JVM observations, witness replays, 18 `property::run` native caller checks, and `--proof-transcript` CLI control | `Whole.java`, `Cycles.java`, `CycleReference caller` (reflectively loading `Whole` and `Cycles`), `probe_driver.rs` (`run_caller_claim` -> `crate::property::run`), `jvmcontract` CLI (`main.rs`), and 220 direct Rust + compile-time embedded `lib/models/**` & `lib/solvers/bitwuzla/build.json` files | `rustc`, `javac`, `jdk`, `satSolver` |

## Independent Route Audit & Observed Limitations in the Real Records

### 1. Actual Workspace Base Comparison & Unchecked `checkout_lib_tree_sha256` Drift

Comparing the landed receipts directly on the current checkout with explicit baseline tool evidence
([`fixtures/baseline-tools.json`](fixtures/baseline-tools.json)):

- All 5 slices remain **`justified_on_new_inputs`** (`lib/src` Git tree SHA-1 is still
  `39443d9cc4caae9cd2a4cd493dd54285eeaa167e`, and every Lean, Rust crate, embedded model, and Java
  fixture input matches). Only `q114.math_model` has **0** unpinned baseline inputs; the other 4
  slices explicitly record their reliance on an authentic `prior_tree` for the known baseline gaps
  left unpinned by the original receipts (pass `--strict-receipt-pins` to withhold positive reuse on
  those 4 slices as well).
- Q118's recorded `evidence_lock.checkout_lib_tree_sha256`
  (`c010b2190a620f2a064c22f5594282c02cfba8cc990d1300950f4a3f52bfb154`) differs from the live
  component-sorted `Path` walk (`b19c752ffc8d...`). Because Q118's `tree_manifest_sha256(lib)` walks
  every file on disk under `lib/` excluding only `lib/target`—including untracked bytecode caches
  (`__pycache__`), `lib/tests/`, `lib/tools/`, and `lib/benchmark/`—and stores only a single
  collapsed SHA-256 with **no saved per-file manifest**, that drift cannot be attributed solely to
  specific tracked edits from the hash alone, and `verify_evidence_freshness` never checks it.

### 2. Observed Pin & Freshness Gaps

- **Q118 `verify_evidence_freshness` checks only 13 files and misses 213 direct caller-route files**:
  Walking `lib/Cargo.toml` -> `src/lib.rs` & `src/main.rs` discovers **176** `.rs` module files and
  **48** external `include_bytes!` / `include_str!` assets (`lib/Cargo.lock`, 40 embedded
  `lib/models/classes/**/*.class` files in `lib/src/models.rs`, 5 `lib/models/contracts/*` files in
  `lib/src/contract_library.rs`, `lib/models/observer.zip` in `lib/src/observed/helper.rs`, and
  `lib/solvers/bitwuzla/build.json` in `lib/src/bmc/bitwuzla.rs`), plus 4 internal
  `lib/src/observed/*.java` files (**229** crate inputs total). Q118's 13-file `source_sha256` list
  omits **213** direct caller-route inputs—including [`lib/src/property.rs`](../../../lib/src/property.rs),
  which `probe_driver.rs` calls directly—so `verify_evidence_freshness` falsely reports `FRESH` when
  `lib/src/property.rs` or an embedded `lib/models/classes/*.class` file changes.
- **Q118 `verify_evidence_freshness` treats missing/empty tool versions as `FRESH` and ignores `javac` and nested `jdk` fields**:
  Lines 533–540 of `verification/experiments/lean-trial-jvm/run_trial.py` guard version checks with
  `if actual_jdk and ...` and `if actual_rustc and ...`, so an empty or unparsed tool version passes
  as `FRESH`, `evidence_lock.tools.javac` (`javac 25.0.5`) is never compared, and nested
  `evidence_lock.tools.jdk` fields (`java_version`, `java_runtime_version`, `java_vm_name`,
  `java_vm_version`, `java_vendor`) are never cross-checked against outer `tools.java_runtime_version`
  or candidate VM/vendor attributes. In `recheck_evidence.py`, any missing, empty, or contradictory
  tool identity yields `missing_input_blocks_reuse` (never a positive decision).
- **Q114 `verify_trial_revision` omits 48 producer/embedded inputs, leaves `rustcVersion` unchecked, and over-pins `Whole.java`**:
  Q114 pins `lib/src` as a whole Git tree (`39443d9cc4...`), catching `lib/src/property.rs`, but
  omits [`check_trial.py`](../lean-trial-lean/check_trial.py) (which holds `RUST_EXPORTER_SOURCE`
  and `BRANCH_PROBE_HOOK`) and the **47** external `lib/models/**` and
  `lib/solvers/bitwuzla/build.json` files embedded into `libjvmcontract` at compile time. It also
  records `rustcVersion` without comparing it against live `rustc`, over-pins `Whole.java` despite
  never copying or compiling `Whole.java`, hashes a monolithic 2-module `modelId`, and checks the
  803-gate Boolean DAG at only 5 boundary witnesses (`results.json` strips the gate arrays).

### 3. Recommended Minimal Evidence Additions (Out of Scope to Implement in Q114/Q118)

1. **Per-module Lean `modelId` + exporter pin (`Q114`)**: Record `moduleModelIds.CycleEncoding` and
   `moduleModelIds.ExportedBridge` alongside the combined `modelId`, pin `check_trial.py` SHA-256,
   remove `Whole.java` from Q114's execution pins, and compare `rustcVersion` explicitly.
2. **Canonical 803-gate DAG digests in `Q114 results.json`**: Store SHA-256 digests of
   `(defs, wordLits, condLits)` for `offset0` and `offsetMax` so conservative `lib/src` edits that
   emit the exact same 803-gate circuit can short-circuit without Lean re-elaboration.
3. **Crate + embedded-asset manifest & strict tool check in `Q118`**: Replace the unchecked `lib/`
   digest with a checked Cargo crate input digest covering `lib/Cargo.toml`, `lib/Cargo.lock`,
   `lib/src/**`, `lib/models/**`, and `lib/solvers/bitwuzla/build.json`; require non-empty matching
   `rustc`, `javac`, and `java_runtime_version` (or `input-lock.json` JDK tree digest); and scope
   `Whole.java` / `Cycles.java` to `caller_comparison` so `direct_comparison` survives caller-only
   fixture edits.

## Worked Comparison & Repeatable Controls Summary

All 35 cases in [`results/worked-comparison.json`](results/worked-comparison.json) run offline in
[`check_recheck.py`](check_recheck.py) under a runtime guard blocking `subprocess.Popen`,
`subprocess.run`, `subprocess.check_output`, and `os.system`, using isolated physical fixtures under
`~/.cache/in-the-loop/evidence-recheck-q143/` that are restored and re-verified after each edit:

| Case | `q114.math_model` | `q114.export_binding` | `q114.sampled_gates` | `q118.direct_samples` | `q118.whole_caller` | Key Distinction & Existing Check Finding |
|---|---|---|---|---|---|---|
| `01` / `02` Same-input baselines (checkout & isolated fixture) | `justified` | `justified` | `justified` | `justified` | `justified` | Diagnoses Q118's unchecked `checkout_lib_tree_sha256` drift (collapsed `Path`-sorted walk with no saved manifest) |
| `03` Changed listed cycle file (`lib/src/bmc/bits/cycles.rs`) | **`justified`** | `revalidate` (direct) | `revalidate` (direct) | `revalidate` (direct) | `revalidate` (direct) | Changed Rust pin does not refute `CycleEncoding` (`imports: []`); historical receipts stay retainable |
| `04` Omitted caller-route source (`lib/src/property.rs`) | **`justified`** | `revalidate` (**conservative**) | `revalidate` (**conservative**) | `revalidate` (**conservative**) | `revalidate` (**direct**) | Exposes Q118 `verify_evidence_freshness` false `FRESH` (`LACKS_INFORMATION_FALSE_FRESH`) |
| `05` Removed Rust dependency (`lib/src/bmc/sums.rs`) | **`justified`** | `blocked` (missing) | `blocked` (missing) | `blocked` (missing) | `blocked` (missing) | Missing dependency blocks candidate reuse without invalidating historical retention |
| `06` Removed Lean inspector (`lib/lean/Inspect.lean`) | `blocked` (missing) | `blocked` (propagated) | `blocked` (propagated) | **`justified`** | **`justified`** | Uncertainty propagates across `imports: ["CycleEncoding"]`; Q118 JVM slices survive |
| `07` / `08` Changed Lean policy (`foundational-v1.json`) or recipe import | `revalidate` (direct) | `revalidate` (**propagated**) | `revalidate` (**propagated**) | **`justified`** | **`justified`** | Propagates Lean policy/import change to `ExportedBridge` while preserving Q118 |
| `09` Changed JVM identity (`25.0.5+8-LTS` -> `21.0.13+9-LTS`) | **`justified`** | **`justified`** | **`justified`** | `revalidate` (direct) | `revalidate` (direct) | All 3 Q114 slices survive a JDK change; both Q118 slices revalidate |
| `10` Missing / empty JVM identity (`javaRuntimeVersion: ""`) | **`justified`** | **`justified`** | **`justified`** | `blocked` (ambiguous) | `blocked` (ambiguous) | Never becomes positive; exposes Q118 `if actual_jdk:` empty-string `FRESH` defect |
| `11` Unrelated documentation edit (`docs/architecture.md`, Q118 `README.md`) | **`justified`** | **`justified`** | **`justified`** | **`justified`** | **`justified`** | Zero false invalidations |
| `12` Independent change A — embedded model `.class` (`Long$LongCache.class`) | **`justified`** | `revalidate` (**conservative**) | `revalidate` (**conservative**) | `revalidate` (**conservative**) | `revalidate` (**direct**) | Caught via `include_bytes!` route; **both** Q114 `verify_trial_revision` and Q118 `verify_evidence_freshness` miss it |
| `13` Independent change B — caller fixture (`Whole.java`) | **`justified`** | **`justified`** | **`justified`** | **`justified`** | `revalidate` (**direct**) | 4/5 slices survive; exposes Q114 over-pinning `Whole.java` and Q118 whole-receipt invalidation |
| `14` Independent change C — `rust_dag_five_points_offsetMax` recipe edit | **`justified`** | `revalidate` (**conservative**) | `revalidate` (**direct**) | **`justified`** | **`justified`** | Distinguishes `sampled_gates` (direct) from `export_binding` (conservative monolithic `modelId`) and `math_model` (justified) |
| `15` Held-out unaffected code (`WordLemmas.lean`, `lrat_wire.rs`, `factory/commands/now.py`) | **`justified`** | **`justified`** | **`justified`** | **`justified`** | **`justified`** | Unimported `lib/lean/` and `lib/tests/` code edits trigger zero false rechecks |
| `16` Single dirty tree (`--prior-root` == `--candidate-root` with dirty `property.rs`) | **`justified`** | `revalidate` (**conservative**) | `revalidate` (**conservative**) | `revalidate` (**conservative**) | `revalidate` (**conservative**) | Cross-check against Q114's `lib/src` Git tree SHA-1 pin catches single-tree dirty state |
| `17a` / `17b` Declared change sets (`complete_against_prior` vs `partial`) | `justified` / `unknown` | `revalidate` / `unknown` | `revalidate` / `unknown` | `revalidate` / `unknown` | `revalidate` / `unknown` | Complete change set matches physical snapshot; `partial` change set withholds positive reuse |
| `18` / `21` Corrupted Q114 receipts (`sorryAx`, duplicate decl replacing `offsetMax`, `null` deps) | `refused` | `refused` | `refused` | — | — | Exits `1` (`invalid_saved_evidence_record`), checking exact bound recipe inventory & axiom maps |
| `19` / `20` Q118 nested/outer JDK contradiction & candidate `javaVendor`/`javaVmVersion` edits | **`justified`** | **`justified`** | **`justified`** | `blocked` / `revalidate` | `blocked` / `revalidate` | Cross-checks nested `tools.jdk` vs outer runtime and candidate VM/vendor fields |
| `22` / `22c` Deleted `cycles.rs` receipt pin & `--strict-receipt-pins` baseline-gap mode | **`justified`** | **`justified`** / `unknown` | **`justified`** / `unknown` | `unknown` | `unknown` | Distinguishes new receipt pin omissions from known baseline gaps (`math_model` has 0 gaps) |
| `23` / `24` Declared directory removal (`lib/src/bmc/bits`) & dirty prior `Inspect.lean` | **`justified`** / `revalidate` | `blocked` / `revalidate` | `blocked` / `revalidate` | `blocked` / **`justified`** | `blocked` / **`justified`** | Expands directory prefixes against routes and cross-checks `prior_tree` against `modelId` |
| `25` Candidate `recipe.parameters.cycleSize` changed (`3 -> 4`) | `revalidate` (direct) | `revalidate` (**direct**) | `revalidate` (**direct**) | **`justified`** | **`justified`** | Distinguishes newly requested `cycleSize = 4` model while retaining `cycleSize = 3` historically |
| `26a` / `26b` Unpinned route inputs missing in **both** prior & candidate (`check_trial.py`, `Character.class`) | **`justified`** | `blocked` (missing) | `blocked` (missing) | **`justified`** / `blocked` | **`justified`** / `blocked` | Missing derived route inputs in both snapshots always block dependent uses |
| `27a` / `27b` Competing single-receipt zero pins (`Q114 cycles.rs` vs `Q118 lib/src`) | **`justified`** | `revalidate` / **`justified`** | `revalidate` / **`justified`** | **`justified`** / `revalidate` | **`justified`** / `revalidate` | Evaluates each receipt's pins independently and reports `crossReceiptPinConflicts` at `3452baff5660` |
| `28a`–`28c` Missing `lean.tool`, `rustc.version: null`, dropped `disposableRust.uninstrumented` | `refused` / **`justified`** | `refused` / `blocked` | `refused` / `blocked` | — / `blocked` / **`justified`** | — / `blocked` / **`justified`** | Safe null/type handling and slice-scoped historical payload checks without `KeyError`/`AttributeError` |
| `29` Contradictory `rustc.treeSha256` (`0000...`) vs `tool:rust-stable` in `input-lock.json` | **`justified`** | `blocked` (ambiguous) | `blocked` (ambiguous) | `blocked` (ambiguous) | `blocked` (ambiguous) | Cross-checks supplied `rustc`/`jdk` `lockId` & `treeSha256` against `input-lock.json` |

## Settling Checks Requiring Additional Execution Authority

`recheck_evidence.py` never executes probes or jobs itself, and no trial command should run during
offline invalidation analysis. When a slice requires future authorized revalidation on a live host
with an active user systemd bus (inline 5-minute, 4 GiB, zero-swap probe cap per
`CLAUDE.md#verification-jobs`), commands MUST write exclusively to fresh scratch under
`${TMPDIR:-$HOME/.cache/in-the-loop}` so the landed Q114 and Q118 receipts are never overwritten:

- **`q114.math_model`** (~45.5 s wall, ~2.7 s warm `.olean` inspect, ~1,588.7 MiB peak RSS; note
  that `check_trial.py --verify` checks hardcoded original `3452baff5660` pins up front and omits
  `registeredFalseProposition.status` from its stdout summary, so changed Lean candidates are
  checked directly through `lib/python/lean_kernel.py` into scratch `model.json`):
  ```sh
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
    python3 -B -c 'import os, sys; from pathlib import Path; sys.path.insert(0, "lib/python"); \
      import lean_kernel as k; base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/in-the-loop")); \
      out = base / "q143-lean-kernel-check"; \
      rec = k.check(k.load(Path("verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json")), out); \
      raise SystemExit(0 if rec["firstBlocker"] is None and rec["control"]["status"] == "false proposition rejected" else 1)'
  ```
- **`q114.export_binding` and `q114.sampled_gates`** (~16.4 s uninstrumented export, ~32.5 s branch
  probe, ~134 s full verify+mutations, ~2,250.7 MiB peak RSS; `check_trial.py --verify` stops at its
  hardcoded `3452baff5660` pin prerequisite on any changed Rust file and `--generate` rewrites files
  in place, so changed candidates require an isolated scratch copy under
  `${TMPDIR:-$HOME/.cache/in-the-loop}/q143-q114-candidate` after Filip's proof intake admits new
  reviewed pins, observing stdout `status == "ok"`, `checkedDeclarations == 18`, and
  `rustMutationsChecked == true`):
  ```sh
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
    python3 "${TMPDIR:-$HOME/.cache/in-the-loop}/q143-q114-candidate/verification/experiments/lean-trial-lean/check_trial.py" \
    --verify --with-rust-mutations
  ```
- **`q118.direct_samples` and `q118.whole_caller`** (~54.8 s full suite, ~1.92 s warm direct repeat,
  ~1,805.7 MiB build+link peak RSS; `run_trial.py` defaults `--out` to the landed
  `verification/experiments/lean-trial-jvm/results.json` itself even when ending open, so `--out`
  MUST point to fresh scratch):
  ```sh
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
    python3 verification/experiments/lean-trial-jvm/run_trial.py \
    --out "${TMPDIR:-$HOME/.cache/in-the-loop}/q143-new-results.json"
  ```

## Offline Reproduction Commands

```sh
# 1. Compare current checkout against landed Q114 & Q118 receipts (Markdown or JSON):
python3 -B verification/experiments/evidence-recheck/recheck_evidence.py \
  --candidate-tools verification/experiments/evidence-recheck/fixtures/baseline-tools.json \
  --markdown

# 2. Evaluate a declared change set offline:
python3 -B verification/experiments/evidence-recheck/recheck_evidence.py \
  --prior-tools verification/experiments/evidence-recheck/fixtures/baseline-tools.json \
  --change-set PATH_TO_CHANGE_SET.json --markdown

# 3. Verify all 35 worked comparison & isolated fixture controls against results/worked-comparison.json:
python3 -B verification/experiments/evidence-recheck/check_recheck.py --check
```
