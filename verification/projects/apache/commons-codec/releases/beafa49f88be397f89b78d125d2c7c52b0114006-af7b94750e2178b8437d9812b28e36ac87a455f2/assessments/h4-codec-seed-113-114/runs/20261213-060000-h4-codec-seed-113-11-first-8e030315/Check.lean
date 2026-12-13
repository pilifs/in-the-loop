import Seed128

namespace AttemptCheck
open Seed128

/-- Attempt-local entry wrapper for Commons Codec Seed128 (same basename Check.lean as H3). -/
def sampleSeed : BitVec 32 := (0xffffffff : BitVec 32)

theorem sampleSeedBoundary :
    output [] (0, 0) 0 (sampleSeed.signExtend 64) = output [] (0, 0) 0 (sampleSeed.zeroExtend 64) ↔
    sampleSeed.msb = false :=
  signed_seed_boundary [] (0, 0) 0 sampleSeed
end AttemptCheck
