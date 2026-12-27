use std::env;
use std::fs;
use std::path::{Path, PathBuf};

// ---------------------------------------------------------------------------
// Pure-Rust SHA-1 (for Git blob object IDs) and SHA-256 (for byte digests),
// keeping the trial crate 100% zero-dependency and offline-reproducible.
// ---------------------------------------------------------------------------

fn hex_encode(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for &b in bytes {
        out.push(HEX[(b >> 4) as usize] as char);
        out.push(HEX[(b & 0x0f) as usize] as char);
    }
    out
}

fn sha1_digest(data: &[u8]) -> [u8; 20] {
    let mut h0: u32 = 0x6745_2301;
    let mut h1: u32 = 0xefcd_ab89;
    let mut h2: u32 = 0x98ba_dcfe;
    let mut h3: u32 = 0x1032_5476;
    let mut h4: u32 = 0xc3d2_e1f0;

    let bit_len = (data.len() as u64) * 8;
    let mut msg = data.to_vec();
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 80];
        for (i, word) in chunk.chunks_exact(4).enumerate() {
            w[i] = u32::from_be_bytes([word[0], word[1], word[2], word[3]]);
        }
        for i in 16..80 {
            w[i] = (w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1);
        }
        let (mut a, mut b, mut c, mut d, mut e) = (h0, h1, h2, h3, h4);
        for (i, &wi) in w.iter().enumerate() {
            let (f, k) = match i {
                0..=19 => ((b & c) | ((!b) & d), 0x5a82_7999),
                20..=39 => (b ^ c ^ d, 0x6ed9_eba1),
                40..=59 => ((b & c) | (b & d) | (c & d), 0x8f1b_bcdc),
                _ => (b ^ c ^ d, 0xca62_c1d6),
            };
            let temp = a
                .rotate_left(5)
                .wrapping_add(f)
                .wrapping_add(e)
                .wrapping_add(k)
                .wrapping_add(wi);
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
    out[0..4].copy_from_slice(&h0.to_be_bytes());
    out[4..8].copy_from_slice(&h1.to_be_bytes());
    out[8..12].copy_from_slice(&h2.to_be_bytes());
    out[12..16].copy_from_slice(&h3.to_be_bytes());
    out[16..20].copy_from_slice(&h4.to_be_bytes());
    out
}

fn git_blob_sha1_hex(data: &[u8]) -> String {
    let header = format!("blob {}\0", data.len());
    let mut buf = Vec::with_capacity(header.len() + data.len());
    buf.extend_from_slice(header.as_bytes());
    buf.extend_from_slice(data);
    hex_encode(&sha1_digest(&buf))
}

fn git_tree_sha1(dir: &Path, bmc_override: Option<&Path>) -> [u8; 20] {
    let mut entries: Vec<(Vec<u8>, &'static str, [u8; 20])> = Vec::new();
    for entry in fs::read_dir(dir).unwrap_or_else(|e| panic!("read_dir {}: {e}", dir.display())) {
        let entry = entry.expect("dir entry");
        let name = entry.file_name();
        let name_str = name.to_str().expect("utf8 filename");
        if name_str.starts_with('.') {
            continue;
        }
        let path = entry.path();
        let ft = entry.file_type().expect("file_type");
        if ft.is_dir() {
            let sub_dir = if name_str == "bmc" {
                bmc_override.unwrap_or(&path)
            } else {
                &path
            };
            let oid = git_tree_sha1(sub_dir, None);
            let mut sort_key = name_str.as_bytes().to_vec();
            sort_key.push(b'/');
            entries.push((sort_key, "40000", oid));
        } else if ft.is_file() {
            println!("cargo:rerun-if-changed={}", path.display());
            let bytes = fs::read(&path).unwrap_or_else(|e| panic!("read {}: {e}", path.display()));
            let header = format!("blob {}\0", bytes.len());
            let mut buf = Vec::with_capacity(header.len() + bytes.len());
            buf.extend_from_slice(header.as_bytes());
            buf.extend_from_slice(&bytes);
            let oid = sha1_digest(&buf);
            entries.push((name_str.as_bytes().to_vec(), "100644", oid));
        }
    }
    entries.sort_by(|a, b| a.0.cmp(&b.0));
    let mut body = Vec::new();
    for (sort_key, mode, oid) in entries {
        let raw_name = if mode == "40000" {
            &sort_key[..sort_key.len() - 1]
        } else {
            &sort_key[..]
        };
        body.extend_from_slice(mode.as_bytes());
        body.push(b' ');
        body.extend_from_slice(raw_name);
        body.push(0);
        body.extend_from_slice(&oid);
    }
    let header = format!("tree {}\0", body.len());
    let mut full = Vec::with_capacity(header.len() + body.len());
    full.extend_from_slice(header.as_bytes());
    full.extend_from_slice(&body);
    sha1_digest(&full)
}

fn sha256_hex(data: &[u8]) -> String {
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
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    let bit_len = (data.len() as u64) * 8;
    let mut msg = data.to_vec();
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for (i, word) in chunk.chunks_exact(4).enumerate() {
            w[i] = u32::from_be_bytes([word[0], word[1], word[2], word[3]]);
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
            let temp1 = hh
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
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
    for (i, &word) in h.iter().enumerate() {
        out[i * 4..(i + 1) * 4].copy_from_slice(&word.to_be_bytes());
    }
    hex_encode(&out)
}

// ---------------------------------------------------------------------------
// Mechanical source extraction helpers
// ---------------------------------------------------------------------------

fn extract_span(src: &str, start_anchor: &str, end_anchor: &str) -> String {
    let lines: Vec<&str> = src.lines().collect();
    let start = lines
        .iter()
        .position(|l| l.contains(start_anchor))
        .unwrap_or_else(|| panic!("missing start anchor: {start_anchor:?}"));
    let rel_end = lines[start..]
        .iter()
        .position(|l| l.contains(end_anchor))
        .unwrap_or_else(|| panic!("missing end anchor: {end_anchor:?} after {start_anchor:?}"));
    lines[start..=start + rel_end].join("\n")
}

fn extract_before(src: &str, start_anchor: &str, before_anchor: &str) -> String {
    let lines: Vec<&str> = src.lines().collect();
    let start = lines
        .iter()
        .position(|l| l.contains(start_anchor))
        .unwrap_or_else(|| panic!("missing start anchor: {start_anchor:?}"));
    let rel_end = lines[start + 1..]
        .iter()
        .position(|l| l.contains(before_anchor))
        .unwrap_or_else(|| panic!("missing before anchor: {before_anchor:?} after {start_anchor:?}"));
    lines[start..=start + rel_end].join("\n")
}

/// Mechanical container substitution keeping every nested array <= 16 scalar leaves
/// (within CBMC 6.11.0's default 64-element field-sensitivity threshold):
/// replaces only heap `Vec` / `vec!` tokens in `cycles.rs`, leaving 100% of arithmetic,
/// Euclidean divisions, range guards, bit-width formulas, and branches untouched.
fn bind_stack_vec(code: &str) -> String {
    code.replace("Vec<(W, i64)>", "SmallVec<2, (W, i64)>")
        .replace("Vec<Unit<Bits>>", "SmallVec<2, Unit<Bits>>")
        .replace("Vec<Bits>", "SmallVec<4, Bits>")
        .replace("Vec<Lit>", "SmallVec<5, Lit>")
        .replace("Vec::new()", "SmallVec::new()")
        .replace("vec![", "svec![")
}

/// Disposable branch-observer injection (enabled ONLY when `LEAN_TRIAL_KANI_INSTRUMENT_BRANCH=1`
/// in a throwaway scratch build; the default delivered build injects zero instrumentation lines).
fn inject_disposable_branch_counters(code: &str) -> String {
    let entry_needle =
        "pub(in super::super) fn cycled(&mut self, width: usize, shape: &Shape, (least, most): Range) -> (Bits, SmallVec<5, Lit>) {";
    assert!(
        code.contains(entry_needle),
        "expected Blaster::cycled signature for disposable branch observer"
    );
    let with_entry = code.replacen(
        entry_needle,
        &format!("{entry_needle}\n        self.branch_entries += 1;"),
        1,
    );
    let fallback_needle =
        "let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, words: SmallVec::new() }).collect();";
    assert!(
        with_entry.contains(fallback_needle),
        "expected fallback branch body for disposable branch observer"
    );
    with_entry.replacen(
        fallback_needle,
        &format!("self.branch_fallbacks += 1;\n            {fallback_needle}"),
        1,
    )
}

// ---------------------------------------------------------------------------
// Unabstracted 11-file bit-blasted `Blaster` binding for `#[cfg(not(kani))]`
// equivalence cross-checking under `cargo test`.
// ---------------------------------------------------------------------------

const BITBLASTED_FILES: &[&str] = &[
    "bits.rs",
    "bits/bounds.rs",
    "bits/choices.rs",
    "bits/cycles.rs",
    "bits/notes.rs",
    "bits/products.rs",
    "bits/remainders.rs",
    "bits/signs.rs",
    "bits/trials.rs",
    "sums.rs",
    "linear.rs",
];

fn strip_cfg_test(src: &str) -> &str {
    for needle in ["\n#[cfg(test)]\nmod tests", "\n#[cfg(test)]\npub(super) mod tests"] {
        if let Some(idx) = src.find(needle) {
            return &src[..idx + 1];
        }
    }
    src
}

fn transform_bitblasted_file(rel: &str, raw: &str) -> String {
    let mut s = strip_cfg_test(raw).to_string();
    if rel == "bits.rs" {
        assert!(
            s.contains("Self::over(Box::new(super::sat::Cadical::new()), transcript)"),
            "expected Blaster::recorded constructor in bits.rs"
        );
        s = s.replace(
            "Self::over(Box::new(super::sat::Cadical::new()), transcript)",
            "Self::over(Box::new(super::ClauseRecorder::new()), transcript)",
        );
        s.push_str(
            r#"
impl Blaster {
    pub(super) fn looked_up(&mut self, _cells: &[Bits], _index: &Bits) {}

    pub fn inspect_defs_len(&self) -> usize {
        self.defs.len()
    }

    pub fn inspect_cycled_count(&self) -> usize {
        self.cycled.len()
    }

    pub fn inspect_positions_count(&self) -> usize {
        self.positions.len()
    }

    pub fn inspect_parts_of(&self, word: &Bits) -> Vec<Bits> {
        self.parts_of(word)
    }

    pub fn inspect_sum_constant(&mut self, word: &Bits) -> i128 {
        self.sums.of(word).constant()
    }

    pub fn inspect_sum_terms(&mut self, word: &Bits) -> Vec<(Bits, i128)> {
        let sum = self.sums.of(word);
        sum.terms()
            .iter()
            .map(|&(id, k)| (self.sums.word_of(id), k))
            .collect()
    }

    pub fn inspect_own_bits(word: &Bits) -> usize {
        own(word)
    }

    pub fn inspect_moved(&mut self, model: &Model, to: &[(Bits, i64)]) -> Model {
        self.moved(model, to)
    }

    pub fn inspect_model_value(&mut self, model: &mut Model, word: &Bits) -> i64 {
        self.model_value(model, word)
    }

    pub fn preevaluate_all_in_order(&mut self, model: &mut Model) {
        let total = self.defs.len();
        for v in 2..total {
            let _ = self.holds(model, v as Lit);
        }
    }
}
"#,
        );
    }
    s
}

fn main() {
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").expect("CARGO_MANIFEST_DIR"));
    println!("cargo:rerun-if-env-changed=LEAN_TRIAL_KANI_REPO_ROOT");
    let default_repo_root = env::var("LEAN_TRIAL_KANI_REPO_ROOT")
        .ok()
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            manifest_dir
                .join("../../..")
                .canonicalize()
                .unwrap_or_else(|_| manifest_dir.join("../../.."))
        });
    let default_bmc_root = default_repo_root.join("lib/src/bmc");

    println!("cargo:rerun-if-env-changed=LEAN_TRIAL_KANI_BMC_ROOT");
    println!("cargo:rerun-if-env-changed=LEAN_TRIAL_KANI_INSTRUMENT_BRANCH");
    println!("cargo:rerun-if-env-changed=LEAN_TRIAL_KANI_ALLOW_CHANGED_DIGEST");
    println!("cargo:rerun-if-env-changed=LEAN_TRIAL_KANI_DISPOSABLE_MODE");

    if let Ok(mode) = env::var("LEAN_TRIAL_KANI_DISPOSABLE_MODE") {
        match mode.as_str() {
            "" => {}
            "branch" => println!("cargo:rustc-cfg=lean_trial_disposable_branch"),
            "mutation" => println!("cargo:rustc-cfg=lean_trial_disposable_mutation"),
            "minus_one" => println!("cargo:rustc-cfg=lean_trial_disposable_minus_one"),
            other => panic!("unknown LEAN_TRIAL_KANI_DISPOSABLE_MODE: {other:?}"),
        }
    }

    let custom_bmc = env::var("LEAN_TRIAL_KANI_BMC_ROOT").ok().filter(|v| !v.is_empty());
    let using_custom_bmc_root = custom_bmc.is_some();
    let bmc_root = custom_bmc.map_or_else(|| default_bmc_root.clone(), PathBuf::from);
    let instrument_branch = env::var("LEAN_TRIAL_KANI_INSTRUMENT_BRANCH").as_deref() == Ok("1");
    let allow_changed_digest = env::var("LEAN_TRIAL_KANI_ALLOW_CHANGED_DIGEST").as_deref() == Ok("1");

    let out_dir = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"));

    // Read bound production sources and compute Git blob SHA-1 + SHA-256 digests.
    let cycles_path = bmc_root.join("bits/cycles.rs");
    let bounds_path = bmc_root.join("bits/bounds.rs");
    let sums_path = bmc_root.join("sums.rs");
    let bits_path = bmc_root.join("bits.rs");
    let caller_cycles_path = bmc_root.join("cycles.rs");

    let cargo_toml_path = default_repo_root.join("lib/Cargo.toml");
    let cargo_lock_path = default_repo_root.join("lib/Cargo.lock");
    let whole_java_path = default_repo_root.join("lib/tests/fixtures/arithmetic/Whole.java");

    for p in [
        &cycles_path,
        &bounds_path,
        &sums_path,
        &bits_path,
        &caller_cycles_path,
        &cargo_toml_path,
        &cargo_lock_path,
        &whole_java_path,
    ] {
        println!("cargo:rerun-if-changed={}", p.display());
    }

    let cycles_bytes = fs::read(&cycles_path).expect("read bits/cycles.rs");
    let bounds_bytes = fs::read(&bounds_path).expect("read bits/bounds.rs");
    let sums_bytes = fs::read(&sums_path).expect("read sums.rs");
    let bits_bytes = fs::read(&bits_path).expect("read bits.rs");
    let caller_cycles_bytes = fs::read(&caller_cycles_path).expect("read bmc/cycles.rs");
    let cargo_toml_bytes = fs::read(&cargo_toml_path).expect("read lib/Cargo.toml");
    let cargo_lock_bytes = fs::read(&cargo_lock_path).expect("read lib/Cargo.lock");
    let whole_java_bytes = fs::read(&whole_java_path).expect("read Whole.java");

    let lib_src_dir = default_repo_root.join("lib/src");
    let lib_src_tree_hex = hex_encode(&git_tree_sha1(
        &lib_src_dir,
        using_custom_bmc_root.then_some(bmc_root.as_path()),
    ));

    let binding_rs = format!(
        r#"pub const TRIAL_REFERENCE_COMMIT: &str = "3452baff566016cbe55e4701094d2ba9606e7d02";

pub const PINNED_LIB_SRC_GIT_TREE: &str = "39443d9cc4caae9cd2a4cd493dd54285eeaa167e";
pub const PINNED_BITS_CYCLES_GIT_BLOB: &str = "666951a8ed545000db32a2091f1431af496fcd27";
pub const PINNED_BMC_CYCLES_GIT_BLOB: &str = "9206b8b8e98e3e494c3d071c2936f825e2f175f8";
pub const PINNED_BITS_BOUNDS_GIT_BLOB: &str = "ac6fa15ea1306ad924f63ad282125e7229248838";
pub const PINNED_BMC_SUMS_GIT_BLOB: &str = "0e9e2e3227cc2cdf458f68cc05987ea4f30225b1";
pub const PINNED_BMC_BITS_GIT_BLOB: &str = "75ac4c9585d3ceedfafe48d4c6625674b8a2e699";
pub const PINNED_LIB_CARGO_TOML_GIT_BLOB: &str = "018c659ce0c6def549a42530518f46f3280970cd";
pub const PINNED_LIB_CARGO_LOCK_GIT_BLOB: &str = "3fb71957bd8959f849791e2bb7dcb5d0216b4976";
pub const PINNED_WHOLE_JAVA_GIT_BLOB: &str = "cf485e12d3276e480865a0b9c714ed5219634756";

pub const ACTUAL_LIB_SRC_GIT_TREE: &str = {lib_src_tree_hex:?};
pub const ACTUAL_BITS_CYCLES_GIT_BLOB: &str = {cycles_blob:?};
pub const ACTUAL_BITS_CYCLES_SHA256: &str = {cycles_sha256:?};
pub const ACTUAL_BMC_CYCLES_GIT_BLOB: &str = {caller_blob:?};
pub const ACTUAL_BMC_CYCLES_SHA256: &str = {caller_sha256:?};
pub const ACTUAL_BITS_BOUNDS_GIT_BLOB: &str = {bounds_blob:?};
pub const ACTUAL_BITS_BOUNDS_SHA256: &str = {bounds_sha256:?};
pub const ACTUAL_BMC_SUMS_GIT_BLOB: &str = {sums_blob:?};
pub const ACTUAL_BMC_SUMS_SHA256: &str = {sums_sha256:?};
pub const ACTUAL_BMC_BITS_GIT_BLOB: &str = {bits_blob:?};
pub const ACTUAL_BMC_BITS_SHA256: &str = {bits_sha256:?};
pub const ACTUAL_LIB_CARGO_TOML_GIT_BLOB: &str = {toml_blob:?};
pub const ACTUAL_LIB_CARGO_LOCK_GIT_BLOB: &str = {lock_blob:?};
pub const ACTUAL_WHOLE_JAVA_GIT_BLOB: &str = {whole_blob:?};

pub const USING_CUSTOM_BMC_ROOT: bool = {using_custom_bmc_root};
pub const BRANCH_INSTRUMENTED: bool = {instrument_branch};
pub const ALLOW_CHANGED_DIGEST: bool = {allow_changed_digest};
"#,
        lib_src_tree_hex = lib_src_tree_hex,
        cycles_blob = git_blob_sha1_hex(&cycles_bytes),
        cycles_sha256 = sha256_hex(&cycles_bytes),
        caller_blob = git_blob_sha1_hex(&caller_cycles_bytes),
        caller_sha256 = sha256_hex(&caller_cycles_bytes),
        bounds_blob = git_blob_sha1_hex(&bounds_bytes),
        bounds_sha256 = sha256_hex(&bounds_bytes),
        sums_blob = git_blob_sha1_hex(&sums_bytes),
        sums_sha256 = sha256_hex(&sums_bytes),
        bits_blob = git_blob_sha1_hex(&bits_bytes),
        bits_sha256 = sha256_hex(&bits_bytes),
        toml_blob = git_blob_sha1_hex(&cargo_toml_bytes),
        lock_blob = git_blob_sha1_hex(&cargo_lock_bytes),
        whole_blob = git_blob_sha1_hex(&whole_java_bytes),
    );
    fs::write(out_dir.join("source_binding.rs"), binding_rs).expect("write source_binding.rs");

    // Extract word-level Kani slice from production sources.
    let cycles_raw = std::str::from_utf8(&cycles_bytes).expect("utf8 bits/cycles.rs");
    let bounds_raw = std::str::from_utf8(&bounds_bytes).expect("utf8 bits/bounds.rs");
    let sums_raw = std::str::from_utf8(&sums_bytes).expect("utf8 sums.rs");

    let cycles_head = extract_before(
        cycles_raw,
        "const POSITIONS: i64 = 1 << 20;",
        "/// Where a word comes from:",
    );
    let cycles_flags = extract_span(
        cycles_raw,
        "pub(super) type Of = u64;",
        "const KNOWN: Of = 1 << 61;",
    );
    let cycles_impl = extract_before(
        cycles_raw,
        "impl Blaster {",
        "/// An int as a long:",
    );

    let mut bound_cycles_impl = bind_stack_vec(&cycles_impl);
    if instrument_branch {
        bound_cycles_impl = inject_disposable_branch_counters(&bound_cycles_impl);
    }

    let generated_cycles = format!(
        "use super::bounds::{{all, plus, times, within, Range}};\n\
         use super::{{is_const, svec, Bits, Blaster, Lit, SmallVec, FALSE, TRUE}};\n\n\
         {}\n\n\
         {}\n\n\
         {}\n}}\n",
        bind_stack_vec(&cycles_head),
        cycles_flags,
        bound_cycles_impl,
    );
    fs::write(out_dir.join("cycles_slice.rs"), generated_cycles).expect("write cycles_slice.rs");

    let bounds_range = extract_span(
        bounds_raw,
        "pub(in super::super) type Range = (i128, i128);",
        "pub(super) const ANY: Range =",
    );
    let bounds_fns = extract_before(
        bounds_raw,
        "pub(in super::super) fn gcd(",
        "impl Blaster {",
    );
    let generated_bounds = format!("{bounds_range}\n\n{bounds_fns}\n");
    fs::write(out_dir.join("bounds_slice.rs"), generated_bounds).expect("write bounds_slice.rs");

    let sums_core = extract_before(
        sums_raw,
        "pub(super) const TERMS: usize = 16;",
        "/// A constant plus multiples of words",
    );
    let sums_wrap = extract_before(
        sums_raw,
        "pub(super) fn wrap(v: i128, width: usize) -> i128 {",
        "/// An int as a long.",
    );
    let generated_sums_core = format!("{sums_core}\n\n{sums_wrap}\n");
    fs::write(out_dir.join("sums_core.rs"), generated_sums_core).expect("write sums_core.rs");

    // Generate full 11-file bit-blasted Blaster reference for non-Kani `cargo test` cross-checking.
    if env::var_os("CARGO_CFG_KANI").is_none() {
        let gen_bmc = out_dir.join("bitblasted_bmc");
        fs::create_dir_all(gen_bmc.join("bits")).expect("create bitblasted_bmc/bits");
        for &rel in BITBLASTED_FILES {
            let src_path = bmc_root.join(rel);
            println!("cargo:rerun-if-changed={}", src_path.display());
            let raw = fs::read_to_string(&src_path)
                .unwrap_or_else(|e| panic!("read {}: {e}", src_path.display()));
            let transformed = transform_bitblasted_file(rel, &raw);
            let dst_path = if rel == "bits.rs" {
                gen_bmc.join("bits/mod.rs")
            } else {
                gen_bmc.join(rel)
            };
            if let Some(parent) = Path::new(&dst_path).parent() {
                fs::create_dir_all(parent).expect("create parent");
            }
            fs::write(&dst_path, transformed).expect("write bitblasted file");
        }
        let entry = format!(
            "#[path = {:?}]\npub mod bits;\n#[path = {:?}]\nmod sums;\n#[path = {:?}]\npub mod linear;\n",
            gen_bmc.join("bits/mod.rs").display().to_string(),
            gen_bmc.join("sums.rs").display().to_string(),
            gen_bmc.join("linear.rs").display().to_string(),
        );
        fs::write(out_dir.join("bitblasted_entry.rs"), entry).expect("write bitblasted_entry.rs");
    }
}
