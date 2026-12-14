import Inspect
import StripeStream
open StripeStream
#registered_theorem StripeStream.fold_stripes : (∀ (xs : List Byte) (l : Lanes) (f : Bool), xs.foldl push ⟨l, f, []⟩ = ⟨(stripes l xs).1, f || decide (16 ≤ xs.length), (stripes l xs).2⟩)
#registered_theorem StripeStream.update_scan : (∀ (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (t xs : List Byte), t.length < 16 → update ⟨seed, ⟨l, f, t⟩, total⟩ xs = ⟨seed, ⟨(stripes l (t ++ xs)).1, f || decide (16 ≤ (t ++ xs).length), (stripes l (t ++ xs)).2⟩, total + xs.length⟩)
#registered_theorem StripeStream.all_partitions : (∀ (s : State) (parts : List (List Byte)), parts.foldl update s = update s parts.flatten)
#registered_theorem StripeStream.stream_digest : (∀ (parts : List (List Byte)) (seed : Word), value (parts.foldl update (start seed)) = oneShot parts.flatten seed)
#registered_theorem StripeStream.reset_digest : (∀ (before : State) (parts : List (List Byte)), value (parts.foldl update (reset before)) = oneShot parts.flatten before.seed)
#registered_theorem StripeStream.folded_iff_length : (∀ (xs : List Byte) (seed : Word), (update (start seed) xs).core.folded = decide (16 ≤ xs.length) ∧ (update (start seed) xs).total = xs.length)
#registered_theorem StripeStream.lane_digest : (∀ (parts : List (List Byte)) (seed : Word), laneValue (parts.foldl update (start seed)) = oneShot parts.flatten seed)
#registered_theorem StripeStream.total_digest : (∀ (parts : List (List Byte)) (seed : Word), totalValue (parts.foldl update (start seed)) = oneShot parts.flatten seed)
#registered_theorem StripeStream.length_test_digest : (∀ (parts : List (List Byte)) (seed : Word), parts.flatten.length ≠ 16 → parts.flatten.length < 2 ^ 31 → lengthValue (parts.foldl update (start seed)) = oneShot parts.flatten seed)
#registered_theorem StripeStream.empty_vector : (oneShot [] 0 = 0x02cc5d05)
#registered_theorem StripeStream.boundary_vector : (oneShot (payload 16) 0 = 0xf4379fd5 ∧ lengthValue (update (start 0) (payload 16)) = 0x7e130e81)
#registered_theorem StripeStream.neighbour_vectors : (oneShot (payload 15) 0 = 0xd42dac75 ∧ oneShot (payload 17) 0 = 0x7b6fd715)
