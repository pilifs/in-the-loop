//! The rounds of SHA-256, by the instructions that most processors have for
//! them. The engine forbids unsafe code, and a call that is only right on
//! some processors is unsafe. So this crate holds that call and nothing else.
//! What it returns is compared with the [portable rounds] in the engine's tests.
//!
//! [portable rounds]: ../../src/digest/sha256.rs

/// Take these blocks into the state. False if this processor cannot do it,
/// and then nothing has changed.
pub fn compress(state: &mut [u32; 8], blocks: &[[u8; 64]]) -> bool {
    #[cfg(target_arch = "x86_64")]
    if is_x86_feature_detected!("sha") && is_x86_feature_detected!("sse4.1") && is_x86_feature_detected!("ssse3") {
        // SAFETY: this processor has every instruction that the function is compiled for.
        unsafe { x86::compress(state, blocks) };
        return true;
    }
    let _ = (state, blocks);
    false
}

#[cfg(target_arch = "x86_64")]
mod x86 {
    use std::arch::x86_64::*;

    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];

    /// Four words, the first one in the lowest part.
    #[target_feature(enable = "sha,sse4.1,ssse3")]
    fn four(words: [u32; 4]) -> __m128i { _mm_set_epi32(words[3] as i32, words[2] as i32, words[1] as i32, words[0] as i32) }

    #[target_feature(enable = "sha,sse4.1,ssse3")]
    fn words(four: __m128i) -> [u32; 4] {
        [_mm_extract_epi32::<0>(four), _mm_extract_epi32::<1>(four), _mm_extract_epi32::<2>(four), _mm_extract_epi32::<3>(four)].map(|word| word as u32)
    }

    #[target_feature(enable = "sha,sse4.1,ssse3")]
    pub fn compress(state: &mut [u32; 8], blocks: &[[u8; 64]]) {
        let [a, b, c, d, e, f, g, h] = *state;
        // The instructions want the eight words in this order.
        let (mut abef, mut cdgh) = (four([f, e, b, a]), four([h, g, d, c]));
        for block in blocks {
            let before = (abef, cdgh);
            // The last sixteen words of the schedule. Each four take the place of the oldest.
            let (parts, _) = block.as_chunks::<4>();
            let word = |n: usize| u32::from_be_bytes(parts[n]);
            let mut w = [0, 4, 8, 12].map(|at| four([word(at), word(at + 1), word(at + 2), word(at + 3)]));
            for i in 0..16 {
                if i >= 4 {
                    let (oldest, second, third, newest) = (w[i % 4], w[(i + 1) % 4], w[(i + 2) % 4], w[(i + 3) % 4]);
                    let sum = _mm_add_epi32(_mm_sha256msg1_epu32(oldest, second), _mm_alignr_epi8::<4>(newest, third));
                    w[i % 4] = _mm_sha256msg2_epu32(sum, newest);
                }
                let sum = _mm_add_epi32(w[i % 4], four([K[4 * i], K[4 * i + 1], K[4 * i + 2], K[4 * i + 3]]));
                cdgh = _mm_sha256rnds2_epu32(cdgh, abef, sum);
                abef = _mm_sha256rnds2_epu32(abef, cdgh, _mm_shuffle_epi32::<0x0E>(sum));
            }
            (abef, cdgh) = (_mm_add_epi32(abef, before.0), _mm_add_epi32(cdgh, before.1));
        }
        let ([f, e, b, a], [h, g, d, c]) = (words(abef), words(cdgh));
        *state = [a, b, c, d, e, f, g, h];
    }
}
