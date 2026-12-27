# Probe Admission Diagnostic (`verification/experiments/probe-admission`)

Opt-in, isolated diagnostic for queue item **Q141 (`java/probe-admission`)**: checks whether the
**raw typed non-vacuity witness** found by `equivalence::vacuity` on `harness.probe` is actually
admitted by the **preserved deciding-pass input relation** of a `Verified` native `property::run`
proof.

No shipped checker files (`lib/`), default policies, or shared test inventories (`lib/tests/costs.json`)
are modified. All builds, compiled `.class` fixtures, and disposable negative mutations run strictly
inside a scratch copy under `~/.cache/in-the-loop/probe-admission-q141/`.

## Problem Addressed

In `lib/src/property.rs`, a guarded property (`--assume`) generates two separate bytecode classes:

1. `PropertyHarness.class` (`harness.bytes`), which evaluates `--assume`, invokes the target method
   (e.g. `Whole.upToTwelve(long millis)`), and throws `AssertionError` if the postcondition fails.
   Because `Whole.upToTwelve` divides `millis` by `1000` and `86400`, `cycles::check` restarts
   `check_once` (`Again::With`) so the deciding pass rewrites slot `0` through `Blaster::cycled`.
2. `probe/PropertyHarness.class` (`harness.probe`), which evaluates `--assume` and immediately
   throws `AssertionError` **before** calling the target method (`lib/src/equivalence.rs:765`).
   Because `harness.probe` performs no divisions, `equivalence::vacuity` runs without
   `Blaster::cycled`, formats a small stage-0 witness string via `render(&result)`, and drops
   `result.raw_inputs`.

As documented in `llm-dlc/loops/proof-01-arithmetic-results.md` (lines 666–668) and Q118
(`verification/experiments/lean-trial-jvm`), a second restricted proof (`--assume "millis == W"`)
or solver transcript (`JVMCONTRACT_TRANSCRIPTS`) bypasses `Blaster::cycled` and can mask a lost
input in the original deciding pass.

## Covered Preconditions and Unconditional Validation

Both `probe_driver.rs` and `admission_core.py` enforce six explicit preconditions **unconditionally
before solver access**:

1. **Scalar `long` signature**: single static target method with parameter descriptor `(J)...`
   (64-bit signed `long` in slot `0` with `descriptor == "J"`, `java_type == "long"`,
   `bit_width == 64`, and exactly 64 non-zero parameter literals), without object construction,
   receiver setup sequences, target self-calls inside `--assume`, or external `javac`-compiled
   `PropertyClaim` guards.
2. **Non-empty `--assume` and linked vacuity probe**: `--assume` is present and `harness.probe` is
   non-empty with a distinct 64-hex SHA-256 matching `vacuity_probe.probe_harness_sha256` and its
   linked probe `BmcCheckRecord` (`probe_check_id != deciding_check_id`, verdict in
   `{"Verified", "Violation", "Unverifiable"}`, and `raw_inputs[0]` explicitly present before
   `JbmcResult::arguments` so missing slots never default to `0` via `lib/src/jbmc.rs:288`).
3. **Complete deciding-pass binding and path coverage**: tracks every `bmc::check` and `check_once`
   pass across `cycles::check` restarts (`Again::With`, `Again::Perhaps`, `Again::Back`),
   `one_by_one::in_parts` leaf partitions, and `calls_as_written` retries. Verifies the main check's
   complete `deciding_pass_ids` list, `is_deciding_pass == true`, `wanted_restart == None`,
   `pass_verdict == "Verified"`, `harness_file_sha256 == sha256(harness.bytes)`,
   `complete_path_coverage == true`, `unaccounted_paths == 0`, and non-empty `call_entry_paths` at
   the resolved `target_call_pc` **before** entering the callee.
4. **Well-formed propositional input-relation cone**: verifies the read-only backward `Def` cone of
   `(param_lits, part_lits, initial_conditions, call_entry_paths)` contains only topologically
   defined `Def::Input`, `Def::And`, `Def::Xor`, and `Def::Ite` nodes covering every referenced
   literal (refusing if `Def::Lazy`, `Def::Word`, or `Def::Read` appears).
5. **Independent guard verification**: evaluates `--assume` independently on the raw typed `i64`
   witness (via `harness::expr::eval_with` / Python guard evaluation and on the real JVM via
   `GuardOracle.java`).
6. **Fresh-solver existential query (zero live solver mutation, no failed-assertion query)**:
   replays the deciding pass's Tseitin gate cone into a brand-new `Cadical` instance (or
   `PureSatSolver` for offline packet rechecks), constrains **only** the 64-bit original parameter
   word (`param_lits[k]` matched to LSB-first two's-complement bit `(w >> k) & 1`), leaves **all**
   internal variables (`cycles`, `p`, unit remainders, selector bits) unconstrained, and checks
   existential satisfiability across every captured call-entry path. (In a live cyclic pass,
   `cycles::check` sets `merge_after = 0`, so a disjunctive `||` guard merges at the expression join
   before `target_call_pc` into one disjunctive call-entry path condition; unmerged multiple
   `call_entry_paths` are also supported existentially.)

> **Important limitation**: admitting one non-vacuity witness confirms only that this specific
> typed witness is representable in the deciding pass; it **never** establishes full domain coverage.

## Outcome Taxonomy

| Category | Meaning |
| --- | --- |
| `ADMITTED_BY_DECIDING_PASS` | Guard holds independently and at least one call-entry path / internal decomposition in the cyclic deciding pass satisfies `param == witness` (reconstructed model verified on the gate DAG). |
| `ORDINARY_BYPASS_NO_CYCLES` | Witness is admitted by the deciding pass, but `Blaster::cycled` was not engaged (`effective_shapes` empty, e.g. narrow guard `<= 4096` inputs); kept separate from cyclic admission. |
| `PROBE_FAILURE_OR_VACUOUS` | Vacuity probe proved `Verified` (vacuous guard), returned non-timeout `Unverifiable`, or produced a witness failing independent guard evaluation. |
| `UNSUPPORTED_OR_MISMATCHED_EVIDENCE` | Empty guard (`--assume` omitted), missing/unlinked probe, invalid probe verdict, missing `raw_inputs[0]`, wrong/incomplete deciding-pass identity, harness SHA-256 mismatch, non-64-bit `J` slot, unaccounted call-entry paths, non-propositional/malformed gate cone, or unverified false-verdict claim on disposable/synthetic evidence. |
| `INCONCLUSIVE_SOLVER_OR_SCOPE` | Solver budget/timeout returned `None` (`UNKNOWN`), vacuity probe timed out, or the required 4 GiB `systemd-run --user --scope` cap is unavailable for `--mode live`. |
| `SURPRISING_LOST_INPUT` | Witness satisfies `--assume` independently, yet every internal decomposition across every call-entry path of the `Verified` deciding pass is `UNSAT` (`control_only: true` on disposable mutations / synthetic captured controls; `control_only: false` only on unmodified production). |
| `CONFIRMED_FALSE_PRODUCTION_VERDICT` | Intentionally **withheld** by this input-relation diagnostic (`UNSUPPORTED_OR_MISMATCHED_EVIDENCE / confirmed_false_production_verdict_withheld_requires_external_jvm_harness_replay`): preserved input-relation checking proves witness admission vs witness loss (`SURPRISING_LOST_INPUT`), whereas confirming that an arbitrary `--assert` / `--throws` claim is false on unmodified production requires an external real-JVM replay of the exact verified `PropertyHarness.class` and target `.class` bytes under `CLAUDE.md`'s hold rules. |
| `CONTROL_QUERY_ONLY` | Explicit control-only result (`control_only: true`) whenever `--witness-i64` / `--witness-override-i64` or `--flip-polarity-bit` is supplied (`control_query_sat`, `control_query_outside_guard`, `control_query_unsat_inside_guard`, or `control_query_inconclusive`). |

## Reproduction Commands

### 1. Permitted Quick Check Suite (< 3 s, no Cargo/SAT probe)

```sh
python3 -B verification/experiments/probe-admission/check_admission.py -v
```

### 2. Full Live Scratch Native Suite (Requires 4 GiB User Cgroup Scope)

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- \
  timeout 300 python3 verification/experiments/probe-admission/run_admission.py \
  --mode live \
  --out-json ~/.cache/in-the-loop/probe-admission-q141/live-summary.json
```

### 3. Independent Packet & Polarity Control Recheck

```sh
python3 -B verification/experiments/probe-admission/run_admission.py \
  --recheck-packet ~/.cache/in-the-loop/probe-admission-q141/live_runs/packet_pos_broad.json \
  --flip-polarity-bit 63
```
