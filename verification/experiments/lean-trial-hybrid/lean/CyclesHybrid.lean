import Std

namespace CyclesHybrid

/-!
# Lean half of the Q116 hybrid verification trial (`Blaster::cycled`)

Shared premise contract with Kani (`width = 64`, signed range `[-2^63, 2^63 - 1]`,
`cycle_size = 3`, one `unit` of `size = 2`, `constant = 0`, `words = []`,
effective origin `eff_offset = 0`, Euclidean signed division `Int.ediv` / `Int.emod`
matching Rust's `i128::div_euclid` / `rem_euclid` on positive divisors `2` and `3`).
-/

/-- Euclidean division (`/` and `%` in Lean, `div_euclid` / `rem_euclid` in Rust)
    differs from truncating division (`Int.tdiv` / `Int.tmod`, JVM `ldiv`/`lrem` and Rust `/`/`%`)
    on negative dividends such as `x = -1`. -/
theorem ediv_vs_tdiv_at_minus_one :
    ((-1 : Int) / 2 = -1 ∧ (-1 : Int) % 2 = 1) ∧
    ((-1 : Int).tdiv 2 = 0 ∧ (-1 : Int).tmod 2 = -1) := by
  decide

/-- General zero-origin completeness, no-wrap, and canonical uniqueness for every signed 64-bit `x`.
    Supplies the exact mathematical witness `c = (x / 2) / 3`, `p = (x / 2) % 3`, `r = x % 2`
    under the active leaf premises that Kani verifies on both `offset = 0` and `offset = i64::MAX`. -/
theorem cycled_zero_origin_complete (x : Int)
    (hx_lo : -9223372036854775808 ≤ x) (hx_hi : x ≤ 9223372036854775807) :
    let c := (x / 2) / 3
    let p := (x / 2) % 3
    let r := x % 2
    (-2305843009213693952 ≤ c ∧ c ≤ 2305843009213693951 ∧
     0 ≤ p ∧ p < 4 ∧ 0 ≤ r ∧ r < 2) ∧
    (-1537228672809129302 ≤ c ∧ c ≤ 1537228672809129301 ∧
     0 ≤ p ∧ p < 3 ∧ 0 ≤ r ∧ r < 2 ∧
     -9223372036854775808 ≤ 6 * c + 2 * p + r ∧
     6 * c + 2 * p + r ≤ 9223372036854775807) ∧
    (-9223372036854775808 ≤ 3 * c ∧ 3 * c ≤ 9223372036854775807 ∧
     -9223372036854775808 ≤ 3 * c + p ∧ 3 * c + p ≤ 9223372036854775807 ∧
     -9223372036854775808 ≤ 2 * (3 * c + p) ∧ 2 * (3 * c + p) ≤ 9223372036854775807) ∧
    2 * (3 * c + p) + r = x ∧
    (∀ c' p' r' : Int,
      0 ≤ p' → p' < 3 → 0 ≤ r' → r' < 2 →
      2 * (3 * c' + p') + r' = x →
      c' = c ∧ p' = p ∧ r' = r) := by
  dsimp
  refine ⟨by omega, by omega, by omega, by omega, ?_⟩
  intro c' p' r' hp0 hp3 hr0 hr2 heq
  omega

/-- Explicit witnesses at `MIN`, `-1`, `0`, `1`, and `MAX`, plus proof that `sum_fits` actively
    excludes overflowing `(c, p, r)` combinations at both ends (`c = first` with `p < 2`,
    and `c = last` with `p > 0`). -/
theorem boundary_witnesses_64 :
    (((-9223372036854775808 : Int) / 2) / 3 = -1537228672809129302 ∧
     ((-9223372036854775808 : Int) / 2) % 3 = 2 ∧
     (-9223372036854775808 : Int) % 2 = 0 ∧
     2 * (3 * (-1537228672809129302 : Int) + 2) + 0 = -9223372036854775808) ∧
    (((-1 : Int) / 2) / 3 = -1 ∧ ((-1 : Int) / 2) % 3 = 2 ∧ (-1 : Int) % 2 = 1 ∧
     2 * (3 * (-1 : Int) + 2) + 1 = -1) ∧
    (((0 : Int) / 2) / 3 = 0 ∧ ((0 : Int) / 2) % 3 = 0 ∧ (0 : Int) % 2 = 0 ∧
     2 * (3 * (0 : Int) + 0) + 0 = 0) ∧
    (((1 : Int) / 2) / 3 = 0 ∧ ((1 : Int) / 2) % 3 = 0 ∧ (1 : Int) % 2 = 1 ∧
     2 * (3 * (0 : Int) + 0) + 1 = 1) ∧
    (((9223372036854775807 : Int) / 2) / 3 = 1537228672809129301 ∧
     ((9223372036854775807 : Int) / 2) % 3 = 0 ∧
     (9223372036854775807 : Int) % 2 = 1 ∧
     2 * (3 * (1537228672809129301 : Int) + 0) + 1 = 9223372036854775807) ∧
    (6 * (-1537228672809129302 : Int) + 2 * 1 + 1 < -9223372036854775808) ∧
    (6 * (1537228672809129301 : Int) + 2 * 1 + 0 > 9223372036854775807) := by
  omega

/-- Without the scaled-origin safeguard at `offset = i64::MAX`, `first = -2^62`,
    `last = -1537228672809129302`, and `Sums` wraps `2 * (2^63 - 1)` modulo `2^64` to `-2`.
    Then `-2 + 6*c + 2*p + r ≤ -2^63 - 1 < -2^63`, so NO `(c, p, r)` tuple satisfies the
    emitted conditions — ruling out every alternative encoding for every signed 64-bit `x`. -/
theorem unfallback_max_offset_empty (c p r : Int) :
    ¬ (-4611686018427387904 ≤ c ∧ c ≤ -1537228672809129302 ∧
       0 ≤ p ∧ p < 3 ∧ 0 ≤ r ∧ r < 2 ∧
       -9223372036854775808 ≤ -2 + 6 * c + 2 * p + r) := by
  omega

/-- Explicit connecting theorem combining the Lean mathematical half with the Kani Rust half:
    if any Rust path over the 62/2/1-bit carrier implements the shared condition predicate
    and reconstructs `2 * (3 * c + p) + r` without unintended wrap whenever those conditions hold,
    then every signed 64-bit `x` has a carrier witness accepted by Rust and reconstructing `x`
    without unintended wrap. -/
theorem hybrid_target_from_halves
    (rustCond : Int → Int → Int → Bool)
    (rustWord : Int → Int → Int → Int)
    (rustNoWrap : Int → Int → Int → Prop)
    (hKani : ∀ c p r : Int,
      -2305843009213693952 ≤ c → c ≤ 2305843009213693951 →
      0 ≤ p → p < 4 → 0 ≤ r → r < 2 →
      ((rustCond c p r = true ↔
        (-1537228672809129302 ≤ c ∧ c ≤ 1537228672809129301 ∧
         0 ≤ p ∧ p < 3 ∧ 0 ≤ r ∧ r < 2 ∧
         -9223372036854775808 ≤ 6 * c + 2 * p + r ∧
         6 * c + 2 * p + r ≤ 9223372036854775807)) ∧
       (rustCond c p r = true →
         rustWord c p r = 2 * (3 * c + p) + r ∧ rustNoWrap c p r)))
    (x : Int) (hx_lo : -9223372036854775808 ≤ x) (hx_hi : x ≤ 9223372036854775807) :
    ∃ c p r : Int,
      -2305843009213693952 ≤ c ∧ c ≤ 2305843009213693951 ∧
      0 ≤ p ∧ p < 4 ∧ 0 ≤ r ∧ r < 2 ∧
      rustCond c p r = true ∧
      rustWord c p r = x ∧
      rustNoWrap c p r := by
  have hLean := cycled_zero_origin_complete x hx_lo hx_hi
  dsimp at hLean
  rcases hLean with ⟨⟨hc_lo, hc_hi, hp_lo, hp_hi4, hr_lo, hr_hi2⟩, hCond, _, hRecon, _⟩
  let c := (x / 2) / 3
  let p := (x / 2) % 3
  let r := x % 2
  have ⟨hIff, hSound⟩ := hKani c p r hc_lo hc_hi hp_lo hp_hi4 hr_lo hr_hi2
  have hTrue : rustCond c p r = true := hIff.mpr hCond
  have ⟨hWord, hWrap⟩ := hSound hTrue
  exact ⟨c, p, r, hc_lo, hc_hi, hp_lo, hp_hi4, hr_lo, hr_hi2, hTrue, hWord.trans hRecon, hWrap⟩

end CyclesHybrid
