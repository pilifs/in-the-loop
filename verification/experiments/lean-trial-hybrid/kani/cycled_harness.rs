//! Kani Rust half of the Q116 hybrid verification trial (`Blaster::cycled`).
//!
//! Mirrors `lib/src/bmc/bits/cycles.rs` (`Blaster::cycled` and `Blaster::part`),
//! `lib/src/bmc/bits/bounds.rs` (`all`, `plus`, `within`), `lib/src/bmc/sums.rs`
//! (`wrap`, `Sum`, `Sums::fits`), and `lib/src/bmc/bits.rs` (`sum_fits`, `sle`, `slt`,
//! `mul`, `add`, `sub`, `sext`, `zext`) without `std::collections::HashMap` (`RandomState`
//! triggers an ICE in `kani-compiler` 0.69.0 / `rustc 1.102.0-beta.1`) and using fixed-width
//! word operations in place of heap-allocated gate vectors (whose 1,100-gate dynamic array
//! interpreter exceeds the 300 s inline CBMC probe cap).

#![allow(dead_code)]

pub type Range = (i128, i128);
pub const TERMS: usize = 16;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PremiseContract {
    pub width: usize,
    pub signed_min: i128,
    pub signed_max: i128,
    pub division_convention: &'static str,
    pub cycle_size: i64,
    pub unit_size: i64,
    pub unit_constant: i64,
    pub extra_words: usize,
    pub accepted_offsets: [i64; 2],
    pub selected_effective_origin: i64,
    pub cycle_first: i64,
    pub cycle_last: i64,
    pub carrier_cycles_signed_bits: usize,
    pub carrier_pos_unsigned_bits: usize,
    pub carrier_unit_unsigned_bits: usize,
    pub sum_constant: i128,
}

pub const KANI_CONTRACT: PremiseContract = PremiseContract {
    width: 64,
    signed_min: i64::MIN as i128,
    signed_max: i64::MAX as i128,
    division_convention: "euclidean",
    cycle_size: 3,
    unit_size: 2,
    unit_constant: 0,
    extra_words: 0,
    accepted_offsets: [0, i64::MAX],
    selected_effective_origin: 0,
    cycle_first: -1_537_228_672_809_129_302,
    cycle_last: 1_537_228_672_809_129_301,
    carrier_cycles_signed_bits: 62,
    carrier_pos_unsigned_bits: 2,
    carrier_unit_unsigned_bits: 1,
    sum_constant: 0,
};

pub const KANI_WIDTH32_MISMATCH_CONTRACT: PremiseContract = PremiseContract {
    width: 32,
    signed_min: i32::MIN as i128,
    signed_max: i32::MAX as i128,
    division_convention: "euclidean",
    cycle_size: 3,
    unit_size: 2,
    unit_constant: 0,
    extra_words: 0,
    accepted_offsets: [0, i64::MAX],
    selected_effective_origin: 0,
    cycle_first: -357_913_942,
    cycle_last: 357_913_941,
    carrier_cycles_signed_bits: 30,
    carrier_pos_unsigned_bits: 2,
    carrier_unit_unsigned_bits: 1,
    sum_constant: 0,
};

pub fn all(width: usize) -> Range {
    let end = 1i128 << (width - 1);
    (-end, end - 1)
}

pub fn within(a: Range, b: Range) -> bool {
    a.0 >= b.0 && a.1 <= b.1
}

pub fn plus(a: Range, b: Range) -> Option<Range> {
    Some((a.0.checked_add(b.0)?, a.1.checked_add(b.1)?))
}

pub fn wrap(v: i128, width: usize) -> i128 {
    let unused = 128 - width;
    (v << unused) >> unused
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Safeguard {
    /// Production `Blaster::cycled` with `!within((origin, origin), all(width))` intact.
    Intact,
    /// Disposable mutation: removes ONLY `!within((origin, origin), all(width))`.
    RemovedOriginCheck,
    /// Disposable mutation control: intact safeguard, but deliberately excludes `x = -1`.
    DeliberateExcludeMinusOne,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct UnitSpec {
    pub size: i64,
    pub constant: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ShapeSpec {
    pub unit: UnitSpec,
    pub size: i64,
    pub offset: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CycledEncoding {
    pub width: usize,
    pub safeguard: Safeguard,
    pub entered_fallback: bool,
    pub initial_origin: i128,
    pub initial_first: i128,
    pub initial_last: i128,
    pub initial_bounds_fit_width: bool,
    pub initial_origin_fits_width: bool,
    pub active_offset: i64,
    pub active_unit_constant: i64,
    pub first: i64,
    pub last: i64,
    pub places: usize,
    pub p_bits: usize,
    pub r_bits: usize,
    pub sum_constant: i128,
    pub emitted_sum_fits: bool,
    pub emitted_range_clamp: bool,
    pub range_least: i128,
    pub range_most: i128,
    pub wide_bits: usize,
    pub cycled_entries_recorded: usize,
}

pub fn trial_shape(offset: i64) -> ShapeSpec {
    ShapeSpec {
        unit: UnitSpec { size: 2, constant: 0 },
        size: 3,
        offset,
    }
}

pub fn encode_cycled(width: usize, shape: ShapeSpec, range: Range, safeguard: Safeguard) -> CycledEncoding {
    encode_inner(width, shape, range, safeguard, false, None)
}

fn encode_inner(
    width: usize,
    shape: ShapeSpec,
    (least, most): Range,
    safeguard: Safeguard,
    entered_fallback: bool,
    initial: Option<(i128, i128, i128, bool, bool)>,
) -> CycledEncoding {
    let added = (i128::from(shape.unit.constant), i128::from(shape.unit.constant));
    let (low, high) = plus((least, most), added).expect("few units");
    let ends = (
        low.div_euclid(i128::from(shape.unit.size)),
        high.div_euclid(i128::from(shape.unit.size)),
    );
    let (by, from) = (i128::from(shape.size), i128::from(shape.offset));
    let first = (ends.0 - from).div_euclid(by);
    let last = (ends.1 - from).div_euclid(by);
    let origin = from * i128::from(shape.unit.size) - i128::from(shape.unit.constant);
    let terms = 3usize;

    let bounds_fit = within((first, last), all(width));
    let origin_fits = within((origin, origin), all(width));
    let init = initial.unwrap_or((origin, first, last, bounds_fit, origin_fits));

    let origin_triggers_fallback = match safeguard {
        Safeguard::Intact | Safeguard::DeliberateExcludeMinusOne => !origin_fits,
        Safeguard::RemovedOriginCheck => false,
    };

    if !bounds_fit || origin_triggers_fallback || terms > TERMS {
        let zero_shape = ShapeSpec {
            unit: UnitSpec { size: shape.unit.size, constant: 0 },
            size: shape.size,
            offset: 0,
        };
        return encode_inner(width, zero_shape, (least, most), safeguard, true, Some(init));
    }

    let places = (128 - last.max(-first - 1).leading_zeros()) as usize + 1;
    let p_bits = 64 - (shape.size - 1).leading_zeros() as usize;
    let r_bits = 64 - (shape.unit.size - 1).leading_zeros() as usize;

    // `Sums` normal-form constant propagation modulo `2^width` (`Sums::find` -> `wrap(_, width)`):
    let after_cycle_const = wrap(i128::from(shape.offset), width);
    let scaled_const = wrap(i128::from(shape.unit.size) * after_cycle_const, width);
    let sum_constant = wrap(scaled_const - i128::from(shape.unit.constant), width);

    // Carrier bounds of `fresh(places) + sext`, `fresh(p_bits) + zext`, `fresh(r_bits) + zext`:
    let c_low = -(1i128 << (places - 1));
    let c_high = (1i128 << (places - 1)) - 1;
    let p_high = (1i128 << p_bits) - 1;
    let r_high = (1i128 << r_bits) - 1;
    let c_coef = i128::from(shape.size) * i128::from(shape.unit.size);
    let u_coef = i128::from(shape.unit.size);

    let span_low = sum_constant + c_coef * c_low;
    let span_high = sum_constant + c_coef * c_high + u_coef * p_high + r_high;
    let fits = span_low == wrap(span_low, width) && span_high == wrap(span_high, width);
    let most_mag = sum_constant.abs() + c_coef * c_low.abs().max(c_high.abs()) + u_coef * p_high + r_high;
    let wide_bits = (129 - most_mag.leading_zeros() as usize).max(width);
    let end = 1i128 << (width - 1);

    // Note: on both the ordinary path and the fallback path, `self.cycled.push(...)` runs
    // once at the active leaf, so `self.cycled.len()` is `1` on both paths!
    CycledEncoding {
        width,
        safeguard,
        entered_fallback,
        initial_origin: init.0,
        initial_first: init.1,
        initial_last: init.2,
        initial_bounds_fit_width: init.3,
        initial_origin_fits_width: init.4,
        active_offset: shape.offset,
        active_unit_constant: shape.unit.constant,
        first: wrap(first, width) as i64,
        last: wrap(last, width) as i64,
        places,
        p_bits,
        r_bits,
        sum_constant,
        emitted_sum_fits: !fits,
        emitted_range_clamp: (least, most) != (-end, end - 1),
        range_least: least,
        range_most: most,
        wide_bits,
        cycled_entries_recorded: 1,
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct EvalPoint {
    pub c: i64,
    pub p: i64,
    pub r: i64,
    pub word: i64,
    pub all_conditions_hold: bool,
    pub wide_sum_fits_no_overflow: bool,
    pub no_intermediate_wrap: bool,
}

pub fn eval_cycled_64(enc: &CycledEncoding, c_raw: i64, p_raw: u8, r_raw: u8) -> EvalPoint {
    assert_eq!(enc.width, 64);
    let shift_c = 64 - enc.places;
    let c = (c_raw << shift_c) >> shift_c;
    let p = i64::from(p_raw & ((1u8 << enc.p_bits) - 1));
    let r = i64::from(r_raw & ((1u8 << enc.r_bits) - 1));

    let cond_c_lo = enc.first <= c;
    let cond_c_hi = c <= enc.last;
    let cond_p = p < 3;
    let cond_r = r < 2;

    let exact_sum_circuit = enc.sum_constant + 6 * i128::from(c) + 2 * i128::from(p) + i128::from(r);
    let wide_lim = 1i128 << (enc.wide_bits - 1);
    let wide_sum_fits_no_overflow = exact_sum_circuit >= -wide_lim && exact_sum_circuit < wide_lim;

    let cond_sum_fits = if enc.emitted_sum_fits {
        within((exact_sum_circuit, exact_sum_circuit), all(64))
    } else {
        true
    };

    // Exact 64-bit two's-complement reconstruction sequence in `Blaster::cycled` (`cycles.rs:135-153`):
    let w1 = c.wrapping_mul(3);
    let w2 = w1.wrapping_add(p);
    let w3 = w2.wrapping_add(enc.active_offset);
    let w4 = w3.wrapping_mul(2);
    let w5 = w4.wrapping_add(r);
    let word = w5.wrapping_sub(enc.active_unit_constant);

    let z1 = 3 * i128::from(c);
    let z2 = z1 + i128::from(p);
    let z3 = z2 + i128::from(enc.active_offset);
    let z4 = 2 * z3;
    let z5 = z4 + i128::from(r);
    let z6 = z5 - i128::from(enc.active_unit_constant);
    let no_intermediate_wrap = i128::from(w1) == z1
        && i128::from(w2) == z2
        && i128::from(w3) == z3
        && i128::from(w4) == z4
        && i128::from(w5) == z5
        && i128::from(word) == z6;

    let cond_clamp = if enc.emitted_range_clamp {
        (enc.range_least as i64) <= word && word <= (enc.range_most as i64)
    } else {
        true
    };

    let cond_control = match enc.safeguard {
        Safeguard::DeliberateExcludeMinusOne => !(c == -1 && p == 2 && r == 1),
        Safeguard::Intact | Safeguard::RemovedOriginCheck => true,
    };

    let all_conditions_hold =
        cond_c_lo && cond_c_hi && cond_p && cond_r && cond_sum_fits && cond_clamp && cond_control;

    EvalPoint {
        c,
        p,
        r,
        word,
        all_conditions_hold,
        wide_sum_fits_no_overflow,
        no_intermediate_wrap,
    }
}

pub fn eval_cycled_32(enc: &CycledEncoding, c_raw: i32, p_raw: u8, r_raw: u8) -> (i32, i32, i32, i32, bool) {
    assert_eq!(enc.width, 32);
    let shift_c = 32 - enc.places;
    let c = (c_raw << shift_c) >> shift_c;
    let p = i32::from(p_raw & ((1u8 << enc.p_bits) - 1));
    let r = i32::from(r_raw & ((1u8 << enc.r_bits) - 1));
    let exact_sum = enc.sum_constant + 6 * i128::from(c) + 2 * i128::from(p) + i128::from(r);
    let holds = (enc.first as i32) <= c
        && c <= (enc.last as i32)
        && p < 3
        && r < 2
        && (!enc.emitted_sum_fits || within((exact_sum, exact_sum), all(32)));
    let word = c
        .wrapping_mul(3)
        .wrapping_add(p)
        .wrapping_add(enc.active_offset as i32)
        .wrapping_mul(2)
        .wrapping_add(r)
        .wrapping_sub(enc.active_unit_constant as i32);
    (c, p, r, word, holds)
}

/// The exact Condition-Premise Predicate `P_cond(c, p, r)` embedded in Lean's
/// `CyclesHybrid.cycled_zero_origin_complete` and `CyclesHybrid.hybrid_target_from_halves`.
pub fn lean_condition_premise_64(c: i64, p: i64, r: i64) -> bool {
    let exact = 6 * i128::from(c) + 2 * i128::from(p) + i128::from(r);
    KANI_CONTRACT.cycle_first <= c
        && c <= KANI_CONTRACT.cycle_last
        && 0 <= p
        && p < KANI_CONTRACT.cycle_size
        && 0 <= r
        && r < KANI_CONTRACT.unit_size
        && KANI_CONTRACT.signed_min <= exact
        && exact <= KANI_CONTRACT.signed_max
}

pub const BOUNDARY_WITNESSES_64: [(i64, i64, u8, u8); 5] = [
    (i64::MIN, -1_537_228_672_809_129_302, 2, 0),
    (-1, -1, 2, 1),
    (0, 0, 0, 0),
    (1, 0, 0, 1),
    (i64::MAX, 1_537_228_672_809_129_301, 0, 1),
];

pub fn check_boundary_witnesses(enc: &CycledEncoding) {
    for &(expected_x, c_w, p_w, r_w) in &BOUNDARY_WITNESSES_64 {
        let pt = eval_cycled_64(enc, c_w, p_w, r_w);
        assert!(pt.all_conditions_hold);
        assert!(pt.no_intermediate_wrap);
        assert_eq!(pt.word, expected_x);
    }
}

#[cfg(kani)]
mod proofs {
    use super::*;

    fn verify_active_leaf_against_lean_contract(enc: &CycledEncoding, c_raw: i64, p_raw: u8, r_raw: u8) {
        assert_eq!(enc.active_offset, KANI_CONTRACT.selected_effective_origin);
        assert_eq!(enc.active_unit_constant, KANI_CONTRACT.unit_constant);
        assert_eq!(enc.first, KANI_CONTRACT.cycle_first);
        assert_eq!(enc.last, KANI_CONTRACT.cycle_last);
        assert_eq!(enc.places, KANI_CONTRACT.carrier_cycles_signed_bits);
        assert_eq!(enc.p_bits, KANI_CONTRACT.carrier_pos_unsigned_bits);
        assert_eq!(enc.r_bits, KANI_CONTRACT.carrier_unit_unsigned_bits);
        assert_eq!(enc.sum_constant, KANI_CONTRACT.sum_constant);
        assert!(enc.emitted_sum_fits);
        assert!(!enc.emitted_range_clamp);
        assert_eq!(enc.wide_bits, 65);

        check_boundary_witnesses(enc);

        let pt = eval_cycled_64(enc, c_raw, p_raw, r_raw);
        assert!(pt.wide_sum_fits_no_overflow);
        assert!((-2_305_843_009_213_693_952..=2_305_843_009_213_693_951).contains(&pt.c));
        assert!((0..4).contains(&pt.p));
        assert!((0..2).contains(&pt.r));

        // Preimage / carrier surjectivity: every mathematical carrier tuple quantified by
        // Lean's `hKani` (`-2^61 <= c <= 2^61 - 1, 0 <= p < 4, 0 <= r < 2`) survives the
        // 62/2/1-bit `sext`/`zext` carrier decoding unchanged (ruling out a collapsed decoder
        // such as `if c == 1 { 0 } else { c }` that would silently drop `x = 6..=11`).
        if (-2_305_843_009_213_693_952..=2_305_843_009_213_693_951).contains(&c_raw)
            && p_raw < 4
            && r_raw < 2
        {
            assert_eq!(pt.c, c_raw);
            assert_eq!(pt.p, i64::from(p_raw));
            assert_eq!(pt.r, i64::from(r_raw));
            assert_eq!(
                pt.all_conditions_hold,
                lean_condition_premise_64(c_raw, i64::from(p_raw), i64::from(r_raw))
            );
            if pt.all_conditions_hold {
                assert!(pt.no_intermediate_wrap);
                assert_eq!(
                    i128::from(pt.word),
                    2 * (3 * i128::from(c_raw) + i128::from(p_raw)) + i128::from(r_raw)
                );
            }
        }

        let expected = lean_condition_premise_64(pt.c, pt.p, pt.r);
        assert_eq!(pt.all_conditions_hold, expected);
        if pt.all_conditions_hold {
            assert!(pt.no_intermediate_wrap);
            assert_eq!(
                i128::from(pt.word),
                2 * (3 * i128::from(pt.c) + i128::from(pt.p)) + i128::from(pt.r)
            );
        }
    }

    /// Ordinary path (`offset = 0`): verifies non-fallback branch execution and equivalence
    /// of emitted Rust conditions + 64-bit reconstruction with Lean's contract over all 2^65 carrier tuples.
    #[kani::proof]
    fn kani_ordinary_offset_zero_contract() {
        let enc = encode_cycled(64, trial_shape(0), all(64), Safeguard::Intact);
        assert!(!enc.entered_fallback);
        assert_eq!(enc.initial_origin, 0);
        assert!(enc.initial_bounds_fit_width);
        assert!(enc.initial_origin_fits_width);
        assert_eq!(enc.cycled_entries_recorded, 1);

        let c_raw: i64 = kani::any();
        let p_raw: u8 = kani::any();
        let r_raw: u8 = kani::any();
        verify_active_leaf_against_lean_contract(&enc, c_raw, p_raw, r_raw);
    }

    /// Fallback path (`offset = i64::MAX`): verifies that `!within((origin, origin), all(64))`
    /// alone triggers the zero-origin fallback (while `cycled.len()` is `1` on both paths, showing
    /// why a cycle count alone cannot distinguish the branch), and verifies the resulting encoding
    /// over all 2^65 carrier tuples.
    #[kani::proof]
    fn kani_fallback_offset_max_contract() {
        let enc0 = encode_cycled(64, trial_shape(0), all(64), Safeguard::Intact);
        let enc = encode_cycled(64, trial_shape(i64::MAX), all(64), Safeguard::Intact);
        assert_eq!(enc0.cycled_entries_recorded, enc.cycled_entries_recorded);
        assert!(enc.entered_fallback);
        assert_eq!(enc.initial_origin, 2 * i128::from(i64::MAX));
        assert!(enc.initial_bounds_fit_width);
        assert!(!enc.initial_origin_fits_width);

        let c_raw: i64 = kani::any();
        let p_raw: u8 = kani::any();
        let r_raw: u8 = kani::any();
        verify_active_leaf_against_lean_contract(&enc, c_raw, p_raw, r_raw);
    }

    /// Isolated mutation (`Safeguard::RemovedOriginCheck` at `offset = i64::MAX`):
    /// proves universally over ALL 2^66 carrier bit-assignments `(63-bit c, 2-bit p, 1-bit r)`
    /// that NO assignment satisfies the emitted conditions (`!pt.all_conditions_hold`),
    /// ruling out every alternative encoding for `MIN`, `-1`, `0`, `1`, `MAX`, and every `x: i64`.
    #[kani::proof]
    fn kani_mutated_missing_origin_guard_loses_all_encodings() {
        let enc = encode_cycled(64, trial_shape(i64::MAX), all(64), Safeguard::RemovedOriginCheck);
        assert!(!enc.entered_fallback);
        assert_eq!(enc.active_offset, i64::MAX);
        assert_eq!(enc.first, -4_611_686_018_427_387_904);
        assert_eq!(enc.last, -1_537_228_672_809_129_302);
        assert_eq!(enc.places, 63);
        assert_eq!(enc.sum_constant, -2);
        assert_eq!(enc.wide_bits, 66);

        let c_raw: i64 = kani::any();
        let p_raw: u8 = kani::any();
        let r_raw: u8 = kani::any();
        let pt = eval_cycled_64(&enc, c_raw, p_raw, r_raw);
        assert!(pt.wide_sum_fits_no_overflow);
        assert!(!pt.all_conditions_hold);
    }

    /// Negative control 1 (expected to FAIL in Kani): on the mutated `RemovedOriginCheck` copy
    /// at `offset = i64::MAX`, the canonical witness `(c = 0, p = 0, r = 0)` for `x = 0` no longer
    /// satisfies the emitted conditions (`witness_for_zero_must_survive` fails semantically;
    /// companion `kani_mutated_missing_origin_guard_loses_all_encodings` rules out all 2^66 alternatives).
    #[kani::proof]
    fn kani_negative_control_mutated_safeguard_rejected() {
        let enc = encode_cycled(64, trial_shape(i64::MAX), all(64), Safeguard::RemovedOriginCheck);
        let pt = eval_cycled_64(&enc, 0, 0, 0);
        assert!(pt.all_conditions_hold && pt.word == 0, "witness_for_zero_must_survive");
    }

    /// Negative control 2 (expected to FAIL in Kani): intact safeguard, but deliberately excluding
    /// `-1` (`c = -1, p = 2, r = 1`) fails `witness_for_minus_one_must_survive` semantically;
    /// companion `kani_deliberate_minus_one_has_no_alternative_encoding` rules out all 2^65 alternatives.
    #[kani::proof]
    fn kani_negative_control_deliberate_minus_one_excluded() {
        let enc = encode_cycled(64, trial_shape(0), all(64), Safeguard::DeliberateExcludeMinusOne);
        let pt = eval_cycled_64(&enc, -1, 2, 1);
        assert!(pt.all_conditions_hold && pt.word == -1, "witness_for_minus_one_must_survive");
    }

    /// Companion proof for Negative control 2: when `-1` is deliberately excluded by
    /// `!(c == -1 && p == 2 && r == 1)`, NO alternative `(c, p, r)` in the entire 2^65 carrier
    /// satisfies the emitted conditions and reconstructs `-1`.
    #[kani::proof]
    fn kani_deliberate_minus_one_has_no_alternative_encoding() {
        let enc = encode_cycled(64, trial_shape(0), all(64), Safeguard::DeliberateExcludeMinusOne);
        let c_raw: i64 = kani::any();
        let p_raw: u8 = kani::any();
        let r_raw: u8 = kani::any();
        let pt = eval_cycled_64(&enc, c_raw, p_raw, r_raw);
        assert!(!(pt.all_conditions_hold && pt.word == -1));
    }

    /// Premise-mismatch control (expected to PASS locally in Kani):
    /// changing just one shared premise (`width = 32` instead of `64`, covering BOTH
    /// `offset = 0` and `offset = i64::MAX` so `width` is the sole changed premise) produces a
    /// locally valid 32-bit Kani proof, which the hybrid Agreement Checker must reject when paired
    /// with the unchanged 64-bit Lean proof.
    #[kani::proof]
    fn kani_premise_control_width32_local_pass() {
        let enc0 = encode_cycled(32, trial_shape(0), all(32), Safeguard::Intact);
        let enc_max = encode_cycled(32, trial_shape(i64::MAX), all(32), Safeguard::Intact);
        assert!(!enc0.entered_fallback);
        assert!(enc_max.entered_fallback);
        assert_eq!(enc0.active_offset, 0);
        assert_eq!(enc_max.active_offset, 0);
        assert_eq!(enc0.first as i32, KANI_WIDTH32_MISMATCH_CONTRACT.cycle_first as i32);
        assert_eq!(enc0.last as i32, KANI_WIDTH32_MISMATCH_CONTRACT.cycle_last as i32);
        assert_eq!(enc0.places, KANI_WIDTH32_MISMATCH_CONTRACT.carrier_cycles_signed_bits);
        assert_eq!((enc_max.first, enc_max.last, enc_max.places), (enc0.first, enc0.last, enc0.places));

        let c_raw: i32 = kani::any();
        let p_raw: u8 = kani::any();
        let r_raw: u8 = kani::any();
        let (c0, p0, r0, word0, holds0) = eval_cycled_32(&enc0, c_raw, p_raw, r_raw);
        let (cm, pm, rm, wordm, holdsm) = eval_cycled_32(&enc_max, c_raw, p_raw, r_raw);
        assert_eq!((c0, p0, r0, word0, holds0), (cm, pm, rm, wordm, holdsm));

        if (-(1i32 << 29)..=(1i32 << 29) - 1).contains(&c_raw) && p_raw < 4 && r_raw < 2 {
            assert_eq!((c0, p0, r0), (c_raw, i32::from(p_raw), i32::from(r_raw)));
        }

        let exact = 6 * i128::from(c0) + 2 * i128::from(p0) + i128::from(r0);
        let expected = -357_913_942 <= c0
            && c0 <= 357_913_941
            && (0..3).contains(&p0)
            && (0..2).contains(&r0)
            && (i128::from(i32::MIN)..=i128::from(i32::MAX)).contains(&exact);
        assert_eq!(holds0, expected);
        if holds0 {
            assert_eq!(i128::from(word0), exact);
        }
    }
}
