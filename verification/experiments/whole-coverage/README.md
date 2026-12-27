# Q181 · Universal `2^64` All-Input Coverage for the Two-Unit `Whole.upToTwelve` Cycle Encoding

Isolated, repeatable verification that the two-unit `Blaster::cycled` representation actually
selected by the Java caller [`Whole.upToTwelve`](../../../lib/tests/fixtures/arithmetic/Whole.java)
(`width = 64`, `size = 35`, `units = [Unit(1000, 0, []), Unit(86400, 0, [])]`, requested
`offset = -106751991168` falling back via scaled origin `-9,223,372,036,915,200,000 < -2^63` to
effective `offset = 0`) admits and uniquely reconstructs **every** signed 64-bit millisecond
timestamp `x ∈ [-2^63, 2^63 - 1]` across all `2^64` inputs and all `2^66` part-bit combinations
`(c : BitVec 33, p : BitVec 6, s : BitVec 17, m : BitVec 10)` without unintended net 64-bit wrap.

The Java assertion inside `Whole.upToTwelve` (`0 <= part && part <= 12`) is deliberately outside
the input-encoding theorem proved here.

> **Reviewer Independent Check (run before reading the worked interior controls in Section 6):**
> Derive an independent withheld signed 64-bit timestamp `x ∈ [-9223372036854775808, 9223372036854775807]`
> (for example, with a signed cycle count `c` outside `i32` and three nonzero residues `p`, `s`, `m`)
> and evaluate it directly against the mathematical stage model, the 5,744-entry Boolean gate DAG,
> and a full `2^66` Tseitin-CNF uniqueness refutation:
>
> ```sh
> python3 -B verification/experiments/whole-coverage/check_whole_coverage.py --point <WITHHELD_SIGNED_64_MS>
> ```
>
> On a host shell with an active user D-Bus session, you can also run the disposable 4 GiB-scoped
> `dev`-profile live Rust caller + 5,744-gate DAG export check (never `--profile test-fast`):
>
> ```sh
> systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
>   choom -n 500 -- timeout 300 \
>   python3 -B verification/experiments/whole-coverage/check_whole_coverage.py --run-scoped-rust-probe
> ```

---

## 1. Files in This Experiment

All production code under `lib/`, `lib/tests/costs.json`, and prior trial folders (`Q114`, `Q117`,
`Q118`, `Q140`, `Q141`, `Q142`) remain untouched.

- [`WholeCoverage.lean`](WholeCoverage.lean) (`SHA-256`
  `5cf2e21415d6cec1c4fa00bbf228dba9b03867d249784d979928f2886aabe2cc`) — Standalone Lean 4.36.0
  formalization checked by [`lib/python/lean_kernel.py`](../../../lib/python/lean_kernel.py) under
  [`foundational-v1`](../../../lib/lean/foundational-v1.json) (`propext`, `Classical.choice`,
  `Quot.sound` only; zero `sorry`, `bv_decide`, or `native_decide`).
- [`whole-coverage.lean-recipe.json`](whole-coverage.lean-recipe.json) (`SHA-256`
  `23976e2fa29c4365de17b69601b174729fb30c2436617914a8c30ac2ed08e96a`) — Registered
  `lean-kernel-recipe/v1` (`jvmcontract-cycled-64-whole-coverage/v1`, algorithm
  `jvmcontract-blaster-cycled`) pinning `WholeCoverage.lean`, all 12 checked theorems, and a
  `decide`-falsified negative control, discoverable via [`jobs/lean.md`](../../../jobs/lean.md).
- [`whole_cycled_graph.json`](whole_cycled_graph.json) (`SHA-256`
  `e2a50d278e7a3499a0b5e10c95b74108c456a63f030d880a21fb3d05ec35f40b`, canonical `graphSha256`
  `2c48816e61121c157a86dc2f47c80dc529993b3c30bec4f18fabb23758ba3eec`) — Self-contained 5,744-entry
  (`defs[0..5743]`), 66-input, 64-output, 6-condition Boolean gate DAG (`condLits = [-116, -197, -216, -661, -1550, 5743]`)
  with source and caller attribution digests.
- [`whole_probe.rs`](whole_probe.rs) — Disposable lightweight `dev`-profile Rust probe mounted only
  into an out-of-tree scratch copy under `~/.cache/in-the-loop/whole-coverage-q181/` when
  `--run-scoped-rust-probe` is invoked inside a 4 GiB `systemd-run --user --scope`.
- [`check_whole_coverage.py`](check_whole_coverage.py) — Repeatable generator, zero-hint
  compositional `2^66` gate-graph consumer, `--point` inspector, Q117 refusal check, and 11-method
  `unittest` verification suite (named `check_*.py` so `lib/tests/costs.json` stays untouched).
- [`results.json`](results.json) — Machine-readable record of verified source and bytecode digests,
  Q118 reconciliation, Lean 4.36.0 `modelId` and `registrationSha256`, compositional graph
  verification metrics, 30 boundary/neighbor/Q118 point evaluations, distinguishing control
  verdicts, measured costs, and reopen triggers.

---

## 2. Precise Quantified Claim

For every signed 64-bit millisecond timestamp `x : BitVec 64` (`x.toInt ∈ [-2^63, 2^63 - 1]`):

1. **Canonical Euclidean Decomposition (`witnessWhole x`):**
   Let
   - `m = x.toInt mod_euclid 1000` (`0 ≤ m < 1000`), `q_sec = x.toInt div_euclid 1000`,
   - `s = q_sec mod_euclid 86400` (`0 ≤ s < 86400`), `q_day = q_sec div_euclid 86400`,
   - `p = q_day mod_euclid 35` (`0 ≤ p < 35`), `c = q_day div_euclid 35` (`-3050056891 ≤ c ≤ 3050056890`).

   Packing `(c, p, s, m)` into `(BitVec 33 × BitVec 6 × BitVec 17 × BitVec 10)` satisfies all six
   emitted conditions (`WholeConditionsHold c p s m = true`) and reconstructs `x` exactly
   (`WholeReconstruct64 c p s m = x` and
   `(WholeReconstruct64 c p s m).toInt = 1000 * (86400 * (35 * c.toInt + p.toNat) + s.toNat) + m.toNat`).
2. **Global `2^66` Soundness and Uniqueness (`whole_sound_and_unique_over_all_66_bits`):**
   Across all `2^66` unrestricted part tuples `(c : BitVec 33, p : BitVec 6, s : BitVec 17, m : BitVec 10)`,
   `(WholeConditionsHold c p s m = true ∧ WholeReconstruct64 c p s m = x) ↔ (c, p, s, m) = witnessWhole x`.
   In particular, every admitted tuple reconstructs its exact unwrapped integer value
   `3024000000 * c.toInt + 86400000 * p.toNat + 1000 * s.toNat + m.toNat ∈ [-2^63, 2^63 - 1]`.
3. **5,744-Gate Graph Agreement (`verify_whole_graph_compositional`):**
   Across all `2^66` assignments of input bits `1..66` (`c[0..32]`, `p[0..5]`, `s[0..16]`, `m[0..9]`),
   the 5,744-entry Boolean gate DAG in [`whole_cycled_graph.json`](whole_cycled_graph.json) holds on
   all six `condLits` and outputs `wordLits` iff `WholeConditionsHold c p s m = true`, and on every
   input tuple outputs `wordLits == WholeReconstruct64 c p s m`.

---

## 3. Caller Route, Base Reconciliation, and Why `cycles = [3024000000]` Is Insufficient

- **Pinned Workspace Base:** `80ac408df4819dea8a1f0b61a4467a0d070371af`.
- **Reconciliation Against Q118 (`ecb6ec547cdb6cac8a5c39f3474e5ee3b1b81c52` / trial reference
  `3452baff566016cbe55e4701094d2ba9606e7d02`):**
  Every cycle-selection, bit-blasting, bounds, linear-sum, Cargo, and Java fixture input is
  **byte-for-byte identical** to Q118 ([`../lean-trial-jvm/results.json`](../lean-trial-jvm/results.json)):
  - [`lib/tests/fixtures/arithmetic/Whole.java`](../../../lib/tests/fixtures/arithmetic/Whole.java):
    `SHA-256 085879b5ed52e5cd23ed3fe99935cbb6b32f3a26c96f38a0036aa5e86cc5743c`
  - [`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs):
    `SHA-256 33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65`
  - [`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs):
    `SHA-256 f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249`
  - [`lib/src/bmc/bits/bounds.rs`](../../../lib/src/bmc/bits/bounds.rs):
    `SHA-256 2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759`
  - [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs):
    `SHA-256 ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc`
  - [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs):
    `SHA-256 94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965`
  - [`lib/src/bmc/quotients.rs`](../../../lib/src/bmc/quotients.rs):
    `SHA-256 3fc331871c545cc0976cacf36506a3ec68e359d431b4e9db003be12e02b7b736`
  - Live `javac 25.0.5 -proc:none -parameters -g` compilation of `Whole.java` produces
    `Whole.class` `SHA-256 7e634d3078fa71c0995da135664285eb3de0df7a8bf50300d506ab8e491d3203`
    (identical to Q118).
  - Overall `lib/src` tree changed from `39443d9cc4caae9cd2a4cd493dd54285eeaa167e` (Q118) to
    `86ca96e0274392395b0df8aadd5217d01710b8a5` across 11 sibling files (`bmc/ties.rs`,
    `equivalence.rs`, `harness/mod.rs`, `lib.rs`, `proof_cache.rs`, `property.rs`,
    `reuse/footprint.rs`, `shared.rs`, `shortcut_tests.rs`, `summary.rs`, `witness.rs`), recorded
    explicitly in [`results.json`](results.json).
- **Retained vs. Live Caller Evidence Separation:**
  - In restricted sandboxes without a user D-Bus session (`$DBUS_SESSION_BUS_ADDRESS` unset),
    `check_whole_coverage.py` refuses to start an uncapped Cargo build and labels retained Q118
    `Whole#upToTwelve` caller evidence separately from direct `BlasterMirror` invocation.
  - On a host shell with `systemd-run --user --scope` (`MemoryMax=4G`, `MemorySwapMax=0`), running
    `--run-scoped-rust-probe` builds a disposable `dev`-profile binary (`CARGO_PROFILE_DEV_DEBUG=0`,
    never `--profile test-fast`) and confirms the live `Whole#upToTwelve` (`assume = "true"`)
    two-frame trace, empty singleton-guard bypass (`assume = "millis == -1"`), and byte-for-byte
    5,744-entry gate table on `80ac408df4819dea8a1f0b61a4467a0d070371af` (`verified_live_4g_scoped_dev_probe`:
    build `74.23 s` / `2,249,960 KiB` peak RSS, `export-dag` `0.047 s`, `caller` `0.149 s`).
- **How `Whole.upToTwelve` Selects Its Shape:**
  1. In [`Whole.java`](../../../lib/tests/fixtures/arithmetic/Whole.java) lines 4–7,
     `Whole.part(long millis)` computes `seconds = Math.floorDiv(millis, 1000L)`,
     `day = Math.floorDiv(seconds, 86400L)`, and `(seconds - day * 86400) / 7000`, giving the
     shifted quotient word the two-unit `Source` `units = [Unit(1000, 0, []), Unit(86400, 0, [])]`
     with `of.before = 106751991168`.
  2. When dividing `seconds - 86400 * day` (`k = -86400`, `rest.constant = 1200`) by `by = 7000`,
     `quotients::cycles_in` ([`lib/src/bmc/quotients.rs`](../../../lib/src/bmc/quotients.rs))
     selects cycle size `by / gcd(|k|, by) = 7000 / gcd(86400, 7000) = 7000 / 200 = 35` and
     `zero = 0` (via the `on.b().multiplied(x)` branch).
  3. `Engine::in_cycles` ([`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs)) computes
     `offset = -zero - of.before = -0 - 106751991168 = -106751991168` (in Rust, not as a Java
     literal) with `units = [Unit(1000, 0, []), Unit(86400, 0, [])]`.
- **Why `native.cycles = [3024000000]` Alone Cannot Identify the Shape:**
  `Input::cycle` ([`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs)) multiplies
  `35 * 1000 * 86400 = 3,024,000,000`. Reversing the unit list to
  `[Unit(86400, 0, []), Unit(1000, 0, [])]` (or flattening to a single unit `86400000`) has
  the **exact same product `3,024,000,000`** and the same cycle bounds `[-3050056891, 3050056890]`,
  but emits a completely different circuit (`33 + 6 + 10 + 17` bit layout and linear form
  `3024000000*c + 86400000*p + 86400*u1 + u0` instead of `3024000000*c + 86400000*p + 1000*s + m`),
  proved in `wrong_unit_order_has_same_product_but_different_circuit` and rejected by our consumer
  with `refused_wrong_unit_order`.
- **Caller Bypasses (`whole_caller_eligibility_and_bypasses`):**
  - **Transcript mode (`--transcript`):** `Blaster::has_room_for` returns `false` whenever
    `self.transcript.is_some()` ([`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs)), causing
    `in_cycles` to return `None` (`native.cycles = []`).
  - **Singleton guard (`--assume "millis == -1"`):** `quotients::worth_cycling` requires initial
    interval span `most.abs_diff(least) >= 4 * divisor`, so a singleton or narrow range bypasses
    `Blaster::cycled` before cycle construction runs.

---

## 4. Arithmetic Widths, Fallback, `MIN..MIN+807` Intermediate Wrap, and Q117 Refusal

| Quantity | Value / Width | Exact Mathematical Justification & Theorem |
| --- | --- | --- |
| Frame-0 `ends`, `first..last`, `origin` | `ends = [-106751991168, 106751991167]`, `first..last = [0, 6100113781]`, `origin = -9,223,372,036,915,200,000` | `first..last` fits in signed 64 bits and `terms = 4 ≤ 16`, **but** `origin = -106751991168 * 86400 * 1000 = -2^63 - 60,424,192 < -2^63` fails `within((origin, origin), all(64))`, triggering the recursive retry with `offset = 0` and zeroed unit constants (`whole_requested_fallback_and_circuit`). |
| Effective `first..last` & `c` width | `[-3050056891, 3050056890]`, **`33` signed bits** (`sext` to 64) | `max(3050056890, -(-3050056891) - 1) = 3,050,056,890 ∈ [2^31, 2^32 - 1]`, so `128 - leading_zeros(3050056890) + 1 = 32 + 1 = 33` bits (`[-2^32, 2^32 - 1] = [-4294967296, 4294967295]`). Note `c` exceeds signed `i32` (`±2,147,483,647`). |
| `p`, `s`, `m` fresh widths | **`6`, `17`, `10` unsigned bits** (`zext` to 64) | Emitted in `units.iter().rev()` order: `35 - 1 = 34` (`6` bits, `0..63`), `86400 - 1 = 86399` (`17` bits, `0..131071`), `1000 - 1 = 999` (`10` bits, `0..1023`), totaling `33 + 6 + 17 + 10 = 66` input bits. |
| `Blaster::fit` intermediate compressions | `w1`: **`39` signed bits**; `w2`: **`55` signed bits** | Over all `c : i33, p : u6`, `w1 = 35*c + p ∈ [-150,323,855,360, 150,323,855,388] ⊂ [-2^38, 2^38 - 1]`, so `Blaster::fit` shares bit 38 across bits `38..63` without changing `w1`. Over all `c : i33, p : u6, s : u17`, `w2 = 86400*w1 + s ∈ [-12,987,981,103,104,000, 12,987,981,105,654,271] ⊂ [-2^54, 2^54 - 1]`, so `Blaster::fit` shares bit 54 across bits `54..63` without changing `w2` (`fit_truncation_w1_39_and_w2_55_exact`). |
| Penultimate 64-bit product `mul64(w2, 1000)` on `[MIN, MIN + 807]` | **Wraps by `-192` on first 808 timestamps, restored by `+ m`** | At the 808 minimum timestamps `x ∈ [-9223372036854775808, -9223372036854775001]` (`c = -3050056891, p = 17, s = 60424, m ∈ 192..999`), `w2 = -9,223,372,036,854,776`. Over `ℤ`, `1000 * w2 = -9,223,372,036,854,776,000 = i64::MIN - 192`, so in `BitVec 64` `w2 * 1000` transiently wraps across `-2^63` to `i64::MAX - 191 = +9,223,372,036,854,775,616`. Adding `m ∈ 192..999` wraps right back across `MAX → MIN` to yield exact `x = 1000*w2 + m` with **zero net wrap**, while 65-bit `sum_fits` rejects `m ∈ 0..191`. For all `x ≥ i64::MIN + 808`, even `w2 * 1000` never wraps in 64 bits (`whole_intermediate_wrap_characterization`). |
| `Blaster::sum_fits` width | **`65` signed bits** | `Sums::of(word)` records `0 + 3024000000*c + 86400000*p + 1000*s + 1*m`. `most = 3024000000 * 2^32 + 86400000 * 63 + 1000 * 131071 + 1023 = 12,987,981,108,678,272,023 ∈ [2^63, 2^64 - 1]`, so `max(129 - leading_zeros_128(most), 64) = 65`. Over all `2^66` raw tuples, the true integer sum lies strictly inside `[-2^64, 2^64 - 1]`, so 65-bit signed evaluation never wraps and `all[64] == all[63]` holds iff the true integer sum lies in `[-2^63, 2^63 - 1]` (`sumFits65_exact_no_wrap_over_all_parts`). |
| Unguarded scaled-origin mutant (`offset = -106751991168` retained) | `c`: `34` bits, `sum_fits`: `66` bits; **loses all `x < +9,223,372,036,794,351,616`** | Removing `!within((origin, origin), all(64))` wraps the 64-bit constant `origin` from `-9,223,372,036,915,200,000` to `+9,223,372,036,794,351,616` (`2^63 - 60,424,192`) inside `Sums`. Because `c ≥ 0, p ≥ 0, s ≥ 0, m ≥ 0`, every admitted tuple reconstructs a positive timestamp in `[+9223372036794351616, i64::MAX]` (`60,424,192` surviving timestamps), losing `0`, `-1`, and every negative timestamp (`whole_unguarded_mutant_loses_all_negatives_and_keeps_high_positives`). |
| Why Q117's reader refuses `Whole` | `malformed_evidence` (`request-schema`) | Untouched [`../lean-trial-certificate/verify_certificate.py`](../lean-trial-certificate/verify_certificate.py) restricts `size == 3`, `len(units) == 1`, `unit[0].size == 2`, and a 72-bit exact reconstruction circuit + flat monolithic OBDD projection. Two-unit `Whole` has 66 part bits across three multiplications (`35`, `86400`, `1000`), where a flat 66-variable output-projection OBDD blows up whereas compositional cut-point verification finishes in `< 0.1 s`. |

---

## 5. Methods, Trust Boundary, and Correspondence Separation

1. **Kernel-Checked Lean 4.36.0 Model Proof ([`WholeCoverage.lean`](WholeCoverage.lean)):**
   - Checked by `lean_kernel.check` (`tool:lean-4.36.0`, commit `611c117bfaf7...`, policy
     `foundational-v1`, `modelId = 67b01c7bed4f36fb0984708b25def29fede536f305bdbbf58afd3c9e5b551724`,
     `registrationSha256 = 31596411bacb56728de88eefac9a06890d3aa4732fc473e4c7b67a81d84247f1`).
   - Proves all 12 registered declarations using foundational axioms only (`propext`,
     `Classical.choice`, `Quot.sound`), rejects the registered false negative control (`c = -3050056891, p = 17, s = 60424, m = 191`),
     and passes negative trust controls rejecting stale module SHA-256s and `sorryAx` proof holes.
2. **Zero-Hint Checked Compositional Gate-Graph Consumer (`verify_whole_graph_compositional`):**
   - Validates bundle/graph SHA-256 digests, source attribution SHA-256s, requested two-unit shape,
     and strict 66-input / 64-output / 6-condition DAG well-formedness with **zero default-Boolean
     repair**.
   - Verifies the five part-bound conditions (`-3050056891 ≤ c`, `c ≤ 3050056890`, `p < 35`,
     `s < 86400`, `m < 1000`) exhaustively across `2^33`, `2^6`, `2^17`, and `2^10` assignments via
     budgeted MSB-first ROBDDs.
   - Certifies every local Half-Adder and Full-Adder in the 5,744-gate table (3,308 signed adder
     equations) by exhaustive 4-row / 8-row truth-table evaluation, automatically extracts the
     `w1[0..38]`, `w2[0..54]`, and `sf_all[0..64]` carry chains with **zero producer hints** (even
     after commuting every `and`/`xor` gate and reversing `condLits`), reduces `w1` (mod `2^39`),
     `w2` (mod `2^55`), `word` (mod `2^64`), and `sum_fits` (mod `2^65`) algebraically over `ℤ`,
     and discharges the remaining disjoint connected-support components (max 17 variables,
     `9,981` ROBDD nodes used out of `100,000` budget) by exhaustive ROBDD equivalence in `~90 ms`.
3. **Source-to-Graph Bridge & First Gap:**
   - `BlasterMirror` in [`check_whole_coverage.py`](check_whole_coverage.py) is cross-checked
     byte-for-byte against all 803 gates, 64 `wordLits`, and 4 `condLits` of Q114's landed Rust
     export ([`../lean-trial-lean/ExportedBridge.lean`](../lean-trial-lean/ExportedBridge.lean)),
     and matches the 5,744 `defs` entries and 6 conditions emitted by `Blaster::cycled` on
     `80ac408df4819dea8a1f0b61a4467a0d070371af` (re-executable live via `--run-scoped-rust-probe`).
   - **First unproved gap:** `Whole.upToTwelve`'s downstream Java property (`0 <= part && part <= 12`)
     and mechanical Rust-AST-to-Lean extraction of `lib/src/bmc/bits/cycles.rs` are outside the
     Lean kernel proof.

---

## 6. Validation Points, Controls, and Observed Costs

- **30 Boundary, Neighbor, Intermediate-Wrap, and Q118 Points (`test_04` & Lean `whole_boundary_and_q118_points`):**
  Verified across math stages, concrete 5,744-gate evaluation, and `2^66` CNF uniqueness at:
  `i64::MIN`, `MIN + 1`, `MIN + 807` (end of `w2 * 1000` transient wrap), `MIN + 808` (first
  non-wrapping `w2 * 1000`), `-3024000001/-3024000000/-3023999999` (negative cycle boundary),
  `-86400001/-86400000/-86399999` (negative day boundary), `-2400001/-2400000/-2399999` (Q118
  `-40 min` boundary), `-1001/-1000/-999` (negative second boundary), `-1`, `0`, `1`,
  `999/1000/1001`, `86399999/86400000/86400001`, `3023999999/3024000000/3024000001`, `MAX - 1`,
  and `i64::MAX`, plus explicit rejection of wrapping edge tuples `(c=-3050056891, p=17, s=60424, m=191)`
  and `(c=3050056890, p=17, s=25975, m=808)` by condition 6 (`65`-bit `sum_fits`).
- **Distinguishing Controls (`test_05`–`test_10`):**
  - **Missing interior input with refreshed metadata (`x = -432,198,765,432,109` ms, canonical
    witness `c = -142923, p = 4, s = 40967, m = 891`, away from all boundary and Q118 points):**
    Tested under both condition-exclusion and output-LSB-remap mutations with recomputed
    `defsCount`, `graphSha256`, and `bundleSha256`. Verified that all 30 boundary/Q118 points and
    adjacent interior points (`x ± 1`, `+424,242,424,242`) remain admitted and accurately
    reconstructed, while our compositional consumer + `2^66` Tseitin-CNF solver refutes all
    alternative `(c, p, s, m)` encodings (`833` / `834` conflicts) to report
    `confirmed_lost_input` — or `unconfirmed_loss` when alternative search is disabled.
  - **Unchanged & Valid Restored Positive Controls:** Unchanged `whole_cycled_graph.json` and a
    gate-commuted, condition-reversed 5,744-gate graph under fresh SHA-256 digests both return
    `verified_all_2_pow_64`.
  - **Wrong Unit Order, Full Metadata/Stage-Width Attribution, & Malformed-Node Controls:**
    `[86400, 1000]` (same product `3,024,000,000`, fresh digests) returns `refused_wrong_unit_order`;
    altered source digest, altered requested offset, altered `attribution.effectiveShape.effectiveOffset`,
    altered top-level `sumFitsWidth` / `partFreshBits` / `frames`, or unexpected schema keys under
    fresh bundle digests return `refused_stale_attribution` / `refused_malformed_graph`; `null`,
    empty-list, or boolean gate/literal nodes under fresh `graphSha256` + `bundleSha256` return
    `refused_malformed_graph` cleanly without `TypeError`.
  - **Live-Probe Staging & Output Validator Controls (`test_11`):** Verifies scratch crate staging
    includes `models/observer.zip` and `solvers/bitwuzla/build.json`, `--offline --locked` Cargo
    invocation, `javac -proc:none -parameters -g`, and strict validation of `Whole.class` SHA-256,
    `verified` non-vacuous caller verdict, `native.cycles`, and full two-frame requested/effective
    traces.
  - **Failed Bound / Exhausted Resource:** Tight ROBDD node budget (`max_bdd_nodes = 16`), tight
    component variable bound (`max_component_vars = 8`), and tight SAT conflict budget
    (`max_sat_conflicts = 5`) all return `inconclusive`.
  - **Untouched Q117 Reader Refusal:** `lean-trial-certificate/verify_certificate.py` refuses both
    `size = 35` two-unit `Whole` and `size = 3` two-unit requests with `malformed_evidence`.
- **Observed Resource Costs:**
  - `lean_kernel.check` on [`whole-coverage.lean-recipe.json`](whole-coverage.lean-recipe.json):
    **`~73 s`** wall, **`~1.63e6 KiB` (`~1.55 GiB`)** peak RSS.
  - Compositional `2^66` 5,744-gate graph verification: **`~0.090 s` (`~90 ms`)** wall, `9,981` peak
    ROBDD nodes.
  - Full 11-method `check_whole_coverage.py -v` suite (including Lean kernel check and all negative
    controls): **`~106 s`** wall, **`~1.55 GiB`** peak RSS.

---

## 7. Reproduction Commands and Reopen Conditions

Run from the workspace root under the project's five-minute, 4 GiB cgroup probe wrapper around each
inline probe command (`check_whole_coverage.py`'s internal `choom`/`timeout` child guard is
defense-in-depth and does not create a 4 GiB cgroup):

```sh
# 1. Full verification suite (~106 s, ~1.55 GiB peak RSS; runs compositional 2^66 check,
#    Lean 4.36.0 foundational-v1 kernel check, Q117 refusal, and all distinguishing controls):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/whole-coverage/check_whole_coverage.py --verify

# 2. Single-timestamp check (for any signed 64-bit millisecond value):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/whole-coverage/check_whole_coverage.py --point -9223372036854775808

# 3. Regenerate whole_cycled_graph.json, whole-coverage.lean-recipe.json, and results.json:
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/whole-coverage/check_whole_coverage.py --generate

# 4. Optional live 4 GiB-scoped dev-profile Rust caller + DAG export probe (host shell with user D-Bus):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/whole-coverage/check_whole_coverage.py \
  --run-scoped-rust-probe --update-results
```

**Reopen conditions:** Any SHA-256 change to [`Whole.java`](../../../lib/tests/fixtures/arithmetic/Whole.java),
[`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs),
[`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs),
[`lib/src/bmc/bits/bounds.rs`](../../../lib/src/bmc/bits/bounds.rs),
[`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs),
[`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs),
[`lib/src/bmc/quotients.rs`](../../../lib/src/bmc/quotients.rs), compiled `Whole.class`,
[`lib/lean/toolchain.json`](../../../lib/lean/toolchain.json),
[`lib/lean/foundational-v1.json`](../../../lib/lean/foundational-v1.json), or
[`lib/python/lean_kernel.py`](../../../lib/python/lean_kernel.py).
