//! Compare every original request at every cut with the live writer.
//! Use a fresh full recovery per cut as an independent control.
use itl_engine::{
    digest_hex, exchange::{Input, Plan, Request},
    journal::{timeline, Conditional, EffectId, Identity, Journal, Store},
    series::{Series, Writer}, sha256, Event,
};
use std::{io::{self, Cursor}, time::Instant};

#[derive(Default)]
struct Versions {
    writer: Writer,
    packet: Vec<u8>,
}

impl Store for &mut Versions {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
        self.packet.extend(self.writer.advance(frame).unwrap().1);
        Ok(())
    }
}

type Observation = (u32, String, u64, usize, Request);

fn collect<'a, I: Iterator<Item = (EffectId<'a>, &'a Request)>>(
    slots: impl Iterator<Item = u32>,
    requests: impl Fn(u32) -> I,
) -> Vec<Observation> {
    slots.flat_map(|run| requests(run).map(move |(id, request)| {
        (run, id.batch.to_owned(), id.offset, id.ordinal, *request)
    })).collect()
}

fn main() {
    let id = Identity { stream: "events", revision: "trial", slots: 64 };
    let rule = Plan { attempts: 16, rounds: 3, report: true };
    let mut versions = Versions::default();
    let mut live = Journal::create(&mut versions, id, rule).unwrap().track_pending().unwrap();
    let mut heads = vec![live.head().clone()];
    let mut expected = vec![Vec::new()];
    for attempt in 1..=rule.attempts {
        for step in 0..=2 * rule.rounds {
            let batch: Vec<_> = (0..id.slots).map(|run| {
                let round = step / 2 + 1;
                let subject = sha256(format!("{run}-{attempt}-{round}").as_bytes());
                let input = if step == 2 * rule.rounds {
                    Input::Report(attempt)
                } else if step % 2 == 1 {
                    Input::Finish(Some(subject))
                } else {
                    Input::Start(Request { attempt, round, subject })
                };
                Event { run, input }
            }).collect();
            let start = live.head().next;
            let (next, decisions) = live.commit(start, &batch).unwrap();
            live = next;
            assert!(decisions.iter().all(Result::is_ok));
            heads.push(live.head().clone());
            expected.push(collect(live.slots(), |run| live.requests(run)));
        }
    }
    drop(live);
    let packet = versions.packet;
    drop(versions.writer);
    let pin = sha256(&packet);
    let full = std::env::args().nth(1).as_deref() == Some("separate");
    let mut times = Vec::new();
    for trial in 0..=5 {
        let start = Instant::now();
        let series = Series::open(&packet, pin).unwrap();
        let mut observed = Vec::new();
        let checked;
        if full {
            for (i, head) in heads.iter().enumerate() {
                let bytes = series.restore(i, series.entries()[i].sha256, 64 << 20).unwrap();
                let view = Conditional::open(Cursor::new(bytes), id, rule, head).unwrap();
                observed.push(collect(view.slots(), |run| view.requests(run)));
            }
            checked = start.elapsed();
        } else {
            let audit = timeline::audit(&series, 1 << 30, id, rule, &heads).unwrap();
            checked = start.elapsed();
            assert_eq!(audit.tree().tips.len(), 1);
            for &point in &audit.tree().copies {
                let view = audit.at(point).unwrap();
                observed.push(collect(view.slots(), |run| view.requests(run)));
            }
        }
        let elapsed = start.elapsed();
        assert_eq!(observed, expected);
        if trial == 0 {
            let expanded = series.entries().iter().map(|e| e.bytes).sum::<usize>();
            let requests = observed.iter().map(Vec::len).sum::<usize>();
            println!("{} events, {} copies, {requests} pending observations, {} of {expanded} bytes, {}",
                     heads.last().unwrap().next, heads.len(), packet.len(), digest_hex(pin));
        } else {
            times.push((elapsed, checked));
        }
    }
    times.sort();
    println!("median open + check + collect {:?}", times[2].0);
    if !full {
        times.sort_by_key(|t| t.1);
        println!("median through timeline construction {:?}", times[2].1);
    }
}
