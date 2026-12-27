# Independent Certificate Consumer for `Blaster::cycled` (Q117)

Self-contained trial demonstration for `lean/trial-certificate` (Edition 1, Pair `lc-4`: `L-C-4` / `lc-r-4`), anchored to common trial revision `3452baff566016cbe55e4701094d2ba9606e7d02`.

## Why Existing Routes Leave a Gap

1. **Solver transcript / LRAT mode disables normal cycle selection**: `Blaster::has_room_for` (`lib/src/bmc/bits/cycles.rs:184`) checks `self.transcript.is_none()`. Enabling solver transcript recording causes `Engine::in_cycles` (`lib/src/bmc/cycles.rs:132`) to skip rewriting the parameter as cycles, so a certified run cannot show that `Blaster::cycled` ran.
2. **Identical CNF across direct and fallback branches**: For width 64, signed range `[i64::MIN, i64::MAX]`, cycle size `3`, and one unit of size `2` (constant `0`, no other words), `offset = 0` runs the direct path while `offset = i64::MAX` computes `origin = 2 * i64::MAX = 18446744073709551614` (outside signed 64-bit range) and falls back recursively to `offset = 0` (`lib/src/bmc/bits/cycles.rs:125-128`). Both requests emit byte-for-byte identical clauses, gates, `word` bits, and `conditions`, so CNF or cycle counts alone cannot attribute which branch executed.
3. **Point witnesses and UNSAT solver checks do not establish whole-domain coverage**: Checking 5 assignments (`MIN`, `-1`, `0`, `1`, `MAX`) proves only those 5 witnesses. Worse, if an encoder bug makes `conditions` unsatisfiable (as happens when removing `!within((origin, origin), all(width))` on `offset = i64::MAX`, where `Sums` wraps `2 * i64::MAX` to `-2` modulo `2^64` and `sum_fits` conflicts with `cycles <= last`), any safety query `conditions ∧ ¬P(word)` becomes vacuously UNSAT. Step checking (`JVMCONTRACT_CHECK_STEPS=1`) evaluates only surviving tried inputs and misses lost inputs.

## Architecture and Protocol

- **Caller-owned external requests (`requests/*.json`, `cycle-coverage-request/v1`)**: Fix the rule (`Blaster::cycled`), 64-bit signed domain `[i64::MIN, i64::MAX]`, mandatory boundary anchors (`MIN`, `-1`, `0`, `1`, `MAX`), `Shape` (`offset = 0` vs `offset = i64::MAX`), and pinned Git/SHA-256 digests of the Rust sources outside the producer.
- **Disposable Rust producer (`produce_certificate.py`)**: Never modifies `lib/` in the checkout. Stages isolated copies under `${TMPDIR}/lc-4-q117/` or `~/.cache/in-the-loop/lc-4-q117/`, verifies byte-for-byte CNF identity between 0-byte-modified `cycles.rs` and the read-only branch-trace build, and emits narrow JSON certificates (`certificates/*.cert.json`). Also compiles disposable fault variants (`fault-no-origin-guard`, `fault-exclude-minus-one`, `fault-missing-sum-fits`) outside the repository for negative controls.
- **Zero-dependency independent consumer (`verify_certificate.py`)**: Pure Python 3 standard library only; imports nothing from `jvmcontract` and invokes no SAT solver. Supports reusing identical mathematics (`shared-math-core.json`) across both requests while verifying request and branch attribution separately.

### How the Consumer Knows the Obligation Inventory Is Complete

From the external request alone, `verify_certificate.py` independently computes the expected call-frame trace (`direct` vs `zero_origin_fallback`) and derives 12 required obligations:

1. `request-binding` — certificate `requestId` and `requestSha256` match the caller's request bytes.
2. `source-binding` — pinned source digests match, `executedCyclesRsSha256` equals either the pinned `cycles.rs` or the consumer's independently recomputed read-only trace instrumentation of that file, `ordinaryBlasterMatchesRecorded` confirms parity between `Blaster::new()` and `Blaster::recorded(Some(Transcript))`, and the complete circuit digest (`inputs`, `partsBits64`, `gates`, `extraClauses`, `emittedCnfSha256`, `word`, and `conditions`) matches the caller-owned `baselineCapture` in the request.
3. `branch-trace` — recorded `Blaster::cycled` frames start at the requested shape, match recomputed `units`, `ends`, `first`, `last`, `origin`, `terms`, and within-width guard booleans, and take the required branch.
4. `circuit-cnf-integrity` & `input-bit-widths` — free input bit widths match `Blaster::cycled`'s allocation from `effectiveShape` (`62` bits for `cycles` on valid paths, `63` on the unguarded-origin mutant; `2` bits for `position`; one `1`-bit unit), guaranteeing `|Exact_Z| < 2^67 < 2^71` so 72-bit signed reconstruction cannot wrap; `partsBits64` matches 64-bit sign/zero extensions; the gate table is a strictly ordered acyclic Boolean DAG; and its reconstructed Tseitin + extra clause stream matches `clauseCount` and `emittedCnfSha256`.
5. `part-domain-bounds` — OBDD verification that every admitted assignment satisfies `0 <= p < 3` and `0 <= r < 2`, and that `conditions` includes the individual pure-`cycles` and pure-`position` range literals expected by `Blaster::bounds`.
6. `no-unintended-wrap` — OBDD verification against an independent 72-bit signed ripple-carry circuit in the consumer that `2 * (3 * sext_72(c) + zext_72(p) + eff_offset) + zext_72(r) == sext_72(word)` for every admitted assignment.
7. `anchor-witness:-9223372036854775808`, `anchor-witness:-1`, `anchor-witness:0`, `anchor-witness:1`, `anchor-witness:9223372036854775807` — concrete gate-by-gate verification of the floor witness `x = 2(3c + p) + r` at all five named points; if any witness fails, the OBDD queries all `2^(m+3)` bit assignments to determine whether any alternative encoding exists or confirm loss.
8. `whole-domain-coverage` — exact OBDD existential projection `Covered(X) = ∃(c, p, r). ValidAdmitted(c, p, r) ∧ (word(c, p, r) == X)` over all `X ∈ [-2^63, 2^63 - 1]`, proving `Covered(X) == TRUE` (`2^64 / 2^64` inputs covered, `0` missing).

**Completeness argument**: For any downstream property `P(x)` over `D = [-2^63, 2^63 - 1]`, UNSAT of `CNF_cycled ∧ Conditions ∧ ¬P(word)` entails `∀x ∈ D, P(x)` if and only if `I ↦ word(I)` restricted to `Admitted(I)` surjects onto `D` (`whole-domain-coverage`). Downstream arithmetic and cycle deductions in `Sums`/`Bounds` additionally rely on exact unwrapped integer equality `word == 2(3c + p + eff_offset) + r` over `Z` with `0 <= p < 3` and `0 <= r < 2` (`part-domain-bounds` + `no-unintended-wrap`). Tying `Admitted(I)` and `word(I)` to the actual executed branch of the pinned Rust code for the caller's request requires `request-binding`, `source-binding`, `branch-trace`, and `circuit-cnf-integrity`.

## Reproduction and Reviewer Challenge (`lc-r-4`)

### Standalone Replay of Saved Evidence vs. Checking Later Checkout Edits

- **Standalone replay of saved evidence (`--check` / `verify_certificate.py`)**: Checks the committed narrow certificates and control fixtures against the frozen caller requests (`requests/*.json`) with zero Cargo invocations:
  - If `lib/src/bmc/bits/cycles.rs` is edited locally in the checkout, `expected_instrumented_cycles_sha256()` detects the on-disk SHA-256 mismatch against the request's `sourceBinding` and withholds the derived trace-instrumentation digest, causing the committed instrumented certificates to fail `source-binding` immediately on replay.
  - Local edits to the other tracked Rust files (`lib/src/bmc/bits.rs`, `lib/src/bmc/sums.rs`, `lib/src/bmc/bits/bounds.rs`, `lib/src/bmc/cycles.rs`) are not read from disk during `--check`, so saved-evidence replay continues checking the frozen snapshot until the caller updates `requests/*.json` (at which point old certificates fail `request-binding` or `source-binding`).
- **Checking later edits to a checkout (`--generate` / `produce_certificate.py`)**: Stages a fresh disposable copy of the checkout's `lib/` outside the repository, compiles and runs the edited Rust `Blaster::cycled` implementation, and records the checkout's current digests in the emitted certificates. `--generate` never modifies the caller-owned `requests/*.json`; when authorizing a source change, the caller must update `sourceBinding` and `baselineCapture` in `requests/*.json` separately (otherwise `verify_certificate.py` rejects the new certificates against the old caller pins at `source-binding`).

### 1. Zero-Cargo consumer replay of saved certificates and controls

```sh
python3 -B verification/experiments/lean-trial-certificate/run_trial.py --check
```

### 2. Try a single certificate (or a custom wrong certificate crafted by `lc-r-4`)

```sh
# Valid direct path (offset = 0) -> exits 0 (ACCEPTED)
python3 -B verification/experiments/lean-trial-certificate/verify_certificate.py \
  --request verification/experiments/lean-trial-certificate/requests/offset-zero.json \
  --certificate verification/experiments/lean-trial-certificate/certificates/offset-zero.cert.json

# Valid zero-origin fallback path (offset = i64::MAX) -> exits 0 (ACCEPTED)
python3 -B verification/experiments/lean-trial-certificate/verify_certificate.py \
  --request verification/experiments/lean-trial-certificate/requests/offset-i64-max.json \
  --certificate verification/experiments/lean-trial-certificate/certificates/offset-i64-max.cert.json

# Valid zero-origin fallback reusing shared mathCore -> exits 0 (ACCEPTED)
python3 -B verification/experiments/lean-trial-certificate/verify_certificate.py \
  --request verification/experiments/lean-trial-certificate/requests/offset-i64-max.json \
  --certificate verification/experiments/lean-trial-certificate/certificates/offset-i64-max-reused-math.cert.json
```

Exit codes and classifications:
- `0` — `accepted`
- `1` — `rejected` with `provenance_or_attribution_failure`, `incomplete_obligations`, or `semantic_failure`
- `2` — `rejected` with `malformed_evidence`

Pass `--json` to inspect `rejectionKind`, `firstFailedCheck`, `reason`, and counterexamples / lost-input diagnoses. Pass `--allow-unpinned-source` when testing a certificate whose `executedCyclesRsSha256` intentionally comes from a mutated producer so semantic checks run past `source-binding`.

When crafting a wrong certificate by modifying `cert["mathCore"]` in Python to test a semantic failure (rather than a `math-core-digest` integrity rejection), recompute `cert["mathCoreSha256"]` (and `emittedCnfSha256` / `clauseCount` if altering `gates` or `extraClauses`, or mutate `conditions` / `word` / `anchorWitnesses` directly which keep the Tseitin gate CNF unchanged):

```python
import hashlib, json
circ = cert["mathCore"]["circuit"]
cert["sourceProvenance"]["instrumentation"]["instrumentedCnfSha256"] = circ["emittedCnfSha256"]
cert["sourceProvenance"]["instrumentation"]["instrumentedCompleteCircuitSha256"] = hashlib.sha256(
    json.dumps(circ, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
).hexdigest()
cert["sourceProvenance"]["instrumentation"]["cnfByteForByteIdentical"] = (
    cert["sourceProvenance"]["instrumentation"].get("unmodifiedCnfSha256") == circ["emittedCnfSha256"]
)
cert["sourceProvenance"]["instrumentation"]["completeCircuitByteForByteIdentical"] = (
    cert["sourceProvenance"]["instrumentation"].get("unmodifiedCompleteCircuitSha256")
    == cert["sourceProvenance"]["instrumentation"]["instrumentedCompleteCircuitSha256"]
)
cert["mathCoreSha256"] = hashlib.sha256(
    json.dumps(cert["mathCore"], sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
).hexdigest()
```

### 3. Full disposable producer regeneration (stages copies outside checkout under `~/.cache/in-the-loop/lc-4-q117/`)

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/lean-trial-certificate/run_trial.py --generate
```

## Proved, Tested, and Assumed Boundary

- **Proved (exhaustively across all `2^64` inputs by exact OBDD evaluation of the exported circuit)**: Both requests emit circuits admitting `2^64` valid assignments in bijection with `[-2^63, 2^63 - 1]` with zero 64-bit wrap over `Z`. In the isolated `no-origin-guard` mutant on `offset = i64::MAX`, `0` of `2^66` bit assignments satisfy the emitted constraints (`2^64` inputs lost, all alternative encodings ruled out).
- **Tested**: Concrete simulation of `MIN`, `-1`, `0`, `1`, `MAX`; byte-for-byte CNF identity between unmodified and branch-traced `cycles.rs`; `has_room_for` disabling under `Transcript`; mathematical core reuse; and all distinguishing/fault/semantic/malformed/stale controls recorded in `results/summary.json`.
- **Still assumed (trusted base)**: Python 3 runtime + `verify_certificate.py` (OBDD engine, 72-bit reference circuit, SHA-256); `rustc 1.99.1` and the caller-owned baseline capture (`requests/*.json` `baselineCapture`, captured once from 0-byte-modified `cycles.rs` by reading `Blaster::new()` and `Blaster::recorded` state in `cert_probe.rs`); and downstream wiring from `Engine::cycled_parameters` (`lib/src/bmc/cycles.rs`) into path conditions and solver calls.
