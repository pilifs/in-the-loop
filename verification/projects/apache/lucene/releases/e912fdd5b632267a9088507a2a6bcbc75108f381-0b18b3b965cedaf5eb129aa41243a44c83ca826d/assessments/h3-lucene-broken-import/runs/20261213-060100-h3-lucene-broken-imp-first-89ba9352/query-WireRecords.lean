import Inspect
import WireRecords
open WireRecords
universe u_1 u_2
#registered_theorem WireRecords.fourCompositions : (∀ (w : BitVec 32), oldRead (oldWrite w) = w ∧ newRead (newWrite w) = w ∧ newRead (oldWrite w) = reverseWord w ∧ oldRead (newWrite w) = reverseWord w)
#registered_theorem WireRecords.compatible : (∀ (w : BitVec 32), newRead (oldWrite w) = w ↔ isPalindrome w)
#registered_theorem WireRecords.palindromeBijection : (∀ (w : BitVec 32), isPalindrome w ↔ ∃ b0 b1 : BitVec 8, w = pack b0 b1 b1 b0)
#registered_theorem WireRecords.wrongIdentity : (reverseWord (0x01020304#32) ≠ 0x01020304#32)
#registered_theorem WireRecords.finiteRecords : (∀ {α : Type u_1} {β : Type u_2} (encode : α → List β) (decode : List β → Option (α × List β)) (step : ∀ (x : α) (rest : List β), decode (encode x ++ rest) = some (x, rest)) (xs : List α), decodeAll decode (xs.flatMap encode) = some xs)
