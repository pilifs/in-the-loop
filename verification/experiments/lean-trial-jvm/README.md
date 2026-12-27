# Q118 — Which Lost Inputs Can a JVM Comparison Actually Detect? (`lean-trial-jvm`)

Self-contained differential test suite comparing `jvmcontract`'s `Blaster::cycled` encoding ([`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs)) and its callers ([`lib/src/bmc/cycles.rs`](../../../lib/src/bmc/cycles.rs)) against an independent arbitrary-precision `BigInteger` Java reference and real-JVM bytecode execution ([`CycleReference.java`](CycleReference.java)) on [`Whole.java`](../../../lib/tests/fixtures/arithmetic/Whole.java) and [`Cycles.java`](../../../lib/tests/fixtures/arithmetic/Cycles.java).

All Cargo builds, throwaway source mutations, and temporary files stay in disposable scratch directories under `$TMPDIR` or `~/.cache/in-the-loop/lean-trial-jvm-lc5/` — never in `/tmp` and never modifying production `lib/`, `lib/tests/costs.json`, or existing evidence.

## Files

- [`CycleReference.java`](CycleReference.java) — Independent real-JVM reference (`BigInteger` with explicit Euclidean/floor division for negative values) and reflective `.class` witness verifier (`selftest`, `candidates`, `reference`, and `caller` modes). Verifies that the live JVM's loaded `.class` bytes match the disk `.class` SHA-256 before invoking `Whole` or `Cycles`.
- [`probe_driver.rs`](probe_driver.rs) — Disposable Rust probe mounted only inside the scratch copy of `lib/` as `src/bmc/bits/trial_jvm_probe.rs` + `src/bin/trial_jvm_probe.rs`. Inspects circuit bit counts, `Sums` linear representation, `has_room_for`, candidate witness evaluation, point admission and uniqueness SAT queries, and full caller `property::run` witnesses (both shrunk `inputs` and unshrunk `found_inputs`).
- [`run_trial.py`](run_trial.py) — Repeatable runner enforcing the 4 GiB / no-swap / `choom -n 500` probe cap, staging three isolated disposable `lib/` builds, classifying every direct and caller check, verifying evidence freshness/staleness, and writing [`results.json`](results.json).
- [`check_trial.py`](check_trial.py) — Fast unit and invariant checks covering deterministic sample construction, exact lower-bound math, direct and caller outcome classification, malformed/contradictory TSV rejection, and saved [`results.json`](results.json) freshness and staleness invalidation (named `check_trial.py` rather than `test_*.py` so `lib/tests/costs.json` stays untouched).
- [`results.json`](results.json) — Complete 4 GiB-capped trial record (`schema: "lean-trial-jvm/v2"`, `probe_status: "COMPLETE"`, SHA-256 `53723528cb8342c00f48a004b628dd44f9a5fbc18bde86354a68b77baf9cee25`).

## Exact Reproduction Commands

### 1. Fast local verification and freshness check (~1.3 s, no Cargo build)

```sh
python3 verification/experiments/lean-trial-jvm/run_trial.py --verify-only verification/experiments/lean-trial-jvm/results.json
python3 verification/experiments/lean-trial-jvm/check_trial.py -v
```

### 2. Full 4 GiB-capped differential probe (Rust + CaDiCaL + real JVM)

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 verification/experiments/lean-trial-jvm/run_trial.py \
  --out ~/.cache/in-the-loop/lean-trial-jvm-results.json
```

`run_trial.py` strictly checks `/proc/self/cgroup` and `/sys/fs/cgroup` (`memory.max <= 4 GiB`, `memory.swap.max == 0`, `oom_score_adj >= 500`) or `systemd-run --user`. Inside container sandboxes without a user systemd DBus and without an enclosing 4 GiB cgroup, `run_trial.py` refuses to start Cargo/SAT uncapped, completes only the lightweight JVM `BigInteger` reference and bytecode checks, records `probe_status: "OPEN_UNAVAILABLE_4G_CGROUP_SCOPE"` (`INCONCLUSIVE_RUN / unavailable_4g_cgroup_scope`), and exits with code `3`.

## Base Revision Equivalence, Digests, and Tool Settings

- **Workspace base revision**: `ecb6ec547cdb6cac8a5c39f3474e5ee3b1b81c52`
- **Common trial reference revision**: `3452baff566016cbe55e4701094d2ba9606e7d02` (trial reference only)
- **Equivalence check**: `run_trial.py` verifies `git rev-parse HEAD:PATH` == `git rev-parse 3452baff566016cbe55e4701094d2ba9606e7d02:PATH` across all seven trial paths (`all_inputs_identical_to_trial_revision: true`):

| Path | Git object SHA-1 (identical at `HEAD` and `3452baff...`) | File SHA-256 |
| --- | --- | --- |
| `lib/src` | `39443d9cc4caae9cd2a4cd493dd54285eeaa167e` | tree manifest `c010b2190a62...` (`lib/` non-target) |
| `lib/Cargo.toml` | `018c659ce0c6def549a42530518f46f3280970cd` | `70d585a5b2981ce79f52c66102bf69dc6bbaa7d762a3c6640c6ce84b3fd45171` |
| `lib/Cargo.lock` | `3fb71957bd8959f849791e2bb7dcb5d0216b4976` | `15fdde75ae828f724291917322ea6951626c2fbab865d0353b5d3155659eb038` |
| `lib/src/bmc/bits/cycles.rs` | `666951a8ed545000db32a2091f1431af496fcd27` | `f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249` |
| `lib/src/bmc/cycles.rs` | `9206b8b8e98e3e494c3d071c2936f825e2f175f8` | `33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65` |
| `lib/src/bmc/bits/bounds.rs` | `ac6fa15ea1306ad924f63ad282125e7229248838` | `2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759` |
| `lib/tests/fixtures/arithmetic/Whole.java` | `cf485e12d3276e480865a0b9c714ed5219634756` | `085879b5ed52e5cd23ed3fe99935cbb6b32f3a26c96f38a0036aa5e86cc5743c` |

- **Compiled bytecode identities (verified on disk and via `Class.getResourceAsStream` inside the live JVM)**:
  - `Whole.class`: `7e634d3078fa71c0995da135664285eb3de0df7a8bf50300d506ab8e491d3203`
  - `Cycles.class`: `a57994ba26128fdc24532ef4e9c1bfdb4300d7006e0ddc687fe59248939bd48e`
  - `CycleReference.class`: `28b3dd52f62a966d88136b126639255e531c346e437c6efa03f269555da7cd1d`
- **Tools and execution settings**:
  - `rustc 1.99.1 (58cf8f9c3 2026-10-13)` with Cargo `--offline --locked -j 3 --config profile.dev.debug=0` (where bundled `CaDiCaL 1.9.5` keeps `[profile.dev.package.cadical] opt-level = 3` from `lib/Cargo.toml`)
  - `javac 25.0.5` (`-proc:none -parameters -g`) and Eclipse Adoptium OpenJDK 64-Bit Server VM `25.0.5+8-LTS` (`JAVA_HOME=/home/filip/.sdkman/candidates/java/25.0.5.0+8-tem`)
  - Java heap flags: `run_direct_comparison` passes `-Xmx512m` (recorded in `costs.execution_cap.java_max_heap`); `selftest` and pre-probe reference/caller checks pass `-Xmx256m`; the isolated warm-RSS measurement helper, 1-row synthetic contradiction check, and final `witnesses.tsv` caller replay run with default JVM heap sizing inside the enclosing 4 GiB cgroup (`MemoryMax=4G`, `MemorySwapMax=0`, `oom_score_adj=500`).

## Outcome Taxonomy

`classify_direct_run` and `classify_caller_run` in [`run_trial.py`](run_trial.py) separate five top-level outcomes:

1. `WRONG_RUST_ANSWER` — Semantic failure:
   - `confirmed_lost_input`: SAT proves `conditions /\ word == x` is `UNSAT` for an in-range `x`, ruling out **every** alternative `(c, p, r)` representation.
   - `wrong_reconstruction_or_wrap`: An admitted witness violates bounds, wraps modulo `2^64`, or reconstructs a different `x`.
   - `evaluator_solver_contradiction`: Candidate witness satisfies `Blaster::holds` and reconstructs `x`, yet the solver path reports `UNSAT` or failure (never counted as a clean confirmed loss).
   - `candidate_evaluation_mismatch`: Canonical floor witness fails or reconstructs the wrong word on `Blaster`'s circuit even though a SAT witness exists.
   - `vacuous_proof`: Native caller returns `verified` with a non-null `vacuous` domain-emptied marker.
   - `false_proof`: Native caller returns `verified` on a claim that the real JVM refutes on identical `.class` bytes.
   - `unconfirmed_on_real_jvm` / `unshrunk_witness_unconfirmed_on_real_jvm`: Native caller returns `violation`, but its shrunk `inputs` or unshrunk `found_inputs` witness fails to satisfy the guard and refute the assertion on the real JVM.
2. `UNCONFIRMED_WITNESS_LOSS` (`candidate_failed_alternatives_unchecked`) — Canonical floor witness `(c, p, r)` fails emitted conditions when all-encoding SAT refutation is skipped (`--candidate-only`).
3. `MISSED_OPTIMIZATION` — Sample soundness holds, but the intended cycle optimization or branch did not run (`cycles_disabled`, `unexpected_branch`, `transcript_disabled_cycles`, or `caller_bypassed_cycle_rule`).
4. `INCONCLUSIVE_RUN` — Infrastructure, budget, staleness, or specification issue (`digest_mismatch`, `unavailable_4g_cgroup_scope`, `build_or_invocation_failed`, `incomplete_comparison`, `inconsistent_admission_counts`, `solver_timeout_or_budget`, `refused`, `unverifiable_or_timeout`, `missing_real_jvm_witness_verification`, `missing_real_jvm_found_witness_verification`, or `expectation_mismatch_jvm_confirmed_violation` when a real-JVM replay confirms a violation on an expected-`verified` claim).
5. `SAMPLE_AGREEMENT` — All sampled inputs (or caller verdict and complete real-JVM witness replays) and observed branch match the real JVM reference. Always paired with the explicit non-extrapolation bound.

## Disposable Builds and What Differs from Production

`run_trial.py` stages an exact non-`target/` copy of `lib/` (`sync_tree_exact`) into scratch and compiles three isolated variants:

1. **Build 1 (`unmodified` `cycles.rs`)**: `src/bmc/bits/cycles.rs` is byte-for-byte identical to checkout (`SHA-256 f8dc99b700a9...`). Only `pub mod trial_jvm_probe;` in `src/bmc/bits.rs`, `src/bmc/bits/trial_jvm_probe.rs`, and `src/bin/trial_jvm_probe.rs` are added so `trial_jvm_probe` can call crate-internal `Blaster::cycled` while `jvmcontract` CLI runs untouched `cycles.rs`.
2. **Build 2 (`traced_and_controls` `cycles.rs`, `SHA-256 a0fcc440e3a4...`)**: Adds a thread-local call-trace hook (`record_cycled_trace`) recording `(first, last, origin, terms, first_last_fits, origin_fits, terms_fits, branch)` on each `Blaster::cycled` invocation, plus an opt-in `TRIAL_JVM_EXCLUDE_MINUS_ONE=1` control hook (inactive unless that env var is `"1"`). `run_trial.py` asserts that Build 2 produces the exact same `(variables, clauses, sat_count, unsat_count)` (`33,650`, `101,059`, `451`, `0`) as untouched Build 1 on both direct requests.
3. **Build 3 (`mutated_no_origin_guard` `cycles.rs`, `SHA-256 cc71992e86bf...`)**: Starts from clean checkout `cycles.rs` (zero trace or control edits) and removes **only** `|| !within((origin, origin), all(width))`.

## Direct Comparison: `Blaster::cycled` vs `BigInteger` JVM Reference

### Sample and Coverage (`451` unique `i64` inputs, `2,706` primary comparison rows)

Seed `0x2026122700000118` (`inputs_sha256 = 00082bcf2758ecb007749beaa59b315f930e23275a9f83416d3b2f6bf28d0499`):

- **Stratum 1 (`7` required shared points)**: `i64::MIN (-9223372036854775808)`, `-2400001`, `-2400000`, `-1`, `0`, `1`, `i64::MAX (9223372036854775807)`.
- **Stratum 2 (`188` cycle-boundary neighbours)**: `+-3` full 6-value cycles at `i64::MIN`, `0`, and `i64::MAX`, plus `+-6` neighbours around `+-2^62`, `i32::MIN`, `i32::MAX`, and `Whole.java` day/year-0000/year-9999 boundaries.
- **Stratum 3 (`256` deterministic SplitMix64 draws)**: `raw % 3` selects uniform `i64` (`82`), signed power-of-two neighbours (`94`), or in-range `(cycle, residue)` pairs (`80`), deduplicated only against already-selected inputs.

### Shape, Encoding, and Branch Evidence

Request parameters: `width = 64`, `range = all(64)`, `size = 3`, `units = [Unit { size: 2, constant: 0, words: [] }]`, comparing `offset = 0` vs `offset = i64::MAX (9223372036854775807)`.

- At `offset = 0`: `ends = (-4611686018427387904, 4611686018427387903)`, `first = -1537228672809129302`, `last = 1537228672809129301`, `origin = 0`, `terms = 3 <= 16`. Takes `ordinary_direct` (1 trace entry).
- At `offset = i64::MAX`: `first = -4611686018427387904 (-2^62)` and `last = -1537228672809129302` **both fit in signed 64 bits** (`first_last_fits = true`, `terms_fits = true`), while `origin = 2 * i64::MAX = 18446744073709551614 = 2^64 - 2 > i64::MAX` (`origin_fits = false`). Thus `!within((origin, origin), all(64))` is the **sole** guard triggering `fallback_zero_origin`, which recursively calls `Blaster::cycled` with `offset = 0` (2 trace entries: `["fallback_zero_origin", "ordinary_direct"]`).
- Notice why cycle count alone cannot identify the branch: both paths represent cycle size `3` (`unit_size = 2`, period `6`), and post-fallback `offset = i64::MAX` emits the exact same circuit as `offset = 0`: `fresh_bits = (62, 2, 1)` for `(c, p, r)` (`own()` signed places `(62, 3, 2)` because zero-extended unsigned parts `p` and `r` carry a constant `0` sign bit), `sum_terms = [6, 2, 1]`, `sum_constant = 0`, `33,650` variables, `101,059` clauses.
- On **Build 3 (`mutated_no_origin_guard`)** at `offset = i64::MAX`: fallback is skipped (`observed_branch = ordinary_direct`, `fresh_bits = (63, 2, 1)`, `eff_first = -4611686018427387904`, `eff_last = -1537228672809129302`). Inside `Blaster::mul(&word, &2)`, the constant offset `2 * i64::MAX = 2^64 - 2` wraps modulo `2^64` in `Sums` to **`sum_constant = -2`**. `Blaster::sum_fits(&sum, 64)` then requires `-2^63 <= 6c + 2p + r - 2 <= 2^63 - 1` while `c <= -1537228672809129302`. At the maximum (`c = -1537228672809129302, p = 2, r = 1`), `6c + 2p + r - 2 = -9223372036854775809 = i64::MIN - 1 < i64::MIN`. Consequently, **`any_input_admitted = UNSAT`** (`153` conflicts) and **`451/451` sampled points are `confirmed_lost_inputs`** (every alternative `(c, p, r)` encoding ruled out by SAT).

| Shared point `x` | Canonical `(c, p, r)` (`x = 2(3c + p) + r`) | Production (`off=0` & `off=MAX`) | Mutated `off=MAX` raw `(c_raw, p_raw, r_raw)` | Mutated `off=MAX` wrapped-origin linear sum | Mutated `off=MAX` SAT |
| --- | --- | --- | --- | --- | --- |
| `-9223372036854775808` (`MIN`) | `(-1537228672809129302, 2, 0)` | `SAT`, `UNIQUE`, no wrap | `(-4611686018427387904, 1, 0)` | `-27670116110564327424` (`< MIN`) | `UNSAT` (confirmed lost) |
| `-2400001` | `(-400001, 2, 1)` | `SAT`, `UNIQUE`, no wrap | `(-3074457345618658603, 1, 1)` | `-18446744073711951617` (`< MIN`) | `UNSAT` (confirmed lost) |
| `-2400000` | `(-400000, 0, 0)` | `SAT`, `UNIQUE`, no wrap | `(-3074457345618658603, 2, 0)` | `-18446744073711951616` (`< MIN`) | `UNSAT` (confirmed lost) |
| `-1` | `(-1, 2, 1)` | `SAT`, `UNIQUE`, no wrap | `(-3074457345618258603, 1, 1)` | `-18446744073709551617` (`< MIN`) | `UNSAT` (confirmed lost) |
| `0` | `(0, 0, 0)` | `SAT`, `UNIQUE`, no wrap | `(-3074457345618258603, 2, 0)` | `-18446744073709551616` (`< MIN`) | `UNSAT` (confirmed lost) |
| `1` | `(0, 0, 1)` | `SAT`, `UNIQUE`, no wrap | `(-3074457345618258603, 2, 1)` | `-18446744073709551615` (`< MIN`) | `UNSAT` (confirmed lost) |
| `9223372036854775807` (`MAX`) | `(1537228672809129301, 0, 1)` | `SAT`, `UNIQUE`, no wrap | `(-1537228672809129302, 2, 1)` | `-9223372036854775809` (`MIN - 1`) | `UNSAT` (confirmed lost) |

| Direct comparison run | Observed branch | Fresh bits `(c,p,r)` / `own` | Vars / Clauses / Solves | Admitted / Unique / Lost | Verdict |
| --- | --- | --- | --- | --- | --- |
| `prod_untouched` `offset=0` | `ordinary_direct` | `(62,2,1)` / `(62,3,2)` | `33,650` / `101,059` / `903` | `451` / `451` / `0` | `SAMPLE_AGREEMENT` |
| `prod_untouched` `offset=i64::MAX` | `fallback_zero_origin` | `(62,2,1)` / `(62,3,2)` | `33,650` / `101,059` / `903` | `451` / `451` / `0` | `SAMPLE_AGREEMENT` |
| `prod_traced` `offset=0` | `["ordinary_direct"]` | `(62,2,1)` / `(62,3,2)` | `33,650` / `101,059` / `903` | `451` / `451` / `0` | `SAMPLE_AGREEMENT` |
| `prod_traced` `offset=i64::MAX` | `["fallback_zero_origin", "ordinary_direct"]` | `(62,2,1)` / `(62,3,2)` | `33,650` / `101,059` / `903` | `451` / `451` / `0` | `SAMPLE_AGREEMENT` |
| `mutated_no_origin_guard` `offset=0` | `ordinary_direct` | `(62,2,1)` / `(62,3,2)` | `33,650` / `101,059` / `903` | `451` / `451` / `0` | `SAMPLE_AGREEMENT` |
| `mutated_no_origin_guard` `offset=i64::MAX` | `ordinary_direct` (no fallback, `sum_const=-2`) | `(63,2,1)` / `(63,3,2)` | `20,108` / `60,568` / `452` | `0` / `0` / `451` (`any=UNSAT`) | `WRONG_RUST_ANSWER (confirmed_lost_input)` |

## Caller Connection: `Whole.java` and `Cycles.java` on Identical `.class` Files

- **Real-JVM three-point check on `Whole.class` (`7e634d3078fa...`)**:
  - `millis = -2,400,001` (`day = -1, second_of_day = 83,999, part = 11`): `upToTwelve = true`, `twelveIsLater = true`
  - `millis = -2,400,000` (`day = -1, second_of_day = 84,000, part = 12`): `upToTwelve = true`, `twelveIsLater = false`
  - `millis = -1` (`day = -1, second_of_day = 86,399, part = 12`): `upToTwelve = true`, `twelveIsLater = false`
- **How `Whole.java` invokes `Blaster::cycled`**:
  Under `--assume "true"` (and `years_0_to_9999`), `Whole#upToTwelve` and `Whole#twelveIsLater` invoke `Blaster::cycled` with a **two-unit shape**: `unit_sizes = [1000, 86400]`, `unit_constants = [0, 0]`, `size = 35` (`native.cycles = [3024000000]`), `offset = -106751991168`, `first = 0`, `last = 6100113781` (`first_last_fits = true`), `terms = 4` (`terms_fits = true`), and `origin = -9,223,372,036,915,200,000 < i64::MIN` (`origin_fits = false`).
  - **Production**: Triggers `fallback_zero_origin -> ordinary_direct (offset=0, first=-3050056891, last=3050056890)`. `upToTwelve` verifies; `twelveIsLater` finds unshrunk `found_inputs = ["-2000"]` and shrunk `inputs = ["-1"]` (both replayed and confirmed to refute `result` on the real JVM). Pinning `-2,400,001`, `-2,400,000`, and `-1` inside `--assert` (`millis != X || result == V` and `millis != X || result != V`) keeps `Blaster::cycled` engaged (`cycles = [3024000000]`) and produces exact matching verdicts and real-JVM-confirmed witnesses at all three timestamps.
  - **Mutated (`mutated_no_origin_guard`)**: `origin = -9,223,372,036,915,200,000` wraps modulo `2^64` in `Sums` to `+9,223,372,036,794,351,616` (`Long.MAX_VALUE - 60,424,191`), cutting off every negative and ordinary timestamp (retaining only the last `60,424,192` ms `~ 16.78` hours below `Long.MAX_VALUE`, where `twelveIsLater` happens to be `true`). This produces **5 false proofs (`WRONG_RUST_ANSWER / false_proof`)**: unpinned `Whole#twelveIsLater`, `years_0_to_9999`, and the three pinned reachability checks at `-2,400,001`, `-2,400,000`, and `-1`.
- **Caller bypass via narrow `--assume`**:
  Using `--assume "millis == -2400000L"` restricts the guarded range to 1 value (`< 4096 = quotients::MANY`), so `bmc/cycles.rs` **bypasses `Blaster::cycled` completely** (`native.cycles = null`, `inputs_tried = 1`, `cycled_trace = []`). Even on `mutated_no_origin_guard`, this narrow `--assume` still finds `-2,400,000` and masks the `Blaster::cycled` bug! Our classifier catches this as `MISSED_OPTIMIZATION (caller_bypassed_cycle_rule)`.
- **Transcript control on unmodified `jvmcontract` CLI**:
  Running `jvmcontract prove Whole#upToTwelve` with `JVMCONTRACT_TRANSCRIPTS` set makes `b.transcript.is_some()` true, so `Blaster::has_room_for(35)` returns `false` and `native.cycles` drops from `[3024000000]` to `[]` (`MISSED_OPTIMIZATION / transcript_disabled_cycles`).
- **`Cycles.roundedLessOn` guard control (`Cycles.class` `a57994ba2612...`)**:
  Under `inCycle < 1095`, native returns `verified` (`cycles = [1461]`, `unit_sizes = []`, `offset = 0`, `ordinary_direct`, `inputs_tried = 2190`). Widening the guard to `inCycle < 1096` admits `inCycle = 1095` (real JVM `Cycles.roundedLessOn(1095L, 1095) == false`); native returns `violation` with complete witness `["65379", "1095"]` (`65379 = 44 * 1461 + 1095`), replayed and confirmed on the real JVM (`SAMPLE_AGREEMENT`).

## Distinguishing Controls and the First Blind Spot

| Control | Setup | Observed outcome | What it demonstrates |
| --- | --- | --- | --- |
| `exclude_minus_one_full_sample` | `TRIAL_JVM_EXCLUDE_MINUS_ONE=1` in `Blaster::cycled` on 451-point sample | `WRONG_RUST_ANSWER (confirmed_lost_input)` (`1/451` UNSAT at `x = -1`) | Explicit boundary stratum catches `-1` loss and rules out all `(c, p, r)` encodings. |
| `exclude_minus_one_seeded_only_blind_spot` | Same `-1` exclusion on the 256 SplitMix64 draws alone | `SAMPLE_AGREEMENT` (`256/256` SAT) | Pure random sampling (`256 / 2^64`) misses a single-point boundary exclusion. |
| `exclude_minus_one_whole_unpinned_survives` | Same `-1` exclusion on unpinned `Whole#twelveIsLater` (`--assume "true" --assert "result"`) | `SAMPLE_AGREEMENT` (`violation`, `found_inputs=["-2000"]`, shrunk `inputs=["-1"]`) | **Subtle caller blind spot**: SAT avoids the excluded `-1` and finds `-2000`; then `jvmcontract`'s bytecode-interpreter shrinker (`replay`) shrinks `-2000` back to `-1` *outside* the SAT circuit! |
| `exclude_minus_one_whole_pinned_caught` | Same `-1` exclusion on `Whole#twelveIsLater` with `--assert "millis != -1L \|\| result != false"` | `WRONG_RUST_ANSWER (false_proof)` (`verified`) | Pinning `-1` inside `--assert` forces the SAT circuit itself to cover `-1`, exposing the false proof. |
| `exclude_unsampled_point_blind_spot` | `--exclude-point -1234567890123` (unsampled interior `i64`) on 451-point sample | `SAMPLE_AGREEMENT` (`451/451` SAT) | **First fundamental gap**: any sparse input loss disjoint from the finite sample `S` is invisible to JVM differential sampling. |
| `unconfirmed_candidate_only_loss` | `--candidate-only --exclude-point -1` | `UNCONFIRMED_WITNESS_LOSS` | Separates canonical-witness rejection from an all-encoding SAT refutation. |
| `inconclusive_zero_conflict_budget` | `--conflict-budget 0` | `INCONCLUSIVE_RUN (solver_timeout_or_budget)` (`451` `UNKNOWN`) | Separates solver resource exhaustion from lost inputs. |
| `contradiction_cand_ok_sat_unsat` | Synthetic 1-row TSV with `cand_ok=1, cand_word=-1, sat_status=UNSAT` | `WRONG_RUST_ANSWER (evaluator_solver_contradiction)` (`confirmed_lost_inputs=0, internal_contradictions=1`) | Separates an internal circuit-evaluator vs SAT-solver contradiction from a lost-input count. |

## Proved, Tested, and Assumed — Plus Detection Lower Bounds

- **Proved**:
  - Under `mutated_no_origin_guard` at `offset = i64::MAX`, `solve_with(&conditions) == Some(false)` (`UNSAT`) proves **all `2^64` signed inputs are lost** across every `(c, p, r)` bit assignment (matching the exact linear bound `max(6c + 2p + r - 2) = i64::MIN - 1`).
  - At each of the `451` sampled inputs on production `offset = 0` and `offset = i64::MAX`, SAT proves the canonical floor decomposition `x = 2(3c + p) + r` is the **unique** satisfying representation (`451/451 UNIQUE`).
- **Tested (not an all-input proof)**:
  - `451` distinct `i64` inputs (`451 / 2^64 ~ 2.445e-17` of the 64-bit domain) across `6` primary direct `Blaster::cycled` runs (`2,706` rows) plus `5` direct Rust control runs (`4 * 451 + 256 = 2,060` rows) and `1` synthetic contradictory TSV row (`2,061` control observations total), `27` native caller probes across `Whole` and `Cycles` (`18` production + `7` primary-mutation + `2` `-1`-exclusion caller checks) plus `2` unmodified `jvmcontract` CLI transcript-control invocations, and `15` complete witness replays (`12` shrunk `inputs` + `3` unshrunk `found_inputs`) on the real JVM.
- **Still assumed**:
  - Behavior of `Blaster::cycled` on the `2^64 - 451` unsampled `i64` inputs and on untested `(width, range, size, units, offset)` shapes;
  - Soundness of OpenJDK `25.0.5+8-LTS` (`BigInteger` arithmetic and JVM bytecode execution);
  - Soundness of bundled CaDiCaL `1.9.5` on `UNSAT` claims (no external SAT proof checker is installed on `PATH`);
  - Faithfulness of the Build 2 trace hook (cross-checked against untouched Build 1 by identical variable, clause, and SAT/UNSAT counts).
- **Lower bound on what the tests catch**:
  - **Strict deterministic worst-case guarantee (fixed seed `0x2026122700000118`)**: Because the 451-point sample `S` is fixed, adversarial worst-case detection over arbitrary lost sets `L` is `100%` iff `L` intersects `S` — guaranteed whenever `|L| >= 2^64 - 451 + 1` (including the scaled-origin mutation where `|L| = 2^64`), and `100%` for any fault losing `MIN`, `-2400001`, `-2400000`, `-1`, `0`, `1`, `MAX`, or an entire `(p, r)` residue class modulo `6` — and `0%` whenever `L` is disjoint from `S` (such as `L = {-1234567890123}`).
  - **Hypothetical i.i.d. uniform reference (if `M = 256` fresh uniform `i64` draws were taken per run)**: Detection probability against a fixed lost fraction `alpha = |L| / 2^64` is `1 - (1 - alpha)^256`, so miss rate `<= beta` requires exact `alpha >= 1 - beta^(1/256) = -expm1(ln(beta)/256)`: **`alpha >= 1.1634%`** for `95%` detection and **`alpha >= 1.7828%`** for `99%` detection (`97.2138%` on a `1/72` 40-minute window; `1 - (5/6)^256 ~ 1 - 5.37e-21`, rounded to `1.0` at 12 decimals in [`results.json`](results.json) rather than exact certainty, on a `1/6` residue class; `256 / 2^64 ~ 1.388e-17` on a single arbitrary point). Sampled agreement must never be extrapolated to an all-input proof.

## Costs, Recheck Triggers, and Evidence Invalidation

- **Measured 4 GiB-capped costs ([`results.json`](results.json))**:
  - Full 3-build suite under `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500` (with Cargo dependency crates already cached in scratch `cargo-target` from an initial cold attempt that stopped after compiling when `Cycles` witness JSON lacked a closing quote; an uninterrupted end-to-end cold-`cargo-target` run was not separately timed): **`54.843 s`** wall time, **`1,805.73 MiB`** peak child RSS (`javac`: `0.951 s`; Build 1 CLI+probe: `8.372 s`; Build 2 traced+controls: `12.967 s`; Build 3 primary mutation: `10.715 s`).
  - Warm repeat of the **two direct `Blaster::cycled` requests only** (`offset = 0` and `offset = i64::MAX`, 451 inputs each, no Cargo build and excluding the 27 caller checks): **`1.924 s`** total.
  - Single warm Rust probe (`offset = i64::MAX`, 451 inputs, 903 SAT solves): **`0.7954 s`**, **`40.29 MiB`** peak RSS.
  - Single warm JVM `BigInteger` reference (`offset = i64::MAX`, 451 inputs): **`0.0978 s`**, **`54.62 MiB`** peak RSS.
  - Real-JVM `Whole` / `Cycles` checks + 15 witness replays: **`0.103 s`**.
  - Manual steps: None when run inside a session with `systemd-run --user` (or an enclosing 4 GiB no-swap cgroup); `0` permanent files outside `verification/experiments/lean-trial-jvm/`.
- **Recheck triggers and stale-evidence behavior (`verify_evidence_freshness`)**:
  - [`results.json`](results.json) locks the SHA-256 of the 13 tracked source files (`lib/src/bmc/bits/cycles.rs`, `lib/src/bmc/cycles.rs`, `lib/src/bmc/bits/bounds.rs`, `lib/src/bmc/sums.rs`, `lib/src/bmc/bits.rs`, `lib/Cargo.toml`, `lib/Cargo.lock`, `Whole.java`, `Cycles.java`, and all four experiment source/test files), compiled `.class` digests (verified on disk vs `Class.getResourceAsStream` during full runs), and live `java.runtime.version` + `rustc --version`.
  - `run_trial.py --verify-only results.json` checks the 13 locked source-file SHA-256 digests and live `rustc --version` + `java.runtime.version` without recompiling `.java` sources to recompute `.class` digests; on the current checkout it returns `"status": "FRESH"`.
  - Changing `cycles.rs` (tested automatically against `mutated_no_origin_guard_cycles.rs`) or changing the live JDK (`25.0.5+8-LTS -> 21.0.13+9-LTS`) immediately flips `verify_evidence_freshness` to `"status": "STALE_EVIDENCE"`, `recheck_required: true`, and `INCONCLUSIVE_RUN (digest_mismatch)`, preventing stale sample agreement from surviving a code or toolchain change.

## Recommendation: Reuse as an External Oracle, Not as a Standalone Soundness Proof

**Reuse selectively as a fast companion oracle and caller/witness regression gate, not as the sole soundness proof for `Blaster::cycled`:**

- **Where it adds unique value**: Unlike proofs or certificates inside the Rust/Lean model alone, running `CycleReference.java` and compiled `.class` fixtures on a real JVM tests end-to-end semantic correspondence against actual Java bytecode and arbitrary-precision floor arithmetic (`1.924 s` warm for the two direct 451-input requests; `54.843 s` for the full 3-build, 27-caller-probe suite with cached Cargo dependencies), catches dense domain collapses (like the scaled-origin wrap, which loses `100%` of the synthetic request and `> 99.999999999%` of `Whole.java`'s `long` domain), catches subtle caller/shrinker interactions (such as narrow `--assume` bypassing `Blaster::cycled`, `JVMCONTRACT_TRANSCRIPTS` disabling `has_room_for`, or interpreter shrinking masking a circuit exclusion unless `--assert` pins the point), and verifies every counterexample witness on identical loaded `.class` bytes.
- **Why it is insufficient alone**: Finite JVM sampling covers `451 / 2^64` (`~2.445e-17`) of a 64-bit input space and cannot detect sparse input losses outside the sample (`-1_234_567_890_123`) or narrow-offset edge shapes that were never sampled. Pair this real-JVM differential harness with an all-input formal proof (e.g., Lean bit-blasting/encoding soundness or bounded/symbolic equivalence over all widths and offsets) so the formal proof establishes universal coverage while the real-JVM check anchors the formal spec and caller pipeline to actual JVM execution.
