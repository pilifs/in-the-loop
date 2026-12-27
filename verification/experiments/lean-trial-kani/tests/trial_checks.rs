use lean_trial_kani::binding::{
    self, verify_pinned_source_digests, ACTUAL_BITS_BOUNDS_GIT_BLOB, ACTUAL_BITS_CYCLES_GIT_BLOB,
    ACTUAL_BMC_BITS_GIT_BLOB, ACTUAL_BMC_CYCLES_GIT_BLOB, ACTUAL_BMC_SUMS_GIT_BLOB,
    ACTUAL_LIB_CARGO_LOCK_GIT_BLOB, ACTUAL_LIB_CARGO_TOML_GIT_BLOB, ACTUAL_LIB_SRC_GIT_TREE,
    ACTUAL_WHOLE_JAVA_GIT_BLOB, PINNED_BITS_BOUNDS_GIT_BLOB, PINNED_BITS_CYCLES_GIT_BLOB,
    PINNED_BMC_BITS_GIT_BLOB, PINNED_BMC_CYCLES_GIT_BLOB, PINNED_BMC_SUMS_GIT_BLOB,
    PINNED_LIB_CARGO_LOCK_GIT_BLOB, PINNED_LIB_CARGO_TOML_GIT_BLOB, PINNED_LIB_SRC_GIT_TREE,
    PINNED_WHOLE_JAVA_GIT_BLOB,
};
use lean_trial_kani::bitblasted_ref::{check_bitblasted_has_room_for, run_bitblasted_at_witness};
use lean_trial_kani::word_slice::{
    evaluate_trial_request_at_witness, witness_parts_for_x, Blaster,
};

fn sample_points_64() -> Vec<i64> {
    let mut pts = vec![i64::MIN, i64::MIN + 1, -7, -6, -5, -2, -1, 0, 1, 2, 5, 6, 7, i64::MAX - 1, i64::MAX];
    for shift in 1..63 {
        let p = 1i64 << shift;
        for d in [-6, -2, -1, 0, 1, 2, 6] {
            pts.push(p.wrapping_add(d));
            pts.push((-p).wrapping_add(d));
        }
    }
    // 1,024 deterministic SplitMix64 pseudo-random signed 64-bit points.
    let mut state: u64 = 0x9e37_79b9_7f4a_7c15;
    for _ in 0..1024 {
        state = state.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut z = state;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^= z >> 31;
        pts.push(z as i64);
    }
    pts
}

#[test]
fn pinned_trial_reference_digests_match() {
    verify_pinned_source_digests();
    assert_eq!(ACTUAL_LIB_SRC_GIT_TREE, PINNED_LIB_SRC_GIT_TREE);
    assert_eq!(ACTUAL_BITS_CYCLES_GIT_BLOB, PINNED_BITS_CYCLES_GIT_BLOB);
    assert_eq!(ACTUAL_BMC_CYCLES_GIT_BLOB, PINNED_BMC_CYCLES_GIT_BLOB);
    assert_eq!(ACTUAL_BITS_BOUNDS_GIT_BLOB, PINNED_BITS_BOUNDS_GIT_BLOB);
    assert_eq!(ACTUAL_BMC_SUMS_GIT_BLOB, PINNED_BMC_SUMS_GIT_BLOB);
    assert_eq!(ACTUAL_BMC_BITS_GIT_BLOB, PINNED_BMC_BITS_GIT_BLOB);
    assert_eq!(ACTUAL_LIB_CARGO_TOML_GIT_BLOB, PINNED_LIB_CARGO_TOML_GIT_BLOB);
    assert_eq!(ACTUAL_LIB_CARGO_LOCK_GIT_BLOB, PINNED_LIB_CARGO_LOCK_GIT_BLOB);
    assert_eq!(ACTUAL_WHOLE_JAVA_GIT_BLOB, PINNED_WHOLE_JAVA_GIT_BLOB);
    assert!(!binding::USING_CUSTOM_BMC_ROOT);
    assert!(!binding::BRANCH_INSTRUMENTED);
}

#[test]
fn word_slice_matches_full_bitblasted_blaster_width_64_and_8() {
    verify_pinned_source_digests();
    // Verify `has_room_for` agreement (including solver transcript gate).
    assert_eq!(check_bitblasted_has_room_for(), (true, false));
    assert!(Blaster::new().check_has_room_for(3));
    assert!(!Blaster::with_transcript().check_has_room_for(3));
    assert!(!Blaster::with_words_mode().check_has_room_for(3));

    let pts = sample_points_64();
    for offset in [0i64, i64::MAX] {
        // Build bit-blasted circuit once to check exact `defs` table size (`803` = 2 reserved
        // + 65 `Def::Input` bits + 736 Tseitin gates) & CNF clause count (`2,515`),
        // and cross-check 1,907 sample evaluations (1,873 distinct `i64` values) per offset.
        let bb0 = run_bitblasted_at_witness(64, offset, [0, 0, 0]);
        assert_eq!(bb0.defs_len, 803);
        assert_eq!(bb0.clauses, 2515);

        for &x in &pts {
            let (c, p, r) = witness_parts_for_x(x);
            let ws = evaluate_trial_request_at_witness(64, offset, [c, p, r]);
            let bb = run_bitblasted_at_witness(64, offset, [c, p, r]);

            assert_eq!(ws.fresh_widths, bb.fresh_widths);
            assert_eq!(ws.condition_count, bb.condition_count);
            assert_eq!(ws.sum_constant, bb.sum_constant);
            assert_eq!(ws.sum_coeffs, bb.sum_coeffs);
            assert_eq!(ws.cycled_count, bb.cycled_count);
            assert_eq!(ws.positions_count, bb.positions_count);
            assert_eq!(ws.all_conditions_hold, bb.all_conditions_hold);
            assert_eq!(ws.reconstructed, bb.reconstructed);
            assert!(ws.all_conditions_hold, "failed at x={x}, offset={offset}");
            assert_eq!(ws.reconstructed, x);
        }

        // Also cross-check 64 boundary raw `(c, p, r)` tuples per offset (128 evaluations total),
        // mixing valid in-domain tuples, invalid position `p = 3`, out-of-bounds cycles `c < first`
        // and `c > last`, and edge-cycle `sum_fits` overflow tuples, so both true and false condition
        // evaluations and wrapped reconstructions agree bit-for-bit with the 736-gate circuit.
        let min_62 = -(1i64 << 61);
        let max_62 = (1i64 << 61) - 1;
        let first_64 = -1_537_228_672_809_129_302i64;
        let last_64 = 1_537_228_672_809_129_301i64;
        for c in [min_62, first_64 - 1, first_64, -1, 0, last_64, last_64 + 1, max_62] {
            for p in 0..=3 {
                for r in 0..=1 {
                    let ws = evaluate_trial_request_at_witness(64, offset, [c, p, r]);
                    let bb = run_bitblasted_at_witness(64, offset, [c, p, r]);
                    assert_eq!(ws.all_conditions_hold, bb.all_conditions_hold, "tuple=({c},{p},{r})");
                    assert_eq!(ws.reconstructed, bb.reconstructed, "tuple=({c},{p},{r})");
                    if p == 3 || c < first_64 || c > last_64 {
                        assert!(!ws.all_conditions_hold);
                    }
                }
            }
        }
    }

    // Exhaustive cross-check of all 256 signed 8-bit inputs (`width = 8`).
    for offset in [0i64, i64::from(i8::MAX)] {
        for x8 in i8::MIN..=i8::MAX {
            let x = i64::from(x8);
            let (c, p, r) = witness_parts_for_x(x);
            let ws = evaluate_trial_request_at_witness(8, offset, [c, p, r]);
            let bb = run_bitblasted_at_witness(8, offset, [c, p, r]);
            assert_eq!(ws.fresh_widths, [6, 2, 1]);
            assert_eq!(ws.fresh_widths, bb.fresh_widths);
            assert_eq!(ws.condition_count, bb.condition_count);
            assert_eq!(ws.sum_constant, bb.sum_constant);
            assert_eq!(ws.all_conditions_hold, bb.all_conditions_hold);
            assert!(ws.all_conditions_hold);
            assert_eq!(ws.reconstructed as i8, x8);
            assert_eq!(bb.reconstructed as i8, x8);
        }
    }
}

#[test]
fn independent_arithmetic_verifies_safeguard_removed_domain_loss() {
    verify_pinned_source_digests();
    // Original production arithmetic (`cycles.rs:109-127`, `sums.rs:47,169`):
    // width = 64, least = -2^63, most = 2^63 - 1, unit = {size: 2, constant: 0}, size = 3, offset = i64::MAX.
    let (least, most): (i128, i128) = (i128::from(i64::MIN), i128::from(i64::MAX));
    let ends = (least.div_euclid(2), most.div_euclid(2));
    assert_eq!(ends, (-4_611_686_018_427_387_904, 4_611_686_018_427_387_903));

    let from = i128::from(i64::MAX);
    let first = (ends.0 - from).div_euclid(3);
    let last = (ends.1 - from).div_euclid(3);
    assert_eq!(first, -4_611_686_018_427_387_904); // -2^62 (within i64!)
    assert_eq!(last, -1_537_228_672_809_129_302); // within i64!

    let origin = from * 2;
    assert_eq!(origin, (1i128 << 64) - 2);
    assert!(origin > i128::from(i64::MAX)); // caught ONLY by `!within((origin, origin), all(64))`!

    // Without `!within((origin, origin), all(64))`, `2 * (2^63 - 1)` wraps modulo 2^64 to `-2`:
    let wrapped_const = ((origin << 64) >> 64) as i128;
    assert_eq!(wrapped_const, -2);

    // Over all `first <= c <= last`, `0 <= p <= 2`, `0 <= r <= 1`:
    let min_sum = wrapped_const + 6 * first;
    let max_sum = wrapped_const + 6 * last + 2 * 2 + 1;
    assert_eq!(max_sum, i128::from(i64::MIN) - 1); // 1 below i64::MIN!
    assert!(min_sum > -(1i128 << 65)); // does not wrap at `wide = 66` bits!

    // Exercise both concrete failure causes explicitly:
    // 1. `x = 0`: witness `(0, 0, 0)` violates `c <= last` while `sum = -2` fits `i64`.
    let (c0, p0, r0) = witness_parts_for_x(0);
    assert_eq!((c0, p0, r0), (0, 0, 0));
    assert!(i128::from(c0) > last);
    let sum0 = wrapped_const + 6 * i128::from(c0) + 2 * i128::from(p0) + i128::from(r0);
    assert!(sum0 >= i128::from(i64::MIN) && sum0 <= i128::from(i64::MAX));

    // 2. `x = i64::MIN`: witness `(last, 2, 0)` satisfies `first <= c <= last` while `sum = i64::MIN - 2` overflows `i64`.
    let (cm, pm, rm) = witness_parts_for_x(i64::MIN);
    assert_eq!((i128::from(cm), pm, rm), (last, 2, 0));
    assert!(first <= i128::from(cm) && i128::from(cm) <= last);
    let summ = wrapped_const + 6 * i128::from(cm) + 2 * i128::from(pm) + i128::from(rm);
    assert_eq!(summ, i128::from(i64::MIN) - 2);
}
