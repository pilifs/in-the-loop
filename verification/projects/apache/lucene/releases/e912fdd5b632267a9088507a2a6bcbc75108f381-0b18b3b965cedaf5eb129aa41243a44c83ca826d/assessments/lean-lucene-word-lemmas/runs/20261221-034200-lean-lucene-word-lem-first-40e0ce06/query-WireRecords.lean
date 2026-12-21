import Inspect
import WireRecords
open WireRecords
universe u_1 u_2
#registered_theorem WireRecords.fourCompositions : (∀ (v : BitVec 32), readBig (big v) = v ∧ readLittle (little v) = v ∧ readBig (little v) = reverseWord v ∧ readLittle (big v) = reverseWord v)
#registered_theorem WireRecords.compatible : (∀ (v : BitVec 32), reverseWord v = v ↔ (big v).b0 = (big v).b3 ∧ (big v).b1 = (big v).b2)
#registered_theorem WireRecords.palindromeBijection : (∀ (high : BitVec 16) (v : BitVec 32), (palindrome high).extractLsb' 16 16 = high ∧ reverseWord (palindrome high) = palindrome high ∧ (reverseWord v = v → palindrome (v.extractLsb' 16 16) = v))
#registered_theorem WireRecords.wrongIdentity : (reverseWord (0x01020304 : BitVec 32) ≠ 0x01020304)
#registered_theorem WireRecords.finiteRecords : (∀ {α : Type u_1} {β : Type u_2} (write : α → List UInt8) (read : List UInt8 → Option (β × List UInt8)) (transform : α → β) (_record : ∀ v tail, read (write v ++ tail) = some (transform v, tail)) (xs : List α) (suffix : List UInt8), readN read xs.length (xs.flatMap write ++ suffix) = some (xs.map transform, suffix))
