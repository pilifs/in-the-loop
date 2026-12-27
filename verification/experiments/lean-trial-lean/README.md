# Q114 · Lean 4.36.0 Verification Trial for `Blaster::cycled` (64-Bit Signed Longs)

Self-contained Lean 4.36.0 kernel-checked model and five-point source-bound Rust gate-DAG
comparison for `Blaster::cycled` ([`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs)),
`Blaster::part`, `Blaster::has_room_for`, `Engine::in_cycles`
([`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs)), `Sums`
([`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs)), and `Blaster::sum_fits`
([`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs)) at the common trial revision
`3452baff566016cbe55e4701094d2ba9606e7d02`.

## 1. Files in This Demonstration

- [`CycleEncoding.lean`](CycleEncoding.lean) — Pure Lean 4.36.0 formalization of 64-bit signed
  cycle encoding, refusal predicates, scaled-origin fallback, explicit bit widths (`62`, `2`, `1`,
  wide `65`/`66`), sign/zero extension, 64-bit wrapping reconstruction, wide `sum_fits` check,
  universal coverage over all `x : BitVec 64`, encoding uniqueness, universal impossibility of the
  unguarded `offset = i64::MAX` circuit, `-1`-exclusion control, and a total Boolean gate-DAG
  evaluator (`PosIdx` / `PosTrie`). Zero external imports; checked under
  [`foundational-v1`](../../../lib/lean/foundational-v1.json).
- [`ExportedBridge.lean`](ExportedBridge.lean) — Generated source-bound Lean module pinning
  `lib/src/bmc/bits/cycles.rs` SHA-256
  `f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249`, importing
  `CycleEncoding`, embedding the compiled Rust export parameters, refusal observations, and full
  803-entry `Blaster.defs` Boolean gate DAGs for Request A (`offset = 0`) and Request B
  (`offset = i64::MAX`), and proving parameter agreement, universal 64-bit signed coverage on the
  exported parameter records, and kernel-decided gate-DAG acceptance on `MIN`, `-1`, `0`, `1`, and
  `MAX`.
- [`cycle-encoding.lean-recipe.json`](cycle-encoding.lean-recipe.json) — Registered
  `lean-kernel-recipe/v1` (`jvmcontract-cycled-64-trial/v1`, algorithm
  `jvmcontract-blaster-cycled`) checked by `lib/python/lean_kernel.py` and discoverable via
  [`jobs/lean.md`](../../../jobs/lean.md).
- [`check_trial.py`](check_trial.py) — Supported replay and verification driver
  (`verification/experiments/lean-trial-lean/check_trial.py`) checking working-tree and Git pins,
  verifying exact recipe parity (`recipe == build_recipe()`), running `lean_kernel.check`, running
  ten negative controls, and optionally building isolated disposable copies of `lib` outside the
  checkout to check the uninstrumented Rust export, branch probe, scaled-origin safeguard removal,
  and `-1` exclusion.
- [`results.json`](results.json) — Machine-readable record of pinned Git objects and SHA-256
  digests, toolchain identity, `modelId`, `registrationSha256`, per-declaration axiom dependencies,
  negative-control outcomes, disposable Rust observations, and measured wall-clock times and peak
  RSS (`ru_maxrss`).

## 2. Reproduction Commands

Run from the workspace root with the project's full five-minute, 4 GB cgroup probe wrapper around
**each** probe command (including regeneration). Note that `check_trial.py`'s internal subprocess
`choom`/`timeout` wrapper is only a defense-in-depth child guard: it does **not** enforce a 4 GB
cgroup memory limit and does not wrap `lean_kernel.check`'s direct child processes. In a restricted
container or sandbox without a user D-Bus session where `systemd-run --user` cannot run, leave the
strict 4 GB cgroup-capped probe check open for a host user shell rather than treating the internal
child `timeout` fallback as equivalent.

```sh
# 1. Fast standalone verification (~1.5–1.8 min, ~1.55 GiB peak RSS; no Rust build required):
#    Verifies working-tree bytes + Git pins, checks recipe == build_recipe(), runs
#    lean_kernel.check on all 18 declarations, and verifies all 10 negative controls.
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/lean-trial-lean/check_trial.py --verify

# 2. Full verification including isolated disposable Rust export, branch probe,
#    scaled-origin safeguard removal, and -1 exclusion (~3–3.8 min, ~2.22 GiB peak RSS):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/lean-trial-lean/check_trial.py --verify --with-rust-mutations

# 3. Optional repeat full-kernel and warm precompiled .olean inspection timing (~2.8–3.2 min):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/lean-trial-lean/check_trial.py --verify --measure-repeats

# 4. Discover the registered recipe through the repository Lean index:
python3 jobs/lean.py find --algorithm jvmcontract-blaster-cycled
```

To regenerate `ExportedBridge.lean`, `cycle-encoding.lean-recipe.json`, and `results.json` from
the pinned uninstrumented source tree (each probe under the same 5-minute, 4 GB cgroup cap;
`--update-results` refuses if `modelId` or `registrationSha256` differs from the stored record):

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/lean-trial-lean/check_trial.py --generate

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/lean-trial-lean/check_trial.py --verify --measure-repeats --update-results
```

## 3. Common Trial Revision and Pinned Input Equivalence

Workspace base `ecb6ec547cdb6cac8a5c39f3474e5ee3b1b81c52` was verified against common trial
revision `3452baff566016cbe55e4701094d2ba9606e7d02` both via `git rev-parse REV:PATH` and by
computing exact Git blob/tree SHA-1s directly from the checked-out working-tree bytes on disk:

| Path | Git Object SHA-1 (Trial, Base, and Working Tree) | Working-Tree SHA-256 |
| --- | --- | --- |
| `lib/src` | `39443d9cc4caae9cd2a4cd493dd54285eeaa167e` | *(tree covering all `lib/src/**`)* |
| `lib/Cargo.toml` | `018c659ce0c6def549a42530518f46f3280970cd` | `70d585a5b2981ce79f52c66102bf69dc6bbaa7d762a3c6640c6ce84b3fd45171` |
| `lib/Cargo.lock` | `3fb71957bd8959f849791e2bb7dcb5d0216b4976` | `15fdde75ae828f724291917322ea6951626c2fbab865d0353b5d3155659eb038` |
| `lib/src/bmc/bits/cycles.rs` | `666951a8ed545000db32a2091f1431af496fcd27` | `f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249` |
| `lib/src/bmc/cycles.rs` | `9206b8b8e98e3e494c3d071c2936f825e2f175f8` | `33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65` |
| `lib/src/bmc/bits/bounds.rs` | `ac6fa15ea1306ad924f63ad282125e7229248838` | `2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759` |
| `lib/src/bmc/sums.rs` | *(covered by `lib/src` tree)* | `94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965` |
| `lib/src/bmc/bits.rs` | *(covered by `lib/src` tree)* | `ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc` |
| `lib/tests/fixtures/arithmetic/Whole.java` | `cf485e12d3276e480865a0b9c714ed5219634756` | `085879b5ed52e5cd23ed3fe99935cbb6b32f3a26c96f38a0036aa5e86cc5743c` |

Toolchain and kernel check identity:

- **Lean toolchain** ([`lib/lean/toolchain.json`](../../../lib/lean/toolchain.json)):
  `tool:lean-4.36.0` (`Lean version 4.36.0, commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`),
  tree SHA-256 `32d6e66dd0b21d51786e6108094efabced998c36fbadb49c74e6db218e0987f0` (18,261 files),
  executable SHA-256 `db7f559d05795e7af52e42bc966c90240a39dcb9712161c54c97afa546e20c00`.
- **Rust compiler**: `rustc 1.99.1 (58cf8f9c3 2026-10-13)`.
- **Checked recipe**: `registrationSha256`
  `381e52c22f7df120ae562a8bd3bdf6ac498f07cb9eb4d6e75dcab591be55beb7`, `modelId`
  `7fb5ee5a34c4bff9cf85fd4bf7ce56ed1468ac132ecee84ab6e1b111f2bfa67b`.

## 4. Kernel-Checked Propositions and Axiom Report (`foundational-v1`)

All 18 registered declarations were checked via [`lib/lean/Inspect.lean`](../../../lib/lean/Inspect.lean)
and `lib/python/lean_kernel.py`. No `sorryAx`, `Lean.ofReduceBool`, `Lean.trustCompiler`, or
`_native` (`bv_decide` / `native_decide`) axiom appears anywhere; every transitive axiom is inside
`{Classical.choice, Quot.sound, propext}`.

| Declaration | What It Establishes | Transitive Axioms |
| --- | --- | --- |
| `CycleEncoding.offset0_branch_and_origin` | Request A (`offset = 0`) takes `.ordinary` with `scaledOrigin = 0` and emits `zeroOffsetCircuit` (`cycleBits = 62`, `posBits = 2`, `unitBits = 1`, `first = -1537228672809129302`, `last = 1537228672809129301`, `sumConst = 0`, `emitsSumFits = true`, `sumFitsWidth = 65`). | `propext` |
| `CycleEncoding.offsetMax_branch_and_fallback` | Request B (`offset = i64::MAX`) computes `rawFirst = -4611686018427387904` (`-2^62`) and `rawLast = -1537228672809129302` (**both inside `i64`**), `scaledOrigin = 18446744073709551614` (**outside `i64`**), takes `.fallbackZeroOrigin false true false`, and emits `zeroOffsetCircuit`. | `propext` |
| `CycleEncoding.refusal_cases_characterized` | Characterizes acceptance and refusal for `Blaster::has_room_for` (`size < 3`, `size > 2^20`, `positions.len() ≥ 12`, `words` solver mode, active solver transcript) and `Engine::in_cycles` (`-zero - before` outside `i64`, `cycle() ≥ i64::MAX`, `cycles.len() ≥ 4`, duplicate slot). | *(none)* |
| `CycleEncoding.offset0_preserves_all_signed64` | Universal coverage `∀ x : BitVec 64` for Request A (`offset = 0`): there exist `(c : BitVec 62, p : BitVec 2, r : BitVec 1)` satisfying all emitted conditions (`sle`, `slt`, and 65-bit `sum_fits`) and reconstructing `x` in 64-bit arithmetic with zero intermediate or final wrap (`CircuitNoUnintendedWrap`). | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.offsetMax_preserves_all_signed64` | Universal coverage `∀ x : BitVec 64` for Request B (`offset = i64::MAX`) via the zero-origin fallback. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.zeroOffsetCircuit_encoding_unique` | Separate uniqueness proof: any `(c, p, r)` satisfying `zeroOffsetCircuit` conditions and reconstructing `x` equals the Euclidean floor witness `witness62 x` (`x = 2(3c + p) + r`). | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.explicit_five_points` | Verifies `MIN` `(-1537228672809129302, 2, 0)`, `-1` `(-1, 2, 1)`, `0` `(0, 0, 0)`, `1` `(0, 0, 1)`, `MAX` `(1537228672809129301, 0, 1)`, and proves that at `(first, 0, 0)` 64-bit reconstruction wraps `i64::MIN - 4` to `i64::MAX - 3` and is rejected specifically by 65-bit `sum_fits`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.unguardedMaxCircuit_no_encoding_exists` | Universal impossibility on the unguarded `offset = i64::MAX` circuit: `∀ (c : BitVec 63) (p : BitVec 2) (r : BitVec 1), CircuitConditionsHold unguardedMaxCircuit c p r = false` (ruling out every alternative encoding). | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.unguardedMaxCircuit_loses_every_signed64` | Every `x : BitVec 64` loses all satisfying representations when `!within((origin, origin), all(64))` is removed on `offset = i64::MAX`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.unguarded_offsetMax_not_preserved` | `¬ PreservesAllSigned64 specOffsetMaxUnguarded`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleEncoding.excluding_neg1_control_loses_neg1` | Deliberately excluding `-1` removes all representations of `-1` while preserving `0` `(0, 0, 0)`. | `Classical.choice`, `Quot.sound`, `propext` |
| `ExportedBridge.rust_export_offset0_matches_model` | Exported `rustExportedOffset0` from uninstrumented `Blaster::cycled` equals `specOffset0.circuit`. | `propext` |
| `ExportedBridge.rust_export_offsetMax_matches_fallback_model` | Exported `rustExportedOffsetMax` equals `specOffsetMax.circuit` and differs from `specOffsetMaxUnguarded.circuit`. | `propext` |
| `ExportedBridge.rust_export_offset0_preserves_all_signed64` | `CircuitPreservesAllSigned64 rustExportedOffset0` (`∀ x : BitVec 64`). | `Classical.choice`, `Quot.sound`, `propext` |
| `ExportedBridge.rust_export_offsetMax_preserves_all_signed64` | `CircuitPreservesAllSigned64 rustExportedOffsetMax` (`∀ x : BitVec 64`). | `Classical.choice`, `Quot.sound`, `propext` |
| `ExportedBridge.rust_export_refusals_agree_with_model` | Compiled Rust `Blaster::has_room_for` refusal answers (including `Blaster::recorded(Some(transcript))`) match `CycleEncoding.hasRoomFor`. | *(none)* |
| `ExportedBridge.rust_dag_five_points_offset0` | Kernel `decide` evaluation of the exported 803-gate `Blaster.defs` DAG for `offset = 0` accepts `witness62 x` and reconstructs `x` on `MIN`, `-1`, `0`, `1`, and `MAX`. | `Classical.choice`, `Quot.sound`, `propext` |
| `ExportedBridge.rust_dag_five_points_offsetMax` | Kernel `decide` proves `offset = i64::MAX` emitted the identical 803-gate DAG, 64 word literals, and 4 condition literals as `offset = 0`, and accepts `MIN`, `-1`, `0`, `1`, and `MAX`. | `Classical.choice`, `Quot.sound`, `propext` |

## 5. Branch Observation and Isolated Disposable Rust Mutations

All Rust probes run in `<TMPDIR>/disposable-work` outside the repository checkout; production
files remain untouched.

1. **Why cycle counts and transcripts cannot identify the branch:**
   - On both `offset = 0` (ordinary branch) and `offset = i64::MAX` (recursive fallback to
     `offset = 0`), `Blaster::cycled` pushes to `self.cycled` and calls `self.part` only after the
     guard, leaving identical final counts (`cycled.len() == 1`, `positions.len() == 2`,
     `variables() == 802`, `clauses == 2515`).
   - Recording a solver transcript (`Blaster::recorded(Some(tr))`) makes `has_room_for(3)` return
     `false` (`self.transcript.is_none()` at `lib/src/bmc/bits/cycles.rs:186`), so `Engine::in_cycles`
     refuses cycle selection altogether.
   - An isolated disposable branch probe (`q114_branch_probe`) logged entries to the fallback block
     and compared `(b.defs, word, conditions)` against the uninstrumented export:
     - `offset = 0`: `fallbackCount = 0`, `fallbackEvents = []`.
     - `offset = i64::MAX`: `fallbackCount = 1` with `firstLastOutsideI64 = false`,
       `originOutsideI64 = true`, `termsAboveLimit = false`, `rawFirst = -4611686018427387904`,
       `rawLast = -1537228672809129302`, `scaledOrigin = 18446744073709551614`.
     - Full 803-entry `b.defs`, 64 `word` literals, and 4 `conditions` literals matched the
       uninstrumented export identically.

2. **Mutation 1 — Removing ONLY `!within((origin, origin), all(width))` on the fixed requests:**
   - Notice that on `offset = i64::MAX`, `rawFirst = -2^62` and `rawLast = -1537228672809129302`
     are **both valid `i64` values**, so `!within((first, last), all(64))` is `false` and
     `terms = 3 ≤ 16`. Removing `!within((origin, origin), all(width))` therefore prevents fallback
     and enters the ordinary path with `places = 63` (`c : BitVec 63`).
   - Inside the reconstruction loop, `(c * 3 + p + i64::MAX) * 2` updates `Sums` via `Sum::with`
     (`lib/src/bmc/sums.rs:43-45`), which wraps the constant `2 * (2^63 - 1) = 2^64 - 2` modulo
     `2^64` to **`sumConst = -2`**.
   - `Blaster::sum_fits` then emits a 66-bit check requiring `-2 + 6c + 2p + r ∈ [-2^63, 2^63 - 1]`
     over `ℤ`. Because `c ≤ last = -1537228672809129302`, `p ≤ 2`, and `r ≤ 1`,
     `-2 + 6c + 2p + r ≤ -2 + 6(-1537228672809129302) + 4 + 1 = -9223372036854775809 = -2^63 - 1 < i64::MIN`.
   - **Result:** CaDiCaL reports `domainSat = false` (and `sat = false` on all five points), while
     Lean refutes the fixed claim `mut1OffsetMax = zeroOffsetCircuit` semantically (`exit = 1` via
     `decide`, `0.75 s` reusing precompiled `CycleEncoding.olean`) and kernel-proves universal
     unsatisfiability across **all** `(c : BitVec 63, p : BitVec 2, r : BitVec 1)`
     (`Mut1Impossibility.lean`, `exit = 0`, `0.67 s` reusing `CycleEncoding.olean`), confirming
     every `x : BitVec 64` is lost with zero surviving alternative encodings.
   - **Distinguishing unbound theorem vs digest vs semantic failure:**
     - An unbound pure-Lean theorem (`offsetMax_preserves_all_signed64` on `specOffsetMax`) still
       passes because its hand-written `deriveSpec` was not changed.
     - Source-pin checking (`verify_trial_revision`) detects a mutated working-tree `cycles.rs`
       immediately via changed Git blob/tree SHA-1 and SHA-256 (`cc71992e...` vs `f8dc99b7...`).
     - Re-exporting from the mutated Rust code and running the fixed Lean claim fails semantically
       by `decide` refutation (not a build failure, missing import, or timeout).

3. **Mutation 2 — Deliberately excluding `-1` (`conditions.push(-self.eq(&word, &neg_one))`):**
   - CaDiCaL and Lean kernel evaluation of the exported 866-gate DAG (`Mut2ExcludeNeg1.lean`,
     `21.73 s`) both accept `MIN`, `0`, `1`, and `MAX` and reject `-1` (`sat = false`,
     `dagAcceptsWitness ... (-1) = false`).

## 6. Negative Controls and Measured Costs

Ten automated negative controls run in `check_trial.py --verify`:

| Control | Outcome |
| --- | --- |
| Registered false proposition `CircuitReconstruct64 zeroOffsetCircuit (-1) 2 0 = -1` | `"false proposition rejected"` (`decide` reduces LHS to `-2 ≠ -1`) |
| Malformed import `MalformedNonExistentImport` in control | Rejected with `"missing import"` (cannot masquerade as falsification) |
| Proof hole (`theorem fake : (1 : Int) = 2 := by sorry`) | Flagged `"additional dependency"` (`{"sorryAx": "proof hole"}`) |
| Native evaluation (`by native_decide`) | Flagged `"additional dependency"` (`"native evaluation"` under `foundational-v1`) |
| Stale `ExportedBridge.lean` SHA-256 in recipe | Refused with `run = "missing inputs"` before trust verdict |
| Missing theorem declaration inside Lean module | Flagged `"missing statement"` by `Inspect.lean` (`HoleControl.missing_theorem: missing statement`) |
| Omitted obligation in recipe JSON (17 vs 18 declarations) | Rejected by `validate_recipe_matches_expected` before kernel check runs |
| Dirty working-tree `cycles.rs` with unchanged Git `HEAD` | Rejected by `verify_trial_revision` (`lib/src` and `cycles.rs` working-tree Git SHA-1 mismatch) |
| Pre-existing `<TMPDIR>/disposable-work` folder | Refused atomically without deleting or modifying existing files |
| `--update-results` against mismatched `modelId` or `registrationSha256` | Refused by `merge_updated_results` to prevent mixed-model cost records |

Measured costs on this 30-core Linux host (recorded via `os.wait4` `ru_maxrss` under multi-trial load):

| Step | Wall Time | Peak RSS |
| --- | --- | --- |
| Initial full `lean_kernel.check` (18 declarations + control, cold temp dir) | `44.19 s` | `1,625,356 KiB` (~1.55 GiB) |
| Repeat full `lean_kernel.check` (fresh temp dir, same `modelId` verified) | `45.43 s` | `1,618,860 KiB` (~1.54 GiB) |
| Warm precompiled `.olean` declaration & axiom inspection (`QueryBridge.lean`) | `2.72 s` | `1,607,052 KiB` (~1.53 GiB) |
| Uninstrumented disposable Rust export + CaDiCaL 5-point checks (warm Cargo cache) | `16.44 s` | `1,607,488 KiB` (~1.53 GiB) |
| Disposable Rust branch probe + full 803-gate comparison | `32.51 s` | `2,304,672 KiB` (~2.20 GiB) |
| Disposable Rust Mutation 1 (remove scaled-origin guard) + Lean wrapper checks (after `CycleEncoding.olean`) | `27.19 s` + `1.42 s` | `2,324,584 KiB` (~2.22 GiB) |
| Disposable Rust Mutation 2 (exclude `-1`) + Lean 5-point DAG check (after `CycleEncoding.olean`) | `12.26 s` + `21.73 s` | `1,624,808 KiB` (~1.55 GiB) |

## 7. Recheck Triggers and Effect on Old Evidence

Any change to `lib/src/bmc/bits/cycles.rs`, `lib/src/bmc/cycles.rs`, `lib/src/bmc/bits/bounds.rs`,
`lib/src/bmc/sums.rs`, `lib/src/bmc/bits.rs`, `lib/Cargo.toml`, `lib/Cargo.lock`,
`lib/lean/toolchain.json`, or `lib/lean/foundational-v1.json` is a recheck trigger:

1. `check_trial.py --verify` immediately fails `verify_trial_revision` when any pinned working-tree
   or committed Git object (`lib/src`, `Cargo.toml`, `Cargo.lock`, `cycles.rs`, `bmc/cycles.rs`,
   `bounds.rs`, `Whole.java`) or pinned SHA-256 changes.
2. Old `cycle-encoding.lean-recipe.json` and `ExportedBridge.lean` remain locked to their recorded
   file SHA-256s, exact 18-declaration list (`validate_recipe_matches_expected`), and
   `pinnedCyclesRsSha256`; editing `ExportedBridge.lean` without re-checking causes
   `lean_kernel.check` to stop with `run = "missing inputs"`.
3. Regenerating `ExportedBridge.lean` (`check_trial.py --generate`) re-runs the uninstrumented Rust
   exporter and re-verifies whether the newly emitted parameters and 803-gate DAG still satisfy the
   unchanged theorems in `CycleEncoding.lean`.

## 8. Theorem-to-Rust Boundary, Trusted Assumptions, and Recommendation

### Exact Boundary Between What Is Proved in Lean and the Production Rust Code

1. **Kernel-proved universally in Lean (`CycleEncoding.lean` + `ExportedBridge.lean`):**
   - For the **specification model** (`deriveSpec` / `EmittedCircuit`) and for the **exported
     parameter records** (`rustExportedOffset0`, `rustExportedOffsetMax`), Lean proves universally
     over all **`2^64` signed 64-bit values** (`∀ x : BitVec 64`) that an encoding
     `(c : BitVec 62, p : BitVec 2, r : BitVec 1)` exists, is **unique** (`witness62 x`), satisfies
     the 64-bit signed/unsigned range predicates (`sle`/`slt`) and the **exact 65-bit `sum_fits`
     bit-vector equality** (`all == sext(all[..64], 65)`), and reconstructs `x` in 64-bit
     two's-complement arithmetic without any intermediate or final wrap.
   - Lean also kernel-proves universal impossibility (`∀ c p r, ... = false`) for the exported
     parameters of the unguarded `offset = i64::MAX` mutation.
   - On the **actual emitted 803-gate Boolean circuit** (`Blaster.defs`, `word`, `conditions`), Lean
     kernel `decide` evaluates the exported gate DAG directly on the five required concrete points
     (`MIN`, `-1`, `0`, `1`, `MAX`) for both `offset = 0` and `offset = i64::MAX` (and proves the
     two requests emit the exact same 803-gate list, 64 output literals, and 4 condition literals).

2. **What is NOT proved in Lean (the exact theorem-to-Rust gap):**
   - **No formal Rust semantics / compiler bridge:** Lean does not parse or verify Rust source, MIR,
     or `rustc` codegen for `Blaster::cycled`, `Blaster::mul`, `Blaster::add`, `Blaster::sle`,
     `Blaster::slt`, `Sums::with`, `Blaster::sum_fits`, or Tseitin CNF lowering (`Blaster` ->
     CaDiCaL clauses).
   - **Gate-DAG universal equivalence vs parameter-level universal theorem:** Universal `∀ x : BitVec 64`
     coverage is proved in Lean over the `BitVec` circuit model (`CircuitConditionsHold` and
     `CircuitReconstruct64` instantiated at `rustExportedOffset0`/`rustExportedOffsetMax`), whereas
     the exported **803-gate Boolean AIG/DAG** (`Blaster.defs`) is kernel-checked at the **five
     concrete points** (`MIN`, `-1`, `0`, `1`, `MAX`), not proved universally equivalent to
     `CircuitConditionsHold`/`CircuitReconstruct64` across all `2^64` inputs (proving universal
     equivalence between an 803-gate AIG containing a 65-bit multiplier/adder and `BitVec`
     arithmetic inside Lean under `foundational-v1`, without `bv_decide` / `native_decide`, would
     require a verified bit-blaster gate-template proof or a kernel-checked UNSAT certificate
     checker in Lean). Thus a defect inside `Blaster::mul_built` or `Blaster::sle` that corrupts
     only a non-boundary value while preserving the exported circuit parameters and the five checked
     DAG points would **not** be caught by this bridge.
   - **Fixed shape and parameter specialization:** The checked theorems fix `width = 64`, range
     `all(64)`, `shape.size = 3`, one unit `{ size: 2, constant: 0, words: [] }`, and offsets `0`
     and `i64::MAX` (plus discrete refusal cases). They do not universally quantify over arbitrary
     `width`, sub-ranges `(least, most) != all(width)`, multi-unit shapes, non-empty `unit.words`,
     or arbitrary `(size, offset)` pairs, nor over `Blaster::repeated` dividend discovery or
     CaDiCaL's CNF encoding/solving.
   - **Trusted exporter & translator (`check_trial.py`):** Binding `ExportedBridge.lean` to
     `lib/src/bmc/bits/cycles.rs` trusts the ~140-line disposable Rust test (`RUST_EXPORTER_SOURCE`),
     `rustc 1.99.1`, and `render_exported_bridge` in `check_trial.py` to faithfully serialize
     `Blaster`'s internal `defs`, `word`, `conditions`, `bounds`, and `Sums` terms without altering
     production behavior.

### Manual Steps

- `CycleEncoding.lean` (~870 lines) and the disposable Rust exporter in `check_trial.py` were
  written by hand against the Rust methods. Once written, regeneration (`--generate`) and
  verification (`--verify` / `--verify --with-rust-mutations`) are automated with zero manual
  editing of `ExportedBridge.lean`, `cycle-encoding.lean-recipe.json`, or `results.json`.
  (During this trial, after clarifying the `property` metadata string in `build_recipe()`, we
  independently verified that `modelId` `7fb5ee5a34c4bff9cf85fd4bf7ce56ed1468ac132ecee84ab6e1b111f2bfa67b`
  remained identical to the full `--generate` run before enforcing strict `modelId` +
  `registrationSha256` equality in `--update-results`.)

### Recommendation on Reusing This Approach

- **Recommend reuse for algebraic encoding rules, overflow/fallback invariants, and range/width
  specifications under `foundational-v1`, paired with source-bound export — not as a standalone
  proof of the Rust bit-blaster implementation:**
  - **What Lean 4.36.0 handles well in this trial:** A fresh cold `lean_kernel.check` verifies all
    18 declarations (including five-point kernel reduction of the exported 803-gate DAG) in
    `44.19–45.43 s` at `~1.55 GiB` peak RSS (`~6–8 s` for compiling `CycleEncoding.lean`'s universal
    `BitVec 64` coverage, uniqueness, intermediate non-wrap, 65-bit `sum_fits` boundary necessity,
    and universal `2^66`-space unsatisfiability of the unguarded `i64::MAX` mutation; `0.67–0.75 s`
    for short mutation wrappers reusing precompiled `CycleEncoding.olean`), with zero extra trust
    axioms beyond `{Classical.choice, Quot.sound, propext}`.
  - **Where this approach stops without further machinery:** Because Lean has no direct semantics
    for Rust and `foundational-v1` excludes unverified native evaluation axioms (`bv_decide` /
    `native_decide`), universal `2^64` equivalence is proved on the exported circuit specification
    rather than on the full 803-gate Boolean AIG. Extending Lean to cover bit-blasted circuits
    end-to-end would require either compositional proofs of `Blaster`'s gate builders in Lean, a
    kernel-verified SAT certificate checker, or complementary Rust-side implementation checks.
