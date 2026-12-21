import Inspect
import StreamHash
open StreamHash
#registered_theorem StreamHash.fold_blocks : (∀ (xs : List Byte) (h : Word), xs.foldl push ⟨h,.zero⟩ = blocks h xs)
#registered_theorem StreamHash.all_partitions : (∀ (s : State) (parts : List (List Byte)), parts.foldl add s = add s parts.flatten)
#registered_theorem StreamHash.arbitrary_stream : (∀ (parts : List (List Byte)) (seed : Word), endValue (parts.foldl add (start seed)) = oneShot parts.flatten seed)
#registered_theorem StreamHash.reset_stream : (∀ (before : State) (parts : List (List Byte)) (seed : Word), endValue (parts.foldl add (reset before seed)) = oneShot parts.flatten seed)
#registered_theorem StreamHash.empty_negative_byte : (oneShot [0xff] 0 = 0xfd6cf10d)
