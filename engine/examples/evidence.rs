//! Index a growing, already verified journal. Check the latest selection
//! against a direct scan and the earlier cut without resending its body.
mod workload;

use itl_engine::evidence::{Disclosure, Index, Record};
use itl_engine::journal::{history, simulation::Simulation, History, Identity};
use itl_engine::{sha256, Event};
use std::io;
use std::time::Instant;
use workload::{generate, Decision, Scheduler};

const ID: Identity = Identity { stream: "evidence", revision: "lease/v1", slots: 4096 };
const CUT: usize = 98_304;
const COUNT: usize = 100_003;
const RETRY: u64 = 1;

fn records(view: &History<Scheduler>, first: u64) -> impl Iterator<Item = Record> + '_ {
    view.suffix(first).unwrap().map(|(input, receipt, batch)| {
        let labels = if input.run < 16 && receipt.decision == Decision::Retry { RETRY } else { 0 };
        let data = ("lease-decision/v1", batch, receipt.at.offset, input, receipt.decision, &receipt.effects);
        Record { labels, digest: sha256(&serde_json::to_vec(&data).unwrap()) }
    })
}

fn main() -> io::Result<()> {
    let mut log = Simulation::new(ID, Scheduler)?;
    let mut view = history(log.bytes(), ID, Scheduler, log.head())?;
    let mut index = Index::default();
    for end in [CUT, COUNT] {
        let start = log.bytes().len();
        let old = index.root().ok();
        for first in (index.count() as usize..end).step_by(512) {
            let events: Vec<_> = (first..(first + 512).min(end)).map(|i| {
                let input = generate(i as u64 + 1, ID.slots as usize, 0);
                Event { run: input.run, input }
            }).collect();
            log = log.submit(&events, None)?.0;
        }
        view.extend(&log.bytes()[start..], log.head())?;
        let now = Instant::now();
        for record in records(&view, index.count()) {
            index.push(record);
        }
        let root = index.root().unwrap();
        let elapsed = now.elapsed();
        assert_eq!(view.head().next, root.count);
        println!("cut={} projection_ms={:.3}", root.count, elapsed.as_secs_f64() * 1e3);
        let Some(prefix) = old else { continue };
        let proof = index.consistency(prefix.count).unwrap();
        root.verify_prefix(prefix, &proof).unwrap();

        let all: Vec<_> = records(&view, 0).collect();
        assert_eq!(all.iter().copied().collect::<Index>().root(), Ok(root));
        let expected: Vec<_> = all.iter().enumerate().filter_map(|(i, r)| {
            (r.labels & RETRY != 0).then_some(i as u64)
        }).collect();
        assert!(!expected.is_empty());
        let mut timings = Vec::new();
        let mut updates = Vec::new();
        let mut hidden = 0;
        let mut added = (0, 0);
        let previous: Index = all[..CUT].iter().copied().collect();
        assert_eq!(previous.root(), Ok(prefix));
        let old = previous.select(RETRY, &[]).unwrap();
        let prior: Vec<_> = old.positions.iter().map(|&p| (p, all[p as usize])).collect();
        for _ in 0..31 {
            let mut peer = Disclosure::new(prefix).unwrap();
            peer.include(&prior, &old.hidden).unwrap();
            let now = Instant::now();
            let update = index.since(prefix.count, RETRY).unwrap();
            let fresh: Vec<_> = update.positions.iter().map(|&p| (p, all[p as usize])).collect();
            peer.advance(root, RETRY, &fresh, &update.hidden).unwrap();
            updates.push(now.elapsed());
            added = (fresh.len(), update.hidden.len());
            let now = Instant::now();
            let selection = index.select(RETRY, &[]).unwrap();
            let shown: Vec<_> = selection.positions.iter().map(|&p| (p, all[p as usize])).collect();
            let omitted = root.verify(&shown, &selection.hidden).unwrap();
            timings.push(now.elapsed());
            assert_eq!(omitted & RETRY, 0);
            assert_eq!(selection.positions, expected);
            assert_eq!(peer.select(RETRY, &[]).unwrap(), selection);
            hidden = selection.hidden.len();
        }
        updates.sort_unstable();
        println!("new_matches={} update_nodes={} since_advance_us={:.3}",
                 added.0, added.1, updates[15].as_secs_f64() * 1e6);
        timings.sort_unstable();
        println!("matches={} hidden_nodes={hidden} consistency_nodes={} select_verify_us={:.3}",
                 expected.len(), proof.len(), timings[15].as_secs_f64() * 1e6);
        let check: u64 = (0..ID.slots).map(|i| view.owner().state(i).unwrap().digest(i as usize))
            .fold(0, u64::wrapping_add);
        println!("state={check:016x} journal={}", view.head().sha256);
    }
    Ok(())
}
