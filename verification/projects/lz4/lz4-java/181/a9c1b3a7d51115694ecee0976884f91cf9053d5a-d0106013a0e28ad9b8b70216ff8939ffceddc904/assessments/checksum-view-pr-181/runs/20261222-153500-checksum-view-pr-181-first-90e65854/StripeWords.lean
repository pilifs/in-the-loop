import StripeStream
open StripeStream
namespace StripeWords

/-! The rewrites the checker applies while it builds a term. -/
theorem byte_mask : ∀ b : Byte, (b.signExtend 32) &&& (0x000000ff : BitVec 32) = b.zeroExtend 32 := by
  decide
theorem byte_store : ∀ b : Byte, (b.signExtend 32).setWidth 8 = b := by
  decide
theorem long_byte_mask : ∀ b : Byte, (b.signExtend 64) &&& (0x00000000000000ff : BitVec 64) = b.zeroExtend 64 := by
  decide
theorem sign_twice : ∀ b : Byte, (b.signExtend 32).signExtend 64 = b.signExtend 64 := by
  decide
theorem unsigned_widening (h : Word) : (h.signExtend 64) &&& (0x00000000ffffffff : BitVec 64) = h.zeroExtend 64 := by
  apply BitVec.eq_of_toNat_eq
  have e : (0x00000000ffffffff : BitVec 64).toNat = 2^32 - 1 := by decide
  rw [BitVec.toNat_and, e, Nat.and_two_pow_sub_one_eq_mod, BitVec.toNat_signExtend]
  have := h.isLt
  by_cases m : h.msb <;> simp [m] <;> omega
theorem long_count (h : Word) (t : BitVec 64) : ((h.signExtend 64) + t).setWidth 32 = h + t.setWidth 32 := by
  apply BitVec.eq_of_toNat_eq
  simp [BitVec.toNat_signExtend]
  have := h.isLt
  have := t.isLt
  by_cases m : h.msb <;> simp [m] <;> omega
theorem low_mask (x : BitVec 64) : (x &&& (0x00000000ffffffff : BitVec 64)).setWidth 32 = x.setWidth 32 := by
  apply BitVec.eq_of_toNat_eq
  have e : (0x00000000ffffffff : BitVec 64).toNat = 2^32 - 1 := by decide
  simp only [BitVec.toNat_setWidth, BitVec.toNat_and, e, Nat.and_two_pow_sub_one_eq_mod]
  omega
theorem low_or (x y : BitVec 64) : (x ||| y).setWidth 32 = x.setWidth 32 ||| y.setWidth 32 := by
  simp [BitVec.setWidth_or]
theorem low_shift (x : BitVec 64) (k : Nat) : (x <<< k).setWidth 32 = x.setWidth 32 <<< k := by
  ext i hi
  simp [BitVec.getElem_setWidth]
theorem low_zext (b : Byte) : (b.zeroExtend 64).setWidth 32 = b.zeroExtend 32 := by
  ext i hi
  simp [BitVec.getElem_setWidth]
theorem count_width (n : Nat) : (BitVec.ofNat 64 n).setWidth 32 = BitVec.ofNat 32 n := by
  apply BitVec.eq_of_toNat_eq
  simp
theorem count_step (t n : Nat) : BitVec.ofNat 32 (t + n) = BitVec.ofNat 32 t + BitVec.ofNat 32 n := by
  simp [BitVec.ofNat_add]
theorem unit_laws_32 (x : BitVec 32) : x + 0 = x ∧ x - 0 = x ∧ (x ||| 0) = x ∧ (x ^^^ 0) = x ∧ x <<< 0 = x ∧ x >>> 0 = x ∧ x.sshiftRight 0 = x ∧ 0 + x = x ∧ (0 ||| x) = x ∧ (0 ^^^ x) = x := by
  simp
theorem unit_laws_64 (x : BitVec 64) : x + 0 = x ∧ x - 0 = x ∧ (x ||| 0) = x ∧ (x ^^^ 0) = x ∧ x <<< 0 = x ∧ x >>> 0 = x ∧ x.sshiftRight 0 = x ∧ 0 + x = x ∧ (0 ||| x) = x ∧ (0 ^^^ x) = x := by
  simp
theorem widening_differs : (0x80000000 : BitVec 32).signExtend 64 ≠ (0x80000000 : BitVec 32).zeroExtend 64 := by
  decide

/-! The word forms of the released instructions are the model's functions. -/
theorem rotation (h : Word) :
    ((h <<< 13) ||| (h >>> 19)) = h.rotateLeft 13 := rfl
theorem load_shape (b0 b1 b2 b3 : Byte) :
    ((((b0.zeroExtend 32) ||| ((b1.zeroExtend 32) <<< 8)) ||| ((b2.zeroExtend 32) <<< 16)) ||| ((b3.zeroExtend 32) <<< 24)) = le32 b0 b1 b2 b3 := rfl
theorem round_shape (acc w : Word) :
    ((((acc + (w * (0x85ebca77 : BitVec 32))) <<< 13) ||| ((acc + (w * (0x85ebca77 : BitVec 32))) >>> 19)) * (0x9e3779b1 : BitVec 32)) = round acc w := rfl
theorem stripe_shape (l : Lanes) (b0 b1 b2 b3 b4 b5 b6 b7 b8 b9 b10 b11 b12 b13 b14 b15 : Byte) :
    stripe l [b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11, b12, b13, b14, b15] = ⟨round l.a (le32 b0 b1 b2 b3), round l.b (le32 b4 b5 b6 b7), round l.c (le32 b8 b9 b10 b11), round l.d (le32 b12 b13 b14 b15)⟩ := rfl
theorem seeded_shape (seed : Word) :
    (⟨((seed + (0x9e3779b1 : BitVec 32)) + (0x85ebca77 : BitVec 32)), (seed + (0x85ebca77 : BitVec 32)), seed, (seed - (0x9e3779b1 : BitVec 32))⟩ : Lanes) = seeded seed := rfl
theorem converge_shape (a b c d : Word) :
    (((((a <<< 1) ||| (a >>> 31)) + ((b <<< 7) ||| (b >>> 25))) + ((c <<< 12) ||| (c >>> 20))) + ((d <<< 18) ||| (d >>> 14))) = converge ⟨a, b, c, d⟩ := rfl
theorem unfolded_shape (seed : Word) :
    (seed + (0x165667b1 : BitVec 32)) = seed + P5 := rfl
theorem tail_word_shape (h : Word) (b0 b1 b2 b3 : Byte) :
    ((((h + (((((b0.zeroExtend 32) ||| ((b1.zeroExtend 32) <<< 8)) ||| ((b2.zeroExtend 32) <<< 16)) ||| ((b3.zeroExtend 32) <<< 24)) * (0xc2b2ae3d : BitVec 32))) <<< 17) ||| ((h + (((((b0.zeroExtend 32) ||| ((b1.zeroExtend 32) <<< 8)) ||| ((b2.zeroExtend 32) <<< 16)) ||| ((b3.zeroExtend 32) <<< 24)) * (0xc2b2ae3d : BitVec 32))) >>> 15)) * (0x27d4eb2f : BitVec 32)) = tailWord h b0 b1 b2 b3 := rfl
theorem tail_byte_shape (h : Word) (b0 : Byte) :
    ((((h + ((b0.zeroExtend 32) * (0x165667b1 : BitVec 32))) <<< 11) ||| ((h + ((b0.zeroExtend 32) * (0x165667b1 : BitVec 32))) >>> 21)) * (0x9e3779b1 : BitVec 32)) = tailByte h b0 := rfl
theorem avalanche_shape (h : Word) :
    (((((h ^^^ (h >>> 15)) * (0x85ebca77 : BitVec 32)) ^^^ (((h ^^^ (h >>> 15)) * (0x85ebca77 : BitVec 32)) >>> 13)) * (0xc2b2ae3d : BitVec 32)) ^^^ (((((h ^^^ (h >>> 15)) * (0x85ebca77 : BitVec 32)) ^^^ (((h ^^^ (h >>> 15)) * (0x85ebca77 : BitVec 32)) >>> 13)) * (0xc2b2ae3d : BitVec 32)) >>> 16)) = avalanche h := rfl
theorem consume_shape_0 (h : Word) :
    consume h [] = h := rfl
theorem consume_shape_1 (h : Word) (t0 : Byte) :
    consume h [t0] = (tailByte h t0) := rfl
theorem consume_shape_2 (h : Word) (t0 t1 : Byte) :
    consume h [t0, t1] = (tailByte (tailByte h t0) t1) := rfl
theorem consume_shape_3 (h : Word) (t0 t1 t2 : Byte) :
    consume h [t0, t1, t2] = (tailByte (tailByte (tailByte h t0) t1) t2) := rfl
theorem consume_shape_4 (h : Word) (t0 t1 t2 t3 : Byte) :
    consume h [t0, t1, t2, t3] = (tailWord h t0 t1 t2 t3) := rfl
theorem consume_shape_5 (h : Word) (t0 t1 t2 t3 t4 : Byte) :
    consume h [t0, t1, t2, t3, t4] = (tailByte (tailWord h t0 t1 t2 t3) t4) := rfl
theorem consume_shape_6 (h : Word) (t0 t1 t2 t3 t4 t5 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5] = (tailByte (tailByte (tailWord h t0 t1 t2 t3) t4) t5) := rfl
theorem consume_shape_7 (h : Word) (t0 t1 t2 t3 t4 t5 t6 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6] = (tailByte (tailByte (tailByte (tailWord h t0 t1 t2 t3) t4) t5) t6) := rfl
theorem consume_shape_8 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7] = (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) := rfl
theorem consume_shape_9 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8] = (tailByte (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8) := rfl
theorem consume_shape_10 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9] = (tailByte (tailByte (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8) t9) := rfl
theorem consume_shape_11 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 t10 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10] = (tailByte (tailByte (tailByte (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8) t9) t10) := rfl
theorem consume_shape_12 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 t10 t11 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11] = (tailWord (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8 t9 t10 t11) := rfl
theorem consume_shape_13 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 t10 t11 t12 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12] = (tailByte (tailWord (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8 t9 t10 t11) t12) := rfl
theorem consume_shape_14 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 t10 t11 t12 t13 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12, t13] = (tailByte (tailByte (tailWord (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8 t9 t10 t11) t12) t13) := rfl
theorem consume_shape_15 (h : Word) (t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 t10 t11 t12 t13 t14 : Byte) :
    consume h [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12, t13, t14] = (tailByte (tailByte (tailByte (tailWord (tailWord (tailWord h t0 t1 t2 t3) t4 t5 t6 t7) t8 t9 t10 t11) t12) t13) t14) := rfl
theorem stripes_shape_16 (l : Lanes) (x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 x14 x15 : Byte) :
    stripes l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15] = ((stripe l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15]), []) := by
  simp [stripes]
theorem stripes_shape_17 (l : Lanes) (x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 x14 x15 x16 : Byte) :
    stripes l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15, x16] = ((stripe l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15]), [x16]) := by
  simp [stripes]
theorem stripes_shape_32 (l : Lanes) (x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 x14 x15 x16 x17 x18 x19 x20 x21 x22 x23 x24 x25 x26 x27 x28 x29 x30 x31 : Byte) :
    stripes l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15, x16, x17, x18, x19, x20, x21, x22, x23, x24, x25, x26, x27, x28, x29, x30, x31] = ((stripe (stripe l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15]) [x16, x17, x18, x19, x20, x21, x22, x23, x24, x25, x26, x27, x28, x29, x30, x31]), []) := by
  simp [stripes]
theorem stripes_shape_33 (l : Lanes) (x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11 x12 x13 x14 x15 x16 x17 x18 x19 x20 x21 x22 x23 x24 x25 x26 x27 x28 x29 x30 x31 x32 : Byte) :
    stripes l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15, x16, x17, x18, x19, x20, x21, x22, x23, x24, x25, x26, x27, x28, x29, x30, x31, x32] = ((stripe (stripe l [x0, x1, x2, x3, x4, x5, x6, x7, x8, x9, x10, x11, x12, x13, x14, x15]) [x16, x17, x18, x19, x20, x21, x22, x23, x24, x25, x26, x27, x28, x29, x30, x31]), [x32]) := by
  simp [stripes]

/-! What each read of the model computes on an explicit state. -/
theorem lane_read (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (tail : List Byte) :
    laneValue ⟨seed, ⟨l, f, tail⟩, total⟩ = avalanche (consume ((if f then converge l else l.c + P5) + BitVec.ofNat 32 total) tail) := rfl
theorem flag_read (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (tail : List Byte) :
    value ⟨seed, ⟨l, f, tail⟩, total⟩ = avalanche (consume ((if f then converge l else seed + P5) + BitVec.ofNat 32 total) tail) := rfl
theorem total_read (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (tail : List Byte) :
    totalValue ⟨seed, ⟨l, f, tail⟩, total⟩ = avalanche (consume ((if 16 ≤ total then converge l else seed + P5) + BitVec.ofNat 32 total) tail) := rfl
theorem length_read (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (tail : List Byte) :
    lengthValue ⟨seed, ⟨l, f, tail⟩, total⟩ = avalanche (consume ((if BitVec.slt 16 (BitVec.ofNat 32 total) then converge l else l.c + P5) + BitVec.ofNat 32 total) tail) := rfl

end StripeWords
