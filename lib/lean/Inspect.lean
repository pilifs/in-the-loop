import Lean
open Lean Meta Elab Command Term

/-- Compare the actual constant type with a separately elaborated proposition.
    Read transitive axioms from the imported environment, including the empty set. -/
elab "#registered_theorem " id:ident " : " wanted:term : command => do
  let fact ← liftTermElabM do
    let name := id.getId.eraseMacroScopes
    let expected ← Term.elabType wanted
    Term.synthesizeSyntheticMVarsNoPostponing
    let expected ← instantiateMVars expected
    unless !expected.hasMVar && (← isProp expected) do
      throwError "registered expectation must be a closed proposition"
    let env ← getEnv
    let mut status := "missing statement"
    let mut axioms : Array String := #[]
    if let some info := env.find? name then
      status := "mismatched statement"
      if let .thmInfo thm := info then
        if ← withTransparency .all (isDefEq thm.type expected) then
          status := "matched"
          axioms := (← collectAxioms name).map Name.toString
    pure <| Json.mkObj [("name", toJson name.toString), ("statement", toJson status),
                        ("axioms", toJson axioms)]
  IO.println ("ITL_THEOREM " ++ fact.compress)
