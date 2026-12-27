import CycleEncoding
import ExportedBridge

/-!
# Universal `2^65` Gate-Graph Equivalence for Q114's Saved `Blaster::cycled` DAGs (Q140)

Consumes the landed Q114 modules (`CycleEncoding` and `ExportedBridge`) read-only and proves inside
the Lean 4.36.0 kernel under `foundational-v1` (zero `bv_decide`, `native_decide`, or `sorry`) that
both saved 803-entry Boolean gate graphs (`rustDagOffset0*` and `rustDagOffsetMax*`):

1. Pass strict structural well-formedness (`wellFormedDag 65` and the 4-condition cycle interface
   check `wellFormedCycleInterface`), ruling out missing inputs `1..65`, out-of-range inputs,
   `.unused` holes after index `0`, forward or self references, wrong output or condition arities
   (such as omitting one of the 64 output literals or one of the 4 condition literals), and
   dangling output/condition literals, so strict `Option`-valued evaluation (`evalDagStrict`)
   succeeds without default-Boolean repair and agrees identically with Q114's `evalDag`.
2. For arbitrary `(c : BitVec 62) (p : BitVec 2) (r : BitVec 1)` **before** restrictions, bound to
   `packInputBits`, satisfy two-way condition equivalence with `CircuitConditionsHold` (covering
   all admitted tuples and all rejected tuples including `p = 3` and the eight 64-bit wrap edge
   sums) and decode the exact 64-bit word `CircuitReconstruct64`.
3. Accept every `x : BitVec 64` via `dagAcceptsWitness` and admit `(c, p, r)` decoding `x` **if and
   only if** `(c, p, r) = witness62 x`.
4. Expose well-formed interior permutations (`42 ↔ 43` output swap preserving all five Q114 points
   and the `2^64` output set) and wrong-admission mutations, while verifying a valid
   restored/transformed graph with distinct gate definitions and condition ordering.
-/

namespace CycleGraphEquiv

open CycleEncoding ExportedBridge

set_option maxRecDepth 32768
set_option maxHeartbeats 800000

/-! ## 1. `PosIdx` / `PosTrie` / `IdxTrie` structural lemmas -/

theorem PosIdx.toNat_pos (p : PosIdx) : 1 ≤ p.toNat := by
  induction p with
  | xH => decide
  | xO _ _ => simp only [PosIdx.toNat]; omega
  | xI _ _ => simp only [PosIdx.toNat]; omega

theorem PosIdx.toNat_succ (p : PosIdx) : (PosIdx.succ p).toNat = p.toNat + 1 := by
  induction p with
  | xH => rfl
  | xO _ _ => simp only [PosIdx.succ, PosIdx.toNat]
  | xI _ ih => simp only [PosIdx.succ, PosIdx.toNat, ih]; omega

theorem posIdx_eq_of_toNat_eq : ∀ {p q : PosIdx}, p.toNat = q.toNat → p = q
  | .xH, .xH, _ => rfl
  | .xH, .xO q, h => by have := PosIdx.toNat_pos q; simp only [PosIdx.toNat] at h; omega
  | .xH, .xI q, h => by have := PosIdx.toNat_pos q; simp only [PosIdx.toNat] at h; omega
  | .xO p, .xH, h => by have := PosIdx.toNat_pos p; simp only [PosIdx.toNat] at h; omega
  | .xI p, .xH, h => by have := PosIdx.toNat_pos p; simp only [PosIdx.toNat] at h; omega
  | .xO _, .xO _, h => by
      simp only [PosIdx.toNat] at h
      exact congrArg PosIdx.xO (posIdx_eq_of_toNat_eq (by omega))
  | .xO _, .xI _, h => by simp only [PosIdx.toNat] at h; omega
  | .xI _, .xO _, h => by simp only [PosIdx.toNat] at h; omega
  | .xI _, .xI _, h => by
      simp only [PosIdx.toNat] at h
      exact congrArg PosIdx.xI (posIdx_eq_of_toNat_eq (by omega))

def posOfNat : Nat → PosIdx
  | 0 => .xH
  | 1 => .xH
  | k + 2 => PosIdx.succ (posOfNat (k + 1))

theorem posOfNat_toNat (n : Nat) (h : 1 ≤ n) : (posOfNat n).toNat = n := by
  induction n with
  | zero => omega
  | succ m ih =>
    cases m with
    | zero => rfl
    | succ k =>
      simp only [posOfNat, PosIdx.toNat_succ]
      rw [ih (by omega)]

theorem PosTrie.get_empty (p : PosIdx) : PosTrie.get .empty p = false := by
  cases p <;> rfl

theorem PosTrie.get_set_same (t : PosTrie) (p : PosIdx) (b : Bool) :
    PosTrie.get (PosTrie.set t p b) p = b := by
  induction p generalizing t with
  | xH => cases t <;> rfl
  | xO p ih =>
    cases t with
    | empty => exact ih .empty
    | node _ l _ => exact ih l
  | xI p ih =>
    cases t with
    | empty => exact ih .empty
    | node _ _ r => exact ih r

theorem PosTrie.get_set_ne (t : PosTrie) (p q : PosIdx) (b : Bool) (hne : p ≠ q) :
    PosTrie.get (PosTrie.set t p b) q = PosTrie.get t q := by
  induction p generalizing t q with
  | xH =>
    cases q with
    | xH => exact False.elim (hne rfl)
    | xO _ => cases t <;> simp [PosTrie.set, PosTrie.get]
    | xI _ => cases t <;> simp [PosTrie.set, PosTrie.get]
  | xO p ih =>
    cases q with
    | xH => cases t <;> rfl
    | xO q =>
      have hne' : p ≠ q := fun h => hne (congrArg PosIdx.xO h)
      cases t with
      | empty => simpa [PosTrie.set, PosTrie.get, PosTrie.get_empty] using ih .empty q hne'
      | node _ l _ => exact ih l q hne'
    | xI _ => cases t <;> simp [PosTrie.set, PosTrie.get]
  | xI p ih =>
    cases q with
    | xH => cases t <;> rfl
    | xO _ => cases t <;> simp [PosTrie.set, PosTrie.get]
    | xI q =>
      have hne' : p ≠ q := fun h => hne (congrArg PosIdx.xI h)
      cases t with
      | empty => simpa [PosTrie.set, PosTrie.get, PosTrie.get_empty] using ih .empty q hne'
      | node _ _ r => exact ih r q hne'

/-- Partial (`Option`-backed) trie over `PosIdx`, returning `none` on every unpopulated key so
    missing inputs, forward references, or dangling literals are never repaired by a default `false`. -/
inductive IdxTrie (α : Type) where
  | empty
  | node (here : Option α) (b0 b1 : IdxTrie α)
  deriving Repr, DecidableEq

def IdxTrie.get : IdxTrie α → PosIdx → Option α
  | .empty, _ => none
  | .node h _ _, .xH => h
  | .node _ l _, .xO p => IdxTrie.get l p
  | .node _ _ r, .xI p => IdxTrie.get r p

def IdxTrie.set : IdxTrie α → PosIdx → α → IdxTrie α
  | .empty, .xH, v => .node (some v) .empty .empty
  | .empty, .xO p, v => .node none (IdxTrie.set .empty p v) .empty
  | .empty, .xI p, v => .node none .empty (IdxTrie.set .empty p v)
  | .node _ l r, .xH, v => .node (some v) l r
  | .node h l r, .xO p, v => .node h (IdxTrie.set l p v) r
  | .node h l r, .xI p, v => .node h l (IdxTrie.set r p v)

theorem IdxTrie.get_empty (p : PosIdx) : IdxTrie.get (.empty : IdxTrie α) p = none := by
  cases p <;> rfl

theorem IdxTrie.get_set_same (t : IdxTrie α) (p : PosIdx) (v : α) :
    IdxTrie.get (IdxTrie.set t p v) p = some v := by
  induction p generalizing t with
  | xH => cases t <;> rfl
  | xO p ih =>
    cases t with
    | empty => exact ih .empty
    | node _ l _ => exact ih l
  | xI p ih =>
    cases t with
    | empty => exact ih .empty
    | node _ _ r => exact ih r

theorem IdxTrie.get_set_ne (t : IdxTrie α) (p q : PosIdx) (v : α) (hne : p ≠ q) :
    IdxTrie.get (IdxTrie.set t p v) q = IdxTrie.get t q := by
  induction p generalizing t q with
  | xH =>
    cases q with
    | xH => exact False.elim (hne rfl)
    | xO _ => cases t <;> simp [IdxTrie.set, IdxTrie.get]
    | xI _ => cases t <;> simp [IdxTrie.set, IdxTrie.get]
  | xO p ih =>
    cases q with
    | xH => cases t <;> rfl
    | xO q =>
      have hne' : p ≠ q := fun h => hne (congrArg PosIdx.xO h)
      cases t with
      | empty => simpa [IdxTrie.set, IdxTrie.get, IdxTrie.get_empty] using ih .empty q hne'
      | node _ l _ => exact ih l q hne'
    | xI _ => cases t <;> simp [IdxTrie.set, IdxTrie.get]
  | xI p ih =>
    cases q with
    | xH => cases t <;> rfl
    | xO _ => cases t <;> simp [IdxTrie.set, IdxTrie.get]
    | xI q =>
      have hne' : p ≠ q := fun h => hne (congrArg PosIdx.xI h)
      cases t with
      | empty => simpa [IdxTrie.set, IdxTrie.get, IdxTrie.get_empty] using ih .empty q hne'
      | node _ _ r => exact ih r q hne'

/-! ## 2. Strict graph well-formedness and zero-default-repair evaluator (`evalDagStrict`) -/

def litVar : DagLit → PosIdx
  | .pos v => v
  | .neg v => v

def readLitStrict (vals : IdxTrie Bool) : DagLit → Option Bool
  | .pos v => vals.get v
  | .neg v => (vals.get v).map Bool.not

def packEnvStrict (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : IdxTrie Bool :=
  let bits : List Bool :=
    (List.range 62).map (fun i => c.getLsbD i) ++ [p.getLsbD 0, p.getLsbD 1, r.getLsbD 0]
  (bits.foldl (init := (PosIdx.xH, IdxTrie.empty)) fun (idx, acc) b =>
    (PosIdx.succ idx, acc.set idx b)).2

def domOfCount (n : Nat) : IdxTrie Unit :=
  ((List.range n).foldl (init := (PosIdx.xH, IdxTrie.empty)) fun (idx, acc) _ =>
    (PosIdx.succ idx, acc.set idx ())).2

def allInputsSeen (seen : IdxTrie Unit) (numInputs : Nat) : Bool :=
  (List.range numInputs).all fun i => (seen.get (posOfNat (i + 1))).isSome

def checkDagDomStep (envDom : IdxTrie Unit)
    (state : Option (PosIdx × IdxTrie Unit × IdxTrie Unit)) (op : GateOp) :
    Option (PosIdx × IdxTrie Unit × IdxTrie Unit) :=
  match state with
  | none => none
  | some (idx, defDom, seenIn) =>
    match op with
    | .unused => none
    | .constTrue => some (PosIdx.succ idx, defDom.set idx (), seenIn)
    | .input bp =>
      match envDom.get bp with
      | none => none
      | some () => some (PosIdx.succ idx, defDom.set idx (), seenIn.set bp ())
    | .andGate x y =>
      match defDom.get (litVar x), defDom.get (litVar y) with
      | some (), some () => some (PosIdx.succ idx, defDom.set idx (), seenIn)
      | _, _ => none
    | .xorGate x y =>
      match defDom.get (litVar x), defDom.get (litVar y) with
      | some (), some () => some (PosIdx.succ idx, defDom.set idx (), seenIn)
      | _, _ => none
    | .iteGate c x y =>
      match defDom.get (litVar c), defDom.get (litVar x), defDom.get (litVar y) with
      | some (), some (), some () => some (PosIdx.succ idx, defDom.set idx (), seenIn)
      | _, _, _ => none

/-- Generic structural DAG well-formedness check:
    1. Slot 0 is `.unused` and no slot `≥ 1` is `.unused`.
    2. Every `.input bp` is in `1..numInputs`, and ALL `1..numInputs` appear in `defs` (no missing inputs).
    3. Every gate operand references a strictly earlier defined gate `1 ≤ v < idx` (no forward references).
    4. `wordLits` has length 64, `condLits` is non-empty (`≥ 1`), and every output/condition literal
       references a defined gate `1 ≤ v < defs.length` (no empty condition list, truncated output
       word, or dangling output/condition literals).
    Note: generic `wellFormedDag` permits any non-empty condition list; enforcing the 4-condition
    saved cycle interface (catching a 3-of-4 condition omission) belongs to
    `wellFormedCycleInterface` and `verifyCycleGraph`. -/
def wellFormedDag (numInputs : Nat) (defs : List GateOp) (wordLits condLits : List DagLit) : Bool :=
  if defs.head? == some .unused then
    let envDom := domOfCount numInputs
    match defs.tail.foldl (checkDagDomStep envDom) (some (PosIdx.xH, IdxTrie.empty, IdxTrie.empty)) with
    | none => false
    | some (_, defDom, seenIn) =>
      allInputsSeen seenIn numInputs &&
      (wordLits.length == 64) &&
      (!condLits.isEmpty) &&
      wordLits.all (fun lit => (defDom.get (litVar lit)).isSome) &&
      condLits.all (fun lit => (defDom.get (litVar lit)).isSome)
  else false

/-- Cycle-encoding interface shape check: requires `wellFormedDag 65` AND the exact 4-condition
    arity (`condLits.length == 4`) of Q114's saved `Blaster::cycled` interface, catching omissions
    of a condition literal (such as dropping the lower count bound `-214`) that remain non-empty and
    in-range under generic `wellFormedDag`. -/
def wellFormedCycleInterface (defs : List GateOp) (wordLits condLits : List DagLit) : Bool :=
  wellFormedDag 65 defs wordLits condLits && (condLits.length == 4)

def evalDagStrictStep (env : IdxTrie Bool)
    (state : Option (PosIdx × IdxTrie Bool)) (op : GateOp) :
    Option (PosIdx × IdxTrie Bool) :=
  match state with
  | none => none
  | some (idx, vals) =>
    let valOpt : Option Bool := match op with
      | .unused => none
      | .constTrue => some true
      | .input bp => env.get bp
      | .andGate x y =>
        match readLitStrict vals x, readLitStrict vals y with
        | some vx, some vy => some (vx && vy)
        | _, _ => none
      | .xorGate x y =>
        match readLitStrict vals x, readLitStrict vals y with
        | some vx, some vy => some (xor vx vy)
        | _, _ => none
      | .iteGate c x y =>
        match readLitStrict vals c, readLitStrict vals x, readLitStrict vals y with
        | some vc, some vx, some vy => some (if vc then vx else vy)
        | _, _, _ => none
    match valOpt with
    | none => none
    | some b => some (PosIdx.succ idx, vals.set idx b)

def mapMReadStrict (vals : IdxTrie Bool) : List DagLit → Option (List Bool)
  | [] => some []
  | lit :: rest =>
    match readLitStrict vals lit, mapMReadStrict vals rest with
    | some b, some bs => some (b :: bs)
    | _, _ => none

def packBoolList (bs : List Bool) : Nat :=
  bs.foldr (init := 0) fun b hi => hi * 2 + (if b then 1 else 0)

/-- Strict `Option`-returning evaluator that rejects any incomplete or malformed graph with `none`
    instead of repairing missing values with `false`. -/
def evalDagStrict (numInputs : Nat) (defs : List GateOp) (wordLits condLits : List DagLit)
    (env : IdxTrie Bool) : Option (Bool × BitVec 64) :=
  if wellFormedDag numInputs defs wordLits condLits then
    match defs.tail.foldl (evalDagStrictStep env) (some (PosIdx.xH, IdxTrie.empty)) with
    | none => none
    | some (_, vals) =>
      match mapMReadStrict vals condLits, mapMReadStrict vals wordLits with
      | some cbs, some wbs =>
        some (cbs.all id, BitVec.ofNat 64 (packBoolList wbs))
      | _, _ => none
  else none

private def DomMatches (dom : IdxTrie Unit) (vals : IdxTrie Bool) : Prop :=
  ∀ p, (dom.get p).isSome = (vals.get p).isSome

private def StrictAgrees (st : IdxTrie Bool) (pt : PosTrie) : Prop :=
  ∀ p b, st.get p = some b → PosTrie.get pt p = b

private theorem domMatches_empty : DomMatches .empty .empty := fun _ => rfl

private theorem strictAgrees_empty (pt : PosTrie) : StrictAgrees .empty pt := by
  intro p b h; rw [IdxTrie.get_empty] at h; contradiction

private theorem domMatches_set {dom : IdxTrie Unit} {vals : IdxTrie Bool}
    (h : DomMatches dom vals) (idx : PosIdx) (b : Bool) :
    DomMatches (dom.set idx ()) (vals.set idx b) := by
  intro p
  by_cases hp : idx = p
  · subst hp; simp [IdxTrie.get_set_same]
  · rw [IdxTrie.get_set_ne _ _ _ _ hp, IdxTrie.get_set_ne _ _ _ _ hp]; exact h p

private theorem strictAgrees_set {st : IdxTrie Bool} {pt : PosTrie}
    (h : StrictAgrees st pt) (idx : PosIdx) (b : Bool) :
    StrictAgrees (st.set idx b) (PosTrie.set pt idx b) := by
  intro p v hv
  by_cases hp : idx = p
  · subst hp
    rw [IdxTrie.get_set_same] at hv
    injection hv with hv'
    subst hv'
    exact PosTrie.get_set_same pt idx b
  · rw [IdxTrie.get_set_ne _ _ _ _ hp] at hv
    rw [PosTrie.get_set_ne pt idx p b hp]
    exact h p v hv

private theorem fold_pack_inv {β : Type} (bs : List Bool) :
    ∀ (us : List β) (_hlen : us.length = bs.length)
      (idx : PosIdx) (dom : IdxTrie Unit) (st : IdxTrie Bool) (pt : PosTrie),
      DomMatches dom st → StrictAgrees st pt →
      DomMatches
        (us.foldl (init := (idx, dom)) fun (i, d) _ => (PosIdx.succ i, d.set i ())).2
        (bs.foldl (init := (idx, st)) fun (i, s) b => (PosIdx.succ i, s.set i b)).2 ∧
      StrictAgrees
        (bs.foldl (init := (idx, st)) fun (i, s) b => (PosIdx.succ i, s.set i b)).2
        (bs.foldl (init := (idx, pt)) fun (i, s) b => (PosIdx.succ i, PosTrie.set s i b)).2 := by
  induction bs with
  | nil =>
    intro us hlen idx dom st pt hd ha
    cases us with
    | nil => exact ⟨hd, ha⟩
    | cons _ _ => simp at hlen
  | cons b rest ih =>
    intro us hlen idx dom st pt hd ha
    cases us with
    | nil => simp at hlen
    | cons _ urest =>
      simp only [List.length_cons] at hlen
      exact ih urest (by omega) (PosIdx.succ idx) (dom.set idx ()) (st.set idx b)
        (PosTrie.set pt idx b) (domMatches_set hd idx b) (strictAgrees_set ha idx b)

private theorem packEnvStrict_matches_and_agrees (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    DomMatches (domOfCount 65) (packEnvStrict c p r) ∧
    StrictAgrees (packEnvStrict c p r) (packInputBits c p r) := by
  unfold domOfCount packEnvStrict packInputBits
  dsimp only
  let bits : List Bool :=
    (List.range 62).map (fun i => c.getLsbD i) ++ [p.getLsbD 0, p.getLsbD 1, r.getLsbD 0]
  have hlen : (List.range 65).length = bits.length := by
    simp only [bits, List.length_append, List.length_map, List.length_range, List.length_cons,
      List.length_nil]
  exact fold_pack_inv bits (List.range 65) hlen PosIdx.xH .empty .empty .empty
    domMatches_empty (strictAgrees_empty .empty)

private theorem readLitStrict_of_dom_agrees {dom : IdxTrie Unit} {st : IdxTrie Bool} {pt : PosTrie}
    (hd : DomMatches dom st) (ha : StrictAgrees st pt) (lit : DagLit)
    (hdef : dom.get (litVar lit) = some ()) :
    readLitStrict st lit = some (readLit pt lit) := by
  have hsome : (st.get (litVar lit)).isSome = true := by
    rw [← hd (litVar lit), hdef]; rfl
  cases hget : st.get (litVar lit) with
  | none => rw [hget] at hsome; simp at hsome
  | some b =>
    have hpt : PosTrie.get pt (litVar lit) = b := ha (litVar lit) b hget
    cases lit with
    | pos v =>
      simp only [litVar] at hget hpt
      simp [readLitStrict, readLit, hget, hpt]
    | neg v =>
      simp only [litVar] at hget hpt
      simp [readLitStrict, readLit, hget, hpt]

private theorem fold_dag_strict_agrees
    {envDom : IdxTrie Unit} {env : IdxTrie Bool} {inPt : PosTrie}
    (hEnvDom : DomMatches envDom env) (hEnvAg : StrictAgrees env inPt) :
    ∀ (ops : List GateOp) (idx : PosIdx) (defDom seenIn : IdxTrie Unit)
      (st : IdxTrie Bool) (pt : PosTrie),
      DomMatches defDom st → StrictAgrees st pt →
      ∀ {idxEnd : PosIdx} {defDomEnd seenEnd : IdxTrie Unit},
        ops.foldl (checkDagDomStep envDom) (some (idx, defDom, seenIn)) =
          some (idxEnd, defDomEnd, seenEnd) →
        ∃ stEnd,
          ops.foldl (evalDagStrictStep env) (some (idx, st)) = some (idxEnd, stEnd) ∧
          DomMatches defDomEnd stEnd ∧
          StrictAgrees stEnd
            ((ops.foldl (init := (idx, pt)) fun (i, vals) op =>
              let b := match op with
                | .unused => false
                | .constTrue => true
                | .input bp => PosTrie.get inPt bp
                | .andGate x y => readLit vals x && readLit vals y
                | .xorGate x y => xor (readLit vals x) (readLit vals y)
                | .iteGate c x y => if readLit vals c then readLit vals x else readLit vals y
              (PosIdx.succ i, PosTrie.set vals i b)).2) := by
  intro ops
  induction ops with
  | nil =>
    intro idx defDom seenIn st pt hd ha idxEnd defDomEnd seenEnd hfold
    simp only [List.foldl] at hfold
    injection hfold with htuple
    rcases Prod.mk.inj htuple with ⟨rfl, hpair2⟩
    rcases Prod.mk.inj hpair2 with ⟨rfl, rfl⟩
    exact ⟨st, rfl, hd, ha⟩
  | cons op rest ih =>
    intro idx defDom seenIn st pt hd ha idxEnd defDomEnd seenEnd hfold
    simp only [List.foldl] at hfold
    cases op with
    | unused =>
      have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
        clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
      simp [checkDagDomStep, hnone] at hfold
    | constTrue =>
      simp only [checkDagDomStep] at hfold
      simpa [evalDagStrictStep] using
        ih (PosIdx.succ idx) (defDom.set idx ()) seenIn (st.set idx true)
          (PosTrie.set pt idx true) (domMatches_set hd idx true) (strictAgrees_set ha idx true) hfold
    | input bp =>
      simp only [checkDagDomStep] at hfold
      cases hbp : envDom.get bp with
      | none =>
        rw [hbp] at hfold
        have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
          clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
        rw [hnone] at hfold; simp at hfold
      | some u =>
        cases u
        rw [hbp] at hfold
        have hsome : (env.get bp).isSome = true := by rw [← hEnvDom bp, hbp]; rfl
        cases he : env.get bp with
        | none => rw [he] at hsome; simp at hsome
        | some b =>
          have hpt : PosTrie.get inPt bp = b := hEnvAg bp b he
          simpa [evalDagStrictStep, he, hpt] using
            ih (PosIdx.succ idx) (defDom.set idx ()) (seenIn.set bp ()) (st.set idx b)
              (PosTrie.set pt idx b) (domMatches_set hd idx b) (strictAgrees_set ha idx b) hfold
    | andGate x y =>
      simp only [checkDagDomStep] at hfold
      cases hx : defDom.get (litVar x) with
      | none =>
        rw [hx] at hfold
        have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
          clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
        rw [hnone] at hfold; simp at hfold
      | some ux =>
        cases ux
        cases hy : defDom.get (litVar y) with
        | none =>
          rw [hx, hy] at hfold
          have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
            clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
          rw [hnone] at hfold; simp at hfold
        | some uy =>
          cases uy
          rw [hx, hy] at hfold
          have rx := readLitStrict_of_dom_agrees hd ha x hx
          have ry := readLitStrict_of_dom_agrees hd ha y hy
          let b := readLit pt x && readLit pt y
          simpa [evalDagStrictStep, rx, ry, b] using
            ih (PosIdx.succ idx) (defDom.set idx ()) seenIn (st.set idx b)
              (PosTrie.set pt idx b) (domMatches_set hd idx b) (strictAgrees_set ha idx b) hfold
    | xorGate x y =>
      simp only [checkDagDomStep] at hfold
      cases hx : defDom.get (litVar x) with
      | none =>
        rw [hx] at hfold
        have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
          clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
        rw [hnone] at hfold; simp at hfold
      | some ux =>
        cases ux
        cases hy : defDom.get (litVar y) with
        | none =>
          rw [hx, hy] at hfold
          have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
            clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
          rw [hnone] at hfold; simp at hfold
        | some uy =>
          cases uy
          rw [hx, hy] at hfold
          have rx := readLitStrict_of_dom_agrees hd ha x hx
          have ry := readLitStrict_of_dom_agrees hd ha y hy
          let b := xor (readLit pt x) (readLit pt y)
          simpa [evalDagStrictStep, rx, ry, b] using
            ih (PosIdx.succ idx) (defDom.set idx ()) seenIn (st.set idx b)
              (PosTrie.set pt idx b) (domMatches_set hd idx b) (strictAgrees_set ha idx b) hfold
    | iteGate c x y =>
      simp only [checkDagDomStep] at hfold
      cases hc : defDom.get (litVar c) with
      | none =>
        rw [hc] at hfold
        have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
          clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
        rw [hnone] at hfold; simp at hfold
      | some uc =>
        cases uc
        cases hx : defDom.get (litVar x) with
        | none =>
          rw [hc, hx] at hfold
          have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
            clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
          rw [hnone] at hfold; simp at hfold
        | some ux =>
          cases ux
          cases hy : defDom.get (litVar y) with
          | none =>
            rw [hc, hx, hy] at hfold
            have hnone : List.foldl (checkDagDomStep envDom) none rest = none := by
              clear hfold ih; induction rest <;> simp [checkDagDomStep, *]
            rw [hnone] at hfold; simp at hfold
          | some uy =>
            cases uy
            rw [hc, hx, hy] at hfold
            have rc := readLitStrict_of_dom_agrees hd ha c hc
            have rx := readLitStrict_of_dom_agrees hd ha x hx
            have ry := readLitStrict_of_dom_agrees hd ha y hy
            let b := if readLit pt c then readLit pt x else readLit pt y
            simpa [evalDagStrictStep, rc, rx, ry, b] using
              ih (PosIdx.succ idx) (defDom.set idx ()) seenIn (st.set idx b)
                (PosTrie.set pt idx b) (domMatches_set hd idx b) (strictAgrees_set ha idx b) hfold

private theorem mapMReadStrict_eq_map {dom : IdxTrie Unit} {st : IdxTrie Bool} {pt : PosTrie}
    (hd : DomMatches dom st) (ha : StrictAgrees st pt) :
    ∀ (lits : List DagLit),
      lits.all (fun lit => (dom.get (litVar lit)).isSome) = true →
      mapMReadStrict st lits = some (lits.map (readLit pt))
  | [], _ => rfl
  | lit :: rest, hall => by
    simp only [List.all_cons, Bool.and_eq_true] at hall
    cases hdom : dom.get (litVar lit) with
    | none => rw [hdom] at hall; simp at hall
    | some u =>
      cases u
      have h1 := readLitStrict_of_dom_agrees hd ha lit hdom
      have h2 := mapMReadStrict_eq_map hd ha rest hall.2
      simp [mapMReadStrict, h1, h2]

private theorem packBoolList_map_eq_foldr (pt : PosTrie) (lits : List DagLit) :
    packBoolList (lits.map (readLit pt)) =
      lits.foldr (init := 0) (fun lit hi => hi * 2 + (if readLit pt lit then 1 else 0)) := by
  induction lits with
  | nil => rfl
  | cons lit rest ih =>
    simp only [packBoolList, List.map_cons, List.foldr_cons]
    unfold packBoolList at ih
    rw [ih]

/-- Well-formedness guarantees that `evalDagStrict` never returns `none` and agrees identically
    with Q114's `evalDag` + `packInputBits` + `readLit` + `evalWord64` on every `(c, p, r)`. -/
theorem strict_eval_agrees_with_q114_eval
    (defs : List GateOp) (wordLits condLits : List DagLit)
    (hwf : wellFormedDag 65 defs wordLits condLits = true)
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    evalDagStrict 65 defs wordLits condLits (packEnvStrict c p r) =
      some (condLits.all (readLit (evalDag defs (packInputBits c p r))),
            evalWord64 (evalDag defs (packInputBits c p r)) wordLits) := by
  unfold evalDagStrict
  simp only [hwf, ↓reduceIte]
  unfold wellFormedDag at hwf
  cases hhead : (defs.head? == some .unused) with
  | false => simp [hhead] at hwf
  | true =>
    simp only [hhead, ↓reduceIte] at hwf
    cases hdomFold :
        defs.tail.foldl (checkDagDomStep (domOfCount 65)) (some (PosIdx.xH, .empty, .empty)) with
    | none => simp [hdomFold] at hwf
    | some triple =>
      rcases triple with ⟨idxEnd, defDomEnd, seenEnd⟩
      rw [hdomFold] at hwf
      dsimp only at hwf
      simp only [Bool.and_eq_true] at hwf
      rcases hwf with ⟨⟨⟨⟨_, _⟩, _⟩, hwDom⟩, hcDom⟩
      have hEnv := packEnvStrict_matches_and_agrees c p r
      rcases fold_dag_strict_agrees hEnv.1 hEnv.2 defs.tail PosIdx.xH .empty .empty .empty .empty
        domMatches_empty (strictAgrees_empty .empty) hdomFold with ⟨stEnd, hstFold, hdEnd, haEnd⟩
      have hptEq :
          evalDag defs (packInputBits c p r) =
            (defs.tail.foldl (init := (PosIdx.xH, PosTrie.empty)) fun (i, vals) op =>
              let b := match op with
                | .unused => false
                | .constTrue => true
                | .input bp => PosTrie.get (packInputBits c p r) bp
                | .andGate x y => readLit vals x && readLit vals y
                | .xorGate x y => xor (readLit vals x) (readLit vals y)
                | .iteGate c0 x y => if readLit vals c0 then readLit vals x else readLit vals y
              (PosIdx.succ i, PosTrie.set vals i b)).2 := rfl
      rw [← hptEq] at haEnd
      have hcm := mapMReadStrict_eq_map hdEnd haEnd condLits hcDom
      have hwm := mapMReadStrict_eq_map hdEnd haEnd wordLits hwDom
      simp [hstFold, hcm, hwm, evalWord64, packBoolList_map_eq_foldr]

theorem offset0_and_offsetMax_dags_identical :
    rustDagOffsetMaxDefs = rustDagOffset0Defs ∧
    rustDagOffsetMaxWordLits = rustDagOffset0WordLits ∧
    rustDagOffsetMaxCondLits = rustDagOffset0CondLits ∧
    rustExportedOffset0 = zeroOffsetCircuit ∧
    rustExportedOffsetMax = zeroOffsetCircuit := by
  decide

theorem offset0_dag_well_formed :
    wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits = true ∧
    wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits = true := by
  decide

theorem offsetMax_dag_well_formed :
    wellFormedDag 65 rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits = true ∧
    wellFormedCycleInterface rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits = true := by
  rcases offset0_and_offsetMax_dags_identical with ⟨hd, hw, hc, _, _⟩
  rw [hd, hw, hc]
  exact offset0_dag_well_formed

def malformedMissingInput65Defs : List GateOp :=
  [.unused, .constTrue] ++ (List.range 64).map (fun i => GateOp.input (posOfNat (i + 1)))

def malformedForwardRefDefs : List GateOp :=
  ([.unused, .constTrue] ++ (List.range 65).map (fun i => GateOp.input (posOfNat (i + 1)))) ++
    [.andGate (.pos (posOfNat 68)) (.pos .xH)]

def dummy64WordLits : List DagLit := List.replicate 64 (.pos .xH)

/-- Omitting one output literal (63 of 64) or omitting the first condition literal (`-214`, leaving
    3 of 4 conditions `[-364, -368, 802]`). Note that dropping `-214` preserves generic non-empty
    shape (`wellFormedDag 65 = true`) and even leaves the 65-variable conjunction truth table
    unchanged because `p < 3` and signed fit of `6c + 2p + r` imply `firstBound ≤ c`, so the 4-condition
    saved-interface check (`wellFormedCycleInterface`) and `verifyCycleGraph` must reject it explicitly. -/
def omittedLastWordLits : List DagLit := rustDagOffset0WordLits.take 63
def omittedFirstCondLits : List DagLit := rustDagOffset0CondLits.tail

theorem malformed_graphs_rejected_without_default_repair :
    wellFormedDag 65 malformedMissingInput65Defs dummy64WordLits [.pos .xH] = false ∧
    evalDagStrict 65 malformedMissingInput65Defs dummy64WordLits [.pos .xH] (packEnvStrict 0 0 0) = none ∧
    wellFormedDag 65 malformedForwardRefDefs dummy64WordLits [.pos .xH] = false ∧
    evalDagStrict 65 malformedForwardRefDefs dummy64WordLits [.pos .xH] (packEnvStrict 0 0 0) = none ∧
    wellFormedDag 65 rustDagOffset0Defs (rustDagOffset0WordLits.take 63 ++ [.pos (posOfNat 900)])
      rustDagOffset0CondLits = false ∧
    wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits [.pos (posOfNat 900)] = false ∧
    wellFormedDag 65 rustDagOffset0Defs omittedLastWordLits rustDagOffset0CondLits = false ∧
    evalDagStrict 65 rustDagOffset0Defs omittedLastWordLits rustDagOffset0CondLits (packEnvStrict 0 0 0) = none ∧
    wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits [] = false ∧
    evalDagStrict 65 rustDagOffset0Defs rustDagOffset0WordLits [] (packEnvStrict 0 0 0) = none ∧
    wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = true ∧
    wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false ∧
    omittedFirstCondLits ≠ rustDagOffset0CondLits := by
  have h1 : wellFormedDag 65 malformedMissingInput65Defs dummy64WordLits [.pos .xH] = false := by decide
  have h2 : evalDagStrict 65 malformedMissingInput65Defs dummy64WordLits [.pos .xH] (packEnvStrict 0 0 0) = none := by
    simp [evalDagStrict, h1]
  have h3 : wellFormedDag 65 malformedForwardRefDefs dummy64WordLits [.pos .xH] = false := by decide
  have h4 : evalDagStrict 65 malformedForwardRefDefs dummy64WordLits [.pos .xH] (packEnvStrict 0 0 0) = none := by
    simp [evalDagStrict, h3]
  have h5 : wellFormedDag 65 rustDagOffset0Defs (rustDagOffset0WordLits.take 63 ++ [.pos (posOfNat 900)])
      rustDagOffset0CondLits = false := by decide
  have h6 : wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits [.pos (posOfNat 900)] = false := by decide
  have h7 : wellFormedDag 65 rustDagOffset0Defs omittedLastWordLits rustDagOffset0CondLits = false := by decide
  have h8 : evalDagStrict 65 rustDagOffset0Defs omittedLastWordLits rustDagOffset0CondLits (packEnvStrict 0 0 0) = none := by
    simp [evalDagStrict, h7]
  have h9 : wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits [] = false := by decide
  have h10 : evalDagStrict 65 rustDagOffset0Defs rustDagOffset0WordLits [] (packEnvStrict 0 0 0) = none := by
    simp [evalDagStrict, h9]
  have h11 : wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = true := by decide
  have h12 : wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false := by
    simp [wellFormedCycleInterface, h11]; decide
  have h13 : decide (omittedFirstCondLits ≠ rustDagOffset0CondLits) = true := by decide
  exact ⟨h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, of_decide_eq_true h13⟩

/-! ## 3. Verified 23-atom symbolic gate semantics & universal `2^65` equivalence -/

def firstAdd62 : BitVec 62 := BitVec.ofNat 62 0x1555555555555556
def invLast61  : BitVec 61 := BitVec.ofNat 61 0x0AAAAAAAAAAAAAAA

inductive Atom where
  | constTrue
  | cBit (i : Nat)
  | pBit (i : Nat)
  | r0
  | pEq3
  | xorAdj (i : Nat)
  | andAdj (i : Nat)
  | c1Carry (k : Nat)
  | c1Aux (k : Nat)
  | c1Slt
  | c2Gt (k : Nat)
  | c2Aux (k : Nat)
  | c2Aux61
  | c2Sgt
  | mul3Bit (k : Nat)
  | mul3Carry (k : Nat)
  | mul3Aux (k : Nat)
  | sumBit (k : Nat)
  | sumCarry (k : Nat)
  | sumAux1
  | sumAux2
  | sumAux3
  | sumFits
  deriving Repr, DecidableEq

inductive SemVal where
  | known (neg : Bool) (atom : Atom)
  | untracked
  deriving Repr, DecidableEq

def evalAtom (a : Atom) (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : Bool :=
  let c65 : BitVec 65 := c.signExtend 65
  let mul3 : BitVec 65 := c65 + (c65 <<< 1)
  let p65 : BitVec 65 := p.zeroExtend 65
  let sum3p : BitVec 65 := mul3 + p65
  match a with
  | .constTrue => true
  | .cBit i => c.getLsbD i
  | .pBit i => p.getLsbD i
  | .r0 => r.getLsbD 0
  | .pEq3 => p.getLsbD 0 && p.getLsbD 1
  | .xorAdj i => xor (c.getLsbD i) (c.getLsbD (i + 1))
  | .andAdj i => c.getLsbD i && c.getLsbD (i + 1)
  | .c1Carry k => BitVec.carry k c firstAdd62 false
  | .c1Aux k => !(c.getLsbD k) && BitVec.carry k c firstAdd62 false
  | .c1Slt => BitVec.slt (c.signExtend 64) zeroOffsetCircuit.firstBound
  | .c2Gt k => BitVec.carry k (c.setWidth 61) invLast61 false
  | .c2Aux k => c.getLsbD k && !(BitVec.carry k (c.setWidth 61) invLast61 false)
  | .c2Aux61 => !(c.getLsbD 61) && !(BitVec.carry 61 (c.setWidth 61) invLast61 false)
  | .c2Sgt => BitVec.slt zeroOffsetCircuit.lastBound (c.signExtend 64)
  | .mul3Bit k => mul3.getLsbD k
  | .mul3Carry k => BitVec.carry k c65 (c65 <<< 1) false
  | .mul3Aux k => xor (c.getLsbD (k - 1)) (c.getLsbD k) && BitVec.carry k c65 (c65 <<< 1) false
  | .sumBit k => sum3p.getLsbD k
  | .sumCarry k => BitVec.carry k mul3 p65 false
  | .sumAux1 => xor (p.getLsbD 1) (mul3.getLsbD 1)
  | .sumAux2 => xor (p.getLsbD 1) (mul3.getLsbD 1) && BitVec.carry 1 mul3 p65 false
  | .sumAux3 => mul3.getLsbD 1 && p.getLsbD 1
  | .sumFits => !(xor (sum3p.getLsbD 62) (sum3p.getLsbD 63))

def evalSigned (neg : Bool) (a : Atom) (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : Bool :=
  xor neg (evalAtom a c p r)

def resolveSemLit (sem : IdxTrie SemVal) (lit : DagLit) : SemVal :=
  match lit with
  | .pos v =>
    match sem.get v with
    | some (.known neg a) => .known neg a
    | _ => .untracked
  | .neg v =>
    match sem.get v with
    | some (.known neg a) => .known (!neg) a
    | _ => .untracked

def inferXorOrdered (a b : Atom) : Option (Bool × Atom) :=
  match a, b with
  | .cBit i, .cBit j =>
    if i + 1 == j && j < 62 then
      if i == 0 then some (false, .mul3Bit 1) else some (false, .xorAdj i)
    else none
  | .mul3Carry k, .xorAdj i =>
    if 2 ≤ k && k < 62 && i + 1 == k then some (false, .mul3Bit k) else none
  | .cBit 0, .pBit 0 => some (false, .sumBit 0)
  | .mul3Bit 1, .pBit 1 => some (false, .sumAux1)
  | .sumAux1, .sumCarry 1 => some (false, .sumBit 1)
  | .mul3Bit k, .sumCarry k2 =>
    if 2 ≤ k && k < 62 && k == k2 then some (false, .sumBit k) else none
  | .mul3Carry 62, .sumCarry 62 => some (false, .sumBit 62)
  | .cBit 61, .sumCarry 63 => some (false, .sumBit 63)
  | .sumBit 62, .sumBit 63 => some (true, .sumFits)
  | _, _ => none

def inferXor (negA : Bool) (a : Atom) (negB : Bool) (b : Atom) : SemVal :=
  let baseNeg := xor negA negB
  match inferXorOrdered a b with
  | some (flip, out) => .known (xor baseNeg flip) out
  | none =>
    match inferXorOrdered b a with
    | some (flip, out) => .known (xor baseNeg flip) out
    | none => .untracked

def isC1CarryAtom (neg : Bool) (a : Atom) (k : Nat) : Bool :=
  !neg && ((k == 2 && a == .cBit 1) || a == .c1Carry k)

def inferAndOrdered (negL : Bool) (a : Atom) (negR : Bool) (b : Atom) : Option (Bool × Atom) :=
  match negL, a, negR, b with
  | false, .cBit i, false, .cBit j =>
    if i + 1 == j && j < 62 then
      if i == 0 then some (false, .mul3Carry 2) else some (false, .andAdj i)
    else none
  | false, .pBit 0, false, .pBit 1 => some (false, .pEq3)
  | true, .cBit k, _, _ =>
    if 2 ≤ k && k < 62 && firstAdd62.getLsbD k && isC1CarryAtom negR b k then
      some (false, .c1Aux k)
    else if 2 ≤ k && k < 62 && firstAdd62.getLsbD k && negR && b == .c1Aux k then
      some (true, .c1Carry (k + 1))
    else if 2 ≤ k && k < 61 && invLast61.getLsbD k && negR && ((k == 2 && b == .cBit 1) || b == .c2Gt k) then
      some (true, .c2Gt (k + 1))
    else if k == 61 && negR && b == .c2Gt 61 then
      some (false, .c2Aux61)
    else if k == 61 && negR && b == .c2Aux61 then
      some (false, .c2Sgt)
    else none
  | false, .cBit k, _, _ =>
    if 2 ≤ k && k < 62 && !(firstAdd62.getLsbD k) && isC1CarryAtom negR b k then
      some (false, .c1Carry (k + 1))
    else if k == 61 && negR && b == .c1Carry 62 then
      some (false, .c1Slt)
    else if 2 ≤ k && k < 61 && !(invLast61.getLsbD k) && negR && ((k == 2 && b == .cBit 1) || b == .c2Gt k) then
      some (false, .c2Aux k)
    else if 2 ≤ k && k < 61 && !(invLast61.getLsbD k) && negR && b == .c2Aux k then
      some (false, .c2Gt (k + 1))
    else if k == 0 && !negR && b == .pBit 0 then
      some (false, .sumCarry 1)
    else if k == 61 && !negR && b == .sumCarry 63 then
      some (false, .sumCarry 64)
    else none
  | false, .xorAdj i, false, .mul3Carry k =>
    if i + 1 == k && 2 ≤ k && k < 62 then some (false, .mul3Aux k) else none
  | true, .mul3Aux k, true, .andAdj i =>
    if i + 1 == k && 2 ≤ k && k < 62 then some (true, .mul3Carry (k + 1)) else none
  | false, .sumAux1, false, .sumCarry 1 => some (false, .sumAux2)
  | false, .mul3Bit 1, false, .pBit 1 => some (false, .sumAux3)
  | true, .sumAux2, true, .sumAux3 => some (true, .sumCarry 2)
  | false, .mul3Bit k, false, .sumCarry k2 =>
    if 2 ≤ k && k < 62 && k == k2 then some (false, .sumCarry (k + 1)) else none
  | false, .mul3Carry 62, false, .sumCarry 62 => some (false, .sumCarry 63)
  | _, _, _, _ => none

def inferAnd (negA : Bool) (a : Atom) (negB : Bool) (b : Atom) : SemVal :=
  match inferAndOrdered negA a negB b with
  | some (neg, out) => .known neg out
  | none =>
    match inferAndOrdered negB b negA a with
    | some (neg, out) => .known neg out
    | none => .untracked

def inferGateOp (sem : IdxTrie SemVal) (op : GateOp) : SemVal :=
  match op with
  | .unused => .untracked
  | .constTrue => .known false .constTrue
  | .input bp =>
    let n := bp.toNat
    if 1 ≤ n && n ≤ 62 then .known false (.cBit (n - 1))
    else if n == 63 then .known false (.pBit 0)
    else if n == 64 then .known false (.pBit 1)
    else if n == 65 then .known false .r0
    else .untracked
  | .andGate x y =>
    match resolveSemLit sem x, resolveSemLit sem y with
    | .known nx ax, .known ny ay => inferAnd nx ax ny ay
    | _, _ => .untracked
  | .xorGate x y =>
    match resolveSemLit sem x, resolveSemLit sem y with
    | .known nx ax, .known ny ay => inferXor nx ax ny ay
    | _, _ => .untracked
  | .iteGate _ _ _ => .untracked

def inferDag (defs : List GateOp) : IdxTrie SemVal :=
  (defs.tail.foldl (init := (PosIdx.xH, IdxTrie.empty)) fun (idx, sem) op =>
    (PosIdx.succ idx, sem.set idx (inferGateOp sem op))).2

def expectedWordSem : List (Bool × Atom) :=
  (false, .r0) :: (List.range 63).map (fun k => (false, .sumBit k))

def isExpectedCondSem (na : Bool × Atom) : Bool :=
  na == (true, .c1Slt) || na == (true, .c2Sgt) || na == (true, .pEq3) || na == (false, .sumFits)

/-- Total kernel-decidable verifier checking BOTH strict structural well-formedness AND universal
    symbolic equivalence of all 64 output bits and all 4 admission conditions against
    `zeroOffsetCircuit`. Order-independent on gate indices, commuted `and`/`xor` operands, and
    condition literal permutation. -/
def verifyCycleGraph (defs : List GateOp) (wordLits condLits : List DagLit) : Bool :=
  if wellFormedCycleInterface defs wordLits condLits then
    let sem := inferDag defs
    let wordSems : List SemVal := wordLits.map (resolveSemLit sem)
    let condSems : List SemVal := condLits.map (resolveSemLit sem)
    let wordsMatch : Bool := wordSems == expectedWordSem.map (fun (n, a) => SemVal.known n a)
    let condsAllValid : Bool := condSems.all fun sv =>
      match sv with
      | .known n a => isExpectedCondSem (n, a)
      | .untracked => false
    let hasAllFourConds : Bool :=
      condSems.contains (.known true .c1Slt) &&
      condSems.contains (.known true .c2Sgt) &&
      condSems.contains (.known true .pEq3) &&
      condSems.contains (.known false .sumFits)
    wordsMatch && condsAllValid && hasAllFourConds
  else false

/-! ### Arithmetic and `BitVec.carry` soundness lemmas for `inferGateOp` -/

private theorem bool_xor_neg_pair (na nb : Bool) (va vb : Bool) :
    xor (xor na va) (xor nb vb) = xor (xor na nb) (xor va vb) := by
  cases na <;> cases nb <;> cases va <;> cases vb <;> rfl

private theorem bool_xor_flip (base flip v : Bool) :
    xor base (xor flip v) = xor (xor base flip) v := by
  cases base <;> cases flip <;> cases v <;> rfl

private theorem atLeastTwo_true_mid (a b : Bool) :
    a.atLeastTwo true b = !((!a && !((!a) && b))) := by
  cases a <;> cases b <;> rfl

private theorem atLeastTwo_false_mid (a b : Bool) :
    a.atLeastTwo false b = (a && b) := by
  cases a <;> cases b <;> rfl

private theorem atLeastTwo_true_nor (a b : Bool) :
    (!(a.atLeastTwo true b)) = (!a && !b) := by
  cases a <;> cases b <;> rfl

private theorem c65_getLsbD_lt62 (c : BitVec 62) (i : Nat) (hi : i < 62) :
    (c.signExtend 65).getLsbD i = c.getLsbD i := by
  rw [BitVec.getLsbD_signExtend]
  have h65 : decide (i < 65) = true := decide_eq_true (by omega)
  simp only [h65, hi, ↓reduceIte, Bool.true_and]

private theorem c65_getLsbD_ge62 (c : BitVec 62) (i : Nat) (hlo : 62 ≤ i) (hhi : i < 65) :
    (c.signExtend 65).getLsbD i = c.getLsbD 61 := by
  rw [BitVec.getLsbD_signExtend, BitVec.msb_eq_getLsbD_last]
  have h65 : decide (i < 65) = true := decide_eq_true hhi
  have hnot : ¬ (i < 62) := by omega
  simp only [h65, hnot, ↓reduceIte, Bool.true_and]

private theorem c65_shl1_getLsbD_zero (c : BitVec 62) :
    ((c.signExtend 65) <<< 1).getLsbD 0 = false := by
  simp

private theorem c65_shl1_getLsbD_succ (c : BitVec 62) (i : Nat) (hi : i < 62) :
    ((c.signExtend 65) <<< 1).getLsbD (i + 1) = c.getLsbD i := by
  rw [BitVec.getLsbD_shiftLeft]
  have h1 : decide (i + 1 < 65) = true := decide_eq_true (by omega)
  have h2 : decide (i + 1 < 1) = false := decide_eq_false (by omega)
  simp only [h1, h2, Bool.not_false, Bool.true_and, Nat.add_sub_cancel]
  exact c65_getLsbD_lt62 c i hi

private theorem c65_shl1_getLsbD_63 (c : BitVec 62) :
    ((c.signExtend 65) <<< 1).getLsbD 63 = c.getLsbD 61 := by
  rw [BitVec.getLsbD_shiftLeft]
  simpa using c65_getLsbD_ge62 c 62 (by omega) (by omega)

private theorem p65_getLsbD (p : BitVec 2) (i : Nat) :
    (p.zeroExtend 65).getLsbD i = (if i < 2 then p.getLsbD i else false) := by
  simp only [BitVec.zeroExtend, BitVec.getLsbD_setWidth]
  by_cases hi : i < 2
  · have h65 : decide (i < 65) = true := decide_eq_true (by omega)
    simp only [h65, hi, ↓reduceIte, Bool.true_and]
  · have hge : 2 ≤ i := by omega
    have hfalse : p.getLsbD i = false := by
      simp only [BitVec.getLsbD]
      apply Nat.testBit_lt_two_pow
      exact Nat.lt_of_lt_of_le p.isLt (Nat.pow_le_pow_right (by decide) hge)
    simp only [hi, hfalse, ↓reduceIte, Bool.and_false]

private theorem c1Carry_two (c : BitVec 62) :
    BitVec.carry 2 c firstAdd62 false = c.getLsbD 1 := by
  have h0 : firstAdd62.getLsbD 0 = false := by decide
  have h1 : firstAdd62.getLsbD 1 = true := by decide
  have s1 := BitVec.carry_succ 1 c firstAdd62 false
  have s0 := BitVec.carry_succ 0 c firstAdd62 false
  rw [s1, s0, BitVec.carry_zero, h0, h1]
  cases c.getLsbD 0 <;> cases c.getLsbD 1 <;> rfl

private theorem c2Gt_two (c : BitVec 62) :
    BitVec.carry 2 (c.setWidth 61) invLast61 false = c.getLsbD 1 := by
  have h0 : invLast61.getLsbD 0 = false := by decide
  have h1 : invLast61.getLsbD 1 = true := by decide
  have s1 := BitVec.carry_succ 1 (c.setWidth 61) invLast61 false
  have s0 := BitVec.carry_succ 0 (c.setWidth 61) invLast61 false
  rw [s1, s0, BitVec.carry_zero, h0, h1]
  simp only [BitVec.getLsbD_setWidth, show decide (0 < 61) = true by decide,
    show decide (1 < 61) = true by decide, Bool.true_and]
  cases c.getLsbD 0 <;> cases c.getLsbD 1 <;> rfl

private theorem mul3_carry_one (c : BitVec 62) :
    BitVec.carry 1 (c.signExtend 65) ((c.signExtend 65) <<< 1) false = false := by
  have s0 := BitVec.carry_succ 0 (c.signExtend 65) ((c.signExtend 65) <<< 1) false
  rw [s0, BitVec.carry_zero, c65_shl1_getLsbD_zero]
  cases (c.signExtend 65).getLsbD 0 <;> rfl

private theorem mul3_bit_zero (c : BitVec 62) :
    ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 0 = c.getLsbD 0 := by
  rw [BitVec.getLsbD_add (by omega), BitVec.carry_zero, c65_shl1_getLsbD_zero,
      c65_getLsbD_lt62 c 0 (by omega)]
  cases c.getLsbD 0 <;> rfl

private theorem mul3_bit_one (c : BitVec 62) :
    ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 1 =
      xor (c.getLsbD 0) (c.getLsbD 1) := by
  rw [BitVec.getLsbD_add (by omega), mul3_carry_one, c65_getLsbD_lt62 c 1 (by omega)]
  have hsh := c65_shl1_getLsbD_succ c 0 (by omega)
  rw [hsh]
  cases c.getLsbD 0 <;> cases c.getLsbD 1 <;> rfl

private theorem mul3_carry_two (c : BitVec 62) :
    BitVec.carry 2 (c.signExtend 65) ((c.signExtend 65) <<< 1) false =
      (c.getLsbD 0 && c.getLsbD 1) := by
  have s1 := BitVec.carry_succ 1 (c.signExtend 65) ((c.signExtend 65) <<< 1) false
  have hsh := c65_shl1_getLsbD_succ c 0 (by omega)
  rw [s1, mul3_carry_one, c65_getLsbD_lt62 c 1 (by omega), hsh]
  cases c.getLsbD 0 <;> cases c.getLsbD 1 <;> rfl

private theorem mul3_bit_62 (c : BitVec 62) :
    ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 62 =
      BitVec.carry 62 (c.signExtend 65) ((c.signExtend 65) <<< 1) false := by
  have hsh : ((c.signExtend 65) <<< 1).getLsbD 62 = c.getLsbD 61 :=
    c65_shl1_getLsbD_succ c 61 (by omega)
  rw [BitVec.getLsbD_add (by omega), c65_getLsbD_ge62 c 62 (by omega) (by omega), hsh]
  cases c.getLsbD 61 <;>
    cases BitVec.carry 62 (c.signExtend 65) ((c.signExtend 65) <<< 1) false <;> rfl

private theorem mul3_carry_63 (c : BitVec 62) :
    BitVec.carry 63 (c.signExtend 65) ((c.signExtend 65) <<< 1) false = c.getLsbD 61 := by
  have s62 := BitVec.carry_succ 62 (c.signExtend 65) ((c.signExtend 65) <<< 1) false
  have hsh : ((c.signExtend 65) <<< 1).getLsbD 62 = c.getLsbD 61 :=
    c65_shl1_getLsbD_succ c 61 (by omega)
  rw [s62, c65_getLsbD_ge62 c 62 (by omega) (by omega), hsh]
  cases c.getLsbD 61 <;>
    cases BitVec.carry 62 (c.signExtend 65) ((c.signExtend 65) <<< 1) false <;> rfl

private theorem mul3_bit_63 (c : BitVec 62) :
    ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 63 = c.getLsbD 61 := by
  rw [BitVec.getLsbD_add (by omega), mul3_carry_63,
      c65_getLsbD_ge62 c 63 (by omega) (by omega), c65_shl1_getLsbD_63]
  cases c.getLsbD 61 <;> rfl

private theorem c1Slt_eq_gate (c : BitVec 62) :
    BitVec.slt (c.signExtend 64) zeroOffsetCircuit.firstBound =
      (c.getLsbD 61 && !(BitVec.carry 62 c firstAdd62 false)) := by
  rw [BitVec.carry_width]
  have hsext : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hto : c.toInt = if c.getLsbD 61 = true then (c.toNat : Int) - 4611686018427387904 else (c.toNat : Int) := by
    rw [BitVec.toInt_eq_msb_cond, BitVec.msb_eq_getLsbD_last]; rfl
  have hfb : zeroOffsetCircuit.firstBound.toInt = -1537228672809129302 := by decide
  have hfa : firstAdd62.toNat = 1537228672809129302 := by decide
  have hpow : (2 ^ 62 : Nat) = 4611686018427387904 := by decide
  have hbf : false.toNat = 0 := rfl
  cases h61 : c.getLsbD 61
  · simp only [Bool.false_and]
    apply Bool.eq_false_iff.mpr
    intro hslt
    have hlt := BitVec.slt_iff_toInt_lt.mp hslt
    rw [hsext, hto, h61, hfb] at hlt
    simp only [Bool.false_eq_true, ↓reduceIte] at hlt
    omega
  · simp only [Bool.true_and]
    by_cases hsum : c.toNat + 1537228672809129302 ≥ 4611686018427387904
    · have hdec : decide (c.toNat + firstAdd62.toNat + false.toNat ≥ 2 ^ 62) = true := by
        apply decide_eq_true; rw [hfa, hpow, hbf]; omega
      rw [hdec]; simp only [Bool.not_true]
      apply Bool.eq_false_iff.mpr
      intro hslt
      have hlt := BitVec.slt_iff_toInt_lt.mp hslt
      rw [hsext, hto, h61, hfb] at hlt
      simp only [↓reduceIte] at hlt
      omega
    · have hdec : decide (c.toNat + firstAdd62.toNat + false.toNat ≥ 2 ^ 62) = false := by
        apply decide_eq_false; rw [hfa, hpow, hbf]; omega
      rw [hdec]; simp only [Bool.not_false]
      apply BitVec.slt_iff_toInt_lt.mpr
      rw [hsext, hto, h61, hfb]
      simp only [↓reduceIte]
      omega

private theorem toNat_setWidth61_of_msb_false (c : BitVec 62) (h61 : c.getLsbD 61 = false) :
    (c.setWidth 61).toNat = c.toNat := by
  have heq : (c.setWidth 61).zeroExtend 62 = c := by
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    simp only [BitVec.zeroExtend, BitVec.getLsbD_setWidth, hi, decide_true, Bool.true_and]
    by_cases h61lt : i < 61
    · simp only [decide_eq_true h61lt, Bool.true_and]
    · have hi61 : i = 61 := by omega
      subst hi61
      simp only [show decide (61 < 61) = false by decide, Bool.false_and, h61]
  have hto : ((c.setWidth 61).zeroExtend 62).toNat = (c.setWidth 61).toNat := by
    simp only [BitVec.zeroExtend, BitVec.toNat_setWidth]
    exact Nat.mod_eq_of_lt (Nat.lt_trans (c.setWidth 61).isLt (by decide))
  rw [← hto, heq]

private theorem c2Sgt_eq_gate (c : BitVec 62) :
    BitVec.slt zeroOffsetCircuit.lastBound (c.signExtend 64) =
      (!(c.getLsbD 61) && BitVec.carry 61 (c.setWidth 61) invLast61 false) := by
  rw [BitVec.carry_width]
  have hsext : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hto : c.toInt = if c.getLsbD 61 = true then (c.toNat : Int) - 4611686018427387904 else (c.toNat : Int) := by
    rw [BitVec.toInt_eq_msb_cond, BitVec.msb_eq_getLsbD_last]; rfl
  have hlb : zeroOffsetCircuit.lastBound.toInt = 1537228672809129301 := by decide
  have hinv : invLast61.toNat = 768614336404564650 := by decide
  have hpow61 : (2 ^ 61 : Nat) = 2305843009213693952 := by decide
  have hclt : c.toNat < 4611686018427387904 := c.isLt
  have hbf : false.toNat = 0 := rfl
  cases h61 : c.getLsbD 61
  · simp only [Bool.not_false, Bool.true_and]
    have hsw := toNat_setWidth61_of_msb_false c h61
    by_cases hgt : 1537228672809129301 < c.toNat
    · have hdec : decide ((c.setWidth 61).toNat + invLast61.toNat + false.toNat ≥ 2 ^ 61) = true := by
        apply decide_eq_true; rw [hsw, hinv, hpow61, hbf]; omega
      rw [hdec]
      apply BitVec.slt_iff_toInt_lt.mpr
      rw [hsext, hto, h61, hlb]
      simp only [Bool.false_eq_true, ↓reduceIte]
      omega
    · have hdec : decide ((c.setWidth 61).toNat + invLast61.toNat + false.toNat ≥ 2 ^ 61) = false := by
        apply decide_eq_false; rw [hsw, hinv, hpow61, hbf]; omega
      rw [hdec]
      apply Bool.eq_false_iff.mpr
      intro hslt
      have hlt := BitVec.slt_iff_toInt_lt.mp hslt
      rw [hsext, hto, h61, hlb] at hlt
      simp only [Bool.false_eq_true, ↓reduceIte] at hlt
      omega
  · simp only [Bool.not_true, Bool.false_and]
    apply Bool.eq_false_iff.mpr
    intro hslt
    have hlt := BitVec.slt_iff_toInt_lt.mp hslt
    rw [hsext, hto, h61, hlb] at hlt
    simp only [↓reduceIte] at hlt
    omega

private theorem inferXorOrdered_sound {a b out : Atom} {flip : Bool}
    (h : inferXorOrdered a b = some (flip, out))
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    xor (evalAtom a c p r) (evalAtom b c p r) = xor flip (evalAtom out c p r) := by
  unfold inferXorOrdered at h
  split at h
  · rename_i i j
    cases hij : (i + 1 == j && decide (j < 62)) with
    | false => simp only [hij, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hij, ↓reduceIte] at h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hij
      rcases hij with ⟨rfl, _⟩
      cases hi0 : (i == 0) with
      | true =>
        simp only [hi0, ↓reduceIte] at h
        have hi0' : i = 0 := beq_iff_eq.mp hi0
        subst hi0'
        injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
        simp only [evalAtom, Bool.false_xor, mul3_bit_one]
      | false =>
        simp only [hi0, Bool.false_eq_true, ↓reduceIte] at h
        injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
        simp only [evalAtom, Bool.false_xor]
  · rename_i k i
    cases hk : (decide (2 ≤ k) && decide (k < 62) && (i + 1 == k)) with
    | false => simp only [hk, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hk, ↓reduceIte] at h
      simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at hk
      rcases hk with ⟨⟨_, hk62⟩, rfl⟩
      injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
      simp only [evalAtom, Bool.false_xor]
      rw [BitVec.getLsbD_add (by omega), c65_getLsbD_lt62 c (i + 1) hk62,
          c65_shl1_getLsbD_succ c i (by omega)]
      cases c.getLsbD i <;> cases c.getLsbD (i + 1) <;>
        cases BitVec.carry (i + 1) (c.signExtend 65) ((c.signExtend 65) <<< 1) false <;> rfl
  · injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
    simp only [evalAtom, Bool.false_xor]
    have hadd := BitVec.getLsbD_add (w := 65) (i := 0) (by omega)
      ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65)
    rw [hadd, BitVec.carry_zero, mul3_bit_zero, p65_getLsbD]
    simp only [show (0 : Nat) < 2 by omega, ↓reduceIte]
    cases c.getLsbD 0 <;> cases p.getLsbD 0 <;> rfl
  · injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
    simp only [evalAtom, Bool.false_xor]
    cases ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 1 <;> cases p.getLsbD 1 <;> rfl
  · injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
    simp only [evalAtom, Bool.false_xor]
    have hadd := BitVec.getLsbD_add (w := 65) (i := 1) (by omega)
      ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65)
    rw [hadd, p65_getLsbD]
    simp only [show (1 : Nat) < 2 by omega, ↓reduceIte]
    cases ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 1 <;>
      cases p.getLsbD 1 <;>
      cases BitVec.carry 1 ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65) false <;> rfl
  · rename_i k k2
    cases hk : (decide (2 ≤ k) && decide (k < 62) && (k == k2)) with
    | false => simp only [hk, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hk, ↓reduceIte] at h
      simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at hk
      rcases hk with ⟨⟨hk2, hk62⟩, rfl⟩
      injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
      simp only [evalAtom, Bool.false_xor]
      have hadd := BitVec.getLsbD_add (w := 65) (i := k) (by omega)
        ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65)
      rw [hadd, p65_getLsbD]
      have hnot : ¬ (k < 2) := by omega
      simp only [hnot, ↓reduceIte, Bool.false_xor]
  · injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
    simp only [evalAtom, Bool.false_xor]
    have hadd := BitVec.getLsbD_add (w := 65) (i := 62) (by omega)
      ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65)
    rw [hadd, mul3_bit_62, p65_getLsbD]
    simp only [show ¬ ((62 : Nat) < 2) by omega, ↓reduceIte, Bool.false_xor]
  · injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
    simp only [evalAtom, Bool.false_xor]
    have hadd := BitVec.getLsbD_add (w := 65) (i := 63) (by omega)
      ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65)
    rw [hadd, mul3_bit_63, p65_getLsbD]
    simp only [show ¬ ((63 : Nat) < 2) by omega, ↓reduceIte, Bool.false_xor]
  · injection h with hpair; rcases Prod.mk.inj hpair with ⟨rfl, rfl⟩
    simp only [evalAtom]
    cases (((c.signExtend 65) + ((c.signExtend 65) <<< 1)) + (p.zeroExtend 65)).getLsbD 62 <;>
      cases (((c.signExtend 65) + ((c.signExtend 65) <<< 1)) + (p.zeroExtend 65)).getLsbD 63 <;> rfl
  · contradiction

private theorem isC1CarryAtom_eval {neg : Bool} {b : Atom} {k : Nat}
    (h : isC1CarryAtom neg b k = true) (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    evalSigned neg b c p r = BitVec.carry k c firstAdd62 false := by
  unfold isC1CarryAtom at h
  simp only [Bool.and_eq_true, Bool.or_eq_true, Bool.not_eq_true', beq_iff_eq] at h
  rcases h with ⟨rfl, ⟨rfl, rfl⟩ | rfl⟩
  · simp only [evalSigned, evalAtom, Bool.false_xor, c1Carry_two]
  · simp only [evalSigned, evalAtom, Bool.false_xor]

private theorem inferAndOrdered_sound {negL negR negOut : Bool} {a b out : Atom}
    (h : inferAndOrdered negL a negR b = some (negOut, out))
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    (evalSigned negL a c p r && evalSigned negR b c p r) = evalSigned negOut out c p r := by
  unfold inferAndOrdered at h
  split at h
  · rename_i i j
    cases hij : (i + 1 == j && decide (j < 62)) with
    | false => simp only [hij, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hij, ↓reduceIte] at h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hij
      rcases hij with ⟨rfl, _⟩
      cases hi0 : (i == 0) with
      | true =>
        simp only [hi0, ↓reduceIte] at h
        have hi0' : i = 0 := beq_iff_eq.mp hi0
        subst hi0'
        injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
        simp only [evalSigned, evalAtom, Bool.false_xor, mul3_carry_two]
      | false =>
        simp only [hi0, Bool.false_eq_true, ↓reduceIte] at h
        injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
        simp only [evalSigned, evalAtom, Bool.false_xor]
  · injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
    simp only [evalSigned, evalAtom, Bool.false_xor]
  · rename_i k
    cases c1 : (decide (2 ≤ k) && decide (k < 62) && firstAdd62.getLsbD k && isC1CarryAtom negR b k) with
    | true =>
      simp only [c1, ↓reduceIte] at h
      injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
      simp only [Bool.and_eq_true] at c1
      have hcar := isC1CarryAtom_eval c1.2 c p r
      rw [hcar]
      simp only [evalSigned, evalAtom, Bool.true_xor, Bool.false_xor]
    | false =>
      simp only [c1, Bool.false_eq_true, ↓reduceIte] at h
      cases c2 : (decide (2 ≤ k) && decide (k < 62) && firstAdd62.getLsbD k && negR && (b == .c1Aux k)) with
      | true =>
        simp only [c2, ↓reduceIte] at h
        injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
        simp only [Bool.and_eq_true, beq_iff_eq] at c2
        rcases c2 with ⟨⟨⟨⟨_, _⟩, hfk⟩, rfl⟩, rfl⟩
        simp only [evalSigned, evalAtom, Bool.true_xor]
        rw [BitVec.carry_succ, hfk, atLeastTwo_true_mid]
        cases c.getLsbD k <;> cases BitVec.carry k c firstAdd62 false <;> rfl
      | false =>
        simp only [c2, Bool.false_eq_true, ↓reduceIte] at h
        cases c3 : (decide (2 ≤ k) && decide (k < 61) && invLast61.getLsbD k && negR &&
            ((k == 2 && b == .cBit 1) || b == .c2Gt k)) with
        | true =>
          simp only [c3, ↓reduceIte] at h
          injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
          simp only [Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq, decide_eq_true_eq] at c3
          rcases c3 with ⟨⟨⟨⟨_, hk61⟩, hinvk⟩, rfl⟩, hchoice⟩
          have hb_eq : evalAtom b c p r = BitVec.carry k (c.setWidth 61) invLast61 false := by
            rcases hchoice with ⟨rfl, rfl⟩ | rfl
            · simp only [evalAtom, c2Gt_two]
            · simp only [evalAtom]
          simp only [evalSigned, Bool.true_xor, hb_eq]
          simp only [evalAtom, BitVec.carry_succ, BitVec.getLsbD_setWidth,
            decide_eq_true hk61, Bool.true_and, hinvk]
          exact (atLeastTwo_true_nor _ _).symm
        | false =>
          simp only [c3, Bool.false_eq_true, ↓reduceIte] at h
          cases c4 : ((k == 61) && negR && (b == .c2Gt 61)) with
          | true =>
            simp only [c4, ↓reduceIte] at h
            injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
            simp only [Bool.and_eq_true, beq_iff_eq] at c4
            rcases c4 with ⟨⟨rfl, rfl⟩, rfl⟩
            simp only [evalSigned, evalAtom, Bool.true_xor, Bool.false_xor]
          | false =>
            simp only [c4, Bool.false_eq_true, ↓reduceIte] at h
            cases c5 : ((k == 61) && negR && (b == .c2Aux61)) with
            | true =>
              simp only [c5, ↓reduceIte] at h
              injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
              simp only [Bool.and_eq_true, beq_iff_eq] at c5
              rcases c5 with ⟨⟨rfl, rfl⟩, rfl⟩
              simp only [evalSigned, evalAtom, Bool.true_xor, Bool.false_xor, c2Sgt_eq_gate]
              cases c.getLsbD 61 <;> cases BitVec.carry 61 (c.setWidth 61) invLast61 false <;> rfl
            | false =>
              simp only [c5, Bool.false_eq_true, ↓reduceIte] at h; contradiction
  · rename_i k _
    cases d1 : (decide (2 ≤ k) && decide (k < 62) && !(firstAdd62.getLsbD k) && isC1CarryAtom negR b k) with
    | true =>
      simp only [d1, ↓reduceIte] at h
      injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
      simp only [Bool.and_eq_true, Bool.not_eq_true'] at d1
      have hcar := isC1CarryAtom_eval d1.2 c p r
      have hfk : firstAdd62.getLsbD k = false := d1.1.2
      rw [hcar]
      simp only [evalSigned, evalAtom, Bool.false_xor]
      rw [BitVec.carry_succ, hfk, atLeastTwo_false_mid]
    | false =>
      simp only [d1, Bool.false_eq_true, ↓reduceIte] at h
      cases d2 : ((k == 61) && negR && (b == .c1Carry 62)) with
      | true =>
        simp only [d2, ↓reduceIte] at h
        injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
        simp only [Bool.and_eq_true, beq_iff_eq] at d2
        rcases d2 with ⟨⟨rfl, rfl⟩, rfl⟩
        simp only [evalSigned, evalAtom, Bool.false_xor, Bool.true_xor, c1Slt_eq_gate]
      | false =>
        simp only [d2, Bool.false_eq_true, ↓reduceIte] at h
        cases d3 : (decide (2 ≤ k) && decide (k < 61) && !(invLast61.getLsbD k) && negR &&
            ((k == 2 && b == .cBit 1) || b == .c2Gt k)) with
        | true =>
          simp only [d3, ↓reduceIte] at h
          injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
          simp only [Bool.and_eq_true, Bool.or_eq_true, Bool.not_eq_true', beq_iff_eq] at d3
          rcases d3 with ⟨⟨⟨_, _⟩, rfl⟩, hchoice⟩
          have hb_eq : evalAtom b c p r = BitVec.carry k (c.setWidth 61) invLast61 false := by
            rcases hchoice with ⟨rfl, rfl⟩ | rfl
            · simp only [evalAtom, c2Gt_two]
            · simp only [evalAtom]
          simp only [evalSigned, Bool.false_xor, Bool.true_xor, hb_eq]
          simp only [evalAtom]
        | false =>
          simp only [d3, Bool.false_eq_true, ↓reduceIte] at h
          cases d4 : (decide (2 ≤ k) && decide (k < 61) && !(invLast61.getLsbD k) && negR && (b == .c2Aux k)) with
          | true =>
            simp only [d4, ↓reduceIte] at h
            injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
            simp only [Bool.and_eq_true, Bool.not_eq_true', beq_iff_eq, decide_eq_true_eq] at d4
            rcases d4 with ⟨⟨⟨⟨_, hk61⟩, hinvk⟩, rfl⟩, rfl⟩
            simp only [evalSigned, evalAtom, Bool.false_xor, Bool.true_xor]
            rw [BitVec.carry_succ, BitVec.getLsbD_setWidth, decide_eq_true hk61, Bool.true_and, hinvk]
            cases c.getLsbD k <;> cases BitVec.carry k (c.setWidth 61) invLast61 false <;> rfl
          | false =>
            simp only [d4, Bool.false_eq_true, ↓reduceIte] at h
            cases d5 : ((k == 0) && !negR && (b == .pBit 0)) with
            | true =>
              simp only [d5, ↓reduceIte] at h
              injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
              simp only [Bool.and_eq_true, Bool.not_eq_true', beq_iff_eq] at d5
              rcases d5 with ⟨⟨rfl, rfl⟩, rfl⟩
              simp only [evalSigned, evalAtom, Bool.false_xor]
              have sc0 := BitVec.carry_succ 0 ((c.signExtend 65) + ((c.signExtend 65) <<< 1))
                (p.zeroExtend 65) false
              rw [sc0, BitVec.carry_zero, mul3_bit_zero, p65_getLsbD]
              simp only [show (0 : Nat) < 2 by omega, ↓reduceIte]
              cases c.getLsbD 0 <;> cases p.getLsbD 0 <;> rfl
            | false =>
              simp only [d5, Bool.false_eq_true, ↓reduceIte] at h
              cases d6 : ((k == 61) && !negR && (b == .sumCarry 63)) with
              | true =>
                simp only [d6, ↓reduceIte] at h
                injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
                simp only [Bool.and_eq_true, Bool.not_eq_true', beq_iff_eq] at d6
                rcases d6 with ⟨⟨rfl, rfl⟩, rfl⟩
                simp only [evalSigned, evalAtom, Bool.false_xor]
                have sc63 := BitVec.carry_succ 63 ((c.signExtend 65) + ((c.signExtend 65) <<< 1))
                  (p.zeroExtend 65) false
                rw [sc63, mul3_bit_63, p65_getLsbD]
                simp only [show ¬ ((63 : Nat) < 2) by omega, ↓reduceIte, atLeastTwo_false_mid]
              | false =>
                simp only [d6, Bool.false_eq_true, ↓reduceIte] at h; contradiction
  · rename_i i k
    cases hk : ((i + 1 == k) && decide (2 ≤ k) && decide (k < 62)) with
    | false => simp only [hk, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hk, ↓reduceIte] at h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hk
      rcases hk with ⟨⟨rfl, _⟩, _⟩
      injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
      simp only [evalSigned, evalAtom, Bool.false_xor, Nat.add_sub_cancel]
  · rename_i k i
    cases hk : ((i + 1 == k) && decide (2 ≤ k) && decide (k < 62)) with
    | false => simp only [hk, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hk, ↓reduceIte] at h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hk
      rcases hk with ⟨⟨rfl, _⟩, hk62⟩
      injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
      simp only [evalSigned, evalAtom, Bool.true_xor, Nat.add_sub_cancel]
      have sc := BitVec.carry_succ (i + 1) (c.signExtend 65) ((c.signExtend 65) <<< 1) false
      rw [sc, c65_getLsbD_lt62 c (i + 1) hk62, c65_shl1_getLsbD_succ c i (by omega)]
      cases c.getLsbD i <;> cases c.getLsbD (i + 1) <;>
        cases BitVec.carry (i + 1) (c.signExtend 65) ((c.signExtend 65) <<< 1) false <;> rfl
  · injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
    simp only [evalSigned, evalAtom, Bool.false_xor]
  · injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
    simp only [evalSigned, evalAtom, Bool.false_xor]
  · injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
    simp only [evalSigned, evalAtom, Bool.true_xor]
    have sc1 := BitVec.carry_succ 1 ((c.signExtend 65) + ((c.signExtend 65) <<< 1))
      (p.zeroExtend 65) false
    rw [sc1, p65_getLsbD]
    simp only [show (1 : Nat) < 2 by omega, ↓reduceIte]
    cases ((c.signExtend 65) + ((c.signExtend 65) <<< 1)).getLsbD 1 <;>
      cases p.getLsbD 1 <;>
      cases BitVec.carry 1 ((c.signExtend 65) + ((c.signExtend 65) <<< 1)) (p.zeroExtend 65) false <;> rfl
  · rename_i k k2
    cases hk : (decide (2 ≤ k) && decide (k < 62) && (k == k2)) with
    | false => simp only [hk, Bool.false_eq_true, ↓reduceIte] at h; contradiction
    | true =>
      simp only [hk, ↓reduceIte] at h
      simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at hk
      rcases hk with ⟨⟨hk2, _⟩, rfl⟩
      injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
      simp only [evalSigned, evalAtom, Bool.false_xor]
      have sck := BitVec.carry_succ k ((c.signExtend 65) + ((c.signExtend 65) <<< 1))
        (p.zeroExtend 65) false
      rw [sck, p65_getLsbD]
      have hnot : ¬ (k < 2) := by omega
      simp only [hnot, ↓reduceIte, atLeastTwo_false_mid]
  · injection h with hp0; rcases Prod.mk.inj hp0 with ⟨rfl, rfl⟩
    simp only [evalSigned, evalAtom, Bool.false_xor]
    have sc62 := BitVec.carry_succ 62 ((c.signExtend 65) + ((c.signExtend 65) <<< 1))
      (p.zeroExtend 65) false
    rw [sc62, mul3_bit_62, p65_getLsbD]
    simp only [show ¬ ((62 : Nat) < 2) by omega, ↓reduceIte, atLeastTwo_false_mid]
  · contradiction

private def SemAgrees (sem : IdxTrie SemVal) (pt : PosTrie)
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : Prop :=
  ∀ v neg a, sem.get v = some (.known neg a) → PosTrie.get pt v = evalSigned neg a c p r

private theorem resolveSemLit_sound {sem : IdxTrie SemVal} {pt : PosTrie}
    {c : BitVec 62} {p : BitVec 2} {r : BitVec 1}
    (hAg : SemAgrees sem pt c p r) (lit : DagLit) {neg : Bool} {a : Atom}
    (h : resolveSemLit sem lit = .known neg a) :
    readLit pt lit = evalSigned neg a c p r := by
  cases lit with
  | pos v =>
    dsimp only [resolveSemLit] at h
    cases hv : sem.get v with
    | none => rw [hv] at h; contradiction
    | some sv =>
      rw [hv] at h
      cases sv with
      | untracked => contradiction
      | known n0 a0 =>
        injection h with h1 h2; subst h1; subst h2
        exact hAg v n0 a0 hv
  | neg v =>
    dsimp only [resolveSemLit] at h
    cases hv : sem.get v with
    | none => rw [hv] at h; contradiction
    | some sv =>
      rw [hv] at h
      cases sv with
      | untracked => contradiction
      | known n0 a0 =>
        injection h with h1 h2; subst h1; subst h2
        have hbase := hAg v n0 a0 hv
        simp only [readLit, hbase, evalSigned]
        cases n0 <;> cases evalAtom a0 c p r <;> rfl

private theorem packInputBits_get (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    ∀ (bp : PosIdx),
      (1 ≤ bp.toNat ∧ bp.toNat ≤ 62 → PosTrie.get (packInputBits c p r) bp = c.getLsbD (bp.toNat - 1)) ∧
      (bp.toNat = 63 → PosTrie.get (packInputBits c p r) bp = p.getLsbD 0) ∧
      (bp.toNat = 64 → PosTrie.get (packInputBits c p r) bp = p.getLsbD 1) ∧
      (bp.toNat = 65 → PosTrie.get (packInputBits c p r) bp = r.getLsbD 0) := by
  have fold_lemma :
      ∀ (bs : List Bool) (start : PosIdx) (tr : PosTrie) (q : PosIdx),
        (q.toNat < start.toNat →
          PosTrie.get ((bs.foldl (init := (start, tr)) fun (idx, acc) b =>
            (PosIdx.succ idx, PosTrie.set acc idx b)).2) q = PosTrie.get tr q) ∧
        (∀ (k : Nat) (hk : k < bs.length),
          q.toNat = start.toNat + k →
          PosTrie.get ((bs.foldl (init := (start, tr)) fun (idx, acc) b =>
            (PosIdx.succ idx, PosTrie.set acc idx b)).2) q = bs[k]) := by
    intro bs
    induction bs with
    | nil =>
      intro start tr q
      refine ⟨fun _ => rfl, ?_⟩
      intro k hk; simp at hk
    | cons b rest ih =>
      intro start tr q
      have ihNext := ih (PosIdx.succ start) (PosTrie.set tr start b) q
      refine ⟨?_, ?_⟩
      · intro hlt
        simp only [List.foldl_cons]
        rw [ihNext.1 (by rw [PosIdx.toNat_succ]; omega)]
        have hne : start ≠ q := fun h => by subst h; omega
        exact PosTrie.get_set_ne tr start q b hne
      · intro k hk hq
        cases k with
        | zero =>
          have hsq : start = q := posIdx_eq_of_toNat_eq (by omega)
          subst hsq
          simp only [List.foldl_cons, List.getElem_cons_zero]
          rw [ihNext.1 (by rw [PosIdx.toNat_succ]; omega), PosTrie.get_set_same]
        | succ k' =>
          have hk' : k' < rest.length := by simp at hk; omega
          have hq' : q.toNat = (PosIdx.succ start).toNat + k' := by
            rw [PosIdx.toNat_succ]; omega
          simp only [List.foldl_cons, List.getElem_cons_succ]
          exact ihNext.2 k' hk' hq'
  intro bp
  unfold packInputBits
  let bits : List Bool :=
    (List.range 62).map (fun i => c.getLsbD i) ++ [p.getLsbD 0, p.getLsbD 1, r.getLsbD 0]
  have hlen : bits.length = 65 := by
    simp only [bits, List.length_append, List.length_map, List.length_range, List.length_cons,
      List.length_nil]
  have hf := (fold_lemma bits PosIdx.xH PosTrie.empty bp).2
  refine ⟨?_, ?_, ?_, ?_⟩
  · rintro ⟨h1, h62⟩
    let k := bp.toNat - 1
    have hk65 : k < bits.length := by rw [hlen]; omega
    have hq : bp.toNat = PosIdx.xH.toNat + k := by simp only [PosIdx.toNat]; omega
    rw [hf k hk65 hq]
    have hk62 : k < ((List.range 62).map (fun i => c.getLsbD i)).length := by
      simp only [List.length_map, List.length_range]; omega
    rw [List.getElem_append_left hk62, List.getElem_map, List.getElem_range]
  · intro h63
    have hq : bp.toNat = PosIdx.xH.toNat + 62 := by simp only [PosIdx.toNat, h63]
    rw [hf 62 (by rw [hlen]; omega) hq]
    simp [bits]
  · intro h64
    have hq : bp.toNat = PosIdx.xH.toNat + 63 := by simp only [PosIdx.toNat, h64]
    rw [hf 63 (by rw [hlen]; omega) hq]
    simp [bits]
  · intro h65
    have hq : bp.toNat = PosIdx.xH.toNat + 64 := by simp only [PosIdx.toNat, h65]
    rw [hf 64 (by rw [hlen]; omega) hq]
    simp [bits]

private def evalRawOp (pt : PosTrie) (inPt : PosTrie) (op : GateOp) : Bool :=
  match op with
  | .unused => false
  | .constTrue => true
  | .input bp => PosTrie.get inPt bp
  | .andGate x y => readLit pt x && readLit pt y
  | .xorGate x y => xor (readLit pt x) (readLit pt y)
  | .iteGate c0 x y => if readLit pt c0 then readLit pt x else readLit pt y

private theorem inferGateOp_sound {sem : IdxTrie SemVal} {pt : PosTrie}
    {c : BitVec 62} {p : BitVec 2} {r : BitVec 1}
    (hAg : SemAgrees sem pt c p r) (op : GateOp) {neg : Bool} {a : Atom}
    (h : inferGateOp sem op = .known neg a) :
    evalRawOp pt (packInputBits c p r) op = evalSigned neg a c p r := by
  cases op with
  | unused => simp [inferGateOp] at h
  | constTrue =>
    simp only [inferGateOp] at h
    injection h with h1 h2; subst h1; subst h2
    rfl
  | input bp =>
    dsimp only [inferGateOp, evalRawOp] at h ⊢
    have hpib := packInputBits_get c p r bp
    cases h62 : (decide (1 ≤ bp.toNat) && decide (bp.toNat ≤ 62)) with
    | true =>
      simp only [h62, ↓reduceIte] at h
      injection h with h1 h2; subst h1; subst h2
      simp only [Bool.and_eq_true, decide_eq_true_eq] at h62
      simp only [evalSigned, evalAtom, Bool.false_xor, hpib.1 h62]
    | false =>
      simp only [h62, Bool.false_eq_true, ↓reduceIte] at h
      cases h63 : (bp.toNat == 63) with
      | true =>
        simp only [h63, ↓reduceIte] at h
        injection h with h1 h2; subst h1; subst h2
        simp only [evalSigned, evalAtom, Bool.false_xor, hpib.2.1 (beq_iff_eq.mp h63)]
      | false =>
        simp only [h63, Bool.false_eq_true, ↓reduceIte] at h
        cases h64 : (bp.toNat == 64) with
        | true =>
          simp only [h64, ↓reduceIte] at h
          injection h with h1 h2; subst h1; subst h2
          simp only [evalSigned, evalAtom, Bool.false_xor, hpib.2.2.1 (beq_iff_eq.mp h64)]
        | false =>
          simp only [h64, Bool.false_eq_true, ↓reduceIte] at h
          cases h65 : (bp.toNat == 65) with
          | true =>
            simp only [h65, ↓reduceIte] at h
            injection h with h1 h2; subst h1; subst h2
            simp only [evalSigned, evalAtom, Bool.false_xor, hpib.2.2.2 (beq_iff_eq.mp h65)]
          | false =>
            simp only [h65, Bool.false_eq_true, ↓reduceIte] at h; contradiction
  | andGate x y =>
    dsimp only [inferGateOp, evalRawOp] at h ⊢
    cases hx : resolveSemLit sem x with
    | untracked => rw [hx] at h; contradiction
    | known nx ax =>
      cases hy : resolveSemLit sem y with
      | untracked => rw [hx, hy] at h; contradiction
      | known ny ay =>
        rw [hx, hy] at h
        dsimp only at h
        have rx := resolveSemLit_sound hAg x hx
        have ry := resolveSemLit_sound hAg y hy
        rw [rx, ry]
        unfold inferAnd at h
        cases h1 : inferAndOrdered nx ax ny ay with
        | some pair =>
          rw [h1] at h
          rcases pair with ⟨no, ao⟩
          injection h with e1 e2; subst e1; subst e2
          exact inferAndOrdered_sound h1 c p r
        | none =>
          rw [h1] at h
          cases h2 : inferAndOrdered ny ay nx ax with
          | none => rw [h2] at h; contradiction
          | some pair =>
            rw [h2] at h
            rcases pair with ⟨no, ao⟩
            injection h with e1 e2; subst e1; subst e2
            rw [Bool.and_comm]
            exact inferAndOrdered_sound h2 c p r
  | xorGate x y =>
    dsimp only [inferGateOp, evalRawOp] at h ⊢
    cases hx : resolveSemLit sem x with
    | untracked => rw [hx] at h; contradiction
    | known nx ax =>
      cases hy : resolveSemLit sem y with
      | untracked => rw [hx, hy] at h; contradiction
      | known ny ay =>
        rw [hx, hy] at h
        dsimp only at h
        have rx := resolveSemLit_sound hAg x hx
        have ry := resolveSemLit_sound hAg y hy
        rw [rx, ry]
        unfold inferXor at h
        cases h1 : inferXorOrdered ax ay with
        | some pair =>
          rw [h1] at h
          rcases pair with ⟨fl, ao⟩
          injection h with e1 e2; subst e1; subst e2
          unfold evalSigned
          rw [bool_xor_neg_pair, inferXorOrdered_sound h1 c p r, bool_xor_flip]
        | none =>
          rw [h1] at h
          cases h2 : inferXorOrdered ay ax with
          | none => rw [h2] at h; contradiction
          | some pair =>
            rw [h2] at h
            rcases pair with ⟨fl, ao⟩
            injection h with e1 e2; subst e1; subst e2
            unfold evalSigned
            rw [bool_xor_neg_pair, Bool.xor_comm (evalAtom ax c p r), inferXorOrdered_sound h2 c p r,
                bool_xor_flip]
  | iteGate _ _ _ => simp [inferGateOp] at h

private theorem inferDag_agrees (defs : List GateOp) (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    SemAgrees (inferDag defs) (evalDag defs (packInputBits c p r)) c p r := by
  unfold inferDag evalDag
  have step_inv :
      ∀ (ops : List GateOp) (idx : PosIdx) (sem : IdxTrie SemVal) (pt : PosTrie),
        SemAgrees sem pt c p r →
        SemAgrees
          ((ops.foldl (init := (idx, sem)) fun (i, s) op =>
            (PosIdx.succ i, s.set i (inferGateOp s op))).2)
          ((ops.foldl (init := (idx, pt)) fun (i, vals) op =>
            (PosIdx.succ i, PosTrie.set vals i (evalRawOp vals (packInputBits c p r) op))).2) c p r := by
    intro ops
    induction ops with
    | nil => intro _ _ _ h; exact h
    | cons op rest ih =>
      intro idx sem pt hAg
      apply ih
      intro v neg a hv
      by_cases hiv : idx = v
      · subst hiv
        rw [IdxTrie.get_set_same] at hv
        injection hv with hkn
        rw [PosTrie.get_set_same]
        exact inferGateOp_sound hAg op hkn
      · rw [IdxTrie.get_set_ne _ _ _ _ hiv] at hv
        rw [PosTrie.get_set_ne _ _ _ _ hiv]
        exact hAg v neg a hv
  exact step_inv defs.tail PosIdx.xH .empty .empty (fun _ _ _ hv => by
    rw [IdxTrie.get_empty] at hv; contradiction)

/-! ### Connecting the 4 condition atoms and 64 word atoms to `CircuitConditionsHold` and `CircuitReconstruct64` -/

private theorem bv_mul2_eq_shl1 {w : Nat} (x : BitVec w) :
    x * (2 : BitVec w) = x <<< 1 := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_mul, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
  simp only [Nat.pow_one]
  by_cases hw : w = 0
  · subst hw
    have hx0 : x.toNat = 0 := by have := x.isLt; omega
    simp [hx0]
  · have h2 : ((2 : BitVec w)).toNat = 2 % 2 ^ w := rfl
    rw [h2, Nat.mul_mod_mod]

private theorem bv_mul3_eq_add_shl1 {w : Nat} (x : BitVec w) :
    x * (3 : BitVec w) = x + (x <<< 1) := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_mul, BitVec.toNat_add, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
  simp only [Nat.pow_one, Nat.add_mod_mod]
  have h3 : ((3 : BitVec w)).toNat = 3 % 2 ^ w := rfl
  rw [h3, Nat.mul_mod_mod]
  have : x.toNat + x.toNat * 2 = x.toNat * 3 := by omega
  rw [this]

private theorem bv_mul6_65 (x : BitVec 65) :
    x * BitVec.ofInt 65 6 = (x + (x <<< 1)) <<< 1 := by
  have h6 : BitVec.ofInt 65 6 = (3 : BitVec 65) * (2 : BitVec 65) := by decide
  rw [h6, ← BitVec.mul_assoc, bv_mul3_eq_add_shl1, bv_mul2_eq_shl1]

private theorem shl1_add_r_toNat {w : Nat} (hw : 2 ≤ w) (y : BitVec w) (r : BitVec 1) :
    ((y <<< 1) + (r.zeroExtend w)).toNat = 2 * (y.toNat % 2 ^ (w - 1)) + r.toNat := by
  have hpow : 2 ^ w = 2 * 2 ^ (w - 1) := by
    have : w = (w - 1) + 1 := by omega
    conv => lhs; rw [this, Nat.pow_succ, Nat.mul_comm]
  have hy : (y <<< 1).toNat = 2 * (y.toNat % 2 ^ (w - 1)) := by
    rw [BitVec.toNat_shiftLeft, Nat.shiftLeft_eq, Nat.pow_one, Nat.mul_comm, hpow,
        Nat.mul_mod_mul_left]
  have hr : (r.zeroExtend w).toNat = r.toNat := by
    simp only [BitVec.zeroExtend, BitVec.toNat_setWidth]
    exact Nat.mod_eq_of_lt (Nat.lt_of_lt_of_le r.isLt (Nat.pow_le_pow_right (by decide) (by omega)))
  have hlt1 : y.toNat % 2 ^ (w - 1) < 2 ^ (w - 1) := Nat.mod_lt _ (Nat.two_pow_pos _)
  have hlt2 : r.toNat < 2 := r.isLt
  rw [BitVec.toNat_add, hy, hr, Nat.mod_eq_of_lt (by omega)]

private theorem shl1_add_r_getLsbD_zero {w : Nat} (hw : 2 ≤ w) (y : BitVec w) (r : BitVec 1) :
    ((y <<< 1) + (r.zeroExtend w)).getLsbD 0 = r.getLsbD 0 := by
  simp only [BitVec.getLsbD, shl1_add_r_toNat hw, Nat.testBit_zero]
  have hlt : r.toNat < 2 := r.isLt
  have : (2 * (y.toNat % 2 ^ (w - 1)) + r.toNat) % 2 = r.toNat % 2 := by omega
  rw [this]

private theorem shl1_add_r_getLsbD_succ {w : Nat} (hw : 2 ≤ w) (y : BitVec w) (r : BitVec 1)
    (k : Nat) (hk : k + 1 < w) :
    ((y <<< 1) + (r.zeroExtend w)).getLsbD (k + 1) = y.getLsbD k := by
  simp only [BitVec.getLsbD, shl1_add_r_toNat hw, Nat.testBit_succ]
  have hlt : r.toNat < 2 := r.isLt
  have hdiv : (2 * (y.toNat % 2 ^ (w - 1)) + r.toNat) / 2 = y.toNat % 2 ^ (w - 1) := by omega
  rw [hdiv, Nat.testBit_mod_two_pow]
  have hkw : decide (k < w - 1) = true := decide_eq_true (by omega)
  simp [hkw]

private theorem sumFits_atom_eq_sumFitsBV (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    evalSigned false .sumFits c p r =
      sumFitsBV 65 0 6 2 1 (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64) := by
  unfold evalSigned evalAtom sumFitsBV
  dsimp only
  simp only [Bool.false_xor]
  have hc : (c.signExtend 64).signExtend 65 = c.signExtend 65 := by
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    simp only [BitVec.getLsbD_signExtend, hi, decide_true, Bool.true_and, BitVec.msb_eq_getLsbD_last]
    by_cases h64 : i < 64
    · simp [h64]
    · have hi64 : i = 64 := by omega
      subst hi64
      simp
  have hp : (p.zeroExtend 64).signExtend 65 = p.zeroExtend 65 := by revert p; decide
  have hr : (r.zeroExtend 64).signExtend 65 = r.zeroExtend 65 := by revert r; decide
  have h0 : BitVec.ofInt 65 0 + (c.signExtend 65 * BitVec.ofInt 65 6) =
      c.signExtend 65 * BitVec.ofInt 65 6 := by
    have hz : BitVec.ofInt 65 0 = 0#65 := by decide
    rw [hz, BitVec.zero_add]
  have h2 : (p.zeroExtend 65) * BitVec.ofInt 65 2 = (p.zeroExtend 65) <<< 1 := by
    have h2c : BitVec.ofInt 65 2 = (2 : BitVec 65) := by decide
    rw [h2c, bv_mul2_eq_shl1]
  have h1 : (r.zeroExtend 65) * BitVec.ofInt 65 1 = r.zeroExtend 65 := by
    have h1c : BitVec.ofInt 65 1 = 1#65 := by decide
    rw [h1c, BitVec.mul_one]
  rw [hc, hp, hr, h0, bv_mul6_65, h2, h1]
  let mul3 : BitVec 65 := c.signExtend 65 + (c.signExtend 65 <<< 1)
  let p65 : BitVec 65 := p.zeroExtend 65
  let sum3p : BitVec 65 := mul3 + p65
  have hshl_add : (mul3 <<< 1) + (p65 <<< 1) = sum3p <<< 1 := by
    rw [← bv_mul2_eq_shl1 mul3, ← bv_mul2_eq_shl1 p65, ← bv_mul2_eq_shl1 sum3p, ← BitVec.add_mul]
  change (!(xor (sum3p.getLsbD 62) (sum3p.getLsbD 63))) =
    (((mul3 <<< 1) + (p65 <<< 1) + r.zeroExtend 65) ==
     ((((mul3 <<< 1) + (p65 <<< 1) + r.zeroExtend 65).setWidth 64).signExtend 65))
  rw [hshl_add]
  let all : BitVec 65 := (sum3p <<< 1) + r.zeroExtend 65
  have hall63 : all.getLsbD 63 = sum3p.getLsbD 62 :=
    shl1_add_r_getLsbD_succ (by omega) sum3p r 62 (by omega)
  have hall64 : all.getLsbD 64 = sum3p.getLsbD 63 :=
    shl1_add_r_getLsbD_succ (by omega) sum3p r 63 (by omega)
  rw [← hall63, ← hall64]
  by_cases heqbit : all.getLsbD 63 = all.getLsbD 64
  · rw [heqbit]; simp only [Bool.xor_self, Bool.not_false]
    symm; apply beq_iff_eq.mpr
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    rw [BitVec.getLsbD_signExtend]
    simp only [hi, decide_true, Bool.true_and]
    by_cases h64 : i < 64
    · simp only [h64, ↓reduceIte, BitVec.getLsbD_setWidth, decide_true, Bool.true_and]
    · have hi64 : i = 64 := by omega
      subst hi64
      simp only [show ¬ (64 < 64) by omega, ↓reduceIte, BitVec.msb_eq_getLsbD_last,
        BitVec.getLsbD_setWidth, show decide (63 < 64) = true by decide, Bool.true_and]
      exact heqbit.symm
  · have hxor : (!(xor (all.getLsbD 63) (all.getLsbD 64))) = false := by
      cases h1b : all.getLsbD 63 <;> cases h2b : all.getLsbD 64 <;> simp_all
    rw [hxor]
    symm; apply Bool.eq_false_iff.mpr
    intro hbeq
    have heqv := beq_iff_eq.mp hbeq
    have h64 := congrArg (fun v => BitVec.getLsbD v 64) heqv
    simp only [BitVec.getLsbD_signExtend, show decide (64 < 65) = true by decide,
      show ¬ (64 < 64) by omega, ↓reduceIte, Bool.true_and,
      BitVec.msb_eq_getLsbD_last, BitVec.getLsbD_setWidth,
      show decide (63 < 64) = true by decide] at h64
    exact heqbit h64.symm

private theorem four_cond_atoms_eq_CircuitConditionsHold
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    (evalSigned true .c1Slt c p r &&
     evalSigned true .c2Sgt c p r &&
     evalSigned true .pEq3 c p r &&
     evalSigned false .sumFits c p r) =
      CircuitConditionsHold zeroOffsetCircuit c p r := by
  rw [sumFits_atom_eq_sumFitsBV]
  unfold CircuitConditionsHold evalSigned evalAtom
  dsimp only
  have hs1 : (!(BitVec.slt (c.signExtend 64) zeroOffsetCircuit.firstBound)) =
      BitVec.sle zeroOffsetCircuit.firstBound (c.signExtend 64) :=
    (BitVec.sle_eq_not_slt).symm
  have hs2 : (!(BitVec.slt zeroOffsetCircuit.lastBound (c.signExtend 64))) =
      BitVec.sle (c.signExtend 64) zeroOffsetCircuit.lastBound :=
    (BitVec.sle_eq_not_slt).symm
  have hpr : (!(p.getLsbD 0 && p.getLsbD 1)) =
      (BitVec.slt (p.zeroExtend 64) zeroOffsetCircuit.posBound &&
       BitVec.slt (r.zeroExtend 64) zeroOffsetCircuit.unitBound) := by
    unfold zeroOffsetCircuit; dsimp only; revert p r; decide
  have hex : (!zeroOffsetCircuit.emitsSumFits ||
      sumFitsBV zeroOffsetCircuit.sumFitsWidth zeroOffsetCircuit.sumConst
        zeroOffsetCircuit.coeffCycle zeroOffsetCircuit.coeffPos zeroOffsetCircuit.coeffUnit
        (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64)) =
      sumFitsBV 65 0 6 2 1 (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64) := by
    unfold zeroOffsetCircuit; rfl
  rw [Bool.true_xor, Bool.true_xor, Bool.true_xor, hs1, hs2, hpr, hex]
  simp only [Bool.and_assoc]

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

private theorem setWidth64_sum3p_getLsbD (c : BitVec 62) (p : BitVec 2) (k : Nat) (hk : k < 64) :
    ((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64)).getLsbD k =
      (((c.signExtend 65) + ((c.signExtend 65) <<< 1)) + (p.zeroExtend 65)).getLsbD k := by
  have heq : (c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) =
      (((c.signExtend 65) + ((c.signExtend 65) <<< 1)) + (p.zeroExtend 65)).setWidth 64 := by
    rw [bv_mul3_eq_add_shl1]
    apply BitVec.eq_of_toNat_eq
    have hc64 : (c.signExtend 64).toNat = ((c.signExtend 65).setWidth 64).toNat := by
      congr 1
      apply BitVec.eq_of_getLsbD_eq
      intro i hi
      simp only [BitVec.getLsbD_setWidth, BitVec.getLsbD_signExtend, hi,
        decide_eq_true (show i < 65 by omega), Bool.true_and]
    have hp64 : (p.zeroExtend 64).toNat = ((p.zeroExtend 65).setWidth 64).toNat := by
      revert p; decide
    simp only [BitVec.toNat_add, BitVec.toNat_setWidth, BitVec.toNat_shiftLeft, hc64, hp64]
    have hpow : (2 ^ 65 : Nat) = 2 ^ 64 * 2 := by decide
    have mod_step (a : Nat) : (a % 2 ^ 65) % 2 ^ 64 = a % 2 ^ 64 := by
      rw [hpow]; exact Nat.mod_mul_right_mod a (2 ^ 64) 2
    simp only [Nat.shiftLeft_eq, Nat.pow_one, mod_step, Nat.add_mod_mod, Nat.mod_add_mod]
    have hmul : (((c.signExtend 65).toNat % 2 ^ 64) * 2) % 2 ^ 64 =
        ((c.signExtend 65).toNat * 2) % 2 ^ 64 := Nat.mod_mul_mod _ 2 (2 ^ 64)
    rw [Nat.add_mod ((c.signExtend 65).toNat + ((c.signExtend 65).toNat % 2 ^ 64) * 2),
        Nat.add_mod (c.signExtend 65).toNat (((c.signExtend 65).toNat % 2 ^ 64) * 2),
        hmul, ← Nat.add_mod (c.signExtend 65).toNat ((c.signExtend 65).toNat * 2),
        ← Nat.add_mod]
  rw [heq, BitVec.getLsbD_setWidth, decide_eq_true hk, Bool.true_and]

private theorem word_atoms_eq_CircuitReconstruct64
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) (bs : List Bool)
    (hbs : bs = expectedWordSem.map (fun (n, a) => evalSigned n a c p r)) :
    BitVec.ofNat 64 (packBoolList bs) = CircuitReconstruct64 zeroOffsetCircuit c p r := by
  have hlen : bs.length = 64 := by subst hbs; simp [expectedWordSem]
  unfold CircuitReconstruct64 zeroOffsetCircuit
  dsimp only
  let s64 : BitVec 64 := (c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64)
  have hz0 : (0 : BitVec 64) = 0#64 := rfl
  have hz1 : s64 + (0 : BitVec 64) = s64 := by rw [hz0, BitVec.add_zero]
  have hz2 : ((s64 * (2 : BitVec 64)) + (r.zeroExtend 64)) - (0 : BitVec 64) =
      (s64 <<< 1) + (r.zeroExtend 64) := by
    rw [hz0, BitVec.sub_zero, bv_mul2_eq_shl1]
  change BitVec.ofNat 64 (packBoolList bs) =
    (((s64 + (0 : BitVec 64)) * (2 : BitVec 64)) + (r.zeroExtend 64)) - (0 : BitVec 64)
  rw [hz1, hz2]
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have hlt64 : packBoolList bs < 2 ^ 64 := by rw [← hlen]; exact packBoolList_lt_pow bs
  have lhs_bit : (BitVec.ofNat 64 (packBoolList bs)).getLsbD i = bs[i]'(by omega) := by
    simp only [BitVec.getLsbD, BitVec.toNat_ofNat, Nat.mod_eq_of_lt hlt64]
    exact packBoolList_testBit bs i (by omega)
  rw [lhs_bit]
  cases i with
  | zero =>
    rw [shl1_add_r_getLsbD_zero (by omega) s64 r]
    subst hbs; simp [expectedWordSem, evalSigned, evalAtom]
  | succ k =>
    rw [shl1_add_r_getLsbD_succ (by omega) s64 r k hi]
    have hs : s64.getLsbD k =
        (((c.signExtend 65) + ((c.signExtend 65) <<< 1)) + (p.zeroExtend 65)).getLsbD k :=
      setWidth64_sum3p_getLsbD c p k (by omega)
    rw [hs]
    subst hbs
    simp [expectedWordSem, evalSigned, evalAtom]

private theorem map_resolveSemLit_eq {sem : IdxTrie SemVal} {pt : PosTrie}
    {c : BitVec 62} {p : BitVec 2} {r : BitVec 1}
    (hAg : SemAgrees sem pt c p r) :
    ∀ (lits : List DagLit) (spec : List (Bool × Atom)),
      lits.map (resolveSemLit sem) = spec.map (fun (n, a) => SemVal.known n a) →
      lits.map (readLit pt) = spec.map (fun (n, a) => evalSigned n a c p r)
  | [], [], _ => rfl
  | [], _ :: _, h => by simp at h
  | _ :: _, [], h => by simp at h
  | lit :: lrest, (n, a) :: srest, h => by
    simp only [List.map_cons, List.cons.injEq] at h
    rw [List.map_cons, List.map_cons, resolveSemLit_sound hAg lit h.1,
        map_resolveSemLit_eq hAg lrest srest h.2]

private theorem mem_of_contains_semVal : ∀ {xs : List SemVal} {x : SemVal},
    xs.contains x = true → x ∈ xs
  | [], _, h => by simp [List.contains, List.elem] at h
  | hd :: tl, x, h => by
    simp only [List.contains, List.elem] at h
    cases hbeq : (x == hd) with
    | true =>
      have heq : x = hd := beq_iff_eq.mp hbeq
      subst heq
      exact List.Mem.head _
    | false =>
      rw [hbeq] at h
      exact List.Mem.tail _ (mem_of_contains_semVal h)

/-- General universal soundness theorem for `verifyCycleGraph`: ANY gate graph satisfying
    `verifyCycleGraph defs wordLits condLits = true` is strictly well-formed and implements
    `CircuitConditionsHold zeroOffsetCircuit` and `CircuitReconstruct64 zeroOffsetCircuit`
    across ALL `2^65` part-bit assignments `(c : BitVec 62) (p : BitVec 2) (r : BitVec 1)`. -/
theorem verifyCycleGraph_sound
    (defs : List GateOp) (wordLits condLits : List DagLit)
    (hver : verifyCycleGraph defs wordLits condLits = true) :
    wellFormedCycleInterface defs wordLits condLits = true ∧
    ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      let vals := evalDag defs (packInputBits c p r)
      condLits.all (readLit vals) = CircuitConditionsHold zeroOffsetCircuit c p r ∧
      evalWord64 vals wordLits = CircuitReconstruct64 zeroOffsetCircuit c p r := by
  unfold verifyCycleGraph at hver
  cases hwf : wellFormedCycleInterface defs wordLits condLits with
  | false => simp [hwf] at hver
  | true =>
    simp only [hwf, ↓reduceIte] at hver
    simp only [Bool.and_eq_true, beq_iff_eq] at hver
    rcases hver with ⟨⟨hwords, hcondsValid⟩, ⟨⟨⟨has1, has2⟩, has3⟩, has4⟩⟩
    refine ⟨rfl, ?_⟩
    intro c p r
    have hAg := inferDag_agrees defs c p r
    let vals := evalDag defs (packInputBits c p r)
    constructor
    · rw [← four_cond_atoms_eq_CircuitConditionsHold c p r]
      have hfwd :
          condLits.all (readLit vals) = true ↔
            (evalSigned true .c1Slt c p r = true ∧
             evalSigned true .c2Sgt c p r = true ∧
             evalSigned true .pEq3 c p r = true ∧
             evalSigned false .sumFits c p r = true) := by
        constructor
        · intro hall
          have mem_true : ∀ (n : Bool) (a : Atom),
              (condLits.map (resolveSemLit (inferDag defs))).contains (.known n a) = true →
              evalSigned n a c p r = true := by
            intro n a hcont
            have hmem : SemVal.known n a ∈ condLits.map (resolveSemLit (inferDag defs)) :=
              mem_of_contains_semVal hcont
            rw [List.mem_map] at hmem
            rcases hmem with ⟨lit, hlitMem, hlitSem⟩
            have hlitTrue : readLit vals lit = true := List.all_eq_true.mp hall lit hlitMem
            rw [← resolveSemLit_sound hAg lit hlitSem]
            exact hlitTrue
          exact ⟨mem_true _ _ has1, mem_true _ _ has2, mem_true _ _ has3, mem_true _ _ has4⟩
        · rintro ⟨e1, e2, e3, e4⟩
          apply List.all_eq_true.mpr
          intro lit hlitMem
          have hsemMem : resolveSemLit (inferDag defs) lit ∈
              condLits.map (resolveSemLit (inferDag defs)) := List.mem_map_of_mem hlitMem
          have hsv := List.all_eq_true.mp hcondsValid _ hsemMem
          cases hrsl : resolveSemLit (inferDag defs) lit with
          | untracked => rw [hrsl] at hsv; simp at hsv
          | known n a =>
            rw [hrsl] at hsv
            rw [resolveSemLit_sound hAg lit hrsl]
            unfold isExpectedCondSem at hsv
            simp only [Bool.or_eq_true, beq_iff_eq, Prod.mk.injEq] at hsv
            rcases hsv with ⟨⟨⟨rfl, rfl⟩ | ⟨rfl, rfl⟩⟩ | ⟨rfl, rfl⟩⟩ | ⟨rfl, rfl⟩
            · exact e1
            · exact e2
            · exact e3
            · exact e4
      by_cases hrhs : (evalSigned true .c1Slt c p r && evalSigned true .c2Sgt c p r &&
          evalSigned true .pEq3 c p r && evalSigned false .sumFits c p r) = true
      · rw [hrhs]
        simp only [Bool.and_eq_true] at hrhs
        exact hfwd.mpr ⟨hrhs.1.1.1, hrhs.1.1.2, hrhs.1.2, hrhs.2⟩
      · have hrhsF : (evalSigned true .c1Slt c p r && evalSigned true .c2Sgt c p r &&
            evalSigned true .pEq3 c p r && evalSigned false .sumFits c p r) = false :=
          Bool.eq_false_iff.mpr hrhs
        rw [hrhsF]
        apply Bool.eq_false_iff.mpr
        intro hlhs
        rcases hfwd.mp hlhs with ⟨e1, e2, e3, e4⟩
        apply hrhs; simp [e1, e2, e3, e4]
    · have hmap := map_resolveSemLit_eq hAg wordLits expectedWordSem hwords
      unfold evalWord64
      rw [← packBoolList_map_eq_foldr]
      exact word_atoms_eq_CircuitReconstruct64 c p r (wordLits.map (readLit vals)) hmap

/-! ## 4. Main Q140 theorems for Request A (`offset = 0`) and Request B (`offset = i64::MAX`) -/

theorem offset0_verifyCycleGraph_true :
    verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits = true := by
  decide

theorem offsetMax_verifyCycleGraph_true :
    verifyCycleGraph rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits = true := by
  rcases offset0_and_offsetMax_dags_identical with ⟨hd, hw, hc, _, _⟩
  rw [hd, hw, hc]
  exact offset0_verifyCycleGraph_true

/-- Universal `2^65` equivalence for Request A (`offset = 0`): for arbitrary 62-bit `c`, 2-bit `p`,
    and 1-bit `r` before restrictions, bound to `packInputBits`, the conjunction of actual conditions
    agrees in both directions with `CircuitConditionsHold rustExportedOffset0`, and the decoded
    64-bit word equals `CircuitReconstruct64 rustExportedOffset0` (on all tuples, and therefore on
    every admitted tuple). -/
theorem offset0_graph_iff_conditions_and_reconstruct
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    let vals := evalDag rustDagOffset0Defs (packInputBits c p r)
    rustDagOffset0CondLits.all (readLit vals) =
      CircuitConditionsHold rustExportedOffset0 c p r ∧
    evalWord64 vals rustDagOffset0WordLits =
      CircuitReconstruct64 rustExportedOffset0 c p r := by
  have hexp : rustExportedOffset0 = zeroOffsetCircuit := offset0_and_offsetMax_dags_identical.2.2.2.1
  rw [hexp]
  exact (verifyCycleGraph_sound _ _ _ offset0_verifyCycleGraph_true).2 c p r

/-- Universal `2^65` equivalence for Request B (`offset = i64::MAX` with effective offset `0`). -/
theorem offsetMax_graph_iff_conditions_and_reconstruct
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) :
    let vals := evalDag rustDagOffsetMaxDefs (packInputBits c p r)
    rustDagOffsetMaxCondLits.all (readLit vals) =
      CircuitConditionsHold rustExportedOffsetMax c p r ∧
    evalWord64 vals rustDagOffsetMaxWordLits =
      CircuitReconstruct64 rustExportedOffsetMax c p r := by
  have hexp : rustExportedOffsetMax = zeroOffsetCircuit := offset0_and_offsetMax_dags_identical.2.2.2.2
  rw [hexp]
  exact (verifyCycleGraph_sound _ _ _ offsetMax_verifyCycleGraph_true).2 c p r

/-- Explicit rejection behavior on `p = 3` (universally for all `c, r`) and on all eight 64-bit
    wrapping edge sums (`c = firstBound` with `p ∈ {0, 1}` and `c = lastBound` with `p ∈ {1, 2}`),
    plus out-of-range cycle counts `firstBound - 1` and `lastBound + 1`. -/
def dagAdmits (defs : List GateOp) (condLits : List DagLit)
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : Bool :=
  condLits.all (readLit (evalDag defs (packInputBits c p r)))

theorem rejected_tuples_p3_and_edge_sums :
    (∀ (c : BitVec 62) (r : BitVec 1),
      dagAdmits rustDagOffset0Defs rustDagOffset0CondLits c (3 : BitVec 2) r = false ∧
      dagAdmits rustDagOffsetMaxDefs rustDagOffsetMaxCondLits c (3 : BitVec 2) r = false) ∧
    (let cFirst : BitVec 62 := BitVec.ofInt 62 (-1537228672809129302)
     let cLast  : BitVec 62 := BitVec.ofInt 62 1537228672809129301
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 0 0 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 0 1 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 1 0 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cFirst 1 1 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 1 0 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 1 1 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 2 0 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits cLast 2 1 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits (BitVec.ofInt 62 (-1537228672809129303)) 2 1 = false ∧
     dagAdmits rustDagOffset0Defs rustDagOffset0CondLits (BitVec.ofInt 62 1537228672809129302) 0 0 = false) := by
  constructor
  · intro c r
    have h0 := (offset0_graph_iff_conditions_and_reconstruct c (3 : BitVec 2) r).1
    have hM := (offsetMax_graph_iff_conditions_and_reconstruct c (3 : BitVec 2) r).1
    have hexp0 : rustExportedOffset0 = zeroOffsetCircuit := offset0_and_offsetMax_dags_identical.2.2.2.1
    have hexpM : rustExportedOffsetMax = zeroOffsetCircuit := offset0_and_offsetMax_dags_identical.2.2.2.2
    have hp3 : BitVec.slt (((3 : BitVec 2)).zeroExtend 64) zeroOffsetCircuit.posBound = false := by decide
    have hcc : CircuitConditionsHold zeroOffsetCircuit c (3 : BitVec 2) r = false := by
      unfold CircuitConditionsHold
      rw [hp3]
      simp
    unfold dagAdmits
    rw [h0, hM, hexp0, hexpM, hcc]
    exact ⟨rfl, rfl⟩
  · have hadm : ∀ c p r,
        dagAdmits rustDagOffset0Defs rustDagOffset0CondLits c p r =
          CircuitConditionsHold zeroOffsetCircuit c p r := by
      intro c p r
      have h0 := (offset0_graph_iff_conditions_and_reconstruct c p r).1
      rw [offset0_and_offsetMax_dags_identical.2.2.2.1] at h0
      exact h0
    dsimp only
    simp only [hadm]
    decide

/-- End-to-end bijection relating Q114's `rustDagOffset0*` directly to `witness62` and universal
    `BitVec 64` coverage: EVERY 64-bit signed value `x` is accepted by `dagAcceptsWitness`, and an
    unrestricted `(c, p, r)` tuple is admitted by the gate graph and decodes `x` IF AND ONLY IF
    `(c, p, r) = witness62 x`. -/
theorem offset0_dag_accepts_every_signed64_uniquely (x : BitVec 64) :
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits rustDagOffset0CondLits x = true ∧
    ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      (let vals := evalDag rustDagOffset0Defs (packInputBits c p r)
       rustDagOffset0CondLits.all (readLit vals) = true ∧
       evalWord64 vals rustDagOffset0WordLits = x) ↔
      (c, p, r) = witness62 x := by
  have hexp : rustExportedOffset0 = zeroOffsetCircuit := offset0_and_offsetMax_dags_identical.2.2.2.1
  have hex :
      ∃ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
        CircuitConditionsHold zeroOffsetCircuit c p r = true ∧
        CircuitReconstruct64 zeroOffsetCircuit c p r = x ∧
        CircuitNoUnintendedWrap zeroOffsetCircuit c p r :=
    zeroOffsetCircuit_preserves_all_signed64 x
  rcases hex with ⟨cw, pw, rw, hcwCond, hcwRec, _⟩
  have huniq : (cw, pw, rw) = witness62 x := zeroOffsetCircuit_encoding_unique x cw pw rw hcwCond hcwRec
  have hhead : (rustDagOffset0Defs.head? == some .unused) = true := by decide
  have hlen : (rustDagOffset0WordLits.length == 64) = true := by decide
  have heqW := offset0_graph_iff_conditions_and_reconstruct cw pw rw
  rw [hexp] at heqW
  dsimp only at heqW
  constructor
  · unfold dagAcceptsWitness
    rw [← huniq]
    dsimp only
    rw [hhead, hlen, heqW.1, hcwCond, heqW.2, hcwRec]
    simp
  · intro c p r
    have heq := offset0_graph_iff_conditions_and_reconstruct c p r
    rw [hexp] at heq
    dsimp only at heq ⊢
    rw [heq.1, heq.2]
    constructor
    · rintro ⟨hc, hr⟩
      exact zeroOffsetCircuit_encoding_unique x c p r hc hr
    · intro hcp
      have hcw_eq : (c, p, r) = (cw, pw, rw) := by rw [hcp, huniq]
      rcases Prod.mk.inj hcw_eq with ⟨rfl, hp2⟩
      rcases Prod.mk.inj hp2 with ⟨rfl, rfl⟩
      exact ⟨hcwCond, hcwRec⟩

/-- End-to-end bijection relating Q114's `rustDagOffsetMax*` (`offset = i64::MAX` fallback) to
    `witness62` and universal `BitVec 64` coverage. -/
theorem offsetMax_dag_accepts_every_signed64_uniquely (x : BitVec 64) :
    dagAcceptsWitness rustDagOffsetMaxDefs rustDagOffsetMaxWordLits rustDagOffsetMaxCondLits x = true ∧
    ∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      (let vals := evalDag rustDagOffsetMaxDefs (packInputBits c p r)
       rustDagOffsetMaxCondLits.all (readLit vals) = true ∧
       evalWord64 vals rustDagOffsetMaxWordLits = x) ↔
      (c, p, r) = witness62 x := by
  rcases offset0_and_offsetMax_dags_identical with ⟨hd, hw, hc, _, _⟩
  rw [hd, hw, hc]
  exact offset0_dag_accepts_every_signed64_uniquely x

/-! ## 5. Distinguishing semantic controls: `42 ↔ 43` interior swap, wrong admission, restored graph -/

def c7p0DetectorLits : List DagLit :=
  [.pos (posOfNat 2), .pos (posOfNat 3), .pos (posOfNat 4)] ++
  ((List.range 59).map fun i => DagLit.neg (posOfNat (5 + i))) ++
  [.neg (posOfNat 365), .neg (posOfNat 366)]

/-- Build an AND chain in `O(K)` steps (single `++` at the end) starting at gate index `baseLen`. -/
def buildAndChainTail (baseLen : Nat) : List DagLit → List GateOp × PosIdx
  | [] => ([], .xH)
  | [lit] => ([.andGate lit (.pos .xH)], posOfNat baseLen)
  | l1 :: l2 :: rest =>
    let rec go (nextN : Nat) (prevIdx : PosIdx) (accRev : List GateOp) :
        List DagLit → List GateOp × PosIdx
      | [] => (accRev.reverse, prevIdx)
      | l :: ls =>
        let curIdx := posOfNat nextN
        go (nextN + 1) curIdx (GateOp.andGate (.pos prevIdx) l :: accRev) ls
    go (baseLen + 1) (posOfNat baseLen) [GateOp.andGate l1 l2] rest

/-- Well-formed mutated graph exchanging ONLY the output words for `42` `(7, 0, 0)` and `43`
    `(7, 0, 1)` by XOR-flipping `word[0]` (`r[0]`, gate `801`) when `(c = 7, p = 0)`. -/
def swap42And43Graph : List GateOp × List DagLit :=
  let n0 := rustDagOffset0Defs.length
  let (chainOps, detIdx) := buildAndChainTail n0 c7p0DetectorLits
  let flipIdx := posOfNat (n0 + chainOps.length)
  let ds2 := rustDagOffset0Defs ++ (chainOps ++ [GateOp.xorGate (.pos (posOfNat 801)) (.pos detIdx)])
  let w2 := (.pos flipIdx) :: rustDagOffset0WordLits.tail
  (ds2, w2)

def swap42And43Defs : List GateOp := swap42And43Graph.1
def swap42And43WordLits : List DagLit := swap42And43Graph.2

theorem control_swap_42_43_exposes_interior_permutation :
    wellFormedDag 65 swap42And43Defs swap42And43WordLits rustDagOffset0CondLits = true ∧
    dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 I64_MIN) = true ∧
    dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 (-1)) = true ∧
    dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 0) = true ∧
    dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 1) = true ∧
    dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 I64_MAX) = true ∧
    dagAdmits swap42And43Defs rustDagOffset0CondLits 7 0 0 = true ∧
    dagAdmits swap42And43Defs rustDagOffset0CondLits 7 0 1 = true ∧
    evalWord64 (evalDag swap42And43Defs (packInputBits 7 0 0)) swap42And43WordLits = (43 : BitVec 64) ∧
    evalWord64 (evalDag swap42And43Defs (packInputBits 7 0 1)) swap42And43WordLits = (42 : BitVec 64) ∧
    verifyCycleGraph swap42And43Defs swap42And43WordLits rustDagOffset0CondLits = false ∧
    ¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
        dagAdmits swap42And43Defs rustDagOffset0CondLits c p r = true →
        evalWord64 (evalDag swap42And43Defs (packInputBits c p r)) swap42And43WordLits =
          CircuitReconstruct64 rustExportedOffset0 c p r) := by
  have h1 : wellFormedDag 65 swap42And43Defs swap42And43WordLits rustDagOffset0CondLits = true := by decide
  have h2 : dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 I64_MIN) = true := by decide
  have h3 : dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 (-1)) = true := by decide
  have h4 : dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 0) = true := by decide
  have h5 : dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 1) = true := by decide
  have h6 : dagAcceptsWitness swap42And43Defs swap42And43WordLits rustDagOffset0CondLits
      (BitVec.ofInt 64 I64_MAX) = true := by decide
  have h7 : dagAdmits swap42And43Defs rustDagOffset0CondLits 7 0 0 = true := by decide
  have h8 : dagAdmits swap42And43Defs rustDagOffset0CondLits 7 0 1 = true := by decide
  have h9 : evalWord64 (evalDag swap42And43Defs (packInputBits 7 0 0)) swap42And43WordLits =
      (43 : BitVec 64) := by decide
  have h10 : evalWord64 (evalDag swap42And43Defs (packInputBits 7 0 1)) swap42And43WordLits =
      (42 : BitVec 64) := by decide
  have h11 : verifyCycleGraph swap42And43Defs swap42And43WordLits rustDagOffset0CondLits = false := by decide
  refine ⟨h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, ?_⟩
  intro hall
  have h42 := hall 7 0 0 h7
  rw [h9] at h42
  have hspec : CircuitReconstruct64 rustExportedOffset0 (7 : BitVec 62) (0 : BitVec 2) (0 : BitVec 1) =
      (42 : BitVec 64) := by decide
  rw [hspec] at h42
  have hne : (43 : BitVec 64) ≠ (42 : BitVec 64) := by decide
  exact hne h42

def wrongAdmissionCondLits : List DagLit :=
  rustDagOffset0CondLits.filter (fun lit => lit != .neg (posOfNat 368))

def commuteGate : GateOp → GateOp
  | .andGate a b => .andGate b a
  | .xorGate a b => .xorGate b a
  | op => op

def restoredOffset0Defs : List GateOp := rustDagOffset0Defs.map commuteGate
def restoredOffset0CondLits : List DagLit := rustDagOffset0CondLits.reverse

private theorem dagAcceptsWitness_filter
    (defs : List GateOp) (wordLits condLits : List DagLit) (pred : DagLit → Bool) (x : BitVec 64)
    (hok : dagAcceptsWitness defs wordLits condLits x = true) :
    dagAcceptsWitness defs wordLits (condLits.filter pred) x = true := by
  unfold dagAcceptsWitness at hok ⊢
  rcases hw : witness62 x with ⟨c, p, r⟩
  rw [hw] at hok
  dsimp only at hok ⊢
  simp only [Bool.and_eq_true] at hok ⊢
  refine ⟨⟨⟨hok.1.1.1, hok.1.1.2⟩, ?_⟩, hok.2⟩
  apply List.all_eq_true.mpr
  intro lit hmem
  rw [List.mem_filter] at hmem
  exact List.all_eq_true.mp hok.1.2 lit hmem.1

theorem control_wrong_admission_and_restored_graph :
    wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = true ∧
    wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = false ∧
    verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits
      (BitVec.ofInt 64 I64_MIN) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits
      (BitVec.ofInt 64 (-1)) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits
      (BitVec.ofInt 64 0) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits
      (BitVec.ofInt 64 1) = true ∧
    dagAcceptsWitness rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits
      (BitVec.ofInt 64 I64_MAX) = true ∧
    dagAdmits rustDagOffset0Defs wrongAdmissionCondLits 0 3 0 = true ∧
    verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = false ∧
    ¬ (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
        dagAdmits rustDagOffset0Defs wrongAdmissionCondLits c p r =
          CircuitConditionsHold rustExportedOffset0 c p r) ∧
    restoredOffset0Defs ≠ rustDagOffset0Defs ∧
    restoredOffset0CondLits ≠ rustDagOffset0CondLits ∧
    verifyCycleGraph restoredOffset0Defs rustDagOffset0WordLits restoredOffset0CondLits = true ∧
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      let vals := evalDag restoredOffset0Defs (packInputBits c p r)
      restoredOffset0CondLits.all (readLit vals) =
        CircuitConditionsHold rustExportedOffset0 c p r ∧
      evalWord64 vals rustDagOffset0WordLits =
        CircuitReconstruct64 rustExportedOffset0 c p r) := by
  have h1 : wellFormedDag 65 rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = true := by decide
  have h1b : wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = false := by
    simp [wellFormedCycleInterface, h1]; decide
  have h1c : verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false := by
    have hwfF : wellFormedCycleInterface rustDagOffset0Defs rustDagOffset0WordLits omittedFirstCondLits = false :=
      malformed_graphs_rejected_without_default_repair.2.2.2.2.2.2.2.2.2.2.2.1
    simp [verifyCycleGraph, hwfF]
  rcases rust_dag_five_points_offset0 with ⟨p1, p2, p3, p4, p5⟩
  have f1 := dagAcceptsWitness_filter _ _ _ (fun lit => lit != .neg (posOfNat 368)) _ p1
  have f2 := dagAcceptsWitness_filter _ _ _ (fun lit => lit != .neg (posOfNat 368)) _ p2
  have f3 := dagAcceptsWitness_filter _ _ _ (fun lit => lit != .neg (posOfNat 368)) _ p3
  have f4 := dagAcceptsWitness_filter _ _ _ (fun lit => lit != .neg (posOfNat 368)) _ p4
  have f5 := dagAcceptsWitness_filter _ _ _ (fun lit => lit != .neg (posOfNat 368)) _ p5
  have h7 : dagAdmits rustDagOffset0Defs wrongAdmissionCondLits 0 3 0 = true := by decide
  have h8 : verifyCycleGraph rustDagOffset0Defs rustDagOffset0WordLits wrongAdmissionCondLits = false := by
    simp [verifyCycleGraph, h1b]
  have h9 : decide (restoredOffset0Defs ≠ rustDagOffset0Defs) = true := by decide
  have h10 : decide (restoredOffset0CondLits ≠ rustDagOffset0CondLits) = true := by decide
  have h11 : verifyCycleGraph restoredOffset0Defs rustDagOffset0WordLits restoredOffset0CondLits = true := by decide
  refine ⟨h1, h1b, h1c, f1, f2, f3, f4, f5, h7, h8, ?_,
          of_decide_eq_true h9, of_decide_eq_true h10, h11, ?_⟩
  · intro hall
    have hp3 := hall 0 3 0
    rw [h7] at hp3
    have hspec : CircuitConditionsHold rustExportedOffset0 (0 : BitVec 62) (3 : BitVec 2) (0 : BitVec 1) = false := by
      decide
    rw [hspec] at hp3
    exact Bool.noConfusion hp3
  · intro c p r
    have hexp : rustExportedOffset0 = zeroOffsetCircuit := offset0_and_offsetMax_dags_identical.2.2.2.1
    rw [hexp]
    exact (verifyCycleGraph_sound _ _ _ h11).2 c p r

end CycleGraphEquiv
