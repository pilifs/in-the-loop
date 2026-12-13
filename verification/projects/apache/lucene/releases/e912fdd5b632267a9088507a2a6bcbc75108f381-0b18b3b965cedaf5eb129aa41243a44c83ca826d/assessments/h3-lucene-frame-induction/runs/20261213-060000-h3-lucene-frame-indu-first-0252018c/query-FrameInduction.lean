import Inspect
import FrameInduction
open FrameInduction
#registered_theorem FrameInduction.full_word : (∀ (v : Word), value (groups v) = v)
#registered_theorem FrameInduction.parse_suffix : (∀ (g : Groups) (t : List Byte), parse (varBytes g ++ t) = some (g, t))
#registered_theorem FrameInduction.word_suffix : (∀ (w r : Bool) (v : Word) (t : List Byte), wordRead r (wordBytes w v ++ t) = some (if w = r then v else reverseWord v, t))
#registered_theorem FrameInduction.record_suffix : (∀ (w r ordering : Bool) (entry : Entry) (tail : List Byte), readEntry r ordering (emit w ordering entry ++ tail) = some (change w r entry, tail))
#registered_theorem FrameInduction.entire_sequence : (∀ (w r ordering : Bool) (xs : List Entry) (tail : List Byte), consume r ordering xs.length (xs.flatMap (emit w ordering) ++ tail) = some (xs.map (change w r), tail))
#registered_theorem FrameInduction.record_progress : (∀ (w ordering : Bool) (e : Entry), 5 ≤ (emit w ordering e).length ∧ (emit w ordering e).length ≤ 9)
#registered_theorem FrameInduction.prefix_capacity : (∀ (w ordering : Bool) (pre rest : List Entry) (pos cap : Nat), pos + ((pre ++ rest).flatMap (emit w ordering)).length ≤ cap → cap ≤ 2147483647 → pos + (pre.flatMap (emit w ordering)).length ≤ cap ∧ pos + (pre.flatMap (emit w ordering)).length ≤ 2147483647)
