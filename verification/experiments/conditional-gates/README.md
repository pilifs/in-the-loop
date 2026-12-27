# Q202 · Reusable Conditional Gate-Clause Semantics for Arbitrary Boolean Input Layouts

Reproducible, machine-checked verification generalizing Q178
([`../gate-clauses/GateClauseEquiv.lean`](../gate-clauses/GateClauseEquiv.lean) at landed commit
`fd3593f38147c9eb4de6058ac2499fa7d4c5819d`) from Q114/Q117's fixed 62/2/1 `Blaster::cycled`
AND/XOR layout into a reusable Lean 4.36.0 theorem package under
[`foundational-v1`](../../../lib/lean/foundational-v1.json) (zero `bv_decide`, `native_decide`, or
`sorry`) for finite topologically well-formed Boolean conditional gate graphs (`ConditionalGraph`)
with:

- Arbitrary input bit-width `n` and output bit-width `w`,
- An explicit ordered input variable map `inputVars : List PosIdx` supporting **arbitrary
  noncontiguous positive variable IDs** directly (without dummy slot padding),
- Fixed true literal `+1` (`.pos .xH`, asserted by unit clause `1 0`), with `-1` denoting `FALSE`,
- Signed `DagLit` inputs to **AND, XOR, and ITE** lowering to the exact Tseitin templates of
  `Blaster::{and_clauses, xor_clauses, ite_clauses}` in
  [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs), and
- Caller-selected signed `outputs` and `guards` vectors plus arbitrary additional signed
  `assumptions`.

The **same** general theorems (`conditional_graph_clauses_characterize` and
`assumed_clauses_characterize_remaining_inputs`) are applied to **two genuinely different non-cycle
conditional graphs** emitted by the actual Rust `Blaster` Boolean route (`words == false`,
`deferred.is_none()`) at workspace base `eb72fc253703d5b186808db1ec855a6724e834a2`, and cross-checked
by an independent pure-Python general-width ROBDD + slack-variable semantic-witness engine
([`check_conditional_gates.py`](check_conditional_gates.py), zero external SAT solver).

> **Reviewer note (independent new input layout before reading Section 6):** Per the Q202 handoff
> and common rules, independently choose a new Boolean input layout (arbitrary widths, noncontiguous
> variable IDs, signed `and`/`xor`/`ite` gates, outputs, guards, and optional signed assumptions or
> mutated clauses) in a disposable JSON file outside the checkout and run:
>
> ```sh
> python3 verification/experiments/conditional-gates/check_conditional_gates.py \
>   --check-layout-json /path/to/layout.json --lean-check
> ```
>
> See Section 3 for the compact JSON schema. `--lean-check` instantiates `ConditionalGates` on your
> layout in a fresh standalone `lean_kernel.check` recipe in scratch outside the checkout and
> returns the exact checked declaration, transitive `foundational-v1` axioms, control status, and
> wall time alongside the ROBDD semantic-witness verdict.

## 1. Files in This Package

All upstream files from Q114 ([`../lean-trial-lean/README.md`](../lean-trial-lean/README.md)), Q140
([`../cycle-graph/README.md`](../cycle-graph/README.md)), and Q178
([`../gate-clauses/README.md`](../gate-clauses/README.md)), as well as `lib/`, remain completely
unchanged and are verified by working-tree SHA-256 and Git blob SHA-1 before any check runs.

- [`ConditionalGates.lean`](ConditionalGates.lean) — Reusable Lean 4.36.0 conditional gate-graph
  formalization (`ConditionalGraph`, `CondGateOp`, `condGateClauses`, `definingStream`,
  `assumedStream`, `validConditionalGraph`, `evalGraphStrict`, `evalOutputsStrict`,
  `evalGuardsStrict`, `evalAssumptionsStrict`, `hasLiveObservableIte`) proving six general theorems:
  1. `cond_gate_templates_sound_and_complete`: two-way `↔` characterization of `1 0` and signed
     `andGate`, `xorGate`, and `iteGate` clause templates.
  2. `conditional_graph_clauses_characterize`: for every `G` with `validConditionalGraph n w G = true`
     and every `inputs : BitVec n`, strict evaluation succeeds (`some`), extends to a satisfying
     valuation `σ` of `definingStream G`, and **every** satisfying extension evaluates all selected
     `outputs` (bit list and `BitVec w`) and `guards` identically to `G`.
  3. `assumed_clauses_characterize_remaining_inputs`: under additional signed `assumptions`,
     characterizes **exactly** (`↔`) which `inputs : BitVec n` remain satisfiable under
     `assumedStream G assumptions`, and proves output/guard agreement on every remaining input.
  4. `ite_and_gate_folding_preserves_semantics`: constant selectors (`ite(TRUE, a, b) = a`,
     `ite(FALSE, a, b) = b`), equal branches (`ite(c, a, a) = a`), negated selector arm swap
     (`ite(-c, a, b) = ite(c, b, a)`), Boolean identity/negation (`ite(c, TRUE, FALSE) = c`,
     `ite(c, FALSE, TRUE) = -c`), AND/XOR constant/idempotent folds, and repeated-gate variable
     sharing preserve semantics without extra clauses.
  5. `reorder_and_renaming_preserve_semantics`: clause/literal reordering preserves CNF evaluation,
     and **any** injective variable renaming `ρ : PosIdx → PosIdx` fixing `.xH` (`ρ .xH = .xH`)
     preserves `validConditionalGraph`, strict outputs/guards/assumptions, and pullback CNF
     satisfaction across arbitrary noncontiguous variable layouts.
  6. `malformed_conditional_graphs_rejected_without_default_repair`: conflicting/aliased input maps,
     `.xH` overrides, gate/input conflicts, forward references, incomplete requested output widths,
     and undefined noncontiguous gap references return `validConditionalGraph = false` and strict
     `Option` evaluation `none` before trusting any default `false`.
- [`ConditionalApplications.lean`](ConditionalApplications.lean) — Concrete instantiations of
  `ConditionalGates` on both real `Blaster` captures (`condUpdate32_clauses_characterize_all_2pow66_inputs`
  and `negGuardSelect16_clauses_characterize_all_2pow50_inputs`) against independently derived
  `BitVec` specifications (`specCondUpdate32` and `specNegGuardSelect16`), plus real-instance
  semantic-witness control theorems (`control_swapped_arm_and_wrong_polarity`,
  `control_weakened_ite_and_stronger_clause`, `control_harmless_reorder_and_sparse_renaming`).
- [`ExpectedConditionalDimacs.lean`](ExpectedConditionalDimacs.lean) — Explicit `Int.ofNat` /
  `Int.negSucc` ordered DIMACS tables (`666` + `292` clauses) proving in-kernel
  (`captured_streams_match_emitted_dimacs`) that `definingStream` of both captured graphs matches
  the raw `.dimacs` byte streams emitted by `Blaster::recorded`.
- [`extract_q178_reusable.py`](extract_q178_reusable.py) — Deterministic `lean-kernel-recipe/v1`
  `"generator"` extracting the general reusable cores of Q140 (`CycleGraphEquiv`: `PosIdx`/`PosTrie`/
  `IdxTrie` and strict graph helpers) and Q178 (`GateClauseEquiv`: `Valuation`, `Clause`, `evalCnf`,
  `gate_clause_templates_sound_and_complete`, and `eager_clauses_characterize_graph`) directly from
  their SHA-256-pinned upstream `.lean` files without recompiling Q114/Q140/Q178's concrete
  802-variable `Blaster::cycled` tables on every new graph check.
- [`conditional-gates.lean-recipe.json`](conditional-gates.lean-recipe.json) — Registered
  `lean-kernel-recipe/v1` (`jvmcontract-conditional-gates/v1`, algorithm
  `jvmcontract-blaster-conditional-gates`) pinning all 6 modules, 12 checked declarations, and a
  `decide`-falsified 4-clause `iteGate` control proposition, discoverable via
  [`jobs/lean.md`](../../../jobs/lean.md).
- [`capture_conditional_gates.py`](capture_conditional_gates.py) and [`captures/`](captures/) —
  Disposable per-invocation Rust capture producer and read-only `--replay-check` harness (staging
  all `275` tracked `lib/` files outside `/tmp` and outside the checkout, verifying every file
  against `git ls-tree` before applying the read-only exporter probe, asserting exact parity
  between `Blaster::new()` and `Blaster::recorded(Some(transcript))`, and saving raw `.dimacs`
  bytes alongside provenance JSON).
- [`check_conditional_gates.py`](check_conditional_gates.py) — Repeatable maintainer and reviewer
  check driver (upstream & `lib/` tree pin checks, raw `.dimacs` byte round-trip checks, exhaustive
  `2^66` and `2^50` ROBDD + slack-variable semantic-witness engine, `lean_kernel.check` + trust
  controls, `--disposable-fresh-identities`, and `--check-layout-json FILE [--lean-check]`).
- [`results.json`](results.json) — Machine-readable record of verified source/capture digests,
  ROBDD node counts and verified semantic witnesses, Lean toolchain and `foundational-v1` pins,
  `modelId`, `registrationSha256`, per-declaration transitive axioms, fresh-identity probe outcome,
  and measured fresh, repeat, and warm inspection costs.

## 2. Repeatable Maintainer Check, Reopening Inputs, and Explained Failure Example

Run from the workspace root under the project's five-minute, 4 GB probe wrapper (one probe at a
time). In a restricted sandbox without a user D-Bus session where `systemd-run --user` is
unavailable, `check_conditional_gates.py` still enforces `choom -n 500 -- timeout 300` on child
processes; leave strict 4 GB cgroup enforcement open for a host user shell.

```sh
# 1. Core maintainer check (pins, raw .dimacs byte round-trip, 2^66 & 2^50 ROBDD + semantic-witness
#    controls, full cold Lean 4.36.0 kernel check across all 12 declarations, and trust controls):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/conditional-gates/check_conditional_gates.py --verify

# 2. Read-only Rust Blaster replay check (stages lib/ in scratch outside the checkout and compares
#    exported circuits + raw .dimacs bytes byte-for-byte without touching landed captures):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/conditional-gates/capture_conditional_gates.py --replay-check

# 3. Disposable fresh-SHA-256 noncontiguous layout Lean + ROBDD probe outside the checkout:
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/conditional-gates/check_conditional_gates.py \
    --disposable-fresh-identities

# 4. Discover the recipe through the repository Lean catalog:
python3 jobs/lean.py find --algorithm jvmcontract-blaster-conditional-gates
```

### Inputs that reopen this check

`check_conditional_gates.py --verify` fails immediately (and explains which pin changed) whenever
any of the following inputs changes:

1. **Boolean lowering or transcript emission in `jvmcontract`**:
   [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs) (especially `ite`, `ite_gate`, `ite_bits`,
   `ite_clauses`, `and_clauses`, `xor_clauses`, `add_carry`),
   [`lib/src/bmc/sums.rs`](../../../lib/src/bmc/sums.rs),
   [`lib/src/bmc/sat.rs`](../../../lib/src/bmc/sat.rs),
   [`lib/src/bmc/transcript.rs`](../../../lib/src/bmc/transcript.rs), or the 275-file `lib/` tree
   manifest (`d63ee75ca5da6549b3ee617ce1ac923808d66957263404f3c91961987e310e9e`). After an intentional
   `Blaster` edit, re-export into scratch first with
   `python3 verification/experiments/conditional-gates/capture_conditional_gates.py --output-dir ~/.cache/in-the-loop/conditional-gates-q202/reopen`
   before updating captures and Lean tables.
2. **Upstream Lean foundation or recipes**: Q114 (`CycleEncoding.lean`, `ExportedBridge.lean`),
   Q140 (`CycleGraphEquiv.lean`), Q178 (`GateClauseEquiv.lean`, `ExpectedQ117Clauses.lean`), or
   [`lib/lean/foundational-v1.json`](../../../lib/lean/foundational-v1.json) /
   [`lib/lean/Inspect.lean`](../../../lib/lean/Inspect.lean) /
   [`lib/lean/toolchain.json`](../../../lib/lean/toolchain.json).

### Example of a failure it explains

Suppose an edit to `Blaster::ite_clauses(o, c, a, b)` or `Blaster::ite(c, x, y)` in
`lib/src/bmc/bits.rs`:

- **Swaps the `then` and `else` arms** on negative selectors (`if c < 0 { self.ite(-c, x, y) }`
  instead of `self.ite(-c, y, x)`), or **flips selector polarity**: even if variable and clause
  counts remain identical (`132` vars, `292` clauses), `check_conditional_gates.py` compiles the
  emitted clauses into its ROBDD engine and extracts a concrete semantic counterexample witness
  `(a = 0, b = 0, mask = 0, sel = 0, inhibit = 0)` + full solver valuation `σ` satisfying all `292`
  clauses where the emitted clauses produce visible output `1` (or `0xFFFF`) instead of `0`.
- **Weakens an `ITE` clause** (e.g., omitting or tautologizing `[+20, -85, +117]` so all `2^50`
  intended input valuations *still* satisfy the formula): the ROBDD compiler introduces a slack
  choice variable `slack_117` on the under-constrained gate and extracts the concrete input
  `(a = 1, b = 1, mask = 1, sel = 0, inhibit = 0)` together with the satisfying valuation `σ`
  setting `v_117 = false` (`output = 0 ≠ 1`), explaining *which* output bit floated and *why* pure
  existential testing on intended models would miss it.

## 3. Input-Aliasing Policy, Scope Boundaries, and Custom Layout Recipe (`--check-layout-json`)

### Input-aliasing and malformed-graph refusal policy

- **Refused in `inputVars`**: `G.inputVars` binds the `n` independent coordinate bits of
  `BitVec n`. Duplicate variable IDs in `inputVars` (`[v, v]`), mapping an input bit to the fixed
  true literal `.xH` (`1`), or redefining `.xH`, an input variable, or an earlier gate variable in
  `G.gates` are **explicitly refused** (`validConditionalGraph = false`, `evalGraphStrict = none`).
- **Modeled in signed literal operands, outputs, guards, and assumptions**: Arbitrary signed reuse
  and negation of any defined input or gate variable across gate operands (e.g. `ite(c, a, a)`,
  `and(a, -b)`), shared subexpressions (`shared = (a ^ b) & mask` feeding both branches), `outputs`,
  `guards`, and additional `assumptions` is **fully modeled and proved**.
- **Rejected before trusting defaults**: Forward references, self-references, references into
  unallocated noncontiguous variable gaps, and incomplete requested outputs (`outputs.length ≠ w` or
  dangling output/guard literals) return `none` in `IdxTrie Bool`-backed `evalGraphStrict` /
  `evalOutputsStrict` without any default-`false` repair.
- **Explicitly outside the theorem**: Word-solver mode (`Blaster::words` / `takes_terms() == true`),
  deferred gate scheduling (`Blaster::deferred.is_some()`, covered separately under fixed layout by
  Q179), and correctness of `rustc`/LLVM compilation of `jvmcontract`.

### Custom layout JSON format (`--check-layout-json FILE [--lean-check]`)

```json
{
  "inputWidth": 5,
  "outputWidth": 2,
  "inputVars": [13, 5, 29, 3, 19],
  "gates": [
    [41, "and", 3, -19],
    [7, "xor", 13, -29],
    [53, "ite", -41, 7, 5],
    [11, "ite", 41, -5, 29]
  ],
  "outputs": [53, 11],
  "guards": [-41, 13],
  "assumptions": [-41, 13]
}
```

Add an optional `"clauses": [[1], ...]` array to test any custom or mutated CNF against the graph
and receive a verified semantic witness on disagreement.

## 4. Two Real Non-Cycle `Blaster` Applications and Folding Evidence

| Property | Application 1: `cond-update-32` | Application 2: `neg-guard-select-16` |
| --- | --- | --- |
| Capture files | [`captures/cond-update-32.json`](captures/cond-update-32.json), [`captures/cond-update-32.dimacs`](captures/cond-update-32.dimacs) | [`captures/neg-guard-select-16.json`](captures/neg-guard-select-16.json), [`captures/neg-guard-select-16.dimacs`](captures/neg-guard-select-16.dimacs) |
| Independently derived spec | `if (en == 1 && freeze == 0) then x + delta else x` (`BitVec 32`) | `let shared := (a ^^^ b) &&& mask; if !(sel == 1 && inhibit == 0) then a ^^^ shared else shared \|\|\| ~~~mask` (`BitVec 16`) |
| Input domain & layout | `66` bits (`2^66`), noncontiguous `[3..34, 37..68, 2, 35]` (split by gate `36`) | `50` bits (`2^50`), 3 noncontiguous ranges `[2..17, 21..36, 53..68, 18, 19]` (split by gates `20`, `37..52`) |
| Gate counts (`maxVar`) | `95` `and`, `63` `xor`, `32` `ite` (`190` gates, `maxVar = 257`) | `33` `and`, `32` `xor`, `16` `ite` (`81` gates, `maxVar = 132`) |
| Selected signed guards | `[+2, -35, +34]` (`en = 1 ∧ freeze = 0 ∧ x <s 0`) | `[-20, -36]` (`!(sel = 1 && inhibit = 0) ∧ !(b <s 0)`) |
| Live observable `ITE` | `32` `ITE`s on outputs `226..257`; toggling `en` (`0 → 1`) at `(10, 25, en, 0)` flips output `10 → 35` | `16` negated-guard `ITE`s on outputs `117..132`; toggling `sel` (`0 → 1`) at `(0, 0, 0, sel, 0)` flips output `0x0000 → 0xFFFF` |
| Folding & sharing telemetry | `ite_bits(TRUE/FALSE, ...)`, `ite_bits(active, x, x)`, `ite(active, T/F, F/T)`, repeated `add` & `ite_bits`: **`0` extra vars, `0` extra clauses** | Shared `(a ^ b) & mask` fanout, `ite_bits(neg_guard, s, s)`, `ite_bits(FALSE, ...)`, repeated `ite_bits`: **`0` extra vars, `0` extra clauses** |
| Raw emitted `.dimacs` | `666` clauses, `8,647` bytes, SHA-256 `6ce4db201a52ee6aac3641518db57d157271f91dd1cf418b07a13e220948afa9` | `292` clauses, `3,513` bytes, SHA-256 `05d30252226344e4239bbed757e219bdd376318a4fee4b64d9e992711568715f` |

## 5. Registered Kernel-Checked Declarations, Transitive Axioms, and Measured Costs

All `12` declarations in [`conditional-gates.lean-recipe.json`](conditional-gates.lean-recipe.json)
(`recipeSha256 = 9a80b1bf2abe238fd51b44839ac345f733486ad24ec0d745f871adadc7ba7398`,
`registrationSha256 = 225feac30075f65ce8dffe97e87455a133883c07e0464949a44df1fe7bb267d3`,
`modelId = 1daf04a2d8e38ea9e19f0004d1d4f1ed15ccfc1e4b07adc97d68cab77388b424`) check on pinned
`tool:lean-4.36.0` under [`foundational-v1`](../../../lib/lean/foundational-v1.json) with zero
`sorryAx`, `Lean.ofReduceBool`, or `Lean.trustCompiler`:

- `ExpectedConditionalDimacs.captured_streams_match_emitted_dimacs`: `{}` (zero axioms).
- `ConditionalGates.cond_gate_templates_sound_and_complete` and
  `ConditionalGates.ite_and_gate_folding_preserves_semantics`: `{propext}`.
- `ConditionalGates.{conditional_graph_clauses_characterize, assumed_clauses_characterize_remaining_inputs, reorder_and_renaming_preserve_semantics, malformed_conditional_graphs_rejected_without_default_repair}`
  and `ConditionalApplications.{condUpdate32_clauses_characterize_all_2pow66_inputs, negGuardSelect16_clauses_characterize_all_2pow50_inputs, control_swapped_arm_and_wrong_polarity, control_weakened_ite_and_stronger_clause, control_harmless_reorder_and_sparse_renaming}`:
  `{Classical.choice, Quot.sound, propext}` (all `foundational`).
- Registered negative control (`evalCnf (fun v => v == .xH) (condGateClauses 4 (.iteGate +1 +1 -1)) = true`):
  rejected by `decide` for the intended reason (`false proposition rejected`).

### Measured fresh vs. repeat vs. warm costs ([`results.json`](results.json))

| Check | Wall time | Peak RSS |
| --- | --- | --- |
| Pure-Python `2^66` + `2^50` ROBDD + slack semantic-witness suite | `0.17–0.23 s` | `< 120 MiB` |
| Read-only Rust `Blaster` capture replay (`--replay-check`, cached exporter) | `~0.45 s` | `< 100 MiB` |
| Standalone fresh-SHA-256 custom layout (`--disposable-fresh-identities`) | `23.83 s` | `< 1.1 GiB` |
| Fresh cold `lean_kernel.check` across all 6 modules + 12 declarations | `56.73 s` | `1,606,152 KiB` (`~1.53 GiB`) |
| Repeat cold `lean_kernel.check` across all 6 modules + 12 declarations | `62.95 s` | `1,612,540 KiB` (`~1.54 GiB`) |
| Precompiled `.olean` build + warm `#registered_theorem` inspection | `51.95 s` build + **`10.30 s` warm** | `1,607,184 KiB` (`~1.53 GiB`) |

## 6. Real-Instance Semantic-Witness Controls

1. **Swapped `ITE` arm (`cond-update-32`, gate `226`)**: Swapping `then`/`else` arms (`ite(36, 3, 69)`)
   keeps `validConditionalGraph 66 32 = true` and `666` clauses, but disagrees at semantic witness
   `(x = 0, delta = 1, en = 1, freeze = 0)` (`clauseOutputWord = 0 ≠ 1 = graphOutputWord`).
2. **Wrong selector polarity (`neg-guard-select-16`, gate `117`)**: Flipping `-20` to `+20`
   (`ite(+20, 85, -101)`) keeps `validConditionalGraph 50 16 = true` and `292` clauses, but
   disagrees at `(a = 0, b = 0, mask = 0, sel = 0, inhibit = 0)` (`clauseOutputWord = 1 ≠ 0`).
3. **Weakened `ITE` definition (`neg-guard-select-16`, gate `117`)**: Replacing `[+20, -85, +117]`
   with `[+20, -20, +117]` preserves `292` clauses and all `2^50` intended input valuations, while
   admitting a verified satisfying extension `σ` (with `v_117 = false`) at
   `(a = 1, b = 1, mask = 1, sel = 0, inhibit = 0)` producing visible output `0 ≠ 1`.
4. **Stronger `ITE` clause (`cond-update-32`, gate `226`)**: Strengthening `[-36, -69, +226]` to
   `[-36, +226]` preserves `666` clauses and retained witnesses such as `(1, 0, 1, 0)`, while
   excluding intended input `(x = 0, delta = 0, en = 1, freeze = 0)` across **all** solver valuations.
5. **Harmless clause/literal reorder & sparse noncontiguous renaming**: Reversing all `666` clauses
   and their literals preserves `evalCnf` for every `σ`, and `sparseGapRename` (`1 ↦ 1`,
   `2p ↦ 4p + 2`, `2p + 1 ↦ 4p + 1`, inverting `2 ↦ 6, 3 ↦ 5` and leaving `4k, 4k + 3` unallocated)
   preserves `validConditionalGraph 50 16 = true` and universal `2^50` output behavior.
