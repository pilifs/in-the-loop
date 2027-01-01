//! Restart a supervisor after each phase of one grant. A delayed swap
//! can win between the read and retry. Only its original connection wins.
use itl_engine::journal::{handoff::{Grant, Record, Source}, sha256_hex};
use std::{io, time::Instant};

fn swap(peer: &mut Grant, previous: &Grant, target: &Grant) -> bool {
    if peer != previous {
        return false;
    }
    *peer = target.clone();
    true
}

fn main() -> io::Result<()> {
    let header = sha256_hex(b"standalone journal");
    let stamps: Vec<_> = (0..=65_536u64).map(|i| sha256_hex(&i.to_le_bytes())).collect();
    let mut times = Vec::new();
    for trial in 0..6 {
        let initial = Record::register(&header, &stamps[0])?;
        let mut peer = initial.current().clone();
        let mut disk = initial.encode();
        let mut counts = [0; 3];
        let start = Instant::now();
        for (i, stamp) in stamps[1..].iter().enumerate() {
            let attempt = Record::open(&header, &disk)?.prepare(&peer, stamp)?;
            disk = attempt.encode();
            counts[match attempt.source() {
                Source::Fresh => 0, Source::Retry => 1, Source::LostReply => 2,
            }] += 1;
            let old = attempt.previous();
            let target = attempt.requested();
            match i % 4 {
                0 => continue, // interrupted before send
                1 => {
                    // The earlier call wins after the retry was prepared.
                    assert!(swap(&mut peer, old, target));
                    assert!(!swap(&mut peer, old, target));
                }
                2 => assert!(swap(&mut peer, old, target)), // lost reply
                _ => {
                    assert!(swap(&mut peer, old, target));
                    disk = attempt.confirm(&peer)?.encode();
                }
            }
        }
        times.push(start.elapsed());
        assert_eq!(peer.0, 49_152);
        assert_eq!(counts, [16_384, 16_384, 32_768]);
        assert_eq!(Record::open(&header, &disk)?.current(), &peer);
        if trial == 0 {
            println!("attempts=65536 grants={} fresh={} retry={} lost={}", peer.0, counts[0], counts[1], counts[2]);
        }
    }
    times[1..].sort_unstable();
    println!("first={:?} median={:?}", times[0], times[3]);
    Ok(())
}
