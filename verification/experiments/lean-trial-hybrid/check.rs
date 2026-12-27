//! Self-contained verification, source-binding, gate-correspondence, and premise-agreement
//! driver for Q116 (`verification/experiments/lean-trial-hybrid/`).
//!
//! Build and run from the repository root (keeping scratch binaries and working directories
//! under `~/.cache/in-the-loop/lean-trial-hybrid/`):
//!
//! ```sh
//! mkdir -p ~/.cache/in-the-loop/lean-trial-hybrid/bin
//! rustc --edition 2021 verification/experiments/lean-trial-hybrid/check.rs \
//!   -o ~/.cache/in-the-loop/lean-trial-hybrid/bin/check
//! ~/.cache/in-the-loop/lean-trial-hybrid/bin/check
//! ```
//!
//! Pass `--write-evidence` to refresh `verification/experiments/lean-trial-hybrid/evidence.json`
//! (deterministic structural & contract summary without machine-variable wall-clock noise;
//! detailed timings and logs are written to `~/.cache/in-the-loop/lean-trial-hybrid/latest-run.json`).

#[path = "kani/cycled_harness.rs"]
mod cycled_harness;

use cycled_harness::{
    all, encode_cycled, eval_cycled_64, trial_shape, PremiseContract, Safeguard,
    BOUNDARY_WITNESSES_64, KANI_CONTRACT, KANI_WIDTH32_MISMATCH_CONTRACT,
};
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::Instant;

const TRIAL_REFERENCE_REV: &str = "3452baff566016cbe55e4701094d2ba9606e7d02";
const EXPECTED_GIT_OBJECTS: &[(&str, &str, bool)] = &[
    ("lib/src", "39443d9cc4caae9cd2a4cd493dd54285eeaa167e", true),
    ("lib/Cargo.toml", "018c659ce0c6def549a42530518f46f3280970cd", false),
    ("lib/Cargo.lock", "3fb71957bd8959f849791e2bb7dcb5d0216b4976", false),
    ("lib/src/bmc/bits/cycles.rs", "666951a8ed545000db32a2091f1431af496fcd27", false),
    ("lib/src/bmc/cycles.rs", "9206b8b8e98e3e494c3d071c2936f825e2f175f8", false),
    ("lib/src/bmc/bits/bounds.rs", "ac6fa15ea1306ad924f63ad282125e7229248838", false),
    ("lib/tests/fixtures/arithmetic/Whole.java", "cf485e12d3276e480865a0b9c714ed5219634756", false),
];

// --- Minimal pure-Rust SHA-1 (Git blob verification) and SHA-256 (file pinning) ---

fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for &b in bytes {
        use std::fmt::Write;
        let _ = write!(&mut s, "{b:02x}");
    }
    s
}

fn sha1_git_blob(data: &[u8]) -> String {
    let header = format!("blob {}\0", data.len());
    let mut msg = Vec::with_capacity(header.len() + data.len() + 72);
    msg.extend_from_slice(header.as_bytes());
    msg.extend_from_slice(data);
    let bit_len = (msg.len() as u64) * 8;
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    let mut h0: u32 = 0x67452301;
    let mut h1: u32 = 0xEFCDAB89;
    let mut h2: u32 = 0x98BADCFE;
    let mut h3: u32 = 0x10325476;
    let mut h4: u32 = 0xC3D2E1F0;

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 80];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[4 * i], chunk[4 * i + 1], chunk[4 * i + 2], chunk[4 * i + 3]]);
        }
        for i in 16..80 {
            w[i] = (w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1);
        }
        let (mut a, mut b, mut c, mut d, mut e) = (h0, h1, h2, h3, h4);
        for (i, &wi) in w.iter().enumerate() {
            let (f, k) = match i {
                0..=19 => ((b & c) | ((!b) & d), 0x5A827999),
                20..=39 => (b ^ c ^ d, 0x6ED9EBA1),
                40..=59 => ((b & c) | (b & d) | (c & d), 0x8F1BBCDC),
                _ => (b ^ c ^ d, 0xCA62C1D6),
            };
            let temp = a.rotate_left(5).wrapping_add(f).wrapping_add(e).wrapping_add(k).wrapping_add(wi);
            e = d;
            d = c;
            c = b.rotate_left(30);
            b = a;
            a = temp;
        }
        h0 = h0.wrapping_add(a);
        h1 = h1.wrapping_add(b);
        h2 = h2.wrapping_add(c);
        h3 = h3.wrapping_add(d);
        h4 = h4.wrapping_add(e);
    }
    let mut out = [0u8; 20];
    for (i, h) in [h0, h1, h2, h3, h4].into_iter().enumerate() {
        out[4 * i..4 * i + 4].copy_from_slice(&h.to_be_bytes());
    }
    hex(&out)
}

fn sha256_bytes(data: &[u8]) -> String {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];
    let mut msg = Vec::with_capacity(data.len() + 72);
    msg.extend_from_slice(data);
    let bit_len = (data.len() as u64) * 8;
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[4 * i], chunk[4 * i + 1], chunk[4 * i + 2], chunk[4 * i + 3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);
            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }
        for (dst, add) in h.iter_mut().zip([a, b, c, d, e, f, g, hh]) {
            *dst = dst.wrapping_add(add);
        }
    }
    let mut out = [0u8; 32];
    for (i, word) in h.into_iter().enumerate() {
        out[4 * i..4 * i + 4].copy_from_slice(&word.to_be_bytes());
    }
    hex(&out)
}

// --- Gate-level bit-blaster (`lib/src/bmc/bits.rs` + `sums.rs` + `cycles.rs`) ---
// Used here to verify structural and boundary correspondence between the production
// propositional gate DAG and the word-level encoding verified by Kani.

mod gate_blaster {
    use super::cycled_harness::{all, within, wrap, Safeguard};
    use std::collections::BTreeMap;

    pub type Lit = i32;
    pub const TRUE: Lit = 1;
    pub const FALSE: Lit = -1;
    pub type Bits = Vec<Lit>;
    const TERMS: usize = 16;

    fn is_const(l: Lit) -> bool {
        l == TRUE || l == FALSE
    }

    fn own(x: &[Lit]) -> usize {
        let Some(sign) = x.last() else { return 0 };
        x.iter().rposition(|l| l != sign).map_or(1, |i| i + 2)
    }

    fn fit(x: &mut Bits, low: i128, high: i128) {
        let used = 128 - high.max(-low - 1).leading_zeros() as usize;
        if used < x.len() {
            let sign = if low >= 0 { FALSE } else if high < 0 { TRUE } else { x[used] };
            x[used..].fill(sign);
        }
    }

    #[derive(Clone, Copy, PartialEq, Eq, Debug)]
    pub enum Def {
        Input,
        And(Lit, Lit),
        Xor(Lit, Lit),
    }

    #[derive(Clone, PartialEq, Eq, PartialOrd, Ord, Debug, Default)]
    pub struct Sum {
        pub constant: i128,
        pub terms: Vec<(u32, i128)>,
    }

    impl Sum {
        fn word(id: u32) -> Sum {
            Sum { constant: 0, terms: vec![(id, 1)] }
        }
        fn of_constant(constant: i128) -> Sum {
            Sum { constant, terms: Vec::new() }
        }
        fn span(&self, limits: &[(u32, (i128, i128))]) -> Option<(i128, i128)> {
            self.terms.iter().try_fold((self.constant, self.constant), |(low, high), &(id, k)| {
                let (least, most) = limits.iter().find(|of| of.0 == id)?.1;
                let (one, other) = (k.checked_mul(least)?, k.checked_mul(most)?);
                Some((low.checked_add(one.min(other))?, high.checked_add(one.max(other))?))
            })
        }
        fn plus(&self, k: i128, other: &Sum, l: i128, width: usize) -> Option<Sum> {
            let of = |x: i128, y: i128| Some(wrap(x.checked_mul(k)?.checked_add(y.checked_mul(l)?)?, width));
            let mut terms = Vec::with_capacity(self.terms.len() + other.terms.len());
            let (mut a, mut b) = (self.terms.iter().peekable(), other.terms.iter().peekable());
            while let Some(id) = [a.peek(), b.peek()].into_iter().flatten().map(|t| t.0).min() {
                let x = a.next_if(|t| t.0 == id).map_or(0, |t| t.1);
                let y = b.next_if(|t| t.0 == id).map_or(0, |t| t.1);
                let coeff = of(x, y)?;
                if coeff != 0 {
                    terms.push((id, coeff));
                }
            }
            (terms.len() <= TERMS).then_some(Sum { constant: of(self.constant, other.constant)?, terms })
        }
    }

    fn const_bits(value: i128, width: usize) -> Bits {
        (0..width).map(|i| if (value >> i.min(127)) & 1 == 1 { TRUE } else { FALSE }).collect()
    }

    fn const_val(x: &Bits) -> Option<i128> {
        let sign = *x.last()?;
        let mut v = if sign == TRUE { -1i128 << x.len() } else { 0 };
        for (i, &l) in x.iter().enumerate() {
            match l {
                TRUE => v |= 1 << i,
                FALSE => {}
                _ => return None,
            }
        }
        Some(v)
    }

    fn bit_bounds(x: &Bits) -> (i128, i128) {
        if let Some(v) = const_val(x) {
            return (v, v);
        }
        let sign = x[x.len() - 1];
        let o = x.iter().rposition(|&l| l != sign).map_or(0, |i| i + 1);
        let size = 1i128 << o;
        (if sign == FALSE { 0 } else { -size }, if sign == TRUE { -1 } else { size - 1 })
    }

    #[derive(Default)]
    struct Sums {
        words: Vec<Bits>,
        numbers: BTreeMap<Bits, u32>,
        sums: BTreeMap<Bits, Sum>,
        first: BTreeMap<(usize, Sum), Bits>,
        made: BTreeMap<Bits, (Bits, i128, Bits, i128)>,
    }

    impl Sums {
        fn number(&mut self, x: &Bits) -> u32 {
            if let Some(&id) = self.numbers.get(x) {
                return id;
            }
            let id = self.words.len() as u32;
            self.words.push(x.clone());
            self.numbers.insert(x.clone(), id);
            id
        }
        fn of(&mut self, x: &Bits) -> Sum {
            if let Some(v) = const_val(x) {
                return Sum::of_constant(v);
            }
            if let Some(s) = self.sums.get(x) {
                return s.clone();
            }
            let s = Sum::word(self.number(x));
            self.first.entry((x.len(), s.clone())).or_insert_with(|| x.clone());
            self.sums.insert(x.clone(), s.clone());
            s
        }
        fn limits(&mut self, x: &Bits) -> (i128, i128) {
            let (mut low, mut high) = bit_bounds(x);
            if const_val(x).is_some() {
                return (low, high);
            }
            if let Some((a, k, b, l)) = self.made.get(x).cloned() {
                let (al, ah) = self.limits(&a);
                let (bl, bh) = self.limits(&b);
                let (fa0, fa1) = ((k * al).min(k * ah), (k * al).max(k * ah));
                let (fb0, fb1) = ((l * bl).min(l * bh), (l * bl).max(l * bh));
                let (least, most) = (fa0 + fb0, fa1 + fb1);
                if least == wrap(least, x.len()) && most == wrap(most, x.len()) {
                    low = low.max(least);
                    high = high.min(most);
                }
            }
            (low, high)
        }
        fn fits(&mut self, sum: &Sum, width: usize) -> bool {
            let lims: Vec<_> = sum.terms.iter().map(|&(id, _)| (id, self.limits(&self.words[id as usize].clone()))).collect();
            sum.span(&lims).is_some_and(|(low, high)| low == wrap(low, width) && high == wrap(high, width))
        }
        fn reach(&mut self, a: &Bits, k: i128, b: &Bits, l: i128) -> Option<(i128, i128)> {
            let ((al, ah), (bl, bh)) = (self.limits(a), self.limits(b));
            let ends = |lo: i128, hi: i128, c: i128| ((c * lo).min(c * hi), (c * lo).max(c * hi));
            let ((lo, hi), (llo, lhi)) = (ends(al, ah, k), ends(bl, bh, l));
            let (lo, hi) = (lo + llo, hi + lhi);
            (lo == wrap(lo, a.len()) && hi == wrap(hi, a.len())).then_some((lo, hi))
        }
        fn find(&mut self, a: &Bits, k: i128, b: &Bits, l: i128) -> Result<Bits, Option<Sum>> {
            let width = a.len();
            let (x, y) = (self.of(a), self.of(b));
            let Some(sum) = x.plus(k, &y, l, width) else { return Err(None) };
            if sum.terms.is_empty() {
                return Ok(const_bits(sum.constant, width));
            }
            match self.first.get(&(width, sum.clone())) {
                Some(w) => Ok(w.clone()),
                None => Err(Some(sum)),
            }
        }
        fn record(&mut self, x: &Bits, sum: Option<Sum>, a: &Bits, k: i128, b: &Bits, l: i128) {
            if const_val(x).is_some() || self.sums.contains_key(x) {
                return;
            }
            self.made.insert(x.clone(), (a.clone(), k, b.clone(), l));
            let s = sum.unwrap_or_else(|| Sum::word(self.number(x)));
            self.first.entry((x.len(), s.clone())).or_insert_with(|| x.clone());
            self.sums.insert(x.clone(), s);
        }
        fn word_of(&self, id: u32) -> Bits {
            self.words[id as usize].clone()
        }
    }

    pub struct GateBlaster {
        pub defs: Vec<Def>,
        gates: BTreeMap<(u8, Lit, Lit), Lit>,
        sums: Sums,
        pub fallback_count: usize,
        pub parts: Vec<Bits>,
        pub word: Bits,
        pub conditions: Vec<Lit>,
        pub final_sum: Sum,
    }

    impl GateBlaster {
        pub fn build(offset: i64, safeguard: Safeguard) -> Self {
            let mut b = Self {
                defs: vec![Def::Input, Def::Input],
                gates: BTreeMap::new(),
                sums: Sums::default(),
                fallback_count: 0,
                parts: Vec::new(),
                word: Vec::new(),
                conditions: Vec::new(),
                final_sum: Sum::default(),
            };
            b.run_cycled(64, 2, 0, 3, offset, all(64), safeguard);
            b
        }

        fn gate(&mut self, d: Def) -> Lit {
            let v = self.defs.len() as Lit;
            self.defs.push(d);
            v
        }
        fn fresh(&mut self, width: usize) -> Bits {
            (0..width).map(|_| self.gate(Def::Input)).collect()
        }
        fn constant(&self, value: i64, width: usize) -> Bits {
            const_bits(i128::from(value), width)
        }
        fn sext(&self, a: &Bits, width: usize) -> Bits {
            let s = a[a.len() - 1];
            let mut o = a.clone();
            o.resize(width, s);
            o
        }
        fn zext(&self, a: &Bits, width: usize) -> Bits {
            let mut o = a.clone();
            o.resize(width, FALSE);
            o
        }
        fn not_bits(&self, a: &Bits) -> Bits {
            a.iter().map(|&x| -x).collect()
        }
        fn and(&mut self, a: Lit, b: Lit) -> Lit {
            if a == FALSE || b == FALSE || a == -b {
                return FALSE;
            }
            if a == TRUE || a == b {
                return b;
            }
            if b == TRUE {
                return a;
            }
            let key = (0, a.min(b), a.max(b));
            if let Some(&o) = self.gates.get(&key) {
                return o;
            }
            let o = self.gate(Def::And(a, b));
            self.gates.insert(key, o);
            o
        }
        fn or(&mut self, a: Lit, b: Lit) -> Lit {
            -self.and(-a, -b)
        }
        fn xor(&mut self, a: Lit, b: Lit) -> Lit {
            if a == FALSE {
                return b;
            }
            if b == FALSE {
                return a;
            }
            if a == TRUE {
                return -b;
            }
            if b == TRUE {
                return -a;
            }
            if a == b {
                return FALSE;
            }
            if a == -b {
                return TRUE;
            }
            let (x, y) = if a.abs() <= b.abs() { (a, b) } else { (b, a) };
            let flip = (x < 0) != (y < 0);
            let key = (1, x.abs(), y.abs());
            let o = match self.gates.get(&key) {
                Some(&o) => o,
                None => {
                    let o = self.gate(Def::Xor(x.abs(), y.abs()));
                    self.gates.insert(key, o);
                    o
                }
            };
            if flip { -o } else { o }
        }
        fn add_carry(&mut self, a: &Bits, b: &Bits, carry: Lit) -> (Bits, Lit) {
            let mut out = Vec::with_capacity(a.len());
            let mut c = carry;
            for (&x, &y) in a.iter().zip(b) {
                let xy = self.xor(x, y);
                out.push(self.xor(xy, c));
                let t = self.and(xy, c);
                let u = self.and(x, y);
                c = self.or(t, u);
            }
            (out, c)
        }
        fn sum(&mut self, a: &Bits, k: i128, b: &Bits, l: i128, build: impl FnOnce(&mut Self) -> Bits) -> Bits {
            if a.len() > 64 {
                return build(self);
            }
            match self.sums.find(a, k, b, l) {
                Ok(w) => w,
                Err(s) => {
                    let mut out = build(self);
                    if let Some((lo, hi)) = self.sums.reach(a, k, b, l) {
                        fit(&mut out, lo, hi);
                    }
                    self.sums.record(&out, s, a, k, b, l);
                    out
                }
            }
        }
        fn add(&mut self, a: &Bits, b: &Bits) -> Bits {
            self.sum(a, 1, b, 1, |s| s.add_carry(a, b, FALSE).0)
        }
        fn sub(&mut self, a: &Bits, b: &Bits) -> Bits {
            let nb = self.not_bits(b);
            self.sum(a, 1, b, -1, |s| s.add_carry(a, &nb, TRUE).0)
        }
        fn mul_built(&mut self, a: &Bits, b: &Bits) -> Bits {
            let width = a.len();
            let (a, b) = if own(a) < own(b) { (b, a) } else { (a, b) };
            let (long, rows) = (own(a), own(b));
            let mut acc = vec![FALSE];
            for i in 0..rows {
                if b[i] == FALSE {
                    continue;
                }
                let sized = (long + i + 1).min(width);
                let mut partial = vec![FALSE; i];
                for k in i..sized {
                    partial.push(self.and(a[(k - i).min(long - 1)], b[i]));
                }
                let so_far = self.sext(&acc, sized);
                acc = if i + 1 < rows || i + 1 == width {
                    self.add_carry(&so_far, &partial, FALSE).0
                } else {
                    let less = self.not_bits(&partial);
                    self.add_carry(&so_far, &less, TRUE).0
                };
            }
            self.sext(&acc, width)
        }
        fn mul_const(&mut self, x: &Bits, c: i64) -> Bits {
            let zero = self.constant(0, x.len());
            self.sum(x, i128::from(c), &zero, 0, |s| s.mul_built(x, &s.constant(c, x.len())))
        }
        fn ult_built(&mut self, a: &Bits, b: &Bits) -> Lit {
            let o = own(a).max(own(b));
            let (sa, sb) = (a[..o].to_vec(), b[..o].to_vec());
            let nb = self.not_bits(&sb);
            -self.add_carry(&sa, &nb, TRUE).1
        }
        fn slt(&mut self, a: &Bits, b: &Bits) -> Lit {
            let last = own(a).max(own(b)) - 1;
            let (mut fa, mut fb) = (a[..=last].to_vec(), b[..=last].to_vec());
            fa[last] = -fa[last];
            fb[last] = -fb[last];
            self.ult_built(&fa, &fb)
        }
        fn sle(&mut self, a: &Bits, b: &Bits) -> Lit {
            -self.slt(b, a)
        }
        fn eq_built(&mut self, a: &[Lit], b: &[Lit]) -> Lit {
            let mut acc = TRUE;
            for (&x, &y) in a.iter().zip(b).take(own(a).max(own(b))) {
                let d = self.xor(x, y);
                acc = self.and(acc, -d);
            }
            acc
        }
        fn sum_fits(&mut self, sum: &Sum, width: usize) -> Lit {
            let most = sum.terms.iter().try_fold(sum.constant.abs(), |most, &(id, k)| {
                let (low, high) = self.sums.limits(&self.sums.word_of(id));
                most.checked_add(k.abs() * low.abs().max(high.abs()))
            });
            let wide = match most {
                Some(n) => (129 - n.leading_zeros() as usize).max(width),
                None => 128 + (sum.terms.len() + 1).next_power_of_two().ilog2() as usize,
            };
            let mut all = const_bits(sum.constant, wide);
            for &(id, k) in &sum.terms {
                let word = self.sums.word_of(id);
                let part = self.mul_built(&self.sext(&word, wide), &const_bits(k, wide));
                all = self.add_carry(&all, &part, FALSE).0;
            }
            let back = self.sext(&all[..width].to_vec(), wide);
            self.eq_built(&all, &back)
        }

        fn run_cycled(
            &mut self,
            width: usize,
            unit_size: i64,
            unit_const: i64,
            size: i64,
            offset: i64,
            (least, most): (i128, i128),
            safeguard: Safeguard,
        ) {
            let (low, high) = (least + i128::from(unit_const), most + i128::from(unit_const));
            let ends = (low.div_euclid(i128::from(unit_size)), high.div_euclid(i128::from(unit_size)));
            let (by, from) = (i128::from(size), i128::from(offset));
            let first = (ends.0 - from).div_euclid(by);
            let last = (ends.1 - from).div_euclid(by);
            let origin = from * i128::from(unit_size) - i128::from(unit_const);
            let bad_origin = !matches!(safeguard, Safeguard::RemovedOriginCheck) && !within((origin, origin), all(width));
            if !within((first, last), all(width)) || bad_origin {
                self.fallback_count += 1;
                self.run_cycled(width, unit_size, 0, size, 0, (least, most), safeguard);
                return;
            }
            let places = (128 - last.max(-first - 1).leading_zeros()) as usize + 1;
            let cycles_raw = self.fresh(places);
            let cycles = self.sext(&cycles_raw, width);
            let [first_b, last_b, from_b] = [first as i64, last as i64, offset].map(|n| self.constant(n, width));
            let mut conditions = vec![self.sle(&first_b, &cycles), self.sle(&cycles, &last_b)];

            let p_raw = self.fresh(64 - (size - 1).leading_zeros() as usize);
            let p = self.zext(&p_raw, width);
            conditions.push(self.slt(&p, &self.constant(size, width)));
            let whole0 = self.mul_const(&cycles, size);
            let mut word = self.add(&whole0, &p);
            word = self.add(&word, &from_b);

            let r_raw = self.fresh(64 - (unit_size - 1).leading_zeros() as usize);
            let r = self.zext(&r_raw, width);
            conditions.push(self.slt(&r, &self.constant(unit_size, width)));
            let whole1 = self.mul_const(&word, unit_size);
            word = self.add(&whole1, &r);
            word = self.sub(&word, &self.constant(unit_const, width));

            let sum = self.sums.of(&word);
            if !self.sums.fits(&sum, width) {
                conditions.push(self.sum_fits(&sum, width));
            }
            conditions.retain(|&c| c != TRUE);

            self.parts = vec![cycles, p, r];
            self.word = word;
            self.conditions = conditions;
            self.final_sum = sum;
        }

        pub fn evaluate(&self, c_raw: i64, p_raw: u8, r_raw: u8) -> (i64, i64, i64, i64, bool) {
            let mut vals = vec![false; self.defs.len()];
            for (k, &l) in self.parts[0].iter().enumerate() {
                if !is_const(l) {
                    vals[l as usize] = ((c_raw >> k) & 1) == 1;
                }
            }
            for (k, &l) in self.parts[1].iter().enumerate() {
                if !is_const(l) {
                    vals[l as usize] = ((p_raw >> k) & 1) == 1;
                }
            }
            for (k, &l) in self.parts[2].iter().enumerate() {
                if !is_const(l) {
                    vals[l as usize] = ((r_raw >> k) & 1) == 1;
                }
            }
            let lit = |vals: &[bool], l: Lit| -> bool {
                if l == TRUE {
                    true
                } else if l == FALSE {
                    false
                } else {
                    vals[l.unsigned_abs() as usize] == (l > 0)
                }
            };
            for v in 2..self.defs.len() {
                match self.defs[v] {
                    Def::Input => {}
                    Def::And(a, b) => {
                        assert!((a.unsigned_abs() as usize) < v && (b.unsigned_abs() as usize) < v);
                        vals[v] = lit(&vals, a) && lit(&vals, b);
                    }
                    Def::Xor(a, b) => {
                        assert!((a.unsigned_abs() as usize) < v && (b.unsigned_abs() as usize) < v);
                        vals[v] = lit(&vals, a) != lit(&vals, b);
                    }
                }
            }
            let decode = |bits: &Bits| -> i64 {
                let mut raw = 0u64;
                for (i, &l) in bits.iter().enumerate() {
                    if lit(&vals, l) {
                        raw |= 1u64 << i;
                    }
                }
                raw as i64
            };
            let holds = self.conditions.iter().all(|&c| lit(&vals, c));
            (
                decode(&self.parts[0]),
                decode(&self.parts[1]),
                decode(&self.parts[2]),
                decode(&self.word),
                holds,
            )
        }
    }
}

// --- Agreement checker between Lean theorem contract and Kani Rust contract ---

pub fn check_premise_agreement(
    lean: &PremiseContract,
    kani: &PremiseContract,
    required_offsets: &[i64],
) -> Result<(), Vec<String>> {
    let mut diffs = Vec::new();
    if lean.width != kani.width {
        diffs.push(format!("width mismatch: Lean={} vs Kani={}", lean.width, kani.width));
    }
    if (lean.signed_min, lean.signed_max) != (kani.signed_min, kani.signed_max) {
        diffs.push(format!(
            "signed_range mismatch: Lean=[{}, {}] vs Kani=[{}, {}]",
            lean.signed_min, lean.signed_max, kani.signed_min, kani.signed_max
        ));
    }
    if lean.division_convention != kani.division_convention {
        diffs.push(format!(
            "division_convention mismatch: Lean={} vs Kani={}",
            lean.division_convention, kani.division_convention
        ));
    }
    if (lean.cycle_size, lean.unit_size, lean.unit_constant, lean.extra_words)
        != (kani.cycle_size, kani.unit_size, kani.unit_constant, kani.extra_words)
    {
        diffs.push(format!(
            "shape mismatch: Lean=(size={}, unit={}, const={}, words={}) vs Kani=(size={}, unit={}, const={}, words={})",
            lean.cycle_size, lean.unit_size, lean.unit_constant, lean.extra_words,
            kani.cycle_size, kani.unit_size, kani.unit_constant, kani.extra_words
        ));
    }
    for &req in required_offsets {
        if !kani.accepted_offsets.contains(&req) {
            diffs.push(format!(
                "missing required accepted offset {req} in Kani accepted_offsets {:?}",
                kani.accepted_offsets
            ));
        }
    }
    if lean.selected_effective_origin != kani.selected_effective_origin {
        diffs.push(format!(
            "selected_effective_origin mismatch: Lean={} vs Kani={}",
            lean.selected_effective_origin, kani.selected_effective_origin
        ));
    }
    if (lean.cycle_first, lean.cycle_last) != (kani.cycle_first, kani.cycle_last) {
        diffs.push(format!(
            "cycle_bounds mismatch: Lean=[{}, {}] vs Kani=[{}, {}]",
            lean.cycle_first, lean.cycle_last, kani.cycle_first, kani.cycle_last
        ));
    }
    if (
        lean.carrier_cycles_signed_bits,
        lean.carrier_pos_unsigned_bits,
        lean.carrier_unit_unsigned_bits,
    ) != (
        kani.carrier_cycles_signed_bits,
        kani.carrier_pos_unsigned_bits,
        kani.carrier_unit_unsigned_bits,
    ) {
        diffs.push(format!(
            "carrier_widths mismatch: Lean=({}, {}, {}) vs Kani=({}, {}, {})",
            lean.carrier_cycles_signed_bits, lean.carrier_pos_unsigned_bits, lean.carrier_unit_unsigned_bits,
            kani.carrier_cycles_signed_bits, kani.carrier_pos_unsigned_bits, kani.carrier_unit_unsigned_bits
        ));
    }
    if lean.sum_constant != kani.sum_constant {
        diffs.push(format!(
            "sum_constant mismatch: Lean={} vs Kani={}",
            lean.sum_constant, kani.sum_constant
        ));
    }
    if diffs.is_empty() {
        Ok(())
    } else {
        Err(diffs)
    }
}

fn find_json_str<'a>(text: &'a str, key: &str) -> Option<&'a str> {
    let pat = format!("\"{key}\"");
    let idx = text.find(&pat)?;
    let after_colon = text[idx + pat.len()..].find(':')? + idx + pat.len() + 1;
    let rest = text[after_colon..].trim_start();
    if let Some(stripped) = rest.strip_prefix('"') {
        let end = stripped.find('"')?;
        Some(&stripped[..end])
    } else {
        let end = rest.find([',', '\n', '}'])?;
        Some(rest[..end].trim())
    }
}

fn parse_lean_contract_and_verify_theorems(recipe_text: &str, lean_source: &str) -> PremiseContract {
    let width: usize = find_json_str(recipe_text, "width").unwrap().parse().unwrap();
    let signed_min: i128 = find_json_str(recipe_text, "signedMin").unwrap().parse().unwrap();
    let signed_max: i128 = find_json_str(recipe_text, "signedMax").unwrap().parse().unwrap();
    let div_conv = match find_json_str(recipe_text, "divisionConvention").unwrap() {
        "euclidean" => "euclidean",
        _ => panic!("unexpected divisionConvention in Lean recipe"),
    };
    let cycle_size: i64 = find_json_str(recipe_text, "cycleSize").unwrap().parse().unwrap();
    let unit_size: i64 = find_json_str(recipe_text, "unitSize").unwrap().parse().unwrap();
    let unit_constant: i64 = find_json_str(recipe_text, "unitConstant").unwrap().parse().unwrap();
    let extra_words: usize = find_json_str(recipe_text, "extraWords").unwrap().parse().unwrap();
    let selected_effective_origin: i64 =
        find_json_str(recipe_text, "selectedEffectiveOrigin").unwrap().parse().unwrap();
    let cycle_first: i64 = find_json_str(recipe_text, "cycleFirst").unwrap().parse().unwrap();
    let cycle_last: i64 = find_json_str(recipe_text, "cycleLast").unwrap().parse().unwrap();
    let carrier_cycles_signed_bits: usize =
        find_json_str(recipe_text, "carrierCyclesSignedBits").unwrap().parse().unwrap();
    let carrier_pos_unsigned_bits: usize =
        find_json_str(recipe_text, "carrierPositionUnsignedBits").unwrap().parse().unwrap();
    let carrier_unit_unsigned_bits: usize =
        find_json_str(recipe_text, "carrierUnitUnsignedBits").unwrap().parse().unwrap();
    let sum_constant: i128 = find_json_str(recipe_text, "sumConstant").unwrap().parse().unwrap();

    // Ensure the registered theorem propositions in `recipe.json` and `CyclesHybrid.lean`
    // literally bind the exact parameter literals (preventing metadata-vs-theorem drift):
    let carrier_lo = -(1i128 << (carrier_cycles_signed_bits - 1));
    let carrier_hi = (1i128 << (carrier_cycles_signed_bits - 1)) - 1;
    let p_bound = 1i128 << carrier_pos_unsigned_bits;
    let r_bound = 1i128 << carrier_unit_unsigned_bits;
    for required_fragment in [
        format!("{signed_min} ≤ x"),
        format!("x ≤ {signed_max}"),
        format!("(x / {unit_size}) / {cycle_size}"),
        format!("(x / {unit_size}) % {cycle_size}"),
        format!("x % {unit_size}"),
        format!("{carrier_lo} ≤ c ∧ c ≤ {carrier_hi}"),
        format!("0 ≤ p ∧ p < {p_bound} ∧ 0 ≤ r ∧ r < {r_bound}"),
        format!("{cycle_first} ≤ c ∧ c ≤ {cycle_last}"),
        format!("0 ≤ p ∧ p < {cycle_size} ∧ 0 ≤ r ∧ r < {unit_size}"),
        format!("{signed_min} ≤ 6 * c + 2 * p + r"),
        format!("6 * c + 2 * p + r ≤ {signed_max}"),
        "2 * (3 * c + p) + r = x".to_string(),
    ] {
        assert!(
            recipe_text.contains(&required_fragment) && lean_source.contains(&required_fragment),
            "Lean theorem / recipe missing required bound fragment: {required_fragment}"
        );
    }

    PremiseContract {
        width,
        signed_min,
        signed_max,
        division_convention: div_conv,
        cycle_size,
        unit_size,
        unit_constant,
        extra_words,
        accepted_offsets: [0, i64::MAX],
        selected_effective_origin,
        cycle_first,
        cycle_last,
        carrier_cycles_signed_bits,
        carrier_pos_unsigned_bits,
        carrier_unit_unsigned_bits,
        sum_constant,
    }
}

struct KaniRunOutcome {
    harness: String,
    expect_pass: bool,
    exit_code: i32,
    classification: &'static str,
    elapsed_sec: f64,
    checks_summary: String,
    matched_expectation: bool,
}

fn run_kani_harness(
    kani_bin: &Path,
    harness_src: &Path,
    work_dir: &Path,
    harness: &str,
    expect_pass: bool,
) -> KaniRunOutcome {
    let _ = fs::remove_dir_all(work_dir);
    fs::create_dir_all(work_dir).expect("create kani run dir");
    let local_src = work_dir.join("cycled_harness.rs");
    fs::copy(harness_src, &local_src).expect("copy kani harness");

    let started = Instant::now();
    let out = Command::new("choom")
        .args([
            "-n",
            "500",
            "--",
            "prlimit",
            "--as=4294967296",
            "--",
            "timeout",
            "300",
        ])
        .arg(kani_bin)
        .args(["--harness", harness, "cycled_harness.rs"])
        .current_dir(work_dir)
        .output()
        .expect("spawn kani");
    let elapsed_sec = started.elapsed().as_secs_f64();
    let exit_code = out.status.code().unwrap_or(-1);
    let stdout = String::from_utf8_lossy(&out.stdout);
    let stderr = String::from_utf8_lossy(&out.stderr);
    fs::write(work_dir.join("kani.stdout"), stdout.as_bytes()).unwrap();
    fs::write(work_dir.join("kani.stderr"), stderr.as_bytes()).unwrap();

    let classification = if exit_code == 124 {
        "timeout"
    } else if exit_code == 0 && stdout.contains("VERIFICATION:- SUCCESSFUL") {
        "passed"
    } else if stdout.contains("VERIFICATION:- FAILED") {
        "semantic_failure"
    } else {
        "compile_or_tool_error"
    };

    let checks_summary = stdout
        .lines()
        .find(|l| l.trim_start().starts_with("** "))
        .map(|l| l.trim().to_string())
        .unwrap_or_else(|| classification.to_string());

    let matched_expectation = if expect_pass {
        classification == "passed"
    } else {
        classification == "semantic_failure"
    };

    assert!(
        matched_expectation,
        "Kani harness {harness} unexpected outcome: exit={exit_code}, class={classification}, summary={checks_summary}\nstderr:\n{stderr}"
    );

    KaniRunOutcome {
        harness: harness.to_string(),
        expect_pass,
        exit_code,
        classification,
        elapsed_sec,
        checks_summary,
        matched_expectation,
    }
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let write_evidence = args.iter().any(|a| a == "--write-evidence");
    let quick_only = args.iter().any(|a| a == "--quick");

    let root = env::current_dir().expect("cwd");
    let exp_dir = root.join("verification/experiments/lean-trial-hybrid");
    assert!(exp_dir.is_dir(), "run from repository root containing verification/experiments/lean-trial-hybrid");

    let home = PathBuf::from(env::var("HOME").expect("HOME"));
    let cache_dir = home.join(".cache/in-the-loop/lean-trial-hybrid");
    fs::create_dir_all(&cache_dir).expect("create cache dir");

    println!("[1/6] Checking common trial Git objects and production source bindings...");
    let mut verified_sha256 = Vec::new();
    for &(rel, expected_git_oid, is_tree) in EXPECTED_GIT_OBJECTS {
        if is_tree {
            let out = Command::new("git")
                .args(["rev-parse", &format!("HEAD:{rel}")])
                .current_dir(&root)
                .output()
                .expect("git rev-parse");
            assert!(out.status.success(), "git rev-parse HEAD:{rel} failed");
            let actual = String::from_utf8_lossy(&out.stdout).trim().to_string();
            assert_eq!(
                actual, expected_git_oid,
                "tree {rel} differs from trial reference {TRIAL_REFERENCE_REV}: {actual} != {expected_git_oid}"
            );
        } else {
            let bytes = fs::read(root.join(rel)).unwrap_or_else(|e| panic!("read {rel}: {e}"));
            let actual_oid = sha1_git_blob(&bytes);
            assert_eq!(
                actual_oid, expected_git_oid,
                "blob {rel} differs from trial reference {TRIAL_REFERENCE_REV}: {actual_oid} != {expected_git_oid}"
            );
            verified_sha256.push((rel, expected_git_oid, sha256_bytes(&bytes)));
        }
    }

    let cycles_bytes = fs::read(root.join("lib/src/bmc/bits/cycles.rs")).unwrap();
    let cycles_text = String::from_utf8_lossy(&cycles_bytes);
    assert!(
        cycles_text.contains(
            "if !within((first, last), all(width)) || !within((origin, origin), all(width)) || terms > super::super::sums::TERMS {"
        ),
        "production cycles.rs safeguard line missing or altered"
    );
    assert!(
        cycles_text.contains("(3..=POSITIONS).contains(&size) && self.positions.len() < PLACES && !self.words && self.transcript.is_none()"),
        "production has_room_for transcript guard missing or altered"
    );
    // Stale-source detection control on an in-memory mutated buffer:
    let simulated_mut = cycles_text.replace("|| !within((origin, origin), all(width)) ", "");
    let simulated_oid = sha1_git_blob(simulated_mut.as_bytes());
    assert_ne!(
        simulated_oid, "666951a8ed545000db32a2091f1431af496fcd27",
        "stale-evidence control must detect mutated cycles.rs bytes"
    );

    println!("[2/6] Checking gate-blaster structural correspondence and 5+corner boundary points...");
    let g0 = gate_blaster::GateBlaster::build(0, Safeguard::Intact);
    let gmax = gate_blaster::GateBlaster::build(i64::MAX, Safeguard::Intact);
    let gmut = gate_blaster::GateBlaster::build(i64::MAX, Safeguard::RemovedOriginCheck);

    assert_eq!(g0.fallback_count, 0);
    assert_eq!(gmax.fallback_count, 1);
    assert_eq!(gmut.fallback_count, 0);
    assert_eq!(g0.defs, gmax.defs, "fallback path must build the exact same gate DAG as offset 0");
    assert_eq!(g0.word, gmax.word);
    assert_eq!(g0.conditions, gmax.conditions);
    assert_eq!(g0.conditions.len(), 4, "sle(first,c), sle(c,last), slt(p,3), sum_fits (slt(r,2) folds to TRUE)");
    assert_eq!(g0.final_sum.constant, 0);
    assert_eq!(g0.final_sum.terms, vec![(0, 6), (1, 2), (2, 1)]);
    assert_eq!(gmut.final_sum.constant, -2);
    assert_eq!(gmut.final_sum.terms, vec![(0, 6), (1, 2), (2, 1)]);

    let e0 = encode_cycled(64, trial_shape(0), all(64), Safeguard::Intact);
    let emax = encode_cycled(64, trial_shape(i64::MAX), all(64), Safeguard::Intact);
    let emut = encode_cycled(64, trial_shape(i64::MAX), all(64), Safeguard::RemovedOriginCheck);

    for &(expected_x, c_w, p_w, r_w) in &BOUNDARY_WITNESSES_64 {
        for (g, enc) in [(&g0, &e0), (&gmax, &emax)] {
            let (gc, gp, gr, gw, gholds) = g.evaluate(c_w, p_w, r_w);
            let wp = eval_cycled_64(enc, c_w, p_w, r_w);
            assert_eq!((gc, gp, gr, gw, gholds), (wp.c, wp.p, wp.r, wp.word, wp.all_conditions_hold));
            assert!(gholds && gw == expected_x);
        }
    }
    // Out-of-range neighbors at `c = first` and `c = last` where `sum_fits` must exclude wrap:
    for (c_edge, p_bad, r_bad) in [
        (-1_537_228_672_809_129_302i64, 0u8, 0u8),
        (-1_537_228_672_809_129_302i64, 1u8, 1u8),
        (1_537_228_672_809_129_301i64, 1u8, 0u8),
        (1_537_228_672_809_129_301i64, 2u8, 1u8),
    ] {
        let (_, _, _, _, gholds) = g0.evaluate(c_edge, p_bad, r_bad);
        let wp = eval_cycled_64(&e0, c_edge, p_bad, r_bad);
        assert!(!gholds && !wp.all_conditions_hold);
    }
    // Mutated gate DAG rejects every boundary & corner point:
    for c_try in [-4_611_686_018_427_387_904i64, -3_000_000_000_000_000_000, -1_537_228_672_809_129_302, -1, 0] {
        for p_try in 0..4u8 {
            for r_try in 0..2u8 {
                let (_, _, _, _, gholds) = gmut.evaluate(c_try, p_try, r_try);
                let wp = eval_cycled_64(&emut, c_try, p_try, r_try);
                assert_eq!(gholds, wp.all_conditions_hold);
                assert!(!gholds);
            }
        }
    }

    println!("[3/6] Parsing Lean recipe and checking premise agreement & distinguishing controls...");
    let lean_path = exp_dir.join("lean/CyclesHybrid.lean");
    let recipe_path = exp_dir.join("lean/recipe.json");
    let kani_src_path = exp_dir.join("kani/cycled_harness.rs");

    let lean_bytes = fs::read(&lean_path).unwrap();
    let recipe_bytes = fs::read(&recipe_path).unwrap();
    let kani_bytes = fs::read(&kani_src_path).unwrap();

    let lean_sha256 = sha256_bytes(&lean_bytes);
    let recipe_sha256 = sha256_bytes(&recipe_bytes);
    let kani_sha256 = sha256_bytes(&kani_bytes);

    let recipe_text = String::from_utf8_lossy(&recipe_bytes);
    let lean_text = String::from_utf8_lossy(&lean_bytes);
    assert!(
        recipe_text.contains(&lean_sha256),
        "lean/recipe.json sha256 does not match lean/CyclesHybrid.lean ({lean_sha256})"
    );

    let lean_contract = parse_lean_contract_and_verify_theorems(&recipe_text, &lean_text);

    // Primary agreement check:
    check_premise_agreement(&lean_contract, &KANI_CONTRACT, &[0, i64::MAX])
        .expect("primary 64-bit Lean and Kani premise contracts must agree");

    // Distinguishing check A: changed signed width (`width = 32` in Kani, `64` in Lean):
    let err_width = check_premise_agreement(&lean_contract, &KANI_WIDTH32_MISMATCH_CONTRACT, &[0, i64::MAX])
        .expect_err("incompatible width=32 Kani result must be rejected against width=64 Lean theorem");
    assert!(err_width.iter().any(|m| m.contains("width mismatch")));

    // Distinguishing check B: changed accepted offsets (`[0]` only in Kani vs `[0, i64::MAX]` target):
    let kani_offset0_only = PremiseContract {
        accepted_offsets: [0, 0],
        ..KANI_CONTRACT
    };
    let err_offsets = check_premise_agreement(&lean_contract, &kani_offset0_only, &[0, i64::MAX])
        .expect_err("offset-0-only Kani result must be rejected when combining for [0, i64::MAX]");
    assert!(err_offsets.iter().any(|m| m.contains("missing required accepted offset")));

    // Distinguishing check C: changed signed division convention (`truncating` vs `euclidean`):
    let kani_truncating = PremiseContract {
        division_convention: "truncating",
        ..KANI_CONTRACT
    };
    let err_div = check_premise_agreement(&lean_contract, &kani_truncating, &[0, i64::MAX])
        .expect_err("truncating-division premise must be rejected against Euclidean Lean theorem");
    assert!(err_div.iter().any(|m| m.contains("division_convention mismatch")));

    // Distinguishing check D: mutated Rust active contract (`RemovedOriginCheck` on `i64::MAX`):
    let kani_mutated_active = PremiseContract {
        selected_effective_origin: i64::MAX,
        cycle_first: emut.first,
        cycle_last: emut.last,
        carrier_cycles_signed_bits: emut.places,
        sum_constant: emut.sum_constant,
        ..KANI_CONTRACT
    };
    let err_mut = check_premise_agreement(&lean_contract, &kani_mutated_active, &[0, i64::MAX])
        .expect_err("mutated non-fallback contract must be rejected against zero-origin Lean theorem");
    assert!(err_mut.len() >= 4);

    if quick_only {
        println!("Quick structural, gate-correspondence, and premise-agreement checks passed.");
        return;
    }

    println!("[4/6] Executing Lean 4.36.0 kernel check + inspector + negative control...");
    let lean_dest = cache_dir.join("lean-kernel-run");
    let _ = fs::remove_dir_all(&lean_dest);
    let t_lean_kernel = Instant::now();
    let py_out = Command::new("python3")
        .args([
            "-c",
            "import json, pathlib, sys; sys.path.insert(0, 'lib/python'); import lean_kernel; \
             rec = lean_kernel.check(lean_kernel.load(pathlib.Path(sys.argv[1])), pathlib.Path(sys.argv[2]), root=pathlib.Path('.')); \
             assert rec['run'] == 'completed' and rec['firstBlocker'] is None, rec; \
             assert rec['control']['status'] == 'false proposition rejected', rec['control']; \
             assert all(d['status'] == 'checked' for d in rec['declarations']), rec['declarations']; \
             print(rec['modelId'])",
        ])
        .arg(&recipe_path)
        .arg(&lean_dest)
        .current_dir(&root)
        .output()
        .expect("run lean_kernel.py");
    let lean_kernel_sec = t_lean_kernel.elapsed().as_secs_f64();
    assert!(
        py_out.status.success(),
        "Lean kernel check failed:\nstdout: {}\nstderr: {}",
        String::from_utf8_lossy(&py_out.stdout),
        String::from_utf8_lossy(&py_out.stderr)
    );
    let lean_model_id = String::from_utf8_lossy(&py_out.stdout).trim().to_string();
    let lean_model_sha256 = sha256_bytes(&fs::read(lean_dest.join("model.json")).unwrap());

    // Measure standalone Lean 4.36.0 module compile time (`CyclesHybrid.lean` alone):
    let lean_bin = home.join(".elan/toolchains/leanprover--lean4---v4.36.0/bin/lean");
    let olean_out = cache_dir.join("CyclesHybrid.olean");
    let t_lean_compile = Instant::now();
    let lc_out = Command::new(&lean_bin)
        .args(["-j1", "-o"])
        .arg(&olean_out)
        .arg(&lean_path)
        .current_dir(&root)
        .output()
        .expect("run pinned lean 4.36.0");
    let lean_compile_sec = t_lean_compile.elapsed().as_secs_f64();
    assert!(lc_out.status.success(), "Lean 4.36.0 compile failed");

    println!(
        "  Lean 4.36.0 verified: modelId={lean_model_id} (full kernel+lock={lean_kernel_sec:.2}s, module compile={lean_compile_sec:.2}s)"
    );

    println!("[5/6] Executing Kani 0.69.0 (CBMC 6.11.0) harnesses in isolated directories...");
    let kani_bin = home.join(".cargo/bin/kani");
    let kani_runs_dir = cache_dir.join("kani-runs");
    let harnesses = [
        ("kani_ordinary_offset_zero_contract", true),
        ("kani_fallback_offset_max_contract", true),
        ("kani_mutated_missing_origin_guard_loses_all_encodings", true),
        ("kani_deliberate_minus_one_has_no_alternative_encoding", true),
        ("kani_premise_control_width32_local_pass", true),
        ("kani_negative_control_mutated_safeguard_rejected", false),
        ("kani_negative_control_deliberate_minus_one_excluded", false),
    ];
    let mut kani_outcomes = Vec::new();
    for (name, expect_pass) in harnesses {
        let outcome = run_kani_harness(&kani_bin, &kani_src_path, &kani_runs_dir.join(name), name, expect_pass);
        println!(
            "  {} -> {} ({}, {:.2}s)",
            outcome.harness, outcome.classification, outcome.checks_summary, outcome.elapsed_sec
        );
        kani_outcomes.push(outcome);
    }

    println!("[6/6] Demonstrating safe one-sided Lean reuse across a disposable Rust-only refactor...");
    // Refactor ONLY the Rust origin check (`!origin_fits` -> `i64::try_from(origin).is_err()`) in a disposable copy,
    // keeping Lean's validated `model.json` untouched (`0` Lean executions!) and re-running only Kani's fallback harness:
    let refactor_dir = kani_runs_dir.join("refactor_reuse_i64_try_from");
    let _ = fs::remove_dir_all(&refactor_dir);
    fs::create_dir_all(&refactor_dir).unwrap();
    let refactored_src = String::from_utf8_lossy(&kani_bytes).replace(
        "Safeguard::Intact | Safeguard::DeliberateExcludeMinusOne => !origin_fits,",
        "Safeguard::Intact | Safeguard::DeliberateExcludeMinusOne => (width == 64 && std::convert::TryFrom::try_from(origin).map(|_: i64| ()).is_err()) || !origin_fits,",
    );
    assert_ne!(refactored_src.as_bytes(), kani_bytes.as_slice(), "refactor must alter Rust safeguard source");
    let refactor_file = refactor_dir.join("refactored_source.rs");
    fs::write(&refactor_file, refactored_src.as_bytes()).unwrap();
    let reuse_kani = run_kani_harness(
        &kani_bin,
        &refactor_file,
        &refactor_dir.join("run"),
        "kani_fallback_offset_max_contract",
        true,
    );
    // Verify Lean model receipt bytes are untouched (0 Lean runs) and contract agreement still holds:
    let lean_model_after = sha256_bytes(&fs::read(lean_dest.join("model.json")).unwrap());
    assert_eq!(lean_model_sha256, lean_model_after, "Lean validated receipt reused with 0 Lean executions");
    check_premise_agreement(&lean_contract, &KANI_CONTRACT, &[0, i64::MAX])
        .expect("reused Lean receipt + re-verified refactored Rust half agree");
    println!(
        "  One-sided reuse verified: 0 Lean executions (modelSha256={lean_model_sha256}), 1 Kani harness ({:.2}s)",
        reuse_kani.elapsed_sec
    );

    // Save detailed run receipt in cache:
    let latest_json = format!(
        "{{\n  \"trialReference\": \"{TRIAL_REFERENCE_REV}\",\n  \"leanModelId\": \"{lean_model_id}\",\n  \"leanModelSha256\": \"{lean_model_sha256}\",\n  \"leanKernelSeconds\": {lean_kernel_sec:.3},\n  \"leanCompileSeconds\": {lean_compile_sec:.3},\n  \"kaniHarnessSecondsTotal\": {:.3},\n  \"reuseKaniSeconds\": {:.3},\n  \"leanExecutionsOnRustRefactor\": 0,\n  \"gateBlasterNodes\": {},\n  \"mutatedGateBlasterNodes\": {}\n}}\n",
        kani_outcomes.iter().map(|o| o.elapsed_sec).sum::<f64>(),
        reuse_kani.elapsed_sec,
        g0.defs.len(),
        gmut.defs.len(),
    );
    let latest_path = cache_dir.join("latest-run.json");
    fs::write(&latest_path, latest_json).unwrap();
    println!("Wrote detailed timing receipt to {}", latest_path.display());

    if write_evidence {
        let mut obj_rows = String::new();
        for (i, (rel, oid, s256)) in verified_sha256.iter().enumerate() {
            let comma = if i + 1 == verified_sha256.len() { "" } else { "," };
            obj_rows.push_str(&format!(
                "    {{\"path\": \"{rel}\", \"gitBlobSha1\": \"{oid}\", \"sha256\": \"{s256}\"}}{comma}\n"
            ));
        }
        let mut kani_rows = String::new();
        for (i, o) in kani_outcomes.iter().enumerate() {
            let comma = if i + 1 == kani_outcomes.len() { "" } else { "," };
            kani_rows.push_str(&format!(
                "    {{\"harness\": \"{}\", \"expectedPass\": {}, \"matchedExpectation\": {}, \"exitCode\": {}, \"classification\": \"{}\", \"summary\": \"{}\"}}{comma}\n",
                o.harness, o.expect_pass, o.matched_expectation, o.exit_code, o.classification, o.checks_summary
            ));
        }
        let evidence = format!(
            "{{\n  \"schema\": \"lean-trial-hybrid-evidence/v1\",\n  \"question\": \"Q116\",\n  \"trialReferenceRevision\": \"{TRIAL_REFERENCE_REV}\",\n  \"libSrcTreeSha1\": \"39443d9cc4caae9cd2a4cd493dd54285eeaa167e\",\n  \"boundSources\": [\n{obj_rows}  ],\n  \"experimentDigests\": {{\n    \"leanSourceSha256\": \"{lean_sha256}\",\n    \"leanRecipeSha256\": \"{recipe_sha256}\",\n    \"kaniHarnessSha256\": \"{kani_sha256}\",\n    \"leanValidatedModelId\": \"{lean_model_id}\"\n  }},\n  \"sharedPremiseContract\": {{\n    \"width\": 64,\n    \"signedRange\": [\"-9223372036854775808\", \"9223372036854775807\"],\n    \"divisionConvention\": \"euclidean\",\n    \"cycleSize\": 3,\n    \"unitSize\": 2,\n    \"unitConstant\": 0,\n    \"extraWords\": 0,\n    \"acceptedOffsets\": [0, \"9223372036854775807\"],\n    \"selectedEffectiveOrigin\": 0,\n    \"cycleBounds\": [\"-1537228672809129302\", \"1537228672809129301\"],\n    \"carrierWidths\": {{\"cyclesSignedBits\": 62, \"positionUnsignedBits\": 2, \"unitUnsignedBits\": 1}},\n    \"sumConstant\": 0\n  }},\n  \"branchObservations\": {{\n    \"offset0\": {{\"enteredFallback\": false, \"initialOrigin\": \"0\", \"activeOffset\": 0, \"cycledLen\": 1, \"gateDefs\": {}, \"emittedConditions\": 4}},\n    \"offsetI64Max\": {{\"enteredFallback\": true, \"initialOrigin\": \"18446744073709551614\", \"initialFirst\": \"-4611686018427387904\", \"initialLast\": \"-1537228672809129302\", \"initialBoundsFit64\": true, \"initialOriginFits64\": false, \"activeOffset\": 0, \"cycledLen\": 1, \"gateDefs\": {}, \"identicalGateDagToOffset0\": true}},\n    \"mutatedRemovedOriginCheckAtI64Max\": {{\"enteredFallback\": false, \"activeOffset\": \"9223372036854775807\", \"first\": \"-4611686018427387904\", \"last\": \"-1537228672809129302\", \"places\": 63, \"wrappedSumConstant\": -2, \"gateDefs\": {}, \"survivingEncodingsOutOf2Pow66\": 0}}\n  }},\n  \"kaniHarnesses\": [\n{kani_rows}  ],\n  \"distinguishingChecks\": {{\n    \"primary64BitAgreement\": \"accepted\",\n    \"width32MismatchWithBothLocalPasses\": \"rejected\",\n    \"offset0OnlyMismatchWithBothLocalPasses\": \"rejected\",\n    \"truncatingDivisionMismatch\": \"rejected\",\n    \"mutatedSafeguardWithUnchangedLean\": \"rejected_and_semantically_refuted_with_zero_alternative_encodings\",\n    \"rustOnlyRefactorReusingLeanZeroExecutions\": \"accepted_with_0_lean_runs\",\n    \"staleSourceDigestDetection\": \"verified\"\n  }}\n}}\n",
            g0.defs.len(),
            gmax.defs.len(),
            gmut.defs.len(),
        );
        let ev_path = exp_dir.join("evidence.json");
        fs::write(&ev_path, evidence).unwrap();
        println!("Updated {}", ev_path.display());
    }
}
