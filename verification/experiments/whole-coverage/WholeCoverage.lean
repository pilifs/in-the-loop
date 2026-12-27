/-!
# Kernel-checked all-input (`2^64`) model of the two-unit `Whole` cycle encoding (Q181)

Models the two-unit `Blaster::cycled` representation selected by `Whole.upToTwelve`
(`lib/tests/fixtures/arithmetic/Whole.java`, `lib/src/bmc/bits/cycles.rs`, `lib/src/bmc/cycles.rs`,
`lib/src/bmc/quotients.rs`, `lib/src/bmc/sums.rs`, and `lib/src/bmc/bits.rs`):

- Requested shape: `width = 64`, `range = [-2^63, 2^63 - 1]`, `size = 35`,
  `units = [Unit(1000, 0, []), Unit(86400, 0, [])]`, `offset = -106751991168`.
- Frame 0 scaled origin `-9,223,372,036,915,200,000 < -2^63` triggers the zero-origin fallback
  (`offset = 0`), emitting `c : BitVec 33` (sign-extended to 64), `p : BitVec 6` (`< 35`),
  `s : BitVec 17` (`< 86400`), `m : BitVec 10` (`< 1000`), and 65-bit `Blaster::sum_fits`.
- Proves universal `2^64` all-input coverage, `2^66` soundness and uniqueness, justification of
  all part bit widths (`33, 6, 17, 10`), `Blaster::fit` sign-extension widths (`39, 55`), and the
  65-bit wide fit check, the exact penultimate modular intermediate on `[I64_MIN, I64_MIN + 807]`,
  the unguarded scaled-origin mutation (losing all negative timestamps while keeping
  `[9223372036794351616, I64_MAX]`), wrong unit order `[86400, 1000]`, and caller bypasses.

Zero `sorry`, `bv_decide`, `native_decide`, or `Lean.ofReduceBool`; checked by the Lean 4.36.0
kernel under `foundational-v1`.
-/

namespace WholeCoverage

def I64_MIN : Int := -9223372036854775808
def I64_MAX : Int :=  9223372036854775807
def POSITIONS : Int := 1048576   -- 1 << 20 (`lib/src/bmc/bits/cycles.rs:17`)
def PLACES : Nat := 12           -- `lib/src/bmc/bits/cycles.rs:20`
def MAX_CYCLED_INPUTS : Nat := 4 -- `lib/src/bmc/cycles.rs:15`
def SUM_TERMS_LIMIT : Nat := 16  -- `lib/src/bmc/sums.rs:13`
def QUOTIENTS_MANY : Int := 4096 -- `lib/src/bmc/quotients.rs:19`

def within64 (lo hi : Int) : Bool :=
  decide (I64_MIN ≤ lo ∧ hi ≤ I64_MAX)

def wrap64 (v : Int) : Int :=
  (BitVec.ofInt 64 v).toInt

/-- Bit length of a natural number (`0` for `0`, `⌊log₂ n⌋ + 1` for `n > 0`),
    matching `128 - (n as u128).leading_zeros()` for `n < 2^128`. -/
def natBitLen (n : Nat) : Nat :=
  if n = 0 then 0 else Nat.log2 n + 1

/-- `places = (128 - last.max(-first - 1).leading_zeros()) + 1` (`lib/src/bmc/bits/cycles.rs:130`). -/
def placesOfBounds (first last : Int) : Nat :=
  let m : Int := max last (-first - 1)
  natBitLen m.toNat + 1

/-- `64 - (unit - 1).leading_zeros()` (`lib/src/bmc/bits/cycles.rs:173`) for `unit ≥ 1`. -/
def partBitsOfSize (unit : Int) : Nat :=
  natBitLen (unit - 1).toNat

/-- Wide bit-vector width in `Blaster::sum_fits` (`lib/src/bmc/bits.rs:1320-1331`) for signed
    `cycleBits`-bit cycle count and three unsigned parts (`posBits`, `u1Bits`, `u0Bits`). -/
def sumFitsWidthTwoUnits (cycleBits posBits u1Bits u0Bits : Nat)
    (c0 kC kP kU1 kU0 : Int) : Nat :=
  let cBound : Int := (2 ^ (cycleBits - 1) : Nat)
  let pBound : Int := (2 ^ posBits : Nat) - 1
  let u1Bound : Int := (2 ^ u1Bits : Nat) - 1
  let u0Bound : Int := (2 ^ u0Bits : Nat) - 1
  let most : Int :=
    c0.natAbs + kC.natAbs * cBound + kP.natAbs * pBound + kU1.natAbs * u1Bound + kU0.natAbs * u0Bound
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

/-- Exact two-unit circuit parameters emitted by `Blaster::cycled` after branch selection.
    Note `Blaster::cycled` iterates `shape.units.iter().rev()`, so `u1` (`units[1]`) is emitted
    before `u0` (`units[0]`). -/
structure TwoUnitCircuit where
  effectiveOffset : BitVec 64
  cycleBits : Nat
  posBits : Nat
  u1Bits : Nat
  u0Bits : Nat
  firstBound : BitVec 64
  lastBound : BitVec 64
  posBound : BitVec 64
  u1Bound : BitVec 64
  u0Bound : BitVec 64
  u1Const : BitVec 64
  u0Const : BitVec 64
  sumConst : Int
  coeffCycle : Int
  coeffPos : Int
  coeffU1 : Int
  coeffU0 : Int
  emitsSumFits : Bool
  sumFitsWidth : Nat
  deriving Repr, DecidableEq

structure TwoUnitSpec where
  branch : BranchOutcome
  endsLow : Int
  endsHigh : Int
  rawFirst : Int
  rawLast : Int
  scaledOrigin : Int
  termsCount : Nat
  cycleProduct : Int
  circuit : TwoUnitCircuit
  deriving Repr, DecidableEq

/-- Build the terminal two-unit circuit parameters once `(u0, u1, sz, off)` is accepted. -/
def buildAcceptedTwoUnit (branch : BranchOutcome)
    (rawEndsLow rawEndsHigh rawFirst rawLast scaledOrigin : Int) (termsCount : Nat)
    (u0 u1 : UnitSpec) (sz off : Int) : TwoUnitSpec :=
  let low0 : Int := (I64_MIN + u0.constant) / u0.size
  let high0 : Int := (I64_MAX + u0.constant) / u0.size
  let low1 : Int := (low0 + u1.constant) / u1.size
  let high1 : Int := (high0 + u1.constant) / u1.size
  let first : Int := (low1 - off) / sz
  let last : Int := (high1 - off) / sz
  let cBits : Nat := placesOfBounds first last
  let pBits : Nat := partBitsOfSize sz
  let b1 : Nat := partBitsOfSize u1.size
  let b0 : Nat := partBitsOfSize u0.size
  let kC : Int := wrap64 (wrap64 (sz * u1.size) * u0.size)
  let kP : Int := wrap64 (u1.size * u0.size)
  let kU1 : Int := wrap64 u0.size
  let kU0 : Int := 1
  let c0 : Int := wrap64 (wrap64 (wrap64 off * u1.size - u1.constant) * u0.size - u0.constant)
  let cLow : Int := -((2 ^ (cBits - 1) : Nat) : Int)
  let cHigh : Int := ((2 ^ (cBits - 1) : Nat) : Int) - 1
  let pHigh : Int := ((2 ^ pBits : Nat) : Int) - 1
  let u1High : Int := ((2 ^ b1 : Nat) : Int) - 1
  let u0High : Int := ((2 ^ b0 : Nat) : Int) - 1
  let spanLow : Int := c0 + kC * cLow
  let spanHigh : Int := c0 + kC * cHigh + kP * pHigh + kU1 * u1High + kU0 * u0High
  let fitsWithoutCheck : Bool := decide (spanLow = wrap64 spanLow ∧ spanHigh = wrap64 spanHigh)
  let wide : Nat := sumFitsWidthTwoUnits cBits pBits b1 b0 c0 kC kP kU1 kU0
  { branch := branch
    endsLow := rawEndsLow
    endsHigh := rawEndsHigh
    rawFirst := rawFirst
    rawLast := rawLast
    scaledOrigin := scaledOrigin
    termsCount := termsCount
    cycleProduct := sz * u0.size * u1.size
    circuit :=
      { effectiveOffset := BitVec.ofInt 64 off
        cycleBits := cBits
        posBits := pBits
        u1Bits := b1
        u0Bits := b0
        firstBound := BitVec.ofInt 64 first
        lastBound := BitVec.ofInt 64 last
        posBound := BitVec.ofInt 64 sz
        u1Bound := BitVec.ofInt 64 u1.size
        u0Bound := BitVec.ofInt 64 u0.size
        u1Const := BitVec.ofInt 64 u1.constant
        u0Const := BitVec.ofInt 64 u0.constant
        sumConst := c0
        coeffCycle := kC
        coeffPos := kP
        coeffU1 := kU1
        coeffU0 := kU0
        emitsSumFits := !fitsWithoutCheck
        sumFitsWidth := wide } }

/-- Exact decision of `Blaster::cycled` on width 64, range `all(64)`, and a two-unit `Shape`
    with no auxiliary words (`lib/src/bmc/bits/cycles.rs:109-169`). -/
def deriveTwoUnitSpec (u0 u1 : UnitSpec) (sz off : Int) : TwoUnitSpec :=
  let low0 : Int := (I64_MIN + u0.constant) / u0.size
  let high0 : Int := (I64_MAX + u0.constant) / u0.size
  let low1 : Int := (low0 + u1.constant) / u1.size
  let high1 : Int := (high0 + u1.constant) / u1.size
  let first : Int := (low1 - off) / sz
  let last : Int := (high1 - off) / sz
  let origin : Int := (off * u1.size - u1.constant) * u0.size - u0.constant
  let terms : Nat := 2 + (1 + u0.wordsCount) + (1 + u1.wordsCount)
  let badBounds : Bool := !within64 first last
  let badOrigin : Bool := !within64 origin origin
  let badTerms : Bool := decide (terms > SUM_TERMS_LIMIT)
  if badBounds || badOrigin || badTerms then
    let z0 : UnitSpec := { size := u0.size, constant := 0, wordsCount := 0 }
    let z1 : UnitSpec := { size := u1.size, constant := 0, wordsCount := 0 }
    buildAcceptedTwoUnit (.fallbackZeroOrigin badBounds badOrigin badTerms)
      low1 high1 first last origin terms z0 z1 sz 0
  else
    buildAcceptedTwoUnit .ordinary low1 high1 first last origin terms u0 u1 sz off

/-- Mutated decision rule removing ONLY `!within((origin, origin), all(64))`. -/
def deriveTwoUnitSpecNoOriginGuard (u0 u1 : UnitSpec) (sz off : Int) : TwoUnitSpec :=
  let low0 : Int := (I64_MIN + u0.constant) / u0.size
  let high0 : Int := (I64_MAX + u0.constant) / u0.size
  let low1 : Int := (low0 + u1.constant) / u1.size
  let high1 : Int := (high0 + u1.constant) / u1.size
  let first : Int := (low1 - off) / sz
  let last : Int := (high1 - off) / sz
  let origin : Int := (off * u1.size - u1.constant) * u0.size - u0.constant
  let terms : Nat := 2 + (1 + u0.wordsCount) + (1 + u1.wordsCount)
  let badBounds : Bool := !within64 first last
  let badTerms : Bool := decide (terms > SUM_TERMS_LIMIT)
  if badBounds || badTerms then
    let z0 : UnitSpec := { size := u0.size, constant := 0, wordsCount := 0 }
    let z1 : UnitSpec := { size := u1.size, constant := 0, wordsCount := 0 }
    buildAcceptedTwoUnit (.fallbackZeroOrigin badBounds false badTerms)
      low1 high1 first last origin terms z0 z1 sz 0
  else
    buildAcceptedTwoUnit .ordinary low1 high1 first last origin terms u0 u1 sz off

def unitMs : UnitSpec := { size := 1000, constant := 0, wordsCount := 0 }
def unitSec : UnitSpec := { size := 86400, constant := 0, wordsCount := 0 }
def WHOLE_REQUESTED_OFFSET : Int := -106751991168
def WHOLE_CYCLE_SIZE : Int := 35
def WHOLE_CYCLE_PRODUCT : Int := 3024000000

def specWholeRequested : TwoUnitSpec :=
  deriveTwoUnitSpec unitMs unitSec WHOLE_CYCLE_SIZE WHOLE_REQUESTED_OFFSET

def specWholeOffset0 : TwoUnitSpec :=
  deriveTwoUnitSpec unitMs unitSec WHOLE_CYCLE_SIZE 0

def specWholeUnguarded : TwoUnitSpec :=
  deriveTwoUnitSpecNoOriginGuard unitMs unitSec WHOLE_CYCLE_SIZE WHOLE_REQUESTED_OFFSET

def specWrongUnitOrder : TwoUnitSpec :=
  deriveTwoUnitSpec unitSec unitMs WHOLE_CYCLE_SIZE WHOLE_REQUESTED_OFFSET

def wholeZeroCircuit : TwoUnitCircuit :=
  { effectiveOffset := (0 : BitVec 64)
    cycleBits := 33
    posBits := 6
    u1Bits := 17
    u0Bits := 10
    firstBound := BitVec.ofInt 64 (-3050056891)
    lastBound := BitVec.ofInt 64 3050056890
    posBound := BitVec.ofInt 64 35
    u1Bound := BitVec.ofInt 64 86400
    u0Bound := BitVec.ofInt 64 1000
    u1Const := (0 : BitVec 64)
    u0Const := (0 : BitVec 64)
    sumConst := 0
    coeffCycle := 3024000000
    coeffPos := 86400000
    coeffU1 := 1000
    coeffU0 := 1
    emitsSumFits := true
    sumFitsWidth := 65 }

def unguardedWholeCircuit : TwoUnitCircuit :=
  { effectiveOffset := BitVec.ofInt 64 (-106751991168)
    cycleBits := 34
    posBits := 6
    u1Bits := 17
    u0Bits := 10
    firstBound := (0 : BitVec 64)
    lastBound := BitVec.ofInt 64 6100113781
    posBound := BitVec.ofInt 64 35
    u1Bound := BitVec.ofInt 64 86400
    u0Bound := BitVec.ofInt 64 1000
    u1Const := (0 : BitVec 64)
    u0Const := (0 : BitVec 64)
    sumConst := 9223372036794351616
    coeffCycle := 3024000000
    coeffPos := 86400000
    coeffU1 := 1000
    coeffU0 := 1
    emitsSumFits := true
    sumFitsWidth := 66 }

/-- Exact `Blaster::has_room_for` predicate (`lib/src/bmc/bits/cycles.rs:185-187`). -/
def hasRoomFor (size : Int) (positionsLen : Nat) (wordsMode transcriptActive : Bool) : Bool :=
  decide (3 ≤ size ∧ size ≤ POSITIONS) &&
  decide (positionsLen < PLACES) &&
  !wordsMode &&
  !transcriptActive

/-- Exact `Engine::in_cycles` acceptance predicate (`lib/src/bmc/cycles.rs:122-134`). -/
def inCyclesAccepts (size cycleProduct negZeroMinusBefore : Int)
    (positionsLen activeCyclesLen : Nat)
    (wordsMode transcriptActive slotAlreadyCycled : Bool) : Bool :=
  within64 negZeroMinusBefore negZeroMinusBefore &&
  hasRoomFor size positionsLen wordsMode transcriptActive &&
  decide (cycleProduct < I64_MAX) &&
  decide (activeCyclesLen < MAX_CYCLED_INPUTS) &&
  !slotAlreadyCycled

/-- `quotients.rs:569`: `(high - low) / u0 / u1 ≥ MANY` check before `as_cycles` is requested. -/
def quotientsWorthCycling (inputLow inputHigh u0Size u1Size : Int) : Bool :=
  let span0 : Int := Int.tdiv (inputHigh - inputLow) u0Size
  let span1 : Int := Int.tdiv span0 u1Size
  decide (QUOTIENTS_MANY ≤ span1)

/-- Exact wide bit-vector circuit of `Blaster::sum_fits` (`lib/src/bmc/bits.rs:1332-1342`) for
    four terms `(c, p, u1, u0)`. -/
def sumFitsTwoUnitsBV (wide : Nat) (c0 kC kP kU1 kU0 : Int)
    (c64 p64 u1_64 u0_64 : BitVec 64) : Bool :=
  let all : BitVec wide :=
    BitVec.ofInt wide c0 +
    (c64.signExtend wide) * BitVec.ofInt wide kC +
    (p64.signExtend wide) * BitVec.ofInt wide kP +
    (u1_64.signExtend wide) * BitVec.ofInt wide kU1 +
    (u0_64.signExtend wide) * BitVec.ofInt wide kU0
  let back : BitVec wide := (all.setWidth 64).signExtend wide
  all == back

/-- All six conditions emitted by `Blaster::cycled` for two-unit `circ`. -/
def TwoUnitConditionsHold {nc np n1 n0 : Nat} (circ : TwoUnitCircuit)
    (c : BitVec nc) (p : BitVec np) (u1 : BitVec n1) (u0 : BitVec n0) : Bool :=
  BitVec.sle circ.firstBound (c.signExtend 64) &&
  BitVec.sle (c.signExtend 64) circ.lastBound &&
  BitVec.slt (p.zeroExtend 64) circ.posBound &&
  BitVec.slt (u1.zeroExtend 64) circ.u1Bound &&
  BitVec.slt (u0.zeroExtend 64) circ.u0Bound &&
  (!circ.emitsSumFits ||
    sumFitsTwoUnitsBV circ.sumFitsWidth circ.sumConst
      circ.coeffCycle circ.coeffPos circ.coeffU1 circ.coeffU0
      (c.signExtend 64) (p.zeroExtend 64) (u1.zeroExtend 64) (u0.zeroExtend 64))

/-- Exact 64-bit two's-complement reconstruction built by `Blaster::cycled`
    (`lib/src/bmc/bits/cycles.rs:135-155`), iterating `None`, `Some(units[1])`, `Some(units[0])`. -/
def TwoUnitReconstruct64 {nc np n1 n0 : Nat} (circ : TwoUnitCircuit)
    (c : BitVec nc) (p : BitVec np) (u1 : BitVec n1) (u0 : BitVec n0) : BitVec 64 :=
  let w1 : BitVec 64 := (c.signExtend 64) * circ.posBound + (p.zeroExtend 64) + circ.effectiveOffset
  let w2 : BitVec 64 := w1 * circ.u1Bound + (u1.zeroExtend 64) - circ.u1Const
  w2 * circ.u0Bound + (u0.zeroExtend 64) - circ.u0Const

abbrev WholeConditionsHold (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) : Bool :=
  TwoUnitConditionsHold wholeZeroCircuit c p s m

abbrev WholeReconstruct64 (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) : BitVec 64 :=
  TwoUnitReconstruct64 wholeZeroCircuit c p s m

/-- Euclidean decomposition witness `x = 1000 * (86400 * (35 * c + p) + s) + m` for any signed
    64-bit timestamp `x : BitVec 64` (Lean `Int` `/` and `%` are Euclidean for positive divisors). -/
def witnessWhole (x : BitVec 64) : BitVec 33 × BitVec 6 × BitVec 17 × BitVec 10 :=
  let mInt : Int := x.toInt % 1000
  let qSec : Int := x.toInt / 1000
  let sInt : Int := qSec % 86400
  let qDay : Int := qSec / 86400
  let pInt : Int := qDay % 35
  let cInt : Int := qDay / 35
  (BitVec.ofInt 33 cInt,
   BitVec.ofNat 6 pInt.toNat,
   BitVec.ofNat 17 sInt.toNat,
   BitVec.ofNat 10 mInt.toNat)

/-! ## Section 1: Concrete branch, fallback, width, wrong-order, and caller theorems -/

theorem whole_requested_fallback_and_circuit :
    specWholeRequested.endsLow = -106751991168 ∧
    specWholeRequested.endsHigh = 106751991167 ∧
    specWholeRequested.rawFirst = 0 ∧
    specWholeRequested.rawLast = 6100113781 ∧
    within64 specWholeRequested.rawFirst specWholeRequested.rawLast = true ∧
    specWholeRequested.scaledOrigin = -9223372036915200000 ∧
    within64 specWholeRequested.scaledOrigin specWholeRequested.scaledOrigin = false ∧
    specWholeRequested.termsCount = 4 ∧
    specWholeRequested.cycleProduct = WHOLE_CYCLE_PRODUCT ∧
    specWholeRequested.branch = .fallbackZeroOrigin false true false ∧
    specWholeRequested.circuit = wholeZeroCircuit := by
  decide

theorem whole_offset0_direct_matches_fallback :
    specWholeOffset0.branch = .ordinary ∧
    specWholeOffset0.scaledOrigin = 0 ∧
    specWholeOffset0.circuit = wholeZeroCircuit := by
  decide

theorem wrong_unit_order_has_same_product_but_different_circuit :
    specWrongUnitOrder.cycleProduct = specWholeRequested.cycleProduct ∧
    specWrongUnitOrder.cycleProduct = 3024000000 ∧
    specWrongUnitOrder.circuit.firstBound = wholeZeroCircuit.firstBound ∧
    specWrongUnitOrder.circuit.lastBound = wholeZeroCircuit.lastBound ∧
    specWrongUnitOrder.circuit.u1Bits = 10 ∧
    specWrongUnitOrder.circuit.u0Bits = 17 ∧
    specWrongUnitOrder.circuit.coeffU1 = 86400 ∧
    wholeZeroCircuit.coeffU1 = 1000 ∧
    specWrongUnitOrder.circuit ≠ wholeZeroCircuit := by
  decide

theorem whole_caller_eligibility_and_bypasses :
    inCyclesAccepts 35 3024000000 (-106751991168) 0 0 false false false = true ∧
    inCyclesAccepts 35 3024000000 (-106751991168) 0 0 false true false = false ∧
    inCyclesAccepts 35 3024000000 (-106751991168) 0 0 true false false = false ∧
    quotientsWorthCycling I64_MIN I64_MAX 1000 86400 = true ∧
    quotientsWorthCycling (-1) (-1) 1000 86400 = false := by
  decide

/-! ## Section 2: `BitVec` / `Int` arithmetic helpers and 65-bit `sum_fits` exactness -/

private theorem setWidth_signExtend_self {w v : Nat} (h : w ≤ v) (x : BitVec w) :
    (x.signExtend v).setWidth w = x := by
  ext i hi
  have h1 : ((x.signExtend v).setWidth w)[i] = (x.signExtend v).getLsbD i := by
    rw [BitVec.getElem_setWidth, BitVec.getLsbD_eq_getElem (by omega)]
  have h2 : x[i] = x.getLsbD i := (BitVec.getLsbD_eq_getElem hi).symm
  rw [h1, h2, BitVec.getLsbD_signExtend]
  have hv : decide (i < v) = true := decide_eq_true (by omega)
  simp only [hv, hi, ↓reduceIte, Bool.true_and]

private theorem toInt_zeroExtend64_of_lt {w : Nat} (hw : w ≤ 62) (u : BitVec w) :
    (u.zeroExtend 64).toInt = (u.toNat : Int) := by
  have hpow : 2 ^ w ≤ 2 ^ 62 := Nat.pow_le_pow_right (by decide) hw
  have hlt62 : u.toNat < 2 ^ 62 := Nat.lt_of_lt_of_le u.isLt hpow
  have htoNat : (u.zeroExtend 64).toNat = u.toNat := by
    simp only [BitVec.zeroExtend, BitVec.toNat_setWidth]
    exact Nat.mod_eq_of_lt (by omega)
  rw [BitVec.toInt_eq_msb_cond]
  have hmsb : (u.zeroExtend 64).msb = false := by
    rw [BitVec.msb_eq_decide]
    apply decide_eq_false
    rw [htoNat]
    omega
  simp [hmsb, htoNat]

private theorem bmod64_self (n : Int) (hlo : -9223372036854775808 ≤ n) (hhi : n < 9223372036854775808) :
    n.bmod (2 ^ 64) = n := by
  apply Int.bmod_eq_of_le <;> omega

private theorem bmod65_self (n : Int) (hlo : -18446744073709551616 ≤ n) (hhi : n < 18446744073709551616) :
    n.bmod (2 ^ 65) = n := by
  apply Int.bmod_eq_of_le <;> omega

private theorem bmod66_self (n : Int)
    (hlo : -36893488147419103232 ≤ n) (hhi : n < 36893488147419103232) :
    n.bmod (2 ^ 66) = n := by
  apply Int.bmod_eq_of_le <;> omega

private theorem wide65_whole_toInt (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) :
    let c64 := c.signExtend 64
    let p64 := p.zeroExtend 64
    let s64 := s.zeroExtend 64
    let m64 := m.zeroExtend 64
    (BitVec.ofInt 65 0 +
      (c64.signExtend 65) * BitVec.ofInt 65 3024000000 +
      (p64.signExtend 65) * BitVec.ofInt 65 86400000 +
      (s64.signExtend 65) * BitVec.ofInt 65 1000 +
      (m64.signExtend 65) * BitVec.ofInt 65 1).toInt =
    3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int) := by
  dsimp only
  have hc_lo : -(2 ^ (33 - 1) : Int) ≤ c.toInt := BitVec.le_toInt c
  have hc_hi : c.toInt < (2 ^ (33 - 1) : Int) := BitVec.toInt_lt
  have hp_hi : p.toNat < 64 := p.isLt
  have hs_hi : s.toNat < 131072 := s.isLt
  have hm_hi : m.toNat < 1024 := m.isLt
  have hc64 : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hp64 : (p.zeroExtend 64).toInt = (p.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) p
  have hs64 : (s.zeroExtend 64).toInt = (s.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) s
  have hm64 : (m.zeroExtend 64).toInt = (m.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) m
  have hc65 : ((c.signExtend 64).signExtend 65).toInt = c.toInt := by
    rw [BitVec.toInt_signExtend_of_le (by decide), hc64]
  have hp65 : ((p.zeroExtend 64).signExtend 65).toInt = (p.toNat : Int) := by
    rw [BitVec.toInt_signExtend_of_le (by decide), hp64]
  have hs65 : ((s.zeroExtend 64).signExtend 65).toInt = (s.toNat : Int) := by
    rw [BitVec.toInt_signExtend_of_le (by decide), hs64]
  have hm65 : ((m.zeroExtend 64).signExtend 65).toInt = (m.toNat : Int) := by
    rw [BitVec.toInt_signExtend_of_le (by decide), hm64]
  have k0 : (BitVec.ofInt 65 0).toInt = 0 := by decide
  have kC : (BitVec.ofInt 65 3024000000).toInt = 3024000000 := by decide
  have kP : (BitVec.ofInt 65 86400000).toInt = 86400000 := by decide
  have kS : (BitVec.ofInt 65 1000).toInt = 1000 := by decide
  have kM : (BitVec.ofInt 65 1).toInt = 1 := by decide
  have m1 : (((c.signExtend 64).signExtend 65) * BitVec.ofInt 65 3024000000).toInt =
      3024000000 * c.toInt := by
    rw [BitVec.toInt_mul, hc65, kC, bmod65_self] <;> omega
  have m2 : (((p.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 86400000).toInt =
      86400000 * (p.toNat : Int) := by
    rw [BitVec.toInt_mul, hp65, kP, bmod65_self] <;> omega
  have m3 : (((s.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 1000).toInt =
      1000 * (s.toNat : Int) := by
    rw [BitVec.toInt_mul, hs65, kS, bmod65_self] <;> omega
  have m4 : (((m.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 1).toInt =
      (m.toNat : Int) := by
    rw [BitVec.toInt_mul, hm65, kM, bmod65_self] <;> omega
  have a1 : (BitVec.ofInt 65 0 + ((c.signExtend 64).signExtend 65) * BitVec.ofInt 65 3024000000).toInt =
      3024000000 * c.toInt := by
    rw [BitVec.toInt_add, k0, m1, bmod65_self] <;> omega
  have a2 : (BitVec.ofInt 65 0 +
      ((c.signExtend 64).signExtend 65) * BitVec.ofInt 65 3024000000 +
      ((p.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 86400000).toInt =
      3024000000 * c.toInt + 86400000 * (p.toNat : Int) := by
    rw [BitVec.toInt_add, a1, m2, bmod65_self] <;> omega
  have a3 : (BitVec.ofInt 65 0 +
      ((c.signExtend 64).signExtend 65) * BitVec.ofInt 65 3024000000 +
      ((p.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 86400000 +
      ((s.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 1000).toInt =
      3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) := by
    rw [BitVec.toInt_add, a2, m3, bmod65_self] <;> omega
  rw [BitVec.toInt_add, a3, m4, bmod65_self] <;> omega

/-- Universal 65-bit `sum_fits` justification over ALL `2^66` unrestricted part assignments:
    `3024000000 * c + 86400000 * p + 1000 * s + m` always fits strictly inside signed 65 bits
    `[-2^64, 2^64 - 1]`, and `sumFitsTwoUnitsBV 65` holds iff the true integer sum fits in `i64`. -/
theorem sumFits65_exact_no_wrap_over_all_parts
    (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) :
    let S : Int :=
      3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int)
    (-18446744073709551616 ≤ S ∧ S ≤ 18446744073709551615) ∧
    (sumFitsTwoUnitsBV 65 0 3024000000 86400000 1000 1
      (c.signExtend 64) (p.zeroExtend 64) (s.zeroExtend 64) (m.zeroExtend 64) = true ↔
      (I64_MIN ≤ S ∧ S ≤ I64_MAX)) := by
  dsimp only
  have hc_lo : -(2 ^ (33 - 1) : Int) ≤ c.toInt := BitVec.le_toInt c
  have hc_hi : c.toInt < (2 ^ (33 - 1) : Int) := BitVec.toInt_lt
  have hp_hi : p.toNat < 64 := p.isLt
  have hs_hi : s.toNat < 131072 := s.isLt
  have hm_hi : m.toNat < 1024 := m.isLt
  let S : Int :=
    3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int)
  have hS_65 : -18446744073709551616 ≤ S ∧ S ≤ 18446744073709551615 := by
    dsimp [S]; omega
  refine ⟨hS_65, ?_⟩
  unfold sumFitsTwoUnitsBV
  dsimp only
  let all : BitVec 65 :=
    BitVec.ofInt 65 0 +
    ((c.signExtend 64).signExtend 65) * BitVec.ofInt 65 3024000000 +
    ((p.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 86400000 +
    ((s.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 1000 +
    ((m.zeroExtend 64).signExtend 65) * BitVec.ofInt 65 1
  have hall : all.toInt = S := wide65_whole_toInt c p s m
  change (all == (all.setWidth 64).signExtend 65) = true ↔ (I64_MIN ≤ S ∧ S ≤ I64_MAX)
  constructor
  · intro hbeq
    have heq : all = (all.setWidth 64).signExtend 65 := beq_iff_eq.mp hbeq
    have hto : all.toInt = (all.setWidth 64).toInt := by
      have := congrArg BitVec.toInt heq
      simpa [BitVec.toInt_signExtend_of_le (by decide : 64 ≤ 65)] using this
    have hlo64 : -(2 ^ (64 - 1) : Int) ≤ (all.setWidth 64).toInt := BitVec.le_toInt (all.setWidth 64)
    have hhi64 : (all.setWidth 64).toInt < (2 ^ (64 - 1) : Int) := BitVec.toInt_lt
    unfold I64_MIN I64_MAX
    omega
  · rintro ⟨hlo, hhi⟩
    unfold I64_MIN at hlo
    unfold I64_MAX at hhi
    let w64 : BitVec 64 := BitVec.ofInt 64 all.toInt
    have hw64 : w64.toInt = all.toInt := by
      apply BitVec.toInt_ofInt_eq_self (by decide) <;> omega
    have hall_eq : all = w64.signExtend 65 := by
      apply BitVec.eq_of_toInt_eq
      rw [BitVec.toInt_signExtend_of_le (by decide), hw64]
    have hback : (all.setWidth 64).signExtend 65 = all := by
      rw [hall_eq, setWidth_signExtend_self (by decide)]
    exact beq_iff_eq.mpr hback.symm

/-- Justification of `Blaster::fit` intermediate sign-extension compressions in the gate DAG:
    for ALL `(c : BitVec 33, p : BitVec 6, s : BitVec 17)`, `w1 = 35*c + p` never overflows signed
    39 bits (nor signed 64 bits), and `w2 = 86400*w1 + s` never overflows signed 55 bits (nor 64). -/
theorem fit_truncation_w1_39_and_w2_55_exact
    (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) :
    let w1 : BitVec 64 := (c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64)
    let w2 : BitVec 64 := w1 * (86400 : BitVec 64) + (s.zeroExtend 64)
    w1.toInt = 35 * c.toInt + (p.toNat : Int) ∧
    (w1.setWidth 39).signExtend 64 = w1 ∧
    w2.toInt = 86400 * (35 * c.toInt + (p.toNat : Int)) + (s.toNat : Int) ∧
    (w2.setWidth 55).signExtend 64 = w2 := by
  dsimp only
  have hc_lo : -(2 ^ (33 - 1) : Int) ≤ c.toInt := BitVec.le_toInt c
  have hc_hi : c.toInt < (2 ^ (33 - 1) : Int) := BitVec.toInt_lt
  have hp_hi : p.toNat < 64 := p.isLt
  have hs_hi : s.toNat < 131072 := s.isLt
  have hc64 : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hp64 : (p.zeroExtend 64).toInt = (p.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) p
  have hs64 : (s.zeroExtend 64).toInt = (s.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) s
  have k35 : ((35 : BitVec 64)).toInt = 35 := by decide
  have k86400 : ((86400 : BitVec 64)).toInt = 86400 := by decide
  let w1 : BitVec 64 := (c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64)
  have hw1_mul : ((c.signExtend 64) * (35 : BitVec 64)).toInt = 35 * c.toInt := by
    rw [BitVec.toInt_mul, hc64, k35, bmod64_self] <;> omega
  have hw1_int : w1.toInt = 35 * c.toInt + (p.toNat : Int) := by
    change ((c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64)).toInt = _
    rw [BitVec.toInt_add, hw1_mul, hp64, bmod64_self] <;> omega
  let n39 : BitVec 39 := BitVec.ofInt 39 w1.toInt
  have hn39 : n39.toInt = w1.toInt := by
    apply BitVec.toInt_ofInt_eq_self (by decide)
    · have : -(2 ^ (39 - 1) : Int) = -274877906944 := by decide
      omega
    · have : (2 ^ (39 - 1) : Int) = 274877906944 := by decide
      omega
  have hw1_eq : w1 = n39.signExtend 64 := by
    apply BitVec.eq_of_toInt_eq
    rw [BitVec.toInt_signExtend_of_le (by decide), hn39]
  have hw1_fit : (w1.setWidth 39).signExtend 64 = w1 := by
    have hset : w1.setWidth 39 = n39 := by
      rw [hw1_eq]; exact setWidth_signExtend_self (by decide) n39
    rw [hset, hw1_eq]
  let w2 : BitVec 64 := w1 * (86400 : BitVec 64) + (s.zeroExtend 64)
  have hw2_mul : (w1 * (86400 : BitVec 64)).toInt = 86400 * (35 * c.toInt + (p.toNat : Int)) := by
    rw [BitVec.toInt_mul, hw1_int, k86400, bmod64_self] <;> omega
  have hw2_int : w2.toInt = 86400 * (35 * c.toInt + (p.toNat : Int)) + (s.toNat : Int) := by
    change (w1 * (86400 : BitVec 64) + (s.zeroExtend 64)).toInt = _
    rw [BitVec.toInt_add, hw2_mul, hs64, bmod64_self] <;> omega
  let n55 : BitVec 55 := BitVec.ofInt 55 w2.toInt
  have hn55 : n55.toInt = w2.toInt := by
    apply BitVec.toInt_ofInt_eq_self (by decide)
    · have : -(2 ^ (55 - 1) : Int) = -18014398509481984 := by decide
      omega
    · have : (2 ^ (55 - 1) : Int) = 18014398509481984 := by decide
      omega
  have hw2_eq : w2 = n55.signExtend 64 := by
    apply BitVec.eq_of_toInt_eq
    rw [BitVec.toInt_signExtend_of_le (by decide), hn55]
  have hw2_fit : (w2.setWidth 55).signExtend 64 = w2 := by
    have hset : w2.setWidth 55 = n55 := by
      rw [hw2_eq]; exact setWidth_signExtend_self (by decide) n55
    rw [hset, hw2_eq]
  exact ⟨hw1_int, hw1_fit, hw2_int, hw2_fit⟩

/-- Ring homomorphism linking `WholeReconstruct64 c p s m` to `BitVec.ofInt 64` of the exact
    integer linear form `1000 * (86400 * (35 * c + p) + s) + m` for EVERY `(c, p, s, m)` (including
    `[I64_MIN, I64_MIN + 807]` where `w2 * 1000` transiently wraps before `+ m`). -/
private theorem wholeReconstruct64_eq_ofInt
    (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) :
    WholeReconstruct64 c p s m =
      BitVec.ofInt 64 (1000 * (86400 * (35 * c.toInt + (p.toNat : Int)) + (s.toNat : Int)) + (m.toNat : Int)) := by
  unfold WholeReconstruct64 TwoUnitReconstruct64 wholeZeroCircuit
  dsimp only
  have hfit := fit_truncation_w1_39_and_w2_55_exact c p s
  let w1 : BitVec 64 := (c.signExtend 64) * BitVec.ofInt 64 35 + (p.zeroExtend 64) + (0 : BitVec 64)
  have hw1_simp : w1 = (c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64) := by
    change ((c.signExtend 64) * BitVec.ofInt 64 35 + (p.zeroExtend 64)) + 0#64 = _
    have h35 : BitVec.ofInt 64 35 = (35 : BitVec 64) := by decide
    rw [h35, BitVec.add_zero]
  let w2 : BitVec 64 := w1 * BitVec.ofInt 64 86400 + (s.zeroExtend 64) - (0 : BitVec 64)
  have hw2_simp : w2 = ((c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64)) * (86400 : BitVec 64) + (s.zeroExtend 64) := by
    change (w1 * BitVec.ofInt 64 86400 + (s.zeroExtend 64)) - 0#64 = _
    have h86400 : BitVec.ofInt 64 86400 = (86400 : BitVec 64) := by decide
    rw [hw1_simp, h86400, BitVec.sub_zero]
  have hw2_int : w2.toInt = 86400 * (35 * c.toInt + (p.toNat : Int)) + (s.toNat : Int) := by
    rw [hw2_simp]; exact hfit.2.2.1
  have hm64 : (m.zeroExtend 64).toInt = (m.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) m
  have h1000 : (BitVec.ofInt 64 1000).toInt = 1000 := by decide
  have h0_sub : w2 * BitVec.ofInt 64 1000 + (m.zeroExtend 64) - (0 : BitVec 64) =
      w2 * BitVec.ofInt 64 1000 + (m.zeroExtend 64) := by
    have h0 : (0 : BitVec 64) = 0#64 := rfl
    rw [h0, BitVec.sub_zero]
  change w2 * BitVec.ofInt 64 1000 + (m.zeroExtend 64) - (0 : BitVec 64) = _
  rw [h0_sub]
  have hw2_of : w2 = BitVec.ofInt 64 w2.toInt := (BitVec.ofInt_toInt).symm
  have hm_of : m.zeroExtend 64 = BitVec.ofInt 64 (m.toNat : Int) := by
    rw [← hm64]; exact (BitVec.ofInt_toInt).symm
  rw [hw2_of, hm_of, ← BitVec.ofInt_mul, ← BitVec.ofInt_add, hw2_int]
  congr 1
  omega

/-! ## Section 3: Universal `2^64` All-Input Coverage, Intermediate Wrap, and `2^66` Uniqueness -/

private theorem witnessWhole_parts_eq (x : BitVec 64) :
    let (c, p, s, m) := witnessWhole x
    c.toInt = ((x.toInt / 1000) / 86400) / 35 ∧
    (p.toNat : Int) = ((x.toInt / 1000) / 86400) % 35 ∧
    (s.toNat : Int) = (x.toInt / 1000) % 86400 ∧
    (m.toNat : Int) = x.toInt % 1000 := by
  have hx_lo : -9223372036854775808 ≤ x.toInt := BitVec.le_toInt x
  have hx_hi : x.toInt < 9223372036854775808 := BitVec.toInt_lt
  unfold witnessWhole
  dsimp only
  let mInt : Int := x.toInt % 1000
  let qSec : Int := x.toInt / 1000
  let sInt : Int := qSec % 86400
  let qDay : Int := qSec / 86400
  let pInt : Int := qDay % 35
  let cInt : Int := qDay / 35
  have hc_b : -3050056891 ≤ cInt ∧ cInt ≤ 3050056890 := by dsimp [cInt, qDay, qSec]; omega
  have hp_b : 0 ≤ pInt ∧ pInt < 35 := by dsimp [pInt]; omega
  have hs_b : 0 ≤ sInt ∧ sInt < 86400 := by dsimp [sInt]; omega
  have hm_b : 0 ≤ mInt ∧ mInt < 1000 := by dsimp [mInt]; omega
  have hc_to : (BitVec.ofInt 33 cInt).toInt = cInt := by
    apply BitVec.toInt_ofInt_eq_self (by decide)
    · have : -(2 ^ (33 - 1) : Int) = -4294967296 := by decide
      omega
    · have : (2 ^ (33 - 1) : Int) = 4294967296 := by decide
      omega
  have hp_to : ((BitVec.ofNat 6 pInt.toNat).toNat : Int) = pInt := by
    rw [BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega)]
    omega
  have hs_to : ((BitVec.ofNat 17 sInt.toNat).toNat : Int) = sInt := by
    rw [BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega)]
    omega
  have hm_to : ((BitVec.ofNat 10 mInt.toNat).toNat : Int) = mInt := by
    rw [BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega)]
    omega
  exact ⟨hc_to, hp_to, hs_to, hm_to⟩

/-- Main Universal `2^64` All-Input Coverage Theorem:
    For EVERY signed 64-bit millisecond timestamp `x : BitVec 64`, `witnessWhole x = (c, p, s, m)`
    satisfies all six emitted conditions of `Whole`'s `Blaster::cycled` encoding and reconstructs
    `x` with its exact integer value `1000 * (86400 * (35 * c + p) + s) + m = x.toInt`. -/
theorem whole_preserves_all_signed64 (x : BitVec 64) :
    let (c, p, s, m) := witnessWhole x
    WholeConditionsHold c p s m = true ∧
    WholeReconstruct64 c p s m = x ∧
    (WholeReconstruct64 c p s m).toInt =
      1000 * (86400 * (35 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt) +
        (s.zeroExtend 64).toInt) + (m.zeroExtend 64).toInt := by
  have hx_lo : -9223372036854775808 ≤ x.toInt := BitVec.le_toInt x
  have hx_hi : x.toInt < 9223372036854775808 := BitVec.toInt_lt
  have hparts := witnessWhole_parts_eq x
  rcases hw : witnessWhole x with ⟨c, p, s, m⟩
  rw [hw] at hparts
  dsimp only at hparts ⊢
  rcases hparts with ⟨hc_eq, hp_eq, hs_eq, hm_eq⟩
  have hc64 : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hp64 : (p.zeroExtend 64).toInt = (p.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) p
  have hs64 : (s.zeroExtend 64).toInt = (s.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) s
  have hm64 : (m.zeroExtend 64).toInt = (m.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) m
  have hc_b : -3050056891 ≤ c.toInt ∧ c.toInt ≤ 3050056890 := by omega
  have hp_b : 0 ≤ (p.toNat : Int) ∧ (p.toNat : Int) < 35 := by omega
  have hs_b : 0 ≤ (s.toNat : Int) ∧ (s.toNat : Int) < 86400 := by omega
  have hm_b : 0 ≤ (m.toNat : Int) ∧ (m.toNat : Int) < 1000 := by omega
  have hsum_x :
      1000 * (86400 * (35 * c.toInt + (p.toNat : Int)) + (s.toNat : Int)) + (m.toNat : Int) = x.toInt := by
    omega
  have hsle1 : BitVec.sle wholeZeroCircuit.firstBound (c.signExtend 64) = true := by
    rw [BitVec.sle_iff_toInt_le, hc64]
    have : wholeZeroCircuit.firstBound.toInt = -3050056891 := by decide
    omega
  have hsle2 : BitVec.sle (c.signExtend 64) wholeZeroCircuit.lastBound = true := by
    rw [BitVec.sle_iff_toInt_le, hc64]
    have : wholeZeroCircuit.lastBound.toInt = 3050056890 := by decide
    omega
  have hsltP : BitVec.slt (p.zeroExtend 64) wholeZeroCircuit.posBound = true := by
    rw [BitVec.slt_iff_toInt_lt, hp64]
    have : wholeZeroCircuit.posBound.toInt = 35 := by decide
    omega
  have hsltS : BitVec.slt (s.zeroExtend 64) wholeZeroCircuit.u1Bound = true := by
    rw [BitVec.slt_iff_toInt_lt, hs64]
    have : wholeZeroCircuit.u1Bound.toInt = 86400 := by decide
    omega
  have hsltM : BitVec.slt (m.zeroExtend 64) wholeZeroCircuit.u0Bound = true := by
    rw [BitVec.slt_iff_toInt_lt, hm64]
    have : wholeZeroCircuit.u0Bound.toInt = 1000 := by decide
    omega
  have hsf : sumFitsTwoUnitsBV 65 0 3024000000 86400000 1000 1
      (c.signExtend 64) (p.zeroExtend 64) (s.zeroExtend 64) (m.zeroExtend 64) = true := by
    apply (sumFits65_exact_no_wrap_over_all_parts c p s m).2.mpr
    unfold I64_MIN I64_MAX
    omega
  have hcond : WholeConditionsHold c p s m = true := by
    unfold WholeConditionsHold TwoUnitConditionsHold
    rw [hsle1, hsle2, hsltP, hsltS, hsltM]
    change (true && true && true && true && true &&
      (false || sumFitsTwoUnitsBV 65 0 3024000000 86400000 1000 1
        (c.signExtend 64) (p.zeroExtend 64) (s.zeroExtend 64) (m.zeroExtend 64))) = true
    rw [hsf]
    rfl
  have hrec : WholeReconstruct64 c p s m = x := by
    rw [wholeReconstruct64_eq_ofInt, hsum_x, BitVec.ofInt_toInt]
  have hint : (WholeReconstruct64 c p s m).toInt =
      1000 * (86400 * (35 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt) +
        (s.zeroExtend 64).toInt) + (m.zeroExtend 64).toInt := by
    rw [hrec, hc64, hp64, hs64, hm64, hsum_x]
  exact ⟨hcond, hrec, hint⟩

/-- Exact stage-by-stage intermediate wrap characterization across ALL `2^64` inputs:
    - Stages `c * 35`, `w1 = c * 35 + p`, `w1 * 86400`, and `w2 = w1 * 86400 + s` NEVER wrap in 64 bits.
    - Penultimate product `w2 * 1000` in 64 bits does not wrap when `x.toInt ≥ I64_MIN + 808`,
      and wraps transiently by `-192` (`1000 * w2.toInt = I64_MIN - 192`, `(w2 * 1000#64).toInt =
      I64_MAX - 191 = 9223372036854775616`) on precisely the 808 timestamps
      `I64_MIN ≤ x.toInt ≤ I64_MIN + 807` (`c = -3050056891, p = 17, s = 60424, 192 ≤ m ≤ 999`),
      where adding `m` restores `1000 * w2.toInt + m = x.toInt` without net wrap. -/
theorem whole_intermediate_wrap_characterization (x : BitVec 64) :
    let (c, p, s, m) := witnessWhole x
    let c64 : BitVec 64 := c.signExtend 64
    let p64 : BitVec 64 := p.zeroExtend 64
    let s64 : BitVec 64 := s.zeroExtend 64
    let m64 : BitVec 64 := m.zeroExtend 64
    let w1 : BitVec 64 := c64 * (35 : BitVec 64) + p64
    let w2 : BitVec 64 := w1 * (86400 : BitVec 64) + s64
    (c64 * (35 : BitVec 64)).toInt = 35 * c64.toInt ∧
    w1.toInt = 35 * c64.toInt + p64.toInt ∧
    (w1 * (86400 : BitVec 64)).toInt = 86400 * w1.toInt ∧
    w2.toInt = 86400 * w1.toInt + s64.toInt ∧
    (if I64_MIN + 808 ≤ x.toInt then
      (w2 * (1000 : BitVec 64)).toInt = 1000 * w2.toInt
    else
      c.toInt = -3050056891 ∧
      p.toNat = 17 ∧
      s.toNat = 60424 ∧
      192 ≤ m.toNat ∧ m.toNat ≤ 999 ∧
      w2.toInt = -9223372036854776 ∧
      1000 * w2.toInt = I64_MIN - 192 ∧
      (w2 * (1000 : BitVec 64)).toInt = I64_MAX - 191 ∧
      (w2 * (1000 : BitVec 64) + m64).toInt = 1000 * w2.toInt + m64.toInt) := by
  have hx_lo : -9223372036854775808 ≤ x.toInt := BitVec.le_toInt x
  have hx_hi : x.toInt < 9223372036854775808 := BitVec.toInt_lt
  have hparts := witnessWhole_parts_eq x
  rcases hw : witnessWhole x with ⟨c, p, s, m⟩
  rw [hw] at hparts
  dsimp only at hparts ⊢
  rcases hparts with ⟨hc_eq, hp_eq, hs_eq, hm_eq⟩
  have hfit := fit_truncation_w1_39_and_w2_55_exact c p s
  have hc64 : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hp64 : (p.zeroExtend 64).toInt = (p.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) p
  have hs64 : (s.zeroExtend 64).toInt = (s.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) s
  have hm64 : (m.zeroExtend 64).toInt = (m.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) m
  have k35 : ((35 : BitVec 64)).toInt = 35 := by decide
  have k86400 : ((86400 : BitVec 64)).toInt = 86400 := by decide
  have k1000 : ((1000 : BitVec 64)).toInt = 1000 := by decide
  let w1 : BitVec 64 := (c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64)
  let w2 : BitVec 64 := w1 * (86400 : BitVec 64) + (s.zeroExtend 64)
  have s1 : ((c.signExtend 64) * (35 : BitVec 64)).toInt = 35 * (c.signExtend 64).toInt := by
    rw [BitVec.toInt_mul, hc64, k35, bmod64_self] <;> omega
  have s2 : w1.toInt = 35 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt := by
    rw [hc64, hp64]; exact hfit.1
  have s3 : (w1 * (86400 : BitVec 64)).toInt = 86400 * w1.toInt := by
    rw [BitVec.toInt_mul, s2, hc64, hp64, k86400, bmod64_self] <;> omega
  have s4 : w2.toInt = 86400 * w1.toInt + (s.zeroExtend 64).toInt := by
    rw [s2, hc64, hp64, hs64]; exact hfit.2.2.1
  refine ⟨s1, s2, s3, s4, ?_⟩
  by_cases hge : I64_MIN + 808 ≤ x.toInt
  · simp only [hge, ↓reduceIte]
    unfold I64_MIN at hge
    have hw2_q : w2.toInt = x.toInt / 1000 := by rw [s4, s2, hc64, hp64, hs64]; omega
    change (w2 * (1000 : BitVec 64)).toInt = 1000 * w2.toInt
    rw [BitVec.toInt_mul, hw2_q, k1000, bmod64_self] <;> omega
  · simp only [hge, ↓reduceIte]
    unfold I64_MIN at hge
    unfold I64_MIN I64_MAX
    have hw2_val : w2.toInt = -9223372036854776 := by
      rw [s4, s2, hc64, hp64, hs64]; omega
    have hw2_bv : w2 = BitVec.ofInt 64 (-9223372036854776) := by
      apply BitVec.eq_of_toInt_eq
      rw [hw2_val, BitVec.toInt_ofInt_eq_self (by decide)] <;> omega
    have hmul_wrap : (w2 * (1000 : BitVec 64)).toInt = 9223372036854775807 - 191 := by
      rw [hw2_bv]; decide
    have hadd_back : (w2 * (1000 : BitVec 64) + (m.zeroExtend 64)).toInt =
        1000 * w2.toInt + (m.zeroExtend 64).toInt := by
      have hw2_of : w2 = BitVec.ofInt 64 w2.toInt := (BitVec.ofInt_toInt).symm
      have hm_of : m.zeroExtend 64 = BitVec.ofInt 64 (m.zeroExtend 64).toInt := (BitVec.ofInt_toInt).symm
      have hk_of : (1000 : BitVec 64) = BitVec.ofInt 64 1000 := by decide
      have hlhs : w2 * (1000 : BitVec 64) + (m.zeroExtend 64) =
          BitVec.ofInt 64 (w2.toInt * 1000 + (m.zeroExtend 64).toInt) := by
        conv => lhs; rw [hw2_of, hk_of, hm_of, ← BitVec.ofInt_mul, ← BitVec.ofInt_add]
      rw [hlhs, BitVec.toInt_ofInt_eq_self (by decide)] <;> omega
    refine ⟨by omega, by omega, by omega, by omega, by omega, hw2_val, by omega, hmul_wrap, hadd_back⟩

/-- Universal `2^66` Soundness and Uniqueness Bijection:
    Across ALL `2^66` unrestricted tuples `(c : BitVec 33, p : BitVec 6, s : BitVec 17, m : BitVec 10)`
    and ALL `x : BitVec 64`, `WholeConditionsHold` and `WholeReconstruct64 = x` hold IF AND ONLY IF
    `(c, p, s, m) = witnessWhole x`, and every admitted tuple reconstructs its true integer value
    without net 64-bit wrap. -/
theorem whole_sound_and_unique_over_all_66_bits
    (x : BitVec 64) (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) :
    ((WholeConditionsHold c p s m = true ∧ WholeReconstruct64 c p s m = x) ↔
      (c, p, s, m) = witnessWhole x) ∧
    (WholeConditionsHold c p s m = true →
      (WholeReconstruct64 c p s m).toInt =
        3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int)) := by
  have hsound : WholeConditionsHold c p s m = true →
      -3050056891 ≤ c.toInt ∧ c.toInt ≤ 3050056890 ∧
      p.toNat < 35 ∧ s.toNat < 86400 ∧ m.toNat < 1000 ∧
      (WholeReconstruct64 c p s m).toInt =
        3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int) := by
    intro hcond
    unfold WholeConditionsHold TwoUnitConditionsHold at hcond
    simp only [Bool.and_eq_true] at hcond
    rcases hcond with ⟨⟨⟨⟨⟨hs1, hs2⟩, htP⟩, htS⟩, htM⟩, hsf_or⟩
    have hsf : sumFitsTwoUnitsBV 65 0 3024000000 86400000 1000 1
        (c.signExtend 64) (p.zeroExtend 64) (s.zeroExtend 64) (m.zeroExtend 64) = true := by
      simpa [wholeZeroCircuit] using hsf_or
    have hc64 : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
    have hp64 : (p.zeroExtend 64).toInt = (p.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) p
    have hs64 : (s.zeroExtend 64).toInt = (s.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) s
    have hm64 : (m.zeroExtend 64).toInt = (m.toNat : Int) := toInt_zeroExtend64_of_lt (by decide) m
    have hfb : wholeZeroCircuit.firstBound.toInt = -3050056891 := by decide
    have hlb : wholeZeroCircuit.lastBound.toInt = 3050056890 := by decide
    have hpb : wholeZeroCircuit.posBound.toInt = 35 := by decide
    have hub1 : wholeZeroCircuit.u1Bound.toInt = 86400 := by decide
    have hub0 : wholeZeroCircuit.u0Bound.toInt = 1000 := by decide
    have hc_lo : -3050056891 ≤ c.toInt := by have := BitVec.sle_iff_toInt_le.mp hs1; omega
    have hc_hi : c.toInt ≤ 3050056890 := by have := BitVec.sle_iff_toInt_le.mp hs2; omega
    have hp_lt : p.toNat < 35 := by have := BitVec.slt_iff_toInt_lt.mp htP; omega
    have hs_lt : s.toNat < 86400 := by have := BitVec.slt_iff_toInt_lt.mp htS; omega
    have hm_lt : m.toNat < 1000 := by have := BitVec.slt_iff_toInt_lt.mp htM; omega
    have hfit := (sumFits65_exact_no_wrap_over_all_parts c p s m).2.mp hsf
    unfold I64_MIN I64_MAX at hfit
    have hrec_int : (WholeReconstruct64 c p s m).toInt =
        3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int) := by
      rw [wholeReconstruct64_eq_ofInt, BitVec.toInt_ofInt_eq_self (by decide)] <;> omega
    exact ⟨hc_lo, hc_hi, hp_lt, hs_lt, hm_lt, hrec_int⟩
  refine ⟨?_, fun hc => (hsound hc).2.2.2.2.2⟩
  constructor
  · rintro ⟨hc, hr⟩
    rcases hsound hc with ⟨hc_lo, hc_hi, hp_lt, hs_lt, hm_lt, hrec_int⟩
    have hx_eq : 3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int) = x.toInt := by
      rw [← hrec_int, hr]
    have hparts := witnessWhole_parts_eq x
    rcases hw : witnessWhole x with ⟨cw, pw, sw, mw⟩
    rw [hw] at hparts
    dsimp only at hparts
    rcases hparts with ⟨hcw, hpw, hsw, hmw⟩
    have eq_m_int : (m.toNat : Int) = (mw.toNat : Int) := by omega
    have eq_s_int : (s.toNat : Int) = (sw.toNat : Int) := by omega
    have eq_p_int : (p.toNat : Int) = (pw.toNat : Int) := by omega
    have hc_bv : c = cw := BitVec.eq_of_toInt_eq (by omega)
    have hp_bv : p = pw := BitVec.eq_of_toNat_eq (by omega)
    have hs_bv : s = sw := BitVec.eq_of_toNat_eq (by omega)
    have hm_bv : m = mw := BitVec.eq_of_toNat_eq (by omega)
    rw [hc_bv, hp_bv, hs_bv, hm_bv]
  · intro heq
    have hpres := whole_preserves_all_signed64 x
    rcases hw : witnessWhole x with ⟨cw, pw, sw, mw⟩
    rw [hw] at heq hpres
    dsimp only at hpres
    rcases Prod.mk.inj heq with ⟨rfl, h2⟩
    rcases Prod.mk.inj h2 with ⟨rfl, h3⟩
    rcases Prod.mk.inj h3 with ⟨rfl, rfl⟩
    exact ⟨hpres.1, hpres.2.1⟩

/-! ## Section 4: Unguarded Mutant Theorem, Edge Wrap Rejections, and Required Points -/

private theorem wide66_unguarded_toInt
    (c : BitVec 34) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10) :
    let c64 := c.signExtend 64
    let p64 := p.zeroExtend 64
    let s64 := s.zeroExtend 64
    let m64 := m.zeroExtend 64
    (BitVec.ofInt 66 9223372036794351616 +
      (c64.signExtend 66) * BitVec.ofInt 66 3024000000 +
      (p64.signExtend 66) * BitVec.ofInt 66 86400000 +
      (s64.signExtend 66) * BitVec.ofInt 66 1000 +
      (m64.signExtend 66) * BitVec.ofInt 66 1).toInt =
    9223372036794351616 + 3024000000 * c.toInt + 86400000 * (p.toNat : Int) +
      1000 * (s.toNat : Int) + (m.toNat : Int) := by
  dsimp only
  have hc_lo : -(2 ^ (34 - 1) : Int) ≤ c.toInt := BitVec.le_toInt c
  have hc_hi : c.toInt < (2 ^ (34 - 1) : Int) := BitVec.toInt_lt
  have hp_hi : p.toNat < 64 := p.isLt
  have hs_hi : s.toNat < 131072 := s.isLt
  have hm_hi : m.toNat < 1024 := m.isLt
  have hc66 : ((c.signExtend 64).signExtend 66).toInt = c.toInt := by
    rw [BitVec.toInt_signExtend_of_le (by decide), BitVec.toInt_signExtend_of_le (by decide)]
  have hp66 : ((p.zeroExtend 64).signExtend 66).toInt = (p.toNat : Int) := by
    rw [BitVec.toInt_signExtend_of_le (by decide), toInt_zeroExtend64_of_lt (by decide)]
  have hs66 : ((s.zeroExtend 64).signExtend 66).toInt = (s.toNat : Int) := by
    rw [BitVec.toInt_signExtend_of_le (by decide), toInt_zeroExtend64_of_lt (by decide)]
  have hm66 : ((m.zeroExtend 64).signExtend 66).toInt = (m.toNat : Int) := by
    rw [BitVec.toInt_signExtend_of_le (by decide), toInt_zeroExtend64_of_lt (by decide)]
  have k0 : (BitVec.ofInt 66 9223372036794351616).toInt = 9223372036794351616 := by decide
  have kC : (BitVec.ofInt 66 3024000000).toInt = 3024000000 := by decide
  have kP : (BitVec.ofInt 66 86400000).toInt = 86400000 := by decide
  have kS : (BitVec.ofInt 66 1000).toInt = 1000 := by decide
  have kM : (BitVec.ofInt 66 1).toInt = 1 := by decide
  have m1 : (((c.signExtend 64).signExtend 66) * BitVec.ofInt 66 3024000000).toInt =
      3024000000 * c.toInt := by
    rw [BitVec.toInt_mul, hc66, kC, bmod66_self] <;> omega
  have m2 : (((p.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 86400000).toInt =
      86400000 * (p.toNat : Int) := by
    rw [BitVec.toInt_mul, hp66, kP, bmod66_self] <;> omega
  have m3 : (((s.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 1000).toInt =
      1000 * (s.toNat : Int) := by
    rw [BitVec.toInt_mul, hs66, kS, bmod66_self] <;> omega
  have m4 : (((m.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 1).toInt =
      (m.toNat : Int) := by
    rw [BitVec.toInt_mul, hm66, kM, bmod66_self] <;> omega
  have a1 : (BitVec.ofInt 66 9223372036794351616 +
      ((c.signExtend 64).signExtend 66) * BitVec.ofInt 66 3024000000).toInt =
      9223372036794351616 + 3024000000 * c.toInt := by
    rw [BitVec.toInt_add, k0, m1, bmod66_self] <;> omega
  have a2 : (BitVec.ofInt 66 9223372036794351616 +
      ((c.signExtend 64).signExtend 66) * BitVec.ofInt 66 3024000000 +
      ((p.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 86400000).toInt =
      9223372036794351616 + 3024000000 * c.toInt + 86400000 * (p.toNat : Int) := by
    rw [BitVec.toInt_add, a1, m2, bmod66_self] <;> omega
  have a3 : (BitVec.ofInt 66 9223372036794351616 +
      ((c.signExtend 64).signExtend 66) * BitVec.ofInt 66 3024000000 +
      ((p.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 86400000 +
      ((s.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 1000).toInt =
      9223372036794351616 + 3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) := by
    rw [BitVec.toInt_add, a2, m3, bmod66_self] <;> omega
  rw [BitVec.toInt_add, a3, m4, bmod66_self] <;> omega

/-- Unguarded Scaled-Origin Mutant Theorem:
    Removing `!within((origin, origin), all(64))` on `Whole`'s `offset = -106751991168` causes
    `sumConst` to wrap modulo `2^64` from `-9,223,372,036,915,200,000` to `+9,223,372,036,794,351,616`:
    some high positive timestamps near `I64_MAX` (`9223372036794351616` and `I64_MAX`) STILL survive,
    while EVERY timestamp `< 9223372036794351616` — including `0`, `-1`, `-2400000`, `-2400001`,
    `I64_MIN`, and all `2^63` negative timestamps — has NO satisfying `(c, p, s, m)` assignment! -/
theorem whole_unguarded_mutant_loses_all_negatives_and_keeps_high_positives :
    specWholeUnguarded.branch = .ordinary ∧
    specWholeUnguarded.circuit = unguardedWholeCircuit ∧
    TwoUnitConditionsHold unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (0 : BitVec 17) (0 : BitVec 10) = true ∧
    TwoUnitReconstruct64 unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (0 : BitVec 17) (0 : BitVec 10) =
      BitVec.ofInt 64 9223372036794351616 ∧
    TwoUnitConditionsHold unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = true ∧
    TwoUnitReconstruct64 unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = BitVec.ofInt 64 I64_MAX ∧
    (∀ (c : BitVec 34) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10),
      TwoUnitConditionsHold unguardedWholeCircuit c p s m = true →
      9223372036794351616 ≤ (TwoUnitReconstruct64 unguardedWholeCircuit c p s m).toInt) := by
  have h1 : specWholeUnguarded.branch = .ordinary := by decide
  have h2 : specWholeUnguarded.circuit = unguardedWholeCircuit := by decide
  have h3 : TwoUnitConditionsHold unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (0 : BitVec 17) (0 : BitVec 10) = true := by decide
  have h4 : TwoUnitReconstruct64 unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (0 : BitVec 17) (0 : BitVec 10) =
      BitVec.ofInt 64 9223372036794351616 := by decide
  have h5 : TwoUnitConditionsHold unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = true := by decide
  have h6 : TwoUnitReconstruct64 unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = BitVec.ofInt 64 I64_MAX := by decide
  refine ⟨h1, h2, h3, h4, h5, h6, ?_⟩
  intro c p s m hcond
  unfold TwoUnitConditionsHold at hcond
  simp only [Bool.and_eq_true] at hcond
  rcases hcond with ⟨⟨⟨⟨⟨hs1, _⟩, _⟩, _⟩, _⟩, hsf_or⟩
  have hc64 : (c.signExtend 64).toInt = c.toInt := BitVec.toInt_signExtend_of_le (by decide)
  have hfb : unguardedWholeCircuit.firstBound.toInt = 0 := by decide
  have hc_nonneg : 0 ≤ c.toInt := by have := BitVec.sle_iff_toInt_le.mp hs1; omega
  have hsf : sumFitsTwoUnitsBV 66 9223372036794351616 3024000000 86400000 1000 1
      (c.signExtend 64) (p.zeroExtend 64) (s.zeroExtend 64) (m.zeroExtend 64) = true := by
    simpa [unguardedWholeCircuit] using hsf_or
  unfold sumFitsTwoUnitsBV at hsf
  dsimp only at hsf
  let all : BitVec 66 :=
    BitVec.ofInt 66 9223372036794351616 +
    ((c.signExtend 64).signExtend 66) * BitVec.ofInt 66 3024000000 +
    ((p.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 86400000 +
    ((s.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 1000 +
    ((m.zeroExtend 64).signExtend 66) * BitVec.ofInt 66 1
  have hall : all.toInt =
      9223372036794351616 + 3024000000 * c.toInt + 86400000 * (p.toNat : Int) +
        1000 * (s.toNat : Int) + (m.toNat : Int) :=
    wide66_unguarded_toInt c p s m
  have heq : all = (all.setWidth 64).signExtend 66 := beq_iff_eq.mp hsf
  have hto : all.toInt = (all.setWidth 64).toInt := by
    have := congrArg BitVec.toInt heq
    simpa [BitVec.toInt_signExtend_of_le (by decide : 64 ≤ 66)] using this
  have hhi64 : (all.setWidth 64).toInt < 9223372036854775808 := BitVec.toInt_lt
  have hrec_eq : TwoUnitReconstruct64 unguardedWholeCircuit c p s m = all.setWidth 64 := by
    have hc_of : c.signExtend 64 = BitVec.ofInt 64 c.toInt := by
      rw [← hc64]; exact (BitVec.ofInt_toInt).symm
    have hp_of : p.zeroExtend 64 = BitVec.ofInt 64 (p.toNat : Int) := by
      rw [← toInt_zeroExtend64_of_lt (by decide) p]; exact (BitVec.ofInt_toInt).symm
    have hs_of : s.zeroExtend 64 = BitVec.ofInt 64 (s.toNat : Int) := by
      rw [← toInt_zeroExtend64_of_lt (by decide) s]; exact (BitVec.ofInt_toInt).symm
    have hm_of : m.zeroExtend 64 = BitVec.ofInt 64 (m.toNat : Int) := by
      rw [← toInt_zeroExtend64_of_lt (by decide) m]; exact (BitVec.ofInt_toInt).symm
    unfold TwoUnitReconstruct64 unguardedWholeCircuit
    dsimp only
    change (((c.signExtend 64 * BitVec.ofInt 64 35 + p.zeroExtend 64 + BitVec.ofInt 64 (-106751991168)) *
        BitVec.ofInt 64 86400 + s.zeroExtend 64 - 0#64) * BitVec.ofInt 64 1000 + m.zeroExtend 64) - 0#64 = _
    rw [BitVec.sub_zero, BitVec.sub_zero]
    rw [hc_of, hp_of, hs_of, hm_of]
    rw [← BitVec.ofInt_mul, ← BitVec.ofInt_add, ← BitVec.ofInt_add, ← BitVec.ofInt_mul,
        ← BitVec.ofInt_add, ← BitVec.ofInt_mul, ← BitVec.ofInt_add]
    have hmod : BitVec.ofInt 64
        (((c.toInt * 35 + (p.toNat : Int) + -106751991168) * 86400 + (s.toNat : Int)) * 1000 +
          (m.toNat : Int)) =
        BitVec.ofInt 64 (9223372036794351616 + 3024000000 * c.toInt + 86400000 * (p.toNat : Int) +
          1000 * (s.toNat : Int) + (m.toNat : Int)) := by
      have hdiff :
          (((c.toInt * 35 + (p.toNat : Int) + -106751991168) * 86400 + (s.toNat : Int)) * 1000 +
            (m.toNat : Int)) =
          (9223372036794351616 + 3024000000 * c.toInt + 86400000 * (p.toNat : Int) +
            1000 * (s.toNat : Int) + (m.toNat : Int)) + (-18446744073709551616) := by
        omega
      rw [hdiff, BitVec.ofInt_add]
      have h2_64 : BitVec.ofInt 64 (-18446744073709551616) = 0#64 := by decide
      rw [h2_64, BitVec.add_zero]
    rw [hmod, ← hall, hto, BitVec.ofInt_toInt]
  rw [hrec_eq, ← hto]
  omega

/-- Explicit rejection of wrapping edge tuples and out-of-range part values:
    at `(c = -3050056891, p = 17, s = 60424)`, `m = 191` (`I64_MIN - 1`, wrapping in 64 bits to
    `I64_MAX`) and `m = 0` (`I64_MIN - 192`, wrapping to `I64_MAX - 191`) are rejected by 65-bit
    `sum_fits`, and at `(c = 3050056890, p = 17, s = 25975)`, `m = 808` (`I64_MAX + 1`, wrapping
    to `I64_MIN`) is rejected by 65-bit `sum_fits`. -/
theorem whole_rejected_edge_tuples :
    WholeConditionsHold (BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = false ∧
    WholeReconstruct64 (BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = BitVec.ofInt 64 I64_MAX ∧
    WholeConditionsHold (BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17)
      (BitVec.ofNat 17 60424) (BitVec.ofNat 10 0) = false ∧
    WholeConditionsHold (BitVec.ofInt 33 3050056890) (BitVec.ofNat 6 17)
      (BitVec.ofNat 17 25975) (BitVec.ofNat 10 808) = false ∧
    WholeReconstruct64 (BitVec.ofInt 33 3050056890) (BitVec.ofNat 6 17)
      (BitVec.ofNat 17 25975) (BitVec.ofNat 10 808) = BitVec.ofInt 64 I64_MIN ∧
    WholeConditionsHold (BitVec.ofInt 33 (-3050056892)) 0 0 0 = false ∧
    WholeConditionsHold (BitVec.ofInt 33 3050056891) 0 0 0 = false ∧
    WholeConditionsHold 0 (BitVec.ofNat 6 35) 0 0 = false ∧
    WholeConditionsHold 0 0 (BitVec.ofNat 17 86400) 0 = false ∧
    WholeConditionsHold 0 0 0 (BitVec.ofNat 10 1000) = false := by
  refine ⟨by decide, by decide, by decide, by decide, by decide,
          by decide, by decide, by decide, by decide, by decide⟩

def checkWholePoint (xInt cInt : Int) (pNat sNat mNat : Nat) : Bool :=
  let x : BitVec 64 := BitVec.ofInt 64 xInt
  let (c, p, s, m) := witnessWhole x
  (c.toInt == cInt) &&
  (p.toNat == pNat) &&
  (s.toNat == sNat) &&
  (m.toNat == mNat) &&
  WholeConditionsHold c p s m &&
  (WholeReconstruct64 c p s m == x)

/-- Kernel-checked boundary, second/day/cycle neighbor, intermediate-wrap (`MIN..MIN+808`), and
    Q118 (`-2400001`, `-2400000`, `-1`) points. -/
theorem whole_boundary_and_q118_points :
    checkWholePoint I64_MIN (-3050056891) 17 60424 192 = true ∧
    checkWholePoint (I64_MIN + 807) (-3050056891) 17 60424 999 = true ∧
    checkWholePoint (I64_MIN + 808) (-3050056891) 17 60425 0 = true ∧
    checkWholePoint (-3024000001) (-2) 34 86399 999 = true ∧
    checkWholePoint (-3024000000) (-1) 0 0 0 = true ∧
    checkWholePoint (-3023999999) (-1) 0 0 1 = true ∧
    checkWholePoint (-86400001) (-1) 33 86399 999 = true ∧
    checkWholePoint (-86400000) (-1) 34 0 0 = true ∧
    checkWholePoint (-86399999) (-1) 34 0 1 = true ∧
    checkWholePoint (-2400001) (-1) 34 83999 999 = true ∧
    checkWholePoint (-2400000) (-1) 34 84000 0 = true ∧
    checkWholePoint (-2399999) (-1) 34 84000 1 = true ∧
    checkWholePoint (-1001) (-1) 34 86398 999 = true ∧
    checkWholePoint (-1000) (-1) 34 86399 0 = true ∧
    checkWholePoint (-999) (-1) 34 86399 1 = true ∧
    checkWholePoint (-1) (-1) 34 86399 999 = true ∧
    checkWholePoint 0 0 0 0 0 = true ∧
    checkWholePoint 1 0 0 0 1 = true ∧
    checkWholePoint 999 0 0 0 999 = true ∧
    checkWholePoint 1000 0 0 1 0 = true ∧
    checkWholePoint 1001 0 0 1 1 = true ∧
    checkWholePoint 86399999 0 0 86399 999 = true ∧
    checkWholePoint 86400000 0 1 0 0 = true ∧
    checkWholePoint 86400001 0 1 0 1 = true ∧
    checkWholePoint 3023999999 0 34 86399 999 = true ∧
    checkWholePoint 3024000000 1 0 0 0 = true ∧
    checkWholePoint 3024000001 1 0 0 1 = true ∧
    checkWholePoint (I64_MAX - 1) 3050056890 17 25975 806 = true ∧
    checkWholePoint I64_MAX 3050056890 17 25975 807 = true := by
  refine ⟨by decide, by decide, by decide, by decide, by decide,
          by decide, by decide, by decide, by decide, by decide,
          by decide, by decide, by decide, by decide, by decide,
          by decide, by decide, by decide, by decide, by decide,
          by decide, by decide, by decide, by decide, by decide,
          by decide, by decide, by decide, by decide⟩

end WholeCoverage
