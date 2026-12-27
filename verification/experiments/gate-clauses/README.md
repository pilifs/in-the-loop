# Q178 · Universal `2^65` Gate-Clause Semantics for Q117's Reconstructed Eager Solver Stream

Reproducible, machine-checked verification extending Q140
([`../cycle-graph/CycleGraphEquiv.lean`](../cycle-graph/CycleGraphEquiv.lean) at landed commit
`bd3242dbc0909adbdff1d3e9b07095a70b960f11`) by one step: proving that the `2,515` reconstructed
eager Boolean clauses retained by digest in Q117
([`../lean-trial-certificate/certificates/shared-math-core.json`](../lean-trial-certificate/certificates/shared-math-core.json)
and [`../lean-trial-certificate/verify_certificate.py`](../lean-trial-certificate/verify_certificate.py)
at landed commit `dac7605d095e8c0533a45c3fe3109e348a4ee3af`, `emittedCnfSha256`
`0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede`, `33,329` UTF-8 bytes) for both
saved `Blaster::cycled` circuits (`offset = 0` direct and `offset = i64::MAX` zero-origin fallback
from Q114 at landed commit `3a400fa58ec8bd3dba675951aa698dbf6d37660c`) admit **exactly** the
intended gate-graph behavior across **every** unrestricted assignment of the 65 part bits
`(c : BitVec 62, p : BitVec 2, r : BitVec 1)` — covering both admitted and rejected tuples — via:

1. A kernel-checked Lean 4.36.0 proof under [`foundational-v1`](../../../lib/lean/foundational-v1.json)
   ([`GateClauseEquiv.lean`](GateClauseEquiv.lean), zero `bv_decide`, `native_decide`, or `sorry`),
   and
2. An independent exhaustive 65-variable topological ROBDD clause evaluator and verified
   802-variable semantic-witness extractor in Python ([`check_gate_clauses.py`](check_gate_clauses.py),
   with dynamic slack choice variables on under-constrained gates and zero external SAT solver).

> **Reviewer note (independent check before reading Section 6):** Per the Q178 handoff and common
> rules, independently select a gate and a distinguishing 65-bit assignment, test excluded-valuation
> and weakened-definition clause mutations in disposable data (for example with
> `python3 verification/experiments/gate-clauses/check_gate_clauses.py --check-disposable-cnf FILE`),
> and verify raw-byte vs semantic behavior before reading the worked controls in Section 6.

## 1. Files in This Package

All Q114 ([`../lean-trial-lean/`](../lean-trial-lean/README.md)), Q117
([`../lean-trial-certificate/`](../lean-trial-certificate/verify_certificate.py)), and Q140
([`../cycle-graph/`](../cycle-graph/README.md)) files are consumed strictly **read-only** and
verified by working-tree SHA-256 and Git blob SHA-1 before any check runs.

- [`GateClauseEquiv.lean`](GateClauseEquiv.lean) — Lean 4.36.0 formalization (`SHA-256`
  `63fc29b0d93ba5b9355f31d4bbf68774b8bd0b7da7a37bb0b3abd6005b146ac0`) scoped strictly to the
  803-slot numbered input layout and AND/XOR gate kinds of the two saved graphs (`.iteGate`
  explicitly rejected):
  - Distinguishes the fixed true-literal unit clause (`trueClause = [+1]`, `1 0\n`), Tseitin gate
    definitions (`gateClauses`, matching `Blaster::and_clauses` and `Blaster::xor_clauses` in
    [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs)), extra assertions (`extraClauses`), and
    the four signed admission condition unit clauses (`admittedStream`).
  - Proves two-way soundness and completeness of the true-literal, AND, and XOR clause templates
    (`gate_clause_templates_sound_and_complete`), formula component decomposition
    (`eager_formula_components_and_admission_split`), and the general inductive theorem
    `eager_clauses_characterize_graph` over any AND/XOR graph passing `validEagerGraphLayout`: for
    every `(c : BitVec 62, p : BitVec 2, r : BitVec 1)` (admitted or rejected), a satisfying
    valuation extending `(c, p, r)` exists (`σ_dag`), and **every** satisfying valuation agrees
    identically with `evalDag` on all four signed condition literals, all 64 output literals
    (`evalWord64Val`), `extraClauses`, and Q117's 64-bit sign/zero-extended `partsBits64`.
  - Applies the general theorem to Request A (`offset = 0`, `offset0_clauses_exist_and_agree_on_all_65bit_inputs`)
    and Request B (`offset = i64::MAX`, `offsetMax_clauses_exist_and_agree_on_all_65bit_inputs`),
    sharing checked mathematics across the identical 2,515-clause formula while verifying concrete
    numbered layout (`saved_requests_layout_identity_and_clause_counts`), distinct branch
    attribution, satisfiability of `stream` vs unsatisfiability of `admittedStream` on rejected
    tuples (`rejected_tuples_satisfy_eager_clauses_but_fail_admission`), and the admitted unique
    `witness62` bijection without assuming the conclusion as a premise
    (`offset0_admitted_clauses_unique_witness`, `offsetMax_admitted_clauses_unique_witness`).
  - Proves semantic-witness controls for excluded intended valuations
    (`control_excluded_intended_valuation`), weakened output and condition gate definitions
    (`control_weakened_definitions_allow_inconsistent_observables`), omitted constraints, extra
    assertions, and narrow-scope `.iteGate` / numbered-layout rejections
    (`control_omitted_constraints_and_extra_assertions`), and reordered equivalent clauses plus a
    commuted restored graph (`control_reordered_and_restored_clauses`).
- [`ExpectedQ117Clauses.lean`](ExpectedQ117Clauses.lean) — Constructor-form (`Int.ofNat` /
  `Int.negSucc`) ordered 2,515-clause bridge table (`SHA-256`
  `fd6a45b8707579e811845b3ad68c07fa4a308409fb2b47d016c313831d519edd`, `116,295` bytes) proving
  inside the Lean 4.36.0 kernel (`saved_streams_match_q117_ordered_clauses`, `propext` only) that
  both `offset0EagerFormula.stream` and `offsetMaxEagerFormula.stream` emit the exact ordered
  integer clause list whose byte-for-byte round-trip DIMACS serialization in `check_gate_clauses.py`
  hashes to `0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede` (eliminating any
  possibility of template clause-order drift between Lean and Python).
- [`gate-clauses.lean-recipe.json`](gate-clauses.lean-recipe.json) — Registered
  `lean-kernel-recipe/v1` (`jvmcontract-cycled-64-gate-clauses/v1`, algorithm
  `jvmcontract-blaster-cycled`) pinning `CycleEncoding.lean`, `ExportedBridge.lean`,
  `CycleGraphEquiv.lean`, `GateClauseEquiv.lean`, and `ExpectedQ117Clauses.lean`, all 14 checked
  propositions, and a `decide`-falsified `xorGate` clause control, discoverable via
  [`jobs/lean.md`](../../../jobs/lean.md).
- [`check_gate_clauses.py`](check_gate_clauses.py) — Supported replay, reconciliation, ROBDD, and
  disposable-CNF verification driver verifying Q114/Q117/Q140/Rust/Lean pins (with dirty-copy
  rejection controls for all three upstream packages), 1-to-1 identity between Q114's
  `ExportedBridge.lean` and Q117's `shared-math-core.json`, exact byte-for-byte DIMACS
  serialization (`2,515` lines, `33,329` UTF-8 bytes, SHA-256
  `0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede`) and round-trip parsing,
  Q117 consumer certificate acceptance and request/branch misattribution rejections, exhaustive
  `2^65` ROBDD clause verification and verified 802-variable semantic-witness controls (separating
  raw file bytes, canonical re-serialization, and universal `2^65` semantics), `lean_kernel.check`
  plus Lean trust controls, and fresh disposable SHA-256 Lean module/recipe checks outside the
  checkout.
- [`results.json`](results.json) — Machine-readable record of verified upstream digests, Q117
  reconciliation facts, ROBDD counts and verified semantic witnesses, Lean toolchain and
  `foundational-v1` pins, `modelId`, `registrationSha256`, per-declaration transitive axioms,
  fresh-identity disposable control outcomes, and measured wall times and peak RSS (`ru_maxrss`).

## 2. One-Command Reproduction

Run from the workspace root under the project's five-minute, 4 GB cgroup probe wrapper around each
inline probe command. As in Q114 and Q140, `check_gate_clauses.py`'s internal `choom`/`timeout`
child guard is defense-in-depth and does not create a 4 GB cgroup; in a restricted container or
sandbox without a user D-Bus session where `systemd-run --user` is unavailable, leave the strict
4 GB cgroup-capped probe check open for a host user shell rather than treating the child `timeout`
wrapper as equivalent.

```sh
# 1. Core verification (~2.5–3.5 min, ~1.70 GiB peak RSS):
#    Verifies Q114/Q117/Q140/Rust/Lean pins (with dirty-copy rejection controls), 1-to-1 Q114 <-> Q117
#    graph identity and 2,515-clause / 0c49d5b9... raw-byte round-trip, exhaustive 2^65 ROBDD clause
#    equivalence + semantic-witness & raw-byte controls, recipe == build_recipe(), lean_kernel.check
#    on all 14 registered Lean declarations, and all Lean trust negative controls.
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --verify

# 2. Disposable fresh-identity semantic controls (~1.2 min, outside the checkout):
#    Tests excluded intended valuation, weakened output definition, and commuted restored graph in
#    Lean 4.36.0 under fresh disposable module and recipe SHA-256 identities (verified via
#    Inspect.lean #registered_theorem and standalone lean_kernel.check).
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --disposable-fresh-identities

# 3. Evaluate any custom disposable DIMACS CNF file (~0.05 s, exits 0 iff 2^65 semantically equivalent):
#    Separately reports rawByteCount / rawSha256 / exactByteIdentityMatchesQ117,
#    canonicalReserializedSha256 / canonicalSerializationMatchesQ117, and semanticEquivalenceHolds,
#    extracting an explicit verified 802-variable witness on any disagreement.
python3 verification/experiments/gate-clauses/check_gate_clauses.py --check-disposable-cnf /path/to/disposable.cnf

# 4. Optional repeat full-kernel (~1.8 min) and warm precompiled .olean inspection (~1.8 s):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --verify --measure-repeats

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/gate-clauses/check_gate_clauses.py --verify --measure-warm

# 5. Discover Q114, Q140, and Q178 recipes through the repository Lean catalog:
python3 jobs/lean.py find --algorithm jvmcontract-blaster-cycled
```

## 3. Pinned Input, Circuit, Formula, and Toolchain Identities

### Consumed Upstream Artifacts (All Read-Only, Unchanged at Workspace Base)

| Stage & Landed Commit | Consumed Path (Read-Only) | Git Blob SHA-1 | SHA-256 |
| --- | --- | --- | --- |
| Q114 (`3a400fa58ec8`) | `verification/experiments/lean-trial-lean/CycleEncoding.lean` | `2a55c670b3c6a8562755c25504ba83ff0cbd23a4` | `9d2bdcf2d556b9082f25a7b2df030d4976864b0779bcbc6b864307b9d0778b50` |
| Q114 (`3a400fa58ec8`) | `verification/experiments/lean-trial-lean/ExportedBridge.lean` | `f089cf78839678b4a06713d432b1ab7087888691` | `f528325ba9eb8d5bd9cf92c6a1296df2c5db2953a08de14cfd4750d3ef83385f` |
| Q114 (`3a400fa58ec8`) | `verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json` | `890e7db2447feb6d81448d9166d263c3fd9eecfd` | `e38909f6b0929f30a33c7cf0e4034e96bac05f87f088c61027a9aedf9a98190e` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/certificates/shared-math-core.json` | `ae7672eeab34d5166ff04829150f479d69f2815b` | `01fdf2dcc05fbec4b329b4069421ca1fa62da8a2b1efa52a5604e842964a357c` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/certificates/offset-zero.cert.json` | `d7ba1e17ab125172ce81daab14b94f5e58089b30` | `6944e5e1c8428cd48577aa183bd1340a17c18836e12d4855a76ee220564ff99b` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/certificates/offset-i64-max.cert.json` | `21920101a61e63978c4891087250dd406b55a875` | `879392e4f57d1b167a229a9236f1b3e2d7265a05051786b4158616496535b32a` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/certificates/offset-i64-max-reused-math.cert.json` | `684a58adad5b3cf5f25b1e70b1bd8c1018e7ce08` | `d026b598391f0e66c2f350ea5dd364d130f397c2c6c122344f0aed4e6145e1a0` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/requests/offset-zero.json` | `c09f7341c001e8afc1d6df9043baa83ee60f95e1` | `eb12fbd577100a6b3025474f14d4dcccffdfc22377fc3ad91b406d72c38b72e0` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/requests/offset-i64-max.json` | `d4479f585bae6894ffc4f98d7fccd294317bd908` | `9714be4f62549a2ca41c1b4063d44d7f242932329375affb9af048925f1d69dc` |
| Q117 (`dac7605d095e`) | `verification/experiments/lean-trial-certificate/verify_certificate.py` | `19d28dbe2427cae48e5f473cbfa45a7b4c2d8bfb` | `89a0669d8632cc1f8ed14f899b8693f52a834a7c4bbc75f75d2ad2b8e091f703` |
| Q140 (`bd3242dbc090`) | `verification/experiments/cycle-graph/CycleGraphEquiv.lean` | `d4d1aa313ed999a44dfef1b51d17230f5f69bb7b` | `88c0ab0ad7df1b6f139fd785eb611ad9e935076065d764805b8198c36bff5c33` |
| Q140 (`bd3242dbc090`) | `verification/experiments/cycle-graph/cycle-graph.lean-recipe.json` | `bcf83fea3d5e426dd5d39b74a7e30a762c45424f` | `eff973b21da76916482f0c60e1b8e42d1a5113f31f633f5822f3e6ef6181b537` |
| Reference Rust/Lean | `lib/src/bmc/bits.rs` | `75ac4c9585d3ceedfafe48d4c6625674b8a2e699` | `ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc` |
| Reference Rust/Lean | `lib/src/bmc/bits/cycles.rs` | `666951a8ed545000db32a2091f1431af496fcd27` | `f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249` |
| Reference Rust/Lean | `lib/lean/Inspect.lean` | `bce9c639a94402123b2fdbf8e734f79e0058f314` | `f9d38d84d65c4ea109d070cd7c309ee04d2c1fb39e38386c6676469c7f156706` |
| Reference Rust/Lean | `lib/lean/foundational-v1.json` | `55f4d22b1b233785f093dd9ba9ec74c95f41c6fb` | `1f90f4d442ccf2e4450f6b10d07eec296995b7139c8765d9bec8ae968738521f` |
| Reference Rust/Lean | `lib/lean/toolchain.json` | `0320971e03e514187dd8b7382da57edd84612911` | `9f7950c8eabae71b3a9ba267e0602af94483fc2bf05599f93d56d13c75378d95` |

### Exact Q114 ↔ Q117 Graph and Reconstructed Eager Formula Identity

- **Concrete numbered solver-variable layout (`savedInputLayout`, `maxVar = 802`, `trueLit = 1`)**:
  - `1` → `.constTrue` (fixed true literal, asserted as unit clause `trueClause = [+1]`, `1 0\n`),
  - `2..63` → `.input 1 .. .input 62` (`c : BitVec 62`, signed cycle count, `cyclesParts64 = [2..63, 63, 63]`),
  - `365, 366` → `.input 63, .input 64` (`p : BitVec 2`, unsigned position, `posParts64 = [365, 366, -1, ..., -1]`),
  - `801` → `.input 65` (`r : BitVec 1`, unsigned unit residual, `unitParts64 = [801, -1, ..., -1]`),
  - Remaining `736` slots in `2..802` → `430` `and` gates (3 clauses each = `1,290` clauses) and
    `306` `xor` gates (positive operands only; 4 clauses each = `1,224` clauses), `0` `ite` gates
    (unsupported `.iteGate` and altered numbered layouts are explicitly rejected in both Lean and Python).
- **Distinguished formula components**:
  1. `trueClause`: `[+1]` (`1` clause, `1 0\n`),
  2. `gateClauses`: `2,514` Tseitin gate-definition clauses (`430 * 3 + 306 * 4`),
  3. `extraClauses`: `[]` (`0` extra assertions in `shared-math-core.json`),
  4. Total reconstructed eager stream (`F.stream`): `2,515` clauses, `33,329` UTF-8 bytes in
     `l1 l2 ... 0\n` format, SHA-256 `0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede`,
  5. Admitted stream (`admittedStream F condLits`): `2,519` clauses (`F.stream` plus unit clauses
     `[-214]`, `[-364]`, `[-368]`, `[+802]`).
- **Role of `1 0\n` (`trueClause`)**: Constant folding in `Blaster` folded `±1` out of all `736`
  internal gates, `wordLits`, and `condLits` of the saved circuit, while Q117's 64-bit
  `partsBits64` representation uses `-1` (`62` times in `position` and `63` times in `units[0]`) for
  zero-extension. Without `trueClause = [+1]`, variable `1` is unconstrained (`σ(.xH) = false`
  satisfies all `2,514` `gateClauses`), corrupting `posParts64` to `-4` and `unitParts64` to `-2` at
  `(0, 0, 0)`.
- **Lean toolchain and checked model identity**:
  - Toolchain: `tool:lean-4.36.0` (`commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`), tree SHA-256
    `32d6e66dd0b21d51786e6108094efabced998c36fbadb49c74e6db218e0987f0`, executable SHA-256
    `db7f559d05795e7af52e42bc966c90240a39dcb9712161c54c97afa546e20c00`.
  - Policy: `foundational-v1` (`{Classical.choice, Quot.sound, propext}`).
  - Recipe `registrationSha256`: `18449e94fbb0bc6503926950dbfa6cb5550ad0e3ba35ddecd24e2b8b2c588110`.
  - Checked `modelId`: `b00b6509bfac3a4b248e68f70d7325dbf2ce2658486d7993814b725089c9d608`.

## 4. Kernel-Checked Propositions and Transitive Axioms

All 14 registered declarations in [`gate-clauses.lean-recipe.json`](gate-clauses.lean-recipe.json)
are verified by [`lib/lean/Inspect.lean`](../../../lib/lean/Inspect.lean) and
[`lib/python/lean_kernel.py`](../../../lib/python/lean_kernel.py).

| Declaration | What It Establishes | Transitive Axioms |
| --- | --- | --- |
| `GateClauseEquiv.gate_clause_templates_sound_and_complete` | Two-way soundness and completeness (`↔`) of `[+1]` (`trueClause`), `Blaster::and_clauses` (3 clauses), and `Blaster::xor_clauses` (4 clauses) over arbitrary `σ : Valuation`. | `propext` |
| `GateClauseEquiv.eager_formula_components_and_admission_split` | Exact decomposition of `evalCnf σ F.stream` into `evalTrueClause && evalGateDefs && evalExtraAssertions` and of `evalCnf σ (admittedStream F condLits)` into `evalEagerFormula && condLits.all (evalLit σ)`. | `propext` |
| `GateClauseEquiv.eager_clauses_characterize_graph` | General inductive characterization over any AND/XOR graph passing `validEagerGraphLayout`: for every 65-bit `(c, p, r)`, `σ_dag` binds `(c, p, r)` and satisfies `trueClause` and `gateClauses`, and **every** `σ` binding `(c, p, r)` and satisfying `trueClause` + `gateClauses` agrees with `evalDag` on all signed conditions, all 64 output literals, `extraClauses`, and 64-bit `partsBits64`. | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.saved_requests_layout_identity_and_clause_counts` | Narrow `validCycleEagerLayout` (`savedInputLayout`, `803` slots, `4` conditions, `extraClauses = []`, AND/XOR only) for Request A and Request B, `offsetMaxEagerFormula = offset0EagerFormula`, `1 + 2,514 + 0 = 2,515` eager clauses (`2,519` admitted), and distinct `.ordinary` vs `.fallbackZeroOrigin false true false` branch bindings (`≠ unguardedMaxCircuit`). | `propext` |
| `GateClauseEquiv.offset0_clauses_exist_and_agree_on_all_65bit_inputs` | Request A (`offset = 0`): for **all** `2^65` tuples `(c, p, r)`, a satisfying extension `σ` of `offset0EagerFormula.stream` exists AND every satisfying extension agrees with `evalDag`, `CircuitConditionsHold`, `CircuitReconstruct64`, and `partsBits64`. | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.offsetMax_clauses_exist_and_agree_on_all_65bit_inputs` | Request B (`offset = i64::MAX`, zero-origin fallback): universal `2^65` existence and exact condition/output/`partsBits64` agreement on `offsetMaxEagerFormula.stream`, sharing checked mathematics across the identical formula. | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.rejected_tuples_satisfy_eager_clauses_but_fail_admission` | On rejected tuples (`p = 3` universally for all `c, r`, and wrapping boundary tuple `(cFirst, 0, 0)` where output wraps to `I64_MAX - 3`), `offset0EagerFormula.stream` **is** satisfiable and uniquely evaluates the wrapped word and failing condition, while `admittedStream` is unsatisfiable (`= false`). | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.offset0_admitted_clauses_unique_witness` | Request A admitted case: for every `x : BitVec 64`, a satisfying valuation of `admittedStream` exists at `witness62 x`, and `(∃ σ, binds c p r ∧ admitted ∧ word = x) ↔ (c, p, r) = witness62 x` (derived without assuming the conclusion as a premise). | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.offsetMax_admitted_clauses_unique_witness` | Request B admitted case: universal `BitVec 64` existence and unique `witness62 x` bijection for `admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits`. | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.control_excluded_intended_valuation` | Mutating one literal of Gate `670` (`[+670, +2, -365]` → `[+670, -2, -365]`, `2,515` clauses) preserves admitted extensions and outputs at all five boundary anchors (`MIN, -1, 0, 1, MAX`) while excluding `σ_dag(1, 1, 0)` and admitting **no** satisfying valuation extending `(1, 1, 0)` (`x = 8`). | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.control_weakened_definitions_allow_inconsistent_observables` | Weakening Gate `670` (`[-670, -2, -365, +801]`, `2,515` clauses) preserves all `2^65` intended valuations while admitting `semanticWitnessBad670` at `(1, 1, 1)` with output `11 ≠ 9`; weakening Gate `368` (`[+368, -366, -365, -801]`, `2,515` clauses) preserves all `2^65` intended valuations while admitting `semanticWitnessBad368` at rejected `(0, 3, 0)`. | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.control_omitted_constraints_and_extra_assertions` | Omitting `1 0` admits `semanticWitnessFalse1` (`σ(.xH) = false`, corrupting `posParts64 = -4` and `unitParts64 = -2`); omitting `-368` admits `(0, 3, 0)`; omitting `-214`, introducing `.iteGate`, or swapping `posVars` `[366, 365]` are rejected by layout validation; extra assertion `[-2]` excludes `(1, 0, 0)` and restoration recovers it. | `Classical.choice`, `Quot.sound`, `propext` |
| `GateClauseEquiv.control_reordered_and_restored_clauses` | `reorderedOffset0Stream ≠ offset0EagerFormula.stream` is universally equivalent across **all** `σ : Valuation`, and `restoredEagerFormula` (from commuted `restoredOffset0Defs` + reversed `restoredOffset0CondLits`) has a distinct clause stream while satisfying `validCycleEagerLayout` and universal `2^65` equivalence. | `Classical.choice`, `Quot.sound`, `propext` |
| `ExpectedQ117Clauses.saved_streams_match_q117_ordered_clauses` | Both `offset0EagerFormula.stream` and `offsetMaxEagerFormula.stream` map 1-to-1 onto the explicit ordered 2,515-clause integer table `expectedQ117ClauseStream` (byte-for-byte round-trip verified in Python against Q117's `33,329`-byte `0c49d5b9...` stream). | `propext` |

## 5. Parsing, Serialization, Raw Bytes vs Canonical Re-Serialization vs Semantics

`check_gate_clauses.py` accounts explicitly for every conversion step and keeps three distinct
relations separate:

1. **Parsing and graph-to-formula conversion**:
   - `ExportedBridge.lean` is parsed by recursive descent with an enforced **byte-for-byte
     round-trip check** back to the exact Lean definitions (`canonicalDagSha256`
     `d545cabe0d6781569787f1f02af181d609e9cc18b0eceeb38e4b09a2fd6fba51`), then matched 1-to-1
     against Q117's `shared-math-core.json` (`maxVar = 802`, `trueLit = 1`, `inputs`, `partsBits64`,
     `gates`, `word`, `conditions`, `extraClauses = []`).
   - `reconstruct_eager_formula_from_dag` mirrors `GateClauseEquiv.reconstructEagerFormula` and Q117
     `clause_lines` (`1` true-literal clause + `2,514` AND/XOR clauses = `2,515` clauses), rejecting
     any out-of-scope gate kind (`ite`) or non-saved numbered input slot.
2. **Raw file/stream byte identity vs canonical DIMACS re-serialization vs universal `2^65`
   semantic equality**:
   - `exactByteIdentityMatchesQ117` compares the **raw UTF-8 bytes** directly (`read_bytes()`, no
     universal-newline or whitespace/comment normalization) against the `33,329`-byte Q117 stream
     and SHA-256 `0c49d5b935d2f509ab630e5693e0ea38ab89e59ae7f8234a94b796b67a872ede`.
   - `canonicalSerializationMatchesQ117` separately reports whether the parsed integer clause list
     re-serializes canonically (`l1 l2 ... 0\n`) to `0c49d5b9...`.
   - `semanticEquivalenceHolds` evaluates the parsed clauses via topological ROBDD parameterization
     (`B[v] = LB_v ∨ (UB_v ∧ choice_v)` under `GlobalSat ∧= (¬LB_v ∨ UB_v)`, allocating slack
     `choice_v` variables on any under-constrained gate and projecting existence over all `2^65`
     65-bit inputs), extracting and concretely verifying a complete 802-variable valuation on any
     disagreement.

## 6. Worked Semantic-Witness, Formatting, Attribution, and Trust Controls

| Control Case | Raw Bytes (`0c49d5b9...`) | Canonical Serialization | `2^65` Semantics & Explicit Semantic Witness |
| --- | --- | --- | --- |
| Saved `2,515`-clause stream (`33,329` bytes) | **`true`** | **`true`** | **`true`** (`0` slack vars, `5,250` BDD nodes, `2^65` extensions exist, `2^64` admitted) |
| Excluded valuation on Gate `670` (`[670, 2, -365]` → `[670, -2, -365]`, all 5 anchors survive) | `false` | `false` | **`false`** — Lean kernel & ROBDD prove `(c=1, p=1, r=0)` (`x=8`) has `0` satisfying extensions (`firstViolatedClause = [670, -2, -365]`) |
| Excluded valuation on deep carry gate `376 = xor(374, 375)` (`[-376, 374, 375]` → `[-376, -374, 375]`) | `false` | `false` | **`false`** — ROBDD extracts `(c=0, p=0, r=0)` (`0` extensions, `firstViolatedClause = [-376, -374, 375]`) |
| Weakened output gate `670` (`[-670, -2, -365, 801]`, all `2^65` intended valuations survive) | `false` | `false` | **`false`** — Lean kernel & ROBDD extract verified 802-var witness at `(c=1, p=1, r=1)`: satisfies all `2,515` clauses + `4` conditions with `witnessWord64 = 11 ≠ 9` |
| Weakened deep carry gate `376` (drop `[-376, 374, 375]`, slack `choice_376` propagates downstream) | `false` | `false` | **`false`** — ROBDD extracts verified 802-var witness at `(c=3, p=0, r=0)` (`v376` & `v679` flip: `witnessWord64 = 2 ≠ 18`) |
| Weakened condition gate `368` (`[368, -366, -365, -801]`, all `2^65` intended valuations survive) | `false` | `false` | **`false`** — Lean kernel & ROBDD extract verified 802-var witness at rejected `(c=0, p=3, r=0)` (`witnessAdmitted = true ≠ false`) |
| Omitted fixed true literal (`1 0`, leaving `2,514` `gateClauses`, slack `choice_1`) | `false` | `false` | **`false`** — Lean kernel & ROBDD extract verified witness at `(0, 0, 0)` with `σ(1) = false`, `posParts64 = -4 ≠ 0`, `unitParts64 = -2 ≠ 0` |
| Omitted terminal `LF` (`33,328` bytes vs `33,329` bytes) | **`false`** | **`true`** | **`true`** (separates raw file bytes from canonical re-serialization and semantics) |
| CRLF + `c` header comment + extra spacing (`38,390` bytes) | **`false`** | **`true`** | **`true`** (separates raw file bytes from canonical re-serialization and semantics) |
| Reordered equivalent clauses (reversed gate clauses + reversed literals, `33,329` bytes) | **`false`** | **`false`** | **`true`** (Lean kernel `∀ σ` equivalence & ROBDD `0` slack vars) |
| Commuted restored graph (`restoredOffset0Defs` + reversed `condLits`, `33,329` bytes) | **`false`** | **`false`** | **`true`** (distinct SHA-256 `d0475f21...`, Lean kernel & ROBDD universal `2^65` equivalence) |
| Exact byte restoration (`[670, -2, -365]` → `[670, 2, -365]`) | **`true`** | **`true`** | **`true`** (restores both `0c49d5b9...` byte identity and `2^65` semantics) |
| Wrong request / branch attribution (`offset-zero.cert` for `i64::MAX`, `offset-i64-max.cert` for `0`, forged direct `branchTrace`) | N/A | N/A | **Rejected** (`request-binding` and `branch-trace`) even when the underlying `2,515` clauses are valid |
| Out-of-scope `.iteGate` (`unsupportedIteDefs`) or altered numbered layout (`swappedPosLayout`) | N/A | N/A | **Rejected** in both Lean (`validEagerGraphLayout` / `validCycleEagerLayout = false`) and Python (`ValueError`) |
| Fresh disposable SHA-256 Lean module + standalone recipe (`FreshClauseControls`, `f1c491c2...`) | N/A | N/A | **Verified** outside checkout via `Inspect.lean` (`#registered_theorem`) and standalone `lean_kernel.check` |
| Registered false control, malformed import, `sorry`, `native_decide`, stale Q140 digest, missing/uninstantiated theorem (`False → ...`), omitted recipe decl, dirty Q114/Q117/Q140 copies, mismatched `--update-results` `modelId` | N/A | N/A | All **detected and rejected** |

### Measured Costs (Recorded in [`results.json`](results.json) Under Multi-Pair Host Load)

| Operation | Wall Time | Peak RSS (`ru_maxrss`) |
| --- | --- | --- |
| Python 65-variable topological ROBDD `2^65` check (`5,250` nodes, per clause stream) | `0.006–0.008 s` | `< 50,000 KiB` (~49 MiB) |
| Initial full `lean_kernel.check` (`14` declarations + control, cold temp dir) | `152.52 s` | `1,779,036 KiB` (~1.70 GiB) |
| Clean repeat full `lean_kernel.check` (fresh temp dir, identical `modelId` verified) | `151.36 s` | `1,790,352 KiB` (~1.71 GiB) |
| Warm precompiled `.olean` declaration & axiom inspection (`QueryClauses.lean`) | `2.93 s` | `1,619,552 KiB` (~1.54 GiB) |
| Full disposable fresh-identity Lean module + standalone recipe control suite | `74.26 s` | `~1,620,000 KiB` (~1.54 GiB) |

## 7. Coverage Boundary and First Unchecked Implication

This check **scopes its result strictly to the reconstructed eager Boolean formula** connecting
Q140's proved 803-slot AND/XOR gate graphs to Q117's `2,515`-clause stream (`0c49d5b9...`):

- **Proved here**: Relative to Q114/Q140's `packInputBits`, `evalDag`, `readLit`, and `evalWord64`
  semantics and `GateClauseEquiv`'s propositional `evalCnf` semantics on the numbered
  `savedInputLayout`, the reconstructed `2,515`-clause eager formula (`1` fixed true-literal unit
  clause + `2,514` AND/XOR gate definitions + `0` extra assertions, matching Q117's `2,515` count
  and `0c49d5b9...` raw byte stream via verified Python round-trip reconstruction) admits a
  satisfying valuation for every 65-bit assignment `(c, p, r)`, forces every satisfying valuation to
  agree with `evalDag` on all four signed conditions, all 64 output literals, and 64-bit
  `partsBits64`, and under admission (`admittedStream`, `2,519` clauses) admits `(c, p, r)` with
  output `x` if and only if `(c, p, r) = witness62 x` for both saved requests.
- **First unchecked implication / separate links**:
  1. **Native deferred query execution (`Blaster::defer`)**: Production `Engine` queries emit gate
     clauses lazily on demand via `Blaster::defer` (`lib/src/bmc/bits.rs`), renumbering solver
     variables in cone-of-influence traversal order rather than emitting the eager `1..802` stream
     all at once. Equivalence between lazy deferred query emission/renumbering and this eager
     formula is the first unchecked implication downstream of this proof.
  2. **Live production capture and extraction**: Does not prove inside Lean that live `Engine` /
     `jvmcontract` execution or Q114/Q117's Rust producer harnesses faithfully mirror compiled Rust
     execution for arbitrary Java callers.
  3. **SAT solver soundness and external digest hashing**: Does not certify CaDiCaL (`Solver`)
     resolution/SAT/UNSAT soundness, and SHA-256 / JSON / UTF-8 DIMACS byte serialization connecting
     `offset0EagerFormula.stream` in Lean to `0c49d5b9...` on disk is verified by
     `check_gate_clauses.py` outside the Lean kernel.
