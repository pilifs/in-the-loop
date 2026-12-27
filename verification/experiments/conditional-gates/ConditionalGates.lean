import CycleEncoding
import CycleGraphEquiv
import GateClauseEquiv

/-!
# Reusable Conditional Boolean Gate-Graph Clause Semantics (Q202)

Generalizes the landed Q178 (`GateClauseEquiv`) Tseitin clause proof inside the Lean 4.36.0 kernel
under `foundational-v1` (zero `bv_decide`, `native_decide`, or `sorry`) from Q114/Q117's fixed
62/2/1 `Blaster::cycled` layout without `ITE` to arbitrary finite topologically well-formed Boolean
graphs (`ConditionalGraph`):

1. **Arbitrary widths, explicit input maps, noncontiguous variable IDs, and signed AND/XOR/ITE**:
   - Explicit ordered input variable list `inputVars : List PosIdx` of arbitrary bit-width `n`
     mapping input bit `i` (`0 ≤ i < n`) to an arbitrary positive solver variable ID `vᵢ ≠ 1`,
     supporting gaps and noncontiguous variable numbering directly without dummy slot padding.
   - Fixed true literal `+1` (`.pos .xH`), asserted by `trueUnitClause = [.pos .xH]` (`1 0`), with
     `-1` (`.neg .xH`) denoting `FALSE`.
   - Gate list `gates : List GateDef` at arbitrary noncontiguous output variable IDs `v : PosIdx`
     with signed `DagLit` inputs to `.andGate`, `.xorGate`, and `.iteGate`, lowering to the exact
     clause templates of `Blaster::{and_clauses, xor_clauses, ite_clauses}` in
     `lib/src/bmc/bits.rs:845-862`.
   - Caller-selected signed `outputs : List DagLit` (of arbitrary width `w`) and signed
     `guards : List DagLit` (of arbitrary arity).

2. **Explicit aliasing and malformed-graph refusal policy (zero default-Boolean repair)**:
   - **Input-map variable aliases are refused**: `inputVars` represents independent input bits of
     `BitVec n`; duplicate variable IDs in `inputVars`, mapping an input to `.xH` (`1`), or
     redefining `.xH`, an input variable, or an earlier gate variable in `gates` are rejected by
     both `validConditionalGraph` and `Option`-valued `evalGraphStrict` (`none`).
   - **Signed literal reuse/aliasing is modeled**: arbitrary reuse and negation of any defined
     input or gate variable across gate operands, `outputs`, `guards`, and additional `assumptions`
     is modeled and proved.
   - **Forward references, undefined noncontiguous gap variables, and incomplete requested outputs
     are rejected before trusting defaults**: `evalGraphStrict`, `evalOutputsStrict`,
     `evalGuardsStrict`, and `evalAssumptionsStrict` evaluate over partial `IdxTrie Bool` maps
     without any default-`false` fallback.

3. **Core reusable theorems**:
   - `cond_gate_templates_sound_and_complete`: two-way `↔` characterization of `trueUnitClause` and
     signed `andGate`, `xorGate`, and `iteGate` clause templates.
   - `conditional_graph_clauses_characterize`: for every `G` with `validConditionalGraph n w G` and
     every `inputs : BitVec n`, strict graph evaluation succeeds, extends to a satisfying valuation
     of `definingStream G`, and **every** satisfying extension evaluates all selected `outputs`
     (both bit-list and packed `BitVec w`) and `guards` identically to `G`.
   - `assumed_clauses_characterize_remaining_inputs`: under additional signed `assumptions`,
     characterizes **exactly** (`↔`) which `inputs : BitVec n` have a satisfying extension of
     `assumedStream G assumptions`, and proves output/guard agreement on every remaining input.
   - `ite_and_gate_folding_preserves_semantics`: constant selectors, equal branches, negated
     selector arm swaps, Boolean identity/negation `ITE`s, and graph-level folded/shared gate
     elimination preserve semantics without extra clauses.
   - `reorder_and_renaming_preserve_semantics`: clause/literal reordering and any injective
     non-`.xH` variable renaming `ρ : PosIdx → PosIdx` (`ρ .xH = .xH`) preserve strict validity,
     strict evaluation, and CNF semantics across arbitrary noncontiguous variable layouts.
   - `malformed_conditional_graphs_rejected_without_default_repair`: conflicting/aliased input
     maps, `.xH` overrides, gate redefinitions, forward/self/gap references, and incomplete
     requested outputs return `validConditionalGraph = false` and strict evaluation `none`.
-/

namespace ConditionalGates

open CycleEncoding CycleGraphEquiv GateClauseEquiv

set_option maxRecDepth 32768
set_option maxHeartbeats 800000

/-! ## 1. Conditional gate syntax, `Blaster` Tseitin templates, and template equivalence -/

/-- Boolean gate operations with arbitrary signed `DagLit` operands, matching `Def::{And, Xor, Ite}`
    on the eager Boolean route of `lib/src/bmc/bits.rs`. -/
inductive CondGateOp where
  | andGate (a b : DagLit)
  | xorGate (x y : DagLit)
  | iteGate (c a b : DagLit)
  deriving Repr, DecidableEq

/-- Single gate definition at an explicit (possibly noncontiguous) positive variable ID `var`. -/
structure GateDef where
  var : PosIdx
  op  : CondGateOp
  deriving Repr, DecidableEq

/-- Finite Boolean conditional gate graph with explicit ordered input variable map, topologically
    ordered noncontiguous gate definitions, and caller-selected signed output and guard vectors. -/
structure ConditionalGraph where
  inputVars : List PosIdx
  gates     : List GateDef
  outputs   : List DagLit
  guards    : List DagLit
  deriving Repr, DecidableEq

/-- Fixed true literal `+1` (`Blaster` constant `TRUE = 1`) and false literal `-1` (`FALSE = -1`). -/
def trueLit : DagLit := .pos .xH
def falseLit : DagLit := .neg .xH

/-- Unit clause `1 0` fixing solver variable `1` (`.xH`) to `true`. -/
def trueUnitClause : Clause := [trueLit]

/-- Exact Tseitin clause templates emitted by `Blaster::{and_clauses, xor_clauses, ite_clauses}`
    in `lib/src/bmc/bits.rs:845-862` (preserving exact clause and literal order). -/
def condGateClauses (v : PosIdx) : CondGateOp → List Clause
  | .andGate a b =>
    [ [.neg v, a],
      [.neg v, b],
      [.pos v, negLit a, negLit b] ]
  | .xorGate x y =>
    [ [.neg v, x, y],
      [.neg v, negLit x, negLit y],
      [.pos v, negLit x, y],
      [.pos v, x, negLit y] ]
  | .iteGate c a b =>
    [ [negLit c, negLit a, .pos v],
      [negLit c, a, .neg v],
      [c, negLit b, .pos v],
      [c, b, .neg v] ]

/-- Pointwise Boolean meaning of a `CondGateOp` under a solver valuation `σ`. -/
def evalCondOpVal (σ : Valuation) : CondGateOp → Bool
  | .andGate a b => evalLit σ a && evalLit σ b
  | .xorGate x y => xor (evalLit σ x) (evalLit σ y)
  | .iteGate c a b => if evalLit σ c then evalLit σ a else evalLit σ b

theorem cond_and_clauses_iff (σ : Valuation) (v : PosIdx) (a b : DagLit) :
    evalCnf σ (condGateClauses v (.andGate a b)) = true ↔
      σ v = (evalLit σ a && evalLit σ b) :=
  and_clauses_iff σ v a b

theorem cond_xor_clauses_iff (σ : Valuation) (v : PosIdx) (x y : DagLit) :
    evalCnf σ (condGateClauses v (.xorGate x y)) = true ↔
      σ v = xor (evalLit σ x) (evalLit σ y) :=
  xor_clauses_iff σ v x y

theorem cond_ite_clauses_iff (σ : Valuation) (v : PosIdx) (c a b : DagLit) :
    evalCnf σ (condGateClauses v (.iteGate c a b)) = true ↔
      σ v = (if evalLit σ c then evalLit σ a else evalLit σ b) := by
  simp only [condGateClauses, evalCnf, evalClause, List.all_cons, List.all_nil,
    List.any_cons, List.any_nil, evalLit_negLit, evalLit_pos, evalLit_neg]
  cases (σ v) <;> cases (evalLit σ c) <;> cases (evalLit σ a) <;> cases (evalLit σ b) <;> decide

theorem cond_op_clauses_iff (σ : Valuation) (v : PosIdx) (op : CondGateOp) :
    evalCnf σ (condGateClauses v op) = true ↔ σ v = evalCondOpVal σ op := by
  cases op with
  | andGate a b => exact cond_and_clauses_iff σ v a b
  | xorGate x y => exact cond_xor_clauses_iff σ v x y
  | iteGate c a b => exact cond_ite_clauses_iff σ v c a b

/-- Registered theorem 1: Two-way soundness and completeness of the fixed true-literal unit clause
    and the signed `Blaster` AND, XOR, and ITE gate-definition clause templates. -/
theorem cond_gate_templates_sound_and_complete
    (σ : Valuation) (v : PosIdx) (c a b : DagLit) :
    (evalClause σ trueUnitClause = true ↔ σ .xH = true) ∧
    (evalCnf σ (condGateClauses v (.andGate a b)) = true ↔
      σ v = (evalLit σ a && evalLit σ b)) ∧
    (evalCnf σ (condGateClauses v (.xorGate a b)) = true ↔
      σ v = xor (evalLit σ a) (evalLit σ b)) ∧
    (evalCnf σ (condGateClauses v (.iteGate c a b)) = true ↔
      σ v = (if evalLit σ c then evalLit σ a else evalLit σ b)) :=
  ⟨true_unit_clause_iff σ,
   cond_and_clauses_iff σ v a b,
   cond_xor_clauses_iff σ v a b,
   cond_ite_clauses_iff σ v c a b⟩

def buildCondGateClausesSpec : List GateDef → List Clause
  | [] => []
  | g :: rest => condGateClauses g.var g.op ++ buildCondGateClausesSpec rest

def buildCondGateClausesAux : List GateDef → List Clause → List Clause
  | [], accRev => accRev.reverse
  | g :: rest, accRev =>
    buildCondGateClausesAux rest ((condGateClauses g.var g.op).reverse ++ accRev)

def buildCondGateClauses (gates : List GateDef) : List Clause :=
  buildCondGateClausesAux gates []

private theorem buildCondGateClausesAux_eq (gates : List GateDef) (accRev : List Clause) :
    buildCondGateClausesAux gates accRev = accRev.reverse ++ buildCondGateClausesSpec gates := by
  induction gates generalizing accRev with
  | nil => simp [buildCondGateClausesAux, buildCondGateClausesSpec]
  | cons g rest ih =>
    simp only [buildCondGateClausesAux, buildCondGateClausesSpec, ih,
      List.reverse_append, List.reverse_reverse, List.append_assoc]

theorem buildCondGateClauses_eq_spec (gates : List GateDef) :
    buildCondGateClauses gates = buildCondGateClausesSpec gates := by
  unfold buildCondGateClauses
  simpa using buildCondGateClausesAux_eq gates []

/-- Full defining clause stream of `G`: fixed true unit clause `1 0` followed by all gate clauses. -/
def definingStream (G : ConditionalGraph) : List Clause :=
  trueUnitClause :: buildCondGateClauses G.gates

/-- Defining clause stream extended with additional signed assumptions asserted as unit clauses. -/
def assumedStream (G : ConditionalGraph) (assumptions : List DagLit) : List Clause :=
  definingStream G ++ condUnitClauses assumptions

theorem evalCnf_assumedStream (σ : Valuation) (G : ConditionalGraph) (assumptions : List DagLit) :
    evalCnf σ (assumedStream G assumptions) =
      (evalCnf σ (definingStream G) && assumptions.all (evalLit σ)) := by
  unfold assumedStream
  rw [evalCnf_append, evalCnf_condUnitClauses]

/-! ## 2. Arbitrary-width input binding, bit-packing, strict validation, and strict evaluation -/

/-- LSB-first bit list `[inputs[0], ..., inputs[n-1]]` of an `n`-bit input vector. -/
def bvToBoolList {n : Nat} (inputs : BitVec n) : List Bool :=
  (List.range n).map (fun i => inputs.getLsbD i)

@[simp] theorem bvToBoolList_length {n : Nat} (inputs : BitVec n) :
    (bvToBoolList inputs).length = n := by
  simp [bvToBoolList]

/-- Direct binding of a solver valuation `σ : PosIdx → Bool` to `inputs : BitVec n` at the explicit
    (possibly noncontiguous) variable numbers `inputVars`. -/
def ValuationBindsInputBits {n : Nat} (inputVars : List PosIdx) (σ : Valuation)
    (inputs : BitVec n) : Prop :=
  inputVars.map σ = bvToBoolList inputs

/-- Pack an LSB-first `Bool` list into `BitVec w`. -/
def packBoolsToBitVec (w : Nat) (bs : List Bool) : BitVec w :=
  BitVec.ofNat w (packBoolList bs)

/-- Decode `lits` under solver valuation `σ` as a `w`-bit vector (LSB first). -/
def evalBitsVal (w : Nat) (σ : Valuation) (lits : List DagLit) : BitVec w :=
  packBoolsToBitVec w (lits.map (evalLit σ))

theorem evalBitsVal_congr {w : Nat} {σ₁ σ₂ : Valuation} {lits : List DagLit}
    (h : lits.map (evalLit σ₁) = lits.map (evalLit σ₂)) :
    evalBitsVal w σ₁ lits = evalBitsVal w σ₂ lits := by
  unfold evalBitsVal
  rw [h]

theorem packBoolList_lt_two_pow (bs : List Bool) :
    packBoolList bs < 2 ^ bs.length := by
  induction bs with
  | nil => decide
  | cons b rest ih =>
    simp only [packBoolList, List.foldr_cons, List.length_cons, Nat.pow_succ]
    unfold packBoolList at ih
    cases b <;> simp only [Bool.false_eq_true, ↓reduceIte] <;> omega

theorem packBoolList_testBit_eq :
    ∀ (bs : List Bool) (i : Nat) (hi : i < bs.length),
      (packBoolList bs).testBit i = bs[i]
  | [], _, hi => by simp at hi
  | b :: rest, 0, _ => by
    simp only [packBoolList, List.foldr_cons, Nat.testBit_zero, List.getElem_cons_zero]
    cases b <;> simp <;> omega
  | b :: rest, i + 1, hi => by
    simp only [packBoolList, List.foldr_cons, Nat.testBit_succ, List.getElem_cons_succ]
    have hdiv : ((rest.foldr (fun x h => h * 2 + if x = true then 1 else 0) 0) * 2 +
        if b = true then 1 else 0) / 2 = packBoolList rest := by
      unfold packBoolList
      cases b <;> simp only [Bool.false_eq_true, ↓reduceIte] <;> omega
    rw [hdiv]
    exact packBoolList_testBit_eq rest i (by simp at hi; omega)

theorem packBoolsToBitVec_getLsbD (w : Nat) (bs : List Bool) (hlen : bs.length = w)
    (i : Nat) (hi : i < w) :
    (packBoolsToBitVec w bs).getLsbD i = bs[i]'(by omega) := by
  have hlt : packBoolList bs < 2 ^ w := by rw [← hlen]; exact packBoolList_lt_two_pow bs
  simp only [packBoolsToBitVec, BitVec.getLsbD, BitVec.toNat_ofNat, Nat.mod_eq_of_lt hlt]
  exact packBoolList_testBit_eq bs i (by omega)

theorem packBoolsToBitVec_bvToBoolList {n : Nat} (x : BitVec n) :
    packBoolsToBitVec n (bvToBoolList x) = x := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  rw [packBoolsToBitVec_getLsbD n (bvToBoolList x) (bvToBoolList_length x) i hi]
  simp [bvToBoolList, hi]

/-- Check that all operand variables of `op` are already defined in `dom`. -/
def condOpDefined (dom : IdxTrie Unit) : CondGateOp → Bool
  | .andGate a b => (dom.get (litVar a)).isSome && (dom.get (litVar b)).isSome
  | .xorGate x y => (dom.get (litVar x)).isSome && (dom.get (litVar y)).isSome
  | .iteGate c a b =>
    (dom.get (litVar c)).isSome && (dom.get (litVar a)).isSome && (dom.get (litVar b)).isSome

def litsDefined (dom : IdxTrie Unit) (lits : List DagLit) : Bool :=
  lits.all (fun lit => (dom.get (litVar lit)).isSome)

/-- Initial defined-variable set containing only the fixed true variable `.xH` (`1`). -/
def initDom : IdxTrie Unit :=
  (IdxTrie.empty : IdxTrie Unit).set .xH ()

/-- Register one input variable, refusing `.xH` and duplicate/aliased input variable IDs. -/
def checkInputStep (dom? : Option (IdxTrie Unit)) (v : PosIdx) : Option (IdxTrie Unit) :=
  match dom? with
  | none => none
  | some dom =>
    match dom.get v with
    | none => some (dom.set v ())
    | some () => none

/-- Register one gate output variable, refusing redefinition of `.xH`, any input, or any earlier
    gate, and refusing self-references, forward references, or undefined gap variables. -/
def checkGateStep (dom? : Option (IdxTrie Unit)) (g : GateDef) : Option (IdxTrie Unit) :=
  match dom? with
  | none => none
  | some dom =>
    match dom.get g.var with
    | some () => none
    | none =>
      if condOpDefined dom g.op then
        some (dom.set g.var ())
      else
        none

/-- Compute the exact defined variable set of `G` if `G.inputVars` and `G.gates` have no conflicts
    or forward/undefined references; otherwise `none`. -/
def graphDomain (G : ConditionalGraph) : Option (IdxTrie Unit) :=
  let afterIn := G.inputVars.foldl checkInputStep (some initDom)
  G.gates.foldl checkGateStep afterIn

/-- Strict topological well-formedness check for an `n`-input, `w`-output `ConditionalGraph`.
    Refuses input-variable aliases, `.xH` redefinition, gate/input conflicts, forward references,
    incomplete requested output width (`outputs.length ≠ w`), and undefined output/guard literals. -/
def validConditionalGraph (n w : Nat) (G : ConditionalGraph) : Bool :=
  (G.inputVars.length == n) &&
  (G.outputs.length == w) &&
  match graphDomain G with
  | none => false
  | some dom =>
    litsDefined dom G.outputs &&
    litsDefined dom G.guards

/-- Check that additional signed assumptions reference only variables defined by `G`. -/
def validAssumptions (G : ConditionalGraph) (assumptions : List DagLit) : Bool :=
  match graphDomain G with
  | none => false
  | some dom => litsDefined dom assumptions

/-- Partial literal evaluation over `IdxTrie Bool` with zero default-Boolean repair. -/
def readLitStrict (env : IdxTrie Bool) : DagLit → Option Bool
  | .pos v => env.get v
  | .neg v => (env.get v).map (! ·)

def evalCondOpStrict (env : IdxTrie Bool) : CondGateOp → Option Bool
  | .andGate a b =>
    match readLitStrict env a, readLitStrict env b with
    | some va, some vb => some (va && vb)
    | _, _ => none
  | .xorGate x y =>
    match readLitStrict env x, readLitStrict env y with
    | some vx, some vy => some (xor vx vy)
    | _, _ => none
  | .iteGate c a b =>
    match readLitStrict env c, readLitStrict env a, readLitStrict env b with
    | some vc, some va, some vb => some (if vc then va else vb)
    | _, _, _ => none

def initStrictEnv : IdxTrie Bool :=
  (IdxTrie.empty : IdxTrie Bool).set .xH true

def bindInputsStrict : List PosIdx → List Bool → Option (IdxTrie Bool) → Option (IdxTrie Bool)
  | [], [], env? => env?
  | v :: vs, b :: bs, some env =>
    match env.get v with
    | none => bindInputsStrict vs bs (some (env.set v b))
    | some _ => none
  | _, _, _ => none

def evalGateStepStrict (env? : Option (IdxTrie Bool)) (g : GateDef) : Option (IdxTrie Bool) :=
  match env? with
  | none => none
  | some env =>
    match env.get g.var with
    | some _ => none
    | none =>
      match evalCondOpStrict env g.op with
      | none => none
      | some val => some (env.set g.var val)

/-- Strict `Option`-valued evaluation of `G` on `inputs : BitVec n` (no default `false` repair). -/
def evalGraphStrict {n : Nat} (G : ConditionalGraph) (inputs : BitVec n) : Option (IdxTrie Bool) :=
  let afterIn := bindInputsStrict G.inputVars (bvToBoolList inputs) (some initStrictEnv)
  G.gates.foldl evalGateStepStrict afterIn

def evalLitsStrict (env : IdxTrie Bool) : List DagLit → Option (List Bool)
  | [] => some []
  | lit :: rest =>
    match readLitStrict env lit, evalLitsStrict env rest with
    | some b, some bs => some (b :: bs)
    | _, _ => none

/-- Strict evaluation of the `w` requested output literals as both a bit list and `BitVec w`.
    Rejects incomplete requested outputs (`G.outputs.length ≠ w` or any undefined output literal). -/
def evalOutputsStrict {n : Nat} (w : Nat) (G : ConditionalGraph) (inputs : BitVec n) :
    Option (List Bool × BitVec w) :=
  if G.outputs.length == w then
    match evalGraphStrict G inputs with
    | none => none
    | some env =>
      match evalLitsStrict env G.outputs with
      | none => none
      | some bs => some (bs, packBoolsToBitVec w bs)
  else none

/-- Strict evaluation of the caller-selected signed guard vector. -/
def evalGuardsStrict {n : Nat} (G : ConditionalGraph) (inputs : BitVec n) : Option (List Bool) :=
  match evalGraphStrict G inputs with
  | none => none
  | some env => evalLitsStrict env G.guards

/-- Strict evaluation of whether all additional signed `assumptions` hold on `inputs`. -/
def evalAssumptionsStrict {n : Nat} (G : ConditionalGraph) (inputs : BitVec n)
    (assumptions : List DagLit) : Option Bool :=
  match evalGraphStrict G inputs with
  | none => none
  | some env =>
    match evalLitsStrict env assumptions with
    | none => none
    | some bs => some (bs.all (· == true))

/-- Total solver valuation extracted from a completed strict environment `env`. -/
def envValuation (env : IdxTrie Bool) : Valuation :=
  fun p => (env.get p).getD false

/-! ## 3. Universal inductive Tseitin correspondence proof for `ConditionalGraph` -/

private def EnvMatchesDom (dom : IdxTrie Unit) (env : IdxTrie Bool) : Prop :=
  ∀ p : PosIdx, (dom.get p).isSome = (env.get p).isSome

private def EnvExtends (e₁ e₂ : IdxTrie Bool) : Prop :=
  ∀ p b, e₁.get p = some b → e₂.get p = some b

private def ValuationAgreesEnv (σ : Valuation) (env : IdxTrie Bool) : Prop :=
  ∀ p b, env.get p = some b → σ p = b

private theorem envExtends_refl (e : IdxTrie Bool) : EnvExtends e e :=
  fun _ _ h => h

private theorem envExtends_trans {e₁ e₂ e₃ : IdxTrie Bool}
    (h₁₂ : EnvExtends e₁ e₂) (h₂₃ : EnvExtends e₂ e₃) : EnvExtends e₁ e₃ :=
  fun p b h => h₂₃ p b (h₁₂ p b h)

private theorem envExtends_set_of_none {e : IdxTrie Bool} {v : PosIdx} (val : Bool)
    (hnone : e.get v = none) : EnvExtends e (e.set v val) := by
  intro p b hp
  have hne : v ≠ p := by
    intro heq
    subst heq
    rw [hnone] at hp
    contradiction
  rw [IdxTrie.get_set_ne e v p val hne]
  exact hp

private theorem envMatchesDom_init : EnvMatchesDom initDom initStrictEnv := by
  intro p
  unfold initDom initStrictEnv
  by_cases h : PosIdx.xH = p
  · subst h
    rw [IdxTrie.get_set_same, IdxTrie.get_set_same]
    rfl
  · rw [IdxTrie.get_set_ne _ _ _ _ h, IdxTrie.get_set_ne _ _ _ _ h,
        IdxTrie.get_empty, IdxTrie.get_empty]
    rfl

private theorem envMatchesDom_set {dom : IdxTrie Unit} {env : IdxTrie Bool}
    (hm : EnvMatchesDom dom env) (v : PosIdx) (val : Bool) :
    EnvMatchesDom (dom.set v ()) (env.set v val) := by
  intro p
  by_cases h : v = p
  · subst h
    rw [IdxTrie.get_set_same, IdxTrie.get_set_same]
    rfl
  · rw [IdxTrie.get_set_ne _ _ _ _ h, IdxTrie.get_set_ne _ _ _ _ h]
    exact hm p

private theorem checkGateStep_none_sticky :
    ∀ (gs : List GateDef), gs.foldl checkGateStep none = none
  | [] => rfl
  | _ :: rest => checkGateStep_none_sticky rest

private theorem checkInputStep_none_sticky :
    ∀ (vs : List PosIdx), vs.foldl checkInputStep none = none
  | [] => rfl
  | _ :: rest => checkInputStep_none_sticky rest

private theorem envValuation_agrees {env envEnd : IdxTrie Bool}
    (hext : EnvExtends env envEnd) : ValuationAgreesEnv (envValuation envEnd) env := by
  intro p b hp
  unfold envValuation
  rw [hext p b hp]
  rfl

private theorem readLitStrict_of_isSome {dom : IdxTrie Unit} {env : IdxTrie Bool}
    (hm : EnvMatchesDom dom env) {lit : DagLit}
    (hdef : (dom.get (litVar lit)).isSome = true) :
    ∃ b, readLitStrict env lit = some b ∧
      ∀ {σ : Valuation}, ValuationAgreesEnv σ env → evalLit σ lit = b := by
  have he : (env.get (litVar lit)).isSome = true := by rw [← hm (litVar lit)]; exact hdef
  cases hget : env.get (litVar lit) with
  | none => rw [hget] at he; simp at he
  | some bv =>
    cases lit with
    | pos v =>
      refine ⟨bv, ?_, ?_⟩
      · simp [readLitStrict, litVar] at hget ⊢; exact hget
      · intro σ hσ
        simp only [evalLit_pos]
        exact hσ v bv hget
    | neg v =>
      refine ⟨!bv, ?_, ?_⟩
      · simp [readLitStrict, litVar] at hget ⊢; simp [hget]
      · intro σ hσ
        simp only [evalLit_neg]
        exact congrArg (! ·) (hσ v bv hget)

private theorem evalCondOpStrict_of_defined {dom : IdxTrie Unit} {env : IdxTrie Bool}
    (hm : EnvMatchesDom dom env) {op : CondGateOp}
    (hdef : condOpDefined dom op = true) :
    ∃ val, evalCondOpStrict env op = some val ∧
      ∀ {σ : Valuation}, ValuationAgreesEnv σ env → evalCondOpVal σ op = val := by
  cases op with
  | andGate a b =>
    simp only [condOpDefined, Bool.and_eq_true] at hdef
    rcases readLitStrict_of_isSome hm hdef.1 with ⟨va, hra, hσa⟩
    rcases readLitStrict_of_isSome hm hdef.2 with ⟨vb, hrb, hσb⟩
    refine ⟨va && vb, ?_, ?_⟩
    · simp [evalCondOpStrict, hra, hrb]
    · intro σ hσ
      simp [evalCondOpVal, hσa hσ, hσb hσ]
  | xorGate x y =>
    simp only [condOpDefined, Bool.and_eq_true] at hdef
    rcases readLitStrict_of_isSome hm hdef.1 with ⟨vx, hrx, hσx⟩
    rcases readLitStrict_of_isSome hm hdef.2 with ⟨vy, hry, hσy⟩
    refine ⟨xor vx vy, ?_, ?_⟩
    · simp [evalCondOpStrict, hrx, hry]
    · intro σ hσ
      simp [evalCondOpVal, hσx hσ, hσy hσ]
  | iteGate c a b =>
    simp only [condOpDefined, Bool.and_eq_true] at hdef
    rcases readLitStrict_of_isSome hm hdef.1.1 with ⟨vc, hrc, hσc⟩
    rcases readLitStrict_of_isSome hm hdef.1.2 with ⟨va, hra, hσa⟩
    rcases readLitStrict_of_isSome hm hdef.2 with ⟨vb, hrb, hσb⟩
    refine ⟨if vc then va else vb, ?_, ?_⟩
    · simp [evalCondOpStrict, hrc, hra, hrb]
    · intro σ hσ
      simp [evalCondOpVal, hσc hσ, hσa hσ, hσb hσ]

private theorem bindInputs_correspondence :
    ∀ (vs : List PosIdx) (bs : List Bool) (_hlen : vs.length = bs.length)
      (dom domIn : IdxTrie Unit) (env : IdxTrie Bool),
      vs.foldl checkInputStep (some dom) = some domIn →
      EnvMatchesDom dom env →
      ∃ envIn,
        bindInputsStrict vs bs (some env) = some envIn ∧
        EnvMatchesDom domIn envIn ∧
        EnvExtends env envIn ∧
        (∀ {envEnd : IdxTrie Bool}, EnvExtends envIn envEnd →
          vs.map (envValuation envEnd) = bs) ∧
        (∀ {σ : Valuation}, ValuationAgreesEnv σ env → vs.map σ = bs →
          ValuationAgreesEnv σ envIn)
  | [], bs, hlen, dom, domIn, env, hfold, hm => by
    cases bs with
    | nil =>
      simp only [List.foldl] at hfold
      injection hfold with hdom
      subst hdom
      refine ⟨env, rfl, hm, envExtends_refl env, ?_, ?_⟩
      · intro _ _; rfl
      · intro σ hσ _; exact hσ
    | cons _ _ => simp at hlen
  | v :: vrest, bs, hlen, dom, domIn, env, hfold, hm => by
    cases bs with
    | nil => simp at hlen
    | cons b brest =>
      simp only [List.foldl, checkInputStep] at hfold
      cases hd : dom.get v with
      | some u =>
        cases u
        rw [hd, checkInputStep_none_sticky] at hfold
        contradiction
      | none =>
        rw [hd] at hfold
        have henvNone : env.get v = none := by
          have his := hm v
          rw [hd] at his
          cases hg : env.get v with
          | none => rfl
          | some _ => rw [hg] at his; simp at his
        let env1 := env.set v b
        have hm1 : EnvMatchesDom (dom.set v ()) env1 := envMatchesDom_set hm v b
        have hext1 : EnvExtends env env1 := envExtends_set_of_none b henvNone
        rcases bindInputs_correspondence vrest brest (by simp at hlen; omega)
          (dom.set v ()) domIn env1 hfold hm1 with
          ⟨envIn, hbind, hmIn, hextRest, hMapVal, hUniq⟩
        refine ⟨envIn, ?_, hmIn, envExtends_trans hext1 hextRest, ?_, ?_⟩
        · simp only [bindInputsStrict, henvNone]
          exact hbind
        · intro envEnd hextEnd
          have hvIn : envIn.get v = some b := hextRest v b (IdxTrie.get_set_same env v b)
          have hvEnd : envEnd.get v = some b := hextEnd v b hvIn
          simp only [List.map_cons, hMapVal hextEnd]
          unfold envValuation
          rw [hvEnd]
          rfl
        · intro σ hσ hmapσ
          simp only [List.map_cons, List.cons.injEq] at hmapσ
          apply hUniq _ hmapσ.2
          intro p bp hp
          by_cases hvp : v = p
          · subst hvp
            rw [IdxTrie.get_set_same] at hp
            injection hp with hbp
            subst hbp
            exact hmapσ.1
          · rw [IdxTrie.get_set_ne _ _ _ _ hvp] at hp
            exact hσ p bp hp

private theorem gates_correspondence :
    ∀ (gs : List GateDef) (dom domEnd : IdxTrie Unit) (env : IdxTrie Bool),
      gs.foldl checkGateStep (some dom) = some domEnd →
      EnvMatchesDom dom env →
      ∃ envEnd,
        gs.foldl evalGateStepStrict (some env) = some envEnd ∧
        EnvMatchesDom domEnd envEnd ∧
        EnvExtends env envEnd ∧
        (∀ {envFinal : IdxTrie Bool}, EnvExtends envEnd envFinal →
          evalCnf (envValuation envFinal) (buildCondGateClausesSpec gs) = true) ∧
        (∀ {σ : Valuation}, ValuationAgreesEnv σ env →
          evalCnf σ (buildCondGateClausesSpec gs) = true →
          ValuationAgreesEnv σ envEnd)
  | [], dom, domEnd, env, hfold, hm => by
    simp only [List.foldl] at hfold
    injection hfold with hdom
    subst hdom
    refine ⟨env, rfl, hm, envExtends_refl env, ?_, ?_⟩
    · intro _ _; rfl
    · intro σ hσ _; exact hσ
  | g :: rest, dom, domEnd, env, hfold, hm => by
    simp only [List.foldl, checkGateStep] at hfold
    cases hd : dom.get g.var with
    | some u =>
      cases u
      rw [hd, checkGateStep_none_sticky] at hfold
      contradiction
    | none =>
      rw [hd] at hfold
      cases hdef : condOpDefined dom g.op with
      | false =>
        rw [hdef] at hfold
        simp only [Bool.false_eq_true, ↓reduceIte, checkGateStep_none_sticky] at hfold
        contradiction
      | true =>
        rw [hdef] at hfold
        simp only [↓reduceIte] at hfold
        have henvNone : env.get g.var = none := by
          have his := hm g.var
          rw [hd] at his
          cases hg : env.get g.var with
          | none => rfl
          | some _ => rw [hg] at his; simp at his
        rcases evalCondOpStrict_of_defined hm hdef with ⟨val, hevalOp, hOpVal⟩
        let env1 := env.set g.var val
        have hm1 : EnvMatchesDom (dom.set g.var ()) env1 := envMatchesDom_set hm g.var val
        have hext1 : EnvExtends env env1 := envExtends_set_of_none val henvNone
        rcases gates_correspondence rest (dom.set g.var ()) domEnd env1 hfold hm1 with
          ⟨envEnd, hevalRest, hmEnd, hextRest, hSatRest, hUniqRest⟩
        refine ⟨envEnd, ?_, hmEnd, envExtends_trans hext1 hextRest, ?_, ?_⟩
        · simp only [List.foldl, evalGateStepStrict, henvNone, hevalOp]
          exact hevalRest
        · intro envFinal hextFinal
          simp only [buildCondGateClausesSpec, evalCnf_append, Bool.and_eq_true]
          refine ⟨?_, hSatRest hextFinal⟩
          rw [cond_op_clauses_iff]
          have hAgEnv : ValuationAgreesEnv (envValuation envFinal) env :=
            envValuation_agrees (envExtends_trans hext1 (envExtends_trans hextRest hextFinal))
          have hVarFinal : envFinal.get g.var = some val :=
            hextFinal g.var val (hextRest g.var val (IdxTrie.get_set_same env g.var val))
          rw [hOpVal hAgEnv]
          unfold envValuation
          rw [hVarFinal]
          rfl
        · intro σ hσ hCnf
          simp only [buildCondGateClausesSpec, evalCnf_append, Bool.and_eq_true] at hCnf
          apply hUniqRest _ hCnf.2
          intro p bp hp
          by_cases hvp : g.var = p
          · subst hvp
            rw [IdxTrie.get_set_same] at hp
            injection hp with hbp
            subst hbp
            have hGate := (cond_op_clauses_iff σ g.var g.op).mp hCnf.1
            rw [hGate, hOpVal hσ]
          · rw [IdxTrie.get_set_ne _ _ _ _ hvp] at hp
            exact hσ p bp hp

private theorem evalLitsStrict_of_defined {dom : IdxTrie Unit} {env : IdxTrie Bool}
    (hm : EnvMatchesDom dom env) :
    ∀ (lits : List DagLit),
      litsDefined dom lits = true →
      ∃ bs, evalLitsStrict env lits = some bs ∧
        bs.length = lits.length ∧
        ∀ {σ : Valuation}, ValuationAgreesEnv σ env → lits.map (evalLit σ) = bs
  | [], _ => ⟨[], rfl, rfl, fun _ => rfl⟩
  | lit :: rest, hdef => by
    simp only [litsDefined, List.all_cons, Bool.and_eq_true] at hdef
    rcases readLitStrict_of_isSome hm hdef.1 with ⟨b, hrb, hσb⟩
    rcases evalLitsStrict_of_defined hm rest hdef.2 with ⟨bs, hrbs, hlen, hσbs⟩
    refine ⟨b :: bs, ?_, ?_, ?_⟩
    · simp [evalLitsStrict, hrb, hrbs]
    · simp [hlen]
    · intro σ hσ
      simp [hσb hσ, hσbs hσ]

private theorem graph_strict_core {n : Nat} {G : ConditionalGraph} {domEnd : IdxTrie Unit}
    (hInLen : G.inputVars.length = n)
    (hDom : graphDomain G = some domEnd)
    (inputs : BitVec n) :
    ∃ envEnd,
      evalGraphStrict G inputs = some envEnd ∧
      EnvMatchesDom domEnd envEnd ∧
      ValuationBindsInputBits G.inputVars (envValuation envEnd) inputs ∧
      evalCnf (envValuation envEnd) (definingStream G) = true ∧
      (∀ {σ : Valuation},
        ValuationBindsInputBits G.inputVars σ inputs →
        evalCnf σ (definingStream G) = true →
        ValuationAgreesEnv σ envEnd) := by
  unfold graphDomain at hDom
  dsimp only at hDom
  cases hAfterIn : G.inputVars.foldl checkInputStep (some initDom) with
  | none =>
    rw [hAfterIn, checkGateStep_none_sticky] at hDom
    contradiction
  | some domIn =>
    rw [hAfterIn] at hDom
    have hLenEq : G.inputVars.length = (bvToBoolList inputs).length := by
      rw [bvToBoolList_length]; exact hInLen
    rcases bindInputs_correspondence G.inputVars (bvToBoolList inputs) hLenEq
      initDom domIn initStrictEnv hAfterIn envMatchesDom_init with
      ⟨envIn, hBindIn, hmIn, hextInitIn, hMapIn, hUniqIn⟩
    rcases gates_correspondence G.gates domIn domEnd envIn hDom hmIn with
      ⟨envEnd, hEvalGates, hmEnd, hextInEnd, hSatGates, hUniqGates⟩
    refine ⟨envEnd, ?_, hmEnd, ?_, ?_, ?_⟩
    · unfold evalGraphStrict
      dsimp only
      rw [hBindIn]
      exact hEvalGates
    · unfold ValuationBindsInputBits
      exact hMapIn hextInEnd
    · unfold definingStream
      rw [evalCnf_cons, buildCondGateClauses_eq_spec, Bool.and_eq_true]
      refine ⟨?_, hSatGates (envExtends_refl envEnd)⟩
      unfold trueUnitClause trueLit
      rw [true_unit_clause_iff]
      have hxH : envEnd.get .xH = some true :=
        hextInEnd .xH true (hextInitIn .xH true (IdxTrie.get_set_same IdxTrie.empty .xH true))
      unfold envValuation
      rw [hxH]
      rfl
    · intro σ hBinds hCnf
      unfold definingStream at hCnf
      rw [evalCnf_cons, buildCondGateClauses_eq_spec, Bool.and_eq_true] at hCnf
      have hTrue : σ .xH = true := (true_unit_clause_iff σ).mp hCnf.1
      have hAgInit : ValuationAgreesEnv σ initStrictEnv := by
        intro p b hp
        unfold initStrictEnv at hp
        by_cases h : PosIdx.xH = p
        · subst h
          rw [IdxTrie.get_set_same] at hp
          injection hp with hb
          subst hb
          exact hTrue
        · rw [IdxTrie.get_set_ne _ _ _ _ h, IdxTrie.get_empty] at hp
          contradiction
      have hAgIn : ValuationAgreesEnv σ envIn := hUniqIn hAgInit hBinds
      exact hUniqGates hAgIn hCnf.2

private theorem all_evalLit_eq_map_all (σ : Valuation) :
    ∀ (ls : List DagLit), ls.all (evalLit σ) = (ls.map (evalLit σ)).all (· == true)
  | [] => rfl
  | l :: rest => by
    simp only [List.all_cons, List.map_cons, all_evalLit_eq_map_all σ rest]
    cases (evalLit σ l) <;> rfl

/-- Registered theorem 2: Reusable characterization theorem for finite topologically well-formed
    Boolean conditional gate graphs with arbitrary input/output widths, explicit noncontiguous
    input variable IDs, fixed true literal, signed AND/XOR/ITE inputs, and caller-selected output
    and guard vectors. -/
theorem conditional_graph_clauses_characterize
    (n w : Nat) (G : ConditionalGraph)
    (hValid : validConditionalGraph n w G = true)
    (inputs : BitVec n) :
    ∃ (outBits : List Bool) (outWord : BitVec w) (guardBits : List Bool),
      evalOutputsStrict w G inputs = some (outBits, outWord) ∧
      evalGuardsStrict G inputs = some guardBits ∧
      outBits.length = w ∧
      (∃ (σ : Valuation),
        ValuationBindsInputBits G.inputVars σ inputs ∧
        evalCnf σ (definingStream G) = true) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputBits G.inputVars σ inputs →
        evalCnf σ (definingStream G) = true →
        σ .xH = true ∧
        G.outputs.map (evalLit σ) = outBits ∧
        evalBitsVal w σ G.outputs = outWord ∧
        G.guards.map (evalLit σ) = guardBits ∧
        G.guards.all (evalLit σ) = guardBits.all (· == true)) := by
  unfold validConditionalGraph at hValid
  cases hDom : graphDomain G with
  | none =>
    rw [hDom] at hValid
    simp at hValid
  | some domEnd =>
    rw [hDom] at hValid
    simp only [Bool.and_eq_true, beq_iff_eq] at hValid
    rcases hValid with ⟨⟨hInLen, hOutLen⟩, hOutDef, hGuardDef⟩
    rcases graph_strict_core hInLen hDom inputs with
      ⟨envEnd, hEvalG, hmEnd, hBindsEnv, hSatEnv, hUniqEnv⟩
    rcases evalLitsStrict_of_defined hmEnd G.outputs hOutDef with
      ⟨outBits, hOutStrict, hOutBitsLen, hOutMap⟩
    rcases evalLitsStrict_of_defined hmEnd G.guards hGuardDef with
      ⟨guardBits, hGuardStrict, _, hGuardMap⟩
    refine ⟨outBits, packBoolsToBitVec w outBits, guardBits, ?_, ?_, ?_, ?_, ?_⟩
    · unfold evalOutputsStrict
      simp [hOutLen, hEvalG, hOutStrict]
    · unfold evalGuardsStrict
      simp [hEvalG, hGuardStrict]
    · rw [hOutBitsLen, hOutLen]
    · exact ⟨envValuation envEnd, hBindsEnv, hSatEnv⟩
    · intro σ hBinds hCnf
      have hAg := hUniqEnv hBinds hCnf
      have hTrue : σ .xH = true := by
        unfold definingStream trueUnitClause trueLit at hCnf
        rw [evalCnf_cons, Bool.and_eq_true] at hCnf
        exact (true_unit_clause_iff σ).mp hCnf.1
      have hOM := hOutMap hAg
      have hGM := hGuardMap hAg
      refine ⟨hTrue, hOM, ?_, hGM, ?_⟩
      · unfold evalBitsVal
        rw [hOM]
      · rw [all_evalLit_eq_map_all σ G.guards, hGM]

/-- Registered theorem 3: Exact (`↔`) characterization of remaining inputs under additional signed
    assumptions, plus agreement of every satisfying extension with the graph's outputs and guards. -/
theorem assumed_clauses_characterize_remaining_inputs
    (n w : Nat) (G : ConditionalGraph) (assumptions : List DagLit)
    (hValid : validConditionalGraph n w G = true)
    (hAssump : validAssumptions G assumptions = true)
    (inputs : BitVec n) :
    ((∃ (σ : Valuation),
        ValuationBindsInputBits G.inputVars σ inputs ∧
        evalCnf σ (assumedStream G assumptions) = true) ↔
      evalAssumptionsStrict G inputs assumptions = some true) ∧
    (∀ (σ : Valuation),
      ValuationBindsInputBits G.inputVars σ inputs →
      evalCnf σ (assumedStream G assumptions) = true →
      evalOutputsStrict w G inputs =
        some (G.outputs.map (evalLit σ), evalBitsVal w σ G.outputs) ∧
      evalGuardsStrict G inputs = some (G.guards.map (evalLit σ))) := by
  unfold validConditionalGraph at hValid
  unfold validAssumptions at hAssump
  cases hDom : graphDomain G with
  | none =>
    rw [hDom] at hValid
    simp at hValid
  | some domEnd =>
    rw [hDom] at hValid hAssump
    simp only [Bool.and_eq_true, beq_iff_eq] at hValid
    rcases hValid with ⟨⟨hInLen, hOutLen⟩, hOutDef, hGuardDef⟩
    rcases graph_strict_core hInLen hDom inputs with
      ⟨envEnd, hEvalG, hmEnd, hBindsEnv, hSatEnv, hUniqEnv⟩
    rcases evalLitsStrict_of_defined hmEnd assumptions hAssump with
      ⟨aBits, hAStrict, _, hAMap⟩
    rcases evalLitsStrict_of_defined hmEnd G.outputs hOutDef with
      ⟨outBits, hOutStrict, _, hOutMap⟩
    rcases evalLitsStrict_of_defined hmEnd G.guards hGuardDef with
      ⟨guardBits, hGuardStrict, _, hGuardMap⟩
    have hEvalAssump : evalAssumptionsStrict G inputs assumptions =
        some (aBits.all (· == true)) := by
      unfold evalAssumptionsStrict
      simp [hEvalG, hAStrict]
    have hAllEq : ∀ {σ : Valuation}, ValuationAgreesEnv σ envEnd →
        assumptions.all (evalLit σ) = aBits.all (· == true) := by
      intro σ hAg
      rw [all_evalLit_eq_map_all σ assumptions, hAMap hAg]
    refine ⟨?_, ?_⟩
    · constructor
      · rintro ⟨σ, hBinds, hCnfA⟩
        rw [evalCnf_assumedStream, Bool.and_eq_true] at hCnfA
        have hAg := hUniqEnv hBinds hCnfA.1
        rw [hEvalAssump]
        exact congrArg some ((hAllEq hAg).symm.trans hCnfA.2)
      · intro hSomeTrue
        rw [hEvalAssump] at hSomeTrue
        injection hSomeTrue with hABitsTrue
        refine ⟨envValuation envEnd, hBindsEnv, ?_⟩
        rw [evalCnf_assumedStream, Bool.and_eq_true]
        refine ⟨hSatEnv, ?_⟩
        rw [hAllEq (envValuation_agrees (envExtends_refl envEnd))]
        exact hABitsTrue
    · intro σ hBinds hCnfA
      rw [evalCnf_assumedStream, Bool.and_eq_true] at hCnfA
      have hAg := hUniqEnv hBinds hCnfA.1
      have hOM := hOutMap hAg
      have hGM := hGuardMap hAg
      refine ⟨?_, ?_⟩
      · unfold evalOutputsStrict
        simp [hOutLen, hEvalG, hOutStrict, hOM, evalBitsVal]
      · unfold evalGuardsStrict
        simp [hEvalG, hGuardStrict, hGM]

/-! ## 4. Folding identities, repeated-gate elimination, clause reorder, and variable renaming -/

/-- Substitute an eliminated/folded gate variable `vFold` with an existing defined literal `rep`
    inside any signed literal. -/
def substFoldedVar (vFold : PosIdx) (rep : DagLit) (lit : DagLit) : DagLit :=
  if litVar lit == vFold then
    match lit with
    | .pos _ => rep
    | .neg _ => negLit rep
  else
    lit

theorem evalLit_substFoldedVar {σ : Valuation} {vFold : PosIdx} {rep : DagLit}
    (heq : σ vFold = evalLit σ rep) (lit : DagLit) :
    evalLit σ (substFoldedVar vFold rep lit) = evalLit σ lit := by
  unfold substFoldedVar
  cases h : (litVar lit == vFold) with
  | false => simp
  | true =>
    simp only [↓reduceIte]
    have hv : litVar lit = vFold := beq_iff_eq.mp h
    cases lit with
    | pos u =>
      simp only [litVar] at hv
      subst hv
      exact heq.symm
    | neg u =>
      simp only [litVar] at hv
      subst hv
      rw [evalLit_negLit, evalLit_neg, heq]

/-- Registered theorem 4: `Blaster` conditional and Boolean gate folding rules (constant selectors,
    equal branches, negated selector arm swap, Boolean identity/negation `ITE`, AND/XOR constant
    and idempotent folds, and repeated/folded gate variable substitution) preserve exact semantics
    without extra clauses. -/
theorem ite_and_gate_folding_preserves_semantics
    (σ : Valuation) (hTrue : σ .xH = true)
    (vOrig vDup : PosIdx) (c a b : DagLit) (op : CondGateOp) :
    ((if evalLit σ trueLit then evalLit σ a else evalLit σ b) = evalLit σ a) ∧
    ((if evalLit σ falseLit then evalLit σ a else evalLit σ b) = evalLit σ b) ∧
    ((if evalLit σ c then evalLit σ a else evalLit σ a) = evalLit σ a) ∧
    ((if evalLit σ (negLit c) then evalLit σ a else evalLit σ b) =
      (if evalLit σ c then evalLit σ b else evalLit σ a)) ∧
    ((if evalLit σ c then evalLit σ trueLit else evalLit σ falseLit) = evalLit σ c) ∧
    ((if evalLit σ c then evalLit σ falseLit else evalLit σ trueLit) = evalLit σ (negLit c)) ∧
    ((evalLit σ trueLit && evalLit σ a) = evalLit σ a) ∧
    ((evalLit σ falseLit && evalLit σ a) = evalLit σ falseLit) ∧
    ((evalLit σ a && evalLit σ a) = evalLit σ a) ∧
    (xor (evalLit σ falseLit) (evalLit σ a) = evalLit σ a) ∧
    (xor (evalLit σ a) (evalLit σ a) = evalLit σ falseLit) ∧
    (evalCnf σ (condGateClauses vOrig op) = true →
      evalCnf σ (condGateClauses vDup op) = true →
      ∀ (lits : List DagLit),
        (lits.map (substFoldedVar vDup (.pos vOrig))).map (evalLit σ) = lits.map (evalLit σ)) := by
  have hT : evalLit σ trueLit = true := hTrue
  have hF : evalLit σ falseLit = false := by simp [falseLit, hTrue]
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · simp [hT]
  · simp [hF]
  · cases (evalLit σ c) <;> rfl
  · rw [evalLit_negLit]; cases (evalLit σ c) <;> rfl
  · rw [hT, hF]; cases (evalLit σ c) <;> rfl
  · rw [hT, hF, evalLit_negLit]; cases (evalLit σ c) <;> rfl
  · simp [hT]
  · simp [hF]
  · simp
  · rw [hF]; cases (evalLit σ a) <;> rfl
  · rw [hF]; cases (evalLit σ a) <;> rfl
  · intro hOrig hDup lits
    have hv1 := (cond_op_clauses_iff σ vOrig op).mp hOrig
    have hv2 := (cond_op_clauses_iff σ vDup op).mp hDup
    have hEq : σ vDup = evalLit σ (.pos vOrig) := by
      simp only [evalLit_pos]
      exact hv2.trans hv1.symm
    induction lits with
    | nil => rfl
    | cons l rest ih =>
      simp only [List.map_cons, evalLit_substFoldedVar hEq l, ih]

/-- Apply a solver-variable renaming `ρ : PosIdx → PosIdx` across literals, clauses, and graphs. -/
def renameLit (ρ : PosIdx → PosIdx) : DagLit → DagLit
  | .pos v => .pos (ρ v)
  | .neg v => .neg (ρ v)

def renameClause (ρ : PosIdx → PosIdx) (cl : Clause) : Clause :=
  cl.map (renameLit ρ)

def renameCnf (ρ : PosIdx → PosIdx) (cls : List Clause) : List Clause :=
  cls.map (renameClause ρ)

def renameCondOp (ρ : PosIdx → PosIdx) : CondGateOp → CondGateOp
  | .andGate a b => .andGate (renameLit ρ a) (renameLit ρ b)
  | .xorGate x y => .xorGate (renameLit ρ x) (renameLit ρ y)
  | .iteGate c a b => .iteGate (renameLit ρ c) (renameLit ρ a) (renameLit ρ b)

def renameGateDef (ρ : PosIdx → PosIdx) (g : GateDef) : GateDef :=
  { var := ρ g.var, op := renameCondOp ρ g.op }

def renameGraph (ρ : PosIdx → PosIdx) (G : ConditionalGraph) : ConditionalGraph :=
  { inputVars := G.inputVars.map ρ
    gates     := G.gates.map (renameGateDef ρ)
    outputs   := G.outputs.map (renameLit ρ)
    guards    := G.guards.map (renameLit ρ) }

theorem evalLit_renameLit (ρ : PosIdx → PosIdx) (σ : Valuation) (lit : DagLit) :
    evalLit σ (renameLit ρ lit) = evalLit (fun v => σ (ρ v)) lit := by
  cases lit <;> rfl

theorem negLit_renameLit (ρ : PosIdx → PosIdx) (lit : DagLit) :
    renameLit ρ (negLit lit) = negLit (renameLit ρ lit) := by
  cases lit <;> rfl

theorem litVar_renameLit (ρ : PosIdx → PosIdx) (lit : DagLit) :
    litVar (renameLit ρ lit) = ρ (litVar lit) := by
  cases lit <;> rfl

theorem evalClause_renameClause (ρ : PosIdx → PosIdx) (σ : Valuation) (cl : Clause) :
    evalClause σ (renameClause ρ cl) = evalClause (fun v => σ (ρ v)) cl := by
  unfold evalClause renameClause
  induction cl with
  | nil => rfl
  | cons l rest ih => simp [List.map_cons, List.any_cons, evalLit_renameLit, ih]

theorem evalCnf_renameCnf (ρ : PosIdx → PosIdx) (σ : Valuation) (cls : List Clause) :
    evalCnf σ (renameCnf ρ cls) = evalCnf (fun v => σ (ρ v)) cls := by
  unfold evalCnf renameCnf
  induction cls with
  | nil => rfl
  | cons cl rest ih => simp [List.map_cons, List.all_cons, evalClause_renameClause, ih]

theorem condGateClauses_rename (ρ : PosIdx → PosIdx) (v : PosIdx) (op : CondGateOp) :
    condGateClauses (ρ v) (renameCondOp ρ op) = renameCnf ρ (condGateClauses v op) := by
  cases op <;>
    simp only [condGateClauses, renameCondOp, renameCnf, renameClause, List.map_cons, List.map_nil,
      negLit_renameLit] <;>
    rfl

theorem definingStream_renameGraph (ρ : PosIdx → PosIdx) (hxH : ρ .xH = .xH)
    (G : ConditionalGraph) :
    definingStream (renameGraph ρ G) = renameCnf ρ (definingStream G) := by
  unfold definingStream renameGraph
  simp only [buildCondGateClauses_eq_spec, renameCnf, List.map_cons]
  have hTrue : trueUnitClause = renameClause ρ trueUnitClause := by
    simp [trueUnitClause, trueLit, renameClause, renameLit, hxH]
  rw [← hTrue]
  congr 1
  induction G.gates with
  | nil => rfl
  | cons g rest ih =>
    simp only [List.map_cons, buildCondGateClausesSpec, renameGateDef, condGateClauses_rename]
    unfold renameCnf at ih ⊢
    rw [List.map_append, ih]

private def TrieImageEq {α : Type} (ρ : PosIdx → PosIdx) (t tR : IdxTrie α) : Prop :=
  ∀ p : PosIdx, tR.get (ρ p) = t.get p

private theorem trieImageEq_set {α : Type} {ρ : PosIdx → PosIdx}
    (hInj : ∀ u v, ρ u = ρ v → u = v) {t tR : IdxTrie α}
    (hImg : TrieImageEq ρ t tR) (u : PosIdx) (val : α) :
    TrieImageEq ρ (t.set u val) (tR.set (ρ u) val) := by
  intro p
  by_cases hup : u = p
  · subst hup
    rw [IdxTrie.get_set_same, IdxTrie.get_set_same]
  · have hneR : ρ u ≠ ρ p := fun h => hup (hInj u p h)
    rw [IdxTrie.get_set_ne _ _ _ _ hneR, IdxTrie.get_set_ne _ _ _ _ hup]
    exact hImg p

private theorem trieImageEq_initDom {ρ : PosIdx → PosIdx}
    (hxH : ρ .xH = .xH) (hInj : ∀ u v, ρ u = ρ v → u = v) :
    TrieImageEq ρ initDom initDom := by
  intro p
  unfold initDom
  by_cases h : PosIdx.xH = p
  · subst h
    rw [hxH]
  · have hneR : PosIdx.xH ≠ ρ p := by
      intro heq
      apply h
      exact hInj .xH p (hxH.trans heq)
    rw [IdxTrie.get_set_ne _ _ _ _ hneR, IdxTrie.get_set_ne _ _ _ _ h,
        IdxTrie.get_empty, IdxTrie.get_empty]

private theorem trieImageEq_initStrictEnv {ρ : PosIdx → PosIdx}
    (hxH : ρ .xH = .xH) (hInj : ∀ u v, ρ u = ρ v → u = v) :
    TrieImageEq ρ initStrictEnv initStrictEnv := by
  intro p
  unfold initStrictEnv
  by_cases h : PosIdx.xH = p
  · subst h
    rw [hxH]
  · have hneR : PosIdx.xH ≠ ρ p := by
      intro heq
      apply h
      exact hInj .xH p (hxH.trans heq)
    rw [IdxTrie.get_set_ne _ _ _ _ hneR, IdxTrie.get_set_ne _ _ _ _ h,
        IdxTrie.get_empty, IdxTrie.get_empty]

private theorem condOpDefined_rename {ρ : PosIdx → PosIdx} {dom domR : IdxTrie Unit}
    (hImg : TrieImageEq ρ dom domR) (op : CondGateOp) :
    condOpDefined domR (renameCondOp ρ op) = condOpDefined dom op := by
  cases op with
  | andGate a b =>
    simp [condOpDefined, renameCondOp, litVar_renameLit, hImg (litVar a), hImg (litVar b)]
  | xorGate x y =>
    simp [condOpDefined, renameCondOp, litVar_renameLit, hImg (litVar x), hImg (litVar y)]
  | iteGate c a b =>
    simp [condOpDefined, renameCondOp, litVar_renameLit, hImg (litVar c), hImg (litVar a), hImg (litVar b)]

private theorem litsDefined_rename {ρ : PosIdx → PosIdx} {dom domR : IdxTrie Unit}
    (hImg : TrieImageEq ρ dom domR) :
    ∀ (lits : List DagLit),
      litsDefined domR (lits.map (renameLit ρ)) = litsDefined dom lits
  | [] => rfl
  | l :: rest => by
    unfold litsDefined
    simp only [List.map_cons, List.all_cons, litVar_renameLit, hImg (litVar l)]
    exact congrArg ((dom.get (litVar l)).isSome && ·) (litsDefined_rename hImg rest)

private theorem checkInput_rename {ρ : PosIdx → PosIdx} (hInj : ∀ u v, ρ u = ρ v → u = v) :
    ∀ (vs : List PosIdx) (dom? domR? : Option (IdxTrie Unit)),
      (match dom?, domR? with
       | none, none => True
       | some d, some dR => TrieImageEq ρ d dR
       | _, _ => False) →
      let out? := vs.foldl checkInputStep dom?
      let outR? := (vs.map ρ).foldl checkInputStep domR?
      match out?, outR? with
      | none, none => True
      | some d, some dR => TrieImageEq ρ d dR
      | _, _ => False
  | [], dom?, domR?, hrel => hrel
  | v :: rest, none, none, _ => by
    simp only [List.map_cons, List.foldl, checkInputStep, checkInputStep_none_sticky]
  | _ :: _, none, some _, hrel => False.elim hrel
  | _ :: _, some _, none, hrel => False.elim hrel
  | v :: rest, some d, some dR, hImg => by
    simp only [List.map_cons, List.foldl, checkInputStep, hImg v]
    cases d.get v with
    | some u =>
      cases u
      exact checkInput_rename hInj rest none none trivial
    | none =>
      exact checkInput_rename hInj rest (some (d.set v ())) (some (dR.set (ρ v) ()))
        (trieImageEq_set hInj hImg v ())

private theorem checkGate_rename {ρ : PosIdx → PosIdx} (hInj : ∀ u v, ρ u = ρ v → u = v) :
    ∀ (gs : List GateDef) (dom? domR? : Option (IdxTrie Unit)),
      (match dom?, domR? with
       | none, none => True
       | some d, some dR => TrieImageEq ρ d dR
       | _, _ => False) →
      let out? := gs.foldl checkGateStep dom?
      let outR? := (gs.map (renameGateDef ρ)).foldl checkGateStep domR?
      match out?, outR? with
      | none, none => True
      | some d, some dR => TrieImageEq ρ d dR
      | _, _ => False
  | [], dom?, domR?, hrel => hrel
  | _ :: rest, none, none, _ => by
    simp only [List.map_cons, List.foldl, checkGateStep, checkGateStep_none_sticky]
  | _ :: _, none, some _, hrel => False.elim hrel
  | _ :: _, some _, none, hrel => False.elim hrel
  | g :: rest, some d, some dR, hImg => by
    simp only [List.map_cons, List.foldl, checkGateStep, renameGateDef, hImg g.var]
    cases d.get g.var with
    | some u =>
      cases u
      exact checkGate_rename hInj rest none none trivial
    | none =>
      rw [condOpDefined_rename hImg g.op]
      cases condOpDefined d g.op with
      | false => exact checkGate_rename hInj rest none none trivial
      | true =>
        exact checkGate_rename hInj rest (some (d.set g.var ())) (some (dR.set (ρ g.var) ()))
          (trieImageEq_set hInj hImg g.var ())

private theorem readLitStrict_rename {ρ : PosIdx → PosIdx} {env envR : IdxTrie Bool}
    (hImg : TrieImageEq ρ env envR) (lit : DagLit) :
    readLitStrict envR (renameLit ρ lit) = readLitStrict env lit := by
  cases lit with
  | pos v => simp [readLitStrict, renameLit, hImg v]
  | neg v => simp [readLitStrict, renameLit, hImg v]

private theorem evalCondOpStrict_rename {ρ : PosIdx → PosIdx} {env envR : IdxTrie Bool}
    (hImg : TrieImageEq ρ env envR) (op : CondGateOp) :
    evalCondOpStrict envR (renameCondOp ρ op) = evalCondOpStrict env op := by
  cases op <;> simp [evalCondOpStrict, renameCondOp, readLitStrict_rename hImg]

private theorem bindInputsStrict_rename {ρ : PosIdx → PosIdx} (hInj : ∀ u v, ρ u = ρ v → u = v) :
    ∀ (vs : List PosIdx) (bs : List Bool) (env? envR? : Option (IdxTrie Bool)),
      (match env?, envR? with
       | none, none => True
       | some e, some eR => TrieImageEq ρ e eR
       | _, _ => False) →
      let out? := bindInputsStrict vs bs env?
      let outR? := bindInputsStrict (vs.map ρ) bs envR?
      match out?, outR? with
      | none, none => True
      | some e, some eR => TrieImageEq ρ e eR
      | _, _ => False
  | [], [], env?, envR?, hrel => hrel
  | [], _ :: _, _, _, _ => trivial
  | _ :: _, [], _, _, _ => trivial
  | _ :: _, _ :: _, none, none, _ => trivial
  | _ :: _, _ :: _, none, some _, hrel => False.elim hrel
  | _ :: _, _ :: _, some _, none, hrel => False.elim hrel
  | v :: vs, b :: bs, some e, some eR, hImg => by
    simp only [List.map_cons, bindInputsStrict, hImg v]
    cases e.get v with
    | some _ => trivial
    | none =>
      exact bindInputsStrict_rename hInj vs bs (some (e.set v b)) (some (eR.set (ρ v) b))
        (trieImageEq_set hInj hImg v b)

private theorem evalGateStepStrict_none_sticky :
    ∀ (gs : List GateDef), gs.foldl evalGateStepStrict none = none
  | [] => rfl
  | _ :: rest => evalGateStepStrict_none_sticky rest

private theorem evalGatesStrict_rename {ρ : PosIdx → PosIdx} (hInj : ∀ u v, ρ u = ρ v → u = v) :
    ∀ (gs : List GateDef) (env? envR? : Option (IdxTrie Bool)),
      (match env?, envR? with
       | none, none => True
       | some e, some eR => TrieImageEq ρ e eR
       | _, _ => False) →
      let out? := gs.foldl evalGateStepStrict env?
      let outR? := (gs.map (renameGateDef ρ)).foldl evalGateStepStrict envR?
      match out?, outR? with
      | none, none => True
      | some e, some eR => TrieImageEq ρ e eR
      | _, _ => False
  | [], env?, envR?, hrel => hrel
  | _ :: rest, none, none, _ => by
    simp only [List.map_cons, List.foldl, evalGateStepStrict, evalGateStepStrict_none_sticky]
  | _ :: _, none, some _, hrel => False.elim hrel
  | _ :: _, some _, none, hrel => False.elim hrel
  | g :: rest, some e, some eR, hImg => by
    simp only [List.map_cons, List.foldl, evalGateStepStrict, renameGateDef, hImg g.var]
    cases e.get g.var with
    | some _ => exact evalGatesStrict_rename hInj rest none none trivial
    | none =>
      rw [evalCondOpStrict_rename hImg g.op]
      cases evalCondOpStrict e g.op with
      | none => exact evalGatesStrict_rename hInj rest none none trivial
      | some val =>
        exact evalGatesStrict_rename hInj rest (some (e.set g.var val))
          (some (eR.set (ρ g.var) val)) (trieImageEq_set hInj hImg g.var val)

private theorem evalLitsStrict_rename {ρ : PosIdx → PosIdx} {env envR : IdxTrie Bool}
    (hImg : TrieImageEq ρ env envR) :
    ∀ (lits : List DagLit),
      evalLitsStrict envR (lits.map (renameLit ρ)) = evalLitsStrict env lits
  | [] => rfl
  | l :: rest => by
    simp [evalLitsStrict, readLitStrict_rename hImg l, evalLitsStrict_rename hImg rest]

/-- Reversing clause order and reversing literal order within every clause (harmless reordering). -/
def reverseStreamAndClauses (cls : List Clause) : List Clause :=
  (cls.map List.reverse).reverse

theorem evalCnf_reverseStreamAndClauses (σ : Valuation) (cls : List Clause) :
    evalCnf σ (reverseStreamAndClauses cls) = evalCnf σ cls := by
  unfold reverseStreamAndClauses
  rw [evalCnf_reverse]
  unfold evalCnf
  induction cls with
  | nil => rfl
  | cons cl rest ih => simp [List.map_cons, List.all_cons, evalClause_reverse, ih]

/-- Registered theorem 5: Harmless clause/literal reordering preserves CNF evaluation for all
    valuations, and any injective non-`.xH` variable renaming `ρ : PosIdx → PosIdx` (`ρ .xH = .xH`)
    preserves `validConditionalGraph`, `evalOutputsStrict`, `evalGuardsStrict`,
    `evalAssumptionsStrict`, and pullback CNF satisfaction across arbitrary noncontiguous IDs. -/
theorem reorder_and_renaming_preserve_semantics
    (n w : Nat) (G : ConditionalGraph) (assumptions : List DagLit)
    (ρ : PosIdx → PosIdx) (hxH : ρ .xH = .xH) (hInj : ∀ u v, ρ u = ρ v → u = v) :
    (∀ (σ : Valuation),
      evalCnf σ (reverseStreamAndClauses (definingStream G)) = evalCnf σ (definingStream G)) ∧
    validConditionalGraph n w (renameGraph ρ G) = validConditionalGraph n w G ∧
    (∀ (inputs : BitVec n),
      evalOutputsStrict w (renameGraph ρ G) inputs = evalOutputsStrict w G inputs ∧
      evalGuardsStrict (renameGraph ρ G) inputs = evalGuardsStrict G inputs ∧
      evalAssumptionsStrict (renameGraph ρ G) inputs (assumptions.map (renameLit ρ)) =
        evalAssumptionsStrict G inputs assumptions) ∧
    (∀ (σ : Valuation),
      evalCnf σ (definingStream (renameGraph ρ G)) =
        evalCnf (fun v => σ (ρ v)) (definingStream G)) := by
  refine ⟨fun σ => evalCnf_reverseStreamAndClauses σ (definingStream G), ?_, ?_, ?_⟩
  · unfold validConditionalGraph graphDomain renameGraph
    simp only [List.length_map]
    have hInRel := checkInput_rename hInj G.inputVars (some initDom) (some initDom)
      (trieImageEq_initDom hxH hInj)
    have hDomRel := checkGate_rename hInj G.gates
      (G.inputVars.foldl checkInputStep (some initDom))
      ((G.inputVars.map ρ).foldl checkInputStep (some initDom)) hInRel
    dsimp only at hDomRel ⊢
    cases hD : G.gates.foldl checkGateStep (G.inputVars.foldl checkInputStep (some initDom)) with
    | none =>
      rw [hD] at hDomRel
      cases hDR : (G.gates.map (renameGateDef ρ)).foldl checkGateStep
          ((G.inputVars.map ρ).foldl checkInputStep (some initDom)) with
      | none => rfl
      | some _ => rw [hDR] at hDomRel; exact False.elim hDomRel
    | some d =>
      rw [hD] at hDomRel
      cases hDR : (G.gates.map (renameGateDef ρ)).foldl checkGateStep
          ((G.inputVars.map ρ).foldl checkInputStep (some initDom)) with
      | none => rw [hDR] at hDomRel; exact False.elim hDomRel
      | some dR =>
        rw [hDR] at hDomRel
        dsimp only at hDomRel ⊢
        rw [litsDefined_rename hDomRel G.outputs, litsDefined_rename hDomRel G.guards]
  · intro inputs
    have hBindRel := bindInputsStrict_rename hInj G.inputVars (bvToBoolList inputs)
      (some initStrictEnv) (some initStrictEnv) (trieImageEq_initStrictEnv hxH hInj)
    have hEvalRel := evalGatesStrict_rename hInj G.gates
      (bindInputsStrict G.inputVars (bvToBoolList inputs) (some initStrictEnv))
      (bindInputsStrict (G.inputVars.map ρ) (bvToBoolList inputs) (some initStrictEnv))
      hBindRel
    dsimp only at hEvalRel
    have hGraphPair :
        match evalGraphStrict G inputs, evalGraphStrict (renameGraph ρ G) inputs with
        | none, none => True
        | some e, some eR => TrieImageEq ρ e eR
        | _, _ => False := hEvalRel
    cases hE : evalGraphStrict G inputs with
    | none =>
      rw [hE] at hGraphPair
      cases hER : evalGraphStrict (renameGraph ρ G) inputs with
      | none =>
        refine ⟨?_, ?_, ?_⟩
        · unfold evalOutputsStrict; rw [hE, hER]; simp [renameGraph]
        · unfold evalGuardsStrict; rw [hE, hER]
        · unfold evalAssumptionsStrict; rw [hE, hER]
      | some _ => rw [hER] at hGraphPair; exact False.elim hGraphPair
    | some e =>
      rw [hE] at hGraphPair
      cases hER : evalGraphStrict (renameGraph ρ G) inputs with
      | none => rw [hER] at hGraphPair; exact False.elim hGraphPair
      | some eR =>
        rw [hER] at hGraphPair
        dsimp only at hGraphPair
        refine ⟨?_, ?_, ?_⟩
        · unfold evalOutputsStrict
          rw [hE, hER]
          dsimp only
          have hlen : (renameGraph ρ G).outputs.length = G.outputs.length := by simp [renameGraph]
          rw [hlen]
          have hout : evalLitsStrict eR (renameGraph ρ G).outputs = evalLitsStrict e G.outputs :=
            evalLitsStrict_rename hGraphPair G.outputs
          rw [hout]
        · unfold evalGuardsStrict
          rw [hE, hER]
          dsimp only
          exact evalLitsStrict_rename hGraphPair G.guards
        · unfold evalAssumptionsStrict
          rw [hE, hER]
          dsimp only
          rw [evalLitsStrict_rename hGraphPair assumptions]
  · intro σ
    rw [definingStream_renameGraph ρ hxH G, evalCnf_renameCnf]

/-! ## 5. Malformed-graph rejection before default repair and live observable `ITE` predicate -/

/-- Check whether `G` contains at least one non-degenerate `.iteGate c a b` (`c ∉ {+1, -1}`,
    `a ≠ b`) whose output variable syntactically reaches at least one requested output or guard. -/
def gateOperands : CondGateOp → List DagLit
  | .andGate a b => [a, b]
  | .xorGate x y => [x, y]
  | .iteGate c a b => [c, a, b]

def reachableVarsFromObservables (G : ConditionalGraph) : IdxTrie Unit :=
  let seed := (G.outputs ++ G.guards).foldl (init := (IdxTrie.empty : IdxTrie Unit))
    fun acc lit => acc.set (litVar lit) ()
  G.gates.foldr (init := seed) fun g acc =>
    if (acc.get g.var).isSome then
      (gateOperands g.op).foldl (fun m lit => m.set (litVar lit) ()) acc
    else
      acc

def isNonDegenerateIte : CondGateOp → Bool
  | .iteGate c a b => (c != trueLit) && (c != falseLit) && (a != b)
  | _ => false

def hasLiveObservableIte (G : ConditionalGraph) : Bool :=
  let reach := reachableVarsFromObservables G
  G.gates.any (fun g => isNonDegenerateIte g.op && (reach.get g.var).isSome)

/-- Representative malformed graphs covering:
    1. Conflicting / aliased input variable mapping (`[v, v]`),
    2. Input overriding fixed true variable `.xH` (`[.xH]`),
    3. Gate redefining an input variable (`var = v`),
    4. Forward gate reference (`var = u` referencing later gate `var = wVar`),
    5. Incomplete requested outputs (1 literal supplied when `w = 2` requested), and
    6. Dangling output literal referencing an undefined noncontiguous gap variable `wVar`. -/
def malformedAliasedInputsGraph (v : PosIdx) : ConditionalGraph :=
  { inputVars := [v, v], gates := [], outputs := [.pos v], guards := [] }

def malformedTrueInputGraph : ConditionalGraph :=
  { inputVars := [.xH], gates := [], outputs := [.pos .xH], guards := [] }

def malformedGateRedefinesInputGraph (v : PosIdx) : ConditionalGraph :=
  { inputVars := [v]
    gates     := [{ var := v, op := .andGate (.pos v) trueLit }]
    outputs   := [.pos v]
    guards    := [] }

def malformedForwardRefGraph (v u wVar : PosIdx) : ConditionalGraph :=
  { inputVars := [v]
    gates     := [ { var := u, op := .iteGate (.pos v) (.pos wVar) falseLit },
                   { var := wVar, op := .andGate (.pos v) trueLit } ]
    outputs   := [.pos u]
    guards    := [] }

def malformedIncompleteOutputsGraph (v : PosIdx) : ConditionalGraph :=
  { inputVars := [v], gates := [], outputs := [.pos v], guards := [] }

def malformedUndefinedGapOutputGraph (v wVar : PosIdx) : ConditionalGraph :=
  { inputVars := [v], gates := [], outputs := [.pos wVar], guards := [] }

/-- Registered theorem 6: Conflicting/aliased input maps, `.xH` overrides, gate/input conflicts,
    forward references, incomplete requested output widths, and undefined noncontiguous gap
    literals are all rejected by `validConditionalGraph` (`false`) and return `none` under strict
    evaluation without default-`false` repair. -/
theorem malformed_conditional_graphs_rejected_without_default_repair
    (v u wVar : PosIdx)
    (hv1 : PosIdx.xH ≠ v) (hu1 : PosIdx.xH ≠ u) (hw1 : PosIdx.xH ≠ wVar)
    (hvu : v ≠ u) (hvw : v ≠ wVar) (_huw : u ≠ wVar)
    (b1 : BitVec 1) (b2 : BitVec 2) :
    validConditionalGraph 2 1 (malformedAliasedInputsGraph v) = false ∧
    evalGraphStrict (malformedAliasedInputsGraph v) b2 = none ∧
    validConditionalGraph 1 1 malformedTrueInputGraph = false ∧
    evalGraphStrict malformedTrueInputGraph b1 = none ∧
    validConditionalGraph 1 1 (malformedGateRedefinesInputGraph v) = false ∧
    evalGraphStrict (malformedGateRedefinesInputGraph v) b1 = none ∧
    validConditionalGraph 1 1 (malformedForwardRefGraph v u wVar) = false ∧
    evalGraphStrict (malformedForwardRefGraph v u wVar) b1 = none ∧
    validConditionalGraph 1 2 (malformedIncompleteOutputsGraph v) = false ∧
    evalOutputsStrict 2 (malformedIncompleteOutputsGraph v) b1 = none ∧
    validConditionalGraph 1 1 (malformedUndefinedGapOutputGraph v wVar) = false ∧
    evalOutputsStrict 1 (malformedUndefinedGapOutputGraph v wVar) b1 = none := by
  have hvDomNone : initDom.get v = none := by
    unfold initDom; rw [IdxTrie.get_set_ne _ _ _ _ hv1, IdxTrie.get_empty]
  have hvEnvNone : initStrictEnv.get v = none := by
    unfold initStrictEnv; rw [IdxTrie.get_set_ne _ _ _ _ hv1, IdxTrie.get_empty]
  have huDomAfterV : (initDom.set v ()).get u = none := by
    rw [IdxTrie.get_set_ne _ _ _ _ hvu]; unfold initDom
    rw [IdxTrie.get_set_ne _ _ _ _ hu1, IdxTrie.get_empty]
  have hwDomAfterV : (initDom.set v ()).get wVar = none := by
    rw [IdxTrie.get_set_ne _ _ _ _ hvw]; unfold initDom
    rw [IdxTrie.get_set_ne _ _ _ _ hw1, IdxTrie.get_empty]
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · simp [validConditionalGraph, graphDomain, malformedAliasedInputsGraph,
      checkInputStep, hvDomNone, IdxTrie.get_set_same]
  · simp [evalGraphStrict, malformedAliasedInputsGraph, bvToBoolList, List.range_succ,
      bindInputsStrict, hvEnvNone, IdxTrie.get_set_same]
  · simp [validConditionalGraph, graphDomain, malformedTrueInputGraph,
      checkInputStep, initDom, IdxTrie.get_set_same]
  · simp [evalGraphStrict, malformedTrueInputGraph, bvToBoolList,
      bindInputsStrict, initStrictEnv, IdxTrie.get_set_same]
  · simp [validConditionalGraph, graphDomain, malformedGateRedefinesInputGraph,
      checkInputStep, checkGateStep, hvDomNone, IdxTrie.get_set_same]
  · simp [evalGraphStrict, malformedGateRedefinesInputGraph, bvToBoolList,
      bindInputsStrict, evalGateStepStrict, hvEnvNone, IdxTrie.get_set_same]
  · simp [validConditionalGraph, graphDomain, malformedForwardRefGraph,
      checkInputStep, checkGateStep, hvDomNone, huDomAfterV, condOpDefined, litVar, hwDomAfterV]
  · have huEnvAfterV : ∀ b, (initStrictEnv.set v b).get u = none := by
      intro b; rw [IdxTrie.get_set_ne _ _ _ _ hvu]; unfold initStrictEnv
      rw [IdxTrie.get_set_ne _ _ _ _ hu1, IdxTrie.get_empty]
    have hwEnvAfterV : ∀ b, (initStrictEnv.set v b).get wVar = none := by
      intro b; rw [IdxTrie.get_set_ne _ _ _ _ hvw]; unfold initStrictEnv
      rw [IdxTrie.get_set_ne _ _ _ _ hw1, IdxTrie.get_empty]
    simp [evalGraphStrict, malformedForwardRefGraph, bvToBoolList,
      bindInputsStrict, evalGateStepStrict, hvEnvNone, huEnvAfterV, evalCondOpStrict,
      readLitStrict, IdxTrie.get_set_same, hwEnvAfterV]
  · simp [validConditionalGraph, malformedIncompleteOutputsGraph]
  · simp [evalOutputsStrict, malformedIncompleteOutputsGraph]
  · simp [validConditionalGraph, graphDomain, malformedUndefinedGapOutputGraph,
      checkInputStep, hvDomNone, litsDefined, litVar, hwDomAfterV]
  · have hwEnvAfterV : ∀ b, (initStrictEnv.set v b).get wVar = none := by
      intro b; rw [IdxTrie.get_set_ne _ _ _ _ hvw]; unfold initStrictEnv
      rw [IdxTrie.get_set_ne _ _ _ _ hw1, IdxTrie.get_empty]
    simp [evalOutputsStrict, evalGraphStrict, malformedUndefinedGapOutputGraph, bvToBoolList,
      bindInputsStrict, hvEnvNone, evalLitsStrict, readLitStrict, hwEnvAfterV]

end ConditionalGates
