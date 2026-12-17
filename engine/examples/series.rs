//! One immutable cut per record. Check each complete file with an
//! independent full hash, then compare the requested version byte for byte.
use itl_engine::{digest_hex, series::{Series, Writer}, sha256};
use std::time::Instant;

fn main() {
    let file = std::env::args().nth(1);
    let input = match file {
        Some(path) => std::fs::read(path).unwrap(),
        None => {
            let mut data = Vec::new();
            for n in 0..128u32 {
                let mut x = n + 1;
                for _ in 0..65535 {
                    x = x.wrapping_mul(1664525).wrapping_add(1013904223);
                    data.push(b'!' + (x >> 26) as u8);
                }
                data.push(b'\n');
            }
            data
        }
    };
    assert!(input.ends_with(b"\n"));
    let records: Vec<_> = input.split_inclusive(|b| *b == b'\n').collect();
    let expanded: usize = records.iter().scan(0, |n, part| {
        *n += part.len();
        Some(*n)
    }).sum();
    let mut samples = Vec::new();
    for trial in 0..8 {
        let mut writer = Writer::default();
        let mut wire = Vec::new();
        let start = Instant::now();
        for record in &records {
            wire.extend(writer.advance(record).unwrap().1);
        }
        let pin = sha256(&wire);
        let written = start.elapsed();
        let start = Instant::now();
        let reader = Series::open(&wire, pin).unwrap();
        let indexed = start.elapsed();
        let i = records.len() / 2;
        let entry = reader.entries()[i];
        let start = Instant::now();
        let restored = reader.restore(i, entry.sha256, input.len()).unwrap();
        let read = start.elapsed();
        assert_eq!(restored, input[..entry.bytes]);
        let start = Instant::now();
        reader.audit(expanded as u64).unwrap();
        let audit = start.elapsed();
        if trial == 0 {
            assert_eq!(reader.entries().len(), records.len());
            for (record, entry) in records.iter().zip(reader.entries()) {
                assert_eq!(entry.sha256, sha256(&input[..entry.bytes]));
                assert!(input[..entry.bytes].ends_with(record));
            }
            println!("cuts={} original={} expanded={} series={} selected={} sha256={}",
                     records.len(), input.len(), expanded, wire.len(), entry.bytes, digest_hex(pin));
        } else {
            samples.push([written, indexed, read, audit]);
        }
    }
    for (i, label) in ["write + pin", "open + verify pin", "restore + verify member", "audit all"].iter().enumerate() {
        samples.sort_unstable_by_key(|r| r[i]);
        println!("{} median {:?}", label, samples[3][i]);
    }
}
