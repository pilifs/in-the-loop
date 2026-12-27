# Lean + Kani hybrid check for `Blaster::cycled` (Q116)

This experiment evaluates whether a Lean 4.36.0 theorem and a Kani 0.69.0 (CBMC 6.11.0) bounded Rust check can establish the signed 64-bit input-representation guarantee for [`Blaster::cycled`](../../../lib/src/bmc/bits/cycles.rs) together, what checks their agreement, and what implementation link still remains trusted.

## Source binding, reviewed input pins, and dated snapshot

- Common trial reference revision: `3452baff566016cbe55e4701094d2ba9606e7d02` (trial reference only; campaign foundation still open).
- Workspace base commit: `906e102609b9a99047f4e0d1cf0e24415ec2508b`.
- [`check.rs`](check.rs) verifies `HEAD:lib/src` (`39443d9cc4caae9cd2a4cd493dd54285eeaa167e`), checks `git status --porcelain` cleanliness on `lib/`, and directly hashes the **working-tree bytes** (both Git-blob SHA-1 and SHA-256) of nine production files so local edits such as `TERMS = 1` in [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs) fail immediately:
  - [`lib/Cargo.toml`](../../../lib/Cargo.toml) (`018c659c...`), `lib/Cargo.lock` (`3fb71957...`)
  - [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs) (`666951a8...`, SHA-256 `f8dc99b7...`)
  - [`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs) (`9206b8b8...`), [`lib/src/bmc/bits/bounds.rs`](../../../lib/src/bmc/bits/bounds.rs) (`ac6fa15e...`)
  - [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs) (`0e9e2e32...`), [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs) (`75ac4c95...`), [`lib/src/bmc/sat.rs`](../../../lib/src/bmc/sat.rs) (`dea4c8b3...`)
  - `lib/tests/fixtures/arithmetic/Whole.java` (`cf485e12...`)
- [`check.rs`](check.rs) also pins the reviewed SHA-256 digests of [`lean/CyclesHybrid.lean`](lean/CyclesHybrid.lean), [`lean/recipe.json`](lean/recipe.json), [`kani/cycled_harness.rs`](kani/cycled_harness.rs), and the deterministic validated Lean receipt (`ca0c69ddb656a8ca183e260c31c8aff015aced51acf9f1fbb352f0fef3f8e615`), and verifies each of the **five required Lean declarations** individually by name and closed proposition string (including the bridge `CyclesHybrid.hybrid_target_from_halves`).
- [`evidence.json`](evidence.json) is a **dated recorded observation snapshot** (`recordKind = "dated_observed_snapshot"`, `2026-12-27T12:58:34Z`), **not** generated from static constants (`check.rs` has no `--write-evidence` mode). `--structural` checks that [`evidence.json`](evidence.json) still matches every active pin; if any pin changes, a human reviewer must inspect the mirror-to-production correspondence, closed Lean proposition types, and Kani assertions, re-run the affected single-claim probes below, and update [`evidence.json`](evidence.json) from those new probe observations.

## Reproduction (fresh `$TMPDIR` folders, one probe at a time)

Every invocation allocates fresh subdirectories under `${TMPDIR:-$HOME/.cache/in-the-loop}` and never deletes existing folders. Compile the driver and run the fast in-process structural check (`~0.04 s`, `~14 MiB` RSS, no Lean/Kani/Cargo subprocesses; note `--structural` checks pins, declaration inventory, forged-receipt rejection, mirror evaluation, and premise agreement only):

```sh
WORK="$(mktemp -d "${TMPDIR:-$HOME/.cache/in-the-loop}/q116.XXXXXX")"
rustc --edition 2021 -O verification/experiments/lean-trial-hybrid/check.rs -o "$WORK/check"
"$WORK/check" --structural
```

Run **one single-claim probe at a time** under the repository's prescribed `4G` / `300 s` cgroup wrapper (on sandboxes without a user D-Bus session such as an outer `bwrap` container, `systemd-run --user` refuses on missing `$DBUS_SESSION_BUS_ADDRESS`):

```sh
# 1. Lean 4.36.0 kernel + toolchain lock + inspector + negative control (~22.0 s, ~1.54 GiB RSS;
#    module compile alone is ~1.6 s). Prints the fresh folder holding the validated model.json:
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-lean

# 2. Primary Kani 0.69.0 mirror proofs (~11.7 s and ~14.3 s, ~159 MiB RSS):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_ordinary_offset_zero_contract
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_fallback_offset_max_contract

# 3. Distinguishing Kani mutation, negative-property, and premise-mismatch controls (~0.9–3.2 s, ~155 MiB RSS each):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_negative_control_mutated_safeguard_rejected
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_mutated_missing_origin_guard_loses_all_encodings
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_negative_control_deliberate_minus_one_excluded
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_deliberate_minus_one_has_no_alternative_encoding
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_premise_control_width32_local_pass

# 4. Zero-Lean-execution reuse across a Rust-only guard refactor (`wrap(origin, width) != origin`),
#    substituting MODEL_JSON from step 1 and rechecking BOTH offsets (~10.3 s and ~13.4 s, 0 Lean runs):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-refactor "$MODEL_JSON" kani_ordinary_offset_zero_contract
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-refactor "$MODEL_JSON" kani_fallback_offset_max_contract

# 5. Disposable native production Blaster::cycled + CaDiCaL probe (~93.0 s, ~2.99 GiB RSS):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 "$WORK/check" --probe-native
```

To execute all twelve probes together in one automated batch rather than one probe at a time, submit an offline verification job (`--purpose verify`, `--cpus 1 --memory 4G --timeout 10m`, read-only Lean 4.36.0 + `~/.kani` + Cargo offline cache, expected exit 0 and ~180 s total / ~3.0 GiB peak RSS). Per trial rules, no job is submitted here.

## How the argument is divided

The request fixes `width = 64`, full signed range `[-2^63, 2^63 - 1]`, `cycle_size = 3`, one unit `{ size: 2, constant: 0, words: [] }`, and compares `offset = 0` against `offset = i64::MAX`.

1. **Lean 4.36.0 ([`lean/CyclesHybrid.lean`](lean/CyclesHybrid.lean), [`lean/recipe.json`](lean/recipe.json))** proves the **universal mathematical obligation over $\mathbb{Z}$** (`modelId = 5882a840c5653f1d0eb5fac770b94c66522014bd350815a6426f292ece5c4672`, receipt SHA-256 `ca0c69dd...`, validated via [`Inspect.lean`](../../../lib/lean/Inspect.lean) and [`foundational-v1`](../../../lib/lean/foundational-v1.json) + falsified negative control):
   - `CyclesHybrid.ediv_vs_tdiv_at_minus_one` (axioms: `{}`): contrasts Euclidean signed division (`-1 / 2 = -1`, `-1 % 2 = 1`, matching Rust's `div_euclid`/`rem_euclid` on `+2, +3`) with truncating division (`(-1).tdiv 2 = 0`, `(-1).tmod 2 = -1`, JVM `ldiv`/`lrem` and Rust `/`/`%`).
   - `CyclesHybrid.cycled_zero_origin_complete` (axioms: `{Classical.choice, Quot.sound, propext}`): for every `x : Int` in `[-2^63, 2^63 - 1]`, `c = (x / 2) / 3`, `p = (x / 2) % 3`, `r = x % 2` lies in the `(62-bit signed, 2-bit unsigned, 1-bit unsigned)` carrier, satisfies `-1537228672809129302 ≤ c ≤ 1537228672809129301 ∧ 0 ≤ p < 3 ∧ 0 ≤ r < 2 ∧ -2^63 ≤ 6*c + 2*p + r ≤ 2^63 - 1`, keeps every intermediate step (`3*c`, `3*c + p`, `2*(3*c + p)`, `2*(3*c + p) + r`) inside `[-2^63, 2^63 - 1]`, reconstructs `2*(3*c + p) + r = x`, and is unique on `0 ≤ p' < 3`, `0 ≤ r' < 2`.
   - `CyclesHybrid.boundary_witnesses_64`: proves the five explicit witnesses (`MIN` -> `(-1537228672809129302, 2, 0)`, `-1` -> `(-1, 2, 1)`, `0` -> `(0, 0, 0)`, `1` -> `(0, 0, 1)`, `MAX` -> `(1537228672809129301, 0, 1)`) and non-redundancy of `sum_fits` at both cycle endpoints.
   - `CyclesHybrid.unfallback_max_offset_empty` (axioms: `{Quot.sound, propext}`): proves over $\mathbb{Z}$ that with `first = -2^62`, `last = -1537228672809129302`, and wrapped `sum_const = -2`, no `(c, p, r)` satisfies `-2^63 ≤ -2 + 6*c + 2*p + r`.
   - `CyclesHybrid.hybrid_target_from_halves`: machine-checked Modus Ponens combining `cycled_zero_origin_complete` with any Rust implementation satisfying the Kani carrier contract.

2. **Kani 0.69.0 / CBMC 6.11.0 ([`kani/cycled_harness.rs`](kani/cycled_harness.rs))** proves the **bounded obligation on the stack-based word-level Rust mirror** over all $2^{65}$ symbolic carrier bit-tuples (default automatic unwind: `encode_inner` recursion unwind `1`, `check_boundary_witnesses` loop unwind `5`, `0` unwinding failures, and **`0` unreachable user/harness assertions** — the only 1–2 `UNREACHABLE` checks reported by CBMC are internal overflow branches inside Rust `core::num::<impl i128>::div_euclid` for constant positive divisors `2` and `3`):
   - `kani_ordinary_offset_zero_contract` (481 checks, 0 failed): `offset = 0` takes the ordinary branch (`entered_fallback == false`, `origin == 0`, `active_offset == 0`), computes `first = -1537228672809129302`, `last = 1537228672809129301`, `places = 62`, `p_bits = 2`, `r_bits = 1`, `sum_constant = 0`, `wide_bits = 65`, verifies the five explicit boundary points, proves **carrier preimage surjectivity** (`(pt.c, pt.p, pt.r) == (c_raw, p_raw, r_raw)` for every in-range mathematical carrier tuple, preventing a collapsed decoder from dropping interior inputs such as `x = 6..=11`), and proves condition-iff + no-wrap 64-bit reconstruction `2*(3*c + p) + r`.
   - `kani_fallback_offset_max_contract` (482 checks, 0 failed): `offset = i64::MAX` enters fallback (`entered_fallback == true`) solely via `!within((origin, origin), all(64))` (`origin = 2 * i64::MAX = 18446744073709551614`, while `within((first, last), all(64))` is `true` at `first = -2^62, last = -1537228672809129302`), landing on `active_offset = 0` and satisfying the same carrier contract.

3. **Disposable native production probe (`--probe-native` on actual `jvmcontract` at `3452baff566016cbe55e4701094d2ba9606e7d02`):**
   - Exports `lib/` into a fresh `$TMPDIR` subfolder via `git archive` and runs actual `Blaster::cycled` + bundled C++ CaDiCaL (`rustc 1.99.1`, `--offline --locked`):
     - Confirms `b.has_room_for(3) == true` normally and `false` when recording a solver transcript (`self.transcript.is_none()`), and confirms `b.cycled.len() == 1` on both paths.
     - Intact `offset = 0`: `retries = 0`, `803` gate definitions, `4` retained conditions (`sle(first, c)`, `sle(c, last)`, `slt(p, 3)`, `sum_fits`; `slt(r, 2)` folds to `TRUE`), `sum.constant() = 0`, coefficients `[6, 2, 1]`; unconstrained `solve_with(conditions + [word == x]) == Some(true)` for `x ∈ {MIN, -1, 0, 1, 6, MAX}`.
     - Intact `offset = i64::MAX`: `retries = 1` (fallback executed!), `803` definitions, `4` retained conditions, `sum.constant() = 0`, unconstrained `SAT` at `MIN, -1, 0, 1, 6, MAX`.
     - Isolated deletion of ONLY `|| !within((origin, origin), all(width)) `: `offset = 0` unchanged; `offset = i64::MAX` skips fallback (`retries = 0`, `1177` definitions, `3` retained conditions — because `first = -2^62` is the minimum value of a signed 63-bit vector, so `sle(first, cycles)` folds to `TRUE` alongside `slt(r, 2)`, matching `MirrorGateModel`'s `3` retained conditions — and `sum.constant() = -2`), and **unconstrained `b.solve_with(&conditions) == Some(false)` (`UNSAT` in CaDiCaL without even fixing `word == x`)**, ruling out every alternative encoding `(c, p, r)` across all $2^{66}$ bit assignments on the real production gate clauses.

## Proved, tested, and trusted (first remaining implementation gap)

| Link in the argument | Status | Evidence / why |
|---|---|---|
| Universal $\mathbb{Z}$ witness `x = 2(3c + p) + r`, uniqueness, `MIN/-1/0/1/MAX`, Modus Ponens bridge | **Proved** (Lean 4.36.0) | `CyclesHybrid.lean` (`foundational-v1`, negative control falsified) |
| Branch selection, carrier surjectivity, emitted condition-iff, 64-bit no-wrap word reconstruction **on the Rust mirror** | **Proved** (Kani 0.69.0 / CBMC 6.11.0) | `kani_ordinary_offset_zero_contract`, `kani_fallback_offset_max_contract` (0 unreachable user assertions) |
| Agreement of all 14 shared premises between Lean and Kani mirror | **Checked** (`check.rs`) | `check_premise_agreement` + exact 5-declaration closed-type pin check |
| Native `Blaster::cycled` branch taken & unconstrained `SAT` at `MIN, -1, 0, 1, 6, MAX` (intact `0` and `i64::MAX`) | **Tested** (`--probe-native`) | Disposable `git archive` probe on actual `jvmcontract` + CaDiCaL |
| Native `Blaster::cycled` safeguard deletion loses **all** encodings at `offset = i64::MAX` | **Proved by SAT** (`--probe-native`) & **Kani on mirror** | Production CaDiCaL `solve_with(&conditions) == Some(false)` (`UNSAT` unconstrained) + `kani_mutated_missing_origin_guard_loses_all_encodings` |
| **First open gap:** universal equivalence between Kani's word-level mirror (`cycled_harness.rs`) and production `Blaster::cycled`'s 803-gate circuit (`cycles.rs` + `bits.rs` + `sums.rs`) for **all** $2^{64}$ inputs | **Assumed / Open** | `cargo kani` on `jvmcontract` hits a `rustc 1.102.0-beta.1` metadata ICE on `std::hash::RandomState::new::KEYS` (`HashMap`); dynamic CBMC array-SSA over a 1,177-gate `[Def; 2048]` interpreter exceeds the 300 s inline probe cap at gate unwind 262. `MirrorGateModel` in `check.rs` is a standalone mirror (real `Sums` map ordering and `GateHasher` state differ), so equal `803`/`1177` definition counts and `4`/`3` retained-condition counts do not prove universal gate correspondence. |
| Compiler difference: `rustc 1.99.1` (project) vs `rustc 1.102.0-beta.1` (bundled by Kani 0.69.0) | **Assumed** | Defined two's-complement `i64`/`i128` semantics (`div_euclid`, `wrapping_*`, shifts) are stable across both compilers, but Kani verifies MIR emitted by `1.102.0-beta.1`, not `1.99.1`. |

## Distinguishing controls, reuse, and repeat costs

- **Negative witness controls vs universal absence proofs in Kani (`~0.9–1.3 s`, `~155 MiB` RSS each):**
  - `kani_negative_control_mutated_safeguard_rejected` (`1.05 s`) fails specifically on `witness_for_zero_must_survive` (`** 1 of 233 failed`, verified by `check.rs`), while `kani_mutated_missing_origin_guard_loses_all_encodings` (`1.29 s`, `241` checks, `0` failed) proves universal absence of any satisfying `(c, p, r)` across all $2^{66}$ mirror carrier tuples.
  - `kani_negative_control_deliberate_minus_one_excluded` (`0.93 s`) fails specifically on `witness_for_minus_one_must_survive`, while `kani_deliberate_minus_one_has_no_alternative_encoding` (`1.02 s`, `233` checks, `0` failed) proves zero alternative `(c, p, r)` tuples in the $2^{65}$ mirror carrier reconstruct `-1`.
- **Incompatible shared-premise rejection (`3.21 s` Kani + `< 0.1 s` agreement check):**
  - `kani_premise_control_width32_local_pass` passes locally in Kani at `width = 32` across **both** `offset = 0` and `offset = i64::MAX` (`347` checks, `0` failed, keeping `width` as the sole changed premise), and `kani_ordinary_offset_zero_contract` passes locally for `accepted_offsets = [0]`, while Lean passes unchanged at `width = 64`. `check_premise_agreement` rejects both combinations and rejects `division_convention = "truncating"`.
- **Safe one-sided reuse (`0` Lean executions; `10.26 s` + `13.44 s`, `~159 MiB` RSS):**
  - `--probe-refactor "$MODEL_JSON" <HARNESS>` validates the retained Lean receipt (`ca0c69dd...`) against `lean/recipe.json`, the pinned Lean 4.36.0 lock, `foundational-v1`, all five checked declarations, the falsified control, and every sibling diagnostic log file (rejecting empty/partial receipts), replaces `!origin_fits` purely with `wrap(origin, width) != origin` in a throwaway copy, and re-verifies both `kani_ordinary_offset_zero_contract` and `kani_fallback_offset_max_contract` with **0 Lean executions**.

| Change scenario & recheck trigger | Probes to run (one at a time) | Measured repeat wall time / peak RSS | What happens to old evidence |
|---|---|---|---|
| Re-verify pins, 5-theorem inventory, forged-receipt rejection, and 14-field premise agreement | `--structural` | `~0.04 s` / `~14 MiB` | Fails immediately if any of the 9 production files (`cycles.rs`, `sums.rs`, ...), Lean/Kani inputs, or `evidence.json` pins drift. |
| Lean tactic edit (same closed theorem types & contract) | `--probe-lean` (`0` Kani runs) | `~22.0 s` (`~1.6 s` compile alone) / `~1,575 MiB` | Old `PINNED_LEAN_SOURCE_SHA256` and `PINNED_LEAN_MODEL_RECEIPT_SHA256` fail `--structural` until reviewed and updated. |
| Rust-only guard refactor (same 14-field contract, reusing validated `model.json`) | `--probe-refactor "$MODEL_JSON"` on both `0` and `MAX` (`0` Lean runs) | `10.26 s + 13.44 s = 23.70 s` / `~159 MiB` | Validated Lean receipt (`ca0c69dd...`) remains valid; forged/empty receipts fail `validate_retained_lean_receipt`. |
| Repeat the 5 distinguishing Kani mutation, negative-property, and 32-bit mismatch controls | `--probe-kani` on each of the 5 control harnesses (step 3 above) | `0.93–3.21 s` each (`7.50 s` sum) / `~155 MiB` | Verifies exact failed check names (`witness_for_zero_must_survive`, `witness_for_minus_one_must_survive`), universal `2^66`/`2^65` absence, and `width = 32` local pass. |
| Shared contract change (`width`, `size`, `unit`, effective origin, division convention) | Both `--probe-lean` and `--probe-kani` + `--probe-native` | `~22.0 s` Lean + `~26.0 s` primary Kani + `~93.0 s` native / `~3,061 MiB` | `check_premise_agreement` and declaration closed-type pins reject combining old Lean evidence with new Kani checks. |

## Recommendation

Do **not** adopt a mirror-based Lean + Kani split indiscriminately across `jvmcontract`: maintaining a separate Kani mirror leaves the mirror-to-production gate-DAG step trusted unless production helpers are factored into `HashMap`-free, word/slice functions that Kani can compile directly. Where a rule combines universal Euclidean/modular number theory with tricky Rust overflow/fallback branching (`Sums::wrap`, scaled origins) and the Rust helper **is** extracted so Kani compiles the production function directly alongside a machine-checked premise contract (`check_premise_agreement`), the hybrid split eliminates symbolic division blowup in CBMC and lets Rust-only guard edits reuse the Lean theorem with zero kernel runs.
