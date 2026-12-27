import CycleEncoding
import ExportedBridge
import CycleGraphEquiv

/-!
# Kernel-Checked Semantics of the Reconstructed Eager Solver Clauses (Q178)

Extends the landed Q114 (`CycleEncoding`, `ExportedBridge`) and Q140 (`CycleGraphEquiv`) proofs by
one precise step inside the Lean 4.36.0 kernel under `foundational-v1` (zero `bv_decide`,
`native_decide`, or `sorry`), connecting the reconstructed eager Tseitin clause stream of Q117
(`2,515` clauses: `1` fixed true-literal unit clause + `2,514` gate-definition clauses + `0` extra
assertions) to Boolean gate-graph evaluation across all `2^65` input assignments and to the unique
`witness62` bijection on admitted assignments:

1. Distinguishes the fixed true-literal unit clause (`trueClause = [+1]`), gate-definition clauses
   (`gateClauses`, matching `Blaster::and_clauses` and `Blaster::xor_clauses` in
   `lib/src/bmc/bits.rs:845-855` and `clause_lines` in Q117's `verify_certificate.py` for the
   AND/XOR gate kinds of the two saved graphs; `.iteGate` is out of scope and explicitly rejected),
   extra assertions (`extraClauses`), and the four signed condition literals asserted upon
   admission (`admittedStream`).
2. Proves the general theorem `eager_clauses_characterize_graph`: for any gate graph and ordered
   `InputLayout` passing `validEagerGraphLayout` (checking ordered input mapping, `.constTrue` and
   `xor` positive-operand polarity, strict topological operand references, and definedness of all
   output, condition, and extra-clause literals), and for **every** 65-bit assignment
   `(c : BitVec 62, p : BitVec 2, r : BitVec 1)` (admitted or rejected):
   - A satisfying extension `σ : PosIdx → Bool` to all gate variables exists (when
     `extraClauses = []`, unconditionally for all `2^65` tuples including rejected tuples), and
   - **Every** valuation `σ : PosIdx → Bool` extending `(c, p, r)` that satisfies `trueClause` and
     `gateClauses` agrees with `evalDag` on all four signed condition literals, all 64 output
     literals (`evalWord64Val`), and Q117's 64-bit sign/zero-extended `partsBits64` vectors.
3. Instantiates the general theorem on both saved requests (`offset = 0` direct and
   `offset = i64::MAX` zero-origin fallback), sharing checked mathematics across the identical
   reconstructed 2,515-clause formula while preserving distinct request/branch bindings, proving
   satisfiability on rejected tuples (`p = 3` and wrapping edge tuple `(cFirst, 0, 0)`) vs
   unsatisfiability under admission, and connecting admitted valuations to `witness62 x` without
   assuming the conclusion as a premise.
4. Proves explicit semantic-witness negative and positive controls for:
   - Changing a clause so an intended valuation is excluded (`excludedGate670Formula` at `(1, 1, 0)`
     while all five boundary anchors `MIN, -1, 0, 1, MAX` still pass),
   - Weakening an output gate definition so an inconsistent observable 64-bit word is allowed
     (`weakenedGate670Formula` at `(1, 1, 1)` producing `11 ≠ 9` while preserving all `2^65`
     intended valuations and all five boundary anchors),
   - Weakening a condition gate definition so a rejected `p = 3` tuple is wrongly admitted
     (`weakenedGate368Formula` at `(0, 3, 0)`),
   - Omitting the fixed true literal (`1 0`), omitting an admission condition, adding/restoring an
     extra assertion, reordering equivalent clauses, and restoring/transforming the graph.
-/

namespace GateClauseEquiv

open CycleEncoding ExportedBridge CycleGraphEquiv

set_option maxRecDepth 32768
set_option maxHeartbeats 800000

/-! ## 1. Propositional literals, clauses, valuations, and distinguished formula components -/

/-- Arbitrary total Boolean solver valuation on positive variable numbers `1, 2, ...`. -/
abbrev Valuation := PosIdx → Bool

/-- Disjunctive propositional clause (`l₁ ∨ l₂ ∨ ... ∨ lₖ`, terminated by `0` in DIMACS). -/
abbrev Clause := List DagLit

def negLit : DagLit → DagLit
  | .pos v => .neg v
  | .neg v => .pos v

def isPosLit : DagLit → Bool
  | .pos _ => true
  | .neg _ => false

def evalLit (σ : Valuation) : DagLit → Bool
  | .pos v => σ v
  | .neg v => !(σ v)

@[simp] theorem evalLit_pos (σ : Valuation) (v : PosIdx) : evalLit σ (.pos v) = σ v := rfl
@[simp] theorem evalLit_neg (σ : Valuation) (v : PosIdx) : evalLit σ (.neg v) = !(σ v) := rfl

theorem evalLit_negLit (σ : Valuation) (lit : DagLit) :
    evalLit σ (negLit lit) = !(evalLit σ lit) := by
  cases lit <;> simp [negLit]

theorem litVar_negLit (lit : DagLit) : litVar (negLit lit) = litVar lit := by
  cases lit <;> rfl

theorem evalLit_trie (pt : PosTrie) (lit : DagLit) :
    evalLit (PosTrie.get pt) lit = readLit pt lit := by
  cases lit <;> rfl

theorem all_evalLit_trie (pt : PosTrie) (ls : List DagLit) :
    ls.all (evalLit (PosTrie.get pt)) = ls.all (readLit pt) := by
  induction ls with
  | nil => rfl
  | cons l rest ih => simp only [List.all_cons, evalLit_trie, ih]

def evalClause (σ : Valuation) (cl : Clause) : Bool :=
  cl.any (evalLit σ)

def evalCnf (σ : Valuation) (cls : List Clause) : Bool :=
  cls.all (evalClause σ)

theorem evalClause_append (σ : Valuation) (c1 c2 : Clause) :
    evalClause σ (c1 ++ c2) = (evalClause σ c1 || evalClause σ c2) := by
  unfold evalClause
  induction c1 with
  | nil => simp
  | cons l rest ih => simp [List.cons_append, List.any_cons, ih, Bool.or_assoc]

theorem evalCnf_append (σ : Valuation) (xs ys : List Clause) :
    evalCnf σ (xs ++ ys) = (evalCnf σ xs && evalCnf σ ys) := by
  unfold evalCnf
  induction xs with
  | nil => simp
  | cons cl rest ih => simp [List.cons_append, List.all_cons, ih, Bool.and_assoc]

theorem evalClause_reverse (σ : Valuation) (cl : Clause) :
    evalClause σ cl.reverse = evalClause σ cl := by
  induction cl with
  | nil => rfl
  | cons l rest ih =>
    simp only [List.reverse_cons, evalClause_append, ih]
    unfold evalClause
    simp [List.any_cons, Bool.or_comm]

theorem evalCnf_reverse (σ : Valuation) (cls : List Clause) :
    evalCnf σ cls.reverse = evalCnf σ cls := by
  induction cls with
  | nil => rfl
  | cons cl rest ih =>
    simp only [List.reverse_cons, evalCnf_append, ih]
    unfold evalCnf
    simp [List.all_cons, Bool.and_comm]

def evalWord64Val (σ : Valuation) (wordLits : List DagLit) : BitVec 64 :=
  let acc := wordLits.foldr (init := (0 : Nat)) fun lit hi =>
    hi * 2 + (if evalLit σ lit then 1 else 0)
  BitVec.ofNat 64 acc

theorem packBoolList_map_evalLit (σ : Valuation) (lits : List DagLit) :
    packBoolList (lits.map (evalLit σ)) =
      lits.foldr (init := 0) (fun lit hi => hi * 2 + (if evalLit σ lit then 1 else 0)) := by
  induction lits with
  | nil => rfl
  | cons lit rest ih =>
    simp only [packBoolList, List.map_cons, List.foldr_cons]
    unfold packBoolList at ih
    rw [ih]

theorem evalWord64Val_eq_packBoolList (σ : Valuation) (lits : List DagLit) :
    evalWord64Val σ lits = BitVec.ofNat 64 (packBoolList (lits.map (evalLit σ))) := by
  unfold evalWord64Val
  rw [packBoolList_map_evalLit]

theorem evalCnf_cons (σ : Valuation) (cl : Clause) (cls : List Clause) :
    evalCnf σ (cl :: cls) = (evalClause σ cl && evalCnf σ cls) := rfl

theorem evalWord64Val_trie (pt : PosTrie) (lits : List DagLit) :
    evalWord64Val (PosTrie.get pt) lits = evalWord64 pt lits := by
  unfold evalWord64Val evalWord64
  simp only [evalLit_trie]

theorem evalWord64Val_congr {σ₁ σ₂ : Valuation} {lits : List DagLit}
    (h : lits.map (evalLit σ₁) = lits.map (evalLit σ₂)) :
    evalWord64Val σ₁ lits = evalWord64Val σ₂ lits := by
  rw [evalWord64Val_eq_packBoolList, evalWord64Val_eq_packBoolList, h]

/-- Exact Tseitin gate-definition clause templates emitted eagerly by `Blaster`
    (`lib/src/bmc/bits.rs:845-855`) and reconstructed by Q117's `verify_certificate.py`
    for the AND and XOR gate kinds used by the two saved circuits. Unsupported gate kinds
    (`.unused`, `.constTrue` after slot `1`, `.iteGate`) emit no clauses here and are explicitly
    rejected by `checkEagerStep`. -/
def gateDefClauses (v : PosIdx) : GateOp → List Clause
  | .unused => []
  | .constTrue => []
  | .input _ => []
  | .andGate a b =>
    [ [.neg v, a],
      [.neg v, b],
      [.pos v, negLit a, negLit b] ]
  | .xorGate x y =>
    [ [.neg v, x, y],
      [.neg v, negLit x, negLit y],
      [.pos v, negLit x, y],
      [.pos v, x, negLit y] ]
  | .iteGate _ _ _ => []

theorem true_unit_clause_iff (σ : Valuation) :
    evalClause σ [.pos .xH] = true ↔ σ .xH = true := by
  simp [evalClause]

theorem and_clauses_iff (σ : Valuation) (v : PosIdx) (a b : DagLit) :
    evalCnf σ (gateDefClauses v (.andGate a b)) = true ↔
      σ v = (evalLit σ a && evalLit σ b) := by
  simp only [gateDefClauses, evalCnf, evalClause, List.all_cons, List.all_nil,
    List.any_cons, List.any_nil, evalLit_negLit, evalLit_pos, evalLit_neg]
  cases (σ v) <;> cases (evalLit σ a) <;> cases (evalLit σ b) <;> decide

theorem xor_clauses_iff (σ : Valuation) (v : PosIdx) (x y : DagLit) :
    evalCnf σ (gateDefClauses v (.xorGate x y)) = true ↔
      σ v = xor (evalLit σ x) (evalLit σ y) := by
  simp only [gateDefClauses, evalCnf, evalClause, List.all_cons, List.all_nil,
    List.any_cons, List.any_nil, evalLit_negLit, evalLit_pos, evalLit_neg]
  cases (σ v) <;> cases (evalLit σ x) <;> cases (evalLit σ y) <;> decide

/-- Registered theorem 1: Two-way soundness and completeness of the fixed true-literal unit clause
    and the `Blaster` AND/XOR gate-definition clause templates used by the two saved circuits. -/
theorem gate_clause_templates_sound_and_complete
    (σ : Valuation) (v : PosIdx) (a b : DagLit) :
    (evalClause σ [.pos .xH] = true ↔ σ .xH = true) ∧
    (evalCnf σ (gateDefClauses v (.andGate a b)) = true ↔
      σ v = (evalLit σ a && evalLit σ b)) ∧
    (evalCnf σ (gateDefClauses v (.xorGate a b)) = true ↔
      σ v = xor (evalLit σ a) (evalLit σ b)) :=
  ⟨true_unit_clause_iff σ, and_clauses_iff σ v a b, xor_clauses_iff σ v a b⟩

/-- Reconstructed eager formula separating:
    1. `trueClause`: the fixed true-literal unit clause (`1 0`),
    2. `gateClauses`: the Tseitin gate definitions for variables `2..maxVar`, and
    3. `extraClauses`: any extra solver assertions (`circuit.extraClauses`, `[]` on saved graphs). -/
structure EagerFormula where
  trueClause   : Clause
  gateClauses  : List Clause
  extraClauses : List Clause
  deriving Repr, DecidableEq

def EagerFormula.stream (F : EagerFormula) : List Clause :=
  F.trueClause :: (F.gateClauses ++ F.extraClauses)

def evalTrueClause (σ : Valuation) (F : EagerFormula) : Bool :=
  evalClause σ F.trueClause

def evalGateDefs (σ : Valuation) (F : EagerFormula) : Bool :=
  evalCnf σ F.gateClauses

def evalExtraAssertions (σ : Valuation) (F : EagerFormula) : Bool :=
  evalCnf σ F.extraClauses

def evalEagerFormula (σ : Valuation) (F : EagerFormula) : Bool :=
  evalTrueClause σ F && evalGateDefs σ F && evalExtraAssertions σ F

/-- Admission additionally asserts the signed condition literals as unit clauses. -/
def condUnitClauses (condLits : List DagLit) : List Clause :=
  condLits.map (fun lit => [lit])

def admittedStream (F : EagerFormula) (condLits : List DagLit) : List Clause :=
  F.stream ++ condUnitClauses condLits

def evalAdmittedFormula (σ : Valuation) (F : EagerFormula) (condLits : List DagLit) : Bool :=
  evalEagerFormula σ F && condLits.all (evalLit σ)

theorem evalCnf_condUnitClauses (σ : Valuation) (condLits : List DagLit) :
    evalCnf σ (condUnitClauses condLits) = condLits.all (evalLit σ) := by
  unfold condUnitClauses evalCnf evalClause
  induction condLits with
  | nil => rfl
  | cons l rest ih => simp [List.map_cons, List.all_cons, List.any_cons, List.any_nil, ih]

theorem evalCnf_stream_eq_evalEagerFormula (σ : Valuation) (F : EagerFormula) :
    evalCnf σ F.stream = evalEagerFormula σ F := by
  unfold EagerFormula.stream evalEagerFormula evalTrueClause evalGateDefs evalExtraAssertions
  rw [evalCnf_cons, evalCnf_append, Bool.and_assoc]

/-- Registered theorem 2: Exact decomposition of `F.stream` into fixed true literal, gate
    definitions, and extra assertions, and of `admittedStream F condLits` into `evalEagerFormula`
    conjoined with the signed condition literals. -/
theorem eager_formula_components_and_admission_split
    (σ : Valuation) (F : EagerFormula) (condLits : List DagLit) :
    evalCnf σ F.stream = (evalTrueClause σ F && evalGateDefs σ F && evalExtraAssertions σ F) ∧
    evalCnf σ (admittedStream F condLits) = (evalEagerFormula σ F && condLits.all (evalLit σ)) := by
  refine ⟨evalCnf_stream_eq_evalEagerFormula σ F, ?_⟩
  unfold admittedStream
  rw [evalCnf_append, evalCnf_stream_eq_evalEagerFormula, evalCnf_condUnitClauses]

def buildGateClausesSpec : List GateOp → PosIdx → List Clause
  | [], _ => []
  | op :: rest, idx => gateDefClauses idx op ++ buildGateClausesSpec rest (PosIdx.succ idx)

def buildGateClausesAux : List GateOp → PosIdx → List Clause → List Clause
  | [], _, accRev => accRev.reverse
  | op :: rest, idx, accRev =>
    buildGateClausesAux rest (PosIdx.succ idx) ((gateDefClauses idx op).reverse ++ accRev)

def buildGateClauses (opsFrom2 : List GateOp) : List Clause :=
  buildGateClausesAux opsFrom2 (PosIdx.succ .xH) []

private theorem buildGateClausesAux_eq (ops : List GateOp) (idx : PosIdx) (accRev : List Clause) :
    buildGateClausesAux ops idx accRev = accRev.reverse ++ buildGateClausesSpec ops idx := by
  induction ops generalizing idx accRev with
  | nil => simp [buildGateClausesAux, buildGateClausesSpec]
  | cons op rest ih =>
    simp only [buildGateClausesAux, buildGateClausesSpec, ih, List.reverse_append,
      List.reverse_reverse, List.append_assoc]

theorem buildGateClauses_eq_spec (opsFrom2 : List GateOp) :
    buildGateClauses opsFrom2 = buildGateClausesSpec opsFrom2 (PosIdx.succ .xH) := by
  unfold buildGateClauses
  simpa using buildGateClausesAux_eq opsFrom2 (PosIdx.succ .xH) []

/-- Reconstruct the eager clause formula from a gate list (`defs[0] = .unused`,
    `defs[1] = .constTrue`, `defs[2..]` = variables `2..maxVar`) and `extraClauses`. -/
def reconstructEagerFormula (defs : List GateOp) (extraClauses : List Clause := []) : EagerFormula :=
  { trueClause   := [.pos .xH]
    gateClauses  := buildGateClauses (defs.drop 2)
    extraClauses := extraClauses }

/-! ## 2. Ordered input layout, polarity, topological layout check, and `partsBits64` -/

/-- Explicit solver-variable layout for the 62 signed cycle bits, 2 unsigned position bits, and
    1 unsigned unit bit (matching Q117's `circuit.inputs`). -/
structure InputLayout where
  cycleVars : List PosIdx
  posVars   : List PosIdx
  unitVars  : List PosIdx
  deriving Repr, DecidableEq

def InputLayout.allVars (L : InputLayout) : List PosIdx :=
  L.cycleVars ++ L.posVars ++ L.unitVars

/-- Direct binding of a solver valuation `σ : PosIdx → Bool` to `(c, p, r)` at the solver variable
    numbers specified by `L`, stated directly in terms of `BitVec.getLsbD` without `evalDag`. -/
def ValuationBindsInputs (L : InputLayout) (σ : Valuation)
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : Prop :=
  L.cycleVars.map σ = (List.range 62).map (fun i => c.getLsbD i) ∧
  L.posVars.map σ = [p.getLsbD 0, p.getLsbD 1] ∧
  L.unitVars.map σ = [r.getLsbD 0]

/-- 64-bit sign/zero-extended input literal lists matching Q117's `circuit.partsBits64`
    (where `-1` = `.neg .xH` represents constant `FALSE` under `trueClause = [+1]`). -/
def InputLayout.cyclesParts64 (L : InputLayout) : List DagLit :=
  let pos := L.cycleVars.map DagLit.pos
  match pos.getLast? with
  | some msb => pos ++ List.replicate (64 - pos.length) msb
  | none => []

def InputLayout.posParts64 (L : InputLayout) : List DagLit :=
  L.posVars.map DagLit.pos ++ List.replicate (64 - L.posVars.length) (.neg .xH)

def InputLayout.unitParts64 (L : InputLayout) : List DagLit :=
  L.unitVars.map DagLit.pos ++ List.replicate (64 - L.unitVars.length) (.neg .xH)

def buildInputMap (vars : List PosIdx) : IdxTrie PosIdx :=
  (vars.foldl (init := (PosIdx.xH, IdxTrie.empty)) fun (bp, acc) v =>
    (PosIdx.succ bp, acc.set bp v)).2

def noDupPosIdx (xs : List PosIdx) : Bool :=
  (xs.foldl (init := (true, (IdxTrie.empty : IdxTrie Unit))) fun (ok, seen) v =>
    if ok && (seen.get v).isNone then (true, seen.set v ()) else (false, seen)).1

def checkEagerStep (inputMap : IdxTrie PosIdx)
    (state : Option (PosIdx × IdxTrie Unit × IdxTrie Unit)) (op : GateOp) :
    Option (PosIdx × IdxTrie Unit × IdxTrie Unit) :=
  match state with
  | none => none
  | some (idx, defDom, seenIn) =>
    match op with
    | .unused => none
    | .constTrue => none
    | .input bp =>
      if inputMap.get bp == some idx then
        some (PosIdx.succ idx, defDom.set idx (), seenIn.set bp ())
      else none
    | .andGate a b =>
      match defDom.get (litVar a), defDom.get (litVar b) with
      | some (), some () => some (PosIdx.succ idx, defDom.set idx (), seenIn)
      | _, _ => none
    | .xorGate x y =>
      if isPosLit x && isPosLit y then
        match defDom.get (litVar x), defDom.get (litVar y) with
        | some (), some () => some (PosIdx.succ idx, defDom.set idx (), seenIn)
        | _, _ => none
      else none
    | .iteGate _ _ _ => none

/-- Exact solver-variable input layout of Q114/Q117's two saved circuits:
    `cycles = [2..63]`, `position = [365, 366]`, `units = [[801]]`. -/
def savedInputLayout : InputLayout :=
  { cycleVars := (List.range 62).map (fun i => posOfNat (2 + i))
    posVars   := [posOfNat 365, posOfNat 366]
    unitVars  := [posOfNat 801] }

/-- Validates ordered input mapping (`L` ↔ `.input bp` positions), constant-true placement at
    variable `1` only, AND/XOR gate-kind restriction (`.iteGate` explicitly rejected), `Blaster`
    positive-operand `xor` polarity, strict topological operand ordering (`1 ≤ |operand| < idx`),
    and definedness (`1..maxVar`) of all output, condition, and extra-clause literals. -/
def validEagerGraphLayout (L : InputLayout) (defs : List GateOp)
    (wordLits condLits : List DagLit) (extraClauses : List Clause) : Bool :=
  (L.cycleVars.length == 62) &&
  (L.posVars.length == 2) &&
  (L.unitVars.length == 1) &&
  noDupPosIdx L.allVars &&
  match defs with
  | .unused :: .constTrue :: opsFrom2 =>
    let inputMap := buildInputMap L.allVars
    let initDom := (IdxTrie.empty : IdxTrie Unit).set .xH ()
    match opsFrom2.foldl (checkEagerStep inputMap) (some (PosIdx.succ .xH, initDom, IdxTrie.empty)) with
    | none => false
    | some (_, defDom, seenIn) =>
      allInputsSeen seenIn 65 &&
      (wordLits.length == 64) &&
      (!condLits.isEmpty) &&
      wordLits.all (fun lit => (defDom.get (litVar lit)).isSome) &&
      condLits.all (fun lit => (defDom.get (litVar lit)).isSome) &&
      extraClauses.all (fun cl => cl.all (fun lit => (defDom.get (litVar lit)).isSome))
  | _ => false

/-- Concrete saved-circuit specialization requiring `validEagerGraphLayout` (AND/XOR only) AND the
    exact numbered layout of the two landed circuits (`L == savedInputLayout`, `803` slots /
    `maxVar = 802`, `4` signed condition literals, and `extraClauses = []`). -/
def validCycleEagerLayout (L : InputLayout) (defs : List GateOp)
    (wordLits condLits : List DagLit) (extraClauses : List Clause) : Bool :=
  validEagerGraphLayout L defs wordLits condLits extraClauses &&
  (L == savedInputLayout) &&
  (defs.length == 803) &&
  (condLits.length == 4) &&
  extraClauses.isEmpty

theorem validCycleEagerLayout_imp_valid {L : InputLayout} {defs : List GateOp}
    {wordLits condLits : List DagLit} {extraClauses : List Clause}
    (h : validCycleEagerLayout L defs wordLits condLits extraClauses = true) :
    validEagerGraphLayout L defs wordLits condLits extraClauses = true := by
  unfold validCycleEagerLayout at h
  simp only [Bool.and_eq_true] at h
  exact h.1.1.1.1

/-! ## 3. Universal inductive Tseitin correspondence proof (`eager_clauses_characterize_graph`) -/

private def inputBitsList (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : List Bool :=
  (List.range 62).map (fun i => c.getLsbD i) ++ [p.getLsbD 0, p.getLsbD 1, r.getLsbD 0]

private theorem inputBitsList_length (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    (inputBitsList c p r).length = 65 := by
  simp [inputBitsList]

private theorem idxTrie_fold_preserves_lt {α : Type} :
    ∀ (xs : List α) (curBp : PosIdx) (acc : IdxTrie α) (q : PosIdx),
      q.toNat < curBp.toNat →
      ((xs.foldl (init := (curBp, acc)) fun (bp, m) x =>
        (PosIdx.succ bp, m.set bp x)).2).get q = acc.get q
  | [], _, _, _, _ => rfl
  | x :: rest, curBp, acc, q, hlt => by
    have hne : curBp ≠ q := fun h => by subst h; omega
    have hlt' : q.toNat < (PosIdx.succ curBp).toNat := by rw [PosIdx.toNat_succ]; omega
    simp only [List.foldl_cons]
    rw [idxTrie_fold_preserves_lt rest (PosIdx.succ curBp) (acc.set curBp x) q hlt',
        IdxTrie.get_set_ne acc curBp q x hne]

private theorem posTrie_fold_preserves_lt :
    ∀ (bs : List Bool) (curBp : PosIdx) (acc : PosTrie) (q : PosIdx),
      q.toNat < curBp.toNat →
      PosTrie.get
        ((bs.foldl (init := (curBp, acc)) fun (bp, m) b =>
          (PosIdx.succ bp, PosTrie.set m bp b)).2) q = PosTrie.get acc q
  | [], _, _, _, _ => rfl
  | b :: rest, curBp, acc, q, hlt => by
    have hne : curBp ≠ q := fun h => by subst h; omega
    have hlt' : q.toNat < (PosIdx.succ curBp).toNat := by rw [PosIdx.toNat_succ]; omega
    simp only [List.foldl_cons]
    rw [posTrie_fold_preserves_lt rest (PosIdx.succ curBp) (PosTrie.set acc curBp b) q hlt',
        PosTrie.get_set_ne acc curBp q b hne]

private theorem fold_inputMap_agrees_with_pack (σ : Valuation) :
    ∀ (vars : List PosIdx) (bs : List Bool),
      vars.map σ = bs →
      ∀ (curBp : PosIdx) (im : IdxTrie PosIdx) (pt : PosTrie),
        (∀ q v, im.get q = some v → PosTrie.get pt q = σ v) →
        ∀ q v,
          ((vars.foldl (init := (curBp, im)) fun (bp, m) x =>
            (PosIdx.succ bp, m.set bp x)).2).get q = some v →
          PosTrie.get
            ((bs.foldl (init := (curBp, pt)) fun (bp, m) b =>
              (PosIdx.succ bp, PosTrie.set m bp b)).2) q = σ v
  | [], bs, hmap, curBp, im, pt, hinv, q, v, hget => by
    cases bs with
    | nil => exact hinv q v hget
    | cons _ _ => simp at hmap
  | x :: vrest, bs, hmap, curBp, im, pt, hinv, q, v, hget => by
    cases bs with
    | nil => simp at hmap
    | cons b brest =>
      simp only [List.map_cons, List.cons.injEq] at hmap
      rcases hmap with ⟨hxb, hrest⟩
      apply fold_inputMap_agrees_with_pack σ vrest brest hrest (PosIdx.succ curBp)
        (im.set curBp x) (PosTrie.set pt curBp b) _ q v hget
      intro q' v' hq'
      by_cases hcq : curBp = q'
      · subst hcq
        rw [IdxTrie.get_set_same] at hq'
        injection hq' with hv
        subst hv
        rw [PosTrie.get_set_same]
        exact hxb.symm
      · rw [IdxTrie.get_set_ne _ _ _ _ hcq] at hq'
        rw [PosTrie.get_set_ne _ _ _ _ hcq]
        exact hinv q' v' hq'

private theorem inputMap_lookup_of_binds {L : InputLayout} {σ : Valuation}
    {c : BitVec 62} {p : BitVec 2} {r : BitVec 1}
    (hb : ValuationBindsInputs L σ c p r) :
    ∀ bp v, (buildInputMap L.allVars).get bp = some v →
      PosTrie.get (packInputBits c p r) bp = σ v := by
  have hmap : L.allVars.map σ = inputBitsList c p r := by
    simp [InputLayout.allVars, inputBitsList, hb.1, hb.2.1, hb.2.2]
  intro bp v hget
  exact fold_inputMap_agrees_with_pack σ L.allVars (inputBitsList c p r) hmap
    PosIdx.xH IdxTrie.empty PosTrie.empty
    (fun q _ h => by rw [IdxTrie.get_empty] at h; contradiction) bp v hget

private theorem fold_at_index_lookup :
    ∀ (vars : List PosIdx) (bs : List Bool) (_hlen : vars.length = bs.length)
      (curBp : PosIdx) (im : IdxTrie PosIdx) (pt : PosTrie)
      (k : Nat) (hk : k < vars.length) (targetBp : PosIdx),
      targetBp.toNat = curBp.toNat + k →
      ((vars.foldl (init := (curBp, im)) fun (bp, m) x =>
        (PosIdx.succ bp, m.set bp x)).2).get targetBp = some (vars[k]'hk) ∧
      PosTrie.get
        ((bs.foldl (init := (curBp, pt)) fun (bp, m) b =>
          (PosIdx.succ bp, PosTrie.set m bp b)).2) targetBp = bs[k]'(by omega)
  | [], _, _, _, _, _, _, hk, _, _ => by simp at hk
  | v :: vrest, bs, hlen, curBp, im, pt, k, hk, targetBp, hbp => by
    cases bs with
    | nil => simp at hlen
    | cons b brest =>
      simp only [List.length_cons] at hlen hk
      cases k with
      | zero =>
        have heqBp : targetBp = curBp := posIdx_eq_of_toNat_eq (by omega)
        subst heqBp
        have hlt : targetBp.toNat < (PosIdx.succ targetBp).toNat := by
          rw [PosIdx.toNat_succ]; omega
        simp only [List.foldl_cons, List.getElem_cons_zero]
        rw [idxTrie_fold_preserves_lt vrest (PosIdx.succ targetBp) (im.set targetBp v) targetBp hlt,
            posTrie_fold_preserves_lt brest (PosIdx.succ targetBp) (PosTrie.set pt targetBp b) targetBp hlt,
            IdxTrie.get_set_same, PosTrie.get_set_same]
        exact ⟨rfl, rfl⟩
      | succ k' =>
        simp only [List.foldl_cons, List.getElem_cons_succ]
        apply fold_at_index_lookup vrest brest (by omega) (PosIdx.succ curBp)
          (im.set curBp v) (PosTrie.set pt curBp b) k' (by omega) targetBp
        rw [PosIdx.toNat_succ]; omega

private theorem list_append3_inj {α : Type} {a1 b1 a2 b2 a3 b3 : List α}
    (h1 : a1.length = b1.length) (h2 : a2.length = b2.length)
    (heq : a1 ++ a2 ++ a3 = b1 ++ b2 ++ b3) :
    a1 = b1 ∧ a2 = b2 ∧ a3 = b3 := by
  rw [List.append_assoc, List.append_assoc] at heq
  rcases List.append_inj heq h1 with ⟨rfl, h23⟩
  rcases List.append_inj h23 h2 with ⟨rfl, rfl⟩
  exact ⟨rfl, rfl, rfl⟩

private theorem evalDagFold_preserves_lt (inPt : PosTrie) :
    ∀ (ops : List GateOp) (idx : PosIdx) (vals : PosTrie) (p : PosIdx),
      p.toNat < idx.toNat →
      PosTrie.get
        ((ops.foldl (init := (idx, vals)) fun (i, v) op =>
          let b := match op with
            | .unused => false
            | .constTrue => true
            | .input bp => PosTrie.get inPt bp
            | .andGate x y => readLit v x && readLit v y
            | .xorGate x y => xor (readLit v x) (readLit v y)
            | .iteGate c x y => if readLit v c then readLit v x else readLit v y
          (PosIdx.succ i, PosTrie.set v i b)).2) p = PosTrie.get vals p
  | [], _, _, _, _ => rfl
  | op :: rest, idx, vals, p, hlt => by
    have hne : idx ≠ p := fun h => by subst h; omega
    have hlt' : p.toNat < (PosIdx.succ idx).toNat := by rw [PosIdx.toNat_succ]; omega
    let b := match op with
      | .unused => false
      | .constTrue => true
      | .input bp => PosTrie.get inPt bp
      | .andGate x y => readLit vals x && readLit vals y
      | .xorGate x y => xor (readLit vals x) (readLit vals y)
      | .iteGate c x y => if readLit vals c then readLit vals x else readLit vals y
    simp only [List.foldl_cons]
    rw [evalDagFold_preserves_lt inPt rest (PosIdx.succ idx) (PosTrie.set vals idx b) p hlt',
        PosTrie.get_set_ne vals idx p b hne]

private theorem checkEagerStep_none_sticky (inputMap : IdxTrie PosIdx) :
    ∀ (ops : List GateOp), ops.foldl (checkEagerStep inputMap) none = none
  | [] => rfl
  | _ :: rest => checkEagerStep_none_sticky inputMap rest

private def DomLt (dom : IdxTrie Unit) (idx : PosIdx) : Prop :=
  ∀ p, dom.get p = some () → p.toNat < idx.toNat

private def SeenInputsAgree (inputMap : IdxTrie PosIdx) (inPt : PosTrie)
    (defDom seenIn : IdxTrie Unit) (vals : PosTrie) : Prop :=
  ∀ bp v, seenIn.get bp = some () → inputMap.get bp = some v →
    PosTrie.get vals v = PosTrie.get inPt bp ∧ defDom.get v = some ()

private theorem readLit_eq_of_lt {inPt : PosTrie} {ops : List GateOp} {idx : PosIdx} {vals : PosTrie}
    {lit : DagLit} (hlt : (litVar lit).toNat < idx.toNat) :
    readLit
      ((ops.foldl (init := (idx, vals)) fun (i, v) op =>
        let b := match op with
          | .unused => false
          | .constTrue => true
          | .input bp => PosTrie.get inPt bp
          | .andGate x y => readLit v x && readLit v y
          | .xorGate x y => xor (readLit v x) (readLit v y)
          | .iteGate c x y => if readLit v c then readLit v x else readLit v y
        (PosIdx.succ i, PosTrie.set v i b)).2) lit = readLit vals lit := by
  have hget := evalDagFold_preserves_lt inPt ops idx vals (litVar lit) hlt
  cases lit <;> simp [litVar, readLit] at hget ⊢ <;> simp [hget]

private theorem evalLit_eq_readLit_of_dom {σ : Valuation} {dom : IdxTrie Unit} {vals : PosTrie}
    (hdomAg : ∀ p, dom.get p = some () → σ p = PosTrie.get vals p)
    {lit : DagLit} (hmem : dom.get (litVar lit) = some ()) :
    evalLit σ lit = readLit vals lit := by
  have hp := hdomAg (litVar lit) hmem
  cases lit <;> simp [litVar, readLit] at hp ⊢ <;> simp [hp]

private theorem readLit_set_ne (vals : PosTrie) (idx : PosIdx) (b : Bool) (lit : DagLit)
    (hne : idx ≠ litVar lit) :
    readLit (PosTrie.set vals idx b) lit = readLit vals lit := by
  cases lit with
  | pos v => exact PosTrie.get_set_ne vals idx v b hne
  | neg v => exact congrArg (! ·) (PosTrie.get_set_ne vals idx v b hne)

private theorem eager_ops_induction (inputMap : IdxTrie PosIdx) (inPt : PosTrie) :
    ∀ (ops : List GateOp) (idx : PosIdx) (defDom seenIn : IdxTrie Unit) (vals : PosTrie)
      {idxEnd : PosIdx} {defDomEnd seenEnd : IdxTrie Unit},
      ops.foldl (checkEagerStep inputMap) (some (idx, defDom, seenIn)) =
        some (idxEnd, defDomEnd, seenEnd) →
      DomLt defDom idx →
      SeenInputsAgree inputMap inPt defDom seenIn vals →
      let finalTrie := (ops.foldl (init := (idx, vals)) fun (i, v) op =>
        let b := match op with
          | .unused => false
          | .constTrue => true
          | .input bp => PosTrie.get inPt bp
          | .andGate x y => readLit v x && readLit v y
          | .xorGate x y => xor (readLit v x) (readLit v y)
          | .iteGate c x y => if readLit v c then readLit v x else readLit v y
        (PosIdx.succ i, PosTrie.set v i b)).2
      SeenInputsAgree inputMap inPt defDomEnd seenEnd finalTrie ∧
      evalCnf (PosTrie.get finalTrie) (buildGateClausesSpec ops idx) = true ∧
      (∀ (σ : Valuation),
        (∀ bp v, inputMap.get bp = some v → σ v = PosTrie.get inPt bp) →
        (∀ p, defDom.get p = some () → σ p = PosTrie.get vals p) →
        evalCnf σ (buildGateClausesSpec ops idx) = true →
        ∀ p, defDomEnd.get p = some () → σ p = PosTrie.get finalTrie p) := by
  intro ops
  induction ops with
  | nil =>
    intro idx defDom seenIn vals idxEnd defDomEnd seenEnd hfold _ hSeen
    simp only [List.foldl] at hfold
    injection hfold with h1
    rcases Prod.mk.inj h1 with ⟨rfl, h2⟩
    rcases Prod.mk.inj h2 with ⟨rfl, rfl⟩
    refine ⟨hSeen, rfl, ?_⟩
    intro σ _ hAg _ p hp
    exact hAg p hp
  | cons op rest ih =>
    intro idx defDom seenIn vals idxEnd defDomEnd seenEnd hfold hDomLt hSeen
    simp only [List.foldl] at hfold
    have hDomLtNext : DomLt (defDom.set idx ()) (PosIdx.succ idx) := by
      intro p hp
      rw [PosIdx.toNat_succ]
      by_cases h : idx = p
      · subst h; omega
      · rw [IdxTrie.get_set_ne _ _ _ _ h] at hp
        have := hDomLt p hp; omega
    cases op with
    | unused =>
      simp only [checkEagerStep, checkEagerStep_none_sticky] at hfold; contradiction
    | constTrue =>
      simp only [checkEagerStep, checkEagerStep_none_sticky] at hfold; contradiction
    | input bp =>
      simp only [checkEagerStep] at hfold
      cases him : (inputMap.get bp == some idx) with
      | false =>
        rw [him] at hfold; simp only [Bool.false_eq_true, ↓reduceIte, checkEagerStep_none_sticky] at hfold
        contradiction
      | true =>
        rw [him] at hfold; simp only [↓reduceIte] at hfold
        have himEq : inputMap.get bp = some idx := beq_iff_eq.mp him
        let b := PosTrie.get inPt bp
        let vals' := PosTrie.set vals idx b
        have hSeenNext : SeenInputsAgree inputMap inPt (defDom.set idx ()) (seenIn.set bp ()) vals' := by
          intro bp' v' hs' hm'
          by_cases hbp : bp = bp'
          · subst hbp
            rw [himEq] at hm'
            injection hm' with hv
            subst hv
            exact ⟨PosTrie.get_set_same vals idx b, IdxTrie.get_set_same defDom idx ()⟩
          · rw [IdxTrie.get_set_ne _ _ _ _ hbp] at hs'
            rcases hSeen bp' v' hs' hm' with ⟨hval, hdef⟩
            have hltV : v'.toNat < idx.toNat := hDomLt v' hdef
            have hneV : idx ≠ v' := fun h => by subst h; omega
            exact ⟨by rw [PosTrie.get_set_ne _ _ _ _ hneV]; exact hval,
                   by rw [IdxTrie.get_set_ne _ _ _ _ hneV]; exact hdef⟩
        rcases ih (PosIdx.succ idx) (defDom.set idx ()) (seenIn.set bp ()) vals' hfold
          hDomLtNext hSeenNext with ⟨hSeenEnd, hSatRest, hUniqRest⟩
        refine ⟨hSeenEnd, ?_, ?_⟩
        · simp only [buildGateClausesSpec, gateDefClauses, List.nil_append]
          exact hSatRest
        · intro σ hInσ hDomσ hCnfσ p hpEnd
          simp only [buildGateClausesSpec, gateDefClauses, List.nil_append] at hCnfσ
          apply hUniqRest σ hInσ _ hCnfσ p hpEnd
          intro q hq
          by_cases hqIdx : idx = q
          · subst hqIdx
            rw [PosTrie.get_set_same]
            exact hInσ bp idx himEq
          · rw [IdxTrie.get_set_ne _ _ _ _ hqIdx] at hq
            rw [PosTrie.get_set_ne _ _ _ _ hqIdx]
            exact hDomσ q hq
    | andGate a b0 =>
      simp only [checkEagerStep] at hfold
      cases ha : defDom.get (litVar a) with
      | none => rw [ha] at hfold; simp [checkEagerStep_none_sticky] at hfold
      | some ua =>
        cases ua
        cases hb0 : defDom.get (litVar b0) with
        | none => rw [ha, hb0] at hfold; simp [checkEagerStep_none_sticky] at hfold
        | some ub0 =>
          cases ub0
          rw [ha, hb0] at hfold
          let b := readLit vals a && readLit vals b0
          let vals' := PosTrie.set vals idx b
          have hSeenNext : SeenInputsAgree inputMap inPt (defDom.set idx ()) seenIn vals' := by
            intro bp' v' hs' hm'
            rcases hSeen bp' v' hs' hm' with ⟨hval, hdef⟩
            have hltV : v'.toNat < idx.toNat := hDomLt v' hdef
            have hneV : idx ≠ v' := fun h => by subst h; omega
            exact ⟨by rw [PosTrie.get_set_ne _ _ _ _ hneV]; exact hval,
                   by rw [IdxTrie.get_set_ne _ _ _ _ hneV]; exact hdef⟩
          rcases ih (PosIdx.succ idx) (defDom.set idx ()) seenIn vals' hfold
            hDomLtNext hSeenNext with ⟨hSeenEnd, hSatRest, hUniqRest⟩
          have hlta : (litVar a).toNat < idx.toNat := hDomLt (litVar a) ha
          have hltb0 : (litVar b0).toNat < idx.toNat := hDomLt (litVar b0) hb0
          have hneA : idx ≠ litVar a := fun h => by subst h; omega
          have hneB0 : idx ≠ litVar b0 := fun h => by subst h; omega
          let finalTrie := (rest.foldl (init := (PosIdx.succ idx, vals')) fun (i, v) op =>
            let b := match op with
              | .unused => false
              | .constTrue => true
              | .input bp => PosTrie.get inPt bp
              | .andGate x y => readLit v x && readLit v y
              | .xorGate x y => xor (readLit v x) (readLit v y)
              | .iteGate c x y => if readLit v c then readLit v x else readLit v y
            (PosIdx.succ i, PosTrie.set v i b)).2
          refine ⟨hSeenEnd, ?_, ?_⟩
          · simp only [List.foldl_cons, buildGateClausesSpec, evalCnf_append, Bool.and_eq_true]
            refine ⟨?_, hSatRest⟩
            change evalCnf (PosTrie.get finalTrie) (gateDefClauses idx (.andGate a b0)) = true
            rw [and_clauses_iff]
            have hIdx : PosTrie.get finalTrie idx = b := by
              rw [evalDagFold_preserves_lt inPt rest (PosIdx.succ idx) vals' idx
                    (by rw [PosIdx.toNat_succ]; omega), PosTrie.get_set_same]
            have hRa : readLit finalTrie a = readLit vals a := by
              rw [readLit_eq_of_lt (by rw [PosIdx.toNat_succ]; omega),
                  readLit_set_ne vals idx b a hneA]
            have hRb0 : readLit finalTrie b0 = readLit vals b0 := by
              rw [readLit_eq_of_lt (by rw [PosIdx.toNat_succ]; omega),
                  readLit_set_ne vals idx b b0 hneB0]
            rw [hIdx, evalLit_trie, evalLit_trie, hRa, hRb0]
          · intro σ hInσ hDomσ hCnfσ p hpEnd
            simp only [buildGateClausesSpec, evalCnf_append, Bool.and_eq_true] at hCnfσ
            apply hUniqRest σ hInσ _ hCnfσ.2 p hpEnd
            intro q hq
            by_cases hqIdx : idx = q
            · subst hqIdx
              rw [PosTrie.get_set_same]
              have hGate := (and_clauses_iff σ idx a b0).mp hCnfσ.1
              rw [hGate, evalLit_eq_readLit_of_dom hDomσ ha, evalLit_eq_readLit_of_dom hDomσ hb0]
            · rw [IdxTrie.get_set_ne _ _ _ _ hqIdx] at hq
              rw [PosTrie.get_set_ne _ _ _ _ hqIdx]
              exact hDomσ q hq
    | xorGate x y =>
      simp only [checkEagerStep] at hfold
      cases hpos : (isPosLit x && isPosLit y) with
      | false =>
        rw [hpos] at hfold; simp only [Bool.false_eq_true, ↓reduceIte, checkEagerStep_none_sticky] at hfold
        contradiction
      | true =>
        rw [hpos] at hfold; simp only [↓reduceIte] at hfold
        cases hx : defDom.get (litVar x) with
        | none => rw [hx] at hfold; simp [checkEagerStep_none_sticky] at hfold
        | some ux =>
          cases ux
          cases hy : defDom.get (litVar y) with
          | none => rw [hx, hy] at hfold; simp [checkEagerStep_none_sticky] at hfold
          | some uy =>
            cases uy
            rw [hx, hy] at hfold
            let b := xor (readLit vals x) (readLit vals y)
            let vals' := PosTrie.set vals idx b
            have hSeenNext : SeenInputsAgree inputMap inPt (defDom.set idx ()) seenIn vals' := by
              intro bp' v' hs' hm'
              rcases hSeen bp' v' hs' hm' with ⟨hval, hdef⟩
              have hltV : v'.toNat < idx.toNat := hDomLt v' hdef
              have hneV : idx ≠ v' := fun h => by subst h; omega
              exact ⟨by rw [PosTrie.get_set_ne _ _ _ _ hneV]; exact hval,
                     by rw [IdxTrie.get_set_ne _ _ _ _ hneV]; exact hdef⟩
            rcases ih (PosIdx.succ idx) (defDom.set idx ()) seenIn vals' hfold
              hDomLtNext hSeenNext with ⟨hSeenEnd, hSatRest, hUniqRest⟩
            have hltx : (litVar x).toNat < idx.toNat := hDomLt (litVar x) hx
            have hlty : (litVar y).toNat < idx.toNat := hDomLt (litVar y) hy
            have hneX : idx ≠ litVar x := fun h => by subst h; omega
            have hneY : idx ≠ litVar y := fun h => by subst h; omega
            let finalTrie := (rest.foldl (init := (PosIdx.succ idx, vals')) fun (i, v) op =>
              let b := match op with
                | .unused => false
                | .constTrue => true
                | .input bp => PosTrie.get inPt bp
                | .andGate x y => readLit v x && readLit v y
                | .xorGate x y => xor (readLit v x) (readLit v y)
                | .iteGate c x y => if readLit v c then readLit v x else readLit v y
              (PosIdx.succ i, PosTrie.set v i b)).2
            refine ⟨hSeenEnd, ?_, ?_⟩
            · simp only [List.foldl_cons, buildGateClausesSpec, evalCnf_append, Bool.and_eq_true]
              refine ⟨?_, hSatRest⟩
              change evalCnf (PosTrie.get finalTrie) (gateDefClauses idx (.xorGate x y)) = true
              rw [xor_clauses_iff]
              have hIdx : PosTrie.get finalTrie idx = b := by
                rw [evalDagFold_preserves_lt inPt rest (PosIdx.succ idx) vals' idx
                      (by rw [PosIdx.toNat_succ]; omega), PosTrie.get_set_same]
              have hRx : readLit finalTrie x = readLit vals x := by
                rw [readLit_eq_of_lt (by rw [PosIdx.toNat_succ]; omega),
                    readLit_set_ne vals idx b x hneX]
              have hRy : readLit finalTrie y = readLit vals y := by
                rw [readLit_eq_of_lt (by rw [PosIdx.toNat_succ]; omega),
                    readLit_set_ne vals idx b y hneY]
              rw [hIdx, evalLit_trie, evalLit_trie, hRx, hRy]
            · intro σ hInσ hDomσ hCnfσ p hpEnd
              simp only [buildGateClausesSpec, evalCnf_append, Bool.and_eq_true] at hCnfσ
              apply hUniqRest σ hInσ _ hCnfσ.2 p hpEnd
              intro q hq
              by_cases hqIdx : idx = q
              · subst hqIdx
                rw [PosTrie.get_set_same]
                have hGate := (xor_clauses_iff σ idx x y).mp hCnfσ.1
                rw [hGate, evalLit_eq_readLit_of_dom hDomσ hx, evalLit_eq_readLit_of_dom hDomσ hy]
              · rw [IdxTrie.get_set_ne _ _ _ _ hqIdx] at hq
                rw [PosTrie.get_set_ne _ _ _ _ hqIdx]
                exact hDomσ q hq
    | iteGate _ _ _ =>
      simp only [checkEagerStep, checkEagerStep_none_sticky] at hfold
      contradiction

private theorem packBoolList_lt_pow (bs : List Bool) :
    packBoolList bs < 2 ^ bs.length := by
  induction bs with
  | nil => decide
  | cons b rest ih =>
    simp only [packBoolList, List.foldr_cons, List.length_cons, Nat.pow_succ]
    unfold packBoolList at ih
    cases b <;> simp only [Bool.false_eq_true, ↓reduceIte] <;> omega

private theorem packBoolList_testBit :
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
      unfold packBoolList; cases b <;> simp only [Bool.false_eq_true, ↓reduceIte] <;> omega
    rw [hdiv]
    exact packBoolList_testBit rest i (by simp at hi; omega)

private theorem ofNat64_packBoolList_getLsbD (bs : List Bool) (hlen : bs.length = 64)
    (i : Nat) (hi : i < 64) :
    (BitVec.ofNat 64 (packBoolList bs)).getLsbD i = bs[i]'(by omega) := by
  have hlt64 : packBoolList bs < 2 ^ 64 := by rw [← hlen]; exact packBoolList_lt_pow bs
  simp only [BitVec.getLsbD, BitVec.toNat_ofNat, Nat.mod_eq_of_lt hlt64]
  exact packBoolList_testBit bs i (by omega)

private theorem getLast?_map_eq {α β : Type} (f : α → β) :
    ∀ (xs : List α), (xs.map f).getLast? = xs.getLast?.map f
  | [] => rfl
  | [_] => rfl
  | _ :: y :: rest => by simpa [List.getLast?] using getLast?_map_eq f (y :: rest)

private theorem map_pos_evalLit (σ : Valuation) :
    ∀ (vs : List PosIdx), (vs.map DagLit.pos).map (evalLit σ) = vs.map σ
  | [] => rfl
  | v :: rest => by simp [map_pos_evalLit σ rest]

theorem partsBits64_agrees {L : InputLayout} {σ : Valuation}
    {c : BitVec 62} {p : BitVec 2} {r : BitVec 1}
    (hcLen : L.cycleVars.length = 62)
    (hpLen : L.posVars.length = 2)
    (huLen : L.unitVars.length = 1)
    (hTrue : σ .xH = true)
    (hBinds : ValuationBindsInputs L σ c p r) :
    evalWord64Val σ L.cyclesParts64 = c.signExtend 64 ∧
    evalWord64Val σ L.posParts64 = p.zeroExtend 64 ∧
    evalWord64Val σ L.unitParts64 = r.zeroExtend 64 := by
  rcases hBinds with ⟨hcMap, hpMap, huMap⟩
  refine ⟨?_, ?_, ?_⟩
  · rw [evalWord64Val_eq_packBoolList]
    have hposMap : (L.cycleVars.map DagLit.pos).map (evalLit σ) =
        (List.range 62).map (fun i => c.getLsbD i) := by
      rw [map_pos_evalLit, hcMap]
    have hposLen : (L.cycleVars.map DagLit.pos).length = 62 := by simp [hcLen]
    unfold InputLayout.cyclesParts64
    dsimp only
    cases hlast : (L.cycleVars.map DagLit.pos).getLast? with
    | none =>
      have h1 := getLast?_map_eq (evalLit σ) (L.cycleVars.map DagLit.pos)
      rw [hposMap, hlast] at h1
      have h2 : ((List.range 62).map (fun i => c.getLsbD i)).getLast? = some (c.getLsbD 61) := rfl
      rw [h2] at h1
      contradiction
    | some msbLit =>
      dsimp only
      have hmsb : evalLit σ msbLit = c.getLsbD 61 := by
        have h1 := getLast?_map_eq (evalLit σ) (L.cycleVars.map DagLit.pos)
        rw [hposMap, hlast] at h1
        have h2 : ((List.range 62).map (fun i => c.getLsbD i)).getLast? = some (c.getLsbD 61) := rfl
        rw [h2] at h1
        injection h1 with h
        exact h.symm
      rw [List.map_append, hposMap, hposLen, List.map_replicate, hmsb]
      let bs := (List.range 62).map (fun i => c.getLsbD i) ++ List.replicate 2 (c.getLsbD 61)
      have hlen : bs.length = 64 := by simp [bs]
      apply BitVec.eq_of_getLsbD_eq
      intro i hi
      change (BitVec.ofNat 64 (packBoolList bs)).getLsbD i = (c.signExtend 64).getLsbD i
      rw [ofNat64_packBoolList_getLsbD bs hlen i hi, BitVec.getLsbD_signExtend, decide_eq_true hi,
          Bool.true_and]
      simp only [bs]
      by_cases hi62 : i < 62
      · rw [List.getElem_append_left (by simp; exact hi62)]
        simp [hi62]
      · rw [List.getElem_append_right (by simp; omega)]
        have hi_cases : i = 62 ∨ i = 63 := by omega
        rcases hi_cases with rfl | rfl <;> simp [BitVec.msb_eq_getLsbD_last]
  · rw [evalWord64Val_eq_packBoolList]
    have hbs : (L.posParts64.map (evalLit σ)) =
        [p.getLsbD 0, p.getLsbD 1] ++ List.replicate 62 false := by
      unfold InputLayout.posParts64
      rw [List.map_append, map_pos_evalLit, hpMap, hpLen, List.map_replicate]
      simp [hTrue]
    rw [hbs]
    have hpLt : p.toNat < 4 := p.isLt
    have hpCases : p.toNat = 0 ∨ p.toNat = 1 ∨ p.toNat = 2 ∨ p.toNat = 3 := by omega
    rcases hpCases with hp0 | hp1 | hp2 | hp3
    · rw [show p = 0#2 from BitVec.eq_of_toNat_eq (by simpa using hp0)]; decide
    · rw [show p = 1#2 from BitVec.eq_of_toNat_eq (by simpa using hp1)]; decide
    · rw [show p = 2#2 from BitVec.eq_of_toNat_eq (by simpa using hp2)]; decide
    · rw [show p = 3#2 from BitVec.eq_of_toNat_eq (by simpa using hp3)]; decide
  · rw [evalWord64Val_eq_packBoolList]
    have hbs : (L.unitParts64.map (evalLit σ)) =
        [r.getLsbD 0] ++ List.replicate 63 false := by
      unfold InputLayout.unitParts64
      rw [List.map_append, map_pos_evalLit, huMap, huLen, List.map_replicate]
      simp [hTrue]
    rw [hbs]
    have hrLt : r.toNat < 2 := r.isLt
    have hrCases : r.toNat = 0 ∨ r.toNat = 1 := by omega
    rcases hrCases with hr0 | hr1
    · rw [show r = 0#1 from BitVec.eq_of_toNat_eq (by simpa using hr0)]; decide
    · rw [show r = 1#1 from BitVec.eq_of_toNat_eq (by simpa using hr1)]; decide

private theorem map_evalLit_eq_readLit {σ : Valuation} {dom : IdxTrie Unit} {pt : PosTrie}
    (hdom : ∀ p, dom.get p = some () → σ p = PosTrie.get pt p) :
    ∀ (lits : List DagLit),
      lits.all (fun lit => (dom.get (litVar lit)).isSome) = true →
      lits.map (evalLit σ) = lits.map (readLit pt)
  | [], _ => rfl
  | lit :: rest, hall => by
    simp only [List.all_cons, Bool.and_eq_true] at hall
    cases hd : dom.get (litVar lit) with
    | none => rw [hd] at hall; simp at hall
    | some u =>
      cases u
      rw [List.map_cons, List.map_cons, evalLit_eq_readLit_of_dom hdom hd,
          map_evalLit_eq_readLit hdom rest hall.2]

private theorem any_evalLit_eq_of_dom {σ₁ σ₂ : Valuation} {dom : IdxTrie Unit}
    (hdom : ∀ p, dom.get p = some () → σ₁ p = σ₂ p) :
    ∀ (ls : List DagLit),
      ls.all (fun lit => (dom.get (litVar lit)).isSome) = true →
      ls.any (evalLit σ₁) = ls.any (evalLit σ₂)
  | [], _ => rfl
  | l :: lrest, hl => by
    simp only [List.all_cons, Bool.and_eq_true] at hl
    cases hd : dom.get (litVar l) with
    | none => rw [hd] at hl; simp at hl
    | some u =>
      cases u
      have heqL : evalLit σ₁ l = evalLit σ₂ l := by
        have hp := hdom (litVar l) hd
        cases l <;> simp [litVar] at hp ⊢ <;> simp [hp]
      simp [List.any_cons, heqL, any_evalLit_eq_of_dom hdom lrest hl.2]

private theorem evalCnf_eq_of_dom {σ₁ σ₂ : Valuation} {dom : IdxTrie Unit}
    (hdom : ∀ p, dom.get p = some () → σ₁ p = σ₂ p) :
    ∀ (cls : List Clause),
      cls.all (fun cl => cl.all (fun lit => (dom.get (litVar lit)).isSome)) = true →
      evalCnf σ₁ cls = evalCnf σ₂ cls
  | [], _ => rfl
  | cl :: rest, hall => by
    simp only [List.all_cons, Bool.and_eq_true] at hall
    have hcl : evalClause σ₁ cl = evalClause σ₂ cl :=
      any_evalLit_eq_of_dom hdom cl hall.1
    rw [evalCnf_cons, evalCnf_cons, hcl]
    exact congrArg (evalClause σ₂ cl && ·) (evalCnf_eq_of_dom hdom rest hall.2)

/-- Registered theorem 3 (General Named Theorem): For ANY layout `L`, gate list `defs`, `wordLits`,
    `condLits`, and `extraClauses` passing `validEagerGraphLayout`, and for **every** 65-bit input
    assignment `(c, p, r)` (admitted or rejected):
    1. Canonical graph evaluation `σ_dag := PosTrie.get (evalDag defs (packInputBits c p r))`
       binds `(c, p, r)`, satisfies `trueClause` and all `gateClauses`, and (when
       `extraClauses = []`) satisfies the full `EagerFormula`.
    2. **Every** solver valuation `σ : PosIdx → Bool` binding `(c, p, r)` that satisfies
       `trueClause` and `gateClauses` agrees identically with `evalDag` on all signed condition
       literals, all 64 output literals, `extraClauses`, and 64-bit `partsBits64` extensions. -/
theorem eager_clauses_characterize_graph
    (L : InputLayout) (defs : List GateOp) (wordLits condLits : List DagLit)
    (extraClauses : List Clause)
    (hvalid : validEagerGraphLayout L defs wordLits condLits extraClauses = true)
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    let F := reconstructEagerFormula defs extraClauses
    let dagVals := evalDag defs (packInputBits c p r)
    let σ_dag : Valuation := PosTrie.get dagVals
    (ValuationBindsInputs L σ_dag c p r ∧
     evalTrueClause σ_dag F = true ∧
     evalGateDefs σ_dag F = true ∧
     (extraClauses = [] → evalEagerFormula σ_dag F = true)) ∧
    (∀ (σ : Valuation),
      ValuationBindsInputs L σ c p r →
      evalTrueClause σ F = true →
      evalGateDefs σ F = true →
      condLits.map (evalLit σ) = condLits.map (readLit dagVals) ∧
      condLits.all (evalLit σ) = condLits.all (readLit dagVals) ∧
      wordLits.map (evalLit σ) = wordLits.map (readLit dagVals) ∧
      evalWord64Val σ wordLits = evalWord64 dagVals wordLits ∧
      evalExtraAssertions σ F = evalExtraAssertions σ_dag F ∧
      evalWord64Val σ L.cyclesParts64 = c.signExtend 64 ∧
      evalWord64Val σ L.posParts64 = p.zeroExtend 64 ∧
      evalWord64Val σ L.unitParts64 = r.zeroExtend 64) := by
  unfold validEagerGraphLayout at hvalid
  cases defs with
  | nil => simp at hvalid
  | cons d0 tail0 =>
    cases d0 <;> try (simp at hvalid; done)
    cases tail0 with
    | nil => simp at hvalid
    | cons d1 opsFrom2 =>
      cases d1 <;> try (simp at hvalid; done)
      simp only [Bool.and_eq_true, beq_iff_eq] at hvalid
      rcases hvalid with ⟨⟨⟨⟨hcLen, hpLen⟩, huLen⟩, _⟩, hmatch⟩
      let inputMap := buildInputMap L.allVars
      let initDom := (IdxTrie.empty : IdxTrie Unit).set .xH ()
      cases hfold : opsFrom2.foldl (checkEagerStep inputMap)
          (some (PosIdx.succ .xH, initDom, IdxTrie.empty)) with
      | none => rw [hfold] at hmatch; simp at hmatch
      | some triple =>
        rcases triple with ⟨idxEnd, defDomEnd, seenEnd⟩
        rw [hfold] at hmatch
        dsimp only at hmatch
        simp only [Bool.and_eq_true] at hmatch
        rcases hmatch with ⟨⟨⟨⟨⟨hSeen65, _⟩, _⟩, hwDom⟩, hcDom⟩, hexDom⟩
        let inPt := packInputBits c p r
        let vals1 := PosTrie.set PosTrie.empty PosIdx.xH true
        have hDomInit : DomLt initDom (PosIdx.succ .xH) := by
          intro q hq
          by_cases hq1 : PosIdx.xH = q
          · subst hq1; decide
          · rw [IdxTrie.get_set_ne _ _ _ _ hq1, IdxTrie.get_empty] at hq; contradiction
        have hSeenInit : SeenInputsAgree inputMap inPt initDom IdxTrie.empty vals1 := by
          intro bp _ hs _; rw [IdxTrie.get_empty] at hs; contradiction
        rcases eager_ops_induction inputMap inPt opsFrom2 (PosIdx.succ .xH) initDom IdxTrie.empty
          vals1 hfold hDomInit hSeenInit with ⟨hSeenEnd, hSatDag, hUniq⟩
        let dagVals := evalDag (.unused :: .constTrue :: opsFrom2) inPt
        have hDagEq : dagVals = (opsFrom2.foldl (init := (PosIdx.succ .xH, vals1)) fun (i, v) op =>
            let b := match op with
              | .unused => false
              | .constTrue => true
              | .input bp => PosTrie.get inPt bp
              | .andGate x y => readLit v x && readLit v y
              | .xorGate x y => xor (readLit v x) (readLit v y)
              | .iteGate c0 x y => if readLit v c0 then readLit v x else readLit v y
            (PosIdx.succ i, PosTrie.set v i b)).2 := rfl
        have hDagTrue : PosTrie.get dagVals .xH = true := by
          rw [hDagEq, evalDagFold_preserves_lt inPt opsFrom2 (PosIdx.succ .xH) vals1 .xH (by decide)]
          rfl
        have hAllLen : L.allVars.length = 65 := by
          unfold InputLayout.allVars; simp [hcLen, hpLen, huLen]
        have hMapDag : L.allVars.map (PosTrie.get dagVals) = inputBitsList c p r := by
          apply List.ext_getElem
          · rw [List.length_map, hAllLen, inputBitsList_length]
          · intro k hk1 hk2
            have hkVars : k < L.allVars.length := by simpa using hk1
            let bpK := posOfNat (k + 1)
            have hbpToNat : bpK.toNat = PosIdx.xH.toNat + k := by
              dsimp only [bpK]
              have := posOfNat_toNat (k + 1) (by omega)
              simp only [PosIdx.toNat]
              omega
            have hlenEq : L.allVars.length = (inputBitsList c p r).length := by
              rw [hAllLen, inputBitsList_length]
            rcases fold_at_index_lookup L.allVars (inputBitsList c p r) hlenEq
              PosIdx.xH IdxTrie.empty PosTrie.empty k hkVars bpK hbpToNat with ⟨himK, hptK⟩
            have hSeenK : (seenEnd.get bpK).isSome = true := by
              unfold allInputsSeen at hSeen65
              have hmem : k ∈ List.range 65 := List.mem_range.mpr (by omega)
              exact List.all_eq_true.mp hSeen65 k hmem
            cases hsk : seenEnd.get bpK with
            | none => rw [hsk] at hSeenK; simp at hSeenK
            | some u =>
              cases u
              rcases hSeenEnd bpK (L.allVars[k]'hkVars) hsk himK with ⟨hdagV, _⟩
              rw [List.getElem_map]
              exact (congrArg (fun t => PosTrie.get t (L.allVars[k]'hkVars)) hDagEq).trans
                (hdagV.trans hptK)
        have hBindsDag : ValuationBindsInputs L (PosTrie.get dagVals) c p r := by
          unfold InputLayout.allVars inputBitsList at hMapDag
          rw [List.map_append, List.map_append] at hMapDag
          exact list_append3_inj (by simp [hcLen]) (by simp [hpLen]) hMapDag
        let F := reconstructEagerFormula (.unused :: .constTrue :: opsFrom2) extraClauses
        have hFTrue : evalTrueClause (PosTrie.get dagVals) F = true := by
          simp [F, reconstructEagerFormula, evalTrueClause, evalClause, hDagTrue]
        have hFGates : evalGateDefs (PosTrie.get dagVals) F = true := by
          unfold evalGateDefs
          simp only [F, reconstructEagerFormula, List.drop_succ_cons, List.drop_zero,
            buildGateClauses_eq_spec]
          rw [hDagEq]
          exact hSatDag
        refine ⟨⟨hBindsDag, hFTrue, hFGates, ?_⟩, ?_⟩
        · intro hexNil
          unfold evalEagerFormula
          rw [hFTrue, hFGates]
          simp [reconstructEagerFormula, hexNil, evalExtraAssertions, evalCnf]
        · intro σ hBindsσ hTrueσ hGatesσ
          have hσ1 : σ .xH = true := by
            simp [reconstructEagerFormula, evalTrueClause, evalClause] at hTrueσ
            exact hTrueσ
          have hInσ : ∀ bp v, inputMap.get bp = some v → σ v = PosTrie.get inPt bp := by
            intro bp v hm
            exact (inputMap_lookup_of_binds hBindsσ bp v hm).symm
          have hDomInitσ : ∀ q, initDom.get q = some () → σ q = PosTrie.get vals1 q := by
            intro q hq
            by_cases hq1 : PosIdx.xH = q
            · subst hq1; simp [vals1, PosTrie.get_set_same, hσ1]
            · rw [IdxTrie.get_set_ne _ _ _ _ hq1, IdxTrie.get_empty] at hq; contradiction
          have hGatesSpecσ : evalCnf σ (buildGateClausesSpec opsFrom2 (PosIdx.succ .xH)) = true := by
            unfold evalGateDefs at hGatesσ
            simpa [F, reconstructEagerFormula, buildGateClauses_eq_spec] using hGatesσ
          have hAgAll : ∀ q, defDomEnd.get q = some () → σ q = PosTrie.get dagVals q := by
            intro q hq
            rw [hDagEq]
            exact hUniq σ hInσ hDomInitσ hGatesSpecσ q hq
          have hCondMap := map_evalLit_eq_readLit hAgAll condLits hcDom
          have hWordMap := map_evalLit_eq_readLit hAgAll wordLits hwDom
          have hAllId : ∀ (f : DagLit → Bool) (ls : List DagLit), (ls.map f).all id = ls.all f := by
            intro f ls; induction ls <;> simp [*]
          have hCondAll : condLits.all (evalLit σ) = condLits.all (readLit dagVals) := by
            rw [← hAllId (evalLit σ) condLits, ← hAllId (readLit dagVals) condLits, hCondMap]
          have hWordVal : evalWord64Val σ wordLits = evalWord64 dagVals wordLits := by
            rw [← evalWord64Val_trie dagVals wordLits]
            apply evalWord64Val_congr
            rw [hWordMap]
            apply List.map_congr_left
            intro lit _
            exact (evalLit_trie dagVals lit).symm
          have hExtraEq : evalExtraAssertions σ F = evalExtraAssertions (PosTrie.get dagVals) F :=
            evalCnf_eq_of_dom hAgAll extraClauses hexDom
          rcases partsBits64_agrees hcLen hpLen huLen hσ1 hBindsσ with ⟨hpC, hpP, hpU⟩
          exact ⟨hCondMap, hCondAll, hWordMap, hWordVal, hExtraEq, hpC, hpP, hpU⟩

/-! ## 4. Concrete applications to both saved requests (`offset = 0` and `offset = i64::MAX`) -/

def offset0EagerFormula : EagerFormula :=
  reconstructEagerFormula rustDagOffset0Defs []

def offsetMaxEagerFormula : EagerFormula :=
  reconstructEagerFormula rustDagOffsetMaxDefs []

theorem offset0_valid_cycle_eager_layout :
    validCycleEagerLayout savedInputLayout rustDagOffset0Defs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = true := by
  decide

/-- Registered theorem 4: Layout, polarity, topological reference, graph-identity, formula-identity,
    clause-count (`1 + 2,514 + 0 = 2,515`, admitted `2,519`), and distinct branch-attribution
    verification for Request A (`offset = 0`) and Request B (`offset = i64::MAX`). -/
theorem saved_requests_layout_identity_and_clause_counts :
    validCycleEagerLayout savedInputLayout rustDagOffset0Defs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = true ∧
    validCycleEagerLayout savedInputLayout rustDagOffsetMaxDefs
      rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits [] = true ∧
    offsetMaxEagerFormula = offset0EagerFormula ∧
    offset0EagerFormula.trueClause = [.pos .xH] ∧
    offset0EagerFormula.gateClauses.length = 2514 ∧
    offset0EagerFormula.extraClauses = [] ∧
    offset0EagerFormula.stream.length = 2515 ∧
    (admittedStream offset0EagerFormula rustDagOffset0CondLits).length = 2519 ∧
    specOffset0.branch = .ordinary ∧
    specOffset0.circuit = rustExportedOffset0 ∧
    specOffsetMax.branch = .fallbackZeroOrigin false true false ∧
    specOffsetMax.circuit = rustExportedOffsetMax ∧
    specOffsetMax.circuit ≠ unguardedMaxCircuit := by
  rcases offset0_and_offsetMax_dags_identical with ⟨hd, hw, hc, hex0, hexM⟩
  have hv0 := offset0_valid_cycle_eager_layout
  have hvM : validCycleEagerLayout savedInputLayout rustDagOffsetMaxDefs
      rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits [] = true := by
    rw [hd, hw, hc]; exact hv0
  have hfEq : offsetMaxEagerFormula = offset0EagerFormula := by
    unfold offsetMaxEagerFormula offset0EagerFormula; rw [hd]
  have htc : offset0EagerFormula.trueClause = [.pos .xH] := rfl
  have hgc : offset0EagerFormula.gateClauses.length = 2514 := by decide
  have hec : offset0EagerFormula.extraClauses = [] := rfl
  have hsc : offset0EagerFormula.stream.length = 2515 := by
    simp [EagerFormula.stream, hgc, hec]
  have hac : (admittedStream offset0EagerFormula rustDagOffset0CondLits).length = 2519 := by
    have hclen : rustDagOffset0CondLits.length = 4 := by decide
    simp [admittedStream, condUnitClauses, hsc, hclen]
  have hb0 : specOffset0.branch = .ordinary := by decide
  have hc0 : specOffset0.circuit = rustExportedOffset0 := by rw [hex0]; decide
  have hbM : specOffsetMax.branch = .fallbackZeroOrigin false true false := by decide
  have hcM : specOffsetMax.circuit = rustExportedOffsetMax := by rw [hexM]; decide
  have hneU : decide (specOffsetMax.circuit ≠ unguardedMaxCircuit) = true := by decide
  exact ⟨hv0, hvM, hfEq, htc, hgc, hec, hsc, hac, hb0, hc0, hbM, hcM, of_decide_eq_true hneU⟩

/-- Registered theorem 5: Universal `2^65` existence and exact 4-condition + 64-output-literal
    agreement for Request A (`offset = 0`) on the reconstructed 2,515-clause eager formula,
    covering every unrestricted assignment `(c, p, r)` (both admitted and rejected tuples). -/
theorem offset0_clauses_exist_and_agree_on_all_65bit_inputs
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    (∃ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r ∧
      evalCnf σ offset0EagerFormula.stream = true) ∧
    (∀ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r →
      evalCnf σ offset0EagerFormula.stream = true →
      let dagVals := evalDag rustDagOffset0Defs (packInputBits c p r)
      rustDagOffset0CondLits.map (evalLit σ) = rustDagOffset0CondLits.map (readLit dagVals) ∧
      rustDagOffset0CondLits.all (evalLit σ) = CircuitConditionsHold rustExportedOffset0 c p r ∧
      rustDagOffset0WordLits.map (evalLit σ) = rustDagOffset0WordLits.map (readLit dagVals) ∧
      evalWord64Val σ rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r ∧
      evalWord64Val σ savedInputLayout.cyclesParts64 = c.signExtend 64 ∧
      evalWord64Val σ savedInputLayout.posParts64 = p.zeroExtend 64 ∧
      evalWord64Val σ savedInputLayout.unitParts64 = r.zeroExtend 64) := by
  have hv : validEagerGraphLayout savedInputLayout rustDagOffset0Defs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = true :=
    validCycleEagerLayout_imp_valid offset0_valid_cycle_eager_layout
  rcases eager_clauses_characterize_graph savedInputLayout rustDagOffset0Defs
    rustDagOffset0WordLits rustDagOffset0CondLits [] hv c p r with ⟨⟨hbDag, _, _, hSatDag⟩, hUniq⟩
  have hQ140 := offset0_graph_iff_conditions_and_reconstruct c p r
  dsimp only at hQ140
  refine ⟨⟨PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)), hbDag, ?_⟩, ?_⟩
  · rw [(eager_formula_components_and_admission_split _ offset0EagerFormula rustDagOffset0CondLits).1]
    exact hSatDag rfl
  · intro σ hbσ hCnfσ
    rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).1] at hCnfσ
    simp only [Bool.and_eq_true] at hCnfσ
    rcases hUniq σ hbσ hCnfσ.1.1 hCnfσ.1.2 with ⟨hcMap, hcAll, hwMap, hwVal, _, hpC, hpP, hpU⟩
    rw [hQ140.1] at hcAll
    rw [hQ140.2] at hwVal
    exact ⟨hcMap, hcAll, hwMap, hwVal, hpC, hpP, hpU⟩

/-- Registered theorem 6: Universal `2^65` existence and exact 4-condition + 64-output-literal
    agreement for Request B (`offset = i64::MAX`, zero-origin fallback) by sharing checked
    mathematics across the identical reconstructed formula. -/
theorem offsetMax_clauses_exist_and_agree_on_all_65bit_inputs
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    (∃ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r ∧
      evalCnf σ offsetMaxEagerFormula.stream = true) ∧
    (∀ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r →
      evalCnf σ offsetMaxEagerFormula.stream = true →
      let dagVals := evalDag rustDagOffsetMaxDefs (packInputBits c p r)
      rustDagOffsetMaxCondLits.map (evalLit σ) = rustDagOffsetMaxCondLits.map (readLit dagVals) ∧
      rustDagOffsetMaxCondLits.all (evalLit σ) = CircuitConditionsHold rustExportedOffsetMax c p r ∧
      rustDagOffsetMaxWordLits.map (evalLit σ) = rustDagOffsetMaxWordLits.map (readLit dagVals) ∧
      evalWord64Val σ rustDagOffsetMaxWordLits = CircuitReconstruct64 rustExportedOffsetMax c p r ∧
      evalWord64Val σ savedInputLayout.cyclesParts64 = c.signExtend 64 ∧
      evalWord64Val σ savedInputLayout.posParts64 = p.zeroExtend 64 ∧
      evalWord64Val σ savedInputLayout.unitParts64 = r.zeroExtend 64) := by
  rcases offset0_and_offsetMax_dags_identical with ⟨hd, hw, hc, hex0, hexM⟩
  have hfEq : offsetMaxEagerFormula = offset0EagerFormula :=
    saved_requests_layout_identity_and_clause_counts.2.2.1
  have hexEq : rustExportedOffsetMax = rustExportedOffset0 := by rw [hex0, hexM]
  rw [hfEq, hd, hw, hc, hexEq]
  exact offset0_clauses_exist_and_agree_on_all_65bit_inputs c p r

/-- Registered theorem 7: On rejected tuples (`p = 3` universally for all `c, r`, and the 64-bit
    wrapping boundary tuple `(cFirst, 0, 0)` where `6*cFirst = I64_MIN - 4` wraps to `I64_MAX - 3`),
    the reconstructed eager clause stream **is** satisfiable and uniquely evaluates the wrapped word
    and failing condition, while `admittedStream` (asserting the four conditions) is unsatisfiable. -/
theorem rejected_tuples_satisfy_eager_clauses_but_fail_admission :
    (∀ (c : BitVec 62) (r : BitVec 1),
      (∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c (3 : BitVec 2) r ∧
        evalCnf σ offset0EagerFormula.stream = true) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c (3 : BitVec 2) r →
        evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = false)) ∧
    (let cFirst : BitVec 62 := BitVec.ofInt 62 (-1537228672809129302)
     (∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ cFirst 0 0 ∧
        evalCnf σ offset0EagerFormula.stream = true) ∧
     (∀ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ cFirst 0 0 →
        evalCnf σ offset0EagerFormula.stream = true →
        evalWord64Val σ rustDagOffset0WordLits = BitVec.ofInt 64 (I64_MAX - 3) ∧
        rustDagOffset0CondLits.all (evalLit σ) = false) ∧
     (∀ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ cFirst 0 0 →
        evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = false)) := by
  constructor
  · intro c r
    rcases offset0_clauses_exist_and_agree_on_all_65bit_inputs c (3 : BitVec 2) r with ⟨hex, hall⟩
    refine ⟨hex, ?_⟩
    intro σ hb
    rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).2]
    cases hE : evalEagerFormula σ offset0EagerFormula with
    | false => simp
    | true =>
      have hCnf : evalCnf σ offset0EagerFormula.stream = true := by
        rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).1]
        exact hE
      have hCond := (hall σ hb hCnf).2.1
      have hp3 : CircuitConditionsHold rustExportedOffset0 c (3 : BitVec 2) r = false := by
        rw [offset0_and_offsetMax_dags_identical.2.2.2.1]
        have hslt : BitVec.slt (((3 : BitVec 2)).zeroExtend 64) zeroOffsetCircuit.posBound = false := by
          decide
        unfold CircuitConditionsHold; rw [hslt]; simp
      rw [hCond, hp3]; simp
  · let cFirst : BitVec 62 := BitVec.ofInt 62 (-1537228672809129302)
    rcases offset0_clauses_exist_and_agree_on_all_65bit_inputs cFirst 0 0 with ⟨hex, hall⟩
    have hWrap : CircuitReconstruct64 rustExportedOffset0 cFirst 0 0 =
        BitVec.ofInt 64 (I64_MAX - 3) := by decide
    have hCondF : CircuitConditionsHold rustExportedOffset0 cFirst 0 0 = false := by decide
    refine ⟨hex, ?_, ?_⟩
    · intro σ hb hCnf
      rcases hall σ hb hCnf with ⟨_, hcAll, _, hwVal, _, _, _⟩
      rw [hWrap] at hwVal
      rw [hCondF] at hcAll
      exact ⟨hwVal, hcAll⟩
    · intro σ hb
      rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).2]
      cases hE : evalEagerFormula σ offset0EagerFormula with
      | false => simp
      | true =>
        have hCnf : evalCnf σ offset0EagerFormula.stream = true := by
          rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).1]
          exact hE
        have hcAll := (hall σ hb hCnf).2.1
        rw [hcAll, hCondF]; simp

/-- Registered theorem 8: Connect the admitted clause formula for Request A (`offset = 0`) to
    Q114/Q140's `witness62` bijection without assuming the conclusion as a premise: for every
    `x : BitVec 64`, a satisfying admitted valuation exists at `witness62 x`, and an input tuple
    `(c, p, r)` admits a satisfying valuation of `admittedStream` decoding `x` **if and only if**
    `(c, p, r) = witness62 x` (uniquely forcing `(c, p, r)` on every admitted valuation `σ`). -/
theorem offset0_admitted_clauses_unique_witness (x : BitVec 64) :
    (let (cw, pw, rw) := witness62 x
     ∃ (σ : Valuation),
       ValuationBindsInputs savedInputLayout σ cw pw rw ∧
       evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true ∧
       evalWord64Val σ rustDagOffset0WordLits = x) ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      (∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c p r ∧
        evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true ∧
        evalWord64Val σ rustDagOffset0WordLits = x) ↔
      (c, p, r) = witness62 x) ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r →
      evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true →
      evalWord64Val σ rustDagOffset0WordLits = x →
      (c, p, r) = witness62 x) := by
  have hQ140 := (offset0_dag_accepts_every_signed64_uniquely x).2
  have hFwd : ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r →
      evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true →
      evalWord64Val σ rustDagOffset0WordLits = x →
      (c, p, r) = witness62 x := by
    intro c p r σ hb hAdm hWord
    rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).2] at hAdm
    simp only [Bool.and_eq_true] at hAdm
    have hStream : evalCnf σ offset0EagerFormula.stream = true := by
      rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).1]
      exact hAdm.1
    rcases (offset0_clauses_exist_and_agree_on_all_65bit_inputs c p r).2 σ hb hStream with
      ⟨_, hcAll, _, hwVal, _, _, _⟩
    have hDagEq := offset0_graph_iff_conditions_and_reconstruct c p r
    dsimp only at hDagEq
    have hDagCond : rustDagOffset0CondLits.all
        (readLit (evalDag rustDagOffset0Defs (packInputBits c p r))) = true := by
      rw [hDagEq.1, ← hcAll, hAdm.2]
    have hDagWord : evalWord64 (evalDag rustDagOffset0Defs (packInputBits c p r))
        rustDagOffset0WordLits = x := by
      rw [hDagEq.2, ← hwVal, hWord]
    exact (hQ140 c p r).mp ⟨hDagCond, hDagWord⟩
  have hBwd : ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      (c, p, r) = witness62 x →
      ∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c p r ∧
        evalCnf σ (admittedStream offset0EagerFormula rustDagOffset0CondLits) = true ∧
        evalWord64Val σ rustDagOffset0WordLits = x := by
    intro c p r hEq
    rcases (hQ140 c p r).mpr hEq with ⟨hDagCond, hDagWord⟩
    rcases (offset0_clauses_exist_and_agree_on_all_65bit_inputs c p r).1 with ⟨σ, hb, hStream⟩
    rcases (offset0_clauses_exist_and_agree_on_all_65bit_inputs c p r).2 σ hb hStream with
      ⟨_, hcAll, _, hwVal, _, _, _⟩
    have hDagEq := offset0_graph_iff_conditions_and_reconstruct c p r
    dsimp only at hDagEq
    refine ⟨σ, hb, ?_, ?_⟩
    · rw [(eager_formula_components_and_admission_split σ offset0EagerFormula rustDagOffset0CondLits).2,
          ← evalCnf_stream_eq_evalEagerFormula]
      rw [hStream, hcAll, ← hDagEq.1, hDagCond]
      rfl
    · rw [hwVal, ← hDagEq.2, hDagWord]
  refine ⟨?_, ?_, hFwd⟩
  · rcases hw : witness62 x with ⟨cw, pw, rw⟩
    exact hBwd cw pw rw hw.symm
  · intro c p r
    constructor
    · rintro ⟨σ, hb, hAdm, hW⟩
      exact hFwd c p r σ hb hAdm hW
    · exact hBwd c p r

/-- Registered theorem 9: Admitted clause formula unique `witness62 x` bijection for Request B
    (`offset = i64::MAX` zero-origin fallback). -/
theorem offsetMax_admitted_clauses_unique_witness (x : BitVec 64) :
    (let (cw, pw, rw) := witness62 x
     ∃ (σ : Valuation),
       ValuationBindsInputs savedInputLayout σ cw pw rw ∧
       evalCnf σ (admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits) = true ∧
       evalWord64Val σ rustDagOffsetMaxWordLits = x) ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      (∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c p r ∧
        evalCnf σ (admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits) = true ∧
        evalWord64Val σ rustDagOffsetMaxWordLits = x) ↔
      (c, p, r) = witness62 x) ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ c p r →
      evalCnf σ (admittedStream offsetMaxEagerFormula rustDagOffsetMaxCondLits) = true →
      evalWord64Val σ rustDagOffsetMaxWordLits = x →
      (c, p, r) = witness62 x) := by
  rcases offset0_and_offsetMax_dags_identical with ⟨_, hw, hc, _, _⟩
  have hfEq : offsetMaxEagerFormula = offset0EagerFormula :=
    saved_requests_layout_identity_and_clause_counts.2.2.1
  rw [hfEq, hw, hc]
  exact offset0_admitted_clauses_unique_witness x

/-! ## 5. Semantic-witness negative and positive controls -/

def replaceClause (target replacement : Clause) (cls : List Clause) : List Clause :=
  cls.map (fun cl => if cl == target then replacement else cl)

def weakenClause (target : Clause) (extraLit : DagLit) (cls : List Clause) : List Clause :=
  cls.map (fun cl => if cl == target then cl ++ [extraLit] else cl)

def overrideVal (σ : Valuation) (target : PosIdx) (newVal : Bool) : Valuation :=
  fun v => if v == target then newVal else σ v

def clauseMentions (target : PosIdx) (cl : Clause) : Bool :=
  cl.any (fun lit => litVar lit == target)

private theorem evalCnf_replaceClause_of_true {σ : Valuation} {target replacement : Clause}
    {cls : List Clause} (hBase : evalCnf σ cls = true) (hRep : evalClause σ replacement = true) :
    evalCnf σ (replaceClause target replacement cls) = true := by
  unfold replaceClause
  unfold evalCnf at hBase ⊢
  induction cls with
  | nil => rfl
  | cons cl rest ih =>
    simp only [List.all_cons, Bool.and_eq_true] at hBase
    simp only [List.map_cons, List.all_cons, Bool.and_eq_true]
    refine ⟨?_, ih hBase.2⟩
    cases cl == target <;> simp [hBase.1, hRep]

private theorem evalCnf_weakenClause_of_true {σ : Valuation} {target : Clause}
    {extraLit : DagLit} {cls : List Clause} (hBase : evalCnf σ cls = true) :
    evalCnf σ (weakenClause target extraLit cls) = true := by
  unfold weakenClause
  unfold evalCnf at hBase ⊢
  induction cls with
  | nil => rfl
  | cons cl rest ih =>
    simp only [List.all_cons, Bool.and_eq_true] at hBase
    simp only [List.map_cons, List.all_cons, Bool.and_eq_true]
    refine ⟨?_, ih hBase.2⟩
    cases cl == target with
    | false => exact hBase.1
    | true => simp [evalClause_append, hBase.1]

private theorem evalClause_overrideVal_of_not_mentions {σ : Valuation} {target : PosIdx}
    {newVal : Bool} {cl : Clause} (hnot : clauseMentions target cl = false) :
    evalClause (overrideVal σ target newVal) cl = evalClause σ cl := by
  unfold clauseMentions at hnot
  unfold evalClause
  induction cl with
  | nil => rfl
  | cons lit rest ih =>
    simp only [List.any_cons, Bool.or_eq_false_iff] at hnot
    have hlit : evalLit (overrideVal σ target newVal) lit = evalLit σ lit := by
      cases lit with
      | pos v =>
        simp only [litVar] at hnot
        simp [overrideVal, hnot.1]
      | neg v =>
        simp only [litVar] at hnot
        simp [overrideVal, hnot.1]
    simp [List.any_cons, hlit, ih hnot.2]

private theorem evalCnf_overrideVal_of_filtered {σ : Valuation} {target : PosIdx}
    {newVal : Bool} {cls : List Clause}
    (hBase : evalCnf σ cls = true)
    (hFilt : evalCnf (overrideVal σ target newVal) (cls.filter (clauseMentions target)) = true) :
    evalCnf (overrideVal σ target newVal) cls = true := by
  unfold evalCnf at hBase hFilt ⊢
  induction cls with
  | nil => rfl
  | cons cl rest ih =>
    simp only [List.all_cons, Bool.and_eq_true] at hBase ⊢
    cases hm : clauseMentions target cl with
    | false =>
      simp only [List.filter, hm] at hFilt
      rw [evalClause_overrideVal_of_not_mentions hm]
      exact ⟨hBase.1, ih hBase.2 hFilt⟩
    | true =>
      simp only [List.filter, hm, List.all_cons, Bool.and_eq_true] at hFilt
      exact ⟨hFilt.1, ih hBase.2 hFilt.2⟩

private theorem binds_overrideVal_of_not_mem {L : InputLayout} {σ : Valuation}
    {c : BitVec 62} {p : BitVec 2} {r : BitVec 1} {target : PosIdx} {newVal : Bool}
    (hb : ValuationBindsInputs L σ c p r)
    (hnot : L.allVars.contains target = false) :
    ValuationBindsInputs L (overrideVal σ target newVal) c p r := by
  have map_no_target : ∀ (vs : List PosIdx),
      (∀ v ∈ vs, (v == target) = false) →
      vs.map (overrideVal σ target newVal) = vs.map σ := by
    intro vs hvs
    induction vs with
    | nil => rfl
    | cons v rest ih =>
      have hv : (v == target) = false := hvs v (List.Mem.head _)
      simp [List.map_cons, overrideVal, hv, ih (fun u hu => hvs u (List.Mem.tail _ hu))]
  have hmem_false : ∀ v ∈ L.allVars, (v == target) = false := by
    intro v hv
    cases hbeq : (v == target) with
    | false => rfl
    | true =>
      have heq : v = target := beq_iff_eq.mp hbeq
      subst heq
      have hcont : L.allVars.contains v = true := List.contains_iff_mem.mpr hv
      rw [hcont] at hnot; contradiction
  unfold InputLayout.allVars at hmem_false
  refine ⟨?_, ?_, ?_⟩
  · rw [map_no_target L.cycleVars (fun v hv => hmem_false v (List.mem_append_left _ (List.mem_append_left _ hv)))]
    exact hb.1
  · rw [map_no_target L.posVars (fun v hv => hmem_false v (List.mem_append_left _ (List.mem_append_right _ hv)))]
    exact hb.2.1
  · rw [map_no_target L.unitVars (fun v hv => hmem_false v (List.mem_append_right _ hv))]
    exact hb.2.2

/-- Gate `670` (`word[1] = xor(2, 365)`): changing Clause 4 `[+670, +2, -365]` to
    `[+670, -2, -365]` excludes the intended valuation at `(c = 1, p = 1, r = 0)` (`x = 8`) while
    preserving satisfying extensions and outputs at all five boundary anchors (`MIN, -1, 0, 1, MAX`). -/
def gate670Clause2 : Clause := [.neg (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)]
def gate670Clause4 : Clause := [.pos (posOfNat 670), .pos (posOfNat 2), .neg (posOfNat 365)]
def gate670Clause4Excluded : Clause := [.pos (posOfNat 670), .neg (posOfNat 2), .neg (posOfNat 365)]

def excludedGate670Formula : EagerFormula :=
  { offset0EagerFormula with
    gateClauses := replaceClause gate670Clause4 gate670Clause4Excluded offset0EagerFormula.gateClauses }

private theorem binds_var2_and_var365 {σ : Valuation} {c : BitVec 62} {p : BitVec 2} {r : BitVec 1}
    (hb : ValuationBindsInputs savedInputLayout σ c p r) :
    σ (posOfNat 2) = c.getLsbD 0 ∧
    σ (posOfNat 365) = p.getLsbD 0 ∧
    σ (posOfNat 366) = p.getLsbD 1 ∧
    σ (posOfNat 801) = r.getLsbD 0 := by
  rcases hb with ⟨hc, hp, hu⟩
  have h2 := congrArg (fun xs => xs[0]?) hc
  have h365 := congrArg (fun xs => xs[0]?) hp
  have h366 := congrArg (fun xs => xs[1]?) hp
  have h801 := congrArg (fun xs => xs[0]?) hu
  refine ⟨?_, ?_, ?_, ?_⟩
  · simpa [savedInputLayout] using h2
  · simpa [savedInputLayout] using h365
  · simpa [savedInputLayout] using h366
  · simpa [savedInputLayout] using h801

private theorem anchor_survives_excludedGate670 (x : BitVec 64)
    (hp0 : (witness62 x).2.1.getLsbD 0 = false) :
    let (cw, pw, rw) := witness62 x
    ∃ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ cw pw rw ∧
      evalCnf σ (admittedStream excludedGate670Formula rustDagOffset0CondLits) = true ∧
      evalWord64Val σ rustDagOffset0WordLits = x := by
  have hOrig := (offset0_admitted_clauses_unique_witness x).1
  rcases hw : witness62 x with ⟨cw, pw, rw⟩
  rw [hw] at hOrig hp0
  dsimp only at hOrig hp0 ⊢
  rcases hOrig with ⟨σ, hb, hAdm, hW⟩
  refine ⟨σ, hb, ?_, hW⟩
  rw [(eager_formula_components_and_admission_split σ _ _).2] at hAdm ⊢
  simp only [Bool.and_eq_true] at hAdm ⊢
  rcases hAdm with ⟨hEager, hConds⟩
  unfold evalEagerFormula at hEager ⊢
  simp only [Bool.and_eq_true] at hEager ⊢
  rcases hEager with ⟨⟨hT, hG⟩, hE⟩
  refine ⟨⟨⟨hT, ?_⟩, hE⟩, hConds⟩
  unfold evalGateDefs excludedGate670Formula
  dsimp only
  apply evalCnf_replaceClause_of_true hG
  have hv365 : σ (posOfNat 365) = false := by
    rw [(binds_var2_and_var365 hb).2.1, hp0]
  simp [gate670Clause4Excluded, evalClause, hv365]

/-- Registered theorem 10: Changing one literal in Gate `670` (`excludedGate670Formula`, still
    `2,515` clauses) preserves admitted extensions at all five boundary anchors (`MIN, -1, 0, 1, MAX`)
    while excluding the intended valuation `σ_dag(1, 1, 0)` at interior assignment `(1, 1, 0)` (`x = 8`)
    and admitting **no** satisfying valuation `σ : Valuation` whatsoever extending `(1, 1, 0)`. -/
theorem control_excluded_intended_valuation :
    excludedGate670Formula.stream.length = 2515 ∧
    (∀ x ∈ [BitVec.ofInt 64 I64_MIN, BitVec.ofInt 64 (-1), BitVec.ofInt 64 0,
            BitVec.ofInt 64 1, BitVec.ofInt 64 I64_MAX],
      let (cw, pw, rw) := witness62 x
      ∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ cw pw rw ∧
        evalCnf σ (admittedStream excludedGate670Formula rustDagOffset0CondLits) = true ∧
        evalWord64Val σ rustDagOffset0WordLits = x) ∧
    evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 1 1 0)))
      excludedGate670Formula.stream = false ∧
    (∀ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ 1 1 0 →
      evalCnf σ excludedGate670Formula.stream = false) := by
  have hlen : excludedGate670Formula.stream.length = 2515 := by
    have hgc : offset0EagerFormula.gateClauses.length = 2514 :=
      saved_requests_layout_identity_and_clause_counts.2.2.2.2.1
    have hec : offset0EagerFormula.extraClauses = [] := rfl
    simp [excludedGate670Formula, EagerFormula.stream, replaceClause, hec, hgc]
  have hmem2 : decide (gate670Clause2 ∈ excludedGate670Formula.stream) = true := by decide
  have hmem4 : decide (gate670Clause4Excluded ∈ excludedGate670Formula.stream) = true := by decide
  have hNoExt : ∀ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ 1 1 0 →
      evalCnf σ excludedGate670Formula.stream = false := by
    intro σ hb
    apply Bool.eq_false_iff.mpr
    intro hSat
    rcases binds_var2_and_var365 hb with ⟨hv2, hv365, _, _⟩
    have hc0 : (1 : BitVec 62).getLsbD 0 = true := by decide
    have hp0 : (1 : BitVec 2).getLsbD 0 = true := by decide
    rw [hc0] at hv2
    rw [hp0] at hv365
    have hC2 := List.all_eq_true.mp hSat gate670Clause2 (of_decide_eq_true hmem2)
    have hC4 := List.all_eq_true.mp hSat gate670Clause4Excluded (of_decide_eq_true hmem4)
    simp only [gate670Clause2, gate670Clause4Excluded, evalClause, List.any_cons, List.any_nil,
      evalLit_pos, evalLit_neg, hv2, hv365] at hC2 hC4
    cases h670 : σ (posOfNat 670) <;> simp [h670] at hC2 hC4
  have hDagBinds : ValuationBindsInputs savedInputLayout
      (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 1 1 0))) 1 1 0 := by
    have hv := validCycleEagerLayout_imp_valid offset0_valid_cycle_eager_layout
    exact (eager_clauses_characterize_graph _ _ _ _ _ hv 1 1 0).1.1
  refine ⟨hlen, ?_, hNoExt _ hDagBinds, hNoExt⟩
  intro x hx
  simp only [List.mem_cons, List.not_mem_nil, or_false] at hx
  rcases hx with rfl | rfl | rfl | rfl | rfl
  · exact anchor_survives_excludedGate670 _ (by decide)
  · exact anchor_survives_excludedGate670 _ (by decide)
  · exact anchor_survives_excludedGate670 _ (by decide)
  · exact anchor_survives_excludedGate670 _ (by decide)
  · exact anchor_survives_excludedGate670 _ (by decide)

/-- Weakening Gate `670` Clause 2 (`[-670, -2, -365]` → `[-670, -2, -365, +801]`, `2,515` clauses)
    and separately weakening Gate `368` Clause 3 (`[+368, -366, -365]` → `[+368, -366, -365, -801]`,
    `2,515` clauses). -/
def weakenedGate670Formula : EagerFormula :=
  { offset0EagerFormula with
    gateClauses := weakenClause gate670Clause2 (.pos (posOfNat 801)) offset0EagerFormula.gateClauses }

def gate368Clause3 : Clause := [.pos (posOfNat 368), .neg (posOfNat 366), .neg (posOfNat 365)]

def weakenedGate368Formula : EagerFormula :=
  { offset0EagerFormula with
    gateClauses := weakenClause gate368Clause3 (.neg (posOfNat 801)) offset0EagerFormula.gateClauses }

def semanticWitnessBad670 : Valuation :=
  overrideVal (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 1 1 1))) (posOfNat 670) true

def semanticWitnessBad368 : Valuation :=
  overrideVal (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 3 0))) (posOfNat 368) false

/-- Registered theorem 11: Weakening a gate definition preserves **all `2^65` intended valuations**
    while allowing explicit semantic witnesses with inconsistent observable output or condition values:
    1. `weakenedGate670Formula` (`2,515` clauses) is satisfied by `σ_dag(c, p, r)` for every
       `(c, p, r)`, yet `semanticWitnessBad670` at `(1, 1, 1)` (`x = 9`) satisfies all `2,515`
       clauses AND all four admission conditions while decoding observable output `11 ≠ 9`.
    2. `weakenedGate368Formula` (`2,515` clauses) is satisfied by `σ_dag(c, p, r)` for every
       `(c, p, r)`, yet `semanticWitnessBad368` at rejected tuple `(0, 3, 0)` satisfies all `2,515`
       clauses AND all four admission conditions (`true ≠ false`). -/
theorem control_weakened_definitions_allow_inconsistent_observables :
    weakenedGate670Formula.stream.length = 2515 ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate670Formula.stream = true) ∧
    ValuationBindsInputs savedInputLayout semanticWitnessBad670 1 1 1 ∧
    evalCnf semanticWitnessBad670
      (admittedStream weakenedGate670Formula rustDagOffset0CondLits) = true ∧
    evalWord64Val semanticWitnessBad670 rustDagOffset0WordLits = (11 : BitVec 64) ∧
    evalWord64 (evalDag rustDagOffset0Defs (packInputBits 1 1 1)) rustDagOffset0WordLits =
      (9 : BitVec 64) ∧
    weakenedGate368Formula.stream.length = 2515 ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate368Formula.stream = true) ∧
    ValuationBindsInputs savedInputLayout semanticWitnessBad368 0 3 0 ∧
    evalCnf semanticWitnessBad368
      (admittedStream weakenedGate368Formula rustDagOffset0CondLits) = true ∧
    rustDagOffset0CondLits.all
      (readLit (evalDag rustDagOffset0Defs (packInputBits 0 3 0))) = false := by
  have hv := validCycleEagerLayout_imp_valid offset0_valid_cycle_eager_layout
  have hgc : offset0EagerFormula.gateClauses.length = 2514 :=
    saved_requests_layout_identity_and_clause_counts.2.2.2.2.1
  have hec0 : offset0EagerFormula.extraClauses = [] := rfl
  have hlen670 : weakenedGate670Formula.stream.length = 2515 := by
    simp [weakenedGate670Formula, EagerFormula.stream, weakenClause, hec0, hgc]
  have hlen368 : weakenedGate368Formula.stream.length = 2515 := by
    simp [weakenedGate368Formula, EagerFormula.stream, weakenClause, hec0, hgc]
  have hall670 : ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate670Formula.stream = true := by
    intro c p r
    rcases (eager_clauses_characterize_graph _ _ _ _ _ hv c p r).1 with ⟨_, hT, hG, _⟩
    rw [(eager_formula_components_and_admission_split _ weakenedGate670Formula rustDagOffset0CondLits).1]
    have hT' : evalTrueClause (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate670Formula = true := hT
    have hG' : evalGateDefs (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate670Formula = true := evalCnf_weakenClause_of_true hG
    have hE' : evalExtraAssertions (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate670Formula = true := rfl
    simp [hT', hG', hE']
  have hall368 : ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate368Formula.stream = true := by
    intro c p r
    rcases (eager_clauses_characterize_graph _ _ _ _ _ hv c p r).1 with ⟨_, hT, hG, _⟩
    rw [(eager_formula_components_and_admission_split _ weakenedGate368Formula rustDagOffset0CondLits).1]
    have hT' : evalTrueClause (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate368Formula = true := hT
    have hG' : evalGateDefs (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate368Formula = true := evalCnf_weakenClause_of_true hG
    have hE' : evalExtraAssertions (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits c p r)))
        weakenedGate368Formula = true := rfl
    simp [hT', hG', hE']
  have hb111 := (eager_clauses_characterize_graph _ _ _ _ _ hv 1 1 1).1.1
  have hbBad670 : ValuationBindsInputs savedInputLayout semanticWitnessBad670 1 1 1 :=
    binds_overrideVal_of_not_mem hb111 (by decide)
  have hFilt670 : evalCnf semanticWitnessBad670
      ((admittedStream weakenedGate670Formula rustDagOffset0CondLits).filter
        (clauseMentions (posOfNat 670))) = true := by decide
  have hBaseAdm111 : evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 1 1 1)))
      (admittedStream weakenedGate670Formula rustDagOffset0CondLits) = true := by
    rw [(eager_formula_components_and_admission_split _ _ _).2,
        ← evalCnf_stream_eq_evalEagerFormula]
    rw [hall670 1 1 1]
    have hCond111 : rustDagOffset0CondLits.all
        (evalLit (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 1 1 1)))) = true := by
      rw [all_evalLit_trie]
      decide
    rw [hCond111]; rfl
  have hAdmBad670 : evalCnf semanticWitnessBad670
      (admittedStream weakenedGate670Formula rustDagOffset0CondLits) = true :=
    evalCnf_overrideVal_of_filtered hBaseAdm111 hFilt670
  have hwBad670 : evalWord64Val semanticWitnessBad670 rustDagOffset0WordLits = (11 : BitVec 64) := by
    let t111 := PosTrie.set (evalDag rustDagOffset0Defs (packInputBits 1 1 1)) (posOfNat 670) true
    have heqMap : rustDagOffset0WordLits.map (evalLit semanticWitnessBad670) =
        rustDagOffset0WordLits.map (evalLit (PosTrie.get t111)) := by
      apply List.map_congr_left
      intro lit _
      cases lit with
      | pos v =>
        by_cases hvEq : v = posOfNat 670
        · subst hvEq; simp [semanticWitnessBad670, overrideVal, t111, PosTrie.get_set_same]
        · have hne : posOfNat 670 ≠ v := fun h => hvEq h.symm
          have hbeqF : (v == posOfNat 670) = false := beq_eq_false_iff_ne.mpr hvEq
          simp [semanticWitnessBad670, overrideVal, hbeqF, t111, PosTrie.get_set_ne _ _ _ _ hne]
      | neg v =>
        by_cases hvEq : v = posOfNat 670
        · subst hvEq; simp [semanticWitnessBad670, overrideVal, t111, PosTrie.get_set_same]
        · have hne : posOfNat 670 ≠ v := fun h => hvEq h.symm
          have hbeqF : (v == posOfNat 670) = false := beq_eq_false_iff_ne.mpr hvEq
          simp [semanticWitnessBad670, overrideVal, hbeqF, t111, PosTrie.get_set_ne _ _ _ _ hne]
    rw [evalWord64Val_congr heqMap, evalWord64Val_trie]
    decide
  have hwGood111 : evalWord64 (evalDag rustDagOffset0Defs (packInputBits 1 1 1))
      rustDagOffset0WordLits = (9 : BitVec 64) := by decide
  have hb030 := (eager_clauses_characterize_graph _ _ _ _ _ hv 0 3 0).1.1
  have hbBad368 : ValuationBindsInputs savedInputLayout semanticWitnessBad368 0 3 0 :=
    binds_overrideVal_of_not_mem hb030 (by decide)
  have hFiltStream368 : evalCnf semanticWitnessBad368
      (weakenedGate368Formula.stream.filter (clauseMentions (posOfNat 368))) = true := by decide
  have hStreamBad368 : evalCnf semanticWitnessBad368 weakenedGate368Formula.stream = true :=
    evalCnf_overrideVal_of_filtered (hall368 0 3 0) hFiltStream368
  have hCondBad368 : rustDagOffset0CondLits.all (evalLit semanticWitnessBad368) = true := by
    let t030 := PosTrie.set (evalDag rustDagOffset0Defs (packInputBits 0 3 0)) (posOfNat 368) false
    have heqAll : ∀ ls : List DagLit,
        ls.all (evalLit semanticWitnessBad368) = ls.all (readLit t030) := by
      intro ls
      induction ls with
      | nil => rfl
      | cons lit rest ih =>
        have hlit : evalLit semanticWitnessBad368 lit = readLit t030 lit := by
          cases lit with
          | pos v =>
            by_cases hvEq : v = posOfNat 368
            · subst hvEq; simp [semanticWitnessBad368, overrideVal, readLit, t030, PosTrie.get_set_same]
            · have hne : posOfNat 368 ≠ v := fun h => hvEq h.symm
              have hbeqF : (v == posOfNat 368) = false := beq_eq_false_iff_ne.mpr hvEq
              simp [semanticWitnessBad368, overrideVal, hbeqF, readLit, t030, PosTrie.get_set_ne _ _ _ _ hne]
          | neg v =>
            by_cases hvEq : v = posOfNat 368
            · subst hvEq; simp [semanticWitnessBad368, overrideVal, readLit, t030, PosTrie.get_set_same]
            · have hne : posOfNat 368 ≠ v := fun h => hvEq h.symm
              have hbeqF : (v == posOfNat 368) = false := beq_eq_false_iff_ne.mpr hvEq
              simp [semanticWitnessBad368, overrideVal, hbeqF, readLit, t030, PosTrie.get_set_ne _ _ _ _ hne]
        simp [List.all_cons, hlit, ih]
    rw [heqAll]
    decide
  have hAdmBad368 : evalCnf semanticWitnessBad368
      (admittedStream weakenedGate368Formula rustDagOffset0CondLits) = true := by
    rw [(eager_formula_components_and_admission_split _ _ _).2,
        ← evalCnf_stream_eq_evalEagerFormula]
    simp [hStreamBad368, hCondBad368]
  have hGood030F : rustDagOffset0CondLits.all
      (readLit (evalDag rustDagOffset0Defs (packInputBits 0 3 0))) = false := by decide
  exact ⟨hlen670, hall670, hbBad670, hAdmBad670, hwBad670, hwGood111,
         hlen368, hall368, hbBad368, hAdmBad368, hGood030F⟩

def semanticWitnessFalse1 : Valuation :=
  overrideVal (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 0 0))) .xH false

def extraNoOddCFormula : EagerFormula :=
  reconstructEagerFormula rustDagOffset0Defs [[.neg (posOfNat 2)]]

def unsupportedIteDefs : List GateOp :=
  rustDagOffset0Defs.set 802 (.iteGate (.pos .xH) (.pos .xH) (.pos .xH))

def swappedPosLayout : InputLayout :=
  { savedInputLayout with posVars := [posOfNat 366, posOfNat 365] }

/-- Registered theorem 12: Omitted-constraint, extra-assertion, and narrow-scope rejection controls:
    1. Omitting `trueClause` (`1 0`) allows `semanticWitnessFalse1` (`σ(.xH) = false`) to satisfy all
       `2,514` `gateClauses` at `(0, 0, 0)` while violating `evalLit σ (.pos .xH) = true` and
       corrupting `partsBits64` zero-extension (`posParts64 = -4 ≠ 0`, `unitParts64 = -2 ≠ 0`).
    2. Omitting condition `-368` (`wrongAdmissionCondLits`) admits `(0, 3, 0)`, while omitting
       `-214` (`omittedFirstCondLits`), introducing an unsupported `.iteGate` (`unsupportedIteDefs`),
       or altering the numbered input layout (`swappedPosLayout`) are all explicitly rejected.
    3. Adding extra assertion `[[-2]]` (`extraNoOddCFormula`) excludes `(1, 0, 0)` (`x = 6`), while
       restoring `extraClauses = []` restores `(1, 0, 0)`. -/
theorem control_omitted_constraints_and_extra_assertions :
    ValuationBindsInputs savedInputLayout semanticWitnessFalse1 0 0 0 ∧
    evalCnf semanticWitnessFalse1 offset0EagerFormula.gateClauses = true ∧
    evalLit semanticWitnessFalse1 (.pos .xH) = false ∧
    evalWord64Val semanticWitnessFalse1 savedInputLayout.posParts64 = BitVec.ofInt 64 (-4) ∧
    evalWord64Val semanticWitnessFalse1 savedInputLayout.unitParts64 = BitVec.ofInt 64 (-2) ∧
    validCycleEagerLayout savedInputLayout rustDagOffset0Defs
      rustDagOffset0WordLits omittedFirstCondLits [] = false ∧
    validEagerGraphLayout savedInputLayout unsupportedIteDefs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = false ∧
    validCycleEagerLayout swappedPosLayout rustDagOffset0Defs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = false ∧
    evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 3 0)))
      (admittedStream offset0EagerFormula wrongAdmissionCondLits) = true ∧
    (∀ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ 1 0 0 →
      evalCnf σ extraNoOddCFormula.stream = false) ∧
    (∃ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ 1 0 0 ∧
      evalCnf σ offset0EagerFormula.stream = true) := by
  have hv := validCycleEagerLayout_imp_valid offset0_valid_cycle_eager_layout
  rcases (eager_clauses_characterize_graph _ _ _ _ _ hv 0 0 0).1 with ⟨hb000, _, hG000, _⟩
  have hbF1 : ValuationBindsInputs savedInputLayout semanticWitnessFalse1 0 0 0 :=
    binds_overrideVal_of_not_mem hb000 (by decide)
  have hFilt1 : evalCnf semanticWitnessFalse1
      (offset0EagerFormula.gateClauses.filter (clauseMentions .xH)) = true := by decide
  have hGF1 : evalCnf semanticWitnessFalse1 offset0EagerFormula.gateClauses = true :=
    evalCnf_overrideVal_of_filtered hG000 hFilt1
  have hLitF1 : evalLit semanticWitnessFalse1 (.pos .xH) = false := by
    simp [semanticWitnessFalse1, overrideVal]
  have hPosF1 : evalWord64Val semanticWitnessFalse1 savedInputLayout.posParts64 =
      BitVec.ofInt 64 (-4) := by
    rw [evalWord64Val_eq_packBoolList]
    have hbs : savedInputLayout.posParts64.map (evalLit semanticWitnessFalse1) =
        [false, false] ++ List.replicate 62 true := by
      unfold InputLayout.posParts64
      have hpLen : savedInputLayout.posVars.length = 2 := by decide
      rw [List.map_append, map_pos_evalLit, hbF1.2.1, hpLen, List.map_replicate]
      simp [semanticWitnessFalse1, overrideVal]
    rw [hbs]; decide
  have hUnitF1 : evalWord64Val semanticWitnessFalse1 savedInputLayout.unitParts64 =
      BitVec.ofInt 64 (-2) := by
    rw [evalWord64Val_eq_packBoolList]
    have hbs : savedInputLayout.unitParts64.map (evalLit semanticWitnessFalse1) =
        [false] ++ List.replicate 63 true := by
      unfold InputLayout.unitParts64
      have huLen : savedInputLayout.unitVars.length = 1 := by decide
      rw [List.map_append, map_pos_evalLit, hbF1.2.2, huLen, List.map_replicate]
      simp [semanticWitnessFalse1, overrideVal]
    rw [hbs]; decide
  have hOmit1 : validCycleEagerLayout savedInputLayout rustDagOffset0Defs
      rustDagOffset0WordLits omittedFirstCondLits [] = false := by
    have hlenF : (omittedFirstCondLits.length == 4) = false := by decide
    simp [validCycleEagerLayout, hlenF]
  have hRejIte : validEagerGraphLayout savedInputLayout unsupportedIteDefs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = false := by decide
  have hRejSwapPos : validCycleEagerLayout swappedPosLayout rustDagOffset0Defs
      rustDagOffset0WordLits rustDagOffset0CondLits [] = false := by decide
  have hWrongAdm : evalCnf (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 3 0)))
      (admittedStream offset0EagerFormula wrongAdmissionCondLits) = true := by
    rcases (eager_clauses_characterize_graph _ _ _ _ _ hv 0 3 0).1 with ⟨_, _, _, hSat030⟩
    rw [(eager_formula_components_and_admission_split _ _ _).2]
    have hE030 : evalEagerFormula (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 3 0)))
        offset0EagerFormula = true := hSat030 rfl
    rw [hE030]
    have hCondW : wrongAdmissionCondLits.all
        (evalLit (PosTrie.get (evalDag rustDagOffset0Defs (packInputBits 0 3 0)))) = true := by
      rw [all_evalLit_trie]
      decide
    rw [hCondW]; rfl
  have hExtraNo : ∀ (σ : Valuation),
      ValuationBindsInputs savedInputLayout σ 1 0 0 →
      evalCnf σ extraNoOddCFormula.stream = false := by
    intro σ hb
    rw [(eager_formula_components_and_admission_split σ extraNoOddCFormula []).1]
    have hv2 : σ (posOfNat 2) = true := by
      rw [(binds_var2_and_var365 hb).1]; decide
    have hexF : evalExtraAssertions σ extraNoOddCFormula = false := by
      simp [extraNoOddCFormula, reconstructEagerFormula, evalExtraAssertions, evalCnf,
        evalClause, hv2]
    rw [hexF]; simp
  exact ⟨hbF1, hGF1, hLitF1, hPosF1, hUnitF1, hOmit1, hRejIte, hRejSwapPos,
         hWrongAdm, hExtraNo, (offset0_clauses_exist_and_agree_on_all_65bit_inputs 1 0 0).1⟩

def reorderedOffset0Stream : List Clause :=
  offset0EagerFormula.trueClause :: (offset0EagerFormula.gateClauses.reverse.map List.reverse)

def restoredEagerFormula : EagerFormula :=
  reconstructEagerFormula restoredOffset0Defs []

private theorem evalCnf_map_reverse (σ : Valuation) :
    ∀ (cls : List Clause), evalCnf σ (cls.map List.reverse) = evalCnf σ cls
  | [] => rfl
  | cl :: rest => by
    unfold evalCnf
    rw [List.map_cons, List.all_cons, List.all_cons, evalClause_reverse]
    exact congrArg (evalClause σ cl && ·) (evalCnf_map_reverse σ rest)

private theorem list_all_reverse {α : Type} (f : α → Bool) :
    ∀ (xs : List α), xs.reverse.all f = xs.all f
  | [] => rfl
  | x :: rest => by simp [List.all_append, List.all_cons, list_all_reverse f rest, Bool.and_comm]

/-- Registered theorem 13: Reordered equivalent clauses and restored/transformed graph controls:
    1. `reorderedOffset0Stream` (reversed gate clauses with reversed literals) is syntactically
       distinct (`≠ offset0EagerFormula.stream`, hence byte-distinct) yet universally semantically
       equivalent for **every** valuation `σ : Valuation`.
    2. `restoredEagerFormula` (reconstructed from `restoredOffset0Defs` with commuted `and`/`xor`
       operands) has a distinct clause stream, passes `validCycleEagerLayout`, and satisfies
       universal `2^65` existence and exact agreement with `CircuitConditionsHold` and
       `CircuitReconstruct64`. -/
theorem control_reordered_and_restored_clauses :
    reorderedOffset0Stream ≠ offset0EagerFormula.stream ∧
    (∀ (σ : Valuation), evalCnf σ reorderedOffset0Stream = evalCnf σ offset0EagerFormula.stream) ∧
    restoredEagerFormula.stream ≠ offset0EagerFormula.stream ∧
    validCycleEagerLayout savedInputLayout restoredOffset0Defs
      rustDagOffset0WordLits restoredOffset0CondLits [] = true ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      (∃ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c p r ∧
        evalCnf σ restoredEagerFormula.stream = true) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputs savedInputLayout σ c p r →
        evalCnf σ restoredEagerFormula.stream = true →
        rustDagOffset0CondLits.all (evalLit σ) = CircuitConditionsHold rustExportedOffset0 c p r ∧
        evalWord64Val σ rustDagOffset0WordLits = CircuitReconstruct64 rustExportedOffset0 c p r)) := by
  have hneReord : decide (reorderedOffset0Stream ≠ offset0EagerFormula.stream) = true := by decide
  have heqReord : ∀ (σ : Valuation),
      evalCnf σ reorderedOffset0Stream = evalCnf σ offset0EagerFormula.stream := by
    intro σ
    unfold reorderedOffset0Stream EagerFormula.stream
    have hec : offset0EagerFormula.extraClauses = [] := rfl
    rw [hec, List.append_nil, evalCnf_cons, evalCnf_cons]
    exact congrArg (evalClause σ offset0EagerFormula.trueClause && ·)
      (by rw [evalCnf_map_reverse, evalCnf_reverse])
  have hneRest : decide (restoredEagerFormula.stream ≠ offset0EagerFormula.stream) = true := by decide
  have hvRest : validCycleEagerLayout savedInputLayout restoredOffset0Defs
      rustDagOffset0WordLits restoredOffset0CondLits [] = true := by decide
  refine ⟨of_decide_eq_true hneReord, heqReord, of_decide_eq_true hneRest, hvRest, ?_⟩
  intro c p r
  have hvG := validCycleEagerLayout_imp_valid hvRest
  rcases eager_clauses_characterize_graph savedInputLayout restoredOffset0Defs
    rustDagOffset0WordLits restoredOffset0CondLits [] hvG c p r with ⟨⟨hbDag, _, _, hSatDag⟩, hUniq⟩
  have hRestGraph :=
    control_wrong_admission_and_restored_graph.2.2.2.2.2.2.2.2.2.2.2.2.2.2 c p r
  dsimp only at hRestGraph
  refine ⟨⟨PosTrie.get (evalDag restoredOffset0Defs (packInputBits c p r)), hbDag, ?_⟩, ?_⟩
  · rw [(eager_formula_components_and_admission_split _ restoredEagerFormula []).1]
    exact hSatDag rfl
  · intro σ hbσ hCnfσ
    rw [(eager_formula_components_and_admission_split σ restoredEagerFormula []).1] at hCnfσ
    simp only [Bool.and_eq_true] at hCnfσ
    rcases hUniq σ hbσ hCnfσ.1.1 hCnfσ.1.2 with ⟨_, hcAll, _, hwVal, _, _, _, _⟩
    have hcRev : restoredOffset0CondLits.all (evalLit σ) = rustDagOffset0CondLits.all (evalLit σ) :=
      list_all_reverse (evalLit σ) rustDagOffset0CondLits
    rw [hcRev] at hcAll
    rw [hcAll, hRestGraph.1]
    rw [hwVal, hRestGraph.2]
    exact ⟨rfl, rfl⟩

end GateClauseEquiv
