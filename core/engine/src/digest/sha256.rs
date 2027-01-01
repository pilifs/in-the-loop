//! Offline SHA-256 for journal commitments. Derived from the repository’s
//! lib/src/digest.rs so both source distributions can build independently.

const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

pub(super) const INITIAL: [u32; 8] = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];

/// The SHA-256 of `data`, as 64 lowercase hex digits.
pub fn sha256_hex(data: &[u8]) -> String {
    hex(sha256(data))
}

/// The raw digest, including leading zero bytes. Suitable for hashing
/// pairs of commitments without formatting or allocating a string.
pub fn sha256(data: &[u8]) -> [u8; 32] {
    finish(INITIAL, 0, data)
}

pub(crate) fn hex(bytes: [u8; 32]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut result = String::with_capacity(64);
    for byte in bytes {
        result.push(DIGITS[(byte >> 4) as usize] as char);
        result.push(DIGITS[(byte & 15) as usize] as char);
    }
    result
}

pub(super) fn finish(mut state: [u32; 8], processed: u64, remaining: &[u8]) -> [u8; 32] {
    let (blocks, tail) = remaining.as_chunks::<64>();
    compress(&mut state, blocks);
    let mut padding = [0u8; 128];
    padding[..tail.len()].copy_from_slice(tail);
    padding[tail.len()] = 0x80;
    let end = if tail.len() < 56 { 64 } else { 128 };
    let bits = processed.wrapping_add(remaining.len() as u64).wrapping_mul(8);
    padding[end - 8..end].copy_from_slice(&bits.to_be_bytes());
    compress(&mut state, padding[..end].as_chunks::<64>().0);
    let mut output = [0; 32];
    for (chunk, word) in output.as_chunks_mut::<4>().0.iter_mut().zip(state) {
        chunk.copy_from_slice(&word.to_be_bytes());
    }
    output
}

// One round changes two of the eight working words. The caller renames
// the words from round to round instead of moving all eight. The choice
// between f and g by each bit of e is written with one AND.
#[inline(always)]
#[allow(clippy::too_many_arguments)]
fn round(a: u32, b: u32, c: u32, d: &mut u32, e: u32, f: u32, g: u32, h: &mut u32, k: u32, w: u32) {
    let t1 = h.wrapping_add(e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25))
        .wrapping_add(g ^ (e & (f ^ g))).wrapping_add(k).wrapping_add(w);
    let t2 = (a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22))
        .wrapping_add((a & b) ^ (a & c) ^ (b & c));
    *d = d.wrapping_add(t1);
    *h = t1.wrapping_add(t2);
}

// Rounds `$i` to `$i + 7`, where `$word(t)` is word t of the schedule.
// After eight rounds the working words have their own names again.
macro_rules! eight_rounds {
    ($a:ident $b:ident $c:ident $d:ident $e:ident $f:ident $g:ident $h:ident, $i:expr, $word:ident) => {
        let x = $word($i);
        round($a, $b, $c, &mut $d, $e, $f, $g, &mut $h, K[$i], x);
        let x = $word($i + 1);
        round($h, $a, $b, &mut $c, $d, $e, $f, &mut $g, K[$i + 1], x);
        let x = $word($i + 2);
        round($g, $h, $a, &mut $b, $c, $d, $e, &mut $f, K[$i + 2], x);
        let x = $word($i + 3);
        round($f, $g, $h, &mut $a, $b, $c, $d, &mut $e, K[$i + 3], x);
        let x = $word($i + 4);
        round($e, $f, $g, &mut $h, $a, $b, $c, &mut $d, K[$i + 4], x);
        let x = $word($i + 5);
        round($d, $e, $f, &mut $g, $h, $a, $b, &mut $c, K[$i + 5], x);
        let x = $word($i + 6);
        round($c, $d, $e, &mut $f, $g, $h, $a, &mut $b, K[$i + 6], x);
        let x = $word($i + 7);
        round($b, $c, $d, &mut $e, $f, $g, $h, &mut $a, K[$i + 7], x);
    };
}

/// Every journal frame, payload and fingerprint passes through here. Most
/// processors have instructions for it, and the others take the portable way.
pub(super) fn compress(state: &mut [u32; 8], blocks: &[[u8; 64]]) {
    if itl_sha::compress(state, blocks) {
        return;
    }
    for block in blocks {
        portable(state, block);
    }
}

/// This is written for speed: a rolling window of sixteen schedule words,
/// and all 64 rounds written out, so that each reads its word and its
/// constant at a fixed place and no index is checked. The first sixteen
/// rounds read the block's words as they come, with no pass before them.
fn portable(state: &mut [u32; 8], block: &[u8; 64]) {
    let mut w = [0u32; 16];
    let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h] = *state;
    {
        let mut word = |t: usize| {
            w[t] = u32::from_be_bytes([block[4 * t], block[4 * t + 1], block[4 * t + 2], block[4 * t + 3]]);
            w[t]
        };
        eight_rounds!(a b c d e f g h, 0, word);
        eight_rounds!(a b c d e f g h, 8, word);
    }
    {
        // Word t of the schedule, kept in place of word t - 16.
        let mut word = |t: usize| {
            let x = w[(t + 1) & 15];
            let s0 = x.rotate_right(7) ^ x.rotate_right(18) ^ (x >> 3);
            let x = w[(t + 14) & 15];
            let s1 = x.rotate_right(17) ^ x.rotate_right(19) ^ (x >> 10);
            w[t & 15] = w[t & 15].wrapping_add(s0).wrapping_add(w[(t + 9) & 15]).wrapping_add(s1);
            w[t & 15]
        };
        eight_rounds!(a b c d e f g h, 16, word);
        eight_rounds!(a b c d e f g h, 24, word);
        eight_rounds!(a b c d e f g h, 32, word);
        eight_rounds!(a b c d e f g h, 40, word);
        eight_rounds!(a b c d e f g h, 48, word);
        eight_rounds!(a b c d e f g h, 56, word);
    }
    for (x, y) in state.iter_mut().zip([a, b, c, d, e, f, g, h]) {
        *x = x.wrapping_add(y);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // The unrolled rounds are checked against published digests, at every
    // padding boundary and over many blocks. A digest that only agreed with
    // itself would still verify, and would orphan every journal written before.
    #[test]
    fn published_digests_hold_at_every_padding_boundary() {
        let a = |n: usize| sha256_hex(&vec![b'a'; n]);
        assert_eq!(sha256_hex(b""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        assert_eq!(sha256_hex(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        assert_eq!(sha256_hex(b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"),
                   "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
        assert_eq!(a(55), "9f4390f8d30c2dd92ec9f095b65e2b9ae9b0a925a5258e241c9f1e910f734318");
        assert_eq!(a(56), "b35439a4ac6f0948b6d6f9e3c6af0f5f590ce20f1bde7090ef7970686ec6738a");
        assert_eq!(a(64), "ffe054fe7ae0cb6dc65c3af9b61d5209f439851db43d0ba5997337df154668eb");
        assert_eq!(a(1_000_000), "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
    }

    /// The processor's own instructions and the portable rounds say the same, for any state and any number of blocks.
    #[test]
    fn both_ways_agree() {
        let mut seed = [7u8; 32];
        for n in 0..200 {
            let mut data = Vec::new();
            while data.len() < 64 * (n % 9 + 1) {
                seed = sha256(&seed);
                data.extend(seed);
            }
            let mut state = [0; 8];
            for (word, bytes) in state.iter_mut().zip(seed.as_chunks::<4>().0) {
                *word = u32::from_le_bytes(*bytes);
            }
            let (mut one, mut other) = (state, state);
            let blocks = data.as_chunks::<64>().0;
            compress(&mut one, blocks);
            blocks.iter().for_each(|block| portable(&mut other, block));
            assert_eq!(one, other);
        }
    }
}
