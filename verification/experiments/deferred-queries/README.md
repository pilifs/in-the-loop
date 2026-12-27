# Deferred SAT Query Clause & Assumption Diagnostic (`Q179` · `java/deferred-queries`)

Independent diagnostic for the production Rust deferred-encoding path
(`Blaster::defer` -> `Blaster::cycled` -> `Blaster::solve_with` -> `give_needed` / `number` /
`renew` -> `dyn Sat` / `Cadical`), verifying that a sequence of changing queries over one
`Blaster` instance delivers the intended projected Boolean relation over the 65 original part
inputs even when:

- only a demand-driven subset of gates is emitted (`38` of `2,514` gate clauses / `11` of `736`
  boolean gates on subset queries `#1` and `#7`, leaving `725` gates absent; `1,791` of `2,514`
  gate clauses / `555` of `736` boolean gates after demand expansion, leaving `181` irrelevant gates
  completely absent),
- dense solver variable numbering depends on query root traversal order (and changes under arbitrary
  bijective renumberings or post-renewal root permutations),
- persistent clauses accumulate across successive SAT and UNSAT calls while signed assumptions hold
  per call only,
- solver-free returns (`FALSE = -1` in assumptions) bypass `renew()`, `give_needed()`, `number()`,
  and `Sat::solve`, and
- `Blaster::renew()` replaces the active solver (`Sat::fresh()`) at a fresh generation boundary that
  must not inherit prior generation clauses or variable numbers.

## Relationship to Landed Artifacts (Preserving Evidence Distinctions)

| Work Item | Landed Revision | Evidence Kind | What It Establishes & Why Q179 Remains Separate |
|---|---|---|---|
| **Q117** ([`shared-math-core.json`](../lean-trial-certificate/certificates/shared-math-core.json)) | `dac7605d095e` | Frozen eager circuit certificate | Captures all `2,515` clauses eagerly via `Blaster::recorded(Some(transcript))` (`deferred = None`, identity variable IDs `1..802`). Transcript mode disables `has_room_for` (`false`) and never exercises `defer()`, subset LIFO numbering, per-query assumption changes, or `renew()`. |
| **Q140** ([`cycle-graph/README.md`](../cycle-graph/README.md)) | `bd3242dbc090` | Static saved gate-graph proof | Proves universal `2^65` arithmetic semantics of the saved 803-slot pre-numbering DAG (`d545cabe0d67...`) in Lean `4.36.0` and an independent ROBDD checker. Stops before `Blaster::defer()`, `give_needed()`, Tseitin CNF emission, and `Sat::solve`. |
| **Q118** ([`lean-trial-jvm/results.json`](../lean-trial-jvm/results.json)) | `ba5139737f9b` | Sampled JVM differential receipt | Compares `451` sampled inputs (`451 / 2^64`) against real JVM execution; non-universal and does not inspect incremental `Sat` clauses or assumptions. |
| **Q143** ([`evidence-recheck/README.md`](../evidence-recheck/README.md)) | `c8b196d17f4f` | Offline invalidation analyzer | Evaluates which source, crate, embedded-model, or tool edits reopen Q114 and Q118 slices without silently inferring missing pins. |
| **Q179** (this folder) | Candidate on `3c51f04e3bcb` | Live deferred `Sat`-interface capture + `2^65` two-way projected verifier | Captures actual `Sat::add_clause`, `Sat::solve`, and `Sat::fresh` calls *before* `Cadical` answers—with `transcript == None` and `has_room_for(3) == true`—and proves two-way equivalence of the projected solver formula across all `2^65` part-bit assignments for every query step. |

## Base Reconciliation (`3452baff5660`, `dac7605d095e`, `bd3242dbc090` -> `3c51f04e3bcb`)

All 11 core `bmc`/`Cargo` files (`lib/Cargo.toml`, `lib/Cargo.lock`,
`lib/src/bmc/{mod,bits,sat,cycles,sums,linear,transcript}.rs`, and
`lib/src/bmc/bits/{cycles,bounds}.rs`) are byte-for-byte unchanged from common trial revision
`3452baff566016cbe55e4701094d2ba9606e7d02`, while the reviewed Q117
(`dac7605d095e8c0533a45c3fe3109e348a4ee3af`) and Q140 (`bd3242dbc0909adbdff1d3e9b07095a70b960f11`,
referencing Q114 `3a400fa58ec8bd3dba675951aa698dbf6d37660c`) artifacts—which landed after
`3452baff5660`—are byte-for-byte unchanged from their respective landed commits. Across the wider
monolithic `jvmcontract` crate (`lib/src` Git tree `86ca96e0274392395b0df8aadd5217d01710b8a5`),
unrelated modules landed between `3452baff5660` and `3c51f04e3bcb` (`230` total Rust + embedded
`include_bytes!` / `include_str!` / `model!` crate inputs). Every capture pins **both** all 11 core
file SHA-256 / Git-blob digests and the full 230-file `crateCompilationUnit.manifestSha256`.

## Architecture & Two-Way Projected-Relation Argument

1. **Disposable Non-Transcript Producer ([`capture_deferred.py`](capture_deferred.py))**:
   - Stages an isolated copy of `lib/` outside the checkout (`~/.cache/in-the-loop/lc-4-q179/`) and
     leaves `lib/src/bmc/sat.rs` and all `Blaster` method bodies **0-byte modified**.
   - Wraps `Cadical::new()` in `ObservingSat: Sat` (`Blaster::over(obs_solver, None)`), confirming
     `transcriptEnabled == false`, `hasRoomForWithoutTranscript == true`, `takesTerms == false`, and
     `clausesEmittedBeforeFirstQuery == 1` (only unit clause `[1]` before `solve_with`).
   - Records `solverGeneration`, `generationBootstrapClauses`, `demandAddedClauses`,
     `activeClauseCount`, and `signedSolverAssumptions` **inside `ObservingSat::solve` before
     `inner.solve(assumptions)` runs**, while separating solver-free `FALSE` (`-1`) returns where
     `ObservingSat::solve` is never called.
   - Exercises the unmodified production `Blaster::renew()` method via the same `solvers` threshold
     seam used in `lib/src/bmc/bits.rs` unit tests (`solvers.least = 0`, `solvers.idle = u64::MAX / 4`,
     `solvers.refuting = 0`), triggering `Sat::fresh()` into generation 2.
   - Compares every capture step-by-step against an **uninstrumented** `Blaster::new()` baseline
     compiled from 0-byte-modified `cycles.rs` and `sat.rs` (`answer`, `solves`, `clauses`,
     `emittedVariables`, `solverGeneration`, `numbersInGeneration`, `work`, `eval(word)`,
     `conditionsHold`, and `snapshot` part values).

2. **Pure-Stdlib Independent Verifier ([`verify_deferred.py`](verify_deferred.py))**:
   - Zero subprocesses, zero imports from `capture_deferred.py` or `jvmcontract`, and zero host
     inference when a source, crate, solver, or tool pin is missing or empty.
   - Independently derives `direct` (1 frame, `offset = 0`) vs `zero_origin_fallback` (2 frames,
     `offset = i64::MAX`, depth-0 `origin = 18446744073709551614 > i64::MAX`) from the external
     schedule request alone, and binds the observed pre-numbering graph to Q117
     `shared-math-core.json` and Q140's canonical 803-slot DAG digest (`d545cabe0d67...`).
   - Reconstructs required gate and part-input cones backward from the raw pre-numbering query
     literals independently of the producer's emitted list.
   - Proves **both directions** of the projected relation across all `2^65` assignments to
     `(c : 62b, p : 2b, r : 1b)` at every solver call by combining:
     - **Gate-wise Tseitin & multiset inventory accounting**: Checks `1 -> 1`, strict injectivity and
       within-generation persistence of the variable map $\mu$, preservation of 64-bit
       sign/zero-extended part aliases (`c[61..63]`, `p[2..63] = -1`, `r[1..63] = -1`,
       `word[0] == r[0]`), exact canonical Tseitin clause **multiplicities** for `[1]` plus every
       needed and previously held gate in the active generation (rejecting both unaccounted extra
       clauses and redundant duplicate clauses), zero irrelevant unrequested gates, and exact
       per-call signed assumptions with zero stale carryover.
     - **Exact 65-input ROBDD existential projection & counterexample extraction**: Compiles both
       the pre-numbering query $G \wedge Q_k$ and the raw active solver CNF
       $\exists \xi.\; (\mathcal{C}_{\text{active}} \wedge A_k)$ into a shared Reduced OBDD (binding
       uniquely functional Tseitin gates topologically and assigning free existential BDD variables
       $\xi$ to any solver variable lacking a complete Tseitin definition or colliding on $\mu$).
       Any forward exclusion ($B_{\text{ref}} \wedge \neg B_{\text{solver}}^{\text{proj}} \neq \bot$)
       or reverse admission ($B_{\text{solver}}^{\text{proj}} \wedge \neg B_{\text{ref}} \neq \bot$)
       yields an explicit concrete 65-bit counterexample `(c, p, [r], unwrappedExactZ, graphWord64)`.

## Reliance on Recorder & Mapper, Reopening Triggers, and First Uncovered Boundary

- **Reliance on the recorder and mapper (and pre-solve vs post-`solve_with` observation split)**:
  - Inside `ObservingSat::solve(&mut self, assumptions: &[Lit])`, `ObservingSat` captures
    `solverGeneration`, `callIndexInGeneration`, `generationBootstrapClauses`,
    `demandAddedClauses`, `activeClauseCount`, `maxObservedClauseOrAssumptionVar`, and
    `signedSolverAssumptions` **strictly before** `self.inner.solve(assumptions)` runs
    (`capturePhase == "before_solver_answer"`).
  - By contrast, `maxSolverVariable` (`b.numbers`) and `newlyMappedVariables` (`b.numbered(v)`) are
    read from `Blaster` immediately after `b.solve_with(&raw_lits)` returns, and are explicitly
    tagged `mapperReadPhase == "post_solve_blaster_numbering_table_invariant_across_single_boolean_sat_solve"`.
    `Sat::solve` **cannot** renumber `Blaster` across that call because in
    `Blaster::solve_with` (`lib/src/bmc/bits.rs:2428-2466`) `self.renew()`, `self.give_needed()`,
    and `assumptions.iter().map(|&l| self.number(l))` all finish *before*
    `self.solver.solve(&assumptions)` is invoked (`&mut dyn Sat` holds no reference to `Blaster`),
    the probe asserts `b.lazy.is_empty() && b.reads.is_empty() && b.congruent.is_empty()` and
    at-most-one `ObservingSat::solve` dispatch per `solve_with`, and lines 2445-2466 after
    `self.solver.solve(&assumptions)` only update `solving`/`solvers.refuting` timing and conflict
    accounting without touching `self.numbers`, `self.held`, `self.numbered_inputs`, or
    `self.solvers.at`.
  - Because pure-input variables (`Def::Input`) appear in clauses only through fanout gates or raw
    assumptions, `verify_deferred.py` relies on `newlyMappedVariables`
    ($\mu : V_{\text{graph}} \to V_{\text{solver}}$) to identify which solver variable represents each
    of the 65 named part-input bits `(c[0..61], p[0..1], r[0])`. Given $\mu$ on those inputs, the
    verifier trusts **nothing** about internal gate numbering or dependency selection: any arbitrary
    consistent bijective renumbering passes, whereas any duplicate/remapped variable, input
    collision, missing gate clause, extra clause, wrong sign, stale assumption, or inconsistent
    `postSolveObservation` counter/generation is rejected.
- **Recorded disposable build artifacts & remaining unpinned native dependencies**:
  - *Recorded per-variant digests (`provenance.captureChanges.disposableVariantArtifacts`)*: Every
    capture pins the exact SHA-256 of generated `src/bmc/bits.rs` (`compiledBitsSha256`), generated
    `src/bmc/bits/cycles.rs` (`compiledCyclesSha256`), untouched `src/bmc/sat.rs`
    (`compiledSatSha256`), instantiated `src/bmc/bits/deferred_probe.rs`,
    `src/bin/deferred_query_probe.rs`, `probeBundleSha256`, and the compiled
    `deferred_query_probe` ELF binary (`compiledBinarySha256` + byte size) for **both**
    `unmodifiedBaseline` and `instrumentedCapture`, and `verify_deferred.py` cross-checks them
    alongside `lib/Cargo.lock` (`cadical`), `lib/Cargo.toml` (`profile.test-fast`), Q117
    `shared-math-core.json`, Q140 `cycle-graph/results.json`, and Q114 `ExportedBridge.lean`.
  - *Remaining unpinned native dependencies (`--generate`)*: Host C++ compiler (`c++`/`g++` invoked
    by the `cc` crate in `cadical 0.1.16` `build.rs` to compile bundled CaDiCaL `1.9.5` C++ sources),
    host linker (`ld`/`cc`), dynamically linked system shared libraries/headers (`libstdc++.so`,
    `libgcc_s.so`, `libm.so`, `libc.so` / `glibc`), and host kernel/CPU ABI (`x86_64-unknown-linux-gnu`)
    are outside `Cargo.lock`.
  - *Offline projected-relation check (`--check`)*: Zero unpinned build or host tool inputs for
    formula, multiset-inventory, and source/manifest pin verification (pure Python standard library
    over committed JSON artifacts). Note that `linkedSolver.runtimeSignature` / `statementRecord`
    and `disposableVariantArtifacts.*.compiledBinarySha256` are **producer-observed attestations**
    recorded during `--generate`—the offline reader checks their schema and consistency with
    `lib/Cargo.lock`, but does not rebuild or disassemble native ELF binaries offline.
- **Changes that reopen saved evidence**:
  - Direct: edits to `lib/src/bmc/{mod,bits,sat,cycles,sums,linear,transcript}.rs` or
    `lib/src/bmc/bits/{cycles,bounds}.rs`.
  - Conservative compilation unit: any edit changing the 230-file `crateCompilationUnit.manifestSha256`
    (including `lib/Cargo.toml`, `lib/Cargo.lock`, or `include_bytes!` embedded `lib/models/**`
    assets) or `rustcVersion`.
  - Query specification: any edit to `schedules/*.json`.
- **First uncovered boundary**:
  - Inside `Cadical::solve` across the C++ FFI boundary (`cadical 0.1.16` / CaDiCaL `1.9.5` CDCL
    search and model construction; Q179 proves the exact formula `Sat` *receives* and checks returned
    SAT witnesses, not UNSAT DRAT/LRAT proofs inside CaDiCaL).
  - Non-boolean `Def::Lazy`, `Def::Word`, and `Def::Read` refinement loops inside `Blaster::solve_with`
    (`Blaster::cycled` emits a pure `And`/`Xor` circuit).
  - Full Java bytecode symbolic execution (`Engine::in_cycles` / `solve_until` in `lib/src/bmc/mod.rs`)
    above `Blaster::cycled` and `Blaster::solve_with`.

## Validation Matrix Summary ([`results/summary.json`](results/summary.json))

- **4 committed live captures** ([`captures/`](captures/)):
  - [`reviewer-q179-order--offset-0.capture.json`](captures/reviewer-q179-order--offset-0.capture.json)
    (`direct`, 1 frame) and
    [`reviewer-q179-order--offset-i64-max.capture.json`](captures/reviewer-q179-order--offset-i64-max.capture.json)
    (`zero_origin_fallback`, 2 frames): Confirms reviewer `lc-r-4`'s independent 8-query prediction
    (`q179-review-order`: non-bootstrap clause additions `[38, 1753, 0, 0, 0, 0, 38, 1753]`, `#4`
    solver-free UNSAT on `[-1, -719]`, `#6` solver UNSAT on `[801, -801]`, `#1/#2/#3/#5/#7/#8` SAT,
    and distinct dense numbering after `#7` solver renewal on permuted roots `[-368, 801, -677]`).
  - [`worker-comprehensive--offset-0.capture.json`](captures/worker-comprehensive--offset-0.capture.json)
    and [`worker-comprehensive--offset-i64-max.capture.json`](captures/worker-comprehensive--offset-i64-max.capture.json):
    9-step sequence covering constant/aliased duplicate roots (`[1, 801, 670, 801, -368]`), interior
    `x = 42` -> `x = 40` signed assumption flip, solver-free `[-1, -755]`, gate-semantic UNSAT
    (`[365, 366, -368]`, `p = 3` vs `p < 3`), solver renewal, and post-renewal negative witness
    expansion & revisit.
- **1 positive renumbering control**: `pos-valid-consistent-bijective-renumbering` (non-identity
  bijections on solver vars `2..N` in generations 1 & 2; accepted with
  `matchesNativeLifoNumbering == false` and `irrelevantGatesStayedAbsent == true`).
- **30 negative / fault / dependency-reopening controls** (all keeping producer-controlled counts
  and `producerSummary` consistent where formula/mapping behavior is tested): stale assumption
  carryover, flipped assumption sign (witnesses in both directions), missing newly-demanded sign-bit
  gate `797` on expand (concrete positive witness falsely admitted), missing intermediate carry gate
  `796` on expand (concrete counterexample via existential ROBDD), missing `sumFits65` gate `802` on
  step 2 (semantically masked on step 2 by `-677` because all 4 overflowing sums `2^63..2^63+3` have
  `word[3] = 0`, caught immediately via gate-wise inventory refusal), extra persistent restriction
  clause, duplicate redundant Tseitin clause (caught by exact multiset accounting), inconclusive
  `'unknown'` solver answer (refused structurally without claiming formula contradiction), fresh
  solver inheriting prior generation clauses (structural refusal), fresh solver omitting gate `802`
  re-emission in generation 2 step 8 under `+677` (concrete overflowing counterexample
  `unwrappedExactZ = 2^63 + 1`), colliding variable mapping on distinct inputs, solver-free `FALSE`
  misclassified as solver call, post-answer capture phase, inconsistent producer metadata,
  pre-numbering graph diff (`word[3]`), `postSolveObservation.solverGeneration` drift on solver-free
  `#4` and renewed `#7`, recorded `schedule.request` object mismatch, duplicate
  `newlyMappedVariables` entry, missing `signedSolverAssumptions` on an empty-after-filter query,
  swapped query order, wrong generation without renewal, zeroed `cadical` `Cargo.lock` checksum,
  tampered `Cargo.toml` profile, tampered Q140 `results.json` pin, tampered disposable `bits.rs`
  variant digest, changed `bits.rs`, changed embedded `Long$LongCache.class`, missing
  `rustcVersion` (not inferred), and missing `sat.rs` pin (not inferred).

## Reproduction & Custom Scratch Schedule Commands

Run the 100% offline verification and 35-case control suite (zero subprocesses; ~55 ms per capture
ROBDD check, ~10–13 seconds total including isolated 230-file workspace-pin staging):

```sh
python3 -B verification/experiments/deferred-queries/check_deferred.py --check
```

Run a custom query schedule from private scratch (within the 5-minute, 4 GB inline probe cap) and
verify it independently:

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/deferred-queries/capture_deferred.py \
    --schedule verification/experiments/deferred-queries/schedules/reviewer-q179-order.json \
    --request-id cycled-w64-s3-u2-offset-0 \
    --out ~/.cache/in-the-loop/lc-4-q179/custom.capture.json

python3 -B verification/experiments/deferred-queries/verify_deferred.py \
  --schedule verification/experiments/deferred-queries/schedules/reviewer-q179-order.json \
  --capture ~/.cache/in-the-loop/lc-4-q179/custom.capture.json
```

Regenerate all 4 committed captures and `results/summary.json` under the 5-minute, 4 GB probe cap:

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/deferred-queries/check_deferred.py --generate
```
