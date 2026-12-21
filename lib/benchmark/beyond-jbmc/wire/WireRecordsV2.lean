import WordLemmas

namespace WireRecords

structure FourBytes where
  b0 : BitVec 8
  b1 : BitVec 8
  b2 : BitVec 8
  b3 : BitVec 8

def big (v : BitVec 32) : FourBytes :=
  ⟨v.extractLsb' 24 8, v.extractLsb' 16 8, v.extractLsb' 8 8, v.extractLsb' 0 8⟩
def little (v : BitVec 32) : FourBytes :=
  ⟨v.extractLsb' 0 8, v.extractLsb' 8 8, v.extractLsb' 16 8, v.extractLsb' 24 8⟩
def readBig (b : FourBytes) : BitVec 32 := b.b0 ++ b.b1 ++ b.b2 ++ b.b3
def readLittle (b : FourBytes) : BitVec 32 := b.b3 ++ b.b2 ++ b.b1 ++ b.b0
def reverseWord (v : BitVec 32) : BitVec 32 := readBig (little v)

theorem fourCompositions (v : BitVec 32) :
    readBig (big v) = v ∧ readLittle (little v) = v ∧
    readBig (little v) = reverseWord v ∧ readLittle (big v) = reverseWord v := by
  refine ⟨WordLemmas.rejoin_bytes32 v, WordLemmas.rejoin_bytes32 v, rfl, rfl⟩

theorem compatible (v : BitVec 32) : reverseWord v = v ↔
    (big v).b0 = (big v).b3 ∧ (big v).b1 = (big v).b2 := by
  conv => lhs; rhs; rw [← WordLemmas.rejoin_bytes32 v]
  unfold reverseWord readBig little big
  simp only [WordLemmas.concat4_bytes_eq_iff]
  constructor
  · rintro ⟨h0, h1, _, _⟩
    exact ⟨h0.symm, h1.symm⟩
  · rintro ⟨h0, h1⟩
    exact ⟨h0.symm, h1.symm, h1, h0⟩

def palindrome (high : BitVec 16) : BitVec 32 :=
  high ++ high.extractLsb' 0 8 ++ high.extractLsb' 8 8

theorem palindromeBijection (high : BitVec 16) (v : BitVec 32) :
    (palindrome high).extractLsb' 16 16 = high ∧
    reverseWord (palindrome high) = palindrome high ∧
    (reverseWord v = v → palindrome (v.extractLsb' 16 16) = v) := by
  refine ⟨?_, ?_, ?_⟩
  · unfold palindrome
    exact WordLemmas.extract_high_half high (high.extractLsb' 0 8) (high.extractLsb' 8 8)
  · have hp : palindrome high =
        high.extractLsb' 8 8 ++ high.extractLsb' 0 8 ++ high.extractLsb' 0 8 ++ high.extractLsb' 8 8 :=
      WordLemmas.split_high_half high (high.extractLsb' 0 8) (high.extractLsb' 8 8)
    rw [hp]
    unfold reverseWord readBig little
    simp only [WordLemmas.extract_byte0_of_bytes, WordLemmas.extract_byte1_of_bytes,
      WordLemmas.extract_byte2_of_bytes, WordLemmas.extract_byte3_of_bytes]
  · intro hrev
    have ⟨h03, h12⟩ := (compatible v).mp hrev
    unfold big at h03 h12
    dsimp at h03 h12
    unfold palindrome
    rw [WordLemmas.split_high_half, WordLemmas.high_half_byte1, WordLemmas.high_half_byte0]
    have hlow : v.extractLsb' 16 8 = v.extractLsb' 8 8 := h12
    have hlow0 : v.extractLsb' 24 8 = v.extractLsb' 0 8 := h03
    conv => lhs; arg 1; arg 2; rw [hlow]
    conv => lhs; arg 2; rw [hlow0]
    exact WordLemmas.rejoin_bytes32 v

theorem wrongIdentity : reverseWord (0x01020304 : BitVec 32) ≠ 0x01020304 := by decide

def readN (read : List UInt8 → Option (α × List UInt8)) :
    Nat → List UInt8 → Option (List α × List UInt8)
  | 0, bytes => some ([], bytes)
  | n+1, bytes => do
      let (x, rest) ← read bytes
      let (xs, suffix) ← readN read n rest
      return (x :: xs, suffix)

theorem finiteRecords (write : α → List UInt8) (read : List UInt8 → Option (β × List UInt8))
    (transform : α → β)
    (record : ∀ v tail, read (write v ++ tail) = some (transform v, tail))
    (xs : List α) (suffix : List UInt8) :
    readN read xs.length (xs.flatMap write ++ suffix) = some (xs.map transform, suffix) := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [readN, List.append_assoc, record, ih]

#print axioms fourCompositions
#print axioms compatible
#print axioms palindromeBijection
#print axioms wrongIdentity
#print axioms finiteRecords
end WireRecords
