/-!
# Shared kernel-checked 32-bit word and byte lemmas

Reusable bit-vector facts under `foundational-v1`: sign-extended byte masking, little-endian
packing of one through four bytes, 32-bit word splitting and rejoining, rotations by 13 and 15,
and XOR unit laws. No native reduction (`bv_decide` / `Lean.ofReduceBool`) is imported or used.
-/

namespace WordLemmas

abbrev Word := BitVec 32
abbrev Half := BitVec 16
abbrev Byte := BitVec 8

private theorem getLsbD_of_ge {w : Nat} (x : BitVec w) (i : Nat) (h : w ≤ i) :
    x.getLsbD i = false := by
  simp only [BitVec.getLsbD]
  apply Nat.testBit_lt_two_pow
  exact Nat.lt_of_lt_of_le x.isLt (Nat.pow_le_pow_right (by decide) h)

/-- Masking a 32-bit sign-extended byte with `0xff` recovers its unsigned zero extension. -/
theorem mask_signExtend_byte (b : Byte) :
    (b.signExtend 32) &&& (0x000000ff : Word) = b.zeroExtend 32 := by
  revert b
  decide

/-- XOR with zero on 32-bit words. -/
theorem xor_zero (h : Word) : h ^^^ (0 : Word) = h := by simp

theorem zero_xor (h : Word) : (0 : Word) ^^^ h = h := by simp

theorem xor_zero_left_assoc (h count : Word) :
    h ^^^ count = (h ^^^ (0 : Word)) ^^^ count := by simp

/-- 32-bit left rotation by 13 bits expressed via shifts and bitwise OR. -/
theorem rotl13 (h : Word) :
    ((h <<< 13) ||| (h >>> 19)) = h.rotateLeft 13 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft, BitVec.getLsbD_ushiftRight,
    BitVec.getLsbD_rotateLeft, hi, decide_true, Bool.true_and]
  by_cases h13 : i < 13
  · simp [h13]
  · simp [h13, getLsbD_of_ge h (19 + i) (by omega)]

/-- 32-bit left rotation by 15 bits expressed via shifts and bitwise OR. -/
theorem rotl15 (h : Word) :
    ((h <<< 15) ||| (h >>> 17)) = h.rotateLeft 15 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft, BitVec.getLsbD_ushiftRight,
    BitVec.getLsbD_rotateLeft, hi, decide_true, Bool.true_and]
  by_cases h15 : i < 15
  · simp [h15]
  · simp [h15, getLsbD_of_ge h (17 + i) (by omega)]

/-- Unsigned little-endian packing of two, three and four bytes. -/
theorem pack2_unsigned (a b : Byte) :
    (a.zeroExtend 32) ||| ((b.zeroExtend 32) <<< 8) = (b ++ a).zeroExtend 32 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.zeroExtend, BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft,
    BitVec.getLsbD_setWidth, BitVec.getLsbD_append, hi, decide_true, Bool.true_and]
  by_cases h8 : i < 8
  · simp [h8]
  · by_cases h16 : i < 16
    · simp [h8, show i - 8 < 32 by omega, getLsbD_of_ge a i (by omega)]
    · simp [h8, show i - 8 < 32 by omega, getLsbD_of_ge a i (by omega),
        getLsbD_of_ge b (i - 8) (by omega)]

theorem pack3_unsigned (a b c : Byte) :
    ((a.zeroExtend 32) ||| ((b.zeroExtend 32) <<< 8)) ||| ((c.zeroExtend 32) <<< 16) =
      (c ++ b ++ a).zeroExtend 32 := by
  rw [pack2_unsigned]
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.zeroExtend, BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft,
    BitVec.getLsbD_setWidth, BitVec.getLsbD_append, hi, decide_true, Bool.true_and]
  by_cases h8 : i < 8
  · simp [h8, show i < 16 by omega]
  · by_cases h16 : i < 16
    · simp [h8, h16, show i - 8 < 8 by omega]
    · by_cases h24 : i < 24
      · simp [h8, h16, show ¬ (i - 8 < 8) by omega, show i - 16 < 32 by omega,
          getLsbD_of_ge b (i - 8) (by omega)]
        exact congrArg c.getLsbD (by omega)
      · simp [h8, h16, show ¬ (i - 8 < 8) by omega, show i - 16 < 32 by omega,
          getLsbD_of_ge b (i - 8) (by omega),
          getLsbD_of_ge c (i - 16) (by omega), getLsbD_of_ge c (i - 8 - 8) (by omega)]

theorem pack4_unsigned (a b c d : Byte) :
    (((a.zeroExtend 32) ||| ((b.zeroExtend 32) <<< 8)) ||| ((c.zeroExtend 32) <<< 16)) |||
      ((d.zeroExtend 32) <<< 24) = d ++ c ++ b ++ a := by
  rw [pack3_unsigned]
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.zeroExtend, BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft,
    BitVec.getLsbD_setWidth, BitVec.getLsbD_append, hi, decide_true, Bool.true_and]
  by_cases h8 : i < 8
  · simp [h8, show i < 24 by omega]
  · by_cases h16 : i < 16
    · simp [h8, show i < 24 by omega, show i - 8 < 8 by omega]
    · by_cases h24 : i < 24
      · simp [h8, h24, show ¬ (i - 8 < 8) by omega, show i - 8 - 8 < 8 by omega]
      · simp [h8, h24, show ¬ (i - 8 < 8) by omega, show ¬ (i - 8 - 8 < 8) by omega,
          show i - 24 < 32 by omega, getLsbD_of_ge c (i - 8 - 8) (by omega)]
        exact congrArg d.getLsbD (by omega)

/-- Little-endian packing of one through four sign-extended JVM bytes. -/
theorem pack1 (a : Byte) :
    ((a.signExtend 32) &&& (0x000000ff : Word)) = a.zeroExtend 32 :=
  mask_signExtend_byte a

theorem pack2 (a b : Byte) :
    (((a.signExtend 32) &&& (0x000000ff : Word)) |||
      (((b.signExtend 32) &&& (0x000000ff : Word)) <<< 8)) = (b ++ a).zeroExtend 32 := by
  rw [mask_signExtend_byte, mask_signExtend_byte, pack2_unsigned]

theorem pack3 (a b c : Byte) :
    ((((a.signExtend 32) &&& (0x000000ff : Word)) |||
      (((b.signExtend 32) &&& (0x000000ff : Word)) <<< 8)) |||
      (((c.signExtend 32) &&& (0x000000ff : Word)) <<< 16)) = (c ++ b ++ a).zeroExtend 32 := by
  rw [mask_signExtend_byte, mask_signExtend_byte, mask_signExtend_byte, pack3_unsigned]

theorem pack4 (a b c d : Byte) :
    (((((a.signExtend 32) &&& (0x000000ff : Word)) |||
      (((b.signExtend 32) &&& (0x000000ff : Word)) <<< 8)) |||
      (((c.signExtend 32) &&& (0x000000ff : Word)) <<< 16)) |||
      (((d.signExtend 32) &&& (0x000000ff : Word)) <<< 24)) = d ++ c ++ b ++ a := by
  rw [mask_signExtend_byte, mask_signExtend_byte, mask_signExtend_byte, mask_signExtend_byte,
    pack4_unsigned]

/-- Splitting and rejoining 32-bit words and 16-bit half-words by 8-bit bytes. -/
theorem rejoin_bytes32 (v : Word) :
    v.extractLsb' 24 8 ++ v.extractLsb' 16 8 ++ v.extractLsb' 8 8 ++ v.extractLsb' 0 8 = v := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_append, BitVec.getLsbD_extractLsb']
  by_cases h8 : i < 8
  · simp [h8]
  · by_cases h16 : i < 16
    · simp [h8, show i - 8 < 8 by omega]
      exact congrArg v.getLsbD (by omega)
    · by_cases h24 : i < 24
      · simp [h8, show ¬ (i - 8 < 8) by omega, show i - 8 - 8 < 8 by omega]
        exact congrArg v.getLsbD (by omega)
      · simp [h8, show ¬ (i - 8 < 8) by omega, show ¬ (i - 8 - 8 < 8) by omega,
          show i - 8 - 8 - 8 < 8 by omega]
        exact congrArg v.getLsbD (by omega)

theorem extract_byte0_of_bytes (b3 b2 b1 b0 : Byte) :
    (b3 ++ b2 ++ b1 ++ b0).extractLsb' 0 8 = b0 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_extractLsb', BitVec.getLsbD_append, hi, decide_true, Bool.true_and]
  simp [hi]

theorem extract_byte1_of_bytes (b3 b2 b1 b0 : Byte) :
    (b3 ++ b2 ++ b1 ++ b0).extractLsb' 8 8 = b1 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have h1 : ¬ (8 + i < 8) := by omega
  have h2 : 8 + i - 8 < 8 := by omega
  simp only [BitVec.getLsbD_extractLsb', BitVec.getLsbD_append, hi, decide_true, Bool.true_and,
    h1, h2, ↓reduceIte]
  exact congrArg b1.getLsbD (by omega)

theorem extract_byte2_of_bytes (b3 b2 b1 b0 : Byte) :
    (b3 ++ b2 ++ b1 ++ b0).extractLsb' 16 8 = b2 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have h1 : ¬ (16 + i < 8) := by omega
  have h2 : ¬ (16 + i - 8 < 8) := by omega
  have h3 : 16 + i - 8 - 8 < 8 := by omega
  simp only [BitVec.getLsbD_extractLsb', BitVec.getLsbD_append, hi, decide_true, Bool.true_and,
    h1, h2, h3, ↓reduceIte]
  exact congrArg b2.getLsbD (by omega)

theorem extract_byte3_of_bytes (b3 b2 b1 b0 : Byte) :
    (b3 ++ b2 ++ b1 ++ b0).extractLsb' 24 8 = b3 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have h1 : ¬ (24 + i < 8) := by omega
  have h2 : ¬ (24 + i - 8 < 8) := by omega
  have h3 : ¬ (24 + i - 8 - 8 < 8) := by omega
  simp only [BitVec.getLsbD_extractLsb', BitVec.getLsbD_append, hi, decide_true, Bool.true_and,
    h1, h2, h3, ↓reduceIte]
  exact congrArg b3.getLsbD (by omega)

theorem concat4_bytes_eq_iff (a3 a2 a1 a0 b3 b2 b1 b0 : Byte) :
    a3 ++ a2 ++ a1 ++ a0 = b3 ++ b2 ++ b1 ++ b0 ↔
      a3 = b3 ∧ a2 = b2 ∧ a1 = b1 ∧ a0 = b0 := by
  constructor
  · intro h
    refine ⟨?_, ?_, ?_, ?_⟩
    · simpa [extract_byte3_of_bytes] using congrArg (fun w => w.extractLsb' 24 8) h
    · simpa [extract_byte2_of_bytes] using congrArg (fun w => w.extractLsb' 16 8) h
    · simpa [extract_byte1_of_bytes] using congrArg (fun w => w.extractLsb' 8 8) h
    · simpa [extract_byte0_of_bytes] using congrArg (fun w => w.extractLsb' 0 8) h
  · rintro ⟨rfl, rfl, rfl, rfl⟩
    rfl

theorem rejoin_bytes16 (h : Half) :
    h.extractLsb' 8 8 ++ h.extractLsb' 0 8 = h := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_append, BitVec.getLsbD_extractLsb']
  by_cases h8 : i < 8
  · simp [h8]
  · simp [h8, show i - 8 < 8 by omega]
    exact congrArg h.getLsbD (by omega)

theorem split_high_half (h : Half) (b1 b0 : Byte) :
    h ++ b1 ++ b0 = h.extractLsb' 8 8 ++ h.extractLsb' 0 8 ++ b1 ++ b0 := by
  rw [rejoin_bytes16]

theorem extract_high_half (h : Half) (b1 b0 : Byte) :
    (h ++ b1 ++ b0).extractLsb' 16 16 = h := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have h1 : ¬ (16 + i < 8) := by omega
  have h2 : ¬ (16 + i - 8 < 8) := by omega
  simp only [BitVec.getLsbD_extractLsb', BitVec.getLsbD_append, hi, decide_true, Bool.true_and,
    h1, h2, ↓reduceIte]
  exact congrArg h.getLsbD (by omega)

theorem high_half_byte1 (v : Word) :
    (v.extractLsb' 16 16).extractLsb' 8 8 = v.extractLsb' 24 8 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_extractLsb', hi, decide_true, Bool.true_and,
    show 8 + i < 16 by omega]
  exact congrArg v.getLsbD (by omega)

theorem high_half_byte0 (v : Word) :
    (v.extractLsb' 16 16).extractLsb' 0 8 = v.extractLsb' 16 8 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_extractLsb', hi, decide_true, Bool.true_and,
    show 0 + i < 16 by omega]
  exact congrArg v.getLsbD (by omega)

end WordLemmas
