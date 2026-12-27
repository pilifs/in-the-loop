//! Q115 Kani verification trial for `jvmcontract::bmc::bits::Blaster::cycled`.
//!
//! Mechanically binds the production cycle-encoding rule (`lib/src/bmc/bits/cycles.rs`),
//! range arithmetic (`lib/src/bmc/bits/bounds.rs`), and modular wrap (`lib/src/bmc/sums.rs`)
//! into a zero-dependency word-level harness verifiable by Kani 0.69.0 (CBMC 6.11.0),
//! and cross-checks it under `cargo test` against the full 11-file bit-blasted `Blaster`.

#![allow(dead_code, unused_imports, private_interfaces)]

pub mod binding {
    include!(concat!(env!("OUT_DIR"), "/source_binding.rs"));

    pub const fn str_eq(a: &str, b: &str) -> bool {
        let (ab, bb) = (a.as_bytes(), b.as_bytes());
        if ab.len() != bb.len() {
            return false;
        }
        let mut i = 0;
        while i < ab.len() {
            if ab[i] != bb[i] {
                return false;
            }
            i += 1;
        }
        true
    }

    pub const LIB_SRC_TREE_MATCHES: bool =
        str_eq(ACTUAL_LIB_SRC_GIT_TREE, PINNED_LIB_SRC_GIT_TREE);
    pub const CYCLES_BLOB_MATCHES: bool =
        str_eq(ACTUAL_BITS_CYCLES_GIT_BLOB, PINNED_BITS_CYCLES_GIT_BLOB);
    pub const CALLER_BLOB_MATCHES: bool =
        str_eq(ACTUAL_BMC_CYCLES_GIT_BLOB, PINNED_BMC_CYCLES_GIT_BLOB);
    pub const BOUNDS_BLOB_MATCHES: bool =
        str_eq(ACTUAL_BITS_BOUNDS_GIT_BLOB, PINNED_BITS_BOUNDS_GIT_BLOB);
    pub const SUMS_BLOB_MATCHES: bool =
        str_eq(ACTUAL_BMC_SUMS_GIT_BLOB, PINNED_BMC_SUMS_GIT_BLOB);
    pub const BITS_BLOB_MATCHES: bool =
        str_eq(ACTUAL_BMC_BITS_GIT_BLOB, PINNED_BMC_BITS_GIT_BLOB);
    pub const CARGO_TOML_BLOB_MATCHES: bool =
        str_eq(ACTUAL_LIB_CARGO_TOML_GIT_BLOB, PINNED_LIB_CARGO_TOML_GIT_BLOB);
    pub const CARGO_LOCK_BLOB_MATCHES: bool =
        str_eq(ACTUAL_LIB_CARGO_LOCK_GIT_BLOB, PINNED_LIB_CARGO_LOCK_GIT_BLOB);
    pub const WHOLE_JAVA_BLOB_MATCHES: bool =
        str_eq(ACTUAL_WHOLE_JAVA_GIT_BLOB, PINNED_WHOLE_JAVA_GIT_BLOB);

    /// Asserts that all bound production files (including `sums.rs`, `bits.rs`, and the full
    /// `lib/src` Git tree) match the pinned trial reference
    /// (`3452baff566016cbe55e4701094d2ba9606e7d02`), unless explicitly overridden
    /// (`LEAN_TRIAL_KANI_ALLOW_CHANGED_DIGEST=1`) in a disposable mutation control.
    /// Uses `const` string comparison so CBMC never unwinds a 40-byte runtime `memcmp`.
    pub fn verify_pinned_source_digests() {
        if ALLOW_CHANGED_DIGEST {
            return;
        }
        assert!(
            !BRANCH_INSTRUMENTED,
            "disposable branch instrumentation active on non-disposable check"
        );
        assert!(
            CYCLES_BLOB_MATCHES,
            "stale evidence: lib/src/bmc/bits/cycles.rs Git blob changed from pinned trial revision"
        );
        assert!(
            CALLER_BLOB_MATCHES,
            "stale evidence: lib/src/bmc/cycles.rs Git blob changed from pinned trial revision"
        );
        assert!(
            BOUNDS_BLOB_MATCHES,
            "stale evidence: lib/src/bmc/bits/bounds.rs Git blob changed from pinned trial revision"
        );
        assert!(
            SUMS_BLOB_MATCHES,
            "stale evidence: lib/src/bmc/sums.rs Git blob changed from pinned trial revision"
        );
        assert!(
            BITS_BLOB_MATCHES,
            "stale evidence: lib/src/bmc/bits.rs Git blob changed from pinned trial revision"
        );
        assert!(
            LIB_SRC_TREE_MATCHES,
            "stale evidence: lib/src Git tree changed from pinned trial revision"
        );
        assert!(
            CARGO_TOML_BLOB_MATCHES,
            "stale evidence: lib/Cargo.toml Git blob changed from pinned trial revision"
        );
        assert!(
            CARGO_LOCK_BLOB_MATCHES,
            "stale evidence: lib/Cargo.lock Git blob changed from pinned trial revision"
        );
        assert!(
            WHOLE_JAVA_BLOB_MATCHES,
            "stale evidence: Whole.java Git blob changed from pinned trial revision"
        );
    }
}

#[cfg(not(kani))]
pub mod bitblasted_ref;

pub mod word_slice {
    pub mod transcript {
        pub struct Transcript;
    }

    /// Fixed-capacity stack vector `SmallVec<N, T>` keeping every array <= 16 scalar leaves
    /// (well within CBMC 6.11.0's default 64-element field-sensitivity limit, zero heap `malloc`).
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct SmallVec<const N: usize, T> {
        data: [T; N],
        len: usize,
    }

    impl<const N: usize, T: Copy + Default> Default for SmallVec<N, T> {
        fn default() -> Self {
            Self::new()
        }
    }

    impl<const N: usize, T: Copy + Default> SmallVec<N, T> {
        #[inline]
        pub fn new() -> Self {
            SmallVec {
                data: [T::default(); N],
                len: 0,
            }
        }

        #[inline]
        pub fn len(&self) -> usize {
            self.len
        }

        #[inline]
        pub fn is_empty(&self) -> bool {
            self.len == 0
        }

        #[inline]
        pub fn get_at(&self, idx: usize) -> &T {
            assert!(idx < self.len, "SmallVec index out of bounds");
            &self.data[idx]
        }

        #[inline]
        pub fn push(&mut self, val: T) {
            let pos = self.len;
            assert!(pos < N, "SmallVec capacity exceeded");
            self.data[pos] = val;
            self.len = pos + 1;
        }

        #[inline]
        pub fn iter(&self) -> SmallIter<'_, N, T> {
            SmallIter {
                vec: self,
                start: 0,
                end: self.len,
            }
        }

        #[inline]
        pub fn extend<I: IntoIterator<Item = T>>(&mut self, iter: I) {
            for item in iter {
                self.push(item);
            }
        }

        #[inline]
        pub fn retain<F: FnMut(&T) -> bool>(&mut self, mut f: F) {
            let old_len = self.len;
            let mut out = Self::new();
            let mut i = 0;
            while i < old_len {
                let item = self.data[i];
                if f(&item) {
                    out.push(item);
                }
                i += 1;
            }
            *self = out;
        }
    }

    impl<const N: usize, T: Copy + Default> std::ops::Index<usize> for SmallVec<N, T> {
        type Output = T;
        #[inline]
        fn index(&self, index: usize) -> &Self::Output {
            self.get_at(index)
        }
    }

    impl<const N: usize, T: Copy + Default> FromIterator<T> for SmallVec<N, T> {
        #[inline]
        fn from_iter<I: IntoIterator<Item = T>>(iter: I) -> Self {
            let mut out = Self::new();
            for item in iter {
                out.push(item);
            }
            out
        }
    }

    pub struct SmallIter<'a, const N: usize, T> {
        vec: &'a SmallVec<N, T>,
        start: usize,
        end: usize,
    }

    impl<'a, const N: usize, T: Copy + Default> Iterator for SmallIter<'a, N, T> {
        type Item = &'a T;
        #[inline]
        fn next(&mut self) -> Option<Self::Item> {
            if self.start < self.end {
                let idx = self.start;
                self.start += 1;
                Some(self.vec.get_at(idx))
            } else {
                None
            }
        }
    }

    impl<'a, const N: usize, T: Copy + Default> DoubleEndedIterator for SmallIter<'a, N, T> {
        #[inline]
        fn next_back(&mut self) -> Option<Self::Item> {
            if self.start < self.end {
                self.end -= 1;
                Some(self.vec.get_at(self.end))
            } else {
                None
            }
        }
    }

    impl<'a, const N: usize, T: Copy + Default> IntoIterator for &'a SmallVec<N, T> {
        type Item = &'a T;
        type IntoIter = SmallIter<'a, N, T>;
        #[inline]
        fn into_iter(self) -> Self::IntoIter {
            self.iter()
        }
    }

    #[macro_export]
    macro_rules! svec {
        () => { $crate::word_slice::SmallVec::new() };
        ($($x:expr),+ $(,)?) => {{
            let mut v = $crate::word_slice::SmallVec::new();
            $( v.push($x); )+
            v
        }};
    }

    pub mod sums {
        use super::bits::{Bits, BitsKind};

        include!(concat!(env!("OUT_DIR"), "/sums_core.rs"));

        pub const MAX_NODES: usize = 16;

        /// Exact signed `i128` multiplication for bounded trial factors (`|factor| < 16`),
        /// avoiding 256-bit hardware multiplier circuits in CBMC while preserving exact
        /// `i128::checked_mul` overflow semantics.
        #[inline]
        pub(super) fn checked_mul_small(v: i128, factor: i128) -> Option<i128> {
            let mag = factor.unsigned_abs();
            assert!(mag < 16, "trial slice factor magnitude < 16");
            let v1 = v;
            let v2 = v1.checked_add(v1);
            let v4 = v2.and_then(|c| c.checked_add(c));
            let v8 = v4.and_then(|c| c.checked_add(c));
            let mut acc: i128 = 0;
            if (mag & 1) != 0 {
                acc = acc.checked_add(v1)?;
            }
            if (mag & 2) != 0 {
                acc = acc.checked_add(v2?)?;
            }
            if (mag & 4) != 0 {
                acc = acc.checked_add(v4?)?;
            }
            if (mag & 8) != 0 {
                acc = acc.checked_add(v8?)?;
            }
            if factor < 0 {
                acc.checked_neg()
            } else {
                Some(acc)
            }
        }

        /// Dense 4-word `Sum` (`constant + k0*w0 + k1*w1 + k2*w2 + k3*w3`), loop-free in `plus`
        /// and without `#[derive(PartialEq)]` byte-by-byte `memcmp`.
        #[derive(Clone, Copy, Debug, Default, Eq)]
        pub struct Sum {
            pub constant: i128,
            pub k0: i128,
            pub k1: i128,
            pub k2: i128,
            pub k3: i128,
        }

        impl PartialEq for Sum {
            #[inline]
            fn eq(&self, other: &Self) -> bool {
                self.constant == other.constant && self.same_terms(other)
            }
        }

        impl Sum {
            fn word(id: u32) -> Sum {
                let mut s = Sum::default();
                match id {
                    0 => s.k0 = 1,
                    1 => s.k1 = 1,
                    2 => s.k2 = 1,
                    3 => s.k3 = 1,
                    _ => panic!("increase Sum word slots"),
                }
                s
            }

            pub(super) fn of_constant(constant: i128) -> Sum {
                Sum {
                    constant,
                    ..Default::default()
                }
            }

            pub(super) fn constant(&self) -> i128 {
                self.constant
            }

            pub(super) fn is_pure_constant(&self) -> bool {
                self.k0 == 0 && self.k1 == 0 && self.k2 == 0 && self.k3 == 0
            }

            pub(super) fn coeff_of(&self, id: usize) -> i128 {
                match id {
                    0 => self.k0,
                    1 => self.k1,
                    2 => self.k2,
                    3 => self.k3,
                    _ => 0,
                }
            }

            pub(super) fn same_terms(&self, other: &Sum) -> bool {
                self.k0 == other.k0
                    && self.k1 == other.k1
                    && self.k2 == other.k2
                    && self.k3 == other.k3
            }

            #[inline]
            fn plus(
                &self,
                k: i128,
                other: &Sum,
                l: i128,
                reduce: impl Fn(i128) -> i128,
            ) -> Option<Sum> {
                let of = |x: i128, y: i128| {
                    Some(reduce(
                        checked_mul_small(x, k)?.checked_add(checked_mul_small(y, l)?)?,
                    ))
                };
                Some(Sum {
                    constant: of(self.constant, other.constant)?,
                    k0: of(self.k0, other.k0)?,
                    k1: of(self.k1, other.k1)?,
                    k2: of(self.k2, other.k2)?,
                    k3: of(self.k3, other.k3)?,
                })
            }
        }

        fn static_bounds_of(x: &Bits) -> (i128, i128) {
            let w = x.len();
            match x.unpack() {
                BitsKind::Const(v) => {
                    let wv = wrap(i128::from(v), w);
                    (wv, wv)
                }
                BitsKind::Fresh { places, .. } | BitsKind::Sext { places, .. } => {
                    let p = (places as usize).min(w);
                    let end = 1i128 << (p - 1);
                    (-end, end - 1)
                }
                BitsKind::Zext { places, .. } => {
                    let p = places as usize;
                    if p >= w {
                        let end = 1i128 << (w - 1);
                        (-end, end - 1)
                    } else {
                        (0, (1i128 << p) - 1)
                    }
                }
                BitsKind::Expr(_) => {
                    let end = 1i128 << (w - 1);
                    (-end, end - 1)
                }
            }
        }

        fn value(x: &Bits) -> Option<i128> {
            match x.unpack() {
                BitsKind::Const(v) => Some(wrap(i128::from(v), x.len())),
                _ => None,
            }
        }

        /// Structure-of-arrays `Sums`: every array has <= 16 primitive scalar leaves (<= 64).
        pub(super) struct Sums {
            words: [Bits; 4],
            pub(super) words_len: usize,
            has_word_id: [bool; MAX_NODES],
            node_word_id: [u32; MAX_NODES],
            has_sum: [bool; MAX_NODES],
            sum_const: [i128; MAX_NODES],
            sum_k0: [i128; MAX_NODES],
            sum_k1: [i128; MAX_NODES],
            sum_k2: [i128; MAX_NODES],
            sum_k3: [i128; MAX_NODES],
            has_exact: [bool; MAX_NODES],
            exact_low: [i128; MAX_NODES],
            exact_high: [i128; MAX_NODES],
            has_tightened: [bool; MAX_NODES],
            tight_low: [i128; MAX_NODES],
            tight_high: [i128; MAX_NODES],
        }

        impl Default for Sums {
            fn default() -> Self {
                Sums {
                    words: [Bits::default(); 4],
                    words_len: 0,
                    has_word_id: [false; MAX_NODES],
                    node_word_id: [0; MAX_NODES],
                    has_sum: [false; MAX_NODES],
                    sum_const: [0; MAX_NODES],
                    sum_k0: [0; MAX_NODES],
                    sum_k1: [0; MAX_NODES],
                    sum_k2: [0; MAX_NODES],
                    sum_k3: [0; MAX_NODES],
                    has_exact: [false; MAX_NODES],
                    exact_low: [0; MAX_NODES],
                    exact_high: [0; MAX_NODES],
                    has_tightened: [false; MAX_NODES],
                    tight_low: [0; MAX_NODES],
                    tight_high: [0; MAX_NODES],
                }
            }
        }

        impl Sums {
            fn load_sum(&self, nid: usize) -> Sum {
                Sum {
                    constant: self.sum_const[nid],
                    k0: self.sum_k0[nid],
                    k1: self.sum_k1[nid],
                    k2: self.sum_k2[nid],
                    k3: self.sum_k3[nid],
                }
            }

            fn store_sum(&mut self, nid: usize, s: Sum) {
                self.has_sum[nid] = true;
                self.sum_const[nid] = s.constant;
                self.sum_k0[nid] = s.k0;
                self.sum_k1[nid] = s.k1;
                self.sum_k2[nid] = s.k2;
                self.sum_k3[nid] = s.k3;
            }

            pub(super) fn tighten_bounds(&mut self, x: Bits, low: i128, high: i128) {
                let Some(nid) = x.node_id() else { return };
                let width = x.len();
                let used = 128 - high.max(-low - 1).leading_zeros() as usize;
                if used < width {
                    let size = 1i128 << used;
                    self.has_tightened[nid] = true;
                    self.tight_low[nid] = if low >= 0 { 0 } else { -size };
                    self.tight_high[nid] = if high < 0 { -1 } else { size - 1 };
                }
            }

            fn bounds(&self, x: &Bits) -> (i128, i128) {
                if let Some(nid) = x.node_id() {
                    if self.has_tightened[nid] {
                        return (self.tight_low[nid], self.tight_high[nid]);
                    }
                }
                static_bounds_of(x)
            }

            fn number(&mut self, x: &Bits) -> u32 {
                let nid = x.node_id().expect("non-constant node_id");
                if self.has_word_id[nid] {
                    return self.node_word_id[nid];
                }
                let id = self.words_len as u32;
                self.words[self.words_len] = *x;
                self.words_len += 1;
                self.has_word_id[nid] = true;
                self.node_word_id[nid] = id;
                id
            }

            pub(super) fn word_of(&self, id: u32) -> Bits {
                self.words[id as usize]
            }

            pub(super) fn of(&mut self, x: &Bits) -> Sum {
                if let Some(v) = value(x) {
                    return Sum::of_constant(v);
                }
                let nid = x.node_id().expect("non-constant node_id");
                if self.has_sum[nid] {
                    return self.load_sum(nid);
                }
                let sum = Sum::word(self.number(x));
                self.store_sum(nid, sum);
                sum
            }

            pub(super) fn limits(&mut self, x: &Bits) -> (i128, i128) {
                if let Some(v) = value(x) {
                    return (v, v);
                }
                let nid = x.node_id().expect("non-constant node_id");
                if self.has_exact[nid] {
                    return (self.exact_low[nid], self.exact_high[nid]);
                }
                let (low, high) = self.bounds(x);
                self.has_exact[nid] = true;
                self.exact_low[nid] = low;
                self.exact_high[nid] = high;
                (low, high)
            }

            pub(super) fn fits(&mut self, sum: &Sum, width: usize) -> bool {
                let (mut low, mut high) = (sum.constant(), sum.constant());
                let mut id = 0usize;
                while id < self.words_len {
                    let k = sum.coeff_of(id);
                    if k != 0 {
                        let word = self.word_of(id as u32);
                        let (least, most) = self.limits(&word);
                        let (Some(one), Some(other)) =
                            (checked_mul_small(least, k), checked_mul_small(most, k))
                        else {
                            return false;
                        };
                        let (Some(nl), Some(nh)) =
                            (low.checked_add(one.min(other)), high.checked_add(one.max(other)))
                        else {
                            return false;
                        };
                        low = nl;
                        high = nh;
                    }
                    id += 1;
                }
                low == wrap(low, width) && high == wrap(high, width)
            }

            pub(super) fn reach(
                &mut self,
                a: &Bits,
                k: i128,
                b: &Bits,
                l: i128,
            ) -> Option<(i128, i128)> {
                let ((a_low, a_high), (b_low, b_high)) = (self.limits(a), self.limits(b));
                let ends = |low: i128, high: i128, f: i128| -> Option<(i128, i128)> {
                    let (p1, p2) = (checked_mul_small(low, f)?, checked_mul_small(high, f)?);
                    Some((p1.min(p2), p1.max(p2)))
                };
                let ((low, high), (l_low, l_high)) =
                    (ends(a_low, a_high, k)?, ends(b_low, b_high, l)?);
                let (low, high) = (low.checked_add(l_low)?, high.checked_add(l_high)?);
                (low == wrap(low, a.len()) && high == wrap(high, a.len())).then_some((low, high))
            }

            pub(super) fn find(
                &mut self,
                a: &Bits,
                k: i128,
                b: &Bits,
                l: i128,
            ) -> Result<Bits, Option<Sum>> {
                let width = a.len();
                let (x, y) = (self.of(a), self.of(b));
                let Some(sum) = x.plus(k, &y, l, |v| wrap(v, width)) else {
                    return Err(None);
                };
                if sum.is_pure_constant() {
                    return Ok(Bits::constant(sum.constant() as i64, width));
                }
                Err(Some(sum))
            }

            pub(super) fn record(
                &mut self,
                x: &Bits,
                sum: Option<Sum>,
                a: &Bits,
                k: i128,
                b: &Bits,
                l: i128,
            ) {
                if value(x).is_some() {
                    return;
                }
                let nid = x.node_id().expect("non-constant node_id");
                if self.has_sum[nid] {
                    return;
                }
                let (mut low, mut high) = self.bounds(x);
                let (al, ah) = self.limits(a);
                let (bl, bh) = self.limits(b);
                if let (Some(ka1), Some(ka2), Some(lb1), Some(lb2)) = (
                    checked_mul_small(al, k),
                    checked_mul_small(ah, k),
                    checked_mul_small(bl, l),
                    checked_mul_small(bh, l),
                ) {
                    if let (Some(least), Some(most)) = (
                        ka1.min(ka2).checked_add(lb1.min(lb2)),
                        ka1.max(ka2).checked_add(lb1.max(lb2)),
                    ) {
                        if least == wrap(least, x.len()) && most == wrap(most, x.len()) {
                            low = low.max(least);
                            high = high.min(most);
                        }
                    }
                }
                self.has_exact[nid] = true;
                self.exact_low[nid] = low;
                self.exact_high[nid] = high;

                let sum = match sum {
                    Some(sum) => sum,
                    None => Sum::word(self.number(x)),
                };
                self.store_sum(nid, sum);
            }

            pub(super) fn equal(&mut self, a: &Bits, b: &Bits) -> Option<bool> {
                let (sa, sb) = (self.of(a), self.of(b));
                if sa == sb {
                    Some(true)
                } else if sa.same_terms(&sb) {
                    Some(false)
                } else {
                    None
                }
            }
        }
    }

    pub mod bits {
        pub(super) use crate::svec;
        pub(super) use crate::word_slice::SmallVec;
        use super::sums::{checked_mul_small, wrap, Sum, Sums, MAX_NODES};

        pub type Lit = i32;
        pub const TRUE: Lit = 1;
        pub const FALSE: Lit = -1;

        pub(super) fn is_const(l: Lit) -> bool {
            l == TRUE || l == FALSE
        }

        #[derive(Clone, Copy, PartialEq, Eq, Debug)]
        pub enum BitsKind {
            Const(i64),
            Fresh { slot: u8, places: u8 },
            Sext { slot: u8, places: u8 },
            Zext { slot: u8, places: u8 },
            Expr(u8),
        }

        /// Single-scalar (`u128`) packed `Bits` representation so nested `SmallVec<2, Unit<Bits>>`
        /// has 15 scalar leaves (<= 64) and `Bits == Bits` uses a single integer comparison.
        #[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
        pub struct Bits(u128);

        impl Default for Bits {
            #[inline]
            fn default() -> Self {
                Self::constant(0, 64)
            }
        }

        pub struct BitsLitIter(Option<Lit>);
        impl Iterator for BitsLitIter {
            type Item = &'static Lit;
            #[inline]
            fn next(&mut self) -> Option<Self::Item> {
                static LITS: [Lit; 8] = [-1, 0, 1, 2, 3, 4, 5, 6];
                let l = self.0.take()?;
                Some(&LITS[(l + 1) as usize])
            }
        }

        impl Bits {
            #[inline]
            fn pack(val: u64, tag: u8, width: u8, node: u8, a0: u8, a1: u8, leaf: Lit) -> Self {
                let l16 = (leaf as i16 as u16) as u128;
                Bits(
                    (val as u128)
                        | ((tag as u128) << 64)
                        | ((width as u128) << 72)
                        | ((node as u128) << 80)
                        | ((a0 as u128) << 88)
                        | ((a1 as u128) << 96)
                        | (l16 << 104),
                )
            }

            #[inline]
            pub(super) fn constant(value: i64, width: usize) -> Self {
                let wval = wrap(i128::from(value), width) as i64;
                Self::pack(wval as u64, 0, width as u8, u8::MAX, 0, 0, FALSE)
            }

            #[inline]
            pub(super) fn unpack(&self) -> BitsKind {
                let val = (self.0 as u64) as i64;
                let tag = ((self.0 >> 64) & 0xFF) as u8;
                let a0 = ((self.0 >> 88) & 0xFF) as u8;
                let a1 = ((self.0 >> 96) & 0xFF) as u8;
                match tag {
                    0 => BitsKind::Const(val),
                    1 => BitsKind::Fresh {
                        slot: a0,
                        places: a1,
                    },
                    2 => BitsKind::Sext {
                        slot: a0,
                        places: a1,
                    },
                    3 => BitsKind::Zext {
                        slot: a0,
                        places: a1,
                    },
                    _ => BitsKind::Expr(a0),
                }
            }

            #[inline]
            pub(super) fn leaf_lit(&self) -> Lit {
                (((self.0 >> 104) & 0xFFFF) as u16 as i16) as Lit
            }

            #[inline]
            pub(super) fn node_id(&self) -> Option<usize> {
                let n = ((self.0 >> 80) & 0xFF) as u8;
                if n == u8::MAX {
                    None
                } else {
                    Some(n as usize)
                }
            }

            #[inline]
            pub fn len(&self) -> usize {
                ((self.0 >> 72) & 0xFF) as usize
            }

            #[inline]
            pub fn is_empty(&self) -> bool {
                self.len() == 0
            }

            #[inline]
            pub fn iter(&self) -> BitsLitIter {
                BitsLitIter(Some(self.leaf_lit()))
            }
        }

        pub mod bounds {
            include!(concat!(env!("OUT_DIR"), "/bounds_slice.rs"));
        }

        pub mod cycles {
            include!(concat!(env!("OUT_DIR"), "/cycles_slice.rs"));

            impl<W: Copy + Default> Copy for Unit<W> {}
            impl<W: Copy + Default> Default for Unit<W> {
                fn default() -> Self {
                    Unit {
                        size: 1,
                        constant: 0,
                        words: SmallVec::new(),
                    }
                }
            }
            impl Clone for Cycled {
                fn clone(&self) -> Self {
                    *self
                }
            }
            impl Copy for Cycled {}
            impl Default for Cycled {
                fn default() -> Self {
                    Cycled {
                        word: Bits::default(),
                        parts: SmallVec::new(),
                    }
                }
            }
            impl Clone for Position {
                fn clone(&self) -> Self {
                    *self
                }
            }
            impl Copy for Position {}
            impl Default for Position {
                fn default() -> Self {
                    Position {
                        word: Bits::default(),
                        size: 1,
                        in_cycle: false,
                    }
                }
            }
        }

        pub(super) fn full_range(width: usize) -> bounds::Range {
            bounds::all(width)
        }
        pub(super) use cycles::{Shape, Unit};

        #[derive(Default)]
        pub struct LeafFlags {
            vars: [usize; 8],
            flags: [cycles::Of; 8],
            len: usize,
        }

        impl LeafFlags {
            pub fn insert(&mut self, var: usize, flag: cycles::Of) {
                let mut i = 0;
                while i < self.len {
                    if self.vars[i] == var {
                        self.flags[i] = flag;
                        return;
                    }
                    i += 1;
                }
                self.vars[self.len] = var;
                self.flags[self.len] = flag;
                self.len += 1;
            }
        }

        #[inline]
        fn wrap_fast(v: i128, width: usize) -> i128 {
            match width {
                1 => (v << 127) >> 127,
                2 => (v << 126) >> 126,
                6 => (v << 122) >> 122,
                7 => (v << 121) >> 121,
                8 => (v << 120) >> 120,
                9 => (v << 119) >> 119,
                10 => (v << 118) >> 118,
                32 => (v << 96) >> 96,
                62 => (v << 66) >> 66,
                63 => (v << 65) >> 65,
                64 => (v << 64) >> 64,
                65 => (v << 63) >> 63,
                66 => (v << 62) >> 62,
                67 => (v << 61) >> 61,
                128 => v,
                _ => {
                    assert!(width > 0 && width < 128);
                    wrap(v, width)
                }
            }
        }

        #[inline]
        fn mul_by_factor(v: i128, k: i128) -> i128 {
            match k {
                0 => 0,
                1 => v,
                2 => v.wrapping_shl(1),
                3 => v.wrapping_shl(1).wrapping_add(v),
                6 => v.wrapping_shl(2).wrapping_add(v.wrapping_shl(1)),
                -1 => v.wrapping_neg(),
                -2 => v.wrapping_shl(1).wrapping_neg(),
                -3 => v.wrapping_shl(1).wrapping_add(v).wrapping_neg(),
                -6 => v.wrapping_shl(2).wrapping_add(v.wrapping_shl(1)).wrapping_neg(),
                _ => panic!("unexpected factor outside trial domain"),
            }
        }

        const MAX_CONDS: usize = 8;

        pub struct Blaster {
            pub(super) words: bool,
            pub(super) transcript: Option<super::transcript::Transcript>,
            pub(super) sums: Sums,
            pub(super) cycled: SmallVec<2, cycles::Cycled>,
            pub(super) positions: SmallVec<4, cycles::Position>,
            pub(super) leaves: LeafFlags,
            pub branch_entries: u32,
            pub branch_fallbacks: u32,
            next_leaf_var: Lit,
            next_node: std::cell::Cell<u8>,
            fresh_widths: [usize; 4],
            fresh_len: usize,
            arith_op: [u8; MAX_NODES],
            arith_a: [Bits; MAX_NODES],
            arith_b: [Bits; MAX_NODES],
            arith_w: [usize; MAX_NODES],
            arith_len: usize,
            cond_kind: [u8; MAX_CONDS],
            cond_a: [Bits; MAX_CONDS],
            cond_b: [Bits; MAX_CONDS],
            cond_const: [i128; MAX_CONDS],
            cond_tlen: [usize; MAX_CONDS],
            cond_w0: [Bits; MAX_CONDS],
            cond_k0: [i128; MAX_CONDS],
            cond_w1: [Bits; MAX_CONDS],
            cond_k1: [i128; MAX_CONDS],
            cond_w2: [Bits; MAX_CONDS],
            cond_k2: [i128; MAX_CONDS],
            cond_w3: [Bits; MAX_CONDS],
            cond_k3: [i128; MAX_CONDS],
            cond_wide: [usize; MAX_CONDS],
            cond_width: [usize; MAX_CONDS],
            cond_len: usize,
        }

        impl Default for Blaster {
            fn default() -> Self {
                Self::new()
            }
        }

        impl Blaster {
            pub fn new() -> Self {
                let d = Bits::constant(0, 64);
                Blaster {
                    words: false,
                    transcript: None,
                    sums: Sums::default(),
                    cycled: SmallVec::new(),
                    positions: SmallVec::new(),
                    leaves: LeafFlags::default(),
                    branch_entries: 0,
                    branch_fallbacks: 0,
                    next_leaf_var: 2,
                    next_node: std::cell::Cell::new(0),
                    fresh_widths: [0; 4],
                    fresh_len: 0,
                    arith_op: [0; MAX_NODES],
                    arith_a: [d; MAX_NODES],
                    arith_b: [d; MAX_NODES],
                    arith_w: [0; MAX_NODES],
                    arith_len: 0,
                    cond_kind: [0; MAX_CONDS],
                    cond_a: [d; MAX_CONDS],
                    cond_b: [d; MAX_CONDS],
                    cond_const: [0; MAX_CONDS],
                    cond_tlen: [0; MAX_CONDS],
                    cond_w0: [d; MAX_CONDS],
                    cond_k0: [0; MAX_CONDS],
                    cond_w1: [d; MAX_CONDS],
                    cond_k1: [0; MAX_CONDS],
                    cond_w2: [d; MAX_CONDS],
                    cond_k2: [0; MAX_CONDS],
                    cond_w3: [d; MAX_CONDS],
                    cond_k3: [0; MAX_CONDS],
                    cond_wide: [0; MAX_CONDS],
                    cond_width: [0; MAX_CONDS],
                    cond_len: 0,
                }
            }

            pub fn with_transcript() -> Self {
                Blaster {
                    transcript: Some(super::transcript::Transcript),
                    ..Self::new()
                }
            }

            pub fn with_words_mode() -> Self {
                Blaster {
                    words: true,
                    ..Self::new()
                }
            }

            fn alloc_node(&self) -> u8 {
                let n = self.next_node.get();
                assert!((n as usize) < MAX_NODES, "node table capacity");
                self.next_node.set(n + 1);
                n
            }

            fn alloc_arith(&mut self, op: u8, a: Bits, b: Bits, width: usize) -> Bits {
                let idx = self.arith_len;
                self.arith_op[idx] = op;
                self.arith_a[idx] = a;
                self.arith_b[idx] = b;
                self.arith_w[idx] = width;
                self.arith_len += 1;
                Bits::pack(0, 4, width as u8, self.alloc_node(), idx as u8, 0, FALSE)
            }

            pub fn fresh(&mut self, width: usize) -> Bits {
                let slot = self.fresh_len as u8;
                self.fresh_widths[self.fresh_len] = width;
                self.fresh_len += 1;
                let leaf = self.next_leaf_var;
                self.next_leaf_var += 1;
                Bits::pack(
                    0,
                    1,
                    width as u8,
                    self.alloc_node(),
                    slot,
                    width as u8,
                    leaf,
                )
            }

            pub fn sext(&self, a: &Bits, width: usize) -> Bits {
                if a.len() == width {
                    return *a;
                }
                match a.unpack() {
                    BitsKind::Fresh { slot, places } | BitsKind::Sext { slot, places } => {
                        Bits::pack(
                            0,
                            2,
                            width as u8,
                            self.alloc_node(),
                            slot,
                            places,
                            a.leaf_lit(),
                        )
                    }
                    BitsKind::Const(v) => Bits::constant(v, width),
                    _ => panic!("sext in cycled only extends fresh inputs or constants"),
                }
            }

            pub fn zext(&self, a: &Bits, width: usize) -> Bits {
                if a.len() == width {
                    return *a;
                }
                match a.unpack() {
                    BitsKind::Fresh { slot, places } | BitsKind::Zext { slot, places } => {
                        Bits::pack(
                            0,
                            3,
                            width as u8,
                            self.alloc_node(),
                            slot,
                            places,
                            a.leaf_lit(),
                        )
                    }
                    BitsKind::Const(v) => {
                        let mask = (1u64 << a.len()) - 1;
                        Bits::constant(((v as u64) & mask) as i64, width)
                    }
                    _ => panic!("zext in cycled only extends fresh inputs or constants"),
                }
            }

            pub fn constant(&self, value: i64, width: usize) -> Bits {
                Bits::constant(value, width)
            }

            pub fn constant_value(&self, bits: &Bits) -> Option<i64> {
                match bits.unpack() {
                    BitsKind::Const(v) => Some(v),
                    _ => None,
                }
            }

            pub(super) fn limits(&mut self, x: &Bits) -> (i128, i128) {
                self.sums.limits(x)
            }

            fn sum(
                &mut self,
                a: &Bits,
                k: i128,
                b: &Bits,
                l: i128,
                build: impl FnOnce(&mut Self) -> Bits,
            ) -> Bits {
                match self.sums.find(a, k, b, l) {
                    Ok(existing) => existing,
                    Err(sum) => {
                        let out = build(self);
                        if let Some((low, high)) = self.sums.reach(a, k, b, l) {
                            self.sums.tighten_bounds(out, low, high);
                        }
                        self.sums.record(&out, sum, a, k, b, l);
                        out
                    }
                }
            }

            pub fn add(&mut self, a: &Bits, b: &Bits) -> Bits {
                let (ca, cb) = (*a, *b);
                let width = ca.len();
                self.sum(&ca, 1, &cb, 1, |s| s.alloc_arith(0, ca, cb, width))
            }

            pub fn sub(&mut self, a: &Bits, b: &Bits) -> Bits {
                let (ca, cb) = (*a, *b);
                let width = ca.len();
                self.sum(&ca, 1, &cb, -1, |s| s.alloc_arith(1, ca, cb, width))
            }

            pub fn mul(&mut self, a: &Bits, b: &Bits) -> Bits {
                let (ca, cb) = (*a, *b);
                let width = ca.len();
                let factor = match (self.constant_value(&ca), self.constant_value(&cb)) {
                    (None, Some(c)) => Some((ca, c)),
                    (Some(c), None) => Some((cb, c)),
                    _ => None,
                };
                if let Some((x, c)) = factor {
                    let zero = self.constant(0, width);
                    let c_word = self.constant(c, width);
                    self.sum(&x, i128::from(c), &zero, 0, |s| {
                        s.alloc_arith(2, x, c_word, width)
                    })
                } else if let (Some(va), Some(vb)) =
                    (self.constant_value(&ca), self.constant_value(&cb))
                {
                    self.constant(va.wrapping_mul(vb), width)
                } else {
                    self.alloc_arith(2, ca, cb, width)
                }
            }

            pub fn slt(&mut self, a: &Bits, b: &Bits) -> Lit {
                if a == b || self.sums.equal(a, b) == Some(true) {
                    return FALSE;
                }
                if let (Some(va), Some(vb)) = (self.constant_value(a), self.constant_value(b)) {
                    return if va < vb { TRUE } else { FALSE };
                }
                let ((al, ah), (bl, bh)) = (self.limits(a), self.limits(b));
                if ah < bl {
                    return TRUE;
                }
                if al >= bh {
                    return FALSE;
                }
                let idx = self.cond_len;
                self.cond_kind[idx] = 0;
                self.cond_a[idx] = *a;
                self.cond_b[idx] = *b;
                self.cond_len += 1;
                (idx as Lit) + 2
            }

            pub fn sle(&mut self, a: &Bits, b: &Bits) -> Lit {
                -self.slt(b, a)
            }

            pub(super) fn sum_fits(&mut self, sum: &Sum, width: usize) -> Lit {
                let mut most: Option<i128> = Some(sum.constant().abs());
                let d = Bits::constant(0, 64);
                let mut ws = [d; 4];
                let mut ks = [0i128; 4];
                let mut n = 0usize;
                let mut id = 0usize;
                while id < self.sums.words_len {
                    let k = sum.coeff_of(id);
                    if k != 0 {
                        let word = self.sums.word_of(id as u32);
                        let (low, high) = self.limits(&word);
                        let prod = checked_mul_small(low.abs().max(high.abs()), k.abs());
                        most = most.and_then(|acc| acc.checked_add(prod?));
                        ws[n] = word;
                        ks[n] = k;
                        n += 1;
                    }
                    id += 1;
                }
                let wide = match most {
                    Some(m) => (129 - m.leading_zeros() as usize).max(width),
                    None => 128 + (n + 1).next_power_of_two().ilog2() as usize,
                };
                let idx = self.cond_len;
                self.cond_kind[idx] = 1;
                self.cond_const[idx] = sum.constant();
                self.cond_tlen[idx] = n;
                self.cond_w0[idx] = ws[0];
                self.cond_k0[idx] = ks[0];
                self.cond_w1[idx] = ws[1];
                self.cond_k1[idx] = ks[1];
                self.cond_w2[idx] = ws[2];
                self.cond_k2[idx] = ks[2];
                self.cond_w3[idx] = ws[3];
                self.cond_k3[idx] = ks[3];
                self.cond_wide[idx] = wide;
                self.cond_width[idx] = width;
                self.cond_len += 1;
                (idx as Lit) + 2
            }

            pub fn fresh_input_widths(&self) -> [usize; 3] {
                assert_eq!(self.fresh_len, 3);
                [
                    self.fresh_widths[0],
                    self.fresh_widths[1],
                    self.fresh_widths[2],
                ]
            }

            pub fn sum_of_word(&mut self, word: &Bits) -> Sum {
                self.sums.of(word)
            }

            pub fn cycle_and_position_counts(&self) -> (usize, usize) {
                (self.cycled.len(), self.positions.len())
            }

            pub fn check_has_room_for(&self, size: i64) -> bool {
                self.has_room_for(size)
            }

            pub fn condition_summary(&self) -> (i64, i64, i64, usize) {
                let p0 = self.fresh_widths[0];
                // Default `first` to the static minimum of `p0`-bit signed two's-complement
                // (used when `first == -(1 << (p0 - 1))`, where `sle(first, cycles)` folds to `TRUE`).
                let mut first = if p0 == 64 {
                    i64::MIN
                } else {
                    -(1i64 << (p0 - 1))
                };
                let mut last = i64::MAX;
                let mut pos_lim = 0i64;
                let mut wide = 0usize;

                let slot_of = |bits: Bits| -> Option<u8> {
                    match bits.unpack() {
                        BitsKind::Fresh { slot, .. }
                        | BitsKind::Sext { slot, .. }
                        | BitsKind::Zext { slot, .. } => Some(slot),
                        _ => None,
                    }
                };

                let mut i = 0;
                while i < self.cond_len {
                    if self.cond_kind[i] == 0 {
                        match (
                            slot_of(self.cond_a[i]),
                            self.constant_value(&self.cond_a[i]),
                            slot_of(self.cond_b[i]),
                            self.constant_value(&self.cond_b[i]),
                        ) {
                            (Some(0), None, None, Some(c)) => first = c,
                            (None, Some(c), Some(0), None) => last = c,
                            (Some(1), None, None, Some(c)) => pos_lim = c,
                            _ => {}
                        }
                    } else {
                        wide = self.cond_wide[i];
                    }
                    i += 1;
                }
                (first, last, pos_lim, wide)
            }

            /// Exact `Blaster::moved` bit-placement semantics (`lib/src/bmc/bits.rs:861-879`):
            /// for signed `cycles` of width `p0 < 64`, places `p0 - 1` low payload bits plus
            /// bit 63 (the `i64` sign bit) at bit `p0 - 1`; for zero-extended `p`, `r`, masks `p_i` low bits.
            pub fn raw_inputs_from_moved(&self, candidate_values: &[i64; 3]) -> [u64; 3] {
                assert_eq!(self.fresh_len, 3);
                let p0 = self.fresh_widths[0];
                let c_bits = candidate_values[0] as u64;
                let raw0 = if p0 == 64 {
                    c_bits
                } else {
                    let low_mask = (1u64 << (p0 - 1)) - 1;
                    let sign_bit = (c_bits >> 63) & 1;
                    (c_bits & low_mask) | (sign_bit << (p0 - 1))
                };
                let p1 = self.fresh_widths[1];
                let p2 = self.fresh_widths[2];
                let raw1 = (candidate_values[1] as u64) & ((1u64 << p1) - 1);
                let raw2 = (candidate_values[2] as u64) & ((1u64 << p2) - 1);
                [raw0, raw1, raw2]
            }

            pub fn eval_bits(
                &self,
                raw_inputs: &[u64; 3],
                arith_vals: &[i128; MAX_NODES],
                bits: Bits,
            ) -> i128 {
                let w = bits.len();
                match bits.unpack() {
                    BitsKind::Const(v) => wrap_fast(i128::from(v), w),
                    BitsKind::Fresh { slot, places } | BitsKind::Sext { slot, places } => {
                        let p = places as usize;
                        let mask = if p == 64 { u64::MAX } else { (1u64 << p) - 1 };
                        let raw = raw_inputs[slot as usize] & mask;
                        wrap_fast(wrap_fast(i128::from(raw), p), w)
                    }
                    BitsKind::Zext { slot, places } => {
                        let p = places as usize;
                        let mask = if p == 64 { u64::MAX } else { (1u64 << p) - 1 };
                        let raw = raw_inputs[slot as usize] & mask;
                        wrap_fast(i128::from(raw), w)
                    }
                    BitsKind::Expr(id) => arith_vals[id as usize],
                }
            }

            pub fn evaluate_arith(&self, raw_inputs: &[u64; 3]) -> [i128; MAX_NODES] {
                let mut vals = [0i128; MAX_NODES];
                macro_rules! eval_node {
                    ($i:expr) => {
                        if $i < self.arith_len {
                            let va = self.eval_bits(raw_inputs, &vals, self.arith_a[$i]);
                            let vb = self.eval_bits(raw_inputs, &vals, self.arith_b[$i]);
                            let w = self.arith_w[$i];
                            vals[$i] = match self.arith_op[$i] {
                                0 => wrap_fast(va.wrapping_add(vb), w),
                                1 => wrap_fast(va.wrapping_sub(vb), w),
                                _ => wrap_fast(mul_by_factor(va, vb), w),
                            };
                        }
                    };
                }
                assert!(self.arith_len <= 8, "evaluate_arith unrolled capacity");
                eval_node!(0);
                eval_node!(1);
                eval_node!(2);
                eval_node!(3);
                eval_node!(4);
                eval_node!(5);
                eval_node!(6);
                eval_node!(7);
                vals
            }

            pub fn holds_at(
                &self,
                raw_inputs: &[u64; 3],
                arith_vals: &[i128; MAX_NODES],
                lit: Lit,
            ) -> bool {
                if lit == TRUE {
                    return true;
                }
                if lit == FALSE {
                    return false;
                }
                let idx = (lit.unsigned_abs() as usize) - 2;
                let atom = if self.cond_kind[idx] == 0 {
                    self.eval_bits(raw_inputs, arith_vals, self.cond_a[idx])
                        < self.eval_bits(raw_inputs, arith_vals, self.cond_b[idx])
                } else {
                    let wide = self.cond_wide[idx];
                    let width = self.cond_width[idx];
                    assert!(wide <= 128, "wide <= 128");
                    let mut all = wrap_fast(self.cond_const[idx], wide);
                    let tlen = self.cond_tlen[idx];
                    let ws = [
                        self.cond_w0[idx],
                        self.cond_w1[idx],
                        self.cond_w2[idx],
                        self.cond_w3[idx],
                    ];
                    let ks = [
                        self.cond_k0[idx],
                        self.cond_k1[idx],
                        self.cond_k2[idx],
                        self.cond_k3[idx],
                    ];
                    macro_rules! add_term {
                        ($j:expr) => {
                            if $j < tlen {
                                let w_sext =
                                    wrap_fast(self.eval_bits(raw_inputs, arith_vals, ws[$j]), wide);
                                let k_bits = wrap_fast(ks[$j], wide);
                                let part = wrap_fast(mul_by_factor(w_sext, k_bits), wide);
                                all = wrap_fast(all.wrapping_add(part), wide);
                            }
                        };
                    }
                    add_term!(0);
                    add_term!(1);
                    add_term!(2);
                    add_term!(3);
                    let back = wrap_fast(all, width);
                    all == back
                };
                if lit > 0 {
                    atom
                } else {
                    !atom
                }
            }

            pub fn all_conditions_hold(
                &self,
                raw_inputs: &[u64; 3],
                arith_vals: &[i128; MAX_NODES],
                conditions: &SmallVec<5, Lit>,
            ) -> bool {
                let n = conditions.len();
                assert!(n <= 5, "conditions capacity");
                let h0 = if 0 < n {
                    self.holds_at(raw_inputs, arith_vals, conditions[0])
                } else {
                    true
                };
                let h1 = if 1 < n {
                    self.holds_at(raw_inputs, arith_vals, conditions[1])
                } else {
                    true
                };
                let h2 = if 2 < n {
                    self.holds_at(raw_inputs, arith_vals, conditions[2])
                } else {
                    true
                };
                let h3 = if 3 < n {
                    self.holds_at(raw_inputs, arith_vals, conditions[3])
                } else {
                    true
                };
                let h4 = if 4 < n {
                    self.holds_at(raw_inputs, arith_vals, conditions[4])
                } else {
                    true
                };
                h0 && h1 && h2 && h3 && h4
            }
        }
    }

    use crate::svec;
    pub use bits::{Blaster, Lit, FALSE, TRUE};
    use bits::{full_range as all, Shape, Unit};

    /// Structural summary of what `Blaster::cycled` emitted on a request, plus evaluation outcome.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub struct EmittedSummary {
        pub fresh_widths: [usize; 3],
        pub condition_count: usize,
        pub first_bound: i64,
        pub last_bound: i64,
        pub position_limit: i64,
        pub sum_constant: i128,
        pub sum_coeffs: [i128; 3],
        pub sum_fits_wide: usize,
        pub cycled_count: usize,
        pub positions_count: usize,
        pub branch_entries: u32,
        pub branch_fallbacks: u32,
        pub all_conditions_hold: bool,
        pub reconstructed: i64,
    }

    /// Independent Euclidean witness `x = 2(3c + p) + r` with `0 <= p < 3` and `0 <= r < 2`.
    /// Never overflows `i64`: even at `x = i64::MIN = -2^63`, `q2 = -2^62`, `r = 0`,
    /// `c = -1_537_228_672_809_129_302`, `p = 2`.
    #[inline]
    pub fn witness_parts_for_x(x: i64) -> (i64, i64, i64) {
        let q2 = x.div_euclid(2);
        let r = x.rem_euclid(2);
        let c = q2.div_euclid(3);
        let p = q2.rem_euclid(3);
        (c, p, r)
    }

    pub struct BuiltTrialEncoder {
        blaster: Blaster,
        word: bits::Bits,
        conditions: SmallVec<5, Lit>,
        pub fresh_widths: [usize; 3],
        pub condition_count: usize,
        pub first_bound: i64,
        pub last_bound: i64,
        pub position_limit: i64,
        pub sum_constant: i128,
        pub sum_coeffs: [i128; 3],
        pub sum_fits_wide: usize,
        pub cycled_count: usize,
        pub positions_count: usize,
        pub branch_entries: u32,
        pub branch_fallbacks: u32,
    }

    impl BuiltTrialEncoder {
        pub fn build(width: usize, offset: i64) -> Self {
            let mut b = Blaster::new();
            let shape = Shape {
                units: svec![Unit {
                    size: 2,
                    constant: 0,
                    words: SmallVec::new(),
                }],
                size: 3,
                offset,
            };
            let (word, conditions) = b.cycled(width, &shape, all(width));
            let fresh_widths = b.fresh_input_widths();
            let sum = b.sum_of_word(&word);
            let (first_bound, last_bound, position_limit, sum_fits_wide) = b.condition_summary();
            let (cycled_count, positions_count) = b.cycle_and_position_counts();
            let condition_count = conditions.len();
            let branch_entries = b.branch_entries;
            let branch_fallbacks = b.branch_fallbacks;
            BuiltTrialEncoder {
                blaster: b,
                word,
                conditions,
                fresh_widths,
                condition_count,
                first_bound,
                last_bound,
                position_limit,
                sum_constant: sum.constant,
                sum_coeffs: [sum.k0, sum.k1, sum.k2],
                sum_fits_wide,
                cycled_count,
                positions_count,
                branch_entries,
                branch_fallbacks,
            }
        }

        pub fn eval_raw(&self, raw: &[u64; 3]) -> EmittedSummary {
            let vals = self.blaster.evaluate_arith(raw);
            let all_conditions_hold =
                self.blaster.all_conditions_hold(raw, &vals, &self.conditions);
            let reconstructed = self.blaster.eval_bits(raw, &vals, self.word) as i64;
            EmittedSummary {
                fresh_widths: self.fresh_widths,
                condition_count: self.condition_count,
                first_bound: self.first_bound,
                last_bound: self.last_bound,
                position_limit: self.position_limit,
                sum_constant: self.sum_constant,
                sum_coeffs: self.sum_coeffs,
                sum_fits_wide: self.sum_fits_wide,
                cycled_count: self.cycled_count,
                positions_count: self.positions_count,
                branch_entries: self.branch_entries,
                branch_fallbacks: self.branch_fallbacks,
                all_conditions_hold,
                reconstructed,
            }
        }

        pub fn eval_witness(&self, candidate_parts: [i64; 3]) -> EmittedSummary {
            let raw = self.blaster.raw_inputs_from_moved(&candidate_parts);
            self.eval_raw(&raw)
        }
    }

    pub fn evaluate_trial_request_at_witness(
        width: usize,
        offset: i64,
        candidate_parts: [i64; 3],
    ) -> EmittedSummary {
        BuiltTrialEncoder::build(width, offset).eval_witness(candidate_parts)
    }

    pub fn evaluate_trial_request_at_raw(
        width: usize,
        offset: i64,
        raw_inputs: [u64; 3],
    ) -> EmittedSummary {
        BuiltTrialEncoder::build(width, offset).eval_raw(&raw_inputs)
    }
}

// ===========================================================================
// Delivered Kani Proof Harnesses (zero `kani::assume` calls!)
// ===========================================================================

#[cfg(kani)]
mod proofs {
    use crate::binding::verify_pinned_source_digests;
    use crate::word_slice::{
        evaluate_trial_request_at_witness, witness_parts_for_x, Blaster, BuiltTrialEncoder,
    };

    const EXPECTED_FIRST_64: i64 = -1_537_228_672_809_129_302;
    const EXPECTED_LAST_64: i64 = 1_537_228_672_809_129_301;

    /// Target proof 1: `width = 64`, full signed range `(-2^63, 2^63 - 1)`,
    /// `size = 3`, `Unit { size: 2, constant: 0, words: [] }`, **`offset = 0`** (ordinary path).
    /// Unconstrained symbolic `x: i64` over all `2^64` signed 64-bit integers (zero assumptions).
    #[kani::proof]
    #[kani::unwind(6)]
    fn prove_ordinary_offset_zero() {
        verify_pinned_source_digests();

        let x: i64 = kani::any();
        let (c, p, r) = witness_parts_for_x(x);
        let res = evaluate_trial_request_at_witness(64, 0, [c, p, r]);

        assert_eq!(res.fresh_widths[0], 62);
        assert_eq!(res.fresh_widths[1], 2);
        assert_eq!(res.fresh_widths[2], 1);
        assert_eq!(res.condition_count, 4);
        assert_eq!(res.first_bound, EXPECTED_FIRST_64);
        assert_eq!(res.last_bound, EXPECTED_LAST_64);
        assert_eq!(res.position_limit, 3);
        assert_eq!(res.sum_constant, 0);
        assert_eq!(res.sum_coeffs[0], 6);
        assert_eq!(res.sum_coeffs[1], 2);
        assert_eq!(res.sum_coeffs[2], 1);
        assert_eq!(res.sum_fits_wide, 65);
        assert_eq!(res.cycled_count, 1);
        assert_eq!(res.positions_count, 2);

        assert!(res.all_conditions_hold);
        assert_eq!(res.reconstructed, x);

        // Reachability checks ensuring no hidden assumption excluded endpoints, signs, or assertion.
        kani::cover!(x == i64::MIN);
        kani::cover!(x == -1);
        kani::cover!(x == 0);
        kani::cover!(x == 1);
        kani::cover!(x == i64::MAX);
        kani::cover!(c < 0);
        kani::cover!(c > 0);
        kani::cover!(res.all_conditions_hold && res.reconstructed == x);
    }

    /// Target proof 2: `width = 64`, full signed range `(-2^63, 2^63 - 1)`,
    /// `size = 3`, `Unit { size: 2, constant: 0, words: [] }`, **`offset = i64::MAX`**
    /// (scales to `origin = 2 * i64::MAX = 2^64 - 2` outside signed 64-bit range and falls back to `0`).
    /// Unconstrained symbolic `x: i64` over all `2^64` signed 64-bit integers (zero assumptions).
    #[kani::proof]
    #[kani::unwind(6)]
    fn prove_fallback_offset_i64_max() {
        verify_pinned_source_digests();

        let x: i64 = kani::any();
        let (c, p, r) = witness_parts_for_x(x);
        let res = evaluate_trial_request_at_witness(64, i64::MAX, [c, p, r]);

        assert_eq!(res.fresh_widths[0], 62);
        assert_eq!(res.fresh_widths[1], 2);
        assert_eq!(res.fresh_widths[2], 1);
        assert_eq!(res.condition_count, 4);
        assert_eq!(res.first_bound, EXPECTED_FIRST_64);
        assert_eq!(res.last_bound, EXPECTED_LAST_64);
        assert_eq!(res.position_limit, 3);
        assert_eq!(res.sum_constant, 0);
        assert_eq!(res.sum_coeffs[0], 6);
        assert_eq!(res.sum_coeffs[1], 2);
        assert_eq!(res.sum_coeffs[2], 1);
        assert_eq!(res.sum_fits_wide, 65);
        assert_eq!(res.cycled_count, 1);
        assert_eq!(res.positions_count, 2);

        assert!(res.all_conditions_hold);
        assert_eq!(res.reconstructed, x);

        kani::cover!(x == i64::MIN);
        kani::cover!(x == -1);
        kani::cover!(x == 0);
        kani::cover!(x == 1);
        kani::cover!(x == i64::MAX);
        kani::cover!(c < 0);
        kani::cover!(c > 0);
        kani::cover!(res.all_conditions_hold && res.reconstructed == x);
    }

    /// Explicit verification of required five points (`MIN`, `-1`, `0`, `1`, `MAX`),
    /// count indistinguishability (`cycled_count == 1, positions_count == 2` on both paths),
    /// and `Blaster::has_room_for` disabling cycle selection when recording a solver transcript.
    #[kani::proof]
    #[kani::unwind(6)]
    fn prove_explicit_endpoints_and_transcript_gate() {
        verify_pinned_source_digests();

        // `has_room_for` checks `self.transcript.is_none()` and `!self.words`.
        assert!(Blaster::new().check_has_room_for(3));
        assert!(!Blaster::with_transcript().check_has_room_for(3));
        assert!(!Blaster::with_words_mode().check_has_room_for(3));

        let ord_enc = BuiltTrialEncoder::build(64, 0);
        let fb_enc = BuiltTrialEncoder::build(64, i64::MAX);

        // Cycle and position counts alone are `(1, 2)` on both paths and cannot distinguish them.
        assert_eq!(
            (ord_enc.cycled_count, ord_enc.positions_count),
            (fb_enc.cycled_count, fb_enc.positions_count)
        );
        assert_eq!((ord_enc.cycled_count, ord_enc.positions_count), (1, 2));

        let expected_points: [(i64, i64, i64, i64); 5] = [
            (i64::MIN, EXPECTED_FIRST_64, 2, 0),
            (-1, -1, 2, 1),
            (0, 0, 0, 0),
            (1, 0, 0, 1),
            (i64::MAX, EXPECTED_LAST_64, 0, 1),
        ];

        let mut i = 0;
        while i < 5 {
            let (x, exp_c, exp_p, exp_r) = expected_points[i];
            let (c, p, r) = witness_parts_for_x(x);
            assert_eq!(c, exp_c);
            assert_eq!(p, exp_p);
            assert_eq!(r, exp_r);

            let ord = ord_enc.eval_witness([c, p, r]);
            let fb = fb_enc.eval_witness([c, p, r]);

            assert!(ord.all_conditions_hold);
            assert_eq!(ord.reconstructed, x);
            assert!(fb.all_conditions_hold);
            assert_eq!(fb.reconstructed, x);
            i += 1;
        }
    }

    /// Smaller-width comparison (`width = 8`, signed `i8` domain `-128..=127`, `places = 6`,
    /// `offset = 0` vs `offset = 127` scaling to `origin = 254 > 127`), explicitly distinguished
    /// from the full 64-bit proofs above.
    #[kani::proof]
    #[kani::unwind(6)]
    fn prove_smaller_width_8_ordinary_and_fallback() {
        verify_pinned_source_digests();

        let x8: i8 = kani::any();
        let x = i64::from(x8);
        let (c, p, r) = witness_parts_for_x(x);

        let ord = evaluate_trial_request_at_witness(8, 0, [c, p, r]);
        let fb = evaluate_trial_request_at_witness(8, i64::from(i8::MAX), [c, p, r]);

        assert_eq!(ord.fresh_widths[0], 6);
        assert_eq!(ord.first_bound, -22);
        assert_eq!(ord.last_bound, 21);
        assert_eq!(ord.sum_fits_wide, 9);
        assert!(ord.all_conditions_hold);
        assert_eq!(ord.reconstructed as i8, x8);

        assert_eq!(fb.fresh_widths[0], 6);
        assert_eq!(fb.first_bound, -22);
        assert_eq!(fb.last_bound, 21);
        assert_eq!(fb.sum_fits_wide, 9);
        assert!(fb.all_conditions_hold);
        assert_eq!(fb.reconstructed as i8, x8);

        kani::cover!(x8 == i8::MIN);
        kani::cover!(x8 == -1);
        kani::cover!(x8 == 0);
        kani::cover!(x8 == 1);
        kani::cover!(x8 == i8::MAX);
    }
}

// ===========================================================================
// Disposable Controls (compiled ONLY via `--cfg lean_trial_disposable_*`
// in throwaway scratch copies outside the repository tree)
// ===========================================================================

#[cfg(all(kani, lean_trial_disposable_branch))]
mod disposable_branch_proofs {
    use crate::word_slice::evaluate_trial_request_at_witness;

    /// Proves directly on a disposable branch-instrumented build which branch ran:
    /// - `offset = 0`: 1 entry to `cycled`, 0 fallback redirects (ordinary path).
    /// - `offset = i64::MAX`: 2 entries to `cycled`, 1 fallback redirect (overflow fallback -> `offset = 0`).
    #[kani::proof]
    #[kani::unwind(6)]
    fn disposable_prove_branch_taken() {
        let ord = evaluate_trial_request_at_witness(64, 0, [0, 0, 0]);
        let fb = evaluate_trial_request_at_witness(64, i64::MAX, [0, 0, 0]);

        assert_eq!(ord.branch_entries, 1);
        assert_eq!(ord.branch_fallbacks, 0);
        assert_eq!(fb.branch_entries, 2);
        assert_eq!(fb.branch_fallbacks, 1);

        // Both branches emit identical final circuit parameters.
        assert_eq!(ord.fresh_widths[0], fb.fresh_widths[0]);
        assert_eq!(ord.first_bound, fb.first_bound);
        assert_eq!(ord.last_bound, fb.last_bound);
        assert_eq!(ord.sum_constant, fb.sum_constant);
        assert_eq!(ord.sum_fits_wide, fb.sum_fits_wide);
    }
}

#[cfg(all(kani, lean_trial_disposable_mutation))]
mod disposable_mutation_proofs {
    use crate::word_slice::{
        evaluate_trial_request_at_raw, evaluate_trial_request_at_witness, witness_parts_for_x,
    };

    /// Runs the unchanged `offset = i64::MAX` target property on the throwaway copy of `cycles.rs`
    /// with `|| !within((origin, origin), all(width))` removed. Expected outcome: Kani FAILS
    /// semantically and extracts a concrete failing signed 64-bit input `x`.
    #[kani::proof]
    #[kani::unwind(6)]
    fn disposable_mutation_target_fails() {
        let x: i64 = kani::any();
        let (c, p, r) = witness_parts_for_x(x);
        let res = evaluate_trial_request_at_witness(64, i64::MAX, [c, p, r]);
        assert!(
            res.all_conditions_hold && res.reconstructed == x,
            "target_claim: safeguard-removed cycled lost input"
        );
    }

    /// Universally rules out EVERY alternative encoding `(raw_c, raw_p, raw_r)` across the entire
    /// `63 + 2 + 1`-bit fresh solver domain emitted by the safeguard-removed `Blaster::cycled`
    /// on `offset = i64::MAX` (zero `kani::assume` calls):
    /// proves `sum_constant == -2`, `first_bound == -2^62`, `last_bound == -1_537_228_672_809_129_302`,
    /// `sum_coeffs == [6, 2, 1]`, `sum_fits_wide == 66`, and `!res.all_conditions_hold` for all raw bits.
    #[kani::proof]
    #[kani::unwind(6)]
    fn disposable_mutation_rules_out_all_alternatives() {
        let raw_c: u64 = kani::any();
        let raw_p: u64 = kani::any();
        let raw_r: u64 = kani::any();
        let res = evaluate_trial_request_at_raw(64, i64::MAX, [raw_c, raw_p, raw_r]);

        assert_eq!(res.fresh_widths[0], 63);
        assert_eq!(res.fresh_widths[1], 2);
        assert_eq!(res.fresh_widths[2], 1);
        assert_eq!(res.condition_count, 3);
        assert_eq!(res.first_bound, -4_611_686_018_427_387_904);
        assert_eq!(res.last_bound, -1_537_228_672_809_129_302);
        assert_eq!(res.sum_constant, -2);
        assert_eq!(res.sum_coeffs[0], 6);
        assert_eq!(res.sum_coeffs[1], 2);
        assert_eq!(res.sum_coeffs[2], 1);
        assert_eq!(res.sum_fits_wide, 66);

        // Confirmed domain loss: NO solver assignment `(raw_c, raw_p, raw_r)` satisfies all emitted conditions!
        assert!(!res.all_conditions_hold);
    }

    /// Control verifying that `offset = 0` still passes on the safeguard-removed copy.
    #[kani::proof]
    #[kani::unwind(6)]
    fn disposable_mutation_ordinary_offset_zero_still_passes() {
        let x: i64 = kani::any();
        let (c, p, r) = witness_parts_for_x(x);
        let res = evaluate_trial_request_at_witness(64, 0, [c, p, r]);
        assert!(res.all_conditions_hold && res.reconstructed == x);
    }
}

#[cfg(all(kani, lean_trial_disposable_minus_one))]
mod disposable_minus_one_proofs {
    use crate::word_slice::{evaluate_trial_request_at_witness, witness_parts_for_x};

    /// Deliberate single-point fault control excluding `x = -1`: Kani detects the single lost
    /// input in `2^64` values and extracts exact counterexample `x = -1`.
    #[kani::proof]
    #[kani::unwind(6)]
    fn disposable_minus_one_exclusion_detected() {
        let x: i64 = kani::any();
        let (c, p, r) = witness_parts_for_x(x);
        let res = evaluate_trial_request_at_witness(64, 0, [c, p, r]);
        let conditions_with_minus_one_excluded = res.all_conditions_hold && (res.reconstructed != -1);
        assert!(
            conditions_with_minus_one_excluded && res.reconstructed == x,
            "target_claim: minus-one exclusion lost input"
        );
    }

    /// Demonstrates how an accidental domain assumption (`kani::assume(x >= 0)`) would hide the
    /// `-1` fault from `assert!`, and how our `kani::cover!(x == -1)` check exposes it as `UNSATISFIABLE`.
    #[kani::proof]
    #[kani::unwind(6)]
    fn disposable_hidden_assume_caught_by_cover() {
        let x: i64 = kani::any();
        kani::assume(x >= 0);
        let (c, p, r) = witness_parts_for_x(x);
        let res = evaluate_trial_request_at_witness(64, 0, [c, p, r]);
        let conditions_with_minus_one_excluded = res.all_conditions_hold && (res.reconstructed != -1);
        assert!(conditions_with_minus_one_excluded && res.reconstructed == x);
        kani::cover!(x == -1);
        kani::cover!(x == i64::MIN);
    }
}
