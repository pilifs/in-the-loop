# Lean + Kani hybrid check for `Blaster::cycled` (Q116)

This experiment answers whether a Lean 4.36.0 theorem and a Kani 0.69.0 (CBMC 6.11.0) bounded check establish the signed 64-bit input-representation guarantee of [`Blaster::cycled`](../../../lib/src/bmc/bits/cycles.rs) together, with minimal duplicated reasoning and an explicit machine-checked agreement boundary.

## Source binding and trial reference

- Common trial reference revision: `3452baff566016cbe55e4701094d2ba9606e7d02` (trial reference only; campaign foundation still open).
- Workspace base commit: `906e102609b9a99047f4e0d1cf0e24415ec2508b`, where all seven trial Git objects match `3452baff566016cbe55e4701094d2ba9606e7d02` identically (verified on every run by [`check.rs`](check.rs) and recorded in [`evidence.json`](evidence.json)):
  - `lib/src`: `39443d9cc4caae9cd2a4cd493dd54285eeaa167e`
  - [`lib/Cargo.toml`](../../../lib/Cargo.toml): `018c659ce0c6def549a42530518f46f3280970cd`
  - `lib/Cargo.lock`: `3fb71957bd8959f849791e2bb7dcb5d0216b4976`
  - [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs): `666951a8ed545000db32a2091f1431af496fcd27` (SHA-256 `f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249`)
  - [`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs): `9206b8b8e98e3e494c3d071c2936f825e2f175f8`
  - [`lib/src/bmc/bits/bounds.rs`](../../../lib/src/bmc/bits/bounds.rs): `ac6fa15ea1306ad924f63ad282125e7229248838`
  - `lib/tests/fixtures/arithmetic/Whole.java`: `cf485e12d3276e480865a0b9c714ed5219634756`

## Reproduction

Run from the repository root. Scratch binaries and Kani working directories stay under `~/.cache/in-the-loop/lean-trial-hybrid/` (one isolated directory per Kani run):

```sh
mkdir -p ~/.cache/in-the-loop/lean-trial-hybrid/bin
rustc --edition 2021 -O verification/experiments/lean-trial-hybrid/check.rs \
  -o ~/.cache/in-the-loop/lean-trial-hybrid/bin/check
~/.cache/in-the-loop/lean-trial-hybrid/bin/check
```

Use `~/.cache/in-the-loop/lean-trial-hybrid/bin/check --quick` for sub-second verification of source digests, gate-DAG correspondence, and premise-agreement controls without re-invoking Lean or CBMC.

## How the argument is divided

The request fixes `width = 64`, full signed range `[-2^63, 2^63 - 1]`, `cycle_size = 3`, one unit `{ size: 2, constant: 0, words: [] }`, and compares `offset = 0` against `offset = i64::MAX`.

1. **Lean 4.36.0 ([`lean/CyclesHybrid.lean`](lean/CyclesHybrid.lean), [`lean/recipe.json`](lean/recipe.json))** proves the **universal mathematical obligation over $\mathbb{Z}$** without modeling bit-blasting or Rust control flow:
   - `CyclesHybrid.ediv_vs_tdiv_at_minus_one` (axioms: `{}`): distinguishes Euclidean signed division (`Int.ediv` / `Int.emod`, matching Rust's `i128::div_euclid` / `rem_euclid` on positive divisors `2` and `3`, where `-1 / 2 = -1` and `-1 % 2 = 1`) from truncating division (`Int.tdiv` / `Int.tmod`, JVM `ldiv`/`lrem` and Rust `/`/`%`, where `(-1).tdiv 2 = 0` and `(-1).tmod 2 = -1`).
   - `CyclesHybrid.cycled_zero_origin_complete` (axioms: `{Classical.choice, Quot.sound, propext}`, passing [`foundational-v1`](../../../lib/lean/foundational-v1.json) via [`Inspect.lean`](../../../lib/lean/Inspect.lean)): for every `x : Int` in `[-2^63, 2^63 - 1]`, the Euclidean witness `c = (x / 2) / 3`, `p = (x / 2) % 3`, `r = x % 2`
     - fits the `(62-bit signed, 2-bit unsigned, 1-bit unsigned)` carrier,
     - satisfies `-1537228672809129302 ≤ c ≤ 1537228672809129301 ∧ 0 ≤ p < 3 ∧ 0 ≤ r < 2 ∧ -2^63 ≤ 6*c + 2*p + r ≤ 2^63 - 1`,
     - keeps every intermediate reconstruction step (`3*c`, `3*c + p`, `2*(3*c + p)`, `2*(3*c + p) + r`) strictly inside `[-2^63, 2^63 - 1]`,
     - reconstructs `2 * (3 * c + p) + r = x`, and is unique over `0 ≤ p' < 3`, `0 ≤ r' < 2`.
   - `CyclesHybrid.boundary_witnesses_64`: proves the five explicit boundary decompositions:
     - `MIN = -2^63`: `(c, p, r) = (-1537228672809129302, 2, 0)`
     - `-1`: `(c, p, r) = (-1, 2, 1)`
     - `0`: `(c, p, r) = (0, 0, 0)`
     - `1`: `(c, p, r) = (0, 0, 1)`
     - `MAX = 2^63 - 1`: `(c, p, r) = (1537228672809129301, 0, 1)`
     and proves `sum_fits` is non-redundant at both cycle bounds (`c = first, p = 1, r = 1` gives `-2^63 - 1`; `c = last, p = 1, r = 0` gives `2^63`).
   - `CyclesHybrid.unfallback_max_offset_empty`: proves over $\mathbb{Z}$ that on the mutated unguarded `i64::MAX` path (`first = -2^62`, `last = -1537228672809129302`, wrapped `sum_const = -2`), no `(c, p, r)` satisfies `-2^63 ≤ -2 + 6*c + 2*p + r`.
   - `CyclesHybrid.hybrid_target_from_halves`: machine-checked Modus Ponens combining the Lean witness theorem with any Rust encoding satisfying the Kani carrier contract.

2. **Kani 0.69.0 / CBMC 6.11.0 ([`kani/cycled_harness.rs`](kani/cycled_harness.rs))** proves the **bounded Rust obligation over all $2^{65}$ symbolic carrier bit-tuples** without repeating symbolic Euclidean division by `3`:
   - `kani_ordinary_offset_zero_contract` (481 checks, 0 failed): verifies `offset = 0` stays on the ordinary branch (`entered_fallback == false`, `origin == 0`, `active_offset == 0`), computes `first = -1537228672809129302`, `last = 1537228672809129301`, `places = 62`, `p_bits = 2`, `r_bits = 1`, `sum_constant = 0`, `wide_bits = 65`, verifies the five explicit boundary points, proves **carrier preimage surjectivity** (every mathematical carrier tuple `(c_raw, p_raw, r_raw)` in `[-2^61, 2^61 - 1] × [0, 4) × [0, 2)` survives the `sext`/`zext` shift/mask decoding unchanged, ruling out a collapsed decoder that would drop interior values such as `x = 6..=11`), and proves over all symbolic `(c_raw: i64, p_raw: u8, r_raw: u8)` that Rust's emitted conditions hold **iff** Lean's Condition-Premise Predicate holds and that 64-bit `wrapping_mul`/`wrapping_add`/`wrapping_sub` reconstructs `2*(3*c + p) + r` with zero intermediate wrap.
   - `kani_fallback_offset_max_contract` (482 checks, 0 failed, recursion unwind 1): verifies `offset = i64::MAX` enters the fallback branch (`entered_fallback == true`). Critically, `within((first, last), all(64))` is **true** at `offset = i64::MAX` (`first = -2^62`, `last = -1537228672809129302`); `!within((origin, origin), all(64))` with `origin = 2 * i64::MAX = 18446744073709551614` is the sole guard that triggers fallback to `active_offset = 0`, and verifies the same carrier preimage surjectivity and condition/reconstruction equivalence on the fallback output. Both paths record `cycled.len() == 1` (and recording a solver transcript disables `has_room_for` via `self.transcript.is_none()`), which is why branch instrumentation is required rather than a cycle counter or solver transcript.

## Connecting contract and condition meanings

[`check.rs`](check.rs) verifies field-by-field agreement between Lean's theorem literals / [`lean/recipe.json`](lean/recipe.json) and Kani's `KANI_CONTRACT`:

| Fact / Premise | Established by | Consumed by | Checked or trusted |
|---|---|---|---|
| Production source identity (`cycles.rs` `666951a8...`, `bounds.rs` `ac6fa15e...`) | `check.rs` Git-blob SHA-1 + SHA-256 check | Kani mirror & stale-evidence detector | Checked on every run |
| Signed division convention (`div_euclid` / `Int.ediv` on `+2, +3`) | Lean (`ediv_vs_tdiv_at_minus_one`) & Kani (`i128::div_euclid`) | Cycle bound & witness alignment (`-1` included) | Proved in both + matched by `check.rs` |
| Branch selection & effective origin (`0` on both `offset = 0` and `i64::MAX`) | Kani (`kani_ordinary_offset_zero_contract`, `kani_fallback_offset_max_contract`) | Lean (`selectedEffectiveOrigin = 0`, `sum_const = 0`) | Proved in Kani + matched by `check.rs` |
| Carrier widths (`places = 62` signed, `p = 2` unsigned, `r = 1` unsigned) | Kani (`leading_zeros` bit-width computation) | Lean (`-2^61 ≤ c ≤ 2^61 - 1`, `0 ≤ p < 4`, `0 ≤ r < 2`) | Proved in Kani & Lean + matched by `check.rs` |
| Condition 1 & 2: `sle(first, c)` and `sle(c, last)` | Kani (`-1537228672809129302 ≤ c ≤ 1537228672809129301`) | Lean (`cycled_zero_origin_complete`) | Excludes cycles outside whole-cycle range |
| Condition 3: `slt(p, 3)` on 2-bit `zext` | Kani (`0 ≤ p < 3`) | Lean (`0 ≤ p < 3`) | Excludes `p = 3` from 2-bit unsigned carrier |
| Condition 4: `slt(r, 2)` on 1-bit `zext` | Kani (`0 ≤ r < 2`; folds to `TRUE` in gate DAG) | Lean (`0 ≤ r < 2`) | Excludes nothing beyond 1-bit carrier `{0, 1}` |
| Condition 5: `sum_fits(&sum, 64)` (`wide = 65` bits) | Kani (`-2^63 ≤ sum_const + 6c + 2p + r ≤ 2^63 - 1`, no 65-bit wrap) | Lean (`-2^63 ≤ 6c + 2p + r ≤ 2^63 - 1`) | Excludes `c = first, p < 2` (`< MIN`) and `c = last, p > 0` (`> MAX`) |
| Condition 6: outer range clamp `sle(least, word) ∧ sle(word, most)` | Kani (`emitted_range_clamp == false` on `all(64)`) | Lean (full signed 64-bit domain) | Omitted for full signed 64-bit range |
| Universal `(c, p, r)` witness existence & uniqueness for all `x ∈ i64` | Lean (`cycled_zero_origin_complete`) | Target guarantee via `hybrid_target_from_halves` | Proved in Lean (`foundational-v1`) |
| Word-level Kani mirror vs 803-node propositional gate DAG in `bits.rs` | `GateBlaster` in `check.rs` (structural equality + 5 boundary + 4 edge neighbors + 40 mutated points) | Full 64-bit gate-blaster equivalence | Tested at boundaries/structure; full gate-DAG CBMC is a named assumption |
| `rustc 1.99.1` (project) vs `rustc 1.102.0-beta.1` (bundled by Kani 0.69.0) | Both compile `cycled_harness.rs` cleanly | Rust semantics of `i64`/`i128` two's-complement ops | Trusted language-spec agreement on defined integer ops |

## Mutations, distinguishing checks, and reuse

- **Removed scaled-origin safeguard (`Safeguard::RemovedOriginCheck` at `offset = i64::MAX`, Lean unchanged):**
  Without `!within((origin, origin), all(64))`, `offset = i64::MAX` skips the fallback (`entered_fallback == false`), sets `first = -2^62`, `last = -1537228672809129302`, `places = 63`, and `Sums` wraps `2 * (2^63 - 1) = 2^64 - 2` modulo `2^64` to `sum_constant = -2`. Then `-2 + 6*c + 2*p + r ≤ -2^63 - 1 < i64::MIN`:
  - `kani_negative_control_mutated_safeguard_rejected` fails semantically (`VERIFICATION:- FAILED`, exit 1, 2.7 s), distinct from a digest error, build failure, or timeout.
  - `kani_mutated_missing_origin_guard_loses_all_encodings` (241 checks, 0 failed, `wide_bits = 66`) proves universally across **all $2^{66}$ `(c, p, r)` bit patterns** that **zero** assignments satisfy the emitted conditions — ruling out every alternative encoding for `MIN`, `-1`, `0`, `1`, `MAX`, and every `x : i64`.
- **Deliberate `-1` exclusion control (`Safeguard::DeliberateExcludeMinusOne`):**
  `kani_negative_control_deliberate_minus_one_excluded` fails semantically on `(c = -1, p = 2, r = 1)`, and `kani_deliberate_minus_one_has_no_alternative_encoding` proves zero alternative `(c, p, r)` tuples reconstruct `-1` under the emitted conditions.
- **Incompatible shared-premise rejection (both local checks pass):**
  `kani_premise_control_width32_local_pass` passes locally in Kani at `width = 32` across both `offset = 0` and `offset = i64::MAX` (347 checks, 0 failed, keeping `width` as the sole changed premise), and `kani_ordinary_offset_zero_contract` passes locally for `accepted_offsets = [0]`, while Lean passes unchanged at `width = 64`. `check_premise_agreement` in [`check.rs`](check.rs) rejects both combinations (`width mismatch: Lean=64 vs Kani=32`; `missing required accepted offset 9223372036854775807`), and likewise rejects `division_convention = "truncating"`.
- **Safe one-sided reuse (`0` Lean executions):**
  Refactoring only the Rust origin guard (`std::convert::TryFrom::try_from(origin)`) in a throwaway copy reuses the validated Lean receipt (`modelId = 5882a840c5653f1d0eb5fac770b94c66522014bd350815a6426f292ece5c4672`, **0 Lean executions**) and re-runs only Kani (~14 s) plus premise agreement.

## Measured limits, costs, and recommendation

- **Why Kani cannot compile `jvmcontract` directly as-is:** running `cargo kani` on a disposable copy of `lib/` hits an internal compiler error in Kani 0.69.0's `rustc 1.102.0-beta.1` (`rustc_metadata/src/rmeta/decoder.rs:1513: AnonConst did not have any attributes stored`) during codegen of `std::hash::RandomState::new::KEYS` (`HashMap`). Replacing `HashMap`/`Vec` with a `const`-built 1,177-node `[Def; 2048]` gate interpreter compiles cleanly, but CBMC's dynamic array-SSA loop unwinding exceeds the 300 s inline probe cap at gate unwind 262. If full gate-DAG CBMC verification is ever desired as a pipeline job, unwind 1,200 gates with fixed per-gate specialization (`--memory 4G --timeout 20m`), though direct compositional gate lemmas in Lean or word-level Kani + per-operator bit-blaster proofs are much cheaper.
- **Measured inline costs:** initial full run (`check.rs` all 6 stages) takes ~65–70 s wall time (~1.54 GiB peak RSS during `Inspect.lean` + 18,261-file toolchain lock check; ~2.6 s for `CyclesHybrid.lean` compilation alone; ~33.4 s and ~159 MiB peak RSS across all 7 Kani harnesses). A Rust-only repeat reuses Lean in 0 s and runs one Kani harness in ~11–14 s.
- **Recommendation:** reuse the hybrid split selectively for encoder rules that combine unbounded integer division/modular arithmetic with tricky Rust overflow/fallback logic (`Sums::wrap`, scaled origins, range clamps) **only** when paired with a checked premise contract like `check_premise_agreement`. Without automated premise checking and source-digest binding, maintaining a separate Kani mirror beside `Blaster` adds drift risk; for pure gate-level bit-blasting without `RandomState`, isolating `no_std`/slice-based arithmetic helpers in `jvmcontract::bmc::bits` would let Kani verify the production functions directly without a mirror.
