# Q115: Kani Verification Trial for `Blaster::cycled`

Self-contained Rust + Kani 0.69.0 (CBMC 6.11.0) demonstration testing how much of `jvmcontract`'s production cycle-encoding rule ([`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs#L107-L170)) Kani can check directly, including the scaled-origin overflow fallback.

## Summary Verdict

- **Can Kani check the production cycle-encoding rule and detect a lost input?** **Yes, on a mechanically extracted word-level slice of `Blaster::cycled`; not by linking `jvmcontract` directly.**
- **What passes in plain `cargo kani` (zero `kani::assume` calls, all within the 5-minute / 4 GiB inline probe budget):**
  - Over an unconstrained symbolic signed 64-bit input `x: i64 = kani::any()` ($2^{64}$ values), both target requests on `width = 64`, full signed range `(-2^63, 2^63 - 1)`, cycle `size = 3`, and `Unit { size: 2, constant: 0, words: [] }`—**`offset = 0`** (`150.8s`, `1,139.0 MiB`, `8/8` `kani::cover!` satisfied) and **`offset = i64::MAX`** (`143.2s`, `1,181.0 MiB`, `8/8` `kani::cover!` satisfied)—prove that the independent Euclidean witness $x = 2(3c + p) + r$ ($0 \le p < 3$, $0 \le r < 2$) satisfies every emitted condition (including the 65-bit `sum_fits` guard) and reconstructs $x$ without unintended wrap.
  - Explicit five-point harness (`i64::MIN`, `-1`, `0`, `1`, `i64::MAX`), count-indistinguishability proof (`(cycled, positions) == (1, 2)` on both paths), and solver-transcript gate proof (`Blaster::has_room_for(3)` is `true` normally and `false` when recording a transcript or in words mode) pass in `237.9s`, `1,749.8 MiB`.
  - Smaller-width comparison (`width = 8`, `offset = 0` vs `offset = 127` scaling to `origin = 254 > 127`) passes in `188.7s`, `1,463.6 MiB` (`5/5` `kani::cover!` satisfied), explicitly distinguished from the 64-bit proof.
  - Disposable branch-instrumented proof in scratch (`disposable_prove_branch_taken`, `166.5s`, `1,318.2 MiB`) proves `(entries, fallbacks) == (1, 0)` on `offset = 0` vs `(2, 1)` on `offset = i64::MAX`.
  - Removing only `|| !within((origin, origin), all(width))` in a throwaway scratch copy of `cycles.rs` causes `offset = i64::MAX` to **fail semantically** in `19.9s` (`540.1 MiB`), extracting concrete lost input **`x = 0`** (verified independently alongside `x = i64::MIN`), while a universal Kani proof over all $2^{66}$ unconstrained `(raw_c, raw_p, raw_r)` solver triples (`101.0s`, `807.2 MiB`) proves **`!all_conditions_hold` holds universally** (**total domain loss confirmed**).
  - Deliberately excluding a single interior value (`x != -1`, which the three-point regression [`large_offsets_leave_the_whole_input_range`](../../../lib/src/bmc/bits/cycles.rs#L1098-L1114) at `[0, i64::MIN, i64::MAX]` does not test and runtime step checking [`JVMCONTRACT_CHECK_STEPS=1`](../../../llm-dlc/loops/proof-01-arithmetic-results.md#L113) cannot see) fails semantically in `24.8s` (`538.8 MiB`) and extracts exact counterexample **`x = -1`**.

---

## Reproduction

All inline probes follow the [5-minute, 4 GiB, and OOM kill-order wrapper](../../../CLAUDE.md#verification-jobs). Because two Kani invocations in the same target directory interfere with each other, run probes **sequentially** and give separate runs separate `CARGO_TARGET_DIR` paths under `~/.cache/in-the-loop/`.

### 1. Fast native equivalence & digest check (`rustc 1.99.1`, ~1–6s)

Cross-checks pinned Git object digests and compares the word-level slice against the unabstracted 11-file bit-blasted `Blaster` (`803` Tseitin gates, `2,515` CNF clauses) across 3,800+ width-64 points, all 256 width-8 points, and 128 out-of-domain raw tuples:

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

[`run_trial.py`](run_trial.py) executes Stage 1 (`cargo test --locked`), Stage 2 (delivered Kani proofs + warm repeats), Stage 3 (disposable branch-counter proof in scratch), Stage 4 (stale-digest invalidation on `cycles.rs` and `sums.rs`, safeguard-removal failure + concrete playback + independent integer check + universal $2^{66}$ no-alternative proof + `offset = 0` survival), Stage 5 (`-1` exclusion playback + hidden-assumption `kani::cover!` check), and Stage 6 (minimal `HashMap` ICE and `Instant::now` FFI reproducers + failed-build control), all strictly under `~/.cache/in-the-loop/` without touching production files:

```bash
# Quick native check only (no Kani):
CARGO_TARGET_DIR="$HOME/.cache/in-the-loop/lean-trial-kani-target" \
  python3 -B verification/experiments/lean-trial-kani/run_trial.py --quick-only

# Full 6-stage run writing structured JSON evidence (~28 minutes sequential):
CARGO_TARGET_DIR="$HOME/.cache/in-the-loop/lean-trial-kani-target" \
  python3 -B verification/experiments/lean-trial-kani/run_trial.py \
  --output verification/experiments/lean-trial-kani/trial-evidence.json
```

(On a standard maintainer shell with user D-Bus active, `run_trial.py` automatically wraps every subprocess in `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300`; pass `--require-systemd-scope` to fail closed if user D-Bus is absent.)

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

**What happens after a relevant production change:** `build.rs` emits `cargo:rerun-if-changed` for every file under `lib/src` and recomputes all blob and tree SHA-1 digests in pure Rust. Every delivered test and Kani harness calls `verify_pinned_source_digests()` first, failing immediately with `"stale evidence: <path> Git blob/tree changed from pinned trial revision"` (verified in Stage 4a on both mutated `bits/cycles.rs` and mutated `sums.rs::wrap`) rather than silently passing on unreviewed source edits or extraction drift.

---

## First Blockers When Linking Full `jvmcontract` Under Kani

Attempting to verify `jvmcontract::bmc::bits::Blaster::cycled` directly by linking `lib/` under Kani hits four distinct blockers in order:

1. **Module visibility (`pub(in super::super)`):** `Blaster::cycled`, `Shape`, and `Unit` are crate-internal to `jvmcontract::bmc` and not exported from `jvmcontract`'s public root.
2. **Bundled `rustc 1.102.0-beta.1` compiler ICE on `std::collections::HashMap` (`RandomState`):** `Blaster` and `Sums` use `HashMap<K, V>` with default `RandomState`. Compiling even a 6-line `HashMap::new()` harness under `~/.cargo/bin/kani` crashes Kani's bundled `rustc 1.102.0-beta.1 (0330530c0 2026-12-21)` (`internal compiler error: compiler/rustc_metadata/src/rmeta/decoder.rs:1513:26: AnonConst did not have any attributes stored`). Minimal reproducer verified in Stage 6a (`0.45s`).
3. **Foreign C++/C FFI (`CaDiCaL` and `Instant::now`):** `Blaster::new()` instantiates the C++ CaDiCaL SAT solver via `extern "C"` FFI, and caller `bmc::cycles::check` calls `std::time::Instant::now()`, which invokes `clock_gettime` (`call to foreign "C" function clock_gettime is not currently supported by Kani`). Minimal reproducer verified in Stage 6b (`6.62s`).
4. **Heap `Vec` allocation (`__rust_alloc`) & bit-blasted `Vec<Lit>` state explosion in CBMC 6.11.0:** Even after replacing CaDiCaL with a pure-Rust `Sat` stub and `RandomState` with a deterministic hasher, `Shape { units: vec![Unit { size: 2, .. }], .. }` allocates on the heap via `kani_lib.c`'s untyped byte-array `malloc`. Because CBMC `symex` loses constant-propagation across untyped heap byte buffers, `shape.units[0].size` becomes symbolic at `div_euclid`, emitting 128-bit restoring-division circuits and reaching `4,382.8 MiB` RSS (> 4 GiB inline budget) on circuit construction alone—before evaluating the `803` bit-blasted Tseitin gates (`2,515` CNF clauses) and recursive `Sums::exact` memoization.

---

## Architecture of the Mechanically Bound Slice

To verify the real production arithmetic and control flow of `Blaster::cycled` without Maintaining a handwritten copy, [`build.rs`](build.rs) extracts the exact production spans at compile time:

- **Verbatim extracted production code (`OUT_DIR`):**
  - [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs#L1-L185): `POSITIONS`, `PLACES`, `DEPTH`, `Unit`, `Shape`, `Cycled`, `Position`, `Of` bitflags, `Blaster::cycled` (lines 107–170), `Blaster::part` (lines 173–181), and `Blaster::has_room_for` (lines 183–185), with only `Vec` / `vec!` tokens mechanically rebound to fixed-capacity stack `SmallVec<N, T>`.
  - [`lib/src/bmc/bits/bounds.rs`](../../../lib/src/bmc/bits/bounds.rs#L1-L97): `Range`, `ANY`, `gcd`, `all`, `within`, `plus`, `times`, and helper range operations, verbatim.
  - [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs#L11-L50): `TERMS` and modular `wrap(v: i128, width: usize) -> i128`, verbatim.
- **Small word-level abstractions in [`src/lib.rs`](src/lib.rs) and what each replaces:**
  1. `SmallVec<N, T>` (`N <= 5`, `<= 16` scalar leaves per array): replaces heap `std::vec::Vec` inside `cycles.rs` so CBMC field-sensitivity (default threshold 64 fields) constant-folds `unit.size = 2` and `size = 3` without heap `malloc`.
  2. Single-scalar `Bits(u128)` handle: replaces `Vec<Lit>` gate vectors in `bits.rs`, recording exact bit width, fresh input slot (`Fresh` / `Sext` / `Zext`), constant value, or DAG expression node (`add`, `sub`, `mul`) so `Bits == Bits` compiles to one integer comparison instead of multi-byte struct `memcmp`.
  3. Loop-free 4-word `Sum` + structure-of-arrays `Sums` + shift-add `checked_mul_small` (`|factor| < 16`): replaces `HashMap`-memoized `Sums` (`sums.rs`), preserving exact `i128` overflow checks (`checked_add`, `checked_neg`, `wrap`), static/tightened word bounds (`limits`, `reach`, `tighten_bounds`, `fits`), and `sum_fits` wide-circuit width calculation (`129 - most.leading_zeros()`).
  4. Word-level DAG evaluator (`evaluate_arith`, `holds_at`, `raw_inputs_from_moved`): evaluates emitted `slt` / `sle` comparisons, `sum_fits` at exact computed `wide` width (`65` bits normally, `66` bits on the safeguard-removed mutation), and reconstructed `word` value using two's-complement `wrap_fast` modular arithmetic matching `Blaster::moved` and `Blaster::holds`.
- **Exact production code left outside the Kani harness:**
  - Bit-level Tseitin gate emission (`and_clauses`, `xor_clauses`, `ite_clauses`, ripple-carry adders, multipliers) in [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs) and C++ CaDiCaL SAT solving in [`lib/src/bmc/sat.rs`](../../../lib/src/bmc/sat.rs).
  - Arbitrary-arity `HashMap`-backed `Sums` / `Linear` deduction in [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs) and [`lib/src/bmc/linear.rs`](../../../lib/src/bmc/linear.rs).
  - Caller orchestration in [`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs) (`check` retry loop with `Instant::now`, `Engine::in_cycles`, `Engine::cycled_parameters`, `Engine::at_a_position`) and post-encoding path queries in [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs#L188-L1035) (`widened`, `repeated`, `source`, `position_where`, `position_beside`).
- **Proved vs tested vs assumed:**
  - **Proved by Kani (`2^64` inputs, zero assumptions):** All integer/Euclidean range calculations, overflow-fallback branching, fresh bit-width allocations, linear `Sum` coefficients/constants, `sum_fits` wide-width selection, and word-level condition satisfaction + exact `x` reconstruction in `Blaster::cycled` for both `offset = 0` and `offset = i64::MAX` (plus universal $2^{66}$ unsatisfiability when the origin safeguard is removed).
  - **Tested by `cargo test --locked` (`rustc 1.99.1`):** Bit-for-bit agreement between the word-level slice and the full 11-file bit-blasted `Blaster` (`803` gates, `2,515` clauses) at 3,800+ width-64 inputs (all 5 required endpoints, powers of two $\pm \{0, 1, 2, 6\}$, 1,024 deterministic SplitMix64 points), all 256 width-8 inputs, and 128 out-of-domain raw tuples (invalid position `p = 3` and out-of-bounds cycles `c < first`, `c > last`).
  - **Trusted / assumed:** Soundness of Kani 0.69.0 / CBMC 6.11.0 / CaDiCaL, equivalence of `bits.rs` Tseitin ripple-carry circuits to two's-complement modular word arithmetic outside the tested points, caller construction of `Shape` in `Engine::cycled_parameters`, and compiler parity between Kani's `rustc 1.102.0-beta.1` (`beta-2026-12-22`) and the repository's `rustc 1.99.1` (integer/Euclidean intrinsics have identical Rust 2021 specification across both compilers, and `cargo test` runs under `1.99.1`).

---

## Independent Witness Construction and Enabled Checks

- **Why $x = 2(3c + p) + r$ covers all $2^{64}$ signed `i64` inputs without overflow:**
  - Every target harness starts with `let x: i64 = kani::any();` and **zero `kani::assume` calls**.
  - `q2 = x.div_euclid(2)`, `r = x.rem_euclid(2)`, `c = q2.div_euclid(3)`, `p = q2.rem_euclid(3)` computes Euclidean division by positive divisors `2` and `3`, which never overflows `i64` (even at `x = i64::MIN = -2^63`, `q2 = -2^62`, `r = 0`, `c = -1_537_228_672_809_129_302`, `p = 2`).
  - By the Euclidean division theorem, $0 \le r < 2$, $0 \le p < 3$, $2(3c + p) + r = x$, and $c \in [-1\,537\,228\,672\,809\,129\,302,\; 1\,537\,228\,672\,809\,129\,301] \subset [-2^{61}, 2^{61}-1]$, matching the exact 62-bit signed `fresh(62)` domain, 2-bit unsigned `fresh(2)` domain, and 1-bit unsigned `fresh(1)` domain on both `offset = 0` and fallback `offset = i64::MAX`.
- **Compiler & Kani settings:** `[profile.dev] opt-level = 2` (lowering MIR dead temporaries before CBMC while Kani enforces `-C overflow-checks=on` and `-C debug-assertions=on`), `#[kani::unwind(6)]` with default `--unwinding-assertions` and `--assertion-reach-checks` enabled (`3,067`–`3,150` checks per harness, `0` failures), and 21 `kani::cover!` statements verifying reachability of `MIN`, `-1`, `0`, `1`, `MAX`, `c < 0`, `c > 0`, and the final assertion.

---

## Measured Results (`trial-evidence.json`)

| Stage & Check | Verdict / Classification | Wall Time | Peak RSS | Notes |
|---|---|---:|---:|---|
| `[1]` `cargo test --locked` | `passed` | `1.10s` | `99.5 MiB` | Digest pins + 803-gate bit-blasted cross-check |
| `[2]` `prove_explicit_endpoints_and_transcript_gate` | `verification_successful` | `237.90s` (warm `236.59s`) | `1,749.8 MiB` | Cold build + 5 explicit endpoints + `has_room_for` |
| `[2]` `prove_smaller_width_8_ordinary_and_fallback` | `verification_successful` | `188.74s` | `1,463.6 MiB` | `width = 8` (`i8`), `5/5` `kani::cover!` satisfied |
| `[2]` `prove_ordinary_offset_zero` | `verification_successful` | `150.77s` (warm `137.82s`) | `1,139.0 MiB` | Full `width = 64` (`2^64` `i64`), `8/8` `cover!` |
| `[2]` `prove_fallback_offset_i64_max` | `verification_successful` | `143.15s` | `1,181.0 MiB` | Full `width = 64` fallback (`2^64` `i64`), `8/8` `cover!` |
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
- Across **all $2^{66}$ raw solver triples**, `sum_fits` and `c <= last` have empty intersection, so the guarded domain becomes unsatisfiable (`false` is vacuously provable).

---

## Unsubmitted Proof-Job Specification for Full Bit-Blasted Circuit Verification

Verifying the unabstracted 803-gate / 2,515-clause `Vec<Lit>` bit-blasted circuit (`bitblasted_ref`) directly inside CBMC exceeds the 5-minute / 4 GiB inline probe budget (`> 4.38 GiB` RSS during `Vec` heap allocation and gate unwinding alone). Under [`CLAUDE.md#verification-jobs`](../../../CLAUDE.md#verification-jobs) and the trial rules, **no job was submitted**. If authorized later, the queued job would require:

- **Inputs:** A harness crate building `bitblasted_ref::Blaster::cycled(64, &shape, all(64))` with `RandomState` replaced by a deterministic `BuildHasher` (working around the `rustc 1.102.0-beta.1` `RandomState` metadata ICE) and `#[kani::unwind(1024)]` for the 803-gate topological evaluator.
- **Command:** `python3 jobs/pipeline.py submit --title "Kani bit-blasted Blaster::cycled width-64 check" --purpose verification --cpus 4 --memory-gb 16 --timeout-minutes 60 -- cargo kani --harness prove_bitblasted_cycled_width_64`
- **Expected output & cost:** CBMC unwinding of `803` `Vec<Lit>` gate definitions + `2,515` clauses (`~10–45 min`, `8–16 GiB` peak RSS), or solver timeout on nested `Vec<Vec<Lit>>` heap dereferences.

## Recommendation

**Reuse this mechanically bound word-level Kani slice for targeted boundary/overflow completeness checks on self-contained arithmetic encoder rules (`cycles.rs`, `bounds.rs`, `sums.rs::wrap`), paired with a `cargo test` cross-check against `Blaster`; do not rely on Kani as the primary verifier for the full `jvmcontract` crate.** Kani excels at exhaustive 64-bit / 128-bit two's-complement boundary verification (`2^64` inputs in ~2.5 min, catching single-point `-1` exclusions and `origin` wrap bugs that 3-point regressions and runtime step checking miss), while `HashMap` beta-compiler ICEs, C++ solver FFI, and `Vec` heap blowup require mechanical slicing per rule and leave Tseitin bit-blasting equivalence to native cross-testing or a separate theorem-proving/certificate approach.
