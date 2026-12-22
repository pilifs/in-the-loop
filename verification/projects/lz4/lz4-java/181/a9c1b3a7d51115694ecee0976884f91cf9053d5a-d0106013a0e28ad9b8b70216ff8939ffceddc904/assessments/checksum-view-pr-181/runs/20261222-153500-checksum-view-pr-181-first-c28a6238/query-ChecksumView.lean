import Inspect
import ChecksumView
open StripeStream
open ChecksumView
#registered_theorem ChecksumView.view32_widening : (∀ (h : Word), (h.signExtend 64) &&& (0x00000000ffffffff : BitVec 64) = h.zeroExtend 64)
#registered_theorem ChecksumView.low_sext32 : (∀ (x : Word), (x.signExtend 64).setWidth 32 = x)
#registered_theorem ChecksumView.mask28_widening : (∀ (h : Word), (h.signExtend 64) &&& (0x000000000fffffff : BitVec 64) = (h &&& (0x0fffffff : Word)).zeroExtend 64)
#registered_theorem ChecksumView.view32_digest : (∀ (parts : List (List Byte)) (seed : Word), view32 (parts.foldl update (start seed)) = (oneShot parts.flatten seed).zeroExtend 64)
#registered_theorem ChecksumView.view28_digest : (∀ (parts : List (List Byte)) (seed : Word), view28 (parts.foldl update (start seed)) = ((oneShot parts.flatten seed) &&& (0x0fffffff : Word)).zeroExtend 64)
#registered_theorem ChecksumView.high_nibble_preserved_iff : (∀ (h : Word), ((h.signExtend 64) &&& (0x000000000fffffff : BitVec 64) = h.zeroExtend 64) ↔ h >>> 28 = 0)
#registered_theorem ChecksumView.update_int_low_byte : (∀ (s : State) (arg : Word), updateByte s arg = update s [(arg &&& (0x000000ff : Word)).setWidth 8])
#registered_theorem ChecksumView.view_reset_digest : (∀ (before : State) (parts : List (List Byte)), view32 (parts.foldl update (reset before)) = (oneShot parts.flatten before.seed).zeroExtend 64 ∧ view28 (parts.foldl update (reset before)) = ((oneShot parts.flatten before.seed) &&& (0x0fffffff : Word)).zeroExtend 64)
#registered_theorem ChecksumView.vector_seed0_byte00 : (oneShot [0x00] 0 = 0xcf65b03e ∧ view28 (update (start 0) [0x00]) = 0x000000000f65b03e ∧ view32 (update (start 0) [0x00]) = 0x00000000cf65b03e)
#registered_theorem ChecksumView.vector_seed0_byte07 : (oneShot [0x07] 0 = 0x002e0d32 ∧ view28 (update (start 0) [0x07]) = 0x00000000002e0d32 ∧ view32 (update (start 0) [0x07]) = 0x00000000002e0d32)
