import StripeStream
import StripeWords

/-!
# Live `Checksum` view over the XXH32 stripe stream

`StreamingXXHash32.asChecksum()` wraps a live `StreamingXXHash32` receiver in a `java.util.zip.Checksum`
view whose updates and resets delegate to the backing stream and whose `getValue() : long` widens the
32-bit digest: either by unsigned 32-bit masking (`& 0xffffffffL`) or by the defective 28-bit mask
(`& 0x0fffffffL`, `0x0fffffff = 268435455`), which clears the top nibble whenever `h >>> 28 ≠ 0`.
-/

open StripeStream

namespace ChecksumView

/-- Unsigned 32-bit `Checksum.getValue()` over a stream state using `totalValue`. -/
def view32 (s : State) : BitVec 64 := (totalValue s).zeroExtend 64

/-- Defective 28-bit `Checksum.getValue()` (`((long) getValue()) & 0x0fffffffL`). -/
def view28 (s : State) : BitVec 64 :=
  ((totalValue s).signExtend 64) &&& (0x000000000fffffff : BitVec 64)

/-- Single-byte `Checksum.update(int)` truncates the 32-bit argument to its low 8 bits. -/
def updateByte (s : State) (arg : Word) : State := update s [arg.setWidth 8]

theorem view32_widening (h : Word) :
    (h.signExtend 64) &&& (0x00000000ffffffff : BitVec 64) = h.zeroExtend 64 :=
  StripeWords.unsigned_widening h

theorem low_sext32 (x : Word) :
    (x.signExtend 64).setWidth 32 = x := by
  apply BitVec.eq_of_toNat_eq
  simp [BitVec.toNat_signExtend]
  have := x.isLt
  by_cases m : x.msb <;> simp [m] <;> omega

theorem mask28_widening (h : Word) :
    (h.signExtend 64) &&& (0x000000000fffffff : BitVec 64) = (h &&& (0x0fffffff : Word)).zeroExtend 64 := by
  have sub : (0x000000000fffffff : BitVec 64) =
      (0x00000000ffffffff : BitVec 64) &&& (0x000000000fffffff : BitVec 64) := by decide
  rw [sub, ← BitVec.and_assoc, StripeWords.unsigned_widening]
  apply BitVec.eq_of_toNat_eq
  simp [BitVec.toNat_and]

theorem view32_digest (parts : List (List Byte)) (seed : Word) :
    view32 (parts.foldl update (start seed)) = (oneShot parts.flatten seed).zeroExtend 64 := by
  simp [view32, total_digest]

theorem view28_digest (parts : List (List Byte)) (seed : Word) :
    view28 (parts.foldl update (start seed)) = ((oneShot parts.flatten seed) &&& (0x0fffffff : Word)).zeroExtend 64 := by
  unfold view28
  rw [total_digest, mask28_widening]

theorem high_nibble_preserved_iff (h : Word) :
    ((h.signExtend 64) &&& (0x000000000fffffff : BitVec 64) = h.zeroExtend 64) ↔ h >>> 28 = 0 := by
  rw [mask28_widening]
  have m28 : (268435455 : Nat) = 2^28 - 1 := by decide
  have lt := h.isLt
  constructor
  · intro eq
    have n := congrArg BitVec.toNat eq
    simp [BitVec.toNat_and] at n
    rw [m28, Nat.and_two_pow_sub_one_eq_mod] at n
    apply BitVec.eq_of_toNat_eq
    simp [BitVec.toNat_ushiftRight]
    omega
  · intro sh
    have n := congrArg BitVec.toNat sh
    simp [BitVec.toNat_ushiftRight] at n
    apply BitVec.eq_of_toNat_eq
    simp [BitVec.toNat_and]
    rw [m28, Nat.and_two_pow_sub_one_eq_mod]
    omega

theorem update_int_low_byte (s : State) (arg : Word) :
    updateByte s arg = update s [(arg &&& (0x000000ff : Word)).setWidth 8] := by
  have eq : arg.setWidth 8 = (arg &&& (0x000000ff : Word)).setWidth 8 := by
    apply BitVec.eq_of_toNat_eq
    have e : (0x000000ff : Word).toNat = 2^8 - 1 := by decide
    simp only [BitVec.toNat_setWidth, BitVec.toNat_and, e, Nat.and_two_pow_sub_one_eq_mod]
    omega
  unfold updateByte
  rw [eq]

theorem view_reset_digest (before : State) (parts : List (List Byte)) :
    view32 (parts.foldl update (reset before)) = (oneShot parts.flatten before.seed).zeroExtend 64 ∧
    view28 (parts.foldl update (reset before)) = ((oneShot parts.flatten before.seed) &&& (0x0fffffff : Word)).zeroExtend 64 :=
  ⟨view32_digest parts before.seed, view28_digest parts before.seed⟩

theorem vector_seed0_byte00 :
    oneShot [0x00] 0 = 0xcf65b03e ∧
    view28 (update (start 0) [0x00]) = 0x000000000f65b03e ∧
    view32 (update (start 0) [0x00]) = 0x00000000cf65b03e := by
  rw [stream_scalar]
  decide

theorem vector_seed0_byte07 :
    oneShot [0x07] 0 = 0x002e0d32 ∧
    view28 (update (start 0) [0x07]) = 0x00000000002e0d32 ∧
    view32 (update (start 0) [0x07]) = 0x00000000002e0d32 := by
  rw [stream_scalar]
  decide

end ChecksumView
