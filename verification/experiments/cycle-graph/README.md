# Q140 · Universal `2^65` Gate-Graph Equivalence for Q114's Saved `Blaster::cycled` DAGs

Reproducible, machine-checked verification connecting the two 803-entry Boolean gate graphs already
saved in Q114 ([`../lean-trial-lean/ExportedBridge.lean`](../lean-trial-lean/ExportedBridge.lean) at
landed commit `3a400fa58ec8bd3dba675951aa698dbf6d37660c`) to Q114's bit-vector specification
(`CircuitConditionsHold`, `CircuitReconstruct64`, and `witness62` in
[`../lean-trial-lean/CycleEncoding.lean`](../lean-trial-lean/CycleEncoding.lean)) across **every**
unrestricted assignment of the 65 part bits `(c : BitVec 62, p : BitVec 2, r : BitVec 1)` —
covering both admitted and rejected tuples — via:

1. A kernel-checked Lean 4.36.0 proof under [`foundational-v1`](../../../lib/lean/foundational-v1.json)
   ([`CycleGraphEquiv.lean`](CycleGraphEquiv.lean), zero `bv_decide`, `native_decide`, or `sorry`),
   and
2. An independent exhaustive 65-variable MSB-first reduced ordered binary decision diagram (ROBDD)
   equivalence and counterexample engine in Python ([`check_cycle_graph.py`](check_cycle_graph.py)).

> **Reviewer note (independent check before reading Section 6):** Per the Q140 handoff and common
> rules, derive your own interior distinguishing tuple `(c, p, r)` and verify the claimed coverage
> boundary independently before reading the worked `42 ↔ 43` (`(7, 0, 0) ↔ (7, 0, 1)`) controls in
> Section 6.

## 1. Files in This Package

All Q114 files under [`../lean-trial-lean/`](../lean-trial-lean/README.md) are consumed strictly
**read-only** and verified by working-tree SHA-256 and Git blob SHA-1 before any check runs.

- [`CycleGraphEquiv.lean`](CycleGraphEquiv.lean) — Lean 4.36.0 formalization (`SHA-256`
  `88c0ab0ad7df1b6f139fd785eb611ad9e935076065d764805b8198c36bff5c33`) proving:
  - Strict `Option`-backed trie evaluation (`IdxTrie` / `evalDagStrict`), generic DAG shape
    well-formedness (`wellFormedDag 65`), 4-condition cycle-interface arity checking
    (`wellFormedCycleInterface`), and exact correspondence with Q114's total `PosTrie` evaluator
    (`strict_eval_agrees_with_q114_eval`) so default `false` values never repair missing inputs,
    `.unused` holes, forward/self references, truncated output or condition lists, or dangling
    literals.
  - A total 23-atom symbolic gate semantics and `BitVec.carry` recognizer (`verifyCycleGraph`)
    with a kernel-proved universal soundness theorem (`verifyCycleGraph_sound`) over arbitrary
    `(c : BitVec 62) (p : BitVec 2) (r : BitVec 1)` bound to `packInputBits`.
  - Universal `2^65` two-way condition equivalence and 64-bit output-word agreement for Request A
    (`offset = 0`, `offset0_graph_iff_conditions_and_reconstruct`) and Request B
    (`offset = i64::MAX` zero-origin fallback, `offsetMax_graph_iff_conditions_and_reconstruct`),
    universal `p = 3` and wrapping edge-sum rejection (`rejected_tuples_p3_and_edge_sums`), and
    end-to-end unique `witness62` bijections over all `x : BitVec 64`
    (`offset0_dag_accepts_every_signed64_uniquely`,
    `offsetMax_dag_accepts_every_signed64_uniquely`).
  - Kernel-checked distinguishing controls (`control_swap_42_43_exposes_interior_permutation`,
    `control_wrong_admission_and_restored_graph`, and
    `malformed_graphs_rejected_without_default_repair`).
- [`cycle-graph.lean-recipe.json`](cycle-graph.lean-recipe.json) — Registered
  `lean-kernel-recipe/v1` (`jvmcontract-cycled-64-graph-equiv/v1`, algorithm
  `jvmcontract-blaster-cycled`) pinning `CycleEncoding.lean`, `ExportedBridge.lean`, and
  `CycleGraphEquiv.lean`, all 13 checked propositions, and a `decide`-falsified negative control,
  discoverable via [`jobs/lean.md`](../../../jobs/lean.md).
- [`check_cycle_graph.py`](check_cycle_graph.py) — Supported replay and verification driver
  (`verification/experiments/cycle-graph/check_cycle_graph.py`) verifying Q114 working-tree and Git
  pins, verifying byte-for-byte round-trip parsing of `ExportedBridge.lean`, running the
  independent 65-variable MSB-first ROBDD equivalence and counterexample engine across all `2^65`
  part-bit assignments, running `lean_kernel.check` on `cycle-graph.lean-recipe.json`, exercising
  ten malformed-graph controls and nine trust/pin negative controls, and testing changed and
  restored semantics under fresh disposable module and recipe SHA-256 identities outside the
  checkout.
- [`results.json`](results.json) — Machine-readable record of verified Q114 input digests,
  canonical gate-graph SHA-256s, ROBDD equivalence counts and mutation counterexamples, Lean
  toolchain and `foundational-v1` policy pins, `modelId`, `registrationSha256`, per-declaration
  axiom lists, disposable fresh-identity control outcomes, and measured wall times and peak RSS
  (`ru_maxrss`).

## 2. One-Command Reproduction

Run from the workspace root under the project's five-minute, 4 GB cgroup probe wrapper around each
inline probe command. As in Q114, `check_cycle_graph.py`'s internal `choom`/`timeout` child guard is
defense-in-depth and does not create a 4 GB cgroup; in a restricted container or sandbox without a
user D-Bus session where `systemd-run --user` is unavailable, leave the strict 4 GB cgroup-capped
probe check open for a host user shell rather than treating the child `timeout` wrapper as
equivalent.

```sh
# 1. Core verification (~2.5–3.5 min, ~1.70 GiB peak RSS):
#    Verifies Q114 working-tree + Git pins (with dirty-copy rejection control), byte-for-byte
#    ExportedBridge.lean round-trip parse, exhaustive 65-variable ROBDD 2^65 equivalence on both
#    saved graphs + 5 semantic mutations + 10 malformed-graph strict rejections, recipe == build_recipe(),
#    lean_kernel.check on all 13 registered Lean declarations, and all Lean trust negative controls.
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify

# 2. Disposable fresh-identity semantic controls (~3.5 min, outside the checkout):
#    Tests interior 42 <-> 43 swap, 4-condition 42-rejection wrong admission, p = 3 wrong admission,
#    3-of-4 redundant condition omission, and valid commuted/reordered restored graph under fresh
#    disposable module and recipe SHA-256 identities (separately from rejecting stale digests).
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --disposable-fresh-identities

# 3. Optional repeat full-kernel and warm precompiled .olean inspection benchmarks (~2.2 min each):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify --measure-repeats

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify --measure-warm

# 4. Discover both Q114 and Q140 recipes through the repository Lean catalog:
python3 jobs/lean.py find --algorithm jvmcontract-blaster-cycled
```

To regenerate `cycle-graph.lean-recipe.json` and `results.json` (`--update-results` checks both
`modelId` and `registrationSha256` up front before running probes and refuses mixed-model updates):

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --generate

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --disposable-fresh-identities --update-results

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify --measure-repeats --update-results

systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/cycle-graph/check_cycle_graph.py --verify --measure-warm --update-results
```

## 3. Pinned Graph, Input, and Toolchain Identities

### Consumed Q114 Artifacts (Landed Commit `3a400fa58ec8bd3dba675951aa698dbf6d37660c`)

| Consumed Path (Read-Only) | Git Blob SHA-1 | SHA-256 |
| --- | --- | --- |
| `verification/experiments/lean-trial-lean/CycleEncoding.lean` | `2a55c670b3c6a8562755c25504ba83ff0cbd23a4` | `9d2bdcf2d556b9082f25a7b2df030d4976864b0779bcbc6b864307b9d0778b50` |
| `verification/experiments/lean-trial-lean/ExportedBridge.lean` | `f089cf78839678b4a06713d432b1ab7087888691` | `f528325ba9eb8d5bd9cf92c6a1296df2c5db2953a08de14cfd4750d3ef83385f` |
| `verification/experiments/lean-trial-lean/cycle-encoding.lean-recipe.json` | `890e7db2447feb6d81448d9166d263c3fd9eecfd` | `e38909f6b0929f30a33c7cf0e4034e96bac05f87f088c61027a9aedf9a98190e` |
| `verification/experiments/lean-trial-lean/results.json` | `570a103856fd511bcb9ef2daf25486a284842e1d` | `d4388554bae65199598d4efe3a7b78f1d2339644294e42c87fe0f85ae661228c` |

### Saved Gate-Graph and Input-Binding Identity

- **Input bit binding (`packInputBits c p r`, 65 bits total, 1-indexed `PosIdx`)**:
  - `1..62` → `c.getLsbD 0 .. c.getLsbD 61` (`c : BitVec 62`, signed cycle count, placed at gate
    indices `2..63`),
  - `63..64` → `p.getLsbD 0, p.getLsbD 1` (`p : BitVec 2`, unsigned cycle position, placed at gate
    indices `365..366`),
  - `65` → `r.getLsbD 0` (`r : BitVec 1`, unsigned unit residual, placed at gate index `801`).
- **Saved graph structure (both `rustDagOffset0*` and `rustDagOffsetMax*`)**:
  - Canonical JSON `(gates, wordLits, condLits)` SHA-256:
    `d545cabe0d6781569787f1f02af181d609e9cc18b0eceeb38e4b09a2fd6fba51`.
  - `803` slots (`0` = `.unused`, `1` = `.constTrue`, `65` `.input`, `430` `.andGate`, `306`
    `.xorGate`, `0` `.iteGate`; `681` live gates + `121` unreferenced comparator sum-bit
    `.xorGate`s).
  - `wordLits` (`64` literals, LSB-first): `[+801, +670, +673, -677, -679, ..., -797]`.
  - `condLits` (`4` literals):
    1. `-214`: `!(sext64(c) <s -1537228672809129302)` (`firstBound ≤s sext64(c)`),
    2. `-364`: `!((1537228672809129301) <s sext64(c))` (`sext64(c) ≤s lastBound`),
    3. `-368`: `!(p[0] && p[1])` (`zext64(p) <s 3`; note `zext64(r : BitVec 1) <s 2` folded to
       constant `true`),
    4. `+802`: `!(sum3p[62] ^^ sum3p[63])`, equivalent over all `2^65` tuples to 65-bit
       `sumFitsBV 65 0 6 2 1` because `2 * (3c + p) + r` has zero carry out of bit `0` for 1-bit
       `r`, making `all65[63] = sum3p[62]` and `all65[64] = sum3p[63]`.
- **Graph identity vs request attribution**:
  - Graph equality (`rustDagOffsetMaxDefs = rustDagOffset0Defs`, `WordLits`, `CondLits`) is checked
    separately from request attribution (`rustExportedOffset0 = specOffset0.circuit = zeroOffsetCircuit`
    on the ordinary `offset = 0` path vs
    `rustExportedOffsetMax = specOffsetMax.circuit = zeroOffsetCircuit` via the
    `scaledOrigin = 18446744073709551614` zero-origin fallback on requested `offset = i64::MAX`).
- **Generic shape vs 4-condition cycle-interface binding**:
  - `wellFormedDag 65` enforces slot `0 = .unused`, zero `.unused` holes in `1..802`, all 65 input
    bits `1..65` present and in range, strict topological operand ordering (`1 ≤ |lit| < idx`),
    `wordLits.length == 64`, `!condLits.isEmpty`, and all output/condition literals in `1..802`.
  - Generic `wellFormedDag 65` intentionally permits any non-empty condition list (`≥ 1`), so it
    does **not** by itself catch deleting one of the four saved conditions. `wellFormedCycleInterface`
    and `verifyCycleGraph` additionally enforce `condLits.length == 4` and the presence of all four
    condition predicates.
- **Lean toolchain and checked model identity**:
  - Toolchain ([`lib/lean/toolchain.json`](../../../lib/lean/toolchain.json)): `tool:lean-4.36.0`
    (`commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`), tree SHA-256
    `32d6e66dd0b21d51786e6108094efabced998c36fbadb49c74e6db218e0987f0`, executable SHA-256
    `db7f559d05795e7af52e42bc966c90240a39dcb9712161c54c97afa546e20c00`.
  - Policy: [`foundational-v1`](../../../lib/lean/foundational-v1.json)
    (`{Classical.choice, Quot.sound, propext}`).
  - Recipe `registrationSha256`:
    `85e18f556ce1d52e677d0be53db87677f938b5e91c5fec126422b96b1a86f7b9`.
  - Checked `modelId`: `0e0a084fd967081d8f149c9ed5fe3f88a5b1749a5c805454a874bc889c0de4a0`.

## 4. Kernel-Checked Propositions and Axiom Dependencies

All 13 registered declarations in [`cycle-graph.lean-recipe.json`](cycle-graph.lean-recipe.json) are
verified by [`lib/lean/Inspect.lean`](../../../lib/lean/Inspect.lean) and
[`lib/python/lean_kernel.py`](../../../lib/python/lean_kernel.py).

| Declaration | What It Establishes | Transitive Axioms |
| --- | --- | --- |
| `CycleGraphEquiv.strict_eval_agrees_with_q114_eval` | For any graph with `wellFormedDag 65 = true` and any `(c, p, r)`, `Option`-valued `evalDagStrict` returns `some` (with zero default-`false` repair) and agrees identically with Q114's `evalDag`, `readLit`, and `evalWord64`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.offset0_and_offsetMax_dags_identical` | Exact equality of the two saved 803-gate lists, 64 word literals, and 4 condition literals, plus `rustExportedOffset0 = zeroOffsetCircuit` and `rustExportedOffsetMax = zeroOffsetCircuit`. | `propext` |
| `CycleGraphEquiv.offset0_dag_well_formed` | `rustDagOffset0*` satisfies both `wellFormedDag 65` and 4-condition `wellFormedCycleInterface`. | `propext` |
| `CycleGraphEquiv.offsetMax_dag_well_formed` | `rustDagOffsetMax*` satisfies both `wellFormedDag 65` and 4-condition `wellFormedCycleInterface`. | `propext` |
| `CycleGraphEquiv.malformed_graphs_rejected_without_default_repair` | Missing input bit `65`, forward reference, dangling output/condition literal `900`, omitted output literal (`63` of `64`), and empty condition list are rejected by `wellFormedDag 65` (`false`) and `evalDagStrict` (`none`), while omitting the first condition (`3` of `4`) passes generic `wellFormedDag 65` (`true`) and is rejected by `wellFormedCycleInterface` (`false`) and saved-list inequality. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.verifyCycleGraph_sound` | Universal soundness of `verifyCycleGraph`: any graph with `verifyCycleGraph defs wordLits condLits = true` satisfies `wellFormedCycleInterface` and agrees across **all** `(c : BitVec 62) (p : BitVec 2) (r : BitVec 1)` with `CircuitConditionsHold zeroOffsetCircuit` and `CircuitReconstruct64 zeroOffsetCircuit`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.offset0_graph_iff_conditions_and_reconstruct` | Request A (`offset = 0`): for arbitrary `(c, p, r)` before restrictions bound to `packInputBits`, `rustDagOffset0CondLits.all (readLit vals) = CircuitConditionsHold rustExportedOffset0 c p r` (two-way `Bool` equality) and `evalWord64 vals rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.offsetMax_graph_iff_conditions_and_reconstruct` | Request B (`offset = i64::MAX`, effective offset `0`): universal `2^65` two-way condition equivalence and 64-bit output reconstruction agreement on `rustDagOffsetMax*`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.rejected_tuples_p3_and_edge_sums` | Universal rejection of `p = 3` for all `(c, r)` on both saved graphs, explicit rejection of all eight 64-bit wrapping edge sums (`c = firstBound, p ∈ {0, 1}` and `c = lastBound, p ∈ {1, 2}`), and rejection of out-of-range `firstBound - 1` and `lastBound + 1`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.offset0_dag_accepts_every_signed64_uniquely` | For every `x : BitVec 64`, `dagAcceptsWitness rustDagOffset0* x = true`, and `(admitted ∧ output = x) ↔ (c, p, r) = witness62 x`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.offsetMax_dag_accepts_every_signed64_uniquely` | Same universal `BitVec 64` acceptance and unique `witness62 x` bijection for `rustDagOffsetMax*`. | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.control_swap_42_43_exposes_interior_permutation` | Well-formed `867`-gate graph exchanging only `42` `(7, 0, 0)` and `43` `(7, 0, 1)` passes `wellFormedDag 65` and all five Q114 boundary points (`MIN, -1, 0, 1, MAX`), is rejected by `verifyCycleGraph`, and is kernel-proved semantically inequivalent (`¬ ∀ c p r, ...`). | `Classical.choice`, `Quot.sound`, `propext` |
| `CycleGraphEquiv.control_wrong_admission_and_restored_graph` | Dropping `-368` (`p < 3`) preserves all five Q114 points while admitting `(0, 3, 0)` (`¬ ∀ c p r, ...`); omitting `-214` is rejected by `verifyCycleGraph`; and a syntactically distinct restored graph (commuted `and`/`xor` operands and reversed `condLits`) passes `verifyCycleGraph` and satisfies universal `2^65` equivalence. | `Classical.choice`, `Quot.sound`, `propext` |

## 5. Independent Exhaustive 65-Variable ROBDD Verification and Evidence Categories

This package keeps four distinct forms of evidence explicitly separated:

1. **Kernel-checked universal implication (`foundational-v1`)**: `verifyCycleGraph` is a **sound
   sufficient recognizer**. When `verifyCycleGraph defs wordLits condLits = true` holds (as on
   `rustDagOffset0*`, `rustDagOffsetMax*`, and `restoredOffset0*`), `verifyCycleGraph_sound`
   establishes universal `2^65` semantic equivalence inside the Lean 4.36.0 kernel using only
   `{Classical.choice, Quot.sound, propext}`.
2. **Sufficient-recognizer failure vs proven semantic inequivalence**: `verifyCycleGraph ... = false`
   alone only shows that a graph lies outside the 23-atom sufficient recognizer or violates the
   4-condition interface arity (for example, omitting `-214` in `omittedFirstCondLits`, or
   restoring an output bit through a double-XOR `(r[0] ^^ det) ^^ det` not tracked by the 23-atom
   grammar). Actual **semantic inequivalence** requires refuting the universal specification claim
   `¬ ∀ c p r, ...` with a concrete counterexample `(c, p, r)`. The registered recipe covers the
   in-module `42 ↔ 43` swap and `p = 3` wrong-admission controls
   (`CycleGraphEquiv.control_swap_42_43_exposes_interior_permutation` and
   `CycleGraphEquiv.control_wrong_admission_and_restored_graph`), while `--disposable-fresh-identities`
   additionally checks the supplemental disposable modules (`FreshBridge_Swap42And43`,
   `FreshBridge_Reject42` — whose in-module boundary check verifies `0` survival and `42` rejection
   while ROBDD checks all `2^65` assignments — `FreshBridge_AdmitP3`, and `Claim_RestoredValid`)
   through `Inspect.lean` (`#registered_theorem`) against their exact expected statement types and
   `foundational-v1` transitive axioms rather than relying on `lean` exit code `0` alone.
3. **Independent exhaustive 65-variable Python ROBDD equivalence (`check_cycle_graph.py`)**:
   Evaluates every gate of the parsed DAG and every bit-vector operator of `CircuitConditionsHold`
   and `CircuitReconstruct64` in a canonical MSB-first ROBDD (`r[0], c[61], ..., c[2], c[1], p[1],
   c[0], p[0]`) without relying on the 23-atom grammar (`3,054` nodes across graph + spec in
   `~4–6 ms`):
   - Total assignments checked: `2^65 = 36,893,488,147,419,103,232`.
   - Admitted assignments: `2^64 = 18,446,744,073,709,551,616` (bijective with `BitVec 64`).
   - Rejected assignments: `2^64 = 18,446,744,073,709,551,616` (`p = 3` admitted count = `0` out of
     `2^63`; all 8 wrapping edge sums rejected).
   - Two-way condition conjunction BDD difference = `FALSE`, all 4 individual condition-predicate
     BDDs match `{firstBound ≤s c, c ≤s lastBound, p < 3, sumFits65}`, and all 64 output-bit BDDs
     match across all `2^65` assignments.
   - Note on evaluator correspondence: Python parses `ExportedBridge.lean` via recursive descent and
     verifies **exact byte-for-byte round-trip serialization** back to the Lean definitions before
     building BDDs. Python's ROBDD engine is an independent cross-check and counterexample finder
     (for instance, it also accepts double-XOR restorations outside `verifyCycleGraph`'s grammar),
     not a substitute for the Lean kernel theorems.
4. **Sampled 5-point agreement (Q114 `MIN, -1, 0, 1, MAX`)**: Cannot exclude interior permutations
   (`42 ↔ 43`) or interior single-point admission drops (`42` rejected), echoing Q118 at
   `ba5139737f9b` where 451 samples missed a genuine loss.

## 6. Worked Controls (Fresh Disposable Identities vs Stale Digests) and Costs

Changed and restored semantics are tested with **fresh disposable module and recipe SHA-256
identities** in `~/.cache/in-the-loop/cycle-graph-q140/` separately from stale-digest rejection:

| Control Case | Mechanism Tested | Five Q114 Points & Output Set | Verdict |
| --- | --- | --- | --- |
| Interior output swap `42 ↔ 43` (`(7, 0, 0) ↔ (7, 0, 1)`, `867` gates) | Fresh disposable `ExportedBridge` SHA-256 + ROBDD + kernel `Inequiv_Swap42And43` | All 5 points **pass**; `2^64` admitted count and `2^64` output set **survive** | **Semantically refuted** in Lean kernel & ROBDD; ROBDD extracts `(c=7, p=0, r=0)` (`graphWord=43, specWord=42`) |
| Wrong admission rejecting only `42` (`(7, 0, 0)`, `868` gates, **4 conditions kept**) | Fresh disposable `ExportedBridge` SHA-256 + ROBDD + kernel `Inequiv_Reject42` | All 5 points, `p < 3`, and 8 edge sums **survive**; `condArity = 4` | **Semantically refuted** in Lean kernel & ROBDD (`admittedCount = 2^64 - 1`, unique counterexample `(7, 0, 0)`) |
| Wrong admission dropping `-368` (`p < 3`) | Fresh disposable `ExportedBridge` SHA-256 + ROBDD + kernel `Inequiv_AdmitP3` | All 5 points **pass** | **Semantically refuted** in Lean kernel & ROBDD (`6,148,914,691,236,517,206` `p = 3` tuples admitted; counterexample `(0, 3, 0)`) |
| Omitted redundant first condition (`-214`, leaving `[-364, -368, 802]`) | Fresh disposable `ExportedBridge` SHA-256 + ROBDD + `wellFormedCycleInterface` | Conjunction truth table **still agrees on all `2^65` tuples** (`p < 3 ∧ sumFits65 ⟹ firstBound ≤ c`) | **Interface & recognizer rejected** (`condArity = 3 ≠ 4`, missing `firstBound ≤ c` atom), explicitly distinguished from semantic inequivalence |
| Valid restored/transformed graph (commuted `and`/`xor` operands + reversed `condLits`) | Fresh disposable `ExportedBridge` SHA-256 + standalone `lean_kernel.check` recipe | All 5 points & all `2^65` tuples **pass** | **Accepted** end-to-end by `lean_kernel.check` under `foundational-v1` and by ROBDD |
| 10 malformed graphs (missing input `65`, input `66`, `.unused` hole, forward/self ref, dangling output/cond `900`, `63`-of-`64` outputs, empty/3-of-4 conds) | `evalDagStrict` & Python `validate_dag_strict` | N/A | **Rejected without default-Boolean repair** (`none` / `StrictDagError`) |
| Stale `ExportedBridge.lean` SHA-256 / dirty Q114 copy / omitted recipe declaration / mismatched `--update-results` `modelId` | Pin, recipe-parity, and `verify_stored_results_identity` guards | N/A | **Refused** before semantic trust verdict (`missing inputs` / pin / modelId mismatch) |
| Registered false control, malformed control import, `sorry`, `native_decide`, missing Lean statement | `lean_kernel.check` & `Inspect.lean` under `foundational-v1` | N/A | All 5 **detected and rejected** (`false proposition rejected`, `missing import`, `proof hole`, `native evaluation`, `missing statement`) |

### Measured Costs (Recorded in [`results.json`](results.json) Under Multi-Pair Host Load)

| Operation | Wall Time | Peak RSS (`ru_maxrss`) |
| --- | --- | --- |
| Python 65-variable MSB-first ROBDD universal `2^65` check (`3,054` nodes, per graph) | `0.004–0.006 s` | `< 45,000 KiB` (~44 MiB) |
| Initial full `lean_kernel.check` (`13` declarations + control, cold temp dir) | `149.35 s` | `1,785,168 KiB` (~1.70 GiB) |
| Repeat full `lean_kernel.check` (fresh temp dir, identical `modelId` verified) | `113.30 s` | `1,786,604 KiB` (~1.70 GiB) |
| Warm precompiled `.olean` declaration & axiom inspection (`QueryEquiv.lean`) | `3.63 s` | `1,614,932 KiB` (~1.54 GiB) |
| Full disposable fresh-identity Lean module + standalone recipe control suite | `~214–225 s` | `~1,785,000 KiB` (~1.70 GiB) |

## 7. Coverage Boundary and Remaining Unproved Links (Stopping at the Saved Graph)

This check **stops at Q114's saved Boolean gate graphs** (`rustDagOffset0*` and `rustDagOffsetMax*`
in `ExportedBridge.lean`):

- **Proved here**: Relative to Q114's `packInputBits`, `evalDag` (and zero-default-repair
  `evalDagStrict`), `readLit`, and `evalWord64` semantics, both retained 803-entry gate graphs are
  well-formed 4-condition cycle graphs whose condition conjunction equals `CircuitConditionsHold`
  in both directions and whose decoded 64-bit output equals `CircuitReconstruct64` across every
  assignment of `(c : BitVec 62, p : BitVec 2, r : BitVec 1)`, admitting `(c, p, r)` with output `x`
  if and only if `(c, p, r) = witness62 x`.
- **First unproved implication / out of scope here**:
  1. **Faithful Rust export**: Does not prove that Q114's disposable Rust test harness faithfully
     extracted `Blaster.defs`, `word`, `conditions`, and input ordering from `Blaster::cycled`
     ([`lib/src/bmc/bits/cycles.rs`](../../../lib/src/bmc/bits/cycles.rs)), nor that Rust compiler
     lowering preserves those operations (Q117 separately evaluates producer certificates).
  2. **CNF lowering and SAT solving**: Does not certify Tseitin clause encoding (`Blaster` → CNF) or
     CaDiCaL solver soundness/completeness.
  3. **Other parameterizations and production caller**: Covers only the two retained 64-bit signed
     `size = 3, unit = (2, 0)` graphs (`offset = 0` and `offset = i64::MAX` fallback); does not
     certify other widths, shapes, non-fallback non-zero offsets, or the surrounding Java BMC caller
     (`Engine::in_cycles` / `jvmcontract`).
