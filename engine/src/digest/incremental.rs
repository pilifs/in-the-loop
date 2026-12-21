use super::sha256::{compress, finish, INITIAL};

/// A resumable digest. Finishing a prefix leaves the next byte position
/// unchanged, including a partially filled compression block.
#[derive(Clone)]
pub(crate) struct Sha256 {
    state: [u32; 8],
    processed: u64,
    buffer: [u8; 64],
    used: usize,
}

impl Default for Sha256 {
    fn default() -> Self {
        Self { state: INITIAL, processed: 0, buffer: [0; 64], used: 0 }
    }
}

impl Sha256 {
    pub(crate) fn update(&mut self, mut bytes: &[u8]) {
        if self.used != 0 {
            let n = bytes.len().min(64 - self.used);
            self.buffer[self.used..self.used + n].copy_from_slice(&bytes[..n]);
            self.used += n;
            if self.used < 64 {
                return;
            }
            compress(&mut self.state, &self.buffer);
            self.processed = self.processed.wrapping_add(64);
            bytes = &bytes[n..];
        }
        let (blocks, tail) = bytes.as_chunks::<64>();
        for block in blocks {
            compress(&mut self.state, block);
            self.processed = self.processed.wrapping_add(64);
        }
        self.buffer[..tail.len()].copy_from_slice(tail);
        self.used = tail.len();
    }

    pub(crate) fn finish(&self) -> [u8; 32] {
        finish(self.state, self.processed, &self.buffer[..self.used])
    }
}

#[test]
fn chunked_digests_and_intermediate_prefixes_match_one_shot() {
    let data: Vec<u8> = (0..1025).map(|n| n as u8).collect();
    for width in [1, 7, 55, 56, 63, 64, 65, 128, 255] {
        let mut digest = Sha256::default();
        let mut through = 0;
        assert_eq!(digest.finish(), super::sha256(b""));
        for chunk in data.chunks(width) {
            digest.update(chunk);
            digest.update(b"");
            through += chunk.len();
            assert_eq!(digest.finish(), super::sha256(&data[..through]));
        }
    }
}
