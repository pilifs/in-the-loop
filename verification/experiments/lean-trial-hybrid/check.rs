//! Self-contained verification, source-binding, premise-agreement, and single-probe
//! driver for Q116 (`verification/experiments/lean-trial-hybrid/`).
//!
//! Default mode (`--structural`, or no probe flag) runs in-process (< 0.1 s, no Lean/Kani/Cargo
//! subprocesses): it verifies all nine production working-tree file pins and worktree cleanliness,
//! all proof-input pins (including compatibility with the dated snapshot `evidence.json`),
//! the complete five-theorem Lean declaration inventory (including
//! `CyclesHybrid.hybrid_target_from_halves`), the mirror gate-model checks, and the four premise-
//! agreement / mismatch rejection controls. There is intentionally no static `--write-evidence`
//! generator so constants can never masquerade as fresh probe observations.
//!
//! Probe flags run **one bounded single-claim probe at a time** in a fresh, never-deleted
//! subdirectory under `$TMPDIR` (falling back to `$HOME/.cache/in-the-loop` when `TMPDIR` is unset),
//! designed to be wrapped externally with the repository's prescribed probe scope:
//!
//! ```sh
//! systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
//!   choom -n 500 -- timeout 300 "$WORK/check" --probe-kani kani_fallback_offset_max_contract
//! ```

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
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

const TRIAL_REFERENCE_REV: &str = "3452baff566016cbe55e4701094d2ba9606e7d02";
const EXPECTED_LIB_SRC_TREE_SHA1: &str = "39443d9cc4caae9cd2a4cd493dd54285eeaa167e";

/// Direct working-tree file pins (Git blob SHA-1 and SHA-256) covering the trial table plus
/// `sums.rs`, `bits.rs`, and `sat.rs` so any local working-copy edit (e.g. `TERMS = 1` in `sums.rs`)
/// is detected immediately from disk bytes without relying on `HEAD:lib/src` alone.
const PINNED_PRODUCTION_FILES: &[(&str, &str, &str)] = &[
    (
        "lib/Cargo.toml",
        "018c659ce0c6def549a42530518f46f3280970cd",
        "70d585a5b2981ce79f52c66102bf69dc6bbaa7d762a3c6640c6ce84b3fd45171",
    ),
    (
        "lib/Cargo.lock",
        "3fb71957bd8959f849791e2bb7dcb5d0216b4976",
        "15fdde75ae828f724291917322ea6951626c2fbab865d0353b5d3155659eb038",
    ),
    (
        "lib/src/bmc/bits/cycles.rs",
        "666951a8ed545000db32a2091f1431af496fcd27",
        "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249",
    ),
    (
        "lib/src/bmc/cycles.rs",
        "9206b8b8e98e3e494c3d071c2936f825e2f175f8",
        "33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65",
    ),
    (
        "lib/src/bmc/bits/bounds.rs",
        "ac6fa15ea1306ad924f63ad282125e7229248838",
        "2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759",
    ),
    (
        "lib/src/bmc/sums.rs",
        "0e9e2e3227cc2cdf458f68cc05987ea4f30225b1",
        "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965",
    ),
    (
        "lib/src/bmc/bits.rs",
        "75ac4c9585d3ceedfafe48d4c6625674b8a2e699",
        "ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc",
    ),
    (
        "lib/src/bmc/sat.rs",
        "dea4c8b33031047373c57c31be17483e028aea6c",
        "6571dd14199be11df4ac4dc77c05163ebf8801f7a77c522632d9839ac0bf8245",
    ),
    (
        "lib/tests/fixtures/arithmetic/Whole.java",
        "cf485e12d3276e480865a0b9c714ed5219634756",
        "085879b5ed52e5cd23ed3fe99935cbb6b32f3a26c96f38a0036aa5e86cc5743c",
    ),
];

/// Independent reviewed pins for the experiment's own Lean and Kani proof inputs and validated receipt.
/// Updating any of these pins requires human review of the changed theorem statement,
/// Kani harness assertions, and premise-agreement mapping, plus re-running the affected probes
/// and manually recording the new dated snapshot in `evidence.json`.
const PINNED_LEAN_SOURCE_SHA256: &str =
    "994025ea0d53ca58b41d05f8e35d36c8177eaa066e91691ce77fcbbfef3e8133";
const PINNED_LEAN_RECIPE_SHA256: &str =
    "d140f3757a3e4e15f4c6137d96961654aa506517896e356691397ad6b7c1d5d3";
const PINNED_KANI_HARNESS_SHA256: &str =
    "b6e886e4b0e1ac536a7e6421c7f57e72be8ccc922fdb18e4d7a9050d96378828";
const PINNED_LEAN_VALIDATED_MODEL_ID: &str =
    "5882a840c5653f1d0eb5fac770b94c66522014bd350815a6426f292ece5c4672";
const PINNED_LEAN_MODEL_RECEIPT_SHA256: &str =
    "ca0c69ddb656a8ca183e260c31c8aff015aced51acf9f1fbb352f0fef3f8e615";

/// Required closed propositions in `lean/recipe.json` (checked individually by declaration name
/// and exact closed type string, so deleting `CyclesHybrid.hybrid_target_from_halves` or weakening
/// any theorem fails immediately even if file digests were ever refreshed).
const REQUIRED_LEAN_DECLARATIONS: &[(&str, &str, &str)] = &[
    (
        "CyclesHybrid.ediv_vs_tdiv_at_minus_one",
        "theorem ediv_vs_tdiv_at_minus_one",
        "((-1 : Int) / 2 = -1 ∧ (-1 : Int) % 2 = 1) ∧ ((-1 : Int).tdiv 2 = 0 ∧ (-1 : Int).tmod 2 = -1)",
    ),
    (
        "CyclesHybrid.cycled_zero_origin_complete",
        "theorem cycled_zero_origin_complete",
        "∀ (x : Int), -9223372036854775808 ≤ x → x ≤ 9223372036854775807 → let c := (x / 2) / 3; let p := (x / 2) % 3; let r := x % 2; (-2305843009213693952 ≤ c ∧ c ≤ 2305843009213693951 ∧ 0 ≤ p ∧ p < 4 ∧ 0 ≤ r ∧ r < 2) ∧ (-1537228672809129302 ≤ c ∧ c ≤ 1537228672809129301 ∧ 0 ≤ p ∧ p < 3 ∧ 0 ≤ r ∧ r < 2 ∧ -9223372036854775808 ≤ 6 * c + 2 * p + r ∧ 6 * c + 2 * p + r ≤ 9223372036854775807) ∧ (-9223372036854775808 ≤ 3 * c ∧ 3 * c ≤ 9223372036854775807 ∧ -9223372036854775808 ≤ 3 * c + p ∧ 3 * c + p ≤ 9223372036854775807 ∧ -9223372036854775808 ≤ 2 * (3 * c + p) ∧ 2 * (3 * c + p) ≤ 9223372036854775807) ∧ 2 * (3 * c + p) + r = x ∧ (∀ c' p' r' : Int, 0 ≤ p' → p' < 3 → 0 ≤ r' → r' < 2 → 2 * (3 * c' + p') + r' = x → c' = c ∧ p' = p ∧ r' = r)",
    ),
    (
        "CyclesHybrid.boundary_witnesses_64",
        "theorem boundary_witnesses_64",
        "(((-9223372036854775808 : Int) / 2) / 3 = -1537228672809129302 ∧ ((-9223372036854775808 : Int) / 2) % 3 = 2 ∧ (-9223372036854775808 : Int) % 2 = 0 ∧ 2 * (3 * (-1537228672809129302 : Int) + 2) + 0 = -9223372036854775808) ∧ (((-1 : Int) / 2) / 3 = -1 ∧ ((-1 : Int) / 2) % 3 = 2 ∧ (-1 : Int) % 2 = 1 ∧ 2 * (3 * (-1 : Int) + 2) + 1 = -1) ∧ (((0 : Int) / 2) / 3 = 0 ∧ ((0 : Int) / 2) % 3 = 0 ∧ (0 : Int) % 2 = 0 ∧ 2 * (3 * (0 : Int) + 0) + 0 = 0) ∧ (((1 : Int) / 2) / 3 = 0 ∧ ((1 : Int) / 2) % 3 = 0 ∧ (1 : Int) % 2 = 1 ∧ 2 * (3 * (0 : Int) + 0) + 1 = 1) ∧ (((9223372036854775807 : Int) / 2) / 3 = 1537228672809129301 ∧ ((9223372036854775807 : Int) / 2) % 3 = 0 ∧ (9223372036854775807 : Int) % 2 = 1 ∧ 2 * (3 * (1537228672809129301 : Int) + 0) + 1 = 9223372036854775807) ∧ (6 * (-1537228672809129302 : Int) + 2 * 1 + 1 < -9223372036854775808) ∧ (6 * (1537228672809129301 : Int) + 2 * 1 + 0 > 9223372036854775807)",
    ),
    (
        "CyclesHybrid.unfallback_max_offset_empty",
        "theorem unfallback_max_offset_empty",
        "∀ (c p r : Int), ¬ (-4611686018427387904 ≤ c ∧ c ≤ -1537228672809129302 ∧ 0 ≤ p ∧ p < 3 ∧ 0 ≤ r ∧ r < 2 ∧ -9223372036854775808 ≤ -2 + 6 * c + 2 * p + r)",
    ),
    (
        "CyclesHybrid.hybrid_target_from_halves",
        "theorem hybrid_target_from_halves",
        "∀ (rustCond : Int → Int → Int → Bool) (rustWord : Int → Int → Int → Int) (rustNoWrap : Int → Int → Int → Prop), (∀ c p r : Int, -2305843009213693952 ≤ c → c ≤ 2305843009213693951 → 0 ≤ p → p < 4 → 0 ≤ r → r < 2 → ((rustCond c p r = true ↔ (-1537228672809129302 ≤ c ∧ c ≤ 1537228672809129301 ∧ 0 ≤ p ∧ p < 3 ∧ 0 ≤ r ∧ r < 2 ∧ -9223372036854775808 ≤ 6 * c + 2 * p + r ∧ 6 * c + 2 * p + r ≤ 9223372036854775807)) ∧ (rustCond c p r = true → rustWord c p r = 2 * (3 * c + p) + r ∧ rustNoWrap c p r))) → ∀ (x : Int), -9223372036854775808 ≤ x → x ≤ 9223372036854775807 → ∃ c p r : Int, -2305843009213693952 ≤ c ∧ c ≤ 2305843009213693951 ∧ 0 ≤ p ∧ p < 4 ∧ 0 ≤ r ∧ r < 2 ∧ rustCond c p r = true ∧ rustWord c p r = x ∧ rustNoWrap c p r",
    ),
];

/// All Kani harnesses and their exact expected outcome (`None` = pass, `Some(prop)` = exact failed check).
const KANI_HARNESS_SPECS: &[(&str, Option<&str>)] = &[
    ("kani_ordinary_offset_zero_contract", None),
    ("kani_fallback_offset_max_contract", None),
    ("kani_mutated_missing_origin_guard_loses_all_encodings", None),
    ("kani_deliberate_minus_one_has_no_alternative_encoding", None),
    ("kani_premise_control_width32_local_pass", None),
    (
        "kani_negative_control_mutated_safeguard_rejected",
        Some("witness_for_zero_must_survive"),
    ),
    (
        "kani_negative_control_deliberate_minus_one_excluded",
        Some("witness_for_minus_one_must_survive"),
    ),
];

static DIR_SEQ: AtomicU64 = AtomicU64::new(0);

/// Allocates a brand-new unique scratch folder under `$TMPDIR` (falling back to
/// `$HOME/.cache/in-the-loop` only when `TMPDIR` is unset), without ever removing existing paths.
fn fresh_scratch_dir(tag: &str) -> PathBuf {
    let base = match env::var_os("TMPDIR") {
        Some(t) if !t.is_empty() => PathBuf::from(t),
        _ => PathBuf::from(env::var("HOME").expect("HOME")).join(".cache/in-the-loop"),
    };
    fs::create_dir_all(&base).expect("ensure base scratch dir exists");
    let pid = std::process::id();
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let seq = DIR_SEQ.fetch_add(1, Ordering::Relaxed);
    let dir = base.join(format!("q116-{tag}-{pid}-{nanos}-{seq}"));
    fs::create_dir(&dir).unwrap_or_else(|e| panic!("create fresh scratch dir {}: {e}", dir.display()));
    dir
}

// --- Pure-Rust SHA-1 (Git blob verification) and SHA-256 (file pinning) ---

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

// --- Standalone mirror gate model (for structural & boundary comparison with word-level mirror) ---
// NOTE: This is an isolated gate-level mirror, NOT the production `jvmcontract::bmc::bits::Blaster`
// itself (production `Blaster` uses `GateHasher` and records internal `Sums` IDs differently, so equal
// node counts `803` / `1177` and retained-condition counts `4` / `3` do not prove universal gate
// equivalence; use `--probe-native` to execute the real production crate).

mod mirror_gate_model {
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

    pub struct MirrorGateModel {
        pub defs: Vec<Def>,
        gates: BTreeMap<(u8, Lit, Lit), Lit>,
        sums: Sums,
        pub fallback_count: usize,
        pub parts: Vec<Bits>,
        pub word: Bits,
        pub conditions: Vec<Lit>,
        pub final_sum: Sum,
    }

    impl MirrorGateModel {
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

// --- Premise agreement checker ---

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

/// Verifies every required declaration individually in `recipe.json` and `CyclesHybrid.lean`
/// (including the connecting bridge `CyclesHybrid.hybrid_target_from_halves`).
fn verify_required_lean_declarations(recipe_text: &str, lean_source: &str) -> Result<(), String> {
    for &(decl_name, lean_header, expected_type) in REQUIRED_LEAN_DECLARATIONS {
        if !lean_source.contains(lean_header) {
            return Err(format!("Lean source missing declaration header `{lean_header}`"));
        }
        let name_needle = format!("\"name\": \"{decl_name}\"");
        let Some(pos) = recipe_text.find(&name_needle) else {
            return Err(format!("Lean recipe missing required declaration `{decl_name}`"));
        };
        let obj_end = recipe_text[pos..]
            .find('}')
            .map(|e| pos + e + 1)
            .ok_or_else(|| format!("malformed declaration entry for `{decl_name}`"))?;
        let entry = &recipe_text[pos..obj_end];
        let type_needle = format!("\"type\": \"{expected_type}\"");
        if !entry.contains(&type_needle) {
            return Err(format!(
                "Lean recipe declaration `{decl_name}` does not match pinned closed proposition"
            ));
        }
    }
    Ok(())
}

fn parse_lean_contract_and_verify_theorems(recipe_text: &str, lean_source: &str) -> PremiseContract {
    verify_required_lean_declarations(recipe_text, lean_source)
        .unwrap_or_else(|e| panic!("Lean declaration inventory check failed: {e}"));

    let stripped_recipe = recipe_text.replace("CyclesHybrid.hybrid_target_from_halves", "CyclesHybrid.other");
    assert!(
        verify_required_lean_declarations(&stripped_recipe, lean_source).is_err(),
        "declaration inventory check must reject removal of CyclesHybrid.hybrid_target_from_halves"
    );
    let stripped_lean = lean_source.replace("theorem hybrid_target_from_halves", "theorem omitted_bridge");
    assert!(
        verify_required_lean_declarations(recipe_text, &stripped_lean).is_err(),
        "declaration inventory check must reject removal of hybrid_target_from_halves in CyclesHybrid.lean"
    );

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

/// Validates a retained `model.json` receipt semantically against `lean/recipe.json`, the pinned
/// Lean toolchain lock, `foundational-v1`, all 5 checked declarations, the falsified negative
/// control, and the sibling diagnostic logs (`lib/python/lean_reuse.py` rules), and then checks
/// the pinned deterministic receipt SHA-256.
fn validate_retained_lean_receipt(root: &Path, recipe_path: &Path, model_json: &Path) -> Result<String, String> {
    let raw_bytes = fs::read(model_json).map_err(|e| format!("read {}: {e}", model_json.display()))?;
    let actual_sha = sha256_bytes(&raw_bytes);

    let script = r#"
import json, pathlib, sys
root, recipe_path, model_path, expected_model_id = (
    pathlib.Path(sys.argv[1]),
    pathlib.Path(sys.argv[2]),
    pathlib.Path(sys.argv[3]),
    sys.argv[4],
)
sys.path.insert(0, str(root / "lib/python"))
import lean_kernel as kernel

recipe = kernel.load(recipe_path)
kernel.validate(recipe)
model = kernel.load(model_path)

if model.get("schema") != "lean-model-attempt/v1":
    raise SystemExit("unexpected model receipt schema")
if model.get("run") != "completed" or model.get("firstBlocker") is not None:
    raise SystemExit("model receipt did not complete cleanly")
decls = model.get("declarations") or []
if len(decls) != len(recipe["declarations"]) or not decls:
    raise SystemExit("declaration count mismatch or empty declarations")
if model.get("registrationSha256") != kernel.key(recipe):
    raise SystemExit("model registrationSha256 does not match current recipe")

pin = kernel.load(kernel.PIN)
lock = kernel.load(kernel.checked(root / pin["lock"], pin["lockSha256"]))
tool, = [e for e in lock["entries"] if e["id"] == pin["id"]]
identity = {
    "id": pin["id"],
    "version": pin["version"],
    "executableSha256": pin["executableSha256"],
    "tree": tool["tree"],
}
expected_inputs = kernel.ident_inputs(recipe, identity)
if model.get("inputs") != expected_inputs or model.get("modelId") != kernel.key(expected_inputs):
    raise SystemExit("model inputs or modelId differ from current recipe, compiler, inspector, or policy")
if model["modelId"] != expected_model_id:
    raise SystemExit("modelId differs from pinned modelId")

ctrl = model.get("control") or {}
if ctrl.get("status") != "false proposition rejected" or ctrl.get("proposition") != recipe["control"]["proposition"]:
    raise SystemExit("negative control was not rejected on the current control proposition")

for got, exp in zip(decls, recipe["declarations"]):
    if (got.get("name") != exp["name"] or got.get("module") != exp["module"]
            or got.get("type") != exp["type"] or got.get("status") != "checked"):
        raise SystemExit(f"declaration {exp['name']} not checked with exact registered type")
    deps = got.get("dependencies")
    if not isinstance(deps, dict) or (set(deps.values()) - {"foundational"}):
        raise SystemExit(f"declaration {exp['name']} has non-foundational or missing dependency record")

logs = model.get("logs") or {}
required_steps = {"inspector", "compile-CyclesHybrid", "inspect-CyclesHybrid", "control"}
if set(logs) != required_steps:
    raise SystemExit(f"unexpected log steps: {sorted(logs)}")
base_dir = model_path.parent
for step, entry in logs.items():
    if entry.get("exit") != (1 if step == "control" else 0):
        raise SystemExit(f"unexpected exit code on log step {step}")
    for stream in ("stdout", "stderr"):
        info = entry.get(stream) or {}
        f = base_dir / info.get("file", "")
        if not f.is_file() or kernel.sha(f) != info.get("sha256"):
            raise SystemExit(f"missing or altered diagnostic log {step}.{stream}")
for mod in recipe["modules"]:
    mod_copy = base_dir / (mod["name"] + ".lean")
    if not mod_copy.is_file() or kernel.sha(mod_copy) != mod["sha256"]:
        raise SystemExit(f"missing or altered retained module source {mod_copy.name}")
"#;
    let out = Command::new("python3")
        .args(["-c", script])
        .arg(root)
        .arg(recipe_path)
        .arg(model_json)
        .arg(PINNED_LEAN_VALIDATED_MODEL_ID)
        .output()
        .map_err(|e| format!("spawn receipt validator: {e}"))?;
    if !out.status.success() {
        return Err(format!(
            "Lean receipt validation failed: {}{}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        ));
    }
    if actual_sha != PINNED_LEAN_MODEL_RECEIPT_SHA256 {
        return Err(format!(
            "Lean receipt SHA-256 mismatch: {} != pinned {}",
            actual_sha, PINNED_LEAN_MODEL_RECEIPT_SHA256
        ));
    }
    Ok(actual_sha)
}

fn verify_structural_checks(root: &Path, exp_dir: &Path) -> PremiseContract {
    println!("[structural 1/3] Checking production working-tree byte pins and git cleanliness...");
    let tree_out = Command::new("git")
        .args(["rev-parse", "HEAD:lib/src"])
        .current_dir(root)
        .output()
        .expect("git rev-parse HEAD:lib/src");
    assert!(tree_out.status.success(), "git rev-parse HEAD:lib/src failed");
    assert_eq!(
        String::from_utf8_lossy(&tree_out.stdout).trim(),
        EXPECTED_LIB_SRC_TREE_SHA1,
        "HEAD:lib/src differs from trial reference {TRIAL_REFERENCE_REV}"
    );

    let status_out = Command::new("git")
        .args([
            "status",
            "--porcelain",
            "--untracked-files=no",
            "--",
            "lib/src",
            "lib/Cargo.toml",
            "lib/Cargo.lock",
            "lib/tests/fixtures/arithmetic/Whole.java",
        ])
        .current_dir(root)
        .output()
        .expect("git status --porcelain");
    assert!(status_out.status.success(), "git status failed");
    let dirty = String::from_utf8_lossy(&status_out.stdout);
    assert!(
        dirty.trim().is_empty(),
        "production lib/ worktree has uncommitted modifications:\n{dirty}"
    );

    for &(rel, expected_blob_sha1, expected_sha256) in PINNED_PRODUCTION_FILES {
        let bytes = fs::read(root.join(rel)).unwrap_or_else(|e| panic!("read {rel}: {e}"));
        let actual_sha1 = sha1_git_blob(&bytes);
        let actual_sha256 = sha256_bytes(&bytes);
        assert_eq!(
            actual_sha1, expected_blob_sha1,
            "working-tree Git blob mismatch on {rel}: {actual_sha1} != {expected_blob_sha1}"
        );
        assert_eq!(
            actual_sha256, expected_sha256,
            "working-tree SHA-256 mismatch on {rel}: {actual_sha256} != {expected_sha256}"
        );
    }

    let cycles_text = fs::read_to_string(root.join("lib/src/bmc/bits/cycles.rs")).unwrap();
    assert_ne!(
        sha256_bytes(cycles_text.replace("|| !within((origin, origin), all(width)) ", "").as_bytes()),
        "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249"
    );
    let sums_text = fs::read_to_string(root.join("lib/src/bmc/sums.rs")).unwrap();
    assert!(sums_text.contains("pub(super) const TERMS: usize = 16;"));
    assert_ne!(
        sha256_bytes(
            sums_text
                .replace("pub(super) const TERMS: usize = 16;", "pub(super) const TERMS: usize = 1;")
                .as_bytes()
        ),
        "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965"
    );

    println!("[structural 2/3] Checking mirror gate model against word-level mirror on boundaries & edges...");
    let g0 = mirror_gate_model::MirrorGateModel::build(0, Safeguard::Intact);
    let gmax = mirror_gate_model::MirrorGateModel::build(i64::MAX, Safeguard::Intact);
    let gmut = mirror_gate_model::MirrorGateModel::build(i64::MAX, Safeguard::RemovedOriginCheck);

    assert_eq!((g0.fallback_count, gmax.fallback_count, gmut.fallback_count), (0, 1, 0));
    assert_eq!(g0.defs, gmax.defs);
    assert_eq!((g0.defs.len(), gmax.defs.len(), gmut.defs.len()), (803, 803, 1177));
    // In the 63-bit mutant, `first = -2^62` is the minimum of a signed 63-bit vector, so
    // `sle(first, cycles)` folds to `TRUE` alongside `slt(r, 2)`, leaving 3 retained conditions:
    assert_eq!((g0.conditions.len(), gmax.conditions.len(), gmut.conditions.len()), (4, 4, 3));
    assert_eq!(g0.final_sum.constant, 0);
    assert_eq!(gmut.final_sum.constant, -2);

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
    for (c_edge, p_bad, r_bad) in [
        (-1_537_228_672_809_129_302i64, 0u8, 0u8),
        (-1_537_228_672_809_129_302i64, 1u8, 1u8),
        (1_537_228_672_809_129_301i64, 1u8, 0u8),
        (1_537_228_672_809_129_301i64, 2u8, 1u8),
    ] {
        assert!(!g0.evaluate(c_edge, p_bad, r_bad).4 && !eval_cycled_64(&e0, c_edge, p_bad, r_bad).all_conditions_hold);
    }
    for c_try in [-4_611_686_018_427_387_904i64, -3_000_000_000_000_000_000, -1_537_228_672_809_129_302, -1, 0] {
        for p_try in 0..4u8 {
            for r_try in 0..2u8 {
                let gholds = gmut.evaluate(c_try, p_try, r_try).4;
                assert_eq!(gholds, eval_cycled_64(&emut, c_try, p_try, r_try).all_conditions_hold);
                assert!(!gholds);
            }
        }
    }

    println!("[structural 3/3] Checking pinned proof inputs, dated snapshot consistency, and premise agreement...");
    let lean_bytes = fs::read(exp_dir.join("lean/CyclesHybrid.lean")).unwrap();
    let recipe_path = exp_dir.join("lean/recipe.json");
    let recipe_bytes = fs::read(&recipe_path).unwrap();
    let kani_bytes = fs::read(exp_dir.join("kani/cycled_harness.rs")).unwrap();
    let evidence_text = fs::read_to_string(exp_dir.join("evidence.json")).unwrap();

    assert_eq!(
        sha256_bytes(&lean_bytes),
        PINNED_LEAN_SOURCE_SHA256,
        "CyclesHybrid.lean differs from reviewed pin"
    );
    assert_eq!(
        sha256_bytes(&recipe_bytes),
        PINNED_LEAN_RECIPE_SHA256,
        "lean/recipe.json differs from reviewed pin"
    );
    assert_eq!(
        sha256_bytes(&kani_bytes),
        PINNED_KANI_HARNESS_SHA256,
        "kani/cycled_harness.rs differs from reviewed pin"
    );

    // Ensure the dated observation report `evidence.json` is synchronized with every active pin:
    assert!(
        evidence_text.contains("\"recordKind\": \"dated_observed_snapshot\""),
        "evidence.json must declare dated_observed_snapshot"
    );
    for required_pin in [
        PINNED_LEAN_SOURCE_SHA256,
        PINNED_LEAN_RECIPE_SHA256,
        PINNED_KANI_HARNESS_SHA256,
        PINNED_LEAN_VALIDATED_MODEL_ID,
        PINNED_LEAN_MODEL_RECEIPT_SHA256,
    ] {
        assert!(
            evidence_text.contains(required_pin),
            "dated snapshot evidence.json is stale: missing pin {required_pin}"
        );
    }
    for &(_, blob_sha1, file_sha256) in PINNED_PRODUCTION_FILES {
        assert!(
            evidence_text.contains(blob_sha1) && evidence_text.contains(file_sha256),
            "dated snapshot evidence.json is stale: missing production pin {blob_sha1} / {file_sha256}"
        );
    }

    // Self-tests: both a 4-key forged receipt and a schema-tagged empty-declarations receipt must be rejected semantically:
    let bad_dir = fresh_scratch_dir("receipt-negtest");
    let bad_four_key = bad_dir.join("no-facts-4key.json");
    fs::write(
        &bad_four_key,
        format!(
            "{{\"modelId\": \"{PINNED_LEAN_VALIDATED_MODEL_ID}\", \"run\": \"completed\", \"firstBlocker\": null, \"declarations\": []}}\n"
        ),
    )
    .unwrap();
    assert!(
        validate_retained_lean_receipt(root, &recipe_path, &bad_four_key)
            .unwrap_err()
            .contains("unexpected model receipt schema"),
        "4-key forged Lean receipt without schema must be rejected"
    );
    let bad_empty_decls = bad_dir.join("no-facts-schema.json");
    fs::write(
        &bad_empty_decls,
        format!(
            "{{\"schema\": \"lean-model-attempt/v1\", \"modelId\": \"{PINNED_LEAN_VALIDATED_MODEL_ID}\", \"run\": \"completed\", \"firstBlocker\": null, \"declarations\": []}}\n"
        ),
    )
    .unwrap();
    assert!(
        validate_retained_lean_receipt(root, &recipe_path, &bad_empty_decls)
            .unwrap_err()
            .contains("declaration count mismatch or empty declarations"),
        "forged empty-declarations Lean receipt must be rejected"
    );

    let recipe_text = String::from_utf8_lossy(&recipe_bytes);
    let lean_text = String::from_utf8_lossy(&lean_bytes);
    let lean_contract = parse_lean_contract_and_verify_theorems(&recipe_text, &lean_text);

    check_premise_agreement(&lean_contract, &KANI_CONTRACT, &[0, i64::MAX])
        .expect("primary 64-bit Lean and Kani contracts must agree");
    assert!(
        check_premise_agreement(&lean_contract, &KANI_WIDTH32_MISMATCH_CONTRACT, &[0, i64::MAX])
            .unwrap_err()
            .iter()
            .any(|m| m.contains("width mismatch"))
    );
    let kani_offset0_only = PremiseContract { accepted_offsets: [0, 0], ..KANI_CONTRACT };
    assert!(
        check_premise_agreement(&lean_contract, &kani_offset0_only, &[0, i64::MAX])
            .unwrap_err()
            .iter()
            .any(|m| m.contains("missing required accepted offset"))
    );
    let kani_truncating = PremiseContract { division_convention: "truncating", ..KANI_CONTRACT };
    assert!(
        check_premise_agreement(&lean_contract, &kani_truncating, &[0, i64::MAX])
            .unwrap_err()
            .iter()
            .any(|m| m.contains("division_convention mismatch"))
    );
    let kani_mutated_active = PremiseContract {
        selected_effective_origin: i64::MAX,
        cycle_first: emut.first,
        cycle_last: emut.last,
        carrier_cycles_signed_bits: emut.places,
        sum_constant: emut.sum_constant,
        ..KANI_CONTRACT
    };
    assert!(check_premise_agreement(&lean_contract, &kani_mutated_active, &[0, i64::MAX]).is_err());

    println!("Structural checks passed (note: --structural checks pins, declarations, mirror, and agreement without executing Lean or Kani).");
    lean_contract
}

// --- Single-claim probe runners (each allocates its own fresh TMPDIR subfolder) ---

fn probe_lean(root: &Path, exp_dir: &Path) -> PathBuf {
    let recipe_path = exp_dir.join("lean/recipe.json");
    let lean_path = exp_dir.join("lean/CyclesHybrid.lean");
    let work = fresh_scratch_dir("lean");
    let t0 = Instant::now();
    let py_out = Command::new("python3")
        .args([
            "-c",
            "import json, pathlib, sys; sys.path.insert(0, 'lib/python'); import lean_kernel; \
             rec = lean_kernel.check(lean_kernel.load(pathlib.Path(sys.argv[1])), pathlib.Path(sys.argv[2]), root=pathlib.Path('.')); \
             assert rec['run'] == 'completed' and rec['firstBlocker'] is None, rec; \
             assert rec['control']['status'] == 'false proposition rejected', rec['control']; \
             assert len(rec['declarations']) == 5 and all(d['status'] == 'checked' for d in rec['declarations']), rec['declarations']; \
             print(rec['modelId'])",
        ])
        .arg(&recipe_path)
        .arg(&work)
        .current_dir(root)
        .output()
        .expect("run lean_kernel.py");
    let kernel_sec = t0.elapsed().as_secs_f64();
    assert!(
        py_out.status.success(),
        "Lean kernel probe failed:\nstdout: {}\nstderr: {}",
        String::from_utf8_lossy(&py_out.stdout),
        String::from_utf8_lossy(&py_out.stderr)
    );
    let model_id = String::from_utf8_lossy(&py_out.stdout).trim().to_string();
    assert_eq!(model_id, PINNED_LEAN_VALIDATED_MODEL_ID);

    let model_json = work.join("model.json");
    let model_sha = validate_retained_lean_receipt(root, &recipe_path, &model_json)
        .expect("freshly generated Lean model.json must pass full receipt validation");

    let home = PathBuf::from(env::var("HOME").expect("HOME"));
    let lean_bin = home.join(".elan/toolchains/leanprover--lean4---v4.36.0/bin/lean");
    let olean_out = work.join("CyclesHybrid-standalone.olean");
    let t1 = Instant::now();
    let lc = Command::new(&lean_bin)
        .args(["-j1", "-o"])
        .arg(&olean_out)
        .arg(&lean_path)
        .current_dir(root)
        .output()
        .expect("run pinned lean 4.36.0");
    let compile_sec = t1.elapsed().as_secs_f64();
    assert!(lc.status.success(), "Lean standalone compile failed");

    println!(
        "Lean probe passed in {}: modelId={model_id} modelSha256={model_sha} (kernel+lock={kernel_sec:.2}s, compile={compile_sec:.2}s)",
        work.display()
    );
    model_json
}

fn verify_kani_stdout_quality(stdout: &str, harness: &str, expected_failed_property: Option<&str>) -> String {
    assert!(
        !stdout.contains("unwinding assertion loop"),
        "Kani harness {harness} hit an unwinding assertion failure"
    );

    for block in stdout.split("\nCheck ").skip(1) {
        if block.contains("- Status: UNREACHABLE") {
            assert!(
                block.contains("library/core/src/"),
                "User harness check in {harness} was unexpectedly UNREACHABLE:\nCheck {block}"
            );
        }
    }

    let summary_line = stdout
        .lines()
        .find(|l| l.trim_start().starts_with("** "))
        .unwrap_or_else(|| panic!("missing Kani SUMMARY line for {harness}"))
        .trim()
        .to_string();

    match expected_failed_property {
        None => {
            assert!(
                stdout.contains("VERIFICATION:- SUCCESSFUL") && summary_line.starts_with("** 0 of "),
                "expected Kani harness {harness} to pass, got {summary_line}"
            );
            summary_line
        }
        Some(prop) => {
            assert!(
                stdout.contains("VERIFICATION:- FAILED") && summary_line.starts_with("** 1 of "),
                "expected Kani negative harness {harness} to fail on exactly 1 property, got {summary_line}"
            );
            let failed_line = stdout
                .lines()
                .find(|l| l.trim_start().starts_with("Failed Checks:"))
                .unwrap_or_else(|| panic!("missing Failed Checks line for {harness}"))
                .trim()
                .to_string();
            assert!(
                failed_line.contains(prop),
                "negative harness {harness} failed wrong property: expected `{prop}`, got `{failed_line}`"
            );
            format!("{summary_line} [{failed_line}]")
        }
    }
}

fn probe_kani_on_source(source_path: &Path, harness: &str, tag: &str) -> (PathBuf, f64, String) {
    let (_, expected_failure) = KANI_HARNESS_SPECS
        .iter()
        .copied()
        .find(|&(h, _)| h == harness)
        .unwrap_or_else(|| panic!("unknown Kani harness `{harness}`"));

    let home = PathBuf::from(env::var("HOME").expect("HOME"));
    let kani_bin = home.join(".cargo/bin/kani");
    let work = fresh_scratch_dir(tag);
    let local_src = work.join("cycled_harness.rs");
    fs::copy(source_path, &local_src).expect("copy kani harness into fresh scratch dir");

    let t0 = Instant::now();
    let out = Command::new(&kani_bin)
        .args(["--harness", harness, "cycled_harness.rs"])
        .current_dir(&work)
        .output()
        .expect("invoke kani");
    let sec = t0.elapsed().as_secs_f64();
    let code = out.status.code().unwrap_or(-1);
    let stdout = String::from_utf8_lossy(&out.stdout);
    let stderr = String::from_utf8_lossy(&out.stderr);
    fs::write(work.join("kani.stdout"), stdout.as_bytes()).unwrap();
    fs::write(work.join("kani.stderr"), stderr.as_bytes()).unwrap();

    if expected_failure.is_none() {
        assert_eq!(code, 0, "Kani harness {harness} exited {code}:\n{stderr}");
    } else {
        assert_ne!(code, 0, "Kani negative control {harness} unexpectedly exited 0");
        assert_ne!(code, 124, "Kani negative control {harness} timed out");
    }

    let detail = verify_kani_stdout_quality(&stdout, harness, expected_failure);
    println!("Kani probe {harness} verified in {} ({sec:.2}s): {detail}", work.display());
    (work, sec, detail)
}

fn probe_refactor_reuse(
    root: &Path,
    lean_contract: &PremiseContract,
    exp_dir: &Path,
    model_json: &Path,
    harness: &str,
) {
    assert!(
        matches!(
            harness,
            "kani_ordinary_offset_zero_contract" | "kani_fallback_offset_max_contract"
        ),
        "refactor reuse probe expects kani_ordinary_offset_zero_contract or kani_fallback_offset_max_contract"
    );
    let recipe_path = exp_dir.join("lean/recipe.json");
    let before_sha = validate_retained_lean_receipt(root, &recipe_path, model_json)
        .unwrap_or_else(|e| panic!("rejected retained Lean receipt {}: {e}", model_json.display()));

    let orig_kani = fs::read_to_string(exp_dir.join("kani/cycled_harness.rs")).unwrap();
    let target = "        Safeguard::Intact | Safeguard::DeliberateExcludeMinusOne => !origin_fits,";
    let replacement =
        "        Safeguard::Intact | Safeguard::DeliberateExcludeMinusOne => wrap(origin, width) != origin,";
    assert_eq!(orig_kani.matches(target).count(), 1);
    let refactored = orig_kani.replace(target, replacement);

    let prep_dir = fresh_scratch_dir("refactor-src");
    let refactored_path = prep_dir.join("cycled_harness_refactored.rs");
    fs::write(&refactored_path, refactored.as_bytes()).unwrap();

    let (_, sec, detail) = probe_kani_on_source(&refactored_path, harness, "refactor-kani");

    let after_sha = sha256_bytes(&fs::read(model_json).unwrap());
    assert_eq!(before_sha, after_sha, "Lean receipt bytes remained untouched (0 Lean executions)");
    check_premise_agreement(lean_contract, &KANI_CONTRACT, &[0, i64::MAX])
        .expect("reused Lean contract and refactored Kani contract agree");
    println!(
        "Refactor reuse probe ({harness}) passed with 0 Lean executions (reused validated modelSha256={after_sha}, Kani {sec:.2}s: {detail})"
    );
}

/// Disposable instrumented native `jvmcontract` probe at `TRIAL_REFERENCE_REV`.
fn probe_native_production(root: &Path) {
    let work = fresh_scratch_dir("native-blaster");
    let t0 = Instant::now();
    let script = r#"
import os, pathlib, subprocess, sys, tarfile

root, work, ref = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
with subprocess.Popen(
    ["git", "-C", str(root), "archive", ref,
     "lib/src", "lib/Cargo.toml", "lib/Cargo.lock", "lib/models", "lib/solvers/bitwuzla/build.json"],
    stdout=subprocess.PIPE
) as ar:
    with tarfile.open(fileobj=ar.stdout, mode="r|") as tf:
        tf.extractall(work, filter="data")
    assert ar.wait() == 0

lib_dir = work / "lib"
cycles_file = lib_dir / "src/bmc/bits/cycles.rs"
orig = cycles_file.read_text()
guard = "|| !within((origin, origin), all(width)) "
anchor = "        if !within((first, last), all(width)) "
retry_line = "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }"
assert orig.count(anchor) == 1 and orig.count(guard) == 1 and orig.count(retry_line) == 1

instrumented = (
    orig.replace(
        retry_line,
        "            Q116_RETRIES.fetch_add(1, std::sync::atomic::Ordering::SeqCst);\n" + retry_line,
    )
    + '''
static Q116_RETRIES: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

#[cfg(test)]
mod q116_native_probe {
    use super::*;
    use std::sync::atomic::Ordering as AtomicOrdering;

    #[test]
    fn observe_production_cycled() {
        let mode = std::env::var("Q116_MODE").unwrap();
        let b_plain = Blaster::new();
        assert!(b_plain.has_room_for(3));
        let tx_path = std::env::temp_dir().join(format!("q116-tx-{}", std::process::id()));
        let tx = super::super::super::transcript::Transcript::create(&tx_path, &[]).unwrap();
        let b_rec = Blaster::recorded(Some(tx));
        assert!(!b_rec.has_room_for(3), "recording a transcript disables normal cycle selection");
        let _ = std::fs::remove_file(&tx_path);

        for offset in [0i64, i64::MAX] {
            Q116_RETRIES.store(0, AtomicOrdering::SeqCst);
            let mut b = Blaster::new();
            let shape = Shape {
                units: vec![Unit { size: 2, constant: 0, words: Vec::new() }],
                size: 3,
                offset,
            };
            let (word, conditions) = b.cycled(64, &shape, all(64));
            let defs_after_cycled = b.defs.len();
            let retries = Q116_RETRIES.load(AtomicOrdering::SeqCst);
            let sum = b.sums.of(&word);
            let terms: Vec<i128> = sum.terms().iter().map(|t| t.1).collect();
            let any_sat = b.solve_with(&conditions);
            println!(
                "Q116_ROW mode={mode} offset={offset} retries={retries} cycled_len={} defs={defs_after_cycled} retained={} sum_const={} coeffs={terms:?} any_sat={any_sat:?}",
                b.cycled.len(), conditions.len(), sum.constant()
            );
            for x in [i64::MIN, -1, 0, 1, 6, i64::MAX] {
                let mut ask = conditions.clone();
                ask.push(b.eq(&word, &b.constant(x, 64)));
                let sat = b.solve_with(&ask);
                if sat == Some(true) {
                    assert_eq!(b.eval(&word), x);
                }
                if mode == "intact" || offset == 0 {
                    assert_eq!(sat, Some(true), "expected SAT for mode={mode} offset={offset} x={x}");
                } else {
                    assert_eq!(sat, Some(false), "expected UNSAT for mutated offset=MAX x={x}");
                }
            }
            if mode == "intact" && offset == 0 {
                assert_eq!((retries, defs_after_cycled, conditions.len(), sum.constant(), any_sat), (0, 803, 4, 0, Some(true)));
            } else if mode == "intact" && offset == i64::MAX {
                assert_eq!((retries, defs_after_cycled, conditions.len(), sum.constant(), any_sat), (1, 803, 4, 0, Some(true)));
            } else if mode == "deleted_origin_guard" && offset == i64::MAX {
                assert_eq!((retries, defs_after_cycled, conditions.len(), sum.constant(), any_sat), (0, 1177, 3, -2, Some(false)));
            }
        }
    }
}
'''
)

target_dir = work / "cargo-target"
for mode, code in [("intact", instrumented), ("deleted_origin_guard", instrumented.replace(guard, ""))]:
    cycles_file.write_text(code)
    env = dict(os.environ, CARGO_NET_OFFLINE="true", Q116_MODE=mode)
    ran = subprocess.run(
        ["cargo", "test", "--offline", "--locked", "--target-dir", str(target_dir), "--lib",
         "bmc::bits::cycles::q116_native_probe::observe_production_cycled", "--", "--exact", "--nocapture"],
        cwd=lib_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    for line in ran.stdout.splitlines():
        if line.startswith("Q116_ROW "):
            print(line)
    if ran.returncode != 0 or "1 passed" not in ran.stdout:
        print(ran.stdout[-3000:], file=sys.stderr)
        sys.exit(ran.returncode or 1)
"#;
    let py = Command::new("python3")
        .args(["-c", script])
        .arg(root)
        .arg(&work)
        .arg(TRIAL_REFERENCE_REV)
        .output()
        .expect("spawn native probe");
    let sec = t0.elapsed().as_secs_f64();
    let stdout = String::from_utf8_lossy(&py.stdout);
    let stderr = String::from_utf8_lossy(&py.stderr);
    assert!(
        py.status.success(),
        "Native production Blaster::cycled probe failed:\nstdout:\n{stdout}\nstderr:\n{stderr}"
    );
    println!("Native production probe passed in {} ({sec:.2}s):\n{}", work.display(), stdout.trim());
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let root = env::current_dir().expect("cwd");
    let exp_dir = root.join("verification/experiments/lean-trial-hybrid");
    assert!(
        exp_dir.is_dir(),
        "run from repository root containing verification/experiments/lean-trial-hybrid"
    );

    let lean_contract = verify_structural_checks(&root, &exp_dir);

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--structural" => {
                i += 1;
            }
            "--probe-lean" => {
                probe_lean(&root, &exp_dir);
                i += 1;
            }
            "--probe-kani" => {
                let harness = args.get(i + 1).expect("--probe-kani requires <HARNESS>");
                probe_kani_on_source(&exp_dir.join("kani/cycled_harness.rs"), harness, "kani");
                i += 2;
            }
            "--probe-refactor" => {
                let model_json =
                    PathBuf::from(args.get(i + 1).expect("--probe-refactor requires <MODEL_JSON> <HARNESS>"));
                let harness = args.get(i + 2).expect("--probe-refactor requires <MODEL_JSON> <HARNESS>");
                probe_refactor_reuse(&root, &lean_contract, &exp_dir, &model_json, harness);
                i += 3;
            }
            "--probe-native" => {
                probe_native_production(&root);
                i += 1;
            }
            other => panic!(
                "unknown argument `{other}` (supported: --structural, --probe-lean, --probe-kani <HARNESS>, --probe-refactor <MODEL_JSON> <HARNESS>, --probe-native)"
            ),
        }
    }
}
