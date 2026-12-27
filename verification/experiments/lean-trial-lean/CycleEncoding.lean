/-!
# Kernel-checked model of `Blaster::cycled` for 64-bit signed inputs

Models the cycle-encoding rule in `lib/src/bmc/bits/cycles.rs` (`Blaster::cycled`, `Blaster::part`,
`Blaster::has_room_for`), `lib/src/bmc/cycles.rs` (`Engine::in_cycles`), `lib/src/bmc/sums.rs`
(`Sums::of`, `Sums::fits`, `wrap`), and `lib/src/bmc/bits.rs` (`Blaster::sum_fits`), specialized to
64-bit signed words with explicit bit widths, sign/zero extension, wrapping reconstruction, wide
overflow checks, refusal conditions, and Boolean gate-DAG evaluation for source-bound exports.

No native evaluation (`bv_decide` / `native_decide` / `Lean.ofReduceBool`) is used; every theorem
is checked inside the Lean 4.36.0 kernel under `foundational-v1`.
-/

namespace CycleEncoding

def I64_MIN : Int := -9223372036854775808
def I64_MAX : Int :=  9223372036854775807
def POSITIONS : Int := 1048576   -- 1 << 20
def PLACES : Nat := 12
def MAX_CYCLED_INPUTS : Nat := 4
def SUM_TERMS_LIMIT : Nat := 16

def within64 (lo hi : Int) : Bool :=
  decide (I64_MIN ≤ lo ∧ hi ≤ I64_MAX)

def wrap64 (v : Int) : Int :=
  (BitVec.ofInt 64 v).toInt

/-- Bit length of a natural number (`0` for `0`, `⌊log₂ n⌋ + 1` for `n > 0`),
    matching `128 - (n as u128).leading_zeros()` for `n < 2^128`. -/
def natBitLen (n : Nat) : Nat :=
  if n = 0 then 0 else Nat.log2 n + 1

/-- `places = (128 - last.max(-first - 1).leading_zeros()) + 1` in `Blaster::cycled`
    (`lib/src/bmc/bits/cycles.rs:130`). -/
def placesOfBounds (first last : Int) : Nat :=
  let m : Int := max last (-first - 1)
  natBitLen m.toNat + 1

/-- `64 - (unit - 1).leading_zeros()` in `Blaster::part`
    (`lib/src/bmc/bits/cycles.rs:173`) for `unit ≥ 1`. -/
def partBitsOfSize (unit : Int) : Nat :=
  natBitLen (unit - 1).toNat

/-- Wide bit-vector width in `Blaster::sum_fits` (`lib/src/bmc/bits.rs:1320-1331`) for signed cycle
    word of `cycleBits` bits, unsigned `posBits`-bit position, and unsigned `unitBits`-bit unit part. -/
def sumFitsWidthOf (cycleBits posBits unitBits : Nat) (c0 kC kP kR : Int) : Nat :=
  let cBound : Int := (2 ^ (cycleBits - 1) : Nat)
  let pBound : Int := (2 ^ posBits : Nat) - 1
  let rBound : Int := (2 ^ unitBits : Nat) - 1
  let most : Int := c0.natAbs + kC.natAbs * cBound + kP.natAbs * pBound + kR.natAbs * rBound
  max (natBitLen most.toNat + 1) 64

structure UnitSpec where
  size : Int
  constant : Int
  wordsCount : Nat
  deriving Repr, DecidableEq

inductive BranchOutcome where
  | ordinary
  | fallbackZeroOrigin (firstLastOutside originOutside tooManyTerms : Bool)
  deriving Repr, DecidableEq

/-- Exact circuit parameters emitted by `Blaster::cycled` after branch selection. -/
structure EmittedCircuit where
  effectiveOffset : BitVec 64
  cycleBits : Nat
  posBits : Nat
  unitBits : Nat
  firstBound : BitVec 64
  lastBound : BitVec 64
  posBound : BitVec 64
  unitBound : BitVec 64
  sumConst : Int
  coeffCycle : Int
  coeffPos : Int
  coeffUnit : Int
  emitsSumFits : Bool
  sumFitsWidth : Nat
  deriving Repr, DecidableEq

/-- Full specification of `Blaster::cycled` on width 64, range `all(64)`, one unit with no
    auxiliary words, retaining pre-branch diagnostics alongside the emitted `circuit`. -/
structure EmittedSpec where
  branch : BranchOutcome
  rawFirst : Int
  rawLast : Int
  scaledOrigin : Int
  circuit : EmittedCircuit
  deriving Repr, DecidableEq

/-- Build the terminal circuit parameters once the guard has accepted `(uSize, uConst, sz, off)`. -/
def buildAcceptedSpec (branch : BranchOutcome) (rawFirst rawLast scaledOrigin : Int)
    (uSize uConst sz off : Int) : EmittedSpec :=
  let low0 : Int := (I64_MIN + uConst) / uSize
  let high0 : Int := (I64_MAX + uConst) / uSize
  let first : Int := (low0 - off) / sz
  let last : Int := (high0 - off) / sz
  let cBits : Nat := placesOfBounds first last
  let pBits : Nat := partBitsOfSize sz
  let uBits : Nat := partBitsOfSize uSize
  let kC : Int := wrap64 (sz * uSize)
  let kP : Int := wrap64 uSize
  let kR : Int := 1
  let c0 : Int := wrap64 (wrap64 off * uSize - uConst)
  let cLow : Int := -((2 ^ (cBits - 1) : Nat) : Int)
  let cHigh : Int := ((2 ^ (cBits - 1) : Nat) : Int) - 1
  let pHigh : Int := ((2 ^ pBits : Nat) : Int) - 1
  let rHigh : Int := ((2 ^ uBits : Nat) : Int) - 1
  let spanLow : Int := c0 + kC * cLow
  let spanHigh : Int := c0 + kC * cHigh + kP * pHigh + kR * rHigh
  let fitsWithoutCheck : Bool := decide (spanLow = wrap64 spanLow ∧ spanHigh = wrap64 spanHigh)
  let wide : Nat := sumFitsWidthOf cBits pBits uBits c0 kC kP kR
  { branch := branch
    rawFirst := rawFirst
    rawLast := rawLast
    scaledOrigin := scaledOrigin
    circuit :=
      { effectiveOffset := BitVec.ofInt 64 off
        cycleBits := cBits
        posBits := pBits
        unitBits := uBits
        firstBound := BitVec.ofInt 64 first
        lastBound := BitVec.ofInt 64 last
        posBound := BitVec.ofInt 64 sz
        unitBound := BitVec.ofInt 64 uSize
        sumConst := c0
        coeffCycle := kC
        coeffPos := kP
        coeffUnit := kR
        emitsSumFits := !fitsWithoutCheck
        sumFitsWidth := wide } }

/-- Exact decision of `Blaster::cycled` on width 64, range `all(64)`, and a single-unit `Shape`
    with no auxiliary words (`lib/src/bmc/bits/cycles.rs:109-169`). -/
def deriveSpec (u : UnitSpec) (sz off : Int) : EmittedSpec :=
  let low0 : Int := (I64_MIN + u.constant) / u.size
  let high0 : Int := (I64_MAX + u.constant) / u.size
  let first : Int := (low0 - off) / sz
  let last : Int := (high0 - off) / sz
  let origin : Int := off * u.size - u.constant
  let terms : Nat := 2 + (1 + u.wordsCount)
  let badBounds : Bool := !within64 first last
  let badOrigin : Bool := !within64 origin origin
  let badTerms : Bool := decide (terms > SUM_TERMS_LIMIT)
  if badBounds || badOrigin || badTerms then
    buildAcceptedSpec (.fallbackZeroOrigin badBounds badOrigin badTerms) first last origin u.size 0 sz 0
  else
    buildAcceptedSpec .ordinary first last origin u.size u.constant sz off

/-- Mutated decision rule removing ONLY the scaled-origin safeguard `!within((origin, origin), all(64))`
    while keeping `!within((first, last), all(64))` and `terms > sums::TERMS` intact. -/
def deriveSpecNoOriginGuard (u : UnitSpec) (sz off : Int) : EmittedSpec :=
  let low0 : Int := (I64_MIN + u.constant) / u.size
  let high0 : Int := (I64_MAX + u.constant) / u.size
  let first : Int := (low0 - off) / sz
  let last : Int := (high0 - off) / sz
  let origin : Int := off * u.size - u.constant
  let terms : Nat := 2 + (1 + u.wordsCount)
  let badBounds : Bool := !within64 first last
  let badTerms : Bool := decide (terms > SUM_TERMS_LIMIT)
  if badBounds || badTerms then
    buildAcceptedSpec (.fallbackZeroOrigin badBounds false badTerms) first last origin u.size 0 sz 0
  else
    buildAcceptedSpec .ordinary first last origin u.size u.constant sz off

def trialUnit : UnitSpec := { size := 2, constant := 0, wordsCount := 0 }
def specOffset0 : EmittedSpec := deriveSpec trialUnit 3 0
def specOffsetMax : EmittedSpec := deriveSpec trialUnit 3 I64_MAX
def specOffsetMaxUnguarded : EmittedSpec := deriveSpecNoOriginGuard trialUnit 3 I64_MAX

/-- Canonical concrete `EmittedCircuit` for the zero-offset (and fallback) path. -/
def zeroOffsetCircuit : EmittedCircuit :=
  { effectiveOffset := (0 : BitVec 64)
    cycleBits := 62
    posBits := 2
    unitBits := 1
    firstBound := BitVec.ofInt 64 (-1537228672809129302)
    lastBound := BitVec.ofInt 64 1537228672809129301
    posBound := (3 : BitVec 64)
    unitBound := (2 : BitVec 64)
    sumConst := 0
    coeffCycle := 6
    coeffPos := 2
    coeffUnit := 1
    emitsSumFits := true
    sumFitsWidth := 65 }

/-- Canonical concrete `EmittedCircuit` for the unguarded `offset = i64::MAX` mutation. -/
def unguardedMaxCircuit : EmittedCircuit :=
  { effectiveOffset := BitVec.ofInt 64 I64_MAX
    cycleBits := 63
    posBits := 2
    unitBits := 1
    firstBound := BitVec.ofInt 64 (-4611686018427387904)
    lastBound := BitVec.ofInt 64 (-1537228672809129302)
    posBound := (3 : BitVec 64)
    unitBound := (2 : BitVec 64)
    sumConst := -2
    coeffCycle := 6
    coeffPos := 2
    coeffUnit := 1
    emitsSumFits := true
    sumFitsWidth := 66 }

/-- Exact `Blaster::has_room_for` predicate (`lib/src/bmc/bits/cycles.rs:185-187`). -/
def hasRoomFor (size : Int) (positionsLen : Nat) (wordsMode transcriptActive : Bool) : Bool :=
  decide (3 ≤ size ∧ size ≤ POSITIONS) &&
  decide (positionsLen < PLACES) &&
  !wordsMode &&
  !transcriptActive

/-- Exact `Engine::in_cycles` acceptance predicate (`lib/src/bmc/cycles.rs:122-134`) once slots resolve. -/
def inCyclesAccepts (size cycleProduct : Int) (negZeroMinusBefore : Int)
    (positionsLen activeCyclesLen : Nat)
    (wordsMode transcriptActive slotAlreadyCycled : Bool) : Bool :=
  within64 negZeroMinusBefore negZeroMinusBefore &&
  hasRoomFor size positionsLen wordsMode transcriptActive &&
  decide (cycleProduct < I64_MAX) &&
  decide (activeCyclesLen < MAX_CYCLED_INPUTS) &&
  !slotAlreadyCycled

/-- Exact wide bit-vector circuit of `Blaster::sum_fits` (`lib/src/bmc/bits.rs:1332-1342`). -/
def sumFitsBV (wide : Nat) (c0 kC kP kR : Int) (c64 p64 r64 : BitVec 64) : Bool :=
  let all : BitVec wide :=
    BitVec.ofInt wide c0 +
    (c64.signExtend wide) * BitVec.ofInt wide kC +
    (p64.signExtend wide) * BitVec.ofInt wide kP +
    (r64.signExtend wide) * BitVec.ofInt wide kR
  let back : BitVec wide := (all.setWidth 64).signExtend wide
  all == back

/-- All constraints emitted by `Blaster::cycled` for `(c, p, r)` under `circ`. -/
def CircuitConditionsHold {n : Nat} (circ : EmittedCircuit)
    (c : BitVec n) (p : BitVec 2) (r : BitVec 1) : Bool :=
  BitVec.sle circ.firstBound (c.signExtend 64) &&
  BitVec.sle (c.signExtend 64) circ.lastBound &&
  BitVec.slt (p.zeroExtend 64) circ.posBound &&
  BitVec.slt (r.zeroExtend 64) circ.unitBound &&
  (!circ.emitsSumFits ||
    sumFitsBV circ.sumFitsWidth circ.sumConst circ.coeffCycle circ.coeffPos circ.coeffUnit
      (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64))

/-- 64-bit two's-complement reconstruction built by `Blaster::cycled`
    (`lib/src/bmc/bits/cycles.rs:139-156`). -/
def CircuitReconstruct64 {n : Nat} (circ : EmittedCircuit)
    (c : BitVec n) (p : BitVec 2) (r : BitVec 1) : BitVec 64 :=
  (((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + circ.effectiveOffset) * (2 : BitVec 64)) +
    (r.zeroExtend 64) - (0 : BitVec 64)

/-- Every intermediate 64-bit operation in `CircuitReconstruct64` agrees with unbounded `Int` arithmetic. -/
def CircuitNoUnintendedWrap {n : Nat} (circ : EmittedCircuit)
    (c : BitVec n) (p : BitVec 2) (r : BitVec 1) : Prop :=
  ((c.signExtend 64) * (3 : BitVec 64)).toInt = 3 * (c.signExtend 64).toInt ∧
  ((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64)).toInt =
    3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt ∧
  ((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + circ.effectiveOffset).toInt =
    3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + circ.effectiveOffset.toInt ∧
  ((((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + circ.effectiveOffset) * (2 : BitVec 64))).toInt =
    2 * (3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + circ.effectiveOffset.toInt) ∧
  (CircuitReconstruct64 circ c p r).toInt =
    2 * (3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + circ.effectiveOffset.toInt) +
      (r.zeroExtend 64).toInt

/-- Target property on an emitted circuit: every signed 64-bit `x` has a valid representation
    satisfying all emitted conditions and reconstructing `x` without unintended wrap. -/
def CircuitPreservesAllSigned64 (circ : EmittedCircuit) : Prop :=
  ∀ x : BitVec 64,
    ∃ (c : BitVec circ.cycleBits) (p : BitVec 2) (r : BitVec 1),
      CircuitConditionsHold circ c p r = true ∧
      CircuitReconstruct64 circ c p r = x ∧
      CircuitNoUnintendedWrap circ c p r

def PreservesAllSigned64 (spec : EmittedSpec) : Prop :=
  CircuitPreservesAllSigned64 spec.circuit

/-! ## Concrete decision & branch theorems -/

theorem offset0_branch_and_origin :
    specOffset0.branch = .ordinary ∧
    specOffset0.scaledOrigin = 0 ∧
    specOffset0.circuit = zeroOffsetCircuit := by
  decide

theorem offsetMax_branch_and_fallback :
    specOffsetMax.rawFirst = -4611686018427387904 ∧
    specOffsetMax.rawLast = -1537228672809129302 ∧
    within64 specOffsetMax.rawFirst specOffsetMax.rawLast = true ∧
    specOffsetMax.scaledOrigin = 18446744073709551614 ∧
    within64 specOffsetMax.scaledOrigin specOffsetMax.scaledOrigin = false ∧
    specOffsetMax.branch = .fallbackZeroOrigin false true false ∧
    specOffsetMax.circuit = zeroOffsetCircuit := by
  decide

theorem unguarded_offsetMax_parameters :
    specOffsetMaxUnguarded.branch = .ordinary ∧
    specOffsetMaxUnguarded.circuit = unguardedMaxCircuit := by
  decide

theorem refusal_cases_characterized :
    hasRoomFor 3 0 false false = true ∧
    hasRoomFor 2 0 false false = false ∧
    hasRoomFor (POSITIONS + 1) 0 false false = false ∧
    hasRoomFor 3 PLACES false false = false ∧
    hasRoomFor 3 0 true false = false ∧
    hasRoomFor 3 0 false true = false ∧
    inCyclesAccepts 3 6 0 0 0 false false false = true ∧
    inCyclesAccepts 3 6 0 0 0 false true false = false ∧
    inCyclesAccepts 3 I64_MAX 0 0 0 false false false = false ∧
    inCyclesAccepts 3 6 (I64_MAX + 1) 0 0 false false false = false ∧
    inCyclesAccepts 3 6 0 0 MAX_CYCLED_INPUTS false false false = false ∧
    inCyclesAccepts 3 6 0 0 0 false false true = false := by
  decide

/-! ## Helper lemmas connecting `BitVec` operations and `Int` arithmetic -/

private theorem setWidth_signExtend_self {w v : Nat} (h : w ≤ v) (x : BitVec w) :
    (x.signExtend v).setWidth w = x := by
  ext i hi
  have h1 : ((x.signExtend v).setWidth w)[i] = (x.signExtend v).getLsbD i := by
    rw [BitVec.getElem_setWidth, BitVec.getLsbD_eq_getElem (by omega)]
  have h2 : x[i] = x.getLsbD i := (BitVec.getLsbD_eq_getElem hi).symm
  rw [h1, h2, BitVec.getLsbD_signExtend]
  have hv : decide (i < v) = true := decide_eq_true (by omega)
  simp only [hv, hi, ↓reduceIte, Bool.true_and]

private theorem toInt_zeroExtend64_2 (p : BitVec 2) :
    (p.zeroExtend 64).toInt = (p.toNat : Int) := by
  revert p; decide

private theorem toInt_zeroExtend64_1 (r : BitVec 1) :
    (r.zeroExtend 64).toInt = (r.toNat : Int) := by
  revert r; decide

private theorem toInt_ofNat_2 (n : Int) (h0 : 0 ≤ n) (h1 : n < 3) :
    ((BitVec.ofInt 2 n).zeroExtend 64).toInt = n := by
  have : n = 0 ∨ n = 1 ∨ n = 2 := by omega
  rcases this with rfl | rfl | rfl <;> decide

private theorem toInt_ofNat_1 (n : Int) (h0 : 0 ≤ n) (h1 : n < 2) :
    ((BitVec.ofInt 1 n).zeroExtend 64).toInt = n := by
  have : n = 0 ∨ n = 1 := by omega
  rcases this with rfl | rfl <;> decide

private theorem bmod64_self (n : Int) (hlo : -9223372036854775808 ≤ n) (hhi : n < 9223372036854775808) :
    n.bmod (2 ^ 64) = n := by
  apply Int.bmod_eq_of_le <;> omega

private theorem bmod65_self (n : Int) (hlo : -18446744073709551616 ≤ n) (hhi : n < 18446744073709551616) :
    n.bmod (2 ^ 65) = n := by
  apply Int.bmod_eq_of_le <;> omega

private theorem bmod66_self (n : Int) (hlo : -36893488147419103232 ≤ n) (hhi : n < 36893488147419103232) :
    n.bmod (2 ^ 66) = n := by
  apply Int.bmod_eq_of_le <;> omega

private theorem wide65_linear_toInt (c64 p64 r64 : BitVec 64)
    (hc_lo : -2305843009213693952 ≤ c64.toInt) (hc_hi : c64.toInt < 2305843009213693952)
    (hp_lo : 0 ≤ p64.toInt) (hp_hi : p64.toInt ≤ 3)
    (hr_lo : 0 ≤ r64.toInt) (hr_hi : r64.toInt ≤ 1) :
    (BitVec.ofInt 65 0 +
      (c64.signExtend 65) * BitVec.ofInt 65 6 +
      (p64.signExtend 65) * BitVec.ofInt 65 2 +
      (r64.signExtend 65) * BitVec.ofInt 65 1).toInt =
    6 * c64.toInt + 2 * p64.toInt + r64.toInt := by
  have h0 : (BitVec.ofInt 65 0).toInt = 0 := by decide
  have h6 : (BitVec.ofInt 65 6).toInt = 6 := by decide
  have h2 : (BitVec.ofInt 65 2).toInt = 2 := by decide
  have h1 : (BitVec.ofInt 65 1).toInt = 1 := by decide
  have hcs : (c64.signExtend 65).toInt = c64.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hps : (p64.signExtend 65).toInt = p64.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hrs : (r64.signExtend 65).toInt = r64.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hm1 : ((c64.signExtend 65) * BitVec.ofInt 65 6).toInt = 6 * c64.toInt := by
    rw [BitVec.toInt_mul, hcs, h6, bmod65_self] <;> omega
  have hm2 : ((p64.signExtend 65) * BitVec.ofInt 65 2).toInt = 2 * p64.toInt := by
    rw [BitVec.toInt_mul, hps, h2, bmod65_self] <;> omega
  have hm3 : ((r64.signExtend 65) * BitVec.ofInt 65 1).toInt = r64.toInt := by
    rw [BitVec.toInt_mul, hrs, h1, bmod65_self] <;> omega
  have ha1 : (BitVec.ofInt 65 0 + (c64.signExtend 65) * BitVec.ofInt 65 6).toInt = 6 * c64.toInt := by
    rw [BitVec.toInt_add, h0, hm1, bmod65_self] <;> omega
  have ha2 : (BitVec.ofInt 65 0 + (c64.signExtend 65) * BitVec.ofInt 65 6 +
      (p64.signExtend 65) * BitVec.ofInt 65 2).toInt = 6 * c64.toInt + 2 * p64.toInt := by
    rw [BitVec.toInt_add, ha1, hm2, bmod65_self] <;> omega
  rw [BitVec.toInt_add, ha2, hm3, bmod65_self] <;> omega

private theorem sumFitsBV_65_true_of_in_i64 (c64 p64 r64 : BitVec 64)
    (hc_lo : -2305843009213693952 ≤ c64.toInt) (hc_hi : c64.toInt < 2305843009213693952)
    (hp_lo : 0 ≤ p64.toInt) (hp_hi : p64.toInt ≤ 3)
    (hr_lo : 0 ≤ r64.toInt) (hr_hi : r64.toInt ≤ 1)
    (hfit_lo : -9223372036854775808 ≤ 6 * c64.toInt + 2 * p64.toInt + r64.toInt)
    (hfit_hi : 6 * c64.toInt + 2 * p64.toInt + r64.toInt < 9223372036854775808) :
    sumFitsBV 65 0 6 2 1 c64 p64 r64 = true := by
  unfold sumFitsBV
  dsimp only
  let all : BitVec 65 :=
    BitVec.ofInt 65 0 +
    (c64.signExtend 65) * BitVec.ofInt 65 6 +
    (p64.signExtend 65) * BitVec.ofInt 65 2 +
    (r64.signExtend 65) * BitVec.ofInt 65 1
  have hall : all.toInt = 6 * c64.toInt + 2 * p64.toInt + r64.toInt :=
    wide65_linear_toInt c64 p64 r64 hc_lo hc_hi hp_lo hp_hi hr_lo hr_hi
  change (all == (all.setWidth 64).signExtend 65) = true
  let w64 : BitVec 64 := BitVec.ofInt 64 all.toInt
  have hw64 : w64.toInt = all.toInt := by
    apply BitVec.toInt_ofInt_eq_self (by decide)
    · simpa [hall] using hfit_lo
    · simpa [hall] using hfit_hi
  have hall_eq : all = w64.signExtend 65 := by
    apply BitVec.eq_of_toInt_eq
    rw [BitVec.toInt_signExtend_of_le (by decide), hw64]
  have hback : (all.setWidth 64).signExtend 65 = all := by
    rw [hall_eq, setWidth_signExtend_self (by decide)]
  exact beq_iff_eq.mpr hback.symm

private theorem sumFitsBV_65_bounds_of_true (c64 p64 r64 : BitVec 64)
    (hc_lo : -2305843009213693952 ≤ c64.toInt) (hc_hi : c64.toInt < 2305843009213693952)
    (hp_lo : 0 ≤ p64.toInt) (hp_hi : p64.toInt ≤ 3)
    (hr_lo : 0 ≤ r64.toInt) (hr_hi : r64.toInt ≤ 1)
    (h : sumFitsBV 65 0 6 2 1 c64 p64 r64 = true) :
    -9223372036854775808 ≤ 6 * c64.toInt + 2 * p64.toInt + r64.toInt ∧
    6 * c64.toInt + 2 * p64.toInt + r64.toInt < 9223372036854775808 := by
  unfold sumFitsBV at h
  dsimp only at h
  let all : BitVec 65 :=
    BitVec.ofInt 65 0 +
    (c64.signExtend 65) * BitVec.ofInt 65 6 +
    (p64.signExtend 65) * BitVec.ofInt 65 2 +
    (r64.signExtend 65) * BitVec.ofInt 65 1
  have hall : all.toInt = 6 * c64.toInt + 2 * p64.toInt + r64.toInt :=
    wide65_linear_toInt c64 p64 r64 hc_lo hc_hi hp_lo hp_hi hr_lo hr_hi
  have heq : all = (all.setWidth 64).signExtend 65 := beq_iff_eq.mp h
  have hto : all.toInt = (all.setWidth 64).toInt := by
    have := congrArg BitVec.toInt heq
    simpa [BitVec.toInt_signExtend_of_le (by decide : 64 ≤ 65)] using this
  have hlo64 : -(2 ^ (64 - 1) : Int) ≤ (all.setWidth 64).toInt := BitVec.le_toInt (all.setWidth 64)
  have hhi64 : (all.setWidth 64).toInt < (2 ^ (64 - 1) : Int) := BitVec.toInt_lt
  omega

private theorem sumFitsBV_66_bounds_of_true (c64 p64 r64 : BitVec 64)
    (hc_lo : -4611686018427387904 ≤ c64.toInt) (hc_hi : c64.toInt < 4611686018427387904)
    (hp_lo : 0 ≤ p64.toInt) (hp_hi : p64.toInt ≤ 3)
    (hr_lo : 0 ≤ r64.toInt) (hr_hi : r64.toInt ≤ 1)
    (h : sumFitsBV 66 (-2) 6 2 1 c64 p64 r64 = true) :
    -9223372036854775808 ≤ -2 + 6 * c64.toInt + 2 * p64.toInt + r64.toInt ∧
    -2 + 6 * c64.toInt + 2 * p64.toInt + r64.toInt < 9223372036854775808 := by
  unfold sumFitsBV at h
  dsimp only at h
  have hm2c : (BitVec.ofInt 66 (-2)).toInt = -2 := by decide
  have h6 : (BitVec.ofInt 66 6).toInt = 6 := by decide
  have h2 : (BitVec.ofInt 66 2).toInt = 2 := by decide
  have h1 : (BitVec.ofInt 66 1).toInt = 1 := by decide
  have hcs : (c64.signExtend 66).toInt = c64.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hps : (p64.signExtend 66).toInt = p64.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hrs : (r64.signExtend 66).toInt = r64.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hm1 : ((c64.signExtend 66) * BitVec.ofInt 66 6).toInt = 6 * c64.toInt := by
    rw [BitVec.toInt_mul, hcs, h6, bmod66_self] <;> omega
  have hm2 : ((p64.signExtend 66) * BitVec.ofInt 66 2).toInt = 2 * p64.toInt := by
    rw [BitVec.toInt_mul, hps, h2, bmod66_self] <;> omega
  have hm3 : ((r64.signExtend 66) * BitVec.ofInt 66 1).toInt = r64.toInt := by
    rw [BitVec.toInt_mul, hrs, h1, bmod66_self] <;> omega
  have ha1 : (BitVec.ofInt 66 (-2) + (c64.signExtend 66) * BitVec.ofInt 66 6).toInt =
      -2 + 6 * c64.toInt := by
    rw [BitVec.toInt_add, hm2c, hm1, bmod66_self] <;> omega
  have ha2 : (BitVec.ofInt 66 (-2) + (c64.signExtend 66) * BitVec.ofInt 66 6 +
      (p64.signExtend 66) * BitVec.ofInt 66 2).toInt =
      -2 + 6 * c64.toInt + 2 * p64.toInt := by
    rw [BitVec.toInt_add, ha1, hm2, bmod66_self] <;> omega
  let all : BitVec 66 :=
    BitVec.ofInt 66 (-2) +
    (c64.signExtend 66) * BitVec.ofInt 66 6 +
    (p64.signExtend 66) * BitVec.ofInt 66 2 +
    (r64.signExtend 66) * BitVec.ofInt 66 1
  have hall : all.toInt = -2 + 6 * c64.toInt + 2 * p64.toInt + r64.toInt := by
    dsimp only [all]
    rw [BitVec.toInt_add, ha2, hm3, bmod66_self] <;> omega
  have heq : all = (all.setWidth 64).signExtend 66 := beq_iff_eq.mp h
  have hto : all.toInt = (all.setWidth 64).toInt := by
    have := congrArg BitVec.toInt heq
    simpa [BitVec.toInt_signExtend_of_le (by decide : 64 ≤ 66)] using this
  have hlo64 : -(2 ^ (64 - 1) : Int) ≤ (all.setWidth 64).toInt := BitVec.le_toInt (all.setWidth 64)
  have hhi64 : (all.setWidth 64).toInt < (2 ^ (64 - 1) : Int) := BitVec.toInt_lt
  omega

/-! ## Independent Euclidean floor witness `x = 2(3c + p) + r` -/

def witness62 (x : BitVec 64) : BitVec 62 × BitVec 2 × BitVec 1 :=
  let rInt : Int := x.toInt % 2
  let q : Int := x.toInt / 2
  let pInt : Int := q % 3
  let cInt : Int := q / 3
  (BitVec.ofInt 62 cInt, BitVec.ofInt 2 pInt, BitVec.ofInt 1 rInt)

private theorem reconstruct_zero_offset_exact (c : BitVec 62) (p : BitVec 2) (r : BitVec 1)
    (hc_lo : -1537228672809129302 ≤ (c.signExtend 64).toInt)
    (hc_hi : (c.signExtend 64).toInt ≤ 1537228672809129301)
    (_hp_hi : (p.zeroExtend 64).toInt < 3)
    (hfit_lo : -9223372036854775808 ≤ 6 * (c.signExtend 64).toInt + 2 * (p.zeroExtend 64).toInt + (r.zeroExtend 64).toInt)
    (hfit_hi : 6 * (c.signExtend 64).toInt + 2 * (p.zeroExtend 64).toInt + (r.zeroExtend 64).toInt < 9223372036854775808) :
    CircuitNoUnintendedWrap zeroOffsetCircuit c p r := by
  unfold CircuitNoUnintendedWrap CircuitReconstruct64 zeroOffsetCircuit
  dsimp only
  have hp0 : 0 ≤ (p.zeroExtend 64).toInt := by rw [toInt_zeroExtend64_2]; omega
  have hp3 : (p.zeroExtend 64).toInt ≤ 3 := by
    rw [toInt_zeroExtend64_2]; have := p.isLt; omega
  have hr0 : 0 ≤ (r.zeroExtend 64).toInt := by rw [toInt_zeroExtend64_1]; omega
  have hr1 : (r.zeroExtend 64).toInt ≤ 1 := by
    rw [toInt_zeroExtend64_1]; have := r.isLt; omega
  have hc3 : ((3 : BitVec 64)).toInt = 3 := by decide
  have hc2 : ((2 : BitVec 64)).toInt = 2 := by decide
  have hc0 : ((0 : BitVec 64)).toInt = 0 := by decide
  have s1 : ((c.signExtend 64) * (3 : BitVec 64)).toInt = 3 * (c.signExtend 64).toInt := by
    rw [BitVec.toInt_mul, hc3, bmod64_self] <;> omega
  have s2 : ((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64)).toInt =
      3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt := by
    rw [BitVec.toInt_add, s1, bmod64_self] <;> omega
  have s3 : ((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + (0 : BitVec 64)).toInt =
      3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + ((0 : BitVec 64)).toInt := by
    rw [BitVec.toInt_add, s2, hc0, bmod64_self] <;> omega
  have s4 : ((((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + (0 : BitVec 64)) * (2 : BitVec 64))).toInt =
      2 * (3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + ((0 : BitVec 64)).toInt) := by
    rw [BitVec.toInt_mul, s3, hc2, hc0, bmod64_self] <;> omega
  have s5a : (((((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + (0 : BitVec 64)) * (2 : BitVec 64)) +
      (r.zeroExtend 64))).toInt =
      2 * (3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + ((0 : BitVec 64)).toInt) +
        (r.zeroExtend 64).toInt := by
    rw [BitVec.toInt_add, s4, hc0, bmod64_self] <;> omega
  have s5 : (((((c.signExtend 64) * (3 : BitVec 64) + (p.zeroExtend 64) + (0 : BitVec 64)) * (2 : BitVec 64)) +
      (r.zeroExtend 64) - (0 : BitVec 64))).toInt =
      2 * (3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt + ((0 : BitVec 64)).toInt) +
        (r.zeroExtend 64).toInt := by
    rw [BitVec.toInt_sub, s5a, hc0, bmod64_self] <;> omega
  exact ⟨s1, s2, s3, s4, s5⟩

theorem zeroOffsetCircuit_preserves_all_signed64 : CircuitPreservesAllSigned64 zeroOffsetCircuit := by
  intro x
  have hx_lo : -9223372036854775808 ≤ x.toInt := BitVec.le_toInt x
  have hx_hi : x.toInt < 9223372036854775808 := BitVec.toInt_lt
  let rInt : Int := x.toInt % 2
  let q : Int := x.toInt / 2
  let pInt : Int := q % 3
  let cInt : Int := q / 3
  let c : BitVec 62 := BitVec.ofInt 62 cInt
  let p : BitVec 2 := BitVec.ofInt 2 pInt
  let r : BitVec 1 := BitVec.ofInt 1 rInt
  have hc_bounds : -1537228672809129302 ≤ cInt ∧ cInt ≤ 1537228672809129301 := by
    dsimp [cInt, q]; omega
  have hp_bounds : 0 ≤ pInt ∧ pInt < 3 := by dsimp [pInt]; omega
  have hr_bounds : 0 ≤ rInt ∧ rInt < 2 := by dsimp [rInt]; omega
  have hx_decomp : 2 * (3 * cInt + pInt) + rInt = x.toInt := by
    dsimp [cInt, pInt, q, rInt]; omega
  have hc62 : c.toInt = cInt := by
    apply BitVec.toInt_ofInt_eq_self (by decide)
    · have : -(2 ^ (62 - 1) : Int) = -2305843009213693952 := by decide
      omega
    · have : (2 ^ (62 - 1) : Int) = 2305843009213693952 := by decide
      omega
  have hc64 : (c.signExtend 64).toInt = cInt := by
    rw [BitVec.toInt_signExtend_of_le (by decide), hc62]
  have hp64 : (p.zeroExtend 64).toInt = pInt := toInt_ofNat_2 pInt hp_bounds.1 hp_bounds.2
  have hr64 : (r.zeroExtend 64).toInt = rInt := toInt_ofNat_1 rInt hr_bounds.1 hr_bounds.2
  have hsle1 : BitVec.sle zeroOffsetCircuit.firstBound (c.signExtend 64) = true := by
    rw [BitVec.sle_iff_toInt_le, hc64]
    have : zeroOffsetCircuit.firstBound.toInt = -1537228672809129302 := by decide
    omega
  have hsle2 : BitVec.sle (c.signExtend 64) zeroOffsetCircuit.lastBound = true := by
    rw [BitVec.sle_iff_toInt_le, hc64]
    have : zeroOffsetCircuit.lastBound.toInt = 1537228672809129301 := by decide
    omega
  have hslt1 : BitVec.slt (p.zeroExtend 64) zeroOffsetCircuit.posBound = true := by
    rw [BitVec.slt_iff_toInt_lt, hp64]
    have : zeroOffsetCircuit.posBound.toInt = 3 := by decide
    omega
  have hslt2 : BitVec.slt (r.zeroExtend 64) zeroOffsetCircuit.unitBound = true := by
    rw [BitVec.slt_iff_toInt_lt, hr64]
    have : zeroOffsetCircuit.unitBound.toInt = 2 := by decide
    omega
  have hfits : sumFitsBV 65 0 6 2 1 (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64) = true := by
    apply sumFitsBV_65_true_of_in_i64 <;> omega
  have hcond : CircuitConditionsHold zeroOffsetCircuit c p r = true := by
    unfold CircuitConditionsHold
    rw [hsle1, hsle2, hslt1, hslt2]
    change (true && true && true && true &&
      (false || sumFitsBV 65 0 6 2 1 (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64))) = true
    rw [hfits]
    rfl
  have hexact : CircuitNoUnintendedWrap zeroOffsetCircuit c p r :=
    reconstruct_zero_offset_exact c p r (by omega) (by omega) (by omega) (by omega) (by omega)
  have hrec : CircuitReconstruct64 zeroOffsetCircuit c p r = x := by
    apply BitVec.eq_of_toInt_eq
    have hlast := hexact.2.2.2.2
    have h0to : zeroOffsetCircuit.effectiveOffset.toInt = 0 := by decide
    rw [hlast, h0to, hc64, hp64, hr64]
    omega
  exact ⟨c, p, r, hcond, hrec, hexact⟩

/-- Universal coverage theorem for Request A (`offset = 0`): every 64-bit signed value `x` has a
    representation satisfying all emitted conditions and reconstructing `x` without wrap. -/
theorem offset0_preserves_all_signed64 : PreservesAllSigned64 specOffset0 := by
  unfold PreservesAllSigned64
  rw [offset0_branch_and_origin.2.2]
  exact zeroOffsetCircuit_preserves_all_signed64

/-- Universal coverage theorem for Request B (`offset = i64::MAX`): the scaled-origin safeguard
    falls back to zero offset, and every 64-bit signed value `x` has a valid non-wrapping encoding. -/
theorem offsetMax_preserves_all_signed64 : PreservesAllSigned64 specOffsetMax := by
  unfold PreservesAllSigned64
  rw [offsetMax_branch_and_fallback.2.2.2.2.2.2]
  exact zeroOffsetCircuit_preserves_all_signed64

/-- Uniqueness theorem (kept separate from existence): on the zero-offset / fallback circuit,
    any `(c, p, r)` satisfying the emitted conditions and reconstructing `x` equals `witness62 x`. -/
theorem zeroOffsetCircuit_encoding_unique (x : BitVec 64)
    (c : BitVec 62) (p : BitVec 2) (r : BitVec 1)
    (hcond : CircuitConditionsHold zeroOffsetCircuit c p r = true)
    (hrec : CircuitReconstruct64 zeroOffsetCircuit c p r = x) :
    (c, p, r) = witness62 x := by
  unfold CircuitConditionsHold zeroOffsetCircuit at hcond
  dsimp only at hcond
  simp only [Bool.and_eq_true, Bool.false_or, Bool.not_true] at hcond
  rcases hcond with ⟨⟨⟨⟨hs1, hs2⟩, ht1⟩, ht2⟩, hsf⟩
  have hfirst_val : (BitVec.ofInt 64 (-1537228672809129302)).toInt = -1537228672809129302 := by decide
  have hlast_val : (BitVec.ofInt 64 1537228672809129301).toInt = 1537228672809129301 := by decide
  have hpos_val : ((3 : BitVec 64)).toInt = 3 := by decide
  have hunit_val : ((2 : BitVec 64)).toInt = 2 := by decide
  have hc_lo : -1537228672809129302 ≤ (c.signExtend 64).toInt := by
    have := BitVec.sle_iff_toInt_le.mp hs1; omega
  have hc_hi : (c.signExtend 64).toInt ≤ 1537228672809129301 := by
    have := BitVec.sle_iff_toInt_le.mp hs2; omega
  have hp_hi : (p.zeroExtend 64).toInt < 3 := by
    have := BitVec.slt_iff_toInt_lt.mp ht1; omega
  have hr_hi : (r.zeroExtend 64).toInt < 2 := by
    have := BitVec.slt_iff_toInt_lt.mp ht2; omega
  have hp_lo : 0 ≤ (p.zeroExtend 64).toInt := by rw [toInt_zeroExtend64_2]; omega
  have hr_lo : 0 ≤ (r.zeroExtend 64).toInt := by rw [toInt_zeroExtend64_1]; omega
  have hfit := sumFitsBV_65_bounds_of_true (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64)
    (by omega) (by omega) hp_lo (by omega) hr_lo (by omega) hsf
  have hexact := reconstruct_zero_offset_exact c p r hc_lo hc_hi hp_hi hfit.1 hfit.2
  have hx_eq : 2 * (3 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt) + (r.zeroExtend 64).toInt = x.toInt := by
    have hto := congrArg BitVec.toInt hrec
    have hlast := hexact.2.2.2.2
    have h0to : zeroOffsetCircuit.effectiveOffset.toInt = 0 := by decide
    rw [hlast, h0to] at hto
    omega
  have hc_sext : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hc_eq : c.toInt = (x.toInt / 2) / 3 := by omega
  have hp_eq : (p.zeroExtend 64).toInt = (x.toInt / 2) % 3 := by omega
  have hr_eq : (r.zeroExtend 64).toInt = x.toInt % 2 := by omega
  unfold witness62
  apply Prod.ext
  · apply BitVec.eq_of_toInt_eq
    rw [hc_eq, BitVec.toInt_ofInt_eq_self (by decide)]
    · have : -(2 ^ (62 - 1) : Int) = -2305843009213693952 := by decide
      omega
    · have : (2 ^ (62 - 1) : Int) = 2305843009213693952 := by decide
      omega
  · apply Prod.ext
    · have hpw : ((BitVec.ofInt 2 ((x.toInt / 2) % 3)).zeroExtend 64).toInt = (x.toInt / 2) % 3 :=
        toInt_ofNat_2 _ (by omega) (by omega)
      have hp_nat : p.toNat = (BitVec.ofInt 2 ((x.toInt / 2) % 3)).toNat := by
        rw [toInt_zeroExtend64_2] at hp_eq
        rw [toInt_zeroExtend64_2] at hpw
        omega
      exact BitVec.eq_of_toNat_eq hp_nat
    · have hrw : ((BitVec.ofInt 1 (x.toInt % 2)).zeroExtend 64).toInt = x.toInt % 2 :=
        toInt_ofNat_1 _ (by omega) (by omega)
      have hr_nat : r.toNat = (BitVec.ofInt 1 (x.toInt % 2)).toNat := by
        rw [toInt_zeroExtend64_1] at hr_eq
        rw [toInt_zeroExtend64_1] at hrw
        omega
      exact BitVec.eq_of_toNat_eq hr_nat

/-! ## Explicit verification on `MIN`, `-1`, `0`, `1`, `MAX` and boundary wrap guard -/

def checkPointZero (x : BitVec 64) (cInt pInt rInt : Int) : Bool :=
  let (c, p, r) := witness62 x
  (c.toInt == cInt) &&
  ((p.zeroExtend 64).toInt == pInt) &&
  ((r.zeroExtend 64).toInt == rInt) &&
  CircuitConditionsHold zeroOffsetCircuit c p r &&
  (CircuitReconstruct64 zeroOffsetCircuit c p r == x)

theorem explicit_five_points :
    checkPointZero (BitVec.ofInt 64 I64_MIN) (-1537228672809129302) 2 0 = true ∧
    checkPointZero (BitVec.ofInt 64 (-1)) (-1) 2 1 = true ∧
    checkPointZero (BitVec.ofInt 64 0) 0 0 0 = true ∧
    checkPointZero (BitVec.ofInt 64 1) 0 0 1 = true ∧
    checkPointZero (BitVec.ofInt 64 I64_MAX) 1537228672809129301 0 1 = true ∧
    -- At `c = first`, `p = 0`, `r = 0`, `sle`/`slt` hold, `6c + 2p + r = I64_MIN - 4` wraps to `I64_MAX - 3`,
    -- and `sum_fits` is what rejects it:
    CircuitConditionsHold zeroOffsetCircuit (BitVec.ofInt 62 (-1537228672809129302)) 0 0 = false ∧
    CircuitReconstruct64 zeroOffsetCircuit (BitVec.ofInt 62 (-1537228672809129302)) 0 0 =
      BitVec.ofInt 64 (I64_MAX - 3) := by
  decide

/-! ## Mutation analysis: removing ONLY `!within((origin, origin), all(64))` on `offset = i64::MAX` -/

/-- Universal impossibility theorem: when the scaled-origin safeguard is removed on `offset = i64::MAX`,
    NO assignment `(c : BitVec 63, p : BitVec 2, r : BitVec 1)` whatsoever satisfies the emitted
    conditions (ruling out every alternative encoding, not merely the floor witness). -/
theorem unguardedMaxCircuit_no_encoding_exists
    (c : BitVec 63) (p : BitVec 2) (r : BitVec 1) :
    CircuitConditionsHold unguardedMaxCircuit c p r = false := by
  cases htrue : CircuitConditionsHold unguardedMaxCircuit c p r with
  | false => rfl
  | true =>
    unfold CircuitConditionsHold unguardedMaxCircuit at htrue
    dsimp only at htrue
    simp only [Bool.and_eq_true, Bool.false_or, Bool.not_true] at htrue
    rcases htrue with ⟨⟨⟨⟨_, hs2⟩, ht1⟩, ht2⟩, hsf⟩
    have hlast_val : (BitVec.ofInt 64 (-1537228672809129302)).toInt = -1537228672809129302 := by decide
    have hpos_val : ((3 : BitVec 64)).toInt = 3 := by decide
    have hunit_val : ((2 : BitVec 64)).toInt = 2 := by decide
    have hc_hi : (c.signExtend 64).toInt ≤ -1537228672809129302 := by
      have := BitVec.sle_iff_toInt_le.mp hs2; omega
    have hc_sext : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
    have hc_lo63 : -(2 ^ (63 - 1) : Int) ≤ c.toInt := BitVec.le_toInt c
    have hp_hi : (p.zeroExtend 64).toInt < 3 := by
      have := BitVec.slt_iff_toInt_lt.mp ht1; omega
    have hr_hi : (r.zeroExtend 64).toInt < 2 := by
      have := BitVec.slt_iff_toInt_lt.mp ht2; omega
    have hp_lo : 0 ≤ (p.zeroExtend 64).toInt := by rw [toInt_zeroExtend64_2]; omega
    have hr_lo : 0 ≤ (r.zeroExtend 64).toInt := by rw [toInt_zeroExtend64_1]; omega
    have hfit := sumFitsBV_66_bounds_of_true (c.signExtend 64) (p.zeroExtend 64) (r.zeroExtend 64)
      (by omega) (by omega) hp_lo (by omega) hr_lo (by omega) hsf
    -- Maximum of `-2 + 6*c + 2*p + r` for `c ≤ -1537228672809129302, p ≤ 2, r ≤ 1` is `-9223372036854775809 < -2^63`!
    omega

/-- Corollary: removing the scaled-origin safeguard loses EVERY signed 64-bit input `x`
    (`MIN`, `-1`, `0`, `1`, `MAX`, and all `2^64` values). -/
theorem unguardedMaxCircuit_loses_every_signed64 (x : BitVec 64) :
    ¬ ∃ (c : BitVec 63) (p : BitVec 2) (r : BitVec 1),
      CircuitConditionsHold unguardedMaxCircuit c p r = true ∧
      CircuitReconstruct64 unguardedMaxCircuit c p r = x := by
  rintro ⟨c, p, r, hcond, _⟩
  have hfalse := unguardedMaxCircuit_no_encoding_exists c p r
  rw [hfalse] at hcond
  contradiction

theorem unguarded_offsetMax_not_preserved : ¬ PreservesAllSigned64 specOffsetMaxUnguarded := by
  unfold PreservesAllSigned64
  rw [unguarded_offsetMax_parameters.2]
  intro hall
  rcases hall (0 : BitVec 64) with ⟨c, p, r, hcond, hrec, _⟩
  exact unguardedMaxCircuit_loses_every_signed64 0 ⟨c, p, r, hcond, hrec⟩

/-! ## Separate point-exclusion control: deliberately excluding `-1` -/

def ConditionsExcludingNeg1 (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : Bool :=
  CircuitConditionsHold zeroOffsetCircuit c p r &&
  (CircuitReconstruct64 zeroOffsetCircuit c p r != (-1 : BitVec 64))

theorem excluding_neg1_control_loses_neg1 :
    (∀ (c : BitVec 62) (p : BitVec 2) (r : BitVec 1),
      ¬ (ConditionsExcludingNeg1 c p r = true ∧
         CircuitReconstruct64 zeroOffsetCircuit c p r = (-1 : BitVec 64))) ∧
    (let (c, p, r) := witness62 0
     ConditionsExcludingNeg1 c p r = true ∧
     CircuitReconstruct64 zeroOffsetCircuit c p r = 0) := by
  constructor
  · rintro c p r ⟨hcond, hrec⟩
    unfold ConditionsExcludingNeg1 at hcond
    rw [hrec] at hcond
    simp at hcond
  · decide

/-! ## Total Boolean gate-DAG evaluator for source-bound `Blaster.defs` exports -/

/-- Binary positive index (`1`, `2*p`, `2*p + 1`) for O(log N) kernel trie lookup without
    `Nat.div` / `Nat.mod` well-founded recursion during `decide`. -/
inductive PosIdx where
  | xH
  | xO (p : PosIdx)
  | xI (p : PosIdx)
  deriving Repr, DecidableEq

def PosIdx.succ : PosIdx → PosIdx
  | .xH => .xO .xH
  | .xO p => .xI p
  | .xI p => .xO (PosIdx.succ p)

def PosIdx.toNat : PosIdx → Nat
  | .xH => 1
  | .xO p => 2 * PosIdx.toNat p
  | .xI p => 2 * PosIdx.toNat p + 1

/-- Signed gate literal (`+v` or `-v`, `v ≥ 1`) corresponding to `Blaster`'s `Lit` (`i32`). -/
inductive DagLit where
  | pos (v : PosIdx)
  | neg (v : PosIdx)
  deriving Repr, DecidableEq

def DagLit.toInt : DagLit → Int
  | .pos v => (v.toNat : Int)
  | .neg v => -(v.toNat : Int)

inductive GateOp where
  | unused
  | constTrue
  | input (bitPos : PosIdx)
  | andGate (a b : DagLit)
  | xorGate (a b : DagLit)
  | iteGate (c a b : DagLit)
  deriving Repr, DecidableEq

inductive PosTrie where
  | empty
  | node (here : Bool) (b0 b1 : PosTrie)
  deriving Repr, DecidableEq

def PosTrie.get : PosTrie → PosIdx → Bool
  | .empty, _ => false
  | .node h _ _, .xH => h
  | .node _ l _, .xO p => PosTrie.get l p
  | .node _ _ r, .xI p => PosTrie.get r p

def PosTrie.set : PosTrie → PosIdx → Bool → PosTrie
  | .empty, .xH, b => .node b .empty .empty
  | .empty, .xO p, b => .node false (PosTrie.set .empty p b) .empty
  | .empty, .xI p, b => .node false .empty (PosTrie.set .empty p b)
  | .node _ l r, .xH, b => .node b l r
  | .node h l r, .xO p, b => .node h (PosTrie.set l p b) r
  | .node h l r, .xI p, b => .node h l (PosTrie.set r p b)

def readLit (vals : PosTrie) : DagLit → Bool
  | .pos v => PosTrie.get vals v
  | .neg v => !(PosTrie.get vals v)

def evalDag (defs : List GateOp) (inputs : PosTrie) : PosTrie :=
  let (_, trie) := defs.tail.foldl (init := (PosIdx.xH, PosTrie.empty)) fun (idx, vals) op =>
    let b := match op with
      | .unused => false
      | .constTrue => true
      | .input bp => PosTrie.get inputs bp
      | .andGate x y => readLit vals x && readLit vals y
      | .xorGate x y => xor (readLit vals x) (readLit vals y)
      | .iteGate c x y => if readLit vals c then readLit vals x else readLit vals y
    (PosIdx.succ idx, PosTrie.set vals idx b)
  trie

def packInputBits (c : BitVec 62) (p : BitVec 2) (r : BitVec 1) : PosTrie :=
  let bits : List Bool :=
    (List.range 62).map (fun i => c.getLsbD i) ++ [p.getLsbD 0, p.getLsbD 1, r.getLsbD 0]
  (bits.foldl (init := (PosIdx.xH, PosTrie.empty)) fun (idx, acc) b =>
    (PosIdx.succ idx, PosTrie.set acc idx b)).2

def evalWord64 (vals : PosTrie) (wordLits : List DagLit) : BitVec 64 :=
  let acc := wordLits.foldr (init := (0 : Nat)) fun lit hi =>
    hi * 2 + (if readLit vals lit then 1 else 0)
  BitVec.ofNat 64 acc

def dagAcceptsWitness (defs : List GateOp) (wordLits condLits : List DagLit) (x : BitVec 64) : Bool :=
  let (c, p, r) := witness62 x
  let vals := evalDag defs (packInputBits c p r)
  (defs.head? == some .unused) &&
  (wordLits.length == 64) &&
  condLits.all (readLit vals) &&
  (evalWord64 vals wordLits == x)

#print axioms offset0_branch_and_origin
#print axioms offsetMax_branch_and_fallback
#print axioms unguarded_offsetMax_parameters
#print axioms refusal_cases_characterized
#print axioms offset0_preserves_all_signed64
#print axioms offsetMax_preserves_all_signed64
#print axioms zeroOffsetCircuit_encoding_unique
#print axioms explicit_five_points
#print axioms unguardedMaxCircuit_no_encoding_exists
#print axioms unguardedMaxCircuit_loses_every_signed64
#print axioms unguarded_offsetMax_not_preserved
#print axioms excluding_neg1_control_loses_neg1

end CycleEncoding
