# Q115: Kani Verification Trial for `Blaster::cycled`

Self-contained Rust + Kani 0.69.0 (CBMC 6.11.0) demonstration testing how much of `jvmcontract`'s production cycle-encoding rule ([`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs#L107-L170)) Kani can check directly, including the scaled-origin overflow fallback.

## Summary Verdict

- **Can Kani check the production cycle-encoding rule and detect a lost input?** **Yes, on a mechanically extracted word-level slice of `Blaster::cycled`; not by linking `jvmcontract` directly.**
- **What passes in plain `cargo kani` (zero `kani::assume` calls, all within the 5-minute / 4 GiB inline probe budget):**
  - Over an unconstrained symbolic signed 64-bit input `x: i64 = kani::any()` ($2^{64}$ values), both target requests on `width = 64`, full signed range `(-2^63, 2^63 - 1)`, cycle `size = 3`, and `Unit { size: 2, constant: 0, words: [] }`—**`offset = 0`** (`150.8s`, `1,139.0 MiB`, `8/8` `kani::cover!` satisfied) and **`offset = i64::MAX`** (`143.2s`, `1,181.0 MiB` in worker run; independently reproduced by reviewer `lc-r-2` inside the prescribed `systemd-run` 4 GiB / no-swap / `choom -n 500` / `timeout 300` scope in `153.4s`, `1,179.9 MiB`, `8/8` `kani::cover!` satisfied)—prove that the independent Euclidean witness $x = 2(3c + p) + r$ ($0 \le p < 3$, $0 \le r < 2$) satisfies every emitted condition (including the 65-bit `sum_fits` guard) and reconstructs $x$ without unintended wrap.
  - Explicit five-point harness (`i64::MIN`, `-1`, `0`, `1`, `i64::MAX`), count-indistinguishability proof (`(cycled, positions) == (1, 2)` on both paths), and solver-transcript gate proof (`Blaster::has_room_for(3)` is `true` normally and `false` when recording a transcript or in words mode) pass in `237.9s`, `1,749.8 MiB`.
  - Smaller-width comparison (`width = 8`, `offset = 0` vs `offset = 127` scaling to `origin = 254 > 127`) passes in `188.7s`, `1,463.6 MiB` (`5/5` `kani::cover!` satisfied), explicitly distinguished from the 64-bit proof.
  - Disposable branch-instrumented proof in scratch (`disposable_prove_branch_taken`, `166.5s`, `1,318.2 MiB`) proves `(entries, fallbacks) == (1, 0)` on `offset = 0` vs `(2, 1)` on `offset = i64::MAX`.
  - Removing only `|| !within((origin, origin), all(width))` in a throwaway scratch copy of `cycles.rs` causes `offset = i64::MAX` to **fail semantically** in `19.9s` (`540.1 MiB`), extracting concrete lost input **`x = 0`** (verified independently alongside `x = i64::MIN`), while a universal Kani proof over all $2^{66}$ unconstrained `(raw_c, raw_p, raw_r)` solver triples (`101.0s`, `807.2 MiB`) proves **`!all_conditions_hold` holds universally** (**total domain loss confirmed**).
  - Deliberately excluding a single interior value (`x != -1`, which the three-point regression [`large_offsets_leave_the_whole_input_range`](../../../lib/src/bmc/bits/cycles.rs#L1098-L1114) at `[0, i64::MIN, i64::MAX]` does not test and runtime step checking [`JVMCONTRACT_CHECK_STEPS=1`](../../../llm-dlc/loops/proof-01-arithmetic-results.md#L113) cannot see) fails semantically in `24.8s` (`538.8 MiB`) and extracts exact counterexample **`x = -1`**.

---

## Reproduction

Every inline probe must run inside the prescribed [5-minute, 4 GiB, no-swap, and OOM kill-order scope](../../../CLAUDE.md#verification-jobs):
`systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 COMMAND`.
[`run_trial.py`](run_trial.py) enforces this wrapper before launching any subprocess and **stops immediately** if `systemd-run --user --scope` is unavailable (never falling back to unscoped execution). Because two Kani invocations in the same target directory interfere with each other, run probes **sequentially** and give separate runs separate `CARGO_TARGET_DIR` paths under `~/.cache/in-the-loop/`.

### 1. Fast native equivalence & digest check (`rustc 1.99.1`, ~1–6s)

Cross-checks pinned Git object digests and compares the word-level slice against the unabstracted 11-file bit-blasted `Blaster` (`defs.len() == 803`: `2` reserved slots + `65` `Def::Input` bits + `736` synthesized Tseitin gates, emitting `2,515` CNF clauses) across `1,907` width-64 sample evaluations per offset (`1,873` distinct `i64` values; `3,814` evaluations across both offsets), all `256` width-8 (`i8`) values per offset (`512` evaluations), and `64` mixed boundary raw `(c, p, r)` tuples per offset (`128` evaluations total, covering valid tuples, invalid position `p = 3`, out-of-bounds cycles `c < first` / `c > last`, and edge-cycle `sum_fits` overflow tuples):

```bash
cd verification/experiments/lean-trial-kani
CARGO_TARGET_DIR="$HOME/.cache/in-the-loop/lean-trial-kani-target" \
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 cargo test --locked
```

### 2. Delivered Kani 0.69.0 proof harnesses (run one at a time)

```bash
cd verification/experiments/lean-trial-kani
export CARGO_TARGET_DIR="$HOME/.cache/in-the-loop/lean-trial-kani-kani-target"

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 cargo kani --harness prove_ordinary_offset_zero

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 cargo kani --harness prove_fallback_offset_i64_max

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 cargo kani --harness prove_explicit_endpoints_and_transcript_gate

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 cargo kani --harness prove_smaller_width_8_ordinary_and_fallback
```

### 3. Automated 6-stage trial & throwaway controls (`run_trial.py`)

[`run_trial.py`](run_trial.py) executes Stage 1 (`cargo test --locked`), Stage 2 (delivered Kani proofs + warm repeats), Stage 3 (disposable branch-counter proof in scratch), Stage 4 (stale-digest invalidation on `cycles.rs` and `sums.rs`, safeguard-removal failure + concrete playback + independent integer check + universal $2^{66}$ no-alternative proof + `offset = 0` survival), Stage 5 (`-1` exclusion playback + hidden-assumption `kani::cover!` check), and Stage 6 (minimal `HashMap` ICE and `Instant::now` FFI reproducers + failed-build control), all strictly under `~/.cache/in-the-loop/` and each wrapped in the prescribed `systemd-run --user --scope` 4 GiB / no-swap / `choom -n 500` / `timeout 300` scope:

```bash
# Quick native check only (no Kani):
CARGO_TARGET_DIR="$HOME/.cache/in-the-loop/lean-trial-kani-target" \
  python3 -B verification/experiments/lean-trial-kani/run_trial.py --quick-only

# Full 6-stage run writing structured JSON evidence (~28 minutes sequential):
CARGO_TARGET_DIR="$HOME/.cache/in-the-loop/lean-trial-kani-target" \
  python3 -B verification/experiments/lean-trial-kani/run_trial.py \
  --output verification/experiments/lean-trial-kani/trial-evidence.json
```

---

## Pinned Trial Revision and Automatic Evidence Invalidation

All five trials share reference commit `3452baff566016cbe55e4701094d2ba9606e7d02`. On workspace base `906e102609b9a99047f4e0d1cf0e24415ec2508b`, every relevant Git object is identical:

| Path | Pinned Git Object ID (`3452baff5660...` & `906e102609b9...`) | Checked By |
|---|---|---|
| `lib/src` (recursive Git tree) | `39443d9cc4caae9cd2a4cd493dd54285eeaa167e` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/src/bmc/bits/cycles.rs` | `666951a8ed545000db32a2091f1431af496fcd27` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/src/bmc/cycles.rs` | `9206b8b8e98e3e494c3d071c2936f825e2f175f8` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/src/bmc/bits/bounds.rs` | `ac6fa15ea1306ad924f63ad282125e7229248838` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/src/bmc/sums.rs` | `0e9e2e3227cc2cdf458f68cc05987ea4f30225b1` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/src/bmc/bits.rs` | `75ac4c9585d3ceedfafe48d4c6625674b8a2e699` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/Cargo.toml` | `018c659ce0c6def549a42530518f46f3280970cd` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/Cargo.lock` | `3fb71957bd8959f849791e2bb7dcb5d0216b4976` | `build.rs` + `verify_pinned_source_digests()` |
| `lib/tests/fixtures/arithmetic/Whole.java` | `cf485e12d3276e480865a0b9c714ed5219634756` | `build.rs` + `verify_pinned_source_digests()` |

**Scope of automatic invalidation:** `build.rs` emits `cargo:rerun-if-changed` for every file under `lib/src` and recomputes all blob and tree SHA-1 digests in pure Rust. All 3 integration tests in [`tests/trial_checks.rs`](tests/trial_checks.rs) and all 4 delivered Kani proof harnesses in [`src/lib.rs`](src/lib.rs) call `verify_pinned_source_digests()` first, failing immediately with `"stale evidence: <path> Git blob/tree changed from pinned trial revision"` (verified in Stage 4a on both mutated `bits/cycles.rs` and mutated `sums.rs::wrap`). Underlying library evaluation helpers (`BuiltTrialEncoder::build`, `evaluate_trial_request_at_witness`, `evaluate_trial_request_at_raw`) and disposable `--cfg lean_trial_disposable_*` control harnesses intentionally omit `verify_pinned_source_digests()` so throwaway scratch instrumentation and mutations can be evaluated when explicitly invoked.

---

## First Blockers When Linking Full `jvmcontract` Under Kani (Observed vs Hypothesized)

Attempting to verify `jvmcontract::bmc::bits::Blaster::cycled` directly by linking `lib/` under Kani encounters four distinct obstacles:

1. **Module visibility (`pub(in super::super)`, observed directly):** `Blaster::cycled`, `Shape`, and `Unit` are crate-internal to `jvmcontract::bmc` and not exported from `jvmcontract`'s crate root.
2. **Bundled `rustc 1.102.0-beta.1` compiler ICE on `std::collections::HashMap` (`RandomState`, observed directly in Stage 6a):** `Blaster` and `Sums` instantiate `HashMap<K, V>` with default `RandomState`. Compiling a minimal 6-line `HashMap::<i32, i32>::new()` harness under `~/.cargo/bin/kani` crashes Kani's bundled `rustc 1.102.0-beta.1 (0330530c0 2026-12-21)` (`internal compiler error: compiler/rustc_metadata/src/rmeta/decoder.rs:1513:26: AnonConst did not have any attributes stored`, `0.45s`).
3. **Foreign C/C++ FFI (`Instant::now` observed in Stage 6b; C++ CaDiCaL inspected structurally):**
   - Caller `bmc::cycles::check` calls `std::time::Instant::now()`; compiling a 5-line `Instant::now()` harness under `~/.cargo/bin/kani` fails CBMC verification with `call to foreign "C" function clock_gettime is not currently supported by Kani` (Stage 6b, `6.62s`).
   - `Blaster::new()` in [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs) both calls `clock_cost()` (`Instant::now()`, line 495) and constructs `super::sat::Cadical::new()`, linking the C++ CaDiCaL solver via `extern "C"` FFI. Kani was not run directly against `Blaster::new()` because visibility and the `RandomState` ICE stop compilation earlier; in `bitblasted_ref` (`cargo test`), `Cadical::new()` is replaced mechanically by pure-Rust `ClauseRecorder`.
4. **Memory blowup above the 4 GiB inline probe cap with `std::vec::Vec` (observed in an early unscoped exploratory probe; root-cause explanation is our diagnosis):**
   - Before enforcing the 4 GiB cgroup cap, an exploratory word-slice build that left `Shape::units` / `Unit::words` as heap `std::vec::Vec` reached **`4,382.8 MiB` RSS** (> 4 GiB inline limit) and was not rerun. Replacing `Vec` / `vec!` in `cycles.rs` with fixed-capacity stack `SmallVec<N, T>`, packing `Bits` into `u128`, and using a dense 4-word `Sum` reduced `prove_ordinary_offset_zero` to `150.8s` and `1,139.0 MiB` RSS. Our diagnosis is that heap allocation through `kani_lib.c`'s untyped byte-buffer `malloc` prevents CBMC `symex` from constant-folding `unit.size = 2` into `div_euclid` and exceeds CBMC's 64-element field-sensitivity threshold.

---

## Architecture of the Mechanically Bound Slice

[`build.rs`](build.rs) extracts the production arithmetic and branching spans at compile time into `OUT_DIR`:

- **Verbatim extracted production code:**
  - [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs#L1-L185): `POSITIONS`, `PLACES`, `DEPTH`, `Unit`, `Shape`, `Cycled`, `Position`, `Of` bitflags, `Blaster::cycled` (lines 107–170), `Blaster::part` (lines 173–181), and `Blaster::has_room_for` (lines 183–185), with only `Vec` / `vec!` tokens mechanically substituted by fixed-capacity stack `SmallVec<N, T>` / `svec!`.
  - [`lib/src/bmc/bits/bounds.rs`](../../../lib/src/bmc/bits/bounds.rs#L1-L97): `Range`, `ANY`, `gcd`, `all`, `within`, `plus`, `times`, and helper range operations, verbatim.
  - [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs#L11-L50): `TERMS` and modular `wrap(v: i128, width: usize) -> i128`, verbatim.
- **Small word-level abstractions in [`src/lib.rs`](src/lib.rs) and what each replaces:**
  1. `SmallVec<N, T>` (`N <= 5`, `<= 16` scalar leaves per array): replaces heap `std::vec::Vec` inside `cycles.rs`.
  2. Single-scalar `Bits(u128)` handle: replaces `Vec<Lit>` gate vectors in `bits.rs`, recording bit width, fresh input slot (`Fresh` / `Sext` / `Zext`), constant value, or DAG expression node (`add`, `sub`, `mul`).
  3. Loop-free 4-word `Sum` + structure-of-arrays `Sums` + shift-add `checked_mul_small` (`|factor| < 16`): replaces `HashMap`-memoized `Sums` (`sums.rs`), preserving exact `i128` checked overflow semantics, static/tightened word bounds (`limits`, `reach`, `tighten_bounds`, `fits`), and `sum_fits` wide-circuit width selection (`129 - most.leading_zeros()`).
  4. Word-level DAG evaluator (`evaluate_arith`, `holds_at`, `raw_inputs_from_moved`): evaluates emitted `slt` / `sle` comparisons, `sum_fits` at exact computed `wide` width (`65` bits normally, `66` bits on the safeguard-removed mutation), and reconstructed `word` value using two's-complement `wrap_fast` modular arithmetic.
- **Exact production code left outside the Kani harness:**
  - Bit-level Tseitin gate synthesis (`736` gate definitions, `2,515` CNF clauses) and gate optimization/model evaluation in [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs), plus C++ CaDiCaL SAT solving in [`lib/src/bmc/sat.rs`](../../../lib/src/bmc/sat.rs).
  - Arbitrary-arity `HashMap`-backed `Sums` / `Linear` deduction in [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs) and [`lib/src/bmc/linear.rs`](../../../lib/src/bmc/linear.rs).
  - Caller orchestration in [`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs) (`check`, `Engine::in_cycles`, `Engine::cycled_parameters`, `Engine::at_a_position`) and post-encoding path queries in [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs#L188-L1035) (`widened`, `repeated`, `source`, `position_where`, `position_beside`).
- **Proved vs tested vs assumed:**
  - **Proved by Kani (`2^64` inputs, zero `kani::assume` calls):** All integer/Euclidean range calculations, overflow-fallback branching, fresh bit-width allocations (`[62, 2, 1]`), linear `Sum` coefficients/constants, `sum_fits` wide-width selection (`65` bits), and word-level condition satisfaction + exact `x` reconstruction in `Blaster::cycled` for both `offset = 0` and `offset = i64::MAX` (plus universal $2^{66}$ unsatisfiability on the safeguard-removed mutation).
  - **Tested by `cargo test --locked` (`rustc 1.99.1`):** Bit-for-bit agreement between the word-level slice and the unabstracted 11-file bit-blasted `Blaster` (`803` `defs` = `2` reserved + `65` input bits + `736` Tseitin gates; `2,515` clauses) across `1,907` width-64 sample evaluations per offset (`1,873` distinct `i64` values), all `256` width-8 (`i8`) inputs per offset, and `64` mixed boundary raw `(c, p, r)` tuples per offset (`128` evaluations total).
  - **Trusted / assumed:** Soundness of Kani 0.69.0 / CBMC 6.11.0, equivalence of `bits.rs` Tseitin gate circuits and model translation to two's-complement modular word arithmetic outside the tested points, caller `Shape` construction in `Engine::cycled_parameters`, and MIR parity between Kani's `rustc 1.102.0-beta.1` (`beta-2026-12-22`) and project `rustc 1.99.1` on primitive integer/Euclidean operations.

---

## Independent Witness, Compiler/Unwind Settings, and Check Exceptions

- **Why $x = 2(3c + p) + r$ covers all $2^{64}$ signed `i64` inputs without overflow:**
  - Every target harness starts with `let x: i64 = kani::any();` and **zero `kani::assume` calls**.
  - `q2 = x.div_euclid(2)`, `r = x.rem_euclid(2)`, `c = q2.div_euclid(3)`, `p = q2.rem_euclid(3)` divides by positive divisors `2` and `3`, never overflowing `i64` (at `x = i64::MIN = -2^63`, `q2 = -2^62`, `r = 0`, `c = -1_537_228_672_809_129_302`, `p = 2`).
  - Every $x \in [-2^{63}, 2^{63}-1]$ has unique $(c, p, r)$ with $0 \le r < 2$, $0 \le p < 3$, and $c \in [-1\,537\,228\,672\,809\,129\,302,\; 1\,537\,228\,672\,809\,129\,301] \subset [-2^{61}, 2^{61}-1]$ (fitting 62-bit signed `fresh(62)`).
- **Compiler, unwind, and reachability settings (including playback exception and `(29 unreachable)`):**
  - `[profile.dev] opt-level = 2` in [`Cargo.toml`](Cargo.toml) simplifies dead MIR temporaries while Kani enforces `-C overflow-checks=on` and `-C debug-assertions=on`.
  - Every harness carries `#[kani::unwind(6)]` with Kani's default **`--unwinding-assertions` ON** (`0` unwinding failures across all runs; fixed capacities `SmallVec` `<= 5`, `MAX_NODES = 16`, `MAX_CONDS = 8`).
  - **Assertion reachability & `(29 unreachable)`:** All 4 delivered harnesses (plus `disposable_prove_branch_taken`, `disposable_mutation_rules_out_all_alternatives`, `disposable_mutation_ordinary_offset_zero_still_passes`, and `disposable_hidden_assume_caught_by_cover`) run with Kani's default **`--assertion-reach-checks` ON**. In `prove_ordinary_offset_zero` and `prove_fallback_offset_i64_max`, CBMC checks `3,071` properties (`0` failed): `3,042` reachable checks pass and **`29` checks outside the exercised helper paths** are reported `(29 unreachable)`—specifically [`src/lib.rs`](src/lib.rs) lines `142–143` (`SmallVec::get_at` out-of-bounds assertion/indexing), `217` (`SmallIter::next` bounds path), `395–396` (`static_bounds_of` `BitsKind::Zext` `p >= w` branch), `851` (`LeafFlags::insert` duplicate-variable update), `881` (`wrap_fast` fallback arm), `1073` (`Blaster::zext` non-fresh/non-constant panic arm), and `1199` (`Blaster::sum_fits` `None` overflow fallback), together with standard-library / Kani model paths—while **every target assertion and all `21` delivered `kani::cover!` properties** (`8/8` on `offset = 0`, `8/8` on `offset = i64::MAX`, `5/5` on `width = 8`) are reachable and **`SATISFIED`**.
  - **Concrete-playback flag exception (`Stage 4b` & `Stage 5a`):** Only the two counterexample-extraction runs (`disposable_mutation_target_fails` and `disposable_minus_one_exclusion_detected`) pass `--no-assertion-reach-checks -Z concrete-playback --concrete-playback=print -Z unstable-options --cbmc-args --slice-formula` (with `--cbmc-args --slice-formula` placed last as required by `cargo kani`), because `-Z concrete-playback` disables CBMC's default formula slicer and an early unsliced playback probe reached `4,490.7 MiB` RSS; re-enabling `--slice-formula` keeps playback at `~539–540 MiB` RSS while verifying the single failing `"target_claim: ..."` assertion (`failed_checks == 1`) and extracting concrete `i64` bytes.

---

## Measured Results and Collection Context (`trial-evidence.json`)

**Provenance distinction:** The saved [`trial-evidence.json`](trial-evidence.json) measurements below were collected at `2026-12-27T13:42Z` in the worker's Antigravity client sandbox (where `$DBUS_SESSION_BUS_ADDRESS` / `$XDG_RUNTIME_DIR` are absent) under Python `timeout=300` and post-hoc `RUSAGE_CHILDREN` RSS checks (`<= 1,749.8 MiB` across all 6 stages), *before* [`run_trial.py`](run_trial.py) was hardened to fail closed whenever `systemd-run --user --scope` is unavailable. Reviewer `lc-r-2` independently executed five probes inside the prescribed `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300` scope (`prove_fallback_offset_i64_max`: `153.37s`, `1,179.9 MiB`, `3,042` passed / `0` failed / `29` unreachable, `8/8` covers; `prove_ordinary_offset_zero`: `174.51s`, `1,139.1 MiB`, `3,042` passed / `0` failed / `29` unreachable, `8/8` covers; `disposable_prove_branch_taken`: `147.90s`, `1,318.8 MiB`, `3,035` passed / `0` failed / `28` unreachable; `disposable_mutation_target_fails` playback `x = 0`: `22.59s`, `539.4 MiB`, `3,045` passed / `1` failed; `disposable_mutation_rules_out_all_alternatives`: `94.62s`, `807.8 MiB`, `2,960` passed / `0` failed / `28` unreachable).

| Stage & Check | Verdict / Classification | Wall Time | Peak RSS | Notes |
|---|---|---:|---:|---|
| `[1]` `cargo test --locked` | `passed` | `1.10s` | `99.5 MiB` | Digest pins + 736-gate (`803`-def) cross-check |
| `[2]` `prove_explicit_endpoints_and_transcript_gate` | `verification_successful` | `237.90s` (warm `236.59s`) | `1,749.8 MiB` | Cold build + 5 explicit endpoints + `has_room_for` |
| `[2]` `prove_smaller_width_8_ordinary_and_fallback` | `verification_successful` | `188.74s` | `1,463.6 MiB` | `width = 8` (`i8`), `5/5` `kani::cover!` satisfied |
| `[2]` `prove_ordinary_offset_zero` | `verification_successful` | `150.77s` (warm `137.82s`) | `1,139.0 MiB` | Full `width = 64` (`2^64` `i64`), `8/8` `cover!` |
| `[2]` `prove_fallback_offset_i64_max` | `verification_successful` | `143.15s` (`153.37s` scoped) | `1,181.0 MiB` (`1,179.9 MiB` scoped) | Full `width = 64` fallback (`2^64` `i64`), `8/8` `cover!` |
| `[3]` `disposable_prove_branch_taken` | `verification_successful` | `166.46s` | `1,318.2 MiB` | `(1, 0)` on `offset = 0` vs `(2, 1)` on `offset = i64::MAX` |
| `[4a]` `changed_digest_invalidation` | `changed_source_digest` | `11.28s` / `12.42s` | `512.0 MiB` | Rejects modified `cycles.rs` and modified `sums.rs::wrap` |
| `[4b]` `disposable_mutation_target_fails` | `semantic_verification_failed` | `19.88s` | `540.1 MiB` | Safeguard removed -> fails `target_claim`, extracts **`x = 0`** |
| `[4c]` `disposable_mutation_rules_out_all_alternatives` | `verification_successful` | `101.04s` | `807.2 MiB` | All $2^{66}$ raw `(c, p, r)` unsatisfied (**domain loss confirmed**) |
| `[4d]` `disposable_mutation_ordinary_offset_zero_still_passes` | `verification_successful` | `103.97s` | `809.6 MiB` | `offset = 0` unaffected when safeguard removed |
| `[5a]` `disposable_minus_one_exclusion_detected` | `semantic_verification_failed` | `24.76s` | `538.8 MiB` | Single excluded point in $2^{64}$ -> extracts **`x = -1`** |
| `[5b]` `disposable_hidden_assume_caught_by_cover` | `verification_successful` (`2 UNSATISFIABLE` covers) | `122.32s` | `787.9 MiB` | `kani::cover!` exposes accidental `kani::assume(x >= 0)` |
| `[6a]` `hashmap_random_state_rustc_ice` | `compiler_ice` | `0.45s` | `175.6 MiB` | `rustc 1.102.0-beta.1` `rmeta/decoder.rs:1513` ICE |
| `[6b]` `instant_now_clock_gettime_ffi` | `unsupported_feature` | `6.62s` | `371.2 MiB` | Foreign `"C"` `clock_gettime` unsupported |
| `[6c]` `failed_build_classification` | `failed_build` | `2.76s` | `181.1 MiB` | Compile error cleanly separated from semantic failure |

### Why Safeguard Removal Loses Every Input

With `offset = i64::MAX` ($2^{63}-1$), `ends = (-2^62, 2^62 - 1)`, `first = -2^62`, and `last = -1_537_228_672_809_129_302` both fit inside `i64`, so `within((first, last), all(64))` is **`true`**! Only `!within((origin, origin), all(64))` catches `origin = 2 * i64::MAX = 2^64 - 2 > i64::MAX`. Removing that clause allocates 63-bit signed `cycles` (`sle(-2^62, cycles)` folds to `TRUE`, leaving **3** emitted conditions), wraps `origin` modulo $2^{64}$ to constant **`-2`**, and emits `sum_fits` at `wide = 66` bits on $-2 + 6c + 2p + r$. For $c \le -1\,537\,228\,672\,809\,129\,302$, $p \le 2$, $r \le 1$, the maximum 66-bit sum is $-2 + 6(-1\,537\,228\,672\,809\,129\,302) + 4 + 1 = -2^{63} - 1 = \text{i64::MIN} - 1 < \text{i64::MIN}$:

- At **`x = 0`** (extracted by Kani playback): witness `(0, 0, 0)` violates `c <= -1_537_228_672_809_129_302` while its wrapped sum `-2` fits `i64` (`-2 != 0`).
- At **`x = i64::MIN`**: witness `(-1_537_228_672_809_129_302, 2, 0)` satisfies `first <= c <= last`, and fails `sum_fits` because `-2^63 - 2 < i64::MIN`.
- Across **all $2^{66}$ raw solver triples**, `sum_fits` and `c <= last` have empty intersection, so the guarded domain is unsatisfiable.

---

## Future Deferred Proposal: Full Bit-Blasted Circuit Probe (Not Present in Deliverable, Unsubmitted)

**Runnable deliverable vs future proposal:** The runnable deliverable in this directory is the word-level Kani proof suite in [`src/lib.rs`](src/lib.rs) paired with the native `rustc 1.99.1` 11-file bit-blasted `cargo test --locked` equivalence cross-check in [`src/bitblasted_ref.rs`](src/bitblasted_ref.rs). Running Kani/CBMC directly over `bitblasted_ref` (`736` Tseitin gates / `803` `defs` entries, `2,515` CNF clauses) is **not** implemented in the committed crate and **no job was submitted**.

Turning `bitblasted_ref` into a queued Kani job (`deferred_prove_bitblasted_cycled_width_64`) would require resolving the following source preconditions first:

1. **Unresolved source & build preconditions (not applied in this tree):**
   - **Enable `bitblasted_entry.rs` generation under opt-in Kani cfg:** [`build.rs`](build.rs#L563) currently skips generating `OUT_DIR/bitblasted_entry.rs` whenever `CARGO_CFG_KANI` is set (`if env::var_os("CARGO_CFG_KANI").is_none()`). Change that guard to `if env::var_os("CARGO_CFG_KANI").is_none() || env::var("LEAN_TRIAL_KANI_DEFERRED_BITBLASTED").as_deref() == Ok("1")`, emit `println!("cargo:rustc-cfg=lean_trial_deferred_bitblasted");` when `LEAN_TRIAL_KANI_DEFERRED_BITBLASTED=1`, register `'cfg(lean_trial_deferred_bitblasted)'` in [`Cargo.toml`](Cargo.toml), and gate `pub mod bitblasted_ref;` in [`src/lib.rs`](src/lib.rs#L81) with `#[cfg(any(not(kani), lean_trial_deferred_bitblasted))]`.
   - **Eliminate `RandomState` in both `HashMap` and `HashSet`:** In `build.rs::transform_bitblasted_file`, rewrite `std::collections::HashMap` **and** `std::collections::HashSet` (plus `HashMap::new()` / `HashSet::new()` constructors, which exist only for `RandomState`) across `bits.rs`, `bits/bounds.rs`, `bits/cycles.rs`, `bits/trials.rs`, and `sums.rs` to use `std::hash::BuildHasherDefault<GateHasher>` (matching `linear.rs` lines 33–34) so `rustc 1.102.0-beta.1` does not hit the `RandomState` metadata ICE (Stage 6a).
   - **Stub `std::time::Instant::now()` (`clock_gettime`):** In `build.rs::transform_bitblasted_file`, replace `clock_cost()` (`bits.rs` line 495, called unconditionally by `Blaster::new()`) and timing `Instant::now()` sites in `bits.rs`, `bits/cycles.rs`, and `bits/trials.rs` with `std::time::Duration::ZERO` so CBMC never reaches foreign `"C"` `clock_gettime` (Stage 6b).
   - **Unverified CBMC heap precondition:** `bitblasted_ref` retains heap `Vec<Lit>`, `Vec<Def>`, and `Vec<Unit<Bits>>`, which may still exhaust CBMC `symex` memory or time even inside a 16 GiB queued job.
2. **Proposed self-contained deferred harness snippet (to append to [`src/lib.rs`](src/lib.rs) once preconditions in (1) are applied):**
   ```rust
   #[cfg(all(kani, lean_trial_deferred_bitblasted))]
   #[kani::proof]
   #[kani::unwind(1024)]
   fn deferred_prove_bitblasted_cycled_width_64() {
       crate::binding::verify_pinned_source_digests();
       let x: i64 = kani::any();
       let (c, p, r) = crate::word_slice::witness_parts_for_x(x);
       for offset in [0i64, i64::MAX] {
           let res = crate::bitblasted_ref::run_bitblasted_at_witness(64, offset, [c, p, r]);
           assert!(res.all_conditions_hold);
           assert_eq!(res.reconstructed, x);
       }
   }
   ```
3. **Direct invocation (for a queued job step after (1) and (2), never inline):**
   `CARGO_TARGET_DIR="$TMPDIR/kani-bitblasted" LEAN_TRIAL_KANI_DEFERRED_BITBLASTED=1 cargo kani --harness deferred_prove_bitblasted_cycled_width_64`
   from `verification/experiments/lean-trial-kani`.
4. **Queue submission command (`jobs/pipeline.py submit`, unsubmitted):**
   ```bash
   python3 jobs/pipeline.py submit \
     --purpose verify \
     --phase proof \
     --kind library \
     --network none \
     --cwd verification/experiments/lean-trial-kani \
     --cpus 4 \
     --memory 12G \
     --memory-limit 16G \
     --duration 30m \
     --timeout 60m \
     --disk 8G \
     --title "Kani bit-blasted Blaster::cycled width-64 check" \
     --description "Deferred CBMC check of 11-file bit-blasted Blaster::cycled (736 gates, 2515 clauses) on offsets 0 and i64::MAX after deterministic BuildHasher and Instant stubs" \
     --expected "VERIFICATION:- SUCCESSFUL with 0 failed checks on deferred_prove_bitblasted_cycled_width_64, or documented CBMC symex memory/time exhaustion on Vec<Lit> gates" \
     --estimate-notes "Exceeds 5m/4G inline cap; early Vec<Unit> slice probe reached 4382.8 MiB RSS before gate unwinding" \
     --run 'CARGO_TARGET_DIR="$TMPDIR/kani-bitblasted" LEAN_TRIAL_KANI_DEFERRED_BITBLASTED=1 cargo kani --harness deferred_prove_bitblasted_cycled_width_64'
   ```

## Recommendation

**Reuse this mechanically bound word-level Kani slice for targeted boundary/overflow completeness checks on self-contained arithmetic encoder rules (`cycles.rs`, `bounds.rs`, `sums.rs::wrap`), paired with a `cargo test` cross-check against `Blaster`; do not rely on Kani as the primary verifier for the full `jvmcontract` crate.** Kani excels at exhaustive 64-bit / 128-bit two's-complement boundary verification (`2^64` inputs in ~2.5 min, catching single-point `-1` exclusions and `origin` wrap bugs that 3-point regressions and runtime step checking miss), while `HashMap` beta-compiler ICEs, C++ solver FFI, and `Vec` heap blowup require mechanical slicing per rule and leave Tseitin bit-blasting equivalence to native cross-testing or a separate theorem-proving/certificate approach.
