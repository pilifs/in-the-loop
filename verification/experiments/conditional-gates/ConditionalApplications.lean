import CycleEncoding
import CycleGraphEquiv
import GateClauseEquiv
import ConditionalGates

/-!
# Concrete `Blaster` Applications and Semantic-Witness Controls for `ConditionalGates` (Q202)

Applies the reusable `ConditionalGates` theorems (`conditional_graph_clauses_characterize`,
`assumed_clauses_characterize_remaining_inputs`, `ite_and_gate_folding_preserves_semantics`, and
`reorder_and_renaming_preserve_semantics`) inside the Lean 4.36.0 kernel under `foundational-v1`
(zero `bv_decide`, `native_decide`, or `sorry`) to two genuinely different non-cycle conditional
gate graphs emitted by the actual Rust `Blaster` Boolean route (`lib/src/bmc/bits.rs`):

1. **`condUpdate32Graph` (`captures/cond-update-32.{json,dimacs}`)**:
   - 32-bit conditional arithmetic update (`if (en == 1 && freeze == 0) then x + delta else x`)
     over `66` input bits (`2^66` input valuations) with noncontiguous solver variable IDs
     (`[3..34, 37..68, 2, 35]`, separated by gate `36 = and(2, -35)`), `190` gates (`95` `and`,
     `63` `xor`, `32` live `ite`), `32` output bits, signed guard vector `[+2, -35, +34]`, and
     `666` emitted DIMACS clauses (`SHA-256: 6ce4db20...`).

2. **`negGuardSelect16Graph` (`captures/neg-guard-select-16.{json,dimacs}`)**:
   - 16-bit conditional selection with a negated selector (`-20 = -and(18, -19)`) and shared
     subexpressions (`shared = (a ^^^ b) &&& mask` feeding both `a ^^^ shared` and
     `shared ||| ~~~mask`) over `50` input bits (`2^50` input valuations) across three
     noncontiguous variable ranges (`[2..17, 21..36, 53..68, 18, 19]`, interleaved with gates `20`
     and `37..52`), `81` gates (`33` `and`, `32` `xor`, `16` live `ite`), signed negative operands
     to `and` and `ite`, `16` output bits, signed guard vector `[-20, -36]`, and `292` emitted
     DIMACS clauses (`SHA-256: 05d30252...`).

3. **Real-instance semantic-witness controls**:
   - `control_swapped_arm_and_wrong_polarity`: swapped `ITE` arms on `condUpdate32Graph` and
     flipped selector polarity (`+20` vs `-20`) on `negGuardSelect16Graph`, each with an explicit
     semantic disagreement witness.
   - `control_weakened_ite_and_stronger_clause`: 292-clause weakened `ITE` definition on
     `negGuardSelect16Graph` preserving all `2^50` intended valuations while admitting an
     inconsistent visible 16-bit output, and 666-clause strengthened `ITE` clause on
     `condUpdate32Graph` excluding an intended input across all valuations.
   - `control_harmless_reorder_and_sparse_renaming`: clause/literal reversal preserving all
     valuations, and non-monotone noncontiguous gap renaming (`sparseGapRename`) preserving
     `validConditionalGraph 50 16` and universal `2^50` output semantics.
-/

namespace ConditionalApplications

open CycleEncoding GateClauseEquiv ConditionalGates
open CycleGraphEquiv (IdxTrie)

set_option maxRecDepth 32768
set_option maxHeartbeats 800000

/-! ## 1. Captured `Blaster` conditional gate graphs -/

-- BEGIN CAPTURED COND_UPDATE_32 GRAPH
def condUpdate32Graph : ConditionalGraph :=
  { inputVars := [(.xI .xH), (.xO (.xO .xH)), (.xI (.xO .xH)), (.xO (.xI .xH)), (.xI (.xI .xH)), (.xO (.xO (.xO .xH))), (.xI (.xO (.xO .xH))), (.xO (.xI (.xO .xH))), (.xI (.xI (.xO .xH))), (.xO (.xO (.xI .xH))), (.xI (.xO (.xI .xH))), (.xO (.xI (.xI .xH))), (.xI (.xI (.xI .xH))), (.xO (.xO (.xO (.xO .xH)))), (.xI (.xO (.xO (.xO .xH)))), (.xO (.xI (.xO (.xO .xH)))), (.xI (.xI (.xO (.xO .xH)))), (.xO (.xO (.xI (.xO .xH)))), (.xI (.xO (.xI (.xO .xH)))), (.xO (.xI (.xI (.xO .xH)))), (.xI (.xI (.xI (.xO .xH)))), (.xO (.xO (.xO (.xI .xH)))), (.xI (.xO (.xO (.xI .xH)))), (.xO (.xI (.xO (.xI .xH)))), (.xI (.xI (.xO (.xI .xH)))), (.xO (.xO (.xI (.xI .xH)))), (.xI (.xO (.xI (.xI .xH)))), (.xO (.xI (.xI (.xI .xH)))), (.xI (.xI (.xI (.xI .xH)))), (.xO (.xO (.xO (.xO (.xO .xH))))), (.xI (.xO (.xO (.xO (.xO .xH))))), (.xO (.xI (.xO (.xO (.xO .xH))))), (.xI (.xO (.xI (.xO (.xO .xH))))), (.xO (.xI (.xI (.xO (.xO .xH))))), (.xI (.xI (.xI (.xO (.xO .xH))))), (.xO (.xO (.xO (.xI (.xO .xH))))), (.xI (.xO (.xO (.xI (.xO .xH))))), (.xO (.xI (.xO (.xI (.xO .xH))))), (.xI (.xI (.xO (.xI (.xO .xH))))), (.xO (.xO (.xI (.xI (.xO .xH))))), (.xI (.xO (.xI (.xI (.xO .xH))))), (.xO (.xI (.xI (.xI (.xO .xH))))), (.xI (.xI (.xI (.xI (.xO .xH))))), (.xO (.xO (.xO (.xO (.xI .xH))))), (.xI (.xO (.xO (.xO (.xI .xH))))), (.xO (.xI (.xO (.xO (.xI .xH))))), (.xI (.xI (.xO (.xO (.xI .xH))))), (.xO (.xO (.xI (.xO (.xI .xH))))), (.xI (.xO (.xI (.xO (.xI .xH))))), (.xO (.xI (.xI (.xO (.xI .xH))))), (.xI (.xI (.xI (.xO (.xI .xH))))), (.xO (.xO (.xO (.xI (.xI .xH))))), (.xI (.xO (.xO (.xI (.xI .xH))))), (.xO (.xI (.xO (.xI (.xI .xH))))), (.xI (.xI (.xO (.xI (.xI .xH))))), (.xO (.xO (.xI (.xI (.xI .xH))))), (.xI (.xO (.xI (.xI (.xI .xH))))), (.xO (.xI (.xI (.xI (.xI .xH))))), (.xI (.xI (.xI (.xI (.xI .xH))))), (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))), (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))), (.xO (.xI (.xO (.xO (.xO (.xO .xH)))))), (.xI (.xI (.xO (.xO (.xO (.xO .xH)))))), (.xO (.xO (.xI (.xO (.xO (.xO .xH)))))), (.xO .xH), (.xI (.xI (.xO (.xO (.xO .xH)))))]
    gates := [
    { var := (.xO (.xO (.xI (.xO (.xO .xH))))), op := .andGate (.pos (.xO .xH)) (.neg (.xI (.xI (.xO (.xO (.xO .xH)))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xO .xH)))))), op := .xorGate (.pos (.xI .xH)) (.pos (.xI (.xO (.xI (.xO (.xO .xH)))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xO .xH)))))), op := .andGate (.pos (.xI .xH)) (.pos (.xI (.xO (.xI (.xO (.xO .xH)))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xO .xH)))))), op := .xorGate (.pos (.xO (.xO .xH))) (.pos (.xO (.xI (.xI (.xO (.xO .xH)))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xO .xH)))))), op := .xorGate (.pos (.xO (.xI (.xI (.xO (.xO (.xO .xH))))))) (.pos (.xI (.xI (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xI (.xI (.xO (.xO (.xO .xH))))))) (.pos (.xO (.xI (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xO .xH))) (.pos (.xO (.xI (.xI (.xO (.xO .xH)))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.neg (.xI (.xO (.xO (.xI (.xO (.xO .xH))))))) (.neg (.xO (.xI (.xO (.xI (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xO .xH)))))), op := .xorGate (.pos (.xI (.xO .xH))) (.pos (.xI (.xI (.xI (.xO (.xO .xH)))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xO .xH)))))), op := .xorGate (.pos (.xI (.xI (.xO (.xI (.xO (.xO .xH))))))) (.pos (.xO (.xO (.xI (.xI (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xO (.xI (.xI (.xO (.xO .xH))))))) (.neg (.xI (.xI (.xO (.xI (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xO .xH))) (.pos (.xI (.xI (.xI (.xO (.xO .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xO .xH)))))), op := .andGate (.neg (.xO (.xI (.xI (.xI (.xO (.xO .xH))))))) (.neg (.xI (.xI (.xI (.xI (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xI .xH))) (.pos (.xO (.xO (.xO (.xI (.xO .xH)))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xO (.xO (.xO (.xI (.xO .xH))))))) (.pos (.xI (.xO (.xO (.xO (.xI (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xI (.xO (.xO (.xO (.xI (.xO .xH))))))) (.neg (.xO (.xO (.xO (.xO (.xI (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xO (.xI .xH))) (.pos (.xO (.xO (.xO (.xI (.xO .xH)))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xO .xH)))))), op := .andGate (.neg (.xI (.xI (.xO (.xO (.xI (.xO .xH))))))) (.neg (.xO (.xO (.xI (.xO (.xI (.xO .xH))))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI (.xI .xH))) (.pos (.xI (.xO (.xO (.xI (.xO .xH)))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI (.xO (.xI (.xO (.xI (.xO .xH))))))) (.pos (.xO (.xI (.xI (.xO (.xI (.xO .xH))))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xO .xH)))))), op := .andGate (.pos (.xO (.xI (.xI (.xO (.xI (.xO .xH))))))) (.neg (.xI (.xO (.xI (.xO (.xI (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xO .xH)))))), op := .andGate (.pos (.xI (.xI .xH))) (.pos (.xI (.xO (.xO (.xI (.xO .xH)))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xO .xH)))))), op := .andGate (.neg (.xO (.xO (.xO (.xI (.xI (.xO .xH))))))) (.neg (.xI (.xO (.xO (.xI (.xI (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xO (.xO .xH)))) (.pos (.xO (.xI (.xO (.xI (.xO .xH)))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xI (.xO (.xI (.xI (.xO .xH))))))) (.pos (.xI (.xI (.xO (.xI (.xI (.xO .xH))))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xO .xH)))))), op := .andGate (.pos (.xI (.xI (.xO (.xI (.xI (.xO .xH))))))) (.neg (.xO (.xI (.xO (.xI (.xI (.xO .xH))))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xO .xH)))))), op := .andGate (.pos (.xO (.xO (.xO .xH)))) (.pos (.xO (.xI (.xO (.xI (.xO .xH)))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xO .xH)))))), op := .andGate (.neg (.xI (.xO (.xI (.xI (.xI (.xO .xH))))))) (.neg (.xO (.xI (.xI (.xI (.xI (.xO .xH))))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xO (.xO .xH)))) (.pos (.xI (.xI (.xO (.xI (.xO .xH)))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xI (.xI (.xI (.xI (.xO .xH))))))) (.pos (.xO (.xO (.xO (.xO (.xO (.xI .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xI .xH)))))), op := .andGate (.pos (.xO (.xO (.xO (.xO (.xO (.xI .xH))))))) (.neg (.xI (.xI (.xI (.xI (.xI (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xI .xH)))))), op := .andGate (.pos (.xI (.xO (.xO .xH)))) (.pos (.xI (.xI (.xO (.xI (.xO .xH)))))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xI (.xO (.xO (.xO (.xI .xH))))))) (.neg (.xI (.xI (.xO (.xO (.xO (.xI .xH))))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xO (.xI (.xO .xH)))) (.pos (.xO (.xO (.xI (.xI (.xO .xH)))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xO (.xO (.xI (.xO (.xO (.xI .xH))))))) (.pos (.xI (.xO (.xI (.xO (.xO (.xI .xH))))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xI .xH)))))), op := .andGate (.pos (.xI (.xO (.xI (.xO (.xO (.xI .xH))))))) (.neg (.xO (.xO (.xI (.xO (.xO (.xI .xH))))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xI .xH)))))), op := .andGate (.pos (.xO (.xI (.xO .xH)))) (.pos (.xO (.xO (.xI (.xI (.xO .xH)))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xI (.xI (.xO (.xO (.xI .xH))))))) (.neg (.xO (.xO (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xI (.xO .xH)))) (.pos (.xI (.xO (.xI (.xI (.xO .xH)))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xO (.xO (.xI (.xO (.xI .xH))))))) (.pos (.xO (.xI (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.pos (.xO (.xI (.xO (.xI (.xO (.xI .xH))))))) (.neg (.xI (.xO (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.pos (.xI (.xI (.xO .xH)))) (.pos (.xI (.xO (.xI (.xI (.xO .xH)))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xO (.xI (.xI (.xO (.xI .xH))))))) (.neg (.xI (.xO (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xI .xH)))))), op := .xorGate (.pos (.xO (.xO (.xI .xH)))) (.pos (.xO (.xI (.xI (.xI (.xO .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xI .xH)))))), op := .xorGate (.pos (.xO (.xI (.xI (.xI (.xO (.xI .xH))))))) (.pos (.xI (.xI (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.pos (.xI (.xI (.xI (.xI (.xO (.xI .xH))))))) (.neg (.xO (.xI (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.pos (.xO (.xO (.xI .xH)))) (.pos (.xO (.xI (.xI (.xI (.xO .xH)))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.neg (.xI (.xO (.xO (.xO (.xI (.xI .xH))))))) (.neg (.xO (.xI (.xO (.xO (.xI (.xI .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xI .xH)))))), op := .xorGate (.pos (.xI (.xO (.xI .xH)))) (.pos (.xI (.xI (.xI (.xI (.xO .xH)))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xI .xH)))))), op := .xorGate (.pos (.xI (.xI (.xO (.xO (.xI (.xI .xH))))))) (.pos (.xO (.xO (.xI (.xO (.xI (.xI .xH))))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xI .xH)))))), op := .andGate (.pos (.xO (.xO (.xI (.xO (.xI (.xI .xH))))))) (.neg (.xI (.xI (.xO (.xO (.xI (.xI .xH))))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xI .xH)))))), op := .andGate (.pos (.xI (.xO (.xI .xH)))) (.pos (.xI (.xI (.xI (.xI (.xO .xH)))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xI .xH)))))), op := .andGate (.neg (.xO (.xI (.xI (.xO (.xI (.xI .xH))))))) (.neg (.xI (.xI (.xI (.xO (.xI (.xI .xH))))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xI .xH)))))), op := .xorGate (.pos (.xO (.xI (.xI .xH)))) (.pos (.xO (.xO (.xO (.xO (.xI .xH)))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xI .xH)))))), op := .xorGate (.pos (.xO (.xO (.xO (.xI (.xI (.xI .xH))))))) (.pos (.xI (.xO (.xO (.xI (.xI (.xI .xH))))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xI .xH)))))), op := .andGate (.pos (.xI (.xO (.xO (.xI (.xI (.xI .xH))))))) (.neg (.xO (.xO (.xO (.xI (.xI (.xI .xH))))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xI .xH)))))), op := .andGate (.pos (.xO (.xI (.xI .xH)))) (.pos (.xO (.xO (.xO (.xO (.xI .xH)))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xI .xH)))))), op := .andGate (.neg (.xI (.xI (.xO (.xI (.xI (.xI .xH))))))) (.neg (.xO (.xO (.xI (.xI (.xI (.xI .xH))))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xI .xH)))))), op := .xorGate (.pos (.xI (.xI (.xI .xH)))) (.pos (.xI (.xO (.xO (.xO (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xI .xH)))))), op := .xorGate (.pos (.xI (.xO (.xI (.xI (.xI (.xI .xH))))))) (.pos (.xO (.xI (.xI (.xI (.xI (.xI .xH))))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xI (.xI (.xI (.xI .xH))))))) (.neg (.xI (.xO (.xI (.xI (.xI (.xI .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xI .xH)))) (.pos (.xI (.xO (.xO (.xO (.xI .xH)))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .andGate (.neg (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))) (.neg (.xI (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xO (.xO .xH))))) (.pos (.xO (.xI (.xO (.xO (.xI .xH)))))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))), op := .xorGate (.pos (.xO (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))))) (.pos (.xI (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))))) (.neg (.xO (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xO (.xO (.xO .xH))))) (.pos (.xO (.xI (.xO (.xO (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xO (.xO .xH))))))), op := .andGate (.neg (.xI (.xO (.xI (.xO (.xO (.xO (.xO .xH)))))))) (.neg (.xO (.xI (.xI (.xO (.xO (.xO (.xO .xH)))))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xO (.xO .xH))))))), op := .xorGate (.pos (.xI (.xO (.xO (.xO .xH))))) (.pos (.xI (.xI (.xO (.xO (.xI .xH)))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xO (.xO .xH))))))), op := .xorGate (.pos (.xI (.xI (.xI (.xO (.xO (.xO (.xO .xH)))))))) (.pos (.xO (.xO (.xO (.xI (.xO (.xO (.xO .xH)))))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xO (.xO (.xI (.xO (.xO (.xO .xH)))))))) (.neg (.xI (.xI (.xI (.xO (.xO (.xO (.xO .xH)))))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xO (.xO (.xO .xH))))) (.pos (.xI (.xI (.xO (.xO (.xI .xH)))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xO (.xO .xH))))))), op := .andGate (.neg (.xO (.xI (.xO (.xI (.xO (.xO (.xO .xH)))))))) (.neg (.xI (.xI (.xO (.xI (.xO (.xO (.xO .xH)))))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xO (.xO .xH))))))), op := .xorGate (.pos (.xO (.xI (.xO (.xO .xH))))) (.pos (.xO (.xO (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xO (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xI (.xI (.xO (.xO (.xO .xH)))))))) (.pos (.xI (.xO (.xI (.xI (.xO (.xO (.xO .xH)))))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xO (.xI (.xI (.xO (.xO (.xO .xH)))))))) (.neg (.xO (.xO (.xI (.xI (.xO (.xO (.xO .xH)))))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xO (.xO .xH))))) (.pos (.xO (.xO (.xI (.xO (.xI .xH)))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xO (.xO .xH))))))), op := .andGate (.neg (.xI (.xI (.xI (.xI (.xO (.xO (.xO .xH)))))))) (.neg (.xO (.xO (.xO (.xO (.xI (.xO (.xO .xH)))))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xO (.xO .xH))))))), op := .xorGate (.pos (.xI (.xI (.xO (.xO .xH))))) (.pos (.xI (.xO (.xI (.xO (.xI .xH)))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xO (.xO .xH))))))), op := .xorGate (.pos (.xI (.xO (.xO (.xO (.xI (.xO (.xO .xH)))))))) (.pos (.xO (.xI (.xO (.xO (.xI (.xO (.xO .xH)))))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xO (.xO (.xI (.xO (.xO .xH)))))))) (.neg (.xI (.xO (.xO (.xO (.xI (.xO (.xO .xH)))))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xO (.xO .xH))))) (.pos (.xI (.xO (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xO (.xO .xH))))))), op := .andGate (.neg (.xO (.xO (.xI (.xO (.xI (.xO (.xO .xH)))))))) (.neg (.xI (.xO (.xI (.xO (.xI (.xO (.xO .xH)))))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xO (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xO (.xO .xH))))))), op := .xorGate (.pos (.xO (.xI (.xI (.xO (.xI (.xO (.xO .xH)))))))) (.pos (.xI (.xI (.xI (.xO (.xI (.xO (.xO .xH)))))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xI (.xO (.xI (.xO (.xO .xH)))))))) (.neg (.xO (.xI (.xI (.xO (.xI (.xO (.xO .xH)))))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xO (.xO .xH))))))), op := .andGate (.neg (.xI (.xO (.xO (.xI (.xI (.xO (.xO .xH)))))))) (.neg (.xO (.xI (.xO (.xI (.xI (.xO (.xO .xH)))))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xO (.xO .xH))))))), op := .xorGate (.pos (.xI (.xO (.xI (.xO .xH))))) (.pos (.xI (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xO (.xO .xH))))))), op := .xorGate (.pos (.xI (.xI (.xO (.xI (.xI (.xO (.xO .xH)))))))) (.pos (.xO (.xO (.xI (.xI (.xI (.xO (.xO .xH)))))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xO (.xO (.xI (.xI (.xI (.xO (.xO .xH)))))))) (.neg (.xI (.xI (.xO (.xI (.xI (.xO (.xO .xH)))))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xO (.xO .xH))))))), op := .andGate (.pos (.xI (.xO (.xI (.xO .xH))))) (.pos (.xI (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xI (.xO .xH))))))), op := .andGate (.neg (.xO (.xI (.xI (.xI (.xI (.xO (.xO .xH)))))))) (.neg (.xI (.xI (.xI (.xI (.xI (.xO (.xO .xH)))))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xI (.xI (.xO .xH))))) (.pos (.xO (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xO (.xO (.xO (.xI (.xO .xH)))))))) (.pos (.xI (.xO (.xO (.xO (.xO (.xI (.xO .xH)))))))) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xI (.xO .xH))))))), op := .andGate (.pos (.xI (.xO (.xO (.xO (.xO (.xI (.xO .xH)))))))) (.neg (.xO (.xO (.xO (.xO (.xO (.xI (.xO .xH)))))))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xI (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xI (.xO .xH))))) (.pos (.xO (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xI (.xO .xH))))))), op := .andGate (.neg (.xI (.xI (.xO (.xO (.xO (.xI (.xO .xH)))))))) (.neg (.xO (.xO (.xI (.xO (.xO (.xI (.xO .xH)))))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xI (.xO .xH))))))), op := .xorGate (.pos (.xI (.xI (.xI (.xO .xH))))) (.pos (.xI (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xI (.xO .xH))))))), op := .xorGate (.pos (.xI (.xO (.xI (.xO (.xO (.xI (.xO .xH)))))))) (.pos (.xO (.xI (.xI (.xO (.xO (.xI (.xO .xH)))))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xI (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xI (.xO (.xO (.xI (.xO .xH)))))))) (.neg (.xI (.xO (.xI (.xO (.xO (.xI (.xO .xH)))))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xI (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xI (.xO .xH))))) (.pos (.xI (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xI (.xO .xH))))))), op := .andGate (.neg (.xO (.xO (.xO (.xI (.xO (.xI (.xO .xH)))))))) (.neg (.xI (.xO (.xO (.xI (.xO (.xI (.xO .xH)))))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xO (.xI .xH))))) (.pos (.xO (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xI (.xO (.xI (.xO (.xI (.xO .xH)))))))) (.pos (.xI (.xI (.xO (.xI (.xO (.xI (.xO .xH)))))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xI (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xO (.xI (.xO (.xI (.xO .xH)))))))) (.neg (.xO (.xI (.xO (.xI (.xO (.xI (.xO .xH)))))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xI (.xO .xH))))))), op := .andGate (.pos (.xO (.xO (.xO (.xI .xH))))) (.pos (.xO (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xI (.xO .xH))))))), op := .andGate (.neg (.xI (.xO (.xI (.xI (.xO (.xI (.xO .xH)))))))) (.neg (.xO (.xI (.xI (.xI (.xO (.xI (.xO .xH)))))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xI (.xO (.xO (.xI .xH))))) (.pos (.xI (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xI (.xI (.xI (.xI (.xO (.xI (.xO .xH)))))))) (.pos (.xO (.xO (.xO (.xO (.xI (.xI (.xO .xH)))))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xI (.xO .xH))))))), op := .andGate (.pos (.xO (.xO (.xO (.xO (.xI (.xI (.xO .xH)))))))) (.neg (.xI (.xI (.xI (.xI (.xO (.xI (.xO .xH)))))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xI (.xO .xH))))))), op := .andGate (.pos (.xI (.xO (.xO (.xI .xH))))) (.pos (.xI (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xI (.xO .xH))))))), op := .andGate (.neg (.xO (.xI (.xO (.xO (.xI (.xI (.xO .xH)))))))) (.neg (.xI (.xI (.xO (.xO (.xI (.xI (.xO .xH)))))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xI (.xO (.xI .xH))))) (.pos (.xO (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xI (.xO (.xI (.xI (.xO .xH)))))))) (.pos (.xI (.xO (.xI (.xO (.xI (.xI (.xO .xH)))))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xI (.xO .xH))))))), op := .andGate (.pos (.xI (.xO (.xI (.xO (.xI (.xI (.xO .xH)))))))) (.neg (.xO (.xO (.xI (.xO (.xI (.xI (.xO .xH)))))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xI (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xO (.xI .xH))))) (.pos (.xO (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xI (.xO .xH))))))), op := .andGate (.neg (.xI (.xI (.xI (.xO (.xI (.xI (.xO .xH)))))))) (.neg (.xO (.xO (.xO (.xI (.xI (.xI (.xO .xH)))))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xI (.xI (.xO (.xI .xH))))) (.pos (.xI (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xI (.xO (.xO (.xI (.xI (.xI (.xO .xH)))))))) (.pos (.xO (.xI (.xO (.xI (.xI (.xI (.xO .xH)))))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xI (.xO .xH))))))), op := .andGate (.pos (.xO (.xI (.xO (.xI (.xI (.xI (.xO .xH)))))))) (.neg (.xI (.xO (.xO (.xI (.xI (.xI (.xO .xH)))))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xI (.xO .xH))))))), op := .andGate (.pos (.xI (.xI (.xO (.xI .xH))))) (.pos (.xI (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xI (.xO .xH))))))), op := .andGate (.neg (.xO (.xO (.xI (.xI (.xI (.xI (.xO .xH)))))))) (.neg (.xI (.xO (.xI (.xI (.xI (.xI (.xO .xH)))))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xI (.xO .xH))))))), op := .xorGate (.pos (.xO (.xO (.xI (.xI .xH))))) (.pos (.xO (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xI (.xI (.xI (.xI (.xI (.xO .xH)))))))) (.pos (.xI (.xI (.xI (.xI (.xI (.xI (.xO .xH)))))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xI (.xI (.xI (.xI (.xI (.xO .xH)))))))) (.neg (.xO (.xI (.xI (.xI (.xI (.xI (.xO .xH)))))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xO (.xI .xH))))))), op := .andGate (.pos (.xO (.xO (.xI (.xI .xH))))) (.pos (.xO (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xO (.xI .xH))))))), op := .andGate (.neg (.xI (.xO (.xO (.xO (.xO (.xO (.xI .xH)))))))) (.neg (.xO (.xI (.xO (.xO (.xO (.xO (.xI .xH)))))))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xI (.xO (.xI (.xI .xH))))) (.pos (.xI (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xI (.xI (.xO (.xO (.xO (.xO (.xI .xH)))))))) (.pos (.xO (.xO (.xI (.xO (.xO (.xO (.xI .xH)))))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xO (.xI .xH))))))), op := .andGate (.pos (.xO (.xO (.xI (.xO (.xO (.xO (.xI .xH)))))))) (.neg (.xI (.xI (.xO (.xO (.xO (.xO (.xI .xH)))))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xO (.xI (.xI .xH))))) (.pos (.xI (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xO (.xI .xH))))))), op := .andGate (.neg (.xO (.xI (.xI (.xO (.xO (.xO (.xI .xH)))))))) (.neg (.xI (.xI (.xI (.xO (.xO (.xO (.xI .xH)))))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xI (.xI (.xI .xH))))) (.pos (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xO (.xO (.xI (.xO (.xO (.xI .xH)))))))) (.pos (.xI (.xO (.xO (.xI (.xO (.xO (.xI .xH)))))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xO (.xO (.xI (.xO (.xO (.xI .xH)))))))) (.neg (.xO (.xO (.xO (.xI (.xO (.xO (.xI .xH)))))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xO (.xI .xH))))))), op := .andGate (.pos (.xO (.xI (.xI (.xI .xH))))) (.pos (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xO (.xI .xH))))))), op := .andGate (.neg (.xI (.xI (.xO (.xI (.xO (.xO (.xI .xH)))))))) (.neg (.xO (.xO (.xI (.xI (.xO (.xO (.xI .xH)))))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xI (.xI (.xI (.xI .xH))))) (.pos (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xO (.xI .xH))))))), op := .xorGate (.pos (.xI (.xO (.xI (.xI (.xO (.xO (.xI .xH)))))))) (.pos (.xO (.xI (.xI (.xI (.xO (.xO (.xI .xH)))))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xO (.xI (.xI (.xI (.xO (.xO (.xI .xH)))))))) (.neg (.xI (.xO (.xI (.xI (.xO (.xO (.xI .xH)))))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xI (.xI (.xI .xH))))) (.pos (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xO (.xI .xH))))))), op := .andGate (.neg (.xO (.xO (.xO (.xO (.xI (.xO (.xI .xH)))))))) (.neg (.xI (.xO (.xO (.xO (.xI (.xO (.xI .xH)))))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xO (.xO (.xO (.xO .xH)))))) (.pos (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xI (.xO (.xO (.xI (.xO (.xI .xH)))))))) (.pos (.xI (.xI (.xO (.xO (.xI (.xO (.xI .xH)))))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xI (.xO (.xO (.xI (.xO (.xI .xH)))))))) (.neg (.xO (.xI (.xO (.xO (.xI (.xO (.xI .xH)))))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xO (.xO (.xO (.xO (.xO .xH)))))) (.pos (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xO (.xI .xH))))))), op := .andGate (.neg (.xI (.xO (.xI (.xO (.xI (.xO (.xI .xH)))))))) (.neg (.xO (.xI (.xI (.xO (.xI (.xO (.xI .xH)))))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xO (.xI .xH))))))), op := .xorGate (.pos (.xI (.xO (.xO (.xO (.xO .xH)))))) (.pos (.xI (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xO (.xI .xH))))))), op := .xorGate (.pos (.xI (.xI (.xI (.xO (.xI (.xO (.xI .xH)))))))) (.pos (.xO (.xO (.xO (.xI (.xI (.xO (.xI .xH)))))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xO (.xO (.xO (.xI (.xI (.xO (.xI .xH)))))))) (.neg (.xI (.xI (.xI (.xO (.xI (.xO (.xI .xH)))))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xO (.xO (.xO (.xO .xH)))))) (.pos (.xI (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xO (.xI .xH))))))), op := .andGate (.neg (.xO (.xI (.xO (.xI (.xI (.xO (.xI .xH)))))))) (.neg (.xI (.xI (.xO (.xI (.xI (.xO (.xI .xH)))))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xI (.xO (.xO (.xO .xH)))))) (.pos (.xO (.xO (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xO (.xI .xH))))))), op := .xorGate (.pos (.xO (.xO (.xI (.xI (.xI (.xO (.xI .xH)))))))) (.pos (.xI (.xO (.xI (.xI (.xI (.xO (.xI .xH)))))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xO (.xI .xH))))))), op := .andGate (.pos (.xI (.xO (.xI (.xI (.xI (.xO (.xI .xH)))))))) (.neg (.xO (.xO (.xI (.xI (.xI (.xO (.xI .xH)))))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xI (.xI .xH))))))), op := .andGate (.pos (.xO (.xI (.xO (.xO (.xO .xH)))))) (.pos (.xO (.xO (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xI (.xI .xH))))))), op := .andGate (.neg (.xI (.xI (.xI (.xI (.xI (.xO (.xI .xH)))))))) (.neg (.xO (.xO (.xO (.xO (.xO (.xI (.xI .xH)))))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.pos (.xI (.xO (.xI (.xO (.xO (.xO .xH))))))) (.pos (.xI .xH)) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.pos (.xO (.xO (.xO (.xI (.xO (.xO .xH))))))) (.pos (.xO (.xO .xH))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xI (.xI (.xO (.xO .xH))))))) (.pos (.xI (.xO .xH))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xO (.xO (.xI (.xO .xH))))))) (.pos (.xO (.xI .xH))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xI (.xO (.xI (.xO .xH))))))) (.pos (.xI (.xI .xH))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xI (.xI (.xI (.xO .xH))))))) (.pos (.xO (.xO (.xO .xH)))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xO (.xO (.xO (.xI .xH))))))) (.pos (.xI (.xO (.xO .xH)))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xI (.xO (.xO (.xI .xH))))))) (.pos (.xO (.xI (.xO .xH)))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xO (.xI (.xO (.xI .xH))))))) (.pos (.xI (.xI (.xO .xH)))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xO (.xO (.xI (.xI .xH))))))) (.pos (.xO (.xO (.xI .xH)))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xI (.xO (.xI (.xI .xH))))))) (.pos (.xI (.xO (.xI .xH)))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xO (.xI (.xI (.xI .xH))))))) (.pos (.xO (.xI (.xI .xH)))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xI (.xI (.xI (.xI .xH))))))) (.pos (.xI (.xI (.xI .xH)))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xI (.xO (.xO (.xO (.xO .xH)))))))) (.pos (.xO (.xO (.xO (.xO .xH))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xO (.xI (.xO (.xO (.xO .xH)))))))) (.pos (.xI (.xO (.xO (.xO .xH))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xI (.xI (.xO (.xO (.xO .xH)))))))) (.pos (.xO (.xI (.xO (.xO .xH))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xO (.xO (.xI (.xO (.xO .xH)))))))) (.pos (.xI (.xI (.xO (.xO .xH))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xO (.xI (.xI (.xO (.xO .xH)))))))) (.pos (.xO (.xO (.xI (.xO .xH))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xI (.xI (.xI (.xO (.xO .xH)))))))) (.pos (.xI (.xO (.xI (.xO .xH))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xO (.xO (.xO (.xI (.xO .xH)))))))) (.pos (.xO (.xI (.xI (.xO .xH))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xI (.xO (.xO (.xI (.xO .xH)))))))) (.pos (.xI (.xI (.xI (.xO .xH))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xI (.xI (.xO (.xI (.xO .xH)))))))) (.pos (.xO (.xO (.xO (.xI .xH))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xO (.xO (.xI (.xI (.xO .xH)))))))) (.pos (.xI (.xO (.xO (.xI .xH))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xI (.xO (.xI (.xI (.xO .xH)))))))) (.pos (.xO (.xI (.xO (.xI .xH))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xO (.xI (.xI (.xI (.xO .xH)))))))) (.pos (.xI (.xI (.xO (.xI .xH))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xO (.xO (.xO (.xO (.xI .xH)))))))) (.pos (.xO (.xO (.xI (.xI .xH))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xI (.xO (.xO (.xO (.xI .xH)))))))) (.pos (.xI (.xO (.xI (.xI .xH))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xO (.xI (.xO (.xO (.xI .xH)))))))) (.pos (.xO (.xI (.xI (.xI .xH))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xI (.xI (.xI (.xO (.xO (.xI .xH)))))))) (.pos (.xI (.xI (.xI (.xI .xH))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xI (.xI .xH))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xO (.xI (.xO (.xI (.xO (.xI .xH)))))))) (.pos (.xO (.xO (.xO (.xO (.xO .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xI (.xO (.xO (.xI (.xI (.xO (.xI .xH)))))))) (.pos (.xI (.xO (.xO (.xO (.xO .xH)))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))), op := .iteGate (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) (.neg (.xO (.xI (.xI (.xI (.xI (.xO (.xI .xH)))))))) (.pos (.xO (.xI (.xO (.xO (.xO .xH)))))) }
    ]
    outputs := [(.pos (.xO (.xI (.xO (.xO (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xO (.xO (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xI (.xO (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xI (.xO (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xI (.xO (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xI (.xO (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xO (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xO (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xO (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xO (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xI (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xI (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xI (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xI (.xI (.xO (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xO (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xO (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xO (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xO (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xI (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xI (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xI (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xI (.xO (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xO (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xO (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xO (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xO (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xI (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xO (.xI (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xI (.xI (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xI (.xI (.xI (.xI (.xI (.xI (.xI .xH)))))))), (.pos (.xO (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))))), (.pos (.xI (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))))]
    guards := [(.pos (.xO .xH)), (.neg (.xI (.xI (.xO (.xO (.xO .xH)))))), (.pos (.xO (.xI (.xO (.xO (.xO .xH))))))] }
-- END CAPTURED COND_UPDATE_32 GRAPH

-- BEGIN CAPTURED NEG_GUARD_SELECT_16 GRAPH
def negGuardSelect16Graph : ConditionalGraph :=
  { inputVars := [(.xO .xH), (.xI .xH), (.xO (.xO .xH)), (.xI (.xO .xH)), (.xO (.xI .xH)), (.xI (.xI .xH)), (.xO (.xO (.xO .xH))), (.xI (.xO (.xO .xH))), (.xO (.xI (.xO .xH))), (.xI (.xI (.xO .xH))), (.xO (.xO (.xI .xH))), (.xI (.xO (.xI .xH))), (.xO (.xI (.xI .xH))), (.xI (.xI (.xI .xH))), (.xO (.xO (.xO (.xO .xH)))), (.xI (.xO (.xO (.xO .xH)))), (.xI (.xO (.xI (.xO .xH)))), (.xO (.xI (.xI (.xO .xH)))), (.xI (.xI (.xI (.xO .xH)))), (.xO (.xO (.xO (.xI .xH)))), (.xI (.xO (.xO (.xI .xH)))), (.xO (.xI (.xO (.xI .xH)))), (.xI (.xI (.xO (.xI .xH)))), (.xO (.xO (.xI (.xI .xH)))), (.xI (.xO (.xI (.xI .xH)))), (.xO (.xI (.xI (.xI .xH)))), (.xI (.xI (.xI (.xI .xH)))), (.xO (.xO (.xO (.xO (.xO .xH))))), (.xI (.xO (.xO (.xO (.xO .xH))))), (.xO (.xI (.xO (.xO (.xO .xH))))), (.xI (.xI (.xO (.xO (.xO .xH))))), (.xO (.xO (.xI (.xO (.xO .xH))))), (.xI (.xO (.xI (.xO (.xI .xH))))), (.xO (.xI (.xI (.xO (.xI .xH))))), (.xI (.xI (.xI (.xO (.xI .xH))))), (.xO (.xO (.xO (.xI (.xI .xH))))), (.xI (.xO (.xO (.xI (.xI .xH))))), (.xO (.xI (.xO (.xI (.xI .xH))))), (.xI (.xI (.xO (.xI (.xI .xH))))), (.xO (.xO (.xI (.xI (.xI .xH))))), (.xI (.xO (.xI (.xI (.xI .xH))))), (.xO (.xI (.xI (.xI (.xI .xH))))), (.xI (.xI (.xI (.xI (.xI .xH))))), (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))), (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))), (.xO (.xI (.xO (.xO (.xO (.xO .xH)))))), (.xI (.xI (.xO (.xO (.xO (.xO .xH)))))), (.xO (.xO (.xI (.xO (.xO (.xO .xH)))))), (.xO (.xI (.xO (.xO .xH)))), (.xI (.xI (.xO (.xO .xH))))]
    gates := [
    { var := (.xO (.xO (.xI (.xO .xH)))), op := .andGate (.pos (.xO (.xI (.xO (.xO .xH))))) (.neg (.xI (.xI (.xO (.xO .xH))))) },
    { var := (.xI (.xO (.xI (.xO (.xO .xH))))), op := .xorGate (.pos (.xO .xH)) (.pos (.xI (.xO (.xI (.xO .xH))))) },
    { var := (.xO (.xI (.xI (.xO (.xO .xH))))), op := .xorGate (.pos (.xI .xH)) (.pos (.xO (.xI (.xI (.xO .xH))))) },
    { var := (.xI (.xI (.xI (.xO (.xO .xH))))), op := .xorGate (.pos (.xO (.xO .xH))) (.pos (.xI (.xI (.xI (.xO .xH))))) },
    { var := (.xO (.xO (.xO (.xI (.xO .xH))))), op := .xorGate (.pos (.xI (.xO .xH))) (.pos (.xO (.xO (.xO (.xI .xH))))) },
    { var := (.xI (.xO (.xO (.xI (.xO .xH))))), op := .xorGate (.pos (.xO (.xI .xH))) (.pos (.xI (.xO (.xO (.xI .xH))))) },
    { var := (.xO (.xI (.xO (.xI (.xO .xH))))), op := .xorGate (.pos (.xI (.xI .xH))) (.pos (.xO (.xI (.xO (.xI .xH))))) },
    { var := (.xI (.xI (.xO (.xI (.xO .xH))))), op := .xorGate (.pos (.xO (.xO (.xO .xH)))) (.pos (.xI (.xI (.xO (.xI .xH))))) },
    { var := (.xO (.xO (.xI (.xI (.xO .xH))))), op := .xorGate (.pos (.xI (.xO (.xO .xH)))) (.pos (.xO (.xO (.xI (.xI .xH))))) },
    { var := (.xI (.xO (.xI (.xI (.xO .xH))))), op := .xorGate (.pos (.xO (.xI (.xO .xH)))) (.pos (.xI (.xO (.xI (.xI .xH))))) },
    { var := (.xO (.xI (.xI (.xI (.xO .xH))))), op := .xorGate (.pos (.xI (.xI (.xO .xH)))) (.pos (.xO (.xI (.xI (.xI .xH))))) },
    { var := (.xI (.xI (.xI (.xI (.xO .xH))))), op := .xorGate (.pos (.xO (.xO (.xI .xH)))) (.pos (.xI (.xI (.xI (.xI .xH))))) },
    { var := (.xO (.xO (.xO (.xO (.xI .xH))))), op := .xorGate (.pos (.xI (.xO (.xI .xH)))) (.pos (.xO (.xO (.xO (.xO (.xO .xH)))))) },
    { var := (.xI (.xO (.xO (.xO (.xI .xH))))), op := .xorGate (.pos (.xO (.xI (.xI .xH)))) (.pos (.xI (.xO (.xO (.xO (.xO .xH)))))) },
    { var := (.xO (.xI (.xO (.xO (.xI .xH))))), op := .xorGate (.pos (.xI (.xI (.xI .xH)))) (.pos (.xO (.xI (.xO (.xO (.xO .xH)))))) },
    { var := (.xI (.xI (.xO (.xO (.xI .xH))))), op := .xorGate (.pos (.xO (.xO (.xO (.xO .xH))))) (.pos (.xI (.xI (.xO (.xO (.xO .xH)))))) },
    { var := (.xO (.xO (.xI (.xO (.xI .xH))))), op := .xorGate (.pos (.xI (.xO (.xO (.xO .xH))))) (.pos (.xO (.xO (.xI (.xO (.xO .xH)))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xO (.xI (.xO (.xO .xH)))))) (.pos (.xI (.xO (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xI (.xI (.xO (.xO .xH)))))) (.pos (.xO (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xI (.xI (.xO (.xO .xH)))))) (.pos (.xI (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xO (.xO (.xI (.xO .xH)))))) (.pos (.xO (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xO (.xO (.xI (.xO .xH)))))) (.pos (.xI (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xI (.xO (.xI (.xO .xH)))))) (.pos (.xO (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xI (.xO (.xI (.xO .xH)))))) (.pos (.xI (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xO (.xI (.xI (.xO .xH)))))) (.pos (.xO (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xO (.xI (.xI (.xO .xH)))))) (.pos (.xI (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xO (.xI (.xI (.xI (.xO .xH)))))) (.pos (.xO (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xO .xH)))))), op := .andGate (.pos (.xI (.xI (.xI (.xI (.xO .xH)))))) (.pos (.xI (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xO (.xO (.xO (.xO (.xI .xH)))))) (.pos (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xI (.xO (.xO (.xO (.xI .xH)))))) (.pos (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xO (.xI (.xO (.xO (.xI .xH)))))) (.pos (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xI (.xI (.xO (.xO (.xI .xH)))))) (.pos (.xI (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xO .xH)))))), op := .andGate (.pos (.xO (.xO (.xI (.xO (.xI .xH)))))) (.pos (.xO (.xO (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO .xH)) (.pos (.xI (.xO (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI .xH)) (.pos (.xO (.xI (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xO .xH))) (.pos (.xI (.xI (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI (.xO .xH))) (.pos (.xO (.xO (.xO (.xI (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xI .xH))) (.pos (.xI (.xO (.xO (.xI (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI (.xI .xH))) (.pos (.xO (.xI (.xO (.xI (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xO (.xO .xH)))) (.pos (.xI (.xI (.xO (.xI (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI (.xO (.xO .xH)))) (.pos (.xO (.xO (.xI (.xI (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xI (.xO .xH)))) (.pos (.xI (.xO (.xI (.xI (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xI (.xI (.xO .xH)))) (.pos (.xO (.xI (.xI (.xI (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xO .xH)))))), op := .xorGate (.pos (.xO (.xO (.xI .xH)))) (.pos (.xI (.xI (.xI (.xI (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xO (.xI .xH)))) (.pos (.xO (.xO (.xO (.xO (.xI (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xO (.xI (.xI .xH)))) (.pos (.xI (.xO (.xO (.xO (.xI (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xI (.xI .xH)))) (.pos (.xO (.xI (.xO (.xO (.xI (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xO (.xO (.xO (.xO .xH))))) (.pos (.xI (.xI (.xO (.xO (.xI (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xI .xH)))))), op := .xorGate (.pos (.xI (.xO (.xO (.xO .xH))))) (.pos (.xO (.xO (.xI (.xO (.xI (.xO .xH))))))) },
    { var := (.xI (.xO (.xI (.xO (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xO (.xI (.xO (.xO (.xO .xH))))))) (.pos (.xI (.xO (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xO (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xI (.xI (.xO (.xO (.xO .xH))))))) (.pos (.xO (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xO (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xI (.xI (.xO (.xO (.xO .xH))))))) (.pos (.xI (.xI (.xI (.xO (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xO (.xO (.xI (.xO (.xO .xH))))))) (.pos (.xO (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xO (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xO (.xO (.xI (.xO (.xO .xH))))))) (.pos (.xI (.xO (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xO (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xI (.xO (.xI (.xO (.xO .xH))))))) (.pos (.xO (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xO (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xI (.xO (.xI (.xO (.xO .xH))))))) (.pos (.xI (.xI (.xO (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xO (.xI (.xI (.xO (.xO .xH))))))) (.pos (.xO (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xO (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xO (.xI (.xI (.xO (.xO .xH))))))) (.pos (.xI (.xO (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xI (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xO (.xI (.xI (.xI (.xO (.xO .xH))))))) (.pos (.xO (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xI (.xI (.xI (.xI (.xO (.xI .xH)))))), op := .andGate (.neg (.xI (.xI (.xI (.xI (.xO (.xO .xH))))))) (.pos (.xI (.xI (.xI (.xI (.xI .xH)))))) },
    { var := (.xO (.xO (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.neg (.xO (.xO (.xO (.xO (.xI (.xO .xH))))))) (.pos (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.neg (.xI (.xO (.xO (.xO (.xI (.xO .xH))))))) (.pos (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.neg (.xO (.xI (.xO (.xO (.xI (.xO .xH))))))) (.pos (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xI (.xO (.xO (.xI (.xI .xH)))))), op := .andGate (.neg (.xI (.xI (.xO (.xO (.xI (.xO .xH))))))) (.pos (.xI (.xI (.xO (.xO (.xO (.xO .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xI (.xI .xH)))))), op := .andGate (.neg (.xO (.xO (.xI (.xO (.xI (.xO .xH))))))) (.pos (.xO (.xO (.xI (.xO (.xO (.xO .xH))))))) },
    { var := (.xI (.xO (.xI (.xO (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xO (.xI (.xO (.xI (.xO .xH))))))) (.neg (.xI (.xO (.xI (.xO (.xO (.xI .xH))))))) },
    { var := (.xO (.xI (.xI (.xO (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xI (.xI (.xO (.xI (.xO .xH))))))) (.neg (.xO (.xI (.xI (.xO (.xO (.xI .xH))))))) },
    { var := (.xI (.xI (.xI (.xO (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xI (.xI (.xO (.xI (.xO .xH))))))) (.neg (.xI (.xI (.xI (.xO (.xO (.xI .xH))))))) },
    { var := (.xO (.xO (.xO (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xO (.xO (.xI (.xI (.xO .xH))))))) (.neg (.xO (.xO (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xO (.xO (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xO (.xO (.xI (.xI (.xO .xH))))))) (.neg (.xI (.xO (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xI (.xO (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xI (.xO (.xI (.xI (.xO .xH))))))) (.neg (.xO (.xI (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xI (.xO (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xI (.xO (.xI (.xI (.xO .xH))))))) (.neg (.xI (.xI (.xO (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xO (.xI (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xO (.xI (.xI (.xI (.xO .xH))))))) (.neg (.xO (.xO (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xO (.xI (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xO (.xI (.xI (.xI (.xO .xH))))))) (.neg (.xI (.xO (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xI (.xI (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xI (.xI (.xI (.xI (.xO .xH))))))) (.neg (.xO (.xI (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xI (.xI (.xI (.xI (.xI (.xI .xH)))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xI (.xI (.xI (.xI (.xO .xH))))))) (.neg (.xI (.xI (.xI (.xI (.xO (.xI .xH))))))) },
    { var := (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xO (.xO (.xO (.xO (.xI .xH))))))) (.neg (.xO (.xO (.xO (.xO (.xI (.xI .xH))))))) },
    { var := (.xI (.xO (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xO (.xO (.xO (.xO (.xI .xH))))))) (.neg (.xI (.xO (.xO (.xO (.xI (.xI .xH))))))) },
    { var := (.xO (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xI (.xO (.xO (.xO (.xI .xH))))))) (.neg (.xO (.xI (.xO (.xO (.xI (.xI .xH))))))) },
    { var := (.xI (.xI (.xO (.xO (.xO (.xO (.xO .xH))))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xI (.xI (.xO (.xO (.xO (.xI .xH))))))) (.neg (.xI (.xI (.xO (.xO (.xI (.xI .xH))))))) },
    { var := (.xO (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))), op := .iteGate (.neg (.xO (.xO (.xI (.xO .xH))))) (.pos (.xO (.xO (.xI (.xO (.xO (.xI .xH))))))) (.neg (.xO (.xO (.xI (.xO (.xI (.xI .xH))))))) }
    ]
    outputs := [(.pos (.xI (.xO (.xI (.xO (.xI (.xI .xH))))))), (.pos (.xO (.xI (.xI (.xO (.xI (.xI .xH))))))), (.pos (.xI (.xI (.xI (.xO (.xI (.xI .xH))))))), (.pos (.xO (.xO (.xO (.xI (.xI (.xI .xH))))))), (.pos (.xI (.xO (.xO (.xI (.xI (.xI .xH))))))), (.pos (.xO (.xI (.xO (.xI (.xI (.xI .xH))))))), (.pos (.xI (.xI (.xO (.xI (.xI (.xI .xH))))))), (.pos (.xO (.xO (.xI (.xI (.xI (.xI .xH))))))), (.pos (.xI (.xO (.xI (.xI (.xI (.xI .xH))))))), (.pos (.xO (.xI (.xI (.xI (.xI (.xI .xH))))))), (.pos (.xI (.xI (.xI (.xI (.xI (.xI .xH))))))), (.pos (.xO (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))), (.pos (.xI (.xO (.xO (.xO (.xO (.xO (.xO .xH)))))))), (.pos (.xO (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))))), (.pos (.xI (.xI (.xO (.xO (.xO (.xO (.xO .xH)))))))), (.pos (.xO (.xO (.xI (.xO (.xO (.xO (.xO .xH))))))))]
    guards := [(.neg (.xO (.xO (.xI (.xO .xH))))), (.neg (.xO (.xO (.xI (.xO (.xO .xH))))))] }
-- END CAPTURED NEG_GUARD_SELECT_16 GRAPH

/-! ## 2. Generic symbolic evaluator engine over `IdxTrie (Bool × α)` (zero `bv_decide`) -/

inductive SymOp (α : Type) where
  | andSym (na : Bool) (a : α) (nb : Bool) (b : α)
  | xorSym (na : Bool) (a : α) (nb : Bool) (b : α)
  | iteSym (nc : Bool) (c : α) (na : Bool) (a : α) (nb : Bool) (b : α)
  deriving Repr, DecidableEq

def evalSymSigned {α : Type} (evalA : α → Bool) (na : Bool × α) : Bool :=
  xor na.1 (evalA na.2)

def evalSymOp {α : Type} (evalA : α → Bool) : SymOp α → Bool
  | .andSym na a nb b => xor na (evalA a) && xor nb (evalA b)
  | .xorSym na a nb b => xor (xor na (evalA a)) (xor nb (evalA b))
  | .iteSym nc c na a nb b =>
    if xor nc (evalA c) then xor na (evalA a) else xor nb (evalA b)

def resolveSymLit {α : Type} (sem : IdxTrie (Bool × α)) : DagLit → Option (Bool × α)
  | .pos v => sem.get v
  | .neg v => (sem.get v).map (fun (neg, a) => (!neg, a))

def resolveSymOp {α : Type} (sem : IdxTrie (Bool × α)) : CondGateOp → Option (SymOp α)
  | .andGate a b =>
    match resolveSymLit sem a, resolveSymLit sem b with
    | some (na, aa), some (nb, ab) => some (.andSym na aa nb ab)
    | _, _ => none
  | .xorGate x y =>
    match resolveSymLit sem x, resolveSymLit sem y with
    | some (nx, ax), some (ny, ay) => some (.xorSym nx ax ny ay)
    | _, _ => none
  | .iteGate c a b =>
    match resolveSymLit sem c, resolveSymLit sem a, resolveSymLit sem b with
    | some (nc, ac), some (na, aa), some (nb, ab) => some (.iteSym nc ac na aa nb ab)
    | _, _, _ => none

def bindSymInputs {α : Type} :
    List PosIdx → List α → Option (IdxTrie (Bool × α)) → Option (IdxTrie (Bool × α))
  | [], [], sem? => sem?
  | v :: vs, a :: as_, some sem =>
    match sem.get v with
    | none => bindSymInputs vs as_ (some (sem.set v (false, a)))
    | some _ => none
  | _, _, _ => none

def inferSymGateStep {α : Type} (inferOp : SymOp α → Option (Bool × α))
    (sem? : Option (IdxTrie (Bool × α))) (g : GateDef) : Option (IdxTrie (Bool × α)) :=
  match sem? with
  | none => none
  | some sem =>
    match sem.get g.var with
    | some _ => none
    | none =>
      match resolveSymOp sem g.op with
      | none => none
      | some sop =>
        match inferOp sop with
        | none => none
        | some na => some (sem.set g.var na)

def resolveSymLits {α : Type} (sem : IdxTrie (Bool × α)) :
    List DagLit → Option (List (Bool × α))
  | [] => some []
  | lit :: rest =>
    match resolveSymLit sem lit, resolveSymLits sem rest with
    | some na, some nas => some (na :: nas)
    | _, _ => none

def inferSymGraph {α : Type} (constTrueAtom : α) (inputAtoms : List α)
    (inferOp : SymOp α → Option (Bool × α)) (G : ConditionalGraph) :
    Option (List (Bool × α) × List (Bool × α)) :=
  let initSem := (IdxTrie.empty : IdxTrie (Bool × α)).set .xH (false, constTrueAtom)
  let afterIn := bindSymInputs G.inputVars inputAtoms (some initSem)
  match G.gates.foldl (inferSymGateStep inferOp) afterIn with
  | none => none
  | some semEnd =>
    match resolveSymLits semEnd G.outputs, resolveSymLits semEnd G.guards with
    | some outSems, some guardSems => some (outSems, guardSems)
    | _, _ => none

private def SymEnvMatches {α : Type} (evalA : α → Bool)
    (sem : IdxTrie (Bool × α)) (env : IdxTrie Bool) : Prop :=
  ∀ p : PosIdx, env.get p = (sem.get p).map (evalSymSigned evalA)

private theorem symEnvMatches_set {α : Type} {evalA : α → Bool}
    {sem : IdxTrie (Bool × α)} {env : IdxTrie Bool}
    (hm : SymEnvMatches evalA sem env) (v : PosIdx) (na : Bool × α) :
    SymEnvMatches evalA (sem.set v na) (env.set v (evalSymSigned evalA na)) := by
  intro p
  by_cases h : v = p
  · subst h
    rw [IdxTrie.get_set_same, IdxTrie.get_set_same]
    rfl
  · rw [IdxTrie.get_set_ne _ _ _ _ h, IdxTrie.get_set_ne _ _ _ _ h]
    exact hm p

private theorem readLitStrict_of_sym {α : Type} {evalA : α → Bool}
    {sem : IdxTrie (Bool × α)} {env : IdxTrie Bool}
    (hm : SymEnvMatches evalA sem env) (lit : DagLit) {na : Bool × α}
    (hres : resolveSymLit sem lit = some na) :
    readLitStrict env lit = some (evalSymSigned evalA na) := by
  cases lit with
  | pos v =>
    simp only [resolveSymLit] at hres
    simp only [readLitStrict, hm v, hres, Option.map]
  | neg v =>
    simp only [resolveSymLit] at hres
    cases hg : sem.get v with
    | none => rw [hg] at hres; simp at hres
    | some pair =>
      rcases pair with ⟨neg0, a0⟩
      rw [hg] at hres
      simp only [Option.map, Option.some.injEq] at hres
      subst hres
      unfold readLitStrict
      dsimp only
      rw [hm v, hg]
      simp only [Option.map, evalSymSigned]
      cases neg0 <;> cases (evalA a0) <;> rfl

private theorem evalCondOpStrict_of_sym {α : Type} {evalA : α → Bool}
    {sem : IdxTrie (Bool × α)} {env : IdxTrie Bool}
    (hm : SymEnvMatches evalA sem env) (op : CondGateOp) {sop : SymOp α}
    (hres : resolveSymOp sem op = some sop) :
    evalCondOpStrict env op = some (evalSymOp evalA sop) := by
  cases op with
  | andGate a b =>
    simp only [resolveSymOp] at hres
    cases ha : resolveSymLit sem a with
    | none => rw [ha] at hres; simp at hres
    | some pa =>
      rcases pa with ⟨na, aa⟩
      cases hb : resolveSymLit sem b with
      | none => rw [ha, hb] at hres; simp at hres
      | some pb =>
        rcases pb with ⟨nb, ab⟩
        rw [ha, hb] at hres
        injection hres with hsop
        subst hsop
        unfold evalCondOpStrict
        dsimp only
        rw [readLitStrict_of_sym hm a ha, readLitStrict_of_sym hm b hb]
        rfl
  | xorGate x y =>
    simp only [resolveSymOp] at hres
    cases hx : resolveSymLit sem x with
    | none => rw [hx] at hres; simp at hres
    | some px =>
      rcases px with ⟨nx, ax⟩
      cases hy : resolveSymLit sem y with
      | none => rw [hx, hy] at hres; simp at hres
      | some py =>
        rcases py with ⟨ny, ay⟩
        rw [hx, hy] at hres
        injection hres with hsop
        subst hsop
        unfold evalCondOpStrict
        dsimp only
        rw [readLitStrict_of_sym hm x hx, readLitStrict_of_sym hm y hy]
        rfl
  | iteGate c a b =>
    simp only [resolveSymOp] at hres
    cases hc : resolveSymLit sem c with
    | none => rw [hc] at hres; simp at hres
    | some pc =>
      rcases pc with ⟨nc, ac⟩
      cases ha : resolveSymLit sem a with
      | none => rw [hc, ha] at hres; simp at hres
      | some pa =>
        rcases pa with ⟨na, aa⟩
        cases hb : resolveSymLit sem b with
        | none => rw [hc, ha, hb] at hres; simp at hres
        | some pb =>
          rcases pb with ⟨nb, ab⟩
          rw [hc, ha, hb] at hres
          injection hres with hsop
          subst hsop
          unfold evalCondOpStrict
          dsimp only
          rw [readLitStrict_of_sym hm c hc, readLitStrict_of_sym hm a ha, readLitStrict_of_sym hm b hb]
          rfl

private theorem inferSymGateStep_none_sticky {α : Type} (inferOp : SymOp α → Option (Bool × α)) :
    ∀ (gs : List GateDef), gs.foldl (inferSymGateStep inferOp) none = none
  | [] => rfl
  | _ :: rest => inferSymGateStep_none_sticky inferOp rest

private theorem bindSymInputs_sound {α : Type} (evalA : α → Bool) :
    ∀ (vs : List PosIdx) (as_ : List α) (bs : List Bool),
      as_.map evalA = bs →
      ∀ (sem semIn : IdxTrie (Bool × α)) (env : IdxTrie Bool),
        bindSymInputs vs as_ (some sem) = some semIn →
        SymEnvMatches evalA sem env →
        ∃ envIn,
          bindInputsStrict vs bs (some env) = some envIn ∧
          SymEnvMatches evalA semIn envIn
  | [], [], bs, hmap, sem, semIn, env, hbind, hm => by
    subst hmap
    simp only [bindSymInputs, List.map_nil] at hbind ⊢
    injection hbind with hsem
    subst hsem
    exact ⟨env, rfl, hm⟩
  | [], _ :: _, _, _, _, _, _, hbind, _ => by simp [bindSymInputs] at hbind
  | _ :: _, [], _, _, _, _, _, hbind, _ => by simp [bindSymInputs] at hbind
  | v :: vs, a :: as_, bs, hmap, sem, semIn, env, hbind, hm => by
    subst hmap
    simp only [List.map_cons, bindSymInputs] at hbind ⊢
    cases hs : sem.get v with
    | some _ => rw [hs] at hbind; contradiction
    | none =>
      rw [hs] at hbind
      have henv : env.get v = none := by rw [hm v, hs]; rfl
      have hm1 : SymEnvMatches evalA (sem.set v (false, a)) (env.set v (evalA a)) := by
        simpa [evalSymSigned] using symEnvMatches_set hm v (false, a)
      rcases bindSymInputs_sound evalA vs as_ (as_.map evalA) rfl
        (sem.set v (false, a)) semIn (env.set v (evalA a)) hbind hm1 with ⟨envIn, hb2, hmIn⟩
      refine ⟨envIn, ?_, hmIn⟩
      simp only [bindInputsStrict, henv]
      exact hb2

private theorem inferSymGates_sound {α : Type} (evalA : α → Bool)
    (inferOp : SymOp α → Option (Bool × α))
    (hOpSound : ∀ sop na, inferOp sop = some na → evalSymOp evalA sop = evalSymSigned evalA na) :
    ∀ (gs : List GateDef) (sem semEnd : IdxTrie (Bool × α)) (env : IdxTrie Bool),
      gs.foldl (inferSymGateStep inferOp) (some sem) = some semEnd →
      SymEnvMatches evalA sem env →
      ∃ envEnd,
        gs.foldl evalGateStepStrict (some env) = some envEnd ∧
        SymEnvMatches evalA semEnd envEnd
  | [], sem, semEnd, env, hfold, hm => by
    simp only [List.foldl] at hfold
    injection hfold with hsem
    subst hsem
    exact ⟨env, rfl, hm⟩
  | g :: rest, sem, semEnd, env, hfold, hm => by
    simp only [List.foldl, inferSymGateStep] at hfold
    cases hgv : sem.get g.var with
    | some _ => rw [hgv, inferSymGateStep_none_sticky] at hfold; contradiction
    | none =>
      rw [hgv] at hfold
      dsimp only at hfold
      cases hrs : resolveSymOp sem g.op with
      | none => rw [hrs, inferSymGateStep_none_sticky] at hfold; contradiction
      | some sop =>
        rw [hrs] at hfold
        dsimp only at hfold
        cases hinf : inferOp sop with
        | none => rw [hinf, inferSymGateStep_none_sticky] at hfold; contradiction
        | some na =>
          rw [hinf] at hfold
          dsimp only at hfold
          have henvNone : env.get g.var = none := by rw [hm g.var, hgv]; rfl
          have hevalOp : evalCondOpStrict env g.op = some (evalSymSigned evalA na) := by
            rw [evalCondOpStrict_of_sym hm g.op hrs, hOpSound sop na hinf]
          have hm1 : SymEnvMatches evalA (sem.set g.var na)
              (env.set g.var (evalSymSigned evalA na)) := symEnvMatches_set hm g.var na
          rcases inferSymGates_sound evalA inferOp hOpSound rest (sem.set g.var na) semEnd
            (env.set g.var (evalSymSigned evalA na)) hfold hm1 with ⟨envEnd, hrest, hmEnd⟩
          refine ⟨envEnd, ?_, hmEnd⟩
          simp only [List.foldl, evalGateStepStrict, henvNone, hevalOp]
          exact hrest

private theorem resolveSymLits_sound {α : Type} (evalA : α → Bool)
    {sem : IdxTrie (Bool × α)} {env : IdxTrie Bool} (hm : SymEnvMatches evalA sem env) :
    ∀ (lits : List DagLit) {nas : List (Bool × α)},
      resolveSymLits sem lits = some nas →
      evalLitsStrict env lits = some (nas.map (evalSymSigned evalA))
  | [], nas, hres => by
    simp only [resolveSymLits, Option.some.injEq] at hres
    subst hres
    rfl
  | l :: rest, nas, hres => by
    simp only [resolveSymLits] at hres
    cases hl : resolveSymLit sem l with
    | none => rw [hl] at hres; simp at hres
    | some na =>
      cases hr : resolveSymLits sem rest with
      | none => rw [hl, hr] at hres; simp at hres
      | some nasRest =>
        rw [hl, hr] at hres
        injection hres with hnas
        subst hnas
        unfold evalLitsStrict
        rw [readLitStrict_of_sym hm l hl, resolveSymLits_sound evalA hm rest hr]
        rfl

private theorem symbolic_graph_eval_sound {α : Type} {n : Nat} (w : Nat)
    (constTrueAtom : α) (inputAtoms : List α)
    (inferOp : SymOp α → Option (Bool × α))
    (G : ConditionalGraph)
    {outSems guardSems : List (Bool × α)}
    (hOutLen : G.outputs.length = w)
    (hInfer : inferSymGraph constTrueAtom inputAtoms inferOp G = some (outSems, guardSems))
    (evalA : α → Bool)
    (hConst : evalA constTrueAtom = true)
    (hOpSound : ∀ sop na, inferOp sop = some na → evalSymOp evalA sop = evalSymSigned evalA na)
    (inputs : BitVec n)
    (hInputs : inputAtoms.map evalA = bvToBoolList inputs) :
    let outBits := outSems.map (evalSymSigned evalA)
    let guardBits := guardSems.map (evalSymSigned evalA)
    evalOutputsStrict w G inputs = some (outBits, packBoolsToBitVec w outBits) ∧
    evalGuardsStrict G inputs = some guardBits := by
  unfold inferSymGraph at hInfer
  dsimp only at hInfer
  let initSem := (IdxTrie.empty : IdxTrie (Bool × α)).set .xH (false, constTrueAtom)
  have hmInit : SymEnvMatches evalA initSem initStrictEnv := by
    intro p
    unfold initSem initStrictEnv
    by_cases h : PosIdx.xH = p
    · subst h
      rw [IdxTrie.get_set_same, IdxTrie.get_set_same]
      simp [evalSymSigned, hConst]
    · rw [IdxTrie.get_set_ne _ _ _ _ h, IdxTrie.get_set_ne _ _ _ _ h,
          IdxTrie.get_empty, IdxTrie.get_empty]
      rfl
  cases hAfterIn : bindSymInputs G.inputVars inputAtoms (some initSem) with
  | none =>
    rw [hAfterIn, inferSymGateStep_none_sticky] at hInfer
    simp at hInfer
  | some semIn =>
    rw [hAfterIn] at hInfer
    cases hFoldG : G.gates.foldl (inferSymGateStep inferOp) (some semIn) with
    | none => rw [hFoldG] at hInfer; simp at hInfer
    | some semEnd =>
      rw [hFoldG] at hInfer
      dsimp only at hInfer
      cases hOutRes : resolveSymLits semEnd G.outputs with
      | none => rw [hOutRes] at hInfer; simp at hInfer
      | some os =>
        cases hGuardRes : resolveSymLits semEnd G.guards with
        | none => rw [hOutRes, hGuardRes] at hInfer; simp at hInfer
        | some gs =>
          rw [hOutRes, hGuardRes] at hInfer
          dsimp only at hInfer
          injection hInfer with hPair
          rcases Prod.mk.inj hPair with ⟨rfl, rfl⟩
          rcases bindSymInputs_sound evalA G.inputVars inputAtoms (bvToBoolList inputs) hInputs
            initSem semIn initStrictEnv hAfterIn hmInit with ⟨envIn, hBindEnv, hmIn⟩
          rcases inferSymGates_sound evalA inferOp hOpSound G.gates semIn semEnd envIn
            hFoldG hmIn with ⟨envEnd, hEvalEnv, hmEnd⟩
          have hEvalG : evalGraphStrict G inputs = some envEnd := by
            unfold evalGraphStrict
            dsimp only
            rw [hBindEnv]
            exact hEvalEnv
          have hOutS := resolveSymLits_sound evalA hmEnd G.outputs hOutRes
          have hGuardS := resolveSymLits_sound evalA hmEnd G.guards hGuardRes
          refine ⟨?_, ?_⟩
          · unfold evalOutputsStrict
            simp [hOutLen, hEvalG, hOutS]
          · unfold evalGuardsStrict
            simp [hEvalG, hGuardS]

/-! ## 3. Shared bit-vector helper lemmas -/

theorem bvToBoolList_packBoolsToBitVec (n : Nat) (bs : List Bool) (hlen : bs.length = n) :
    bvToBoolList (packBoolsToBitVec n bs) = bs := by
  apply List.ext_getElem (by simp [hlen])
  intro i _ _
  simp only [bvToBoolList, List.getElem_map, List.getElem_range]
  exact packBoolsToBitVec_getLsbD n bs hlen i (by omega)

private theorem bv1_eq_one_iff (b : BitVec 1) : (b == 1#1) = b.getLsbD 0 := by
  have hlt : b.toNat < 2 := b.isLt
  have hcases : b.toNat = 0 ∨ b.toNat = 1 := by omega
  rcases hcases with h0 | h1
  · rw [show b = 0#1 from BitVec.eq_of_toNat_eq (by simpa using h0)]; rfl
  · rw [show b = 1#1 from BitVec.eq_of_toNat_eq (by simpa using h1)]; rfl

private theorem bv1_eq_zero_iff (b : BitVec 1) : (b == 0#1) = !(b.getLsbD 0) := by
  have hlt : b.toNat < 2 := b.isLt
  have hcases : b.toNat = 0 ∨ b.toNat = 1 := by omega
  rcases hcases with h0 | h1
  · rw [show b = 0#1 from BitVec.eq_of_toNat_eq (by simpa using h0)]; rfl
  · rw [show b = 1#1 from BitVec.eq_of_toNat_eq (by simpa using h1)]; rfl

private theorem getLsbD_31_eq_slt_zero (x : BitVec 32) :
    x.getLsbD 31 = x.slt 0#32 := by
  rw [← BitVec.msb_eq_getLsbD_last, BitVec.slt_zero_eq_msb]

private theorem getLsbD_15_eq_slt_zero (x : BitVec 16) :
    x.getLsbD 15 = x.slt 0#16 := by
  rw [← BitVec.msb_eq_getLsbD_last, BitVec.slt_zero_eq_msb]

private theorem bool_xor_signed_pair (na nb va vb : Bool) :
    xor (xor na va) (xor nb vb) = xor (xor na nb) (xor va vb) := by
  cases na <;> cases nb <;> cases va <;> cases vb <;> rfl

private theorem evalAssumptionsStrict_eq_map_guards {n : Nat} (G : ConditionalGraph)
    (inputs : BitVec n) :
    evalAssumptionsStrict G inputs G.guards =
      (evalGuardsStrict G inputs).map (fun bs => bs.all (· == true)) := by
  unfold evalAssumptionsStrict evalGuardsStrict
  cases evalGraphStrict G inputs with
  | none => rfl
  | some env =>
    dsimp only
    cases evalLitsStrict env G.guards <;> rfl

/-! ## 4. Application 1: 32-bit conditional arithmetic update (`condUpdate32Graph`, `2^66` inputs) -/

/-- Independently derived 32-bit conditional update operation (outside the Rust producer). -/
def specCondUpdate32 (x delta : BitVec 32) (en freeze : BitVec 1) : BitVec 32 :=
  if (en == 1#1 && freeze == 0#1) then x + delta else x

/-- Independently derived guard vector meaning (`[en == 1, freeze == 0, x <s 0]`). -/
def specCondUpdate32Guards (x : BitVec 32) (en freeze : BitVec 1) : List Bool :=
  [en.getLsbD 0, !(freeze.getLsbD 0), x.getLsbD 31]

/-- Pack `(x, delta, en, freeze)` into `BitVec 66` matching `condUpdate32Graph.inputVars`. -/
def packCondUpdate66 (x delta : BitVec 32) (en freeze : BitVec 1) : BitVec 66 :=
  packBoolsToBitVec 66
    (bvToBoolList x ++ bvToBoolList delta ++ [en.getLsbD 0, freeze.getLsbD 0])

inductive CUAtom where
  | constTrue
  | xBit (k : Nat)
  | dBit (k : Nat)
  | enBit
  | freezeBit
  | activeGuard
  | xyXor (k : Nat)
  | xyAnd (k : Nat)
  | carryBit (k : Nat)
  | carryAux (k : Nat)
  | sumBit (k : Nat)
  | outBit (k : Nat)
  deriving Repr, DecidableEq

def evalCUAtom (x delta : BitVec 32) (en freeze : BitVec 1) : CUAtom → Bool
  | .constTrue => true
  | .xBit k => x.getLsbD k
  | .dBit k => delta.getLsbD k
  | .enBit => en.getLsbD 0
  | .freezeBit => freeze.getLsbD 0
  | .activeGuard => en.getLsbD 0 && !(freeze.getLsbD 0)
  | .xyXor k => xor (x.getLsbD k) (delta.getLsbD k)
  | .xyAnd k => x.getLsbD k && delta.getLsbD k
  | .carryBit k => BitVec.carry k x delta false
  | .carryAux k => xor (x.getLsbD k) (delta.getLsbD k) && BitVec.carry k x delta false
  | .sumBit k => (x + delta).getLsbD k
  | .outBit k => (specCondUpdate32 x delta en freeze).getLsbD k

def cuInputAtoms : List CUAtom :=
  (List.range 32).map CUAtom.xBit ++
  (List.range 32).map CUAtom.dBit ++
  [CUAtom.enBit, CUAtom.freezeBit]

def inferCUAndOrdered (na : Bool) (a : CUAtom) (nb : Bool) (b : CUAtom) : Option (Bool × CUAtom) :=
  match na, nb with
  | false, true =>
    match a with
    | .enBit =>
      match b with
      | .freezeBit => some (false, .activeGuard)
      | _ => none
    | _ => none
  | false, false =>
    match a with
    | .xBit k =>
      match b with
      | .dBit k2 =>
        if k == k2 && k < 32 then
          if k == 0 then some (false, .carryBit 1) else some (false, .xyAnd k)
        else none
      | _ => none
    | .xyXor k =>
      match b with
      | .carryBit k2 =>
        if k == k2 && 1 ≤ k && k < 32 then some (false, .carryAux k) else none
      | _ => none
    | _ => none
  | true, true =>
    match a with
    | .carryAux k =>
      match b with
      | .xyAnd k2 =>
        if k == k2 && 1 ≤ k && k < 32 then some (true, .carryBit (k + 1)) else none
      | _ => none
    | _ => none
  | true, false => none

def inferCUXorOrdered (a b : CUAtom) : Option CUAtom :=
  match a with
  | .xBit k =>
    match b with
    | .dBit k2 =>
      if k == k2 && k < 32 then
        if k == 0 then some (.sumBit 0) else some (.xyXor k)
      else none
    | _ => none
  | .carryBit k =>
    match b with
    | .xyXor k2 =>
      if k == k2 && 1 ≤ k && k < 32 then some (.sumBit k) else none
    | _ => none
  | _ => none

def inferCUIte (nc : Bool) (ac : CUAtom) (n1 : Bool) (a1 : CUAtom) (n2 : Bool) (a2 : CUAtom) :
    Option (Bool × CUAtom) :=
  if !nc && !n1 && !n2 then
    match ac with
    | .activeGuard =>
      match a1 with
      | .sumBit k =>
        match a2 with
        | .xBit k2 =>
          if k == k2 && k < 32 then some (false, .outBit k) else none
        | _ => none
      | _ => none
    | _ => none
  else none

def inferCUOp : SymOp CUAtom → Option (Bool × CUAtom)
  | .andSym na a nb b =>
    match inferCUAndOrdered na a nb b with
    | some res => some res
    | none => inferCUAndOrdered nb b na a
  | .xorSym na a nb b =>
    let neg := xor na nb
    match inferCUXorOrdered a b with
    | some out => some (neg, out)
    | none =>
      match inferCUXorOrdered b a with
      | some out => some (neg, out)
      | none => none
  | .iteSym nc ac n1 a1 n2 a2 => inferCUIte nc ac n1 a1 n2 a2

private theorem inferCUAndOrdered_sound (x delta : BitVec 32) (en freeze : BitVec 1)
    (na : Bool) (a : CUAtom) (nb : Bool) (b : CUAtom) (res : Bool × CUAtom)
    (h : inferCUAndOrdered na a nb b = some res) :
    (xor na (evalCUAtom x delta en freeze a) && xor nb (evalCUAtom x delta en freeze b)) =
      evalSymSigned (evalCUAtom x delta en freeze) res := by
  cases na <;> cases nb
  · -- false, false
    cases a <;> try (unfold inferCUAndOrdered at h; contradiction)
    · rename_i k
      cases b <;> try (unfold inferCUAndOrdered at h; contradiction)
      rename_i k2
      simp only [inferCUAndOrdered] at h
      cases hc : (k == k2 && decide (k < 32)) with
      | false => rw [hc] at h; simp at h
      | true =>
        rw [hc] at h; simp only [↓reduceIte] at h
        simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
        rcases hc with ⟨rfl, _⟩
        cases hk0 : (k == 0) with
        | true =>
          rw [hk0] at h; simp only [↓reduceIte, Option.some.injEq] at h
          subst h
          have hkEq : k = 0 := beq_iff_eq.mp hk0; subst hkEq
          simp only [evalCUAtom, evalSymSigned, Bool.false_xor]
          rw [BitVec.carry_succ 0 x delta false, BitVec.carry_zero]
          cases (x.getLsbD 0) <;> cases (delta.getLsbD 0) <;> rfl
        | false =>
          rw [hk0] at h; simp only [Bool.false_eq_true, ↓reduceIte, Option.some.injEq] at h
          subst h
          simp [evalCUAtom, evalSymSigned]
    · rename_i k
      cases b <;> try (unfold inferCUAndOrdered at h; contradiction)
      rename_i k2
      simp only [inferCUAndOrdered] at h
      cases hc : (k == k2 && decide (1 ≤ k) && decide (k < 32)) with
      | false => rw [hc] at h; simp at h
      | true =>
        rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
        subst h
        simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
        rcases hc with ⟨⟨rfl, _⟩, _⟩
        simp [evalCUAtom, evalSymSigned]
  · -- false, true
    cases a <;> try (unfold inferCUAndOrdered at h; contradiction)
    cases b <;> try (unfold inferCUAndOrdered at h; contradiction)
    simp only [inferCUAndOrdered, Option.some.injEq] at h
    subst h
    simp [evalCUAtom, evalSymSigned]
  · -- true, false
    unfold inferCUAndOrdered at h; contradiction
  · -- true, true
    cases a <;> try (unfold inferCUAndOrdered at h; contradiction)
    rename_i k
    cases b <;> try (unfold inferCUAndOrdered at h; contradiction)
    rename_i k2
    simp only [inferCUAndOrdered] at h
    cases hc : (k == k2 && decide (1 ≤ k) && decide (k < 32)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
      subst h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨⟨rfl, _⟩, _⟩
      simp only [evalCUAtom, evalSymSigned, Bool.true_xor]
      rw [BitVec.carry_succ k x delta false]
      cases (x.getLsbD k) <;> cases (delta.getLsbD k) <;> cases (BitVec.carry k x delta false) <;> rfl

private theorem inferCUXorOrdered_sound (x delta : BitVec 32) (en freeze : BitVec 1)
    (a b : CUAtom) (out : CUAtom) (h : inferCUXorOrdered a b = some out) :
    xor (evalCUAtom x delta en freeze a) (evalCUAtom x delta en freeze b) =
      evalCUAtom x delta en freeze out := by
  cases a <;> try (unfold inferCUXorOrdered at h; contradiction)
  · rename_i k
    cases b <;> try (unfold inferCUXorOrdered at h; contradiction)
    rename_i k2
    simp only [inferCUXorOrdered] at h
    cases hc : (k == k2 && decide (k < 32)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte] at h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨rfl, _⟩
      cases hk0 : (k == 0) with
      | true =>
        rw [hk0] at h; simp only [↓reduceIte, Option.some.injEq] at h
        subst h
        have hkEq : k = 0 := beq_iff_eq.mp hk0; subst hkEq
        simp only [evalCUAtom]
        rw [BitVec.getLsbD_add (by omega), BitVec.carry_zero]
        cases (x.getLsbD 0) <;> cases (delta.getLsbD 0) <;> rfl
      | false =>
        rw [hk0] at h; simp only [Bool.false_eq_true, ↓reduceIte, Option.some.injEq] at h
        subst h
        rfl
  · rename_i k
    cases b <;> try (unfold inferCUXorOrdered at h; contradiction)
    rename_i k2
    simp only [inferCUXorOrdered] at h
    cases hc : (k == k2 && decide (1 ≤ k) && decide (k < 32)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
      subst h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨⟨rfl, _⟩, hk⟩
      simp only [evalCUAtom]
      rw [BitVec.getLsbD_add hk]
      cases (x.getLsbD k) <;> cases (delta.getLsbD k) <;> cases (BitVec.carry k x delta false) <;> rfl

private theorem inferCUIte_sound (x delta : BitVec 32) (en freeze : BitVec 1)
    (nc : Bool) (ac : CUAtom) (n1 : Bool) (a1 : CUAtom) (n2 : Bool) (a2 : CUAtom)
    (na : Bool × CUAtom) (h : inferCUIte nc ac n1 a1 n2 a2 = some na) :
    evalSymOp (evalCUAtom x delta en freeze) (.iteSym nc ac n1 a1 n2 a2) =
      evalSymSigned (evalCUAtom x delta en freeze) na := by
  cases nc
  · cases n1
    · cases n2
      · cases ac <;> try (unfold inferCUIte at h; contradiction)
        cases a1 <;> try (unfold inferCUIte at h; contradiction)
        rename_i k
        cases a2 <;> try (unfold inferCUIte at h; contradiction)
        rename_i k2
        simp only [inferCUIte, Bool.not_false, Bool.true_and, ↓reduceIte] at h
        cases hc : (k == k2 && decide (k < 32)) with
        | false => rw [hc] at h; simp at h
        | true =>
          rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
          subst h
          simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
          rcases hc with ⟨rfl, _⟩
          simp only [evalSymOp, evalSymSigned, evalCUAtom, specCondUpdate32, Bool.false_xor,
            bv1_eq_one_iff, bv1_eq_zero_iff]
          cases (en.getLsbD 0 && !freeze.getLsbD 0) <;> rfl
      · unfold inferCUIte at h; contradiction
    · unfold inferCUIte at h; contradiction
  · unfold inferCUIte at h; contradiction

private theorem inferCUOp_sound (x delta : BitVec 32) (en freeze : BitVec 1)
    (sop : SymOp CUAtom) (na : Bool × CUAtom) (h : inferCUOp sop = some na) :
    evalSymOp (evalCUAtom x delta en freeze) sop =
      evalSymSigned (evalCUAtom x delta en freeze) na := by
  cases sop with
  | andSym n1 a1 n2 a2 =>
    simp only [inferCUOp] at h
    cases h1 : inferCUAndOrdered n1 a1 n2 a2 with
    | some r1 =>
      rw [h1] at h; injection h with hr; subst hr
      exact inferCUAndOrdered_sound x delta en freeze n1 a1 n2 a2 r1 h1
    | none =>
      rw [h1] at h
      rw [evalSymOp, Bool.and_comm]
      exact inferCUAndOrdered_sound x delta en freeze n2 a2 n1 a1 na h
  | xorSym n1 a1 n2 a2 =>
    simp only [inferCUOp] at h
    cases h1 : inferCUXorOrdered a1 a2 with
    | some out1 =>
      rw [h1] at h; injection h with hr; subst hr
      simp only [evalSymOp, evalSymSigned, bool_xor_signed_pair]
      rw [inferCUXorOrdered_sound x delta en freeze a1 a2 out1 h1]
    | none =>
      rw [h1] at h
      cases h2 : inferCUXorOrdered a2 a1 with
      | none => rw [h2] at h; contradiction
      | some out2 =>
        rw [h2] at h; injection h with hr; subst hr
        simp only [evalSymOp, evalSymSigned, bool_xor_signed_pair]
        rw [Bool.xor_comm (evalCUAtom x delta en freeze a1),
            inferCUXorOrdered_sound x delta en freeze a2 a1 out2 h2]
  | iteSym nc ac n1 a1 n2 a2 =>
    exact inferCUIte_sound x delta en freeze nc ac n1 a1 n2 a2 na h

def expectedCUOutSems : List (Bool × CUAtom) :=
  (List.range 32).map (fun k => (false, CUAtom.outBit k))

def expectedCUGuardSems : List (Bool × CUAtom) :=
  [(false, .enBit), (true, .freezeBit), (false, .xBit 31)]

private theorem condUpdate32_symbolic_check :
    inferSymGraph CUAtom.constTrue cuInputAtoms inferCUOp condUpdate32Graph =
      some (expectedCUOutSems, expectedCUGuardSems) := by
  decide

private theorem condUpdate32_strict_eval_eq (x delta : BitVec 32) (en freeze : BitVec 1) :
    let in66 := packCondUpdate66 x delta en freeze
    let outWord := specCondUpdate32 x delta en freeze
    evalOutputsStrict 32 condUpdate32Graph in66 = some (bvToBoolList outWord, outWord) ∧
    evalGuardsStrict condUpdate32Graph in66 = some (specCondUpdate32Guards x en freeze) := by
  have hInputs : cuInputAtoms.map (evalCUAtom x delta en freeze) =
      bvToBoolList (packCondUpdate66 x delta en freeze) := by
    unfold packCondUpdate66
    rw [bvToBoolList_packBoolsToBitVec 66 _ (by simp [bvToBoolList])]
    simp [cuInputAtoms, bvToBoolList, List.map_append, List.map_map, Function.comp_def, evalCUAtom]
  have hSym := symbolic_graph_eval_sound 32 CUAtom.constTrue cuInputAtoms inferCUOp
    condUpdate32Graph (by decide) condUpdate32_symbolic_check (evalCUAtom x delta en freeze) rfl
    (inferCUOp_sound x delta en freeze) (packCondUpdate66 x delta en freeze) hInputs
  dsimp only at hSym
  have hOutBits : expectedCUOutSems.map (evalSymSigned (evalCUAtom x delta en freeze)) =
      bvToBoolList (specCondUpdate32 x delta en freeze) := by
    simp [expectedCUOutSems, bvToBoolList, List.map_map, Function.comp_def, evalSymSigned, evalCUAtom]
  have hGuardBits : expectedCUGuardSems.map (evalSymSigned (evalCUAtom x delta en freeze)) =
      specCondUpdate32Guards x en freeze := by
    simp [expectedCUGuardSems, specCondUpdate32Guards, evalSymSigned, evalCUAtom]
  rw [hOutBits, hGuardBits, packBoolsToBitVec_bvToBoolList] at hSym
  exact hSym

/-- Registered theorem 7: Application of the general `ConditionalGates` theorems to the captured
    non-cycle 32-bit conditional arithmetic update (`condUpdate32Graph`, `666` clauses,
    noncontiguous input IDs `[3..34, 37..68, 2, 35]`) across all `2^66` input valuations,
    under additional signed guard assumptions `[+2, -35, +34]`, and with live observable `ITE`. -/
theorem condUpdate32_clauses_characterize_all_2pow66_inputs :
    validConditionalGraph 66 32 condUpdate32Graph = true ∧
    validAssumptions condUpdate32Graph condUpdate32Graph.guards = true ∧
    hasLiveObservableIte condUpdate32Graph = true ∧
    (definingStream condUpdate32Graph).length = 666 ∧
    (∀ (x delta : BitVec 32) (en freeze : BitVec 1),
      let in66 := packCondUpdate66 x delta en freeze
      (∃ (σ : Valuation),
        ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 ∧
        evalCnf σ (definingStream condUpdate32Graph) = true) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 →
        evalCnf σ (definingStream condUpdate32Graph) = true →
        evalBitsVal 32 σ condUpdate32Graph.outputs = specCondUpdate32 x delta en freeze ∧
        condUpdate32Graph.guards.map (evalLit σ) = specCondUpdate32Guards x en freeze) ∧
      ((∃ (σ : Valuation),
          ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 ∧
          evalCnf σ (assumedStream condUpdate32Graph condUpdate32Graph.guards) = true) ↔
        (en = 1#1 ∧ freeze = 0#1 ∧ x.slt 0#32 = true)) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputBits condUpdate32Graph.inputVars σ in66 →
        evalCnf σ (assumedStream condUpdate32Graph condUpdate32Graph.guards) = true →
        evalBitsVal 32 σ condUpdate32Graph.outputs = x + delta)) ∧
    evalOutputsStrict 32 condUpdate32Graph (packCondUpdate66 10#32 25#32 0#1 0#1) =
      some (bvToBoolList 10#32, 10#32) ∧
    evalOutputsStrict 32 condUpdate32Graph (packCondUpdate66 10#32 25#32 1#1 0#1) =
      some (bvToBoolList 35#32, 35#32) := by
  have hVal : validConditionalGraph 66 32 condUpdate32Graph = true := by decide
  have hAss : validAssumptions condUpdate32Graph condUpdate32Graph.guards = true := by decide
  have hLive : hasLiveObservableIte condUpdate32Graph = true := by decide
  have hLen : (definingStream condUpdate32Graph).length = 666 := by decide
  have hSpecCU0 : specCondUpdate32 10#32 25#32 0#1 0#1 = 10#32 := by decide
  have hToggle0 : evalOutputsStrict 32 condUpdate32Graph (packCondUpdate66 10#32 25#32 0#1 0#1) =
      some (bvToBoolList 10#32, 10#32) :=
    ((condUpdate32_strict_eval_eq 10#32 25#32 0#1 0#1).1).trans
      (congrArg (fun w => some (bvToBoolList w, w)) hSpecCU0)
  have hSpecCU1 : specCondUpdate32 10#32 25#32 1#1 0#1 = 35#32 := by decide
  have hToggle1 : evalOutputsStrict 32 condUpdate32Graph (packCondUpdate66 10#32 25#32 1#1 0#1) =
      some (bvToBoolList 35#32, 35#32) :=
    ((condUpdate32_strict_eval_eq 10#32 25#32 1#1 0#1).1).trans
      (congrArg (fun w => some (bvToBoolList w, w)) hSpecCU1)
  refine ⟨hVal, hAss, hLive, hLen, ?_, hToggle0, hToggle1⟩
  intro x delta en freeze
  let in66 := packCondUpdate66 x delta en freeze
  rcases condUpdate32_strict_eval_eq x delta en freeze with ⟨hOutEq, hGuardEq⟩
  change evalOutputsStrict 32 condUpdate32Graph in66 = _ at hOutEq
  change evalGuardsStrict condUpdate32Graph in66 = _ at hGuardEq
  rcases conditional_graph_clauses_characterize 66 32 condUpdate32Graph hVal in66 with
    ⟨outBits, outWord, guardBits, hOS, hGS, _, hEx, hUniq⟩
  rw [hOutEq] at hOS
  rw [hGuardEq] at hGS
  injection hOS with hOSPair
  rcases Prod.mk.inj hOSPair with ⟨rfl, rfl⟩
  injection hGS with hGSPair
  subst hGSPair
  have hAssThm := assumed_clauses_characterize_remaining_inputs 66 32 condUpdate32Graph
    condUpdate32Graph.guards hVal hAss in66
  have hAssEval : evalAssumptionsStrict condUpdate32Graph in66 condUpdate32Graph.guards =
      some ((specCondUpdate32Guards x en freeze).all (· == true)) := by
    rw [evalAssumptionsStrict_eq_map_guards, hGuardEq]
    rfl
  have hGuardIff : ((specCondUpdate32Guards x en freeze).all (· == true) = true) ↔
      (en = 1#1 ∧ freeze = 0#1 ∧ x.slt 0#32 = true) := by
    rw [← beq_iff_eq (a := en), ← beq_iff_eq (a := freeze),
        bv1_eq_one_iff en, bv1_eq_zero_iff freeze, ← getLsbD_31_eq_slt_zero x]
    simp [specCondUpdate32Guards]
  refine ⟨hEx, ?_, ?_, ?_⟩
  · intro σ hB hC
    rcases hUniq σ hB hC with ⟨_, _, hW, hG, _⟩
    exact ⟨hW, hG⟩
  · rw [hAssThm.1, hAssEval]
    constructor
    · intro hSome; injection hSome with hB; exact hGuardIff.mp hB
    · intro hTriple; exact congrArg some (hGuardIff.mpr hTriple)
  · intro σ hB hCA
    have hRem : en = 1#1 ∧ freeze = 0#1 ∧ x.slt 0#32 = true := by
      have hSome := hAssThm.1.mp ⟨σ, hB, hCA⟩
      rw [hAssEval] at hSome
      injection hSome with hB2
      exact hGuardIff.mp hB2
    have hCDef : evalCnf σ (definingStream condUpdate32Graph) = true := by
      rw [evalCnf_assumedStream, Bool.and_eq_true] at hCA
      exact hCA.1
    rw [(hUniq σ hB hCDef).2.2.1]
    simp [specCondUpdate32, hRem.1, hRem.2.1]

/-! ## 5. Application 2: 16-bit negated-guard selection with shared subexpression (`2^50` inputs) -/

/-- Independently derived 16-bit conditional selection with negated guard and shared `(a ^^^ b) &&& mask`
    subexpression (outside the Rust producer). -/
def specNegGuardSelect16 (a b mask : BitVec 16) (sel inhibit : BitVec 1) : BitVec 16 :=
  let shared := (a ^^^ b) &&& mask
  if !(sel == 1#1 && inhibit == 0#1) then
    a ^^^ shared
  else
    shared ||| (~~~mask)

/-- Independently derived guard vector meaning (`[!(sel == 1 && inhibit == 0), !(b <s 0)]`). -/
def specNegGuardSelect16Guards (b : BitVec 16) (sel inhibit : BitVec 1) : List Bool :=
  [!(sel.getLsbD 0 && !(inhibit.getLsbD 0)), !(b.getLsbD 15)]

/-- Pack `(a, b, mask, sel, inhibit)` into `BitVec 50` matching `negGuardSelect16Graph.inputVars`. -/
def packNegGuard50 (a b mask : BitVec 16) (sel inhibit : BitVec 1) : BitVec 50 :=
  packBoolsToBitVec 50
    (bvToBoolList a ++ bvToBoolList b ++ bvToBoolList mask ++ [sel.getLsbD 0, inhibit.getLsbD 0])

inductive NGAtom where
  | constTrue
  | aBit (k : Nat)
  | bBit (k : Nat)
  | mBit (k : Nat)
  | selBit
  | inhBit
  | rawGuard
  | diffBit (k : Nat)
  | sharedBit (k : Nat)
  | thenArmBit (k : Nat)
  | elseNorBit (k : Nat)
  | outBit (k : Nat)
  deriving Repr, DecidableEq

def evalNGAtom (a b mask : BitVec 16) (sel inhibit : BitVec 1) : NGAtom → Bool
  | .constTrue => true
  | .aBit k => a.getLsbD k
  | .bBit k => b.getLsbD k
  | .mBit k => mask.getLsbD k
  | .selBit => sel.getLsbD 0
  | .inhBit => inhibit.getLsbD 0
  | .rawGuard => sel.getLsbD 0 && !(inhibit.getLsbD 0)
  | .diffBit k => xor (a.getLsbD k) (b.getLsbD k)
  | .sharedBit k => xor (a.getLsbD k) (b.getLsbD k) && mask.getLsbD k
  | .thenArmBit k => xor (a.getLsbD k) (xor (a.getLsbD k) (b.getLsbD k) && mask.getLsbD k)
  | .elseNorBit k => !(xor (a.getLsbD k) (b.getLsbD k) && mask.getLsbD k) && mask.getLsbD k
  | .outBit k => (specNegGuardSelect16 a b mask sel inhibit).getLsbD k

def ngInputAtoms : List NGAtom :=
  (List.range 16).map NGAtom.aBit ++
  (List.range 16).map NGAtom.bBit ++
  (List.range 16).map NGAtom.mBit ++
  [NGAtom.selBit, NGAtom.inhBit]

def inferNGAndOrdered (na : Bool) (x : NGAtom) (nb : Bool) (y : NGAtom) : Option (Bool × NGAtom) :=
  match na, nb with
  | false, true =>
    match x with
    | .selBit =>
      match y with
      | .inhBit => some (false, .rawGuard)
      | _ => none
    | _ => none
  | false, false =>
    match x with
    | .diffBit k =>
      match y with
      | .mBit k2 =>
        if k == k2 && k < 16 then some (false, .sharedBit k) else none
      | _ => none
    | _ => none
  | true, false =>
    match x with
    | .sharedBit k =>
      match y with
      | .mBit k2 =>
        if k == k2 && k < 16 then some (false, .elseNorBit k) else none
      | _ => none
    | _ => none
  | true, true => none

def inferNGXorOrdered (x y : NGAtom) : Option NGAtom :=
  match x with
  | .aBit k =>
    match y with
    | .bBit k2 =>
      if k == k2 && k < 16 then some (.diffBit k) else none
    | .sharedBit k2 =>
      if k == k2 && k < 16 then some (.thenArmBit k) else none
    | _ => none
  | _ => none

def inferNGIte (nc : Bool) (xc : NGAtom) (n1 : Bool) (x1 : NGAtom) (n2 : Bool) (x2 : NGAtom) :
    Option (Bool × NGAtom) :=
  if nc && !n1 && n2 then
    match xc with
    | .rawGuard =>
      match x1 with
      | .thenArmBit k =>
        match x2 with
        | .elseNorBit k2 =>
          if k == k2 && k < 16 then some (false, .outBit k) else none
        | _ => none
      | _ => none
    | _ => none
  else none

def inferNGOp : SymOp NGAtom → Option (Bool × NGAtom)
  | .andSym na x nb y =>
    match inferNGAndOrdered na x nb y with
    | some res => some res
    | none => inferNGAndOrdered nb y na x
  | .xorSym na x nb y =>
    let neg := xor na nb
    match inferNGXorOrdered x y with
    | some out => some (neg, out)
    | none =>
      match inferNGXorOrdered y x with
      | some out => some (neg, out)
      | none => none
  | .iteSym nc xc n1 x1 n2 x2 => inferNGIte nc xc n1 x1 n2 x2

private theorem inferNGAndOrdered_sound (a b mask : BitVec 16) (sel inhibit : BitVec 1)
    (na : Bool) (x : NGAtom) (nb : Bool) (y : NGAtom) (res : Bool × NGAtom)
    (h : inferNGAndOrdered na x nb y = some res) :
    (xor na (evalNGAtom a b mask sel inhibit x) && xor nb (evalNGAtom a b mask sel inhibit y)) =
      evalSymSigned (evalNGAtom a b mask sel inhibit) res := by
  cases na <;> cases nb
  · -- false, false
    cases x <;> try (unfold inferNGAndOrdered at h; contradiction)
    rename_i k
    cases y <;> try (unfold inferNGAndOrdered at h; contradiction)
    rename_i k2
    simp only [inferNGAndOrdered] at h
    cases hc : (k == k2 && decide (k < 16)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
      subst h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨rfl, _⟩
      simp [evalNGAtom, evalSymSigned]
  · -- false, true
    cases x <;> try (unfold inferNGAndOrdered at h; contradiction)
    cases y <;> try (unfold inferNGAndOrdered at h; contradiction)
    simp only [inferNGAndOrdered, Option.some.injEq] at h
    subst h
    simp [evalNGAtom, evalSymSigned]
  · -- true, false
    cases x <;> try (unfold inferNGAndOrdered at h; contradiction)
    rename_i k
    cases y <;> try (unfold inferNGAndOrdered at h; contradiction)
    rename_i k2
    simp only [inferNGAndOrdered] at h
    cases hc : (k == k2 && decide (k < 16)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
      subst h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨rfl, _⟩
      simp [evalNGAtom, evalSymSigned]
  · -- true, true
    unfold inferNGAndOrdered at h; contradiction

private theorem inferNGXorOrdered_sound (a b mask : BitVec 16) (sel inhibit : BitVec 1)
    (x y : NGAtom) (out : NGAtom) (h : inferNGXorOrdered x y = some out) :
    xor (evalNGAtom a b mask sel inhibit x) (evalNGAtom a b mask sel inhibit y) =
      evalNGAtom a b mask sel inhibit out := by
  cases x <;> try (unfold inferNGXorOrdered at h; contradiction)
  rename_i k
  cases y <;> try (unfold inferNGXorOrdered at h; contradiction)
  · rename_i k2
    simp only [inferNGXorOrdered] at h
    cases hc : (k == k2 && decide (k < 16)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
      subst h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨rfl, _⟩
      rfl
  · rename_i k2
    simp only [inferNGXorOrdered] at h
    cases hc : (k == k2 && decide (k < 16)) with
    | false => rw [hc] at h; simp at h
    | true =>
      rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
      subst h
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
      rcases hc with ⟨rfl, _⟩
      rfl

private theorem inferNGIte_sound (a b mask : BitVec 16) (sel inhibit : BitVec 1)
    (nc : Bool) (xc : NGAtom) (n1 : Bool) (x1 : NGAtom) (n2 : Bool) (x2 : NGAtom)
    (na : Bool × NGAtom) (h : inferNGIte nc xc n1 x1 n2 x2 = some na) :
    evalSymOp (evalNGAtom a b mask sel inhibit) (.iteSym nc xc n1 x1 n2 x2) =
      evalSymSigned (evalNGAtom a b mask sel inhibit) na := by
  cases nc
  · unfold inferNGIte at h; contradiction
  · cases n1
    · cases n2
      · unfold inferNGIte at h; contradiction
      · cases xc <;> try (unfold inferNGIte at h; contradiction)
        cases x1 <;> try (unfold inferNGIte at h; contradiction)
        rename_i k
        cases x2 <;> try (unfold inferNGIte at h; contradiction)
        rename_i k2
        simp only [inferNGIte, Bool.not_false, Bool.true_and, ↓reduceIte] at h
        cases hc : (k == k2 && decide (k < 16)) with
        | false => rw [hc] at h; simp at h
        | true =>
          rw [hc] at h; simp only [↓reduceIte, Option.some.injEq] at h
          subst h
          simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at hc
          rcases hc with ⟨rfl, hk⟩
          simp only [evalSymOp, evalSymSigned, evalNGAtom, specNegGuardSelect16,
            Bool.false_xor, Bool.true_xor, bv1_eq_one_iff, bv1_eq_zero_iff]
          cases (sel.getLsbD 0 && !inhibit.getLsbD 0)
          · simp [BitVec.getLsbD_xor, BitVec.getLsbD_and]
          · simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte,
              BitVec.getLsbD_or, BitVec.getLsbD_and, BitVec.getLsbD_xor, BitVec.getLsbD_not, hk]
            cases (a.getLsbD k) <;> cases (b.getLsbD k) <;> cases (mask.getLsbD k) <;> rfl
    · unfold inferNGIte at h; contradiction

private theorem inferNGOp_sound (a b mask : BitVec 16) (sel inhibit : BitVec 1)
    (sop : SymOp NGAtom) (na : Bool × NGAtom) (h : inferNGOp sop = some na) :
    evalSymOp (evalNGAtom a b mask sel inhibit) sop =
      evalSymSigned (evalNGAtom a b mask sel inhibit) na := by
  cases sop with
  | andSym n1 x1 n2 x2 =>
    simp only [inferNGOp] at h
    cases h1 : inferNGAndOrdered n1 x1 n2 x2 with
    | some r1 =>
      rw [h1] at h; injection h with hr; subst hr
      exact inferNGAndOrdered_sound a b mask sel inhibit n1 x1 n2 x2 r1 h1
    | none =>
      rw [h1] at h
      rw [evalSymOp, Bool.and_comm]
      exact inferNGAndOrdered_sound a b mask sel inhibit n2 x2 n1 x1 na h
  | xorSym n1 x1 n2 x2 =>
    simp only [inferNGOp] at h
    cases h1 : inferNGXorOrdered x1 x2 with
    | some out1 =>
      rw [h1] at h; injection h with hr; subst hr
      simp only [evalSymOp, evalSymSigned, bool_xor_signed_pair]
      rw [inferNGXorOrdered_sound a b mask sel inhibit x1 x2 out1 h1]
    | none =>
      rw [h1] at h
      cases h2 : inferNGXorOrdered x2 x1 with
      | none => rw [h2] at h; contradiction
      | some out2 =>
        rw [h2] at h; injection h with hr; subst hr
        simp only [evalSymOp, evalSymSigned, bool_xor_signed_pair]
        rw [Bool.xor_comm (evalNGAtom a b mask sel inhibit x1),
            inferNGXorOrdered_sound a b mask sel inhibit x2 x1 out2 h2]
  | iteSym nc xc n1 x1 n2 x2 =>
    exact inferNGIte_sound a b mask sel inhibit nc xc n1 x1 n2 x2 na h

def expectedNGOutSems : List (Bool × NGAtom) :=
  (List.range 16).map (fun k => (false, NGAtom.outBit k))

def expectedNGGuardSems : List (Bool × NGAtom) :=
  [(true, .rawGuard), (true, .bBit 15)]

private theorem negGuardSelect16_symbolic_check :
    inferSymGraph NGAtom.constTrue ngInputAtoms inferNGOp negGuardSelect16Graph =
      some (expectedNGOutSems, expectedNGGuardSems) := by
  decide

private theorem negGuardSelect16_strict_eval_eq
    (a b mask : BitVec 16) (sel inhibit : BitVec 1) :
    let in50 := packNegGuard50 a b mask sel inhibit
    let outWord := specNegGuardSelect16 a b mask sel inhibit
    evalOutputsStrict 16 negGuardSelect16Graph in50 = some (bvToBoolList outWord, outWord) ∧
    evalGuardsStrict negGuardSelect16Graph in50 =
      some (specNegGuardSelect16Guards b sel inhibit) := by
  have hInputs : ngInputAtoms.map (evalNGAtom a b mask sel inhibit) =
      bvToBoolList (packNegGuard50 a b mask sel inhibit) := by
    unfold packNegGuard50
    rw [bvToBoolList_packBoolsToBitVec 50 _ (by simp [bvToBoolList])]
    simp [ngInputAtoms, bvToBoolList, List.map_append, List.map_map, Function.comp_def, evalNGAtom]
  have hSym := symbolic_graph_eval_sound 16 NGAtom.constTrue ngInputAtoms inferNGOp
    negGuardSelect16Graph (by decide) negGuardSelect16_symbolic_check
    (evalNGAtom a b mask sel inhibit) rfl (inferNGOp_sound a b mask sel inhibit)
    (packNegGuard50 a b mask sel inhibit) hInputs
  dsimp only at hSym
  have hOutBits : expectedNGOutSems.map (evalSymSigned (evalNGAtom a b mask sel inhibit)) =
      bvToBoolList (specNegGuardSelect16 a b mask sel inhibit) := by
    simp [expectedNGOutSems, bvToBoolList, List.map_map, Function.comp_def, evalSymSigned, evalNGAtom]
  have hGuardBits : expectedNGGuardSems.map (evalSymSigned (evalNGAtom a b mask sel inhibit)) =
      specNegGuardSelect16Guards b sel inhibit := by
    simp [expectedNGGuardSems, specNegGuardSelect16Guards, evalSymSigned, evalNGAtom]
  rw [hOutBits, hGuardBits, packBoolsToBitVec_bvToBoolList] at hSym
  exact hSym

/-- Registered theorem 8: Application of the same general `ConditionalGates` theorems to the
    captured non-cycle 16-bit negated-guard conditional selection (`negGuardSelect16Graph`, `292`
    clauses, three noncontiguous input ranges `[2..17, 21..36, 53..68, 18, 19]`, shared
    `(a ^^^ b) &&& mask` subexpression, negative signed operands to `and` and `ite`) across all
    `2^50` input valuations, under signed assumptions `[-20, -36]`, and with live observable `ITE`. -/
theorem negGuardSelect16_clauses_characterize_all_2pow50_inputs :
    validConditionalGraph 50 16 negGuardSelect16Graph = true ∧
    validAssumptions negGuardSelect16Graph negGuardSelect16Graph.guards = true ∧
    hasLiveObservableIte negGuardSelect16Graph = true ∧
    (definingStream negGuardSelect16Graph).length = 292 ∧
    (∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1),
      let in50 := packNegGuard50 a b mask sel inhibit
      (∃ (σ : Valuation),
        ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 ∧
        evalCnf σ (definingStream negGuardSelect16Graph) = true) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 →
        evalCnf σ (definingStream negGuardSelect16Graph) = true →
        evalBitsVal 16 σ negGuardSelect16Graph.outputs =
          specNegGuardSelect16 a b mask sel inhibit ∧
        negGuardSelect16Graph.guards.map (evalLit σ) =
          specNegGuardSelect16Guards b sel inhibit) ∧
      ((∃ (σ : Valuation),
          ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 ∧
          evalCnf σ (assumedStream negGuardSelect16Graph negGuardSelect16Graph.guards) = true) ↔
        ((!(sel == 1#1 && inhibit == 0#1)) = true ∧ b.slt 0#16 = false)) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputBits negGuardSelect16Graph.inputVars σ in50 →
        evalCnf σ (assumedStream negGuardSelect16Graph negGuardSelect16Graph.guards) = true →
        evalBitsVal 16 σ negGuardSelect16Graph.outputs = a ^^^ ((a ^^^ b) &&& mask))) ∧
    evalOutputsStrict 16 negGuardSelect16Graph (packNegGuard50 0#16 0#16 0#16 0#1 0#1) =
      some (bvToBoolList 0#16, 0#16) ∧
    evalOutputsStrict 16 negGuardSelect16Graph (packNegGuard50 0#16 0#16 0#16 1#1 0#1) =
      some (bvToBoolList 0xFFFF#16, 0xFFFF#16) := by
  have hVal : validConditionalGraph 50 16 negGuardSelect16Graph = true := by decide
  have hAss : validAssumptions negGuardSelect16Graph negGuardSelect16Graph.guards = true := by decide
  have hLive : hasLiveObservableIte negGuardSelect16Graph = true := by decide
  have hLen : (definingStream negGuardSelect16Graph).length = 292 := by decide
  have hSpecNG0 : specNegGuardSelect16 0#16 0#16 0#16 0#1 0#1 = 0#16 := by decide
  have hT0 : evalOutputsStrict 16 negGuardSelect16Graph (packNegGuard50 0#16 0#16 0#16 0#1 0#1) =
      some (bvToBoolList 0#16, 0#16) :=
    ((negGuardSelect16_strict_eval_eq 0#16 0#16 0#16 0#1 0#1).1).trans
      (congrArg (fun w => some (bvToBoolList w, w)) hSpecNG0)
  have hSpecNG1 : specNegGuardSelect16 0#16 0#16 0#16 1#1 0#1 = 0xFFFF#16 := by decide
  have hT1 : evalOutputsStrict 16 negGuardSelect16Graph (packNegGuard50 0#16 0#16 0#16 1#1 0#1) =
      some (bvToBoolList 0xFFFF#16, 0xFFFF#16) :=
    ((negGuardSelect16_strict_eval_eq 0#16 0#16 0#16 1#1 0#1).1).trans
      (congrArg (fun w => some (bvToBoolList w, w)) hSpecNG1)
  refine ⟨hVal, hAss, hLive, hLen, ?_, hT0, hT1⟩
  intro a b mask sel inhibit
  let in50 := packNegGuard50 a b mask sel inhibit
  rcases negGuardSelect16_strict_eval_eq a b mask sel inhibit with ⟨hOutEq, hGuardEq⟩
  change evalOutputsStrict 16 negGuardSelect16Graph in50 = _ at hOutEq
  change evalGuardsStrict negGuardSelect16Graph in50 = _ at hGuardEq
  rcases conditional_graph_clauses_characterize 50 16 negGuardSelect16Graph hVal in50 with
    ⟨outBits, outWord, guardBits, hOS, hGS, _, hEx, hUniq⟩
  rw [hOutEq] at hOS
  rw [hGuardEq] at hGS
  injection hOS with hOSPair
  rcases Prod.mk.inj hOSPair with ⟨rfl, rfl⟩
  injection hGS with hGSPair
  subst hGSPair
  have hAssThm := assumed_clauses_characterize_remaining_inputs 50 16 negGuardSelect16Graph
    negGuardSelect16Graph.guards hVal hAss in50
  have hAssEval : evalAssumptionsStrict negGuardSelect16Graph in50 negGuardSelect16Graph.guards =
      some ((specNegGuardSelect16Guards b sel inhibit).all (· == true)) := by
    rw [evalAssumptionsStrict_eq_map_guards, hGuardEq]
    rfl
  have hGuardIff : ((specNegGuardSelect16Guards b sel inhibit).all (· == true) = true) ↔
      ((!(sel == 1#1 && inhibit == 0#1)) = true ∧ b.slt 0#16 = false) := by
    rw [bv1_eq_one_iff sel, bv1_eq_zero_iff inhibit, ← getLsbD_15_eq_slt_zero b]
    unfold specNegGuardSelect16Guards
    cases h0 : sel.getLsbD 0 <;> cases h1 : inhibit.getLsbD 0 <;> cases h2 : b.getLsbD 15 <;>
      simp
  refine ⟨hEx, ?_, ?_, ?_⟩
  · intro σ hB hC
    rcases hUniq σ hB hC with ⟨_, _, hW, hG, _⟩
    exact ⟨hW, hG⟩
  · rw [hAssThm.1, hAssEval]
    constructor
    · intro hSome; injection hSome with hB; exact hGuardIff.mp hB
    · intro hTriple; exact congrArg some (hGuardIff.mpr hTriple)
  · intro σ hB hCA
    have hRem : (!(sel == 1#1 && inhibit == 0#1)) = true ∧ b.slt 0#16 = false := by
      have hSome := hAssThm.1.mp ⟨σ, hB, hCA⟩
      rw [hAssEval] at hSome
      injection hSome with hB2
      exact hGuardIff.mp hB2
    have hCDef : evalCnf σ (definingStream negGuardSelect16Graph) = true := by
      rw [evalCnf_assumedStream, Bool.and_eq_true] at hCA
      exact hCA.1
    rw [(hUniq σ hB hCDef).2.2.1]
    unfold specNegGuardSelect16
    dsimp only
    rw [hRem.1]
    rfl

/-! ## 6. Real-instance semantic-witness controls (swapped arm, wrong polarity, weakened, stronger, reorder & sparse renaming) -/

private def var2   : PosIdx := (.xO .xH)
private def var3   : PosIdx := (.xI .xH)
private def var20  : PosIdx := (.xO (.xO (.xI (.xO .xH))))
private def var35  : PosIdx := (.xI (.xI (.xO (.xO (.xO .xH)))))
private def var36  : PosIdx := (.xO (.xO (.xI (.xO (.xO .xH)))))
private def var37  : PosIdx := (.xI (.xO (.xI (.xO (.xO .xH)))))
private def var69  : PosIdx := (.xI (.xO (.xI (.xO (.xO (.xO .xH))))))
private def var85  : PosIdx := (.xI (.xO (.xI (.xO (.xI (.xO .xH))))))
private def var101 : PosIdx := (.xI (.xO (.xI (.xO (.xO (.xI .xH))))))
private def var117 : PosIdx := (.xI (.xO (.xI (.xO (.xI (.xI .xH))))))
private def var226 : PosIdx := (.xO (.xI (.xO (.xO (.xO (.xI (.xI .xH)))))))

/-- Fast bit-list strict evaluation helper avoiding 50/66-bit `Nat.div` inside `decide`. -/
def evalGraphStrictBits (G : ConditionalGraph) (bs : List Bool) : Option (IdxTrie Bool) :=
  G.gates.foldl evalGateStepStrict (bindInputsStrict G.inputVars bs (some initStrictEnv))

def evalOutputsStrictBits (w : Nat) (G : ConditionalGraph) (bs : List Bool) :
    Option (List Bool × BitVec w) :=
  if G.outputs.length == w then
    match evalGraphStrictBits G bs with
    | none => none
    | some env =>
      match evalLitsStrict env G.outputs with
      | none => none
      | some outBs => some (outBs, packBoolsToBitVec w outBs)
  else none

private theorem evalGraphStrict_packBools {n : Nat} (G : ConditionalGraph) (bs : List Bool)
    (hlen : bs.length = n) :
    evalGraphStrict G (packBoolsToBitVec n bs) = evalGraphStrictBits G bs := by
  unfold evalGraphStrict evalGraphStrictBits
  rw [bvToBoolList_packBoolsToBitVec n bs hlen]

private theorem evalOutputsStrict_packBools {n : Nat} (w : Nat) (G : ConditionalGraph)
    (bs : List Bool) (hlen : bs.length = n) :
    evalOutputsStrict w G (packBoolsToBitVec n bs) = evalOutputsStrictBits w G bs := by
  unfold evalOutputsStrict evalOutputsStrictBits
  rw [evalGraphStrict_packBools G bs hlen]
  rfl

def cuBits (x delta : BitVec 32) (en freeze : BitVec 1) : List Bool :=
  bvToBoolList x ++ bvToBoolList delta ++ [en.getLsbD 0, freeze.getLsbD 0]

def ngBits (a b mask : BitVec 16) (sel inhibit : BitVec 1) : List Bool :=
  bvToBoolList a ++ bvToBoolList b ++ bvToBoolList mask ++ [sel.getLsbD 0, inhibit.getLsbD 0]

private theorem cuBits_length (x delta : BitVec 32) (en freeze : BitVec 1) :
    (cuBits x delta en freeze).length = 66 := by
  simp [cuBits, bvToBoolList]

private theorem ngBits_length (a b mask : BitVec 16) (sel inhibit : BitVec 1) :
    (ngBits a b mask sel inhibit).length = 50 := by
  simp [ngBits, bvToBoolList]

private theorem bvToBoolList_packCondUpdate66 (x delta : BitVec 32) (en freeze : BitVec 1) :
    bvToBoolList (packCondUpdate66 x delta en freeze) = cuBits x delta en freeze :=
  bvToBoolList_packBoolsToBitVec 66 (cuBits x delta en freeze) (cuBits_length x delta en freeze)

private theorem bvToBoolList_packNegGuard50 (a b mask : BitVec 16) (sel inhibit : BitVec 1) :
    bvToBoolList (packNegGuard50 a b mask sel inhibit) = ngBits a b mask sel inhibit :=
  bvToBoolList_packBoolsToBitVec 50 (ngBits a b mask sel inhibit) (ngBits_length a b mask sel inhibit)

/-- Real-instance mutation 1a: Swap the `then` and `else` arms of LSB output `ITE` gate `226` on
    `condUpdate32Graph` (`ite(36, 3, 69)` instead of `ite(36, 69, 3)`). -/
def swappedArmCondUpdate32Graph : ConditionalGraph :=
  { condUpdate32Graph with
    gates := condUpdate32Graph.gates.map fun g =>
      if g.var == var226 then
        { var := var226, op := .iteGate (.pos var36) (.pos var3) (.pos var69) }
      else
        g }

/-- Real-instance mutation 1b: Flip the negated selector `-20` to positive `+20` on LSB output `ITE`
    gate `117` of `negGuardSelect16Graph` (`ite(+20, 85, -101)` instead of `ite(-20, 85, -101)`). -/
def wrongPolarityNegGuard16Graph : ConditionalGraph :=
  { negGuardSelect16Graph with
    gates := negGuardSelect16Graph.gates.map fun g =>
      if g.var == var117 then
        { var := var117, op := .iteGate (.pos var20) (.pos var85) (.neg var101) }
      else
        g }

/-- Registered theorem 9: Swapped `ITE` arm on `condUpdate32Graph` and wrong selector polarity on
    `negGuardSelect16Graph` remain structurally well-formed (`validConditionalGraph = true`) yet
    disagree with the genuine graphs on explicit semantic witness inputs (`0 ≠ 1` and `1 ≠ 0`). -/
theorem control_swapped_arm_and_wrong_polarity :
    validConditionalGraph 66 32 swappedArmCondUpdate32Graph = true ∧
    (let wIn1 := packCondUpdate66 0#32 1#32 1#1 0#1
     (∃ (σ : Valuation),
       ValuationBindsInputBits swappedArmCondUpdate32Graph.inputVars σ wIn1 ∧
       evalCnf σ (definingStream swappedArmCondUpdate32Graph) = true ∧
       evalBitsVal 32 σ swappedArmCondUpdate32Graph.outputs = 0#32) ∧
     (∀ (σ : Valuation),
       ValuationBindsInputBits condUpdate32Graph.inputVars σ wIn1 →
       evalCnf σ (definingStream condUpdate32Graph) = true →
       evalBitsVal 32 σ condUpdate32Graph.outputs = 1#32)) ∧
    validConditionalGraph 50 16 wrongPolarityNegGuard16Graph = true ∧
    (let wIn2 := packNegGuard50 0#16 0#16 0#16 0#1 0#1
     (∃ (σ : Valuation),
       ValuationBindsInputBits wrongPolarityNegGuard16Graph.inputVars σ wIn2 ∧
       evalCnf σ (definingStream wrongPolarityNegGuard16Graph) = true ∧
       evalBitsVal 16 σ wrongPolarityNegGuard16Graph.outputs = 1#16) ∧
     (∀ (σ : Valuation),
       ValuationBindsInputBits negGuardSelect16Graph.inputVars σ wIn2 →
       evalCnf σ (definingStream negGuardSelect16Graph) = true →
       evalBitsVal 16 σ negGuardSelect16Graph.outputs = 0#16)) := by
  have hVal1 : validConditionalGraph 66 32 swappedArmCondUpdate32Graph = true := by decide
  have hVal2 : validConditionalGraph 50 16 wrongPolarityNegGuard16Graph = true := by decide
  let wIn1 := packCondUpdate66 0#32 1#32 1#1 0#1
  let wIn2 := packNegGuard50 0#16 0#16 0#16 0#1 0#1
  have hEvalSwapBits : evalOutputsStrictBits 32 swappedArmCondUpdate32Graph
      (cuBits 0#32 1#32 1#1 0#1) = some (bvToBoolList 0#32, 0#32) := by decide
  have hEvalSwap : evalOutputsStrict 32 swappedArmCondUpdate32Graph wIn1 =
      some (bvToBoolList 0#32, 0#32) := by
    change evalOutputsStrict 32 swappedArmCondUpdate32Graph
      (packBoolsToBitVec 66 (cuBits 0#32 1#32 1#1 0#1)) = _
    rw [evalOutputsStrict_packBools 32 swappedArmCondUpdate32Graph _ (cuBits_length 0#32 1#32 1#1 0#1)]
    exact hEvalSwapBits
  have hEvalFlipBits : evalOutputsStrictBits 16 wrongPolarityNegGuard16Graph
      (ngBits 0#16 0#16 0#16 0#1 0#1) = some (bvToBoolList 1#16, 1#16) := by decide
  have hEvalFlip : evalOutputsStrict 16 wrongPolarityNegGuard16Graph wIn2 =
      some (bvToBoolList 1#16, 1#16) := by
    change evalOutputsStrict 16 wrongPolarityNegGuard16Graph
      (packBoolsToBitVec 50 (ngBits 0#16 0#16 0#16 0#1 0#1)) = _
    rw [evalOutputsStrict_packBools 16 wrongPolarityNegGuard16Graph _ (ngBits_length 0#16 0#16 0#16 0#1 0#1)]
    exact hEvalFlipBits
  rcases conditional_graph_clauses_characterize 66 32 swappedArmCondUpdate32Graph hVal1 wIn1 with
    ⟨ob1, ow1, _, hOS1, _, _, ⟨σ1, hB1, hC1⟩, hU1⟩
  rw [hEvalSwap] at hOS1
  injection hOS1 with hp1
  rcases Prod.mk.inj hp1 with ⟨_, rfl⟩
  have hW1 : evalBitsVal 32 σ1 swappedArmCondUpdate32Graph.outputs = 0#32 :=
    (hU1 σ1 hB1 hC1).2.2.1
  rcases conditional_graph_clauses_characterize 50 16 wrongPolarityNegGuard16Graph hVal2 wIn2 with
    ⟨ob2, ow2, _, hOS2, _, _, ⟨σ2, hB2, hC2⟩, hU2⟩
  rw [hEvalFlip] at hOS2
  injection hOS2 with hp2
  rcases Prod.mk.inj hp2 with ⟨_, rfl⟩
  have hW2 : evalBitsVal 16 σ2 wrongPolarityNegGuard16Graph.outputs = 1#16 :=
    (hU2 σ2 hB2 hC2).2.2.1
  refine ⟨hVal1, ⟨⟨σ1, hB1, hC1, hW1⟩, ?_⟩, hVal2, ⟨⟨σ2, hB2, hC2, hW2⟩, ?_⟩⟩
  · intro σ hB hC
    exact ((condUpdate32_clauses_characterize_all_2pow66_inputs.2.2.2.2.1 0#32 1#32 1#1 0#1).2.1 σ hB hC).1
  · intro σ hB hC
    exact ((negGuardSelect16_clauses_characterize_all_2pow50_inputs.2.2.2.2.1 0#16 0#16 0#16 0#1 0#1).2.1 σ hB hC).1

/-- Real-instance mutation 2: Weaken gate `117 = ite(-20, 85, -101)` in `negGuardSelect16Graph`
    by replacing `[+20, -85, +117]` with the 3-literal tautology `[+20, -20, +117]` (preserving
    the 292-clause count and all `2^50` intended valuations, while allowing output bit `117` to
    float to `false` when `-20 = true` and `85 = true`). -/
def weakenedGate117Clauses (g : GateDef) : List Clause :=
  if g.var == var117 then
    [ [.pos var20, .neg var20, .pos var117],
      [.pos var20, .pos var85, .neg var117],
      [.neg var20, .pos var101, .pos var117],
      [.neg var20, .neg var101, .neg var117] ]
  else
    condGateClauses g.var g.op

def weakenedIteNegGuard16Stream : List Clause :=
  trueUnitClause :: (negGuardSelect16Graph.gates.foldr (fun g acc => weakenedGate117Clauses g ++ acc) [])

def weak117WitnessTrie : PosTrie :=
  (.node true (.node true .empty .empty) (.node false (.node false .empty (.node false (.node true (.node false .empty (.node true .empty .empty)) (.node true (.node true .empty .empty) .empty)) .empty)) .empty))

def weak117WitnessVal : Valuation := PosTrie.get weak117WitnessTrie

/-- Real-instance mutation 3: Strengthen gate `226 = ite(36, 69, 3)` in `condUpdate32Graph` by
    dropping `-69` from `[-36, -69, +226]` to `[-36, +226]` (preserving the 666-clause count while
    excluding intended active updates whose LSB sum bit is `0`). -/
def strongerGate226Clauses (g : GateDef) : List Clause :=
  if g.var == var226 then
    [ [.neg var36, .pos var226],
      [.neg var36, .pos var69, .neg var226],
      [.pos var36, .neg var3, .pos var226],
      [.pos var36, .pos var3, .neg var226] ]
  else
    condGateClauses g.var g.op

def strongerClauseCondUpdate32Stream : List Clause :=
  trueUnitClause :: (condUpdate32Graph.gates.foldr (fun g acc => strongerGate226Clauses g ++ acc) [])

def strongKeepWitnessTrie : PosTrie :=
  (.node true (.node true (.node false (.node false (.node false (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty)) (.node false (.node true .empty .empty) (.node true .empty .empty))) (.node false (.node false (.node false .empty (.node true .empty .empty)) .empty) (.node false (.node false (.node true .empty .empty) .empty) (.node true .empty .empty)))) (.node false (.node false (.node true (.node false (.node true .empty .empty) .empty) (.node true .empty .empty)) (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty))) (.node false (.node false (.node false (.node true .empty .empty) .empty) (.node false (.node true .empty .empty) .empty)) (.node false (.node true .empty (.node true .empty .empty)) .empty)))) (.node false (.node false (.node false (.node false (.node false (.node true .empty .empty) .empty) (.node false (.node true .empty .empty) (.node true .empty .empty))) (.node false (.node true .empty (.node true .empty .empty)) .empty)) (.node false (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty)) (.node false (.node true .empty .empty) (.node true .empty .empty)))) (.node false (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node false (.node true .empty .empty) .empty) (.node false (.node true .empty .empty) .empty))) (.node false (.node false (.node false (.node true .empty .empty) .empty) (.node true .empty .empty)) (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty)))))) (.node true (.node false (.node false (.node false (.node false .empty (.node true .empty (.node true .empty .empty))) (.node false (.node false (.node true .empty .empty) .empty) (.node false (.node true .empty .empty) .empty))) (.node false (.node false (.node false (.node true .empty .empty) .empty) (.node true .empty .empty)) (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty)))) (.node false (.node false (.node false (.node true .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty)) (.node false (.node true .empty .empty) (.node true .empty .empty))) (.node false (.node false (.node true .empty (.node true .empty .empty)) .empty) (.node false (.node false (.node true .empty .empty) .empty) (.node true .empty .empty))))) (.node false (.node false (.node false (.node false (.node false .empty (.node true .empty .empty)) .empty) (.node false (.node false (.node true .empty .empty) .empty) (.node true .empty .empty))) (.node false (.node false (.node true .empty .empty) (.node true .empty .empty)) (.node false (.node false (.node true .empty .empty) .empty) (.node false (.node true .empty .empty) .empty)))) (.node false (.node false (.node false (.node false (.node true .empty .empty) .empty) (.node false (.node true .empty .empty) .empty)) (.node false (.node true .empty (.node true .empty .empty)) .empty)) (.node false (.node false (.node false .empty (.node true .empty .empty)) (.node false (.node true .empty .empty) .empty)) (.node false (.node true .empty .empty) (.node true .empty .empty)))))))

def strongKeepWitnessVal : Valuation := PosTrie.get strongKeepWitnessTrie

private theorem definingStream_imp_weakenedIte (σ : Valuation)
    (h : evalCnf σ (definingStream negGuardSelect16Graph) = true) :
    evalCnf σ weakenedIteNegGuard16Stream = true := by
  unfold definingStream at h
  unfold weakenedIteNegGuard16Stream
  rw [evalCnf_cons, buildCondGateClauses_eq_spec, Bool.and_eq_true] at h
  rw [evalCnf_cons, Bool.and_eq_true]
  refine ⟨h.1, ?_⟩
  have hGates : ∀ gs : List GateDef,
      (∀ g ∈ gs, g.var == var117 → g = { var := var117, op := .iteGate (.neg var20) (.pos var85) (.neg var101) }) →
      evalCnf σ (buildCondGateClausesSpec gs) = true →
      evalCnf σ (gs.foldr (fun g acc => weakenedGate117Clauses g ++ acc) []) = true := by
    intro gs
    induction gs with
    | nil => intros _ _; rfl
    | cons g rest ih =>
      intro hmem hcnf
      simp only [buildCondGateClausesSpec, evalCnf_append, Bool.and_eq_true] at hcnf
      simp only [List.foldr_cons, evalCnf_append, Bool.and_eq_true]
      refine ⟨?_, ih (fun g' hg' => hmem g' (List.mem_cons_of_mem g hg')) hcnf.2⟩
      unfold weakenedGate117Clauses
      cases hv : (g.var == var117) with
      | false => simp [hcnf.1]
      | true =>
        have hgEq := hmem g (List.Mem.head _) hv
        subst hgEq
        cases h20 : σ var20
        · simp [condGateClauses, negLit, evalCnf, evalClause, h20] at hcnf ⊢
          exact hcnf.1.2
        · simp [condGateClauses, negLit, evalCnf, evalClause, h20] at hcnf ⊢
          exact hcnf.1
  apply hGates negGuardSelect16Graph.gates _ h.2
  intro g hg hv
  have hcheck : negGuardSelect16Graph.gates.all (fun g =>
      !(g.var == var117) ||
      decide (g = { var := var117, op := .iteGate (.neg var20) (.pos var85) (.neg var101) })) = true := by
    decide
  have hprop := List.all_eq_true.mp hcheck g hg
  simp [hv] at hprop
  exact hprop

private theorem cnf_mem_clause_true {σ : Valuation} {cls : List Clause} {cl : Clause}
    (hcnf : evalCnf σ cls = true) (hmem : decide (cl ∈ cls) = true) :
    evalClause σ cl = true :=
  List.all_eq_true.mp hcnf cl (of_decide_eq_true hmem)

/-- Registered theorem 10: Real-instance semantic-witness controls for a weakened `ITE` definition
    (preserving 292 clauses and all `2^50` intended valuations while admitting an inconsistent
    visible 16-bit value `0 ≠ 1`) and a stronger `ITE` clause (preserving 666 clauses and retained
    inputs while excluding intended input `(0, 0, 1, 0)` across all solver valuations). -/
theorem control_weakened_ite_and_stronger_clause :
    weakenedIteNegGuard16Stream.length = 292 ∧
    (∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1),
      ∃ (σ : Valuation),
        ValuationBindsInputBits negGuardSelect16Graph.inputVars σ
          (packNegGuard50 a b mask sel inhibit) ∧
        evalCnf σ weakenedIteNegGuard16Stream = true) ∧
    (let wWeak := packNegGuard50 1#16 1#16 1#16 0#1 0#1
     (∃ (σ : Valuation),
       ValuationBindsInputBits negGuardSelect16Graph.inputVars σ wWeak ∧
       evalCnf σ (weakenedIteNegGuard16Stream ++ condUnitClauses negGuardSelect16Graph.guards) = true ∧
       evalBitsVal 16 σ negGuardSelect16Graph.outputs = 0#16) ∧
     specNegGuardSelect16 1#16 1#16 1#16 0#1 0#1 = 1#16) ∧
    strongerClauseCondUpdate32Stream.length = 666 ∧
    (let wKeep := packCondUpdate66 1#32 0#32 1#1 0#1
     ∃ (σ : Valuation),
       ValuationBindsInputBits condUpdate32Graph.inputVars σ wKeep ∧
       evalCnf σ strongerClauseCondUpdate32Stream = true ∧
       evalBitsVal 32 σ condUpdate32Graph.outputs = 1#32) ∧
    (let wExcl := packCondUpdate66 0#32 0#32 1#1 0#1
     (∃ (σ : Valuation),
       ValuationBindsInputBits condUpdate32Graph.inputVars σ wExcl ∧
       evalCnf σ (definingStream condUpdate32Graph) = true ∧
       evalBitsVal 32 σ condUpdate32Graph.outputs = 0#32) ∧
     (∀ (σ : Valuation),
       ValuationBindsInputBits condUpdate32Graph.inputVars σ wExcl →
       evalCnf σ strongerClauseCondUpdate32Stream = false)) := by
  have hLenW : weakenedIteNegGuard16Stream.length = 292 := by decide
  have hAll50 : ∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1),
      ∃ (σ : Valuation),
        ValuationBindsInputBits negGuardSelect16Graph.inputVars σ
          (packNegGuard50 a b mask sel inhibit) ∧
        evalCnf σ weakenedIteNegGuard16Stream = true := by
    intro a b mask sel inhibit
    rcases (negGuardSelect16_clauses_characterize_all_2pow50_inputs.2.2.2.2.1 a b mask sel inhibit).1
      with ⟨σ, hB, hC⟩
    exact ⟨σ, hB, definingStream_imp_weakenedIte σ hC⟩
  have hWeakBindBits : negGuardSelect16Graph.inputVars.map weak117WitnessVal =
      ngBits 1#16 1#16 1#16 0#1 0#1 := by decide
  have hWeakCnf : evalCnf weak117WitnessVal
      (weakenedIteNegGuard16Stream ++ condUnitClauses negGuardSelect16Graph.guards) = true := by
    decide
  have hWeakOut : evalBitsVal 16 weak117WitnessVal negGuardSelect16Graph.outputs = 0#16 := by decide
  have hWeakEx : ∃ (σ : Valuation),
      ValuationBindsInputBits negGuardSelect16Graph.inputVars σ
        (packNegGuard50 1#16 1#16 1#16 0#1 0#1) ∧
      evalCnf σ (weakenedIteNegGuard16Stream ++ condUnitClauses negGuardSelect16Graph.guards) = true ∧
      evalBitsVal 16 σ negGuardSelect16Graph.outputs = 0#16 := by
    refine ⟨weak117WitnessVal, ?_, hWeakCnf, hWeakOut⟩
    unfold ValuationBindsInputBits
    rw [bvToBoolList_packNegGuard50]
    exact hWeakBindBits
  have hSpec1 : specNegGuardSelect16 1#16 1#16 1#16 0#1 0#1 = 1#16 := by decide
  have hLenS : strongerClauseCondUpdate32Stream.length = 666 := by decide
  have hKeepBindBits : condUpdate32Graph.inputVars.map strongKeepWitnessVal =
      cuBits 1#32 0#32 1#1 0#1 := by decide
  have hKeepCnf : evalCnf strongKeepWitnessVal strongerClauseCondUpdate32Stream = true := by decide
  have hKeepOut : evalBitsVal 32 strongKeepWitnessVal condUpdate32Graph.outputs = 1#32 := by decide
  have hKeepEx : ∃ (σ : Valuation),
      ValuationBindsInputBits condUpdate32Graph.inputVars σ
        (packCondUpdate66 1#32 0#32 1#1 0#1) ∧
      evalCnf σ strongerClauseCondUpdate32Stream = true ∧
      evalBitsVal 32 σ condUpdate32Graph.outputs = 1#32 := by
    refine ⟨strongKeepWitnessVal, ?_, hKeepCnf, hKeepOut⟩
    unfold ValuationBindsInputBits
    rw [bvToBoolList_packCondUpdate66]
    exact hKeepBindBits
  let wExcl := packCondUpdate66 0#32 0#32 1#1 0#1
  have hExclOrig : ∃ (σ : Valuation),
      ValuationBindsInputBits condUpdate32Graph.inputVars σ wExcl ∧
      evalCnf σ (definingStream condUpdate32Graph) = true ∧
      evalBitsVal 32 σ condUpdate32Graph.outputs = 0#32 := by
    rcases (condUpdate32_clauses_characterize_all_2pow66_inputs.2.2.2.2.1 0#32 0#32 1#1 0#1) with
      ⟨⟨σ, hB, hC⟩, hU, _, _⟩
    exact ⟨σ, hB, hC, (hU σ hB hC).1⟩
  refine ⟨hLenW, hAll50, ⟨hWeakEx, hSpec1⟩, hLenS, hKeepEx, ⟨hExclOrig, ?_⟩⟩
  intro σ hBinds
  cases hSat : evalCnf σ strongerClauseCondUpdate32Stream with
  | false => rfl
  | true =>
    have hMap : condUpdate32Graph.inputVars.map σ = cuBits 0#32 0#32 1#1 0#1 := by
      simpa [ValuationBindsInputBits, wExcl, bvToBoolList_packCondUpdate66] using hBinds
    have hx0 : (condUpdate32Graph.inputVars.map σ)[0]? = (cuBits 0#32 0#32 1#1 0#1)[0]? :=
      congrArg (·[0]?) hMap
    have hd0 : (condUpdate32Graph.inputVars.map σ)[32]? = (cuBits 0#32 0#32 1#1 0#1)[32]? :=
      congrArg (·[32]?) hMap
    have hen0 : (condUpdate32Graph.inputVars.map σ)[64]? = (cuBits 0#32 0#32 1#1 0#1)[64]? :=
      congrArg (·[64]?) hMap
    have hfr0 : (condUpdate32Graph.inputVars.map σ)[65]? = (cuBits 0#32 0#32 1#1 0#1)[65]? :=
      congrArg (·[65]?) hMap
    have hIn0 : condUpdate32Graph.inputVars[0]? = some var3 := by decide
    have hIn32 : condUpdate32Graph.inputVars[32]? = some var37 := by decide
    have hIn64 : condUpdate32Graph.inputVars[64]? = some var2 := by decide
    have hIn65 : condUpdate32Graph.inputVars[65]? = some var35 := by decide
    have hR0 : (cuBits 0#32 0#32 1#1 0#1)[0]? = some false := by decide
    have hR32 : (cuBits 0#32 0#32 1#1 0#1)[32]? = some false := by decide
    have hR64 : (cuBits 0#32 0#32 1#1 0#1)[64]? = some true := by decide
    have hR65 : (cuBits 0#32 0#32 1#1 0#1)[65]? = some false := by decide
    rw [List.getElem?_map, hIn0, hR0] at hx0
    rw [List.getElem?_map, hIn32, hR32] at hd0
    rw [List.getElem?_map, hIn64, hR64] at hen0
    rw [List.getElem?_map, hIn65, hR65] at hfr0
    simp only [Option.map, Option.some.injEq] at hx0 hd0 hen0 hfr0
    have hc1 := cnf_mem_clause_true hSat
      (show decide ([.pos var36, .neg var2, .pos var35] ∈ strongerClauseCondUpdate32Stream) = true by decide)
    have hc2 := cnf_mem_clause_true hSat
      (show decide ([.neg var69, .pos var3, .pos var37] ∈ strongerClauseCondUpdate32Stream) = true by decide)
    have hc3 := cnf_mem_clause_true hSat
      (show decide ([.neg var36, .pos var226] ∈ strongerClauseCondUpdate32Stream) = true by decide)
    have hc4 := cnf_mem_clause_true hSat
      (show decide ([.neg var36, .pos var69, .neg var226] ∈ strongerClauseCondUpdate32Stream) = true by decide)
    simp only [evalClause, List.any_cons, List.any_nil, evalLit_pos, evalLit_neg,
      hx0, hd0, hen0, hfr0] at hc1 hc2 hc3 hc4
    cases h36 : σ var36 <;> cases h69 : σ var69 <;> cases h226 : σ var226 <;>
      simp [h36, h69, h226] at hc1 hc2 hc3 hc4

/-- Non-monotone sparse variable renaming fixing `.xH` (`1 ↦ 1`), mapping `2p ↦ 4p + 2` and
    `2p + 1 ↦ 4p + 1` (e.g. `2 ↦ 6`, `3 ↦ 5`, leaving every `4k` and `4k + 3` as noncontiguous
    unallocated variable gaps and inverting adjacent variable IDs). -/
def sparseGapRename : PosIdx → PosIdx
  | .xH => .xH
  | .xO p => .xO (.xI p)
  | .xI p => .xI (.xO p)

theorem sparseGapRename_injective : ∀ u v, sparseGapRename u = sparseGapRename v → u = v
  | .xH, .xH, _ => rfl
  | .xH, .xO _, h => by simp [sparseGapRename] at h
  | .xH, .xI _, h => by simp [sparseGapRename] at h
  | .xO _, .xH, h => by simp [sparseGapRename] at h
  | .xO p, .xO q, h => by
    simp only [sparseGapRename, PosIdx.xO.injEq, PosIdx.xI.injEq] at h
    exact congrArg PosIdx.xO h
  | .xO _, .xI _, h => by simp [sparseGapRename] at h
  | .xI _, .xH, h => by simp [sparseGapRename] at h
  | .xI _, .xO _, h => by simp [sparseGapRename] at h
  | .xI p, .xI q, h => by
    simp only [sparseGapRename, PosIdx.xI.injEq, PosIdx.xO.injEq] at h
    exact congrArg PosIdx.xI h

def sparseRenamedNegGuard16Graph : ConditionalGraph :=
  renameGraph sparseGapRename negGuardSelect16Graph

/-- Registered theorem 11: Harmless clause/literal reordering on `condUpdate32Graph` and
    non-monotone sparse noncontiguous variable renaming on `negGuardSelect16Graph` change the
    concrete clause syntax while preserving validity and universal `2^50` observable behavior. -/
theorem control_harmless_reorder_and_sparse_renaming :
    reverseStreamAndClauses (definingStream condUpdate32Graph) ≠ definingStream condUpdate32Graph ∧
    (∀ (σ : Valuation),
      evalCnf σ (reverseStreamAndClauses (definingStream condUpdate32Graph)) =
        evalCnf σ (definingStream condUpdate32Graph)) ∧
    sparseRenamedNegGuard16Graph ≠ negGuardSelect16Graph ∧
    validConditionalGraph 50 16 sparseRenamedNegGuard16Graph = true ∧
    (∀ (a b mask : BitVec 16) (sel inhibit : BitVec 1),
      let in50 := packNegGuard50 a b mask sel inhibit
      (∃ (σ : Valuation),
        ValuationBindsInputBits sparseRenamedNegGuard16Graph.inputVars σ in50 ∧
        evalCnf σ (definingStream sparseRenamedNegGuard16Graph) = true) ∧
      (∀ (σ : Valuation),
        ValuationBindsInputBits sparseRenamedNegGuard16Graph.inputVars σ in50 →
        evalCnf σ (definingStream sparseRenamedNegGuard16Graph) = true →
        evalBitsVal 16 σ sparseRenamedNegGuard16Graph.outputs =
          specNegGuardSelect16 a b mask sel inhibit)) := by
  have hNeStream : reverseStreamAndClauses (definingStream condUpdate32Graph) ≠
      definingStream condUpdate32Graph :=
    of_decide_eq_true (by decide)
  have hNeGraph : sparseRenamedNegGuard16Graph ≠ negGuardSelect16Graph :=
    of_decide_eq_true (by decide)
  have hRen := reorder_and_renaming_preserve_semantics 50 16 negGuardSelect16Graph
    negGuardSelect16Graph.guards sparseGapRename rfl sparseGapRename_injective
  have hValOrig : validConditionalGraph 50 16 negGuardSelect16Graph = true := by decide
  have hValRen : validConditionalGraph 50 16 sparseRenamedNegGuard16Graph = true := by
    unfold sparseRenamedNegGuard16Graph
    rw [hRen.2.1]
    exact hValOrig
  refine ⟨hNeStream, fun σ => evalCnf_reverseStreamAndClauses σ (definingStream condUpdate32Graph),
    hNeGraph, hValRen, ?_⟩
  intro a b mask sel inhibit
  let in50 := packNegGuard50 a b mask sel inhibit
  have hOutRen : evalOutputsStrict 16 sparseRenamedNegGuard16Graph in50 =
      some (bvToBoolList (specNegGuardSelect16 a b mask sel inhibit),
            specNegGuardSelect16 a b mask sel inhibit) := by
    unfold sparseRenamedNegGuard16Graph
    rw [(hRen.2.2.1 in50).1]
    exact (negGuardSelect16_strict_eval_eq a b mask sel inhibit).1
  rcases conditional_graph_clauses_characterize 50 16 sparseRenamedNegGuard16Graph hValRen in50 with
    ⟨ob, ow, _, hOS, _, _, hEx, hUniq⟩
  rw [hOutRen] at hOS
  injection hOS with hp
  rcases Prod.mk.inj hp with ⟨_, rfl⟩
  refine ⟨hEx, ?_⟩
  intro σ hB hC
  exact (hUniq σ hB hC).2.2.1

end ConditionalApplications
