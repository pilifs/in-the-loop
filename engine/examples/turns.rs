//! Reads verified turns and the expected answers on standard input and writes a new journal at the path given.
//! The script that produced them is retired (llm-dlc/retired.md#factory-review).
use itl_engine::journal::{history, Identity, Journal, Local};
use itl_engine::journal::simulation::{Cut, Simulation};
use itl_engine::turns::{Digest, Outcome, Review, Turn};
use itl_engine::Event;
use std::fs::File;
use std::io;

type Expected = (String, Option<u64>, Option<String>);
type Row = (u32, Option<u32>, bool, String, String, Option<String>, Expected, Expected);

fn digest(s: &str) -> Digest {
    assert!(s.len() == 64 && s.is_ascii());
    std::array::from_fn(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).unwrap())
}

fn check(at: usize, decision: Outcome, effects: &[Digest], expected: &Expected, requested: Digest) {
    let (label, cause, reply) = expected;
    let (kind, blocker, historical) = match decision {
        Outcome::Recorded(r) => ("recorded", None, Some(r)),
        Outcome::Unknown => ("unknown", None, None),
        Outcome::Dependent(n) => ("dependent", Some(n), None),
        Outcome::Fresh => ("fresh", None, None),
    };
    assert_eq!((kind, blocker, historical), (label.as_str(), *cause, reply.as_deref().map(digest)),
               "Python disagreement at offset {at}");
    if kind == "fresh" {
        assert_eq!(effects, &[requested]);
    } else {
        assert!(effects.is_empty());
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args_os().nth(1).ok_or("supply a new journal path")?;
    let (keys, rows): (u32, Vec<Row>) = serde_json::from_reader(io::stdin().lock())?;
    let mut events = Vec::new();
    for (session, launch, gap, before, _, reply, _, _) in &rows {
        assert!(*session < keys && launch.is_none_or(|id| id < keys));
        events.push(Event {
            run: 0, // One atomic review across overlapping sessions and launches.
            input: Turn {
                session: *session,
                launch: *launch,
                gap: *gap,
                before: digest(before),
                requested: digest(before),
                reply: reply.as_deref().map(digest),
            },
        });
    }

    let id = Identity { stream: "stand-in-turns", revision: "turn-review/v1", slots: 1 };
    let log = Journal::create(Local::create(&path)?, id, Review)?;
    // Lose the response to the write. Only the pre-submit head and inputs
    // survive at the caller. Recover the receipts without a second append.
    let prior = log.head().clone();
    drop(log.commit(prior.next, &events)?);
    let (log, committed) = Journal::resolve(&path, id, Review, &prior, &events)?;
    let committed = committed.ok_or("missing turn batch")?;
    for receipt in committed.receipts() {
        let i = receipt.at.offset as usize;
        check(i, receipt.decision, &receipt.effects, &rows[i].6, events[i].input.before);
    }
    let pin = log.head().clone();
    let verified = history(File::open(&path)?, id, Review, &pin)?;
    assert_eq!(verified.owner().state(0), log.owner().state(0));
    println!("Verified {} baseline decisions at {}", pin.next, pin.sha256);

    // Use an unchanged prefix only after the entire baseline checked out.
    let cut = rows.iter().position(|row| row.3 != row.4).ok_or("missing proposal")?;
    let prefix = verified.prefix(cut as u64)?;
    let mut branch = prefix.branch();
    let mut events = verified.groups().flat_map(|(events, _)| events).copied().collect::<Vec<_>>();
    let mut original = prefix.branch();
    original.replay(cut as u64, &events[cut..], |at, decision, effects| {
        let i = at.offset as usize;
        check(i, decision, effects, &rows[i].6, events[i].input.before);
    })?;
    assert_eq!(original.state(0), verified.owner().state(0));
    for (event, row) in events[cut..].iter_mut().zip(&rows[cut..]) {
        event.input.requested = digest(&row.4);
    }
    println!("First changed request at turn {}", cut + 1);
    branch.replay(cut as u64, &events[cut..], |at, decision, effects| {
        let i = at.offset as usize;
        check(i, decision, effects, &rows[i].7, events[i].input.requested);
        print!("Turn {}  {}", i + 1, rows[i].7.0);
        if let Outcome::Dependent(offset) = decision {
            print!(" on turn {}", offset + 1);
        }
        println!();
    })?;
    let mut changed = 0;
    original.compare(&branch, |_, before, after| {
        changed += usize::from(before != after);
    })?;
    assert_eq!(changed, 1);
    // Keep a cold replay control for the prefix optimization.
    let mut cold = verified.prefix(0)?;
    cold.replay(0, &events, |at, decision, effects| {
        let i = at.offset as usize;
        check(i, decision, effects, &rows[i].7, events[i].input.requested);
    })?;
    assert_eq!(cold.state(0), branch.state(0));
    assert_eq!(verified.owner().state(0), log.owner().state(0));

    // Journal the *candidate* requests in disposable memory. Every cut
    // must keep exactly the same unsupported replies and effect keys.
    let mut control = Simulation::new(id, Review)?;
    let mut groups = Vec::new();
    for event in &events {
        let (next, group) = control.submit(std::slice::from_ref(event), None)?;
        control = next;
        groups.push(group);
    }
    for target in 0..events.len() {
        for loss in [Cut::Before, Cut::LostReply] {
            let mut sim = Simulation::new(id, Review)?;
            for (i, event) in events.iter().enumerate() {
                let (next, group) = sim.submit(std::slice::from_ref(event), (i == target).then_some(loss))?;
                let receipt = &group.receipts()[0];
                check(i, receipt.decision, &receipt.effects, &rows[i].7, event.input.requested);
                assert!(group.requests().eq(groups[i].requests()));
                sim = next;
            }
            assert_eq!(sim.bytes(), control.bytes());
            assert_eq!(sim.restart()?.owner().state(0), branch.state(0));
        }
    }
    println!("{} simulated interruptions matched the edited history at {}",
             events.len() * 2, control.head().sha256);
    Ok(())
}
