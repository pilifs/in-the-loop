import Premise
namespace ThreeTen
theorem floorMod86400 : (∀ a : Int, let r := a.tmod 86400; 0 < r + 86400 ∧ r + 86400 < 172800 ∧ (r + 86400).tmod 86400 = a % 86400 ∧ 0 ≤ a % 86400 ∧ a % 86400 < 86400) := Premise.carry
end ThreeTen
