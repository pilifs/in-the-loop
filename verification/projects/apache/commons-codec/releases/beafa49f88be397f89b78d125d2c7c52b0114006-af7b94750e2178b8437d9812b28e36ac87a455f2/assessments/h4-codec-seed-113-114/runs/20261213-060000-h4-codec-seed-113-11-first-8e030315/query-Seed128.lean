import Inspect
import Seed128
open Seed128
open Function
#registered_theorem Seed128.step_inj : (∀ (k : Pair), Injective (fun s => step s k))
#registered_theorem Seed128.avalanche_inj : (Injective avalanche)
#registered_theorem Seed128.output_inj : (∀ (ks : List Pair) (tail : Pair) (length : W), Injective (output ks tail length))
#registered_theorem Seed128.signed_seed_boundary : (∀ (ks : List Pair) (tail : Pair) (length : W) (seed : BitVec 32), output ks tail length (seed.signExtend 64) = output ks tail length (seed.zeroExtend 64) ↔ seed.msb = false)
