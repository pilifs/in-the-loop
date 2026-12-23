//! Exercise the same public package that a downstream user builds.
use itl_engine::*;

use timeout::{Input, Invalid, StepProgress, Stop};

fn poll(run: u32, elapsed: f64) -> Event<Input> {
    Event { run, input: Input::Poll(elapsed) }
}

fn sample(run: u32, requested_at: u64, cpu: Option<f64>) -> Event<Input> {
    Event { run, input: Input::Sample { requested_at, cpu, bytes: 0 } }
}

fn runner() -> Owner<StepProgress> {
    Owner::new(StepProgress::new(1.0, 12.0, 2.0).unwrap(), 2)
}

#[test]
fn ledger_rejects_charges_against_the_wrong_reservation() {
    use resources::ledger::{Account, Decision, Input::*, Invalid, Ledger};
    let gate = Ledger { limit: u64::MAX };
    let mut state = Account::default();
    assert_eq!(gate.apply(&mut state, 3, Reserve(u64::MAX)), Ok(Decision::Admit));
    let bytes = serde_json::to_vec(&state).unwrap();
    let mut restored: Account = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(gate.apply(&mut restored, 4, Reserve(0)), Err(Invalid::Pending));
    assert_eq!(gate.apply(&mut restored, 5, Settle { request: 1, charge: 0 }), Err(Invalid::WrongRequest));
    assert_eq!(restored, state);
    assert_eq!(gate.apply(&mut restored, 6, Settle { request: 3, charge: 2 }), Ok(Decision::Settled));
    assert_eq!(gate.apply(&mut restored, 7, Reserve(3)), Ok(Decision::Admit));
    assert_eq!(gate.apply(&mut restored, 8, Settle { request: 7, charge: 4 }), Err(Invalid::Overdrawn));
    assert_eq!(restored.pending, Some((7, 3)));
    assert_eq!(gate.apply(&mut restored, 9, Settle { request: 7, charge: 0 }), Ok(Decision::Settled));
    assert_eq!(restored.spent, 2);
    assert_eq!(gate.apply(&mut restored, 10, Reserve(u64::MAX)), Ok(Decision::Refuse));
    assert_eq!(gate.apply(&mut restored, 11, Reserve(0)), Err(Invalid::Closed));
}

#[test]
fn lost_reservation_and_settlement_replies_never_duplicate_a_charge() {
    use journal::simulation::{Cut, Simulation};
    use resources::ledger::{Input::*, Ledger};
    let id = Identity { stream: "balances", revision: "ledger/v1", slots: 2 };
    let owner = Simulation::new(id, Ledger { limit: 10 }).unwrap();
    let at = |run, input| Event { run, input };
    let issues = [at(1, Reserve(10)), at(0, Reserve(4))];
    let (owner, original) = owner.submit(&issues, Some(Cut::LostReply)).unwrap();
    let invalid = [at(1, Settle { request: 1, charge: 4 }), at(0, Settle { request: 1, charge: 5 })];
    let (owner, _) = owner.submit(&invalid, None).unwrap();
    let recovered = owner.restart_pending().unwrap();
    assert!(recovered.slots().eq([0, 1]));
    for (run, amount, offset) in [(0, 4, 1), (1, 10, 0)] {
        let (key, payload) = recovered.requests(run).next().unwrap();
        assert_eq!((key.batch, key.offset, key.ordinal, payload.amount),
                   (original.head().sha256.as_str(), offset, 0, amount));
    }
    let settle = [at(0, Settle { request: 1, charge: 3 })];
    let (owner, _) = recovered.into_writer().submit(&settle, Some(Cut::LostReply)).unwrap();
    let (owner, _) = owner.submit(&settle, None).unwrap();
    let recovered = owner.restart_pending().unwrap();
    assert!(recovered.slots().eq([1]));
    assert_eq!(recovered.owner().state(0).unwrap().spent, 3);
    assert_eq!(recovered.owner().state(1).unwrap().spent, 0);
}

#[test]
fn ledger_ranges_skip_unreachable_minima_and_keep_equality_and_terminal_refusals() {
    use resources::ledger::{Change::*, Entry, Index, Invalid, Prefix};
    let entries = [Entry(0, Some(0)), Entry(8, Some(1)), Entry(2, Some(1)), Entry(6, Some(1)),
                   Entry(7, Some(3)), Entry(8, None)];
    let index = Index::new(10, &entries).unwrap();
    let ranges = index.ranges(u64::MAX);
    assert_eq!(ranges.iter().map(|r| (r.start, r.end, r.prefix.kept)).collect::<Vec<_>>(),
               [(0, 7, 1), (8, 9, 4), (10, 13, 6), (14, u64::MAX, 5)]);
    for limit in 0..=20 {
        let mut kept = 0;
        let mut retained = 0;
        let mut change = None;
        for Entry(reserve, charge) in entries {
            let fits = reserve <= limit - retained;
            if fits != charge.is_some() {
                change = Some(if fits { Fresh } else { Stopped });
                break;
            }
            retained += charge.unwrap_or(0);
            kept += 1;
        }
        let expected = Prefix { kept, retained, change };
        assert_eq!(index.compare(limit, None), Ok(expected));
        assert_eq!(index.ranges(limit).last().unwrap().prefix, expected);
        assert_eq!(ranges.iter().find(|r| r.end >= limit).unwrap().prefix, expected);
    }
    assert_eq!(index.compare(0, Some(1)), Ok(Prefix { kept: 1, retained: 0, change: Some(Unmeasured) }));
    assert_eq!(index.compare(0, Some(2)), Err(Invalid::Unavailable));
    assert_eq!(index.compare(20, Some(5)), Err(Invalid::Unavailable));
    assert_eq!(Index::new(0, &[]).unwrap().ranges(0)[0].prefix.kept, 0);
    let overflow = Index::new(1, &[Entry(1, Some(1)), Entry(u64::MAX, None)]).unwrap();
    assert_eq!(overflow.compare(u64::MAX, None).unwrap().kept, 2);
    for (bad, at) in [(vec![Entry(1, None)], 0), (vec![Entry(2, Some(0))], 0),
                      (vec![Entry(0, Some(1))], 0), (vec![Entry(2, None), Entry(1, Some(0))], 1)] {
        assert_eq!(Index::new(1, &bad).err(), Some(Invalid::Baseline(at)));
    }
}

#[test]
fn reject_gaps_repeats_and_unknown_slots_before_mutating_a_batch() {
    let mut owner = runner();
    let batch = [poll(0, 2.0), poll(2, 2.0)];
    assert_eq!(
        owner.replay(0, &batch, |_, _, _| panic!()),
        Err(ReplayError::UnknownRun(At { offset: 1, run: 2 }))
    );
    assert_eq!(owner.state(0), Some(&timeout::State::default()));
    owner.replay(0, &batch[..1], |_, _, _| {}).unwrap();
    for found in [0, 2] {
        assert_eq!(
            owner.replay(found, &batch[..1], |_, _, _| panic!()),
            Err(ReplayError::Discontinuity { expected: 1, found })
        );
    }
    assert_eq!(owner.next_offset(), 1);
}

#[test]
fn a_fork_owns_its_pending_requests_and_replay_is_independent_of_batching() {
    let prefix = [poll(0, 2.0), poll(1, 2.0)];
    let suffix = [sample(0, 0, Some(0.0)), sample(1, 1, None), poll(0, 4.0), sample(0, 4, Some(0.02))];
    let mut owner = runner();
    let mut trace = Vec::new();
    owner.replay(0, &prefix, |at, d, e| trace.push((at, d, e.to_vec()))).unwrap();
    let mut branch = owner.fork();
    for event in suffix {
        owner.replay(owner.next_offset(), &[event], |at, d, e| trace.push((at, d, e.to_vec()))).unwrap();
    }
    let mut full = runner();
    let mut expected = Vec::new();
    full.replay(0, &[&prefix[..], &suffix].concat(), |at, d, e| expected.push((at, d, e.to_vec()))).unwrap();
    assert_eq!(trace, expected);
    for run in 0..2 {
        assert_eq!(owner.state(run), full.state(run));
    }
    assert_eq!(owner.state(0).unwrap().stopped, Some(Stop::Stalled));
    assert_eq!(branch.state(0).unwrap().finish(), Err(Invalid::MissingSample));
    let mut edit = suffix;
    edit[3] = sample(0, 4, Some(0.021));
    branch.replay(2, &edit, |_, d, _| assert_eq!(d, Ok(None))).unwrap();
    assert_eq!(branch.state(0).unwrap().stopped, None);
    assert_eq!(branch.state(1), owner.state(1));
    assert_eq!(owner.state(0).unwrap().stopped, Some(Stop::Stalled));
}

#[test]
fn polls_never_fabricate_readings_or_consume_another_requests_sample() {
    let mut owner = runner();
    let events = [
        poll(0, 1.0), poll(0, 2.0), poll(0, 3.0), sample(0, 0, None),
        sample(0, 1, Some(f64::NAN)), sample(0, 1, None), poll(0, 1.0), poll(0, 13.0), poll(0, 14.0),
    ];
    let mut decisions = Vec::new();
    let mut requests = Vec::new();
    owner.replay(0, &events, |at, d, effects| {
        decisions.push(d);
        if !effects.is_empty() {
            requests.push((at.offset, effects.to_vec()));
        }
    }).unwrap();
    assert_eq!(requests, [(1, vec![timeout::SampleRequest { requested_at: 1, elapsed: 2.0 }])]);
    assert_eq!(decisions, [
        Ok(None), Ok(None), Err(Invalid::MissingSample), Err(Invalid::UnexpectedSample),
        Err(Invalid::BadCpu), Ok(None), Err(Invalid::BadTime), Ok(Some(Stop::Ceiling)), Err(Invalid::AfterStop),
    ]);
}

use journal::{history, recover, Identity, Journal, Local, Store};
use std::io;
use turns::{Outcome, Review, Turn};

fn turn(session: u32, launch: u32, requested: u8) -> Event<Turn> {
    Event {
        run: 0,
        input: Turn {
            session,
            launch: Some(launch),
            gap: false,
            before: [1; 32],
            requested: [requested; 32],
            reply: Some([7; 32]),
        },
    }
}

#[test]
fn an_unmatched_request_blocks_only_its_transitive_dependents() {
    let mut gap = turn(4, 5, 3);
    gap.input.gap = true;
    let events = [
        turn(0, 1, 2), turn(2, 1, 1), turn(2, 3, 1), gap, turn(4, 3, 1), turn(6, 7, 1),
    ];
    let mut review = Owner::new(Review, 1);
    let mut decisions = Vec::new();
    let mut requests = Vec::new();
    review.replay(0, &events, |_, d, e| {
        decisions.push(d);
        requests.extend_from_slice(e);
    }).unwrap();
    assert_eq!(requests, [[2; 32]]);
    assert_eq!(decisions, [
        Outcome::Fresh, Outcome::Dependent(0), Outcome::Dependent(0),
        Outcome::Unknown, Outcome::Dependent(0), Outcome::Recorded([7; 32]),
    ]);
}

const ID: Identity = Identity { stream: "fixture", revision: "review/v1", slots: 1 };

#[test]
fn resume_checks_the_head_and_restores_the_same_requests_and_fork_point() {
    let dir = std::path::Path::new(env!("CARGO_TARGET_TMPDIR"));
    std::fs::create_dir_all(dir).unwrap();
    let path = dir.join(format!("turns-{}.itl", std::process::id()));
    let writer = Journal::create(Local::create(&path).unwrap(), ID, Review).unwrap();
    let (writer, first) = writer.commit(0, &[turn(0, 1, 1), turn(0, 1, 2)]).unwrap();
    assert_eq!(writer.head().next, 2);
    assert!(Journal::resume(&path, ID, Review, first.head()).is_err());
    drop(writer);
    let writer = Journal::resume(&path, ID, Review, first.head()).unwrap();
    let (writer, second) = writer.commit(2, &[turn(0, 1, 1)]).unwrap();
    assert_eq!(second.receipts()[0].decision, Outcome::Dependent(1));
    drop(writer);
    let bytes = std::fs::read(&path).unwrap();
    std::fs::remove_file(path).unwrap();

    let saved = history(bytes.as_slice(), ID, Review, second.head()).unwrap();
    assert_eq!(saved.groups().count(), 2);
    assert!(saved.groups().next().unwrap().1.requests().eq(first.requests()));
    let (key, req) = first.requests().next().unwrap();
    assert_eq!((key.batch, key.offset, key.ordinal, *req), (first.head().sha256.as_str(), 1, 0, [2; 32]));
    assert!(saved.prefix(4).is_err());
    let mut branch = saved.prefix(1).unwrap();
    branch.replay(1, &[turn(0, 1, 1)], |_, d, e| {
        assert_eq!(d, Outcome::Recorded([7; 32]));
        assert!(e.is_empty());
    }).unwrap();
    assert!(branch.state(0).unwrap().is_empty());
    assert_eq!(saved.owner().state(0).unwrap()[&0], 1);
    assert!(history(bytes.as_slice(), ID, Review, first.head()).is_err());
    let wrong_rules = Identity { revision: "review/v2", ..ID };
    assert!(recover(bytes.as_slice(), wrong_rules, Review, None).is_err());
}

#[test]
fn prepared_resume_retains_state_but_rechecks_each_frame_under_lock() {
    use journal::LocalResume;
    use std::fs;
    let dir = std::path::Path::new(env!("CARGO_TARGET_TMPDIR"));
    fs::create_dir_all(dir).unwrap();
    let path = dir.join(format!("resume-{}.itl", std::process::id()));
    let writer = Journal::create(Local::create(&path).unwrap(), ID, Review).unwrap();
    let header = writer.committed_bytes() as usize;
    let (writer, first) = writer.commit(0, &[turn(0, 1, 2)]).unwrap();
    let end = writer.committed_bytes() as usize;
    let (writer, last) = writer.commit(1, &[turn(2, 3, 1)]).unwrap();
    let prepare = || LocalResume::prepare(&path, ID, Review, last.head()).unwrap();
    assert!(prepare().1.resume(&path).is_err()); // still locked
    drop(writer);
    assert!(LocalResume::prepare(&path, ID, Review, first.head()).is_err());
    let original = fs::read(&path).unwrap();
    // Substitute a checksummed, same-size first group. The final frame
    // and its digest still match, but the verified prefix no longer does.
    let (_, resume) = prepare();
    let mut changed = original.clone();
    changed[header + 5] ^= 1;
    let hash = journal::sha256_hex(&changed[header + 4..end - 64]);
    changed[end - 64..end].copy_from_slice(hash.as_bytes());
    fs::write(&path, &changed).unwrap();
    assert!(resume.resume(&path).is_err());
    assert_eq!(fs::read(&path).unwrap(), changed);
    fs::write(&path, &original).unwrap();
    let (prior, resume) = prepare();
    assert!(prior.groups().next().unwrap().1.requests().eq(first.requests()));
    let (_, stale) = prepare();
    let writer = resume.resume(&path).unwrap();
    assert_eq!(writer.committed_bytes(), original.len() as u64);
    let (writer, next) = writer.commit(2, &[turn(0, 3, 1)]).unwrap();
    assert_eq!(next.receipts()[0].decision, Outcome::Dependent(0));
    drop(writer);
    assert!(stale.resume(&path).is_err());
    assert_eq!(prior.head(), last.head());
    let full = Journal::resume(&path, ID, Review, next.head()).unwrap();
    assert_eq!(full.committed_bytes(), fs::metadata(&path).unwrap().len());
    fs::remove_file(path).unwrap();
}

struct Memory<'a> {
    bytes: &'a mut Vec<u8>,
    fail: bool,
}

impl Store for Memory<'_> {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
        if self.fail && !self.bytes.is_empty() {
            self.bytes.extend_from_slice(&frame[..frame.len() / 2]);
            return Err(io::Error::other("injected short write"));
        }
        self.bytes.extend_from_slice(frame);
        Ok(())
    }
}

#[test]
fn retained_requests_keep_nonclone_values_and_escaped_line_breaks_at_every_boundary() {
    #[derive(serde::Serialize, Debug, PartialEq)]
    struct Request(String);

    #[derive(serde::Serialize)]
    struct Emit;

    impl Rule for Emit {
        type State = String;
        type Input = String;
        type Decision = usize;
        type Effect = Request;

        fn transition(&self, state: &mut String, _: At, input: &String, out: &mut Vec<Request>) -> usize {
            assert!(out.is_empty());
            state.push_str(input);
            out.extend(input.split_inclusive('\n').map(|part| Request(part.to_owned())));
            out.len()
        }
    }

    let path = recovery_path("nonclone");
    let writer = Journal::create(Local::create(&path).unwrap(), ID, Emit).unwrap();
    let before = writer.head().clone();
    let events = ["first\nsecond", "", "last\n"].map(|input| Event { run: 0, input: input.to_owned() });
    let (writer, committed) = writer.commit(0, &events).unwrap();
    let mut snapshot = Vec::new();
    let pin = writer.snapshot(&mut snapshot).unwrap();
    drop(writer);
    let expected = [(0, 0, "first\n"), (0, 1, "second"), (2, 0, "last\n")];
    let requests = committed.requests().map(|(id, request)| (id.offset, id.ordinal, request.0.as_str()));
    assert!(requests.eq(expected));
    let (writer, recovered) = Journal::resolve(&path, ID, Emit, &before, &events).unwrap();
    assert!(recovered.unwrap().requests().eq(committed.requests()));
    drop(writer);
    let bytes = std::fs::read(&path).unwrap();
    std::fs::remove_file(path).unwrap();
    let full = history(&bytes[..], ID, Emit, committed.head()).unwrap();
    assert!(full.groups().next().unwrap().1.requests().eq(committed.requests()));
    let (restored, _) = journal::recover_from_snapshot(
        io::Cursor::new(bytes), ID, Emit, io::Cursor::new(snapshot), &pin, committed.head(),
    ).unwrap();
    assert_eq!(restored.state(0), full.owner().state(0));
    assert_eq!(restored.state(0).unwrap(), "first\nsecondlast\n");
}

#[test]
fn failed_commit_returns_no_receipt_and_a_torn_tail_never_replays() {
    let mut bytes = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut bytes, fail: true }, ID, Review).unwrap();
    let initial = writer.head().clone();
    assert!(writer.commit(0, &[turn(0, 1, 2)]).is_err());
    assert!(recover(bytes.as_slice(), ID, Review, Some(&initial)).is_err());
}

fn recovery_path(name: &str) -> std::path::PathBuf {
    let dir = std::path::Path::new(env!("CARGO_TARGET_TMPDIR"));
    std::fs::create_dir_all(dir).unwrap();
    dir.join(format!("{name}-{}.itl", std::process::id()))
}

#[test]
fn rotation_keeps_one_writer_and_all_earlier_request_identities_across_generations() {
    use journal::{segments, simulation::Simulation, Head};
    use std::{fs, io::Read};

    let path = recovery_path("rotating");
    let id = Identity { slots: 2, ..ID };
    let rule = StepProgress::new(1.0, 100.0, 2.0).unwrap();
    let first = [poll(1, 3.), poll(0, 4.)];
    let next = [sample(0, 1, Some(3.)), sample(1, 8, None)];
    let control = Simulation::new(id, rule).unwrap();
    let (control, issued) = control.submit(&first, None).unwrap();
    let original = segments::create(&path, id, rule).unwrap();
    let pin = original.generation().clone();
    let (writer, _) = original.commit(0, &first).unwrap();
    let reopen = |p: &segments::Pin| segments::resume(&path, id, rule, p, issued.head());
    let stage = writer.stage().unwrap();
    let orphan = stage.generation().clone();
    assert_eq!(segments::active(&path).unwrap(), pin);
    assert!(reopen(&pin).is_err());
    drop(stage);
    assert!(reopen(&orphan).is_err());
    let stage = reopen(&pin).unwrap().stage().unwrap();
    let active = stage.generation().clone();
    assert_ne!(active, orphan);
    let writer = stage.activate().unwrap();
    assert!(reopen(&active).is_err());
    assert_eq!(writer.head(), issued.head());
    drop(writer);
    assert_eq!(segments::active(&path).unwrap(), active);
    assert!(reopen(&pin).is_err());
    assert!(reopen(&orphan).is_err());
    // The magic prefix prevents taking a single-file writer lock instead.
    let archive = path.join("0000000000000000/events");
    assert!(Journal::resume(&archive, id, rule, issued.head()).is_err());
    assert!(segments::resume(&path, Identity { revision: "other", ..id }, rule, &active, issued.head()).is_err());

    let resolve = |events: &[Event<Input>]| segments::resolve(&path, id, rule, &active, issued.head(), events);
    let (writer, absent) = resolve(&next).unwrap();
    assert!(absent.is_none());
    assert!(writer.requests(1).eq(issued.requests().take(1)));
    let (writer, results) = writer.commit(2, &next).unwrap();
    drop(writer);
    assert!(resolve(&[next[0]]).is_err());
    let (writer, found) = resolve(&next).unwrap();
    assert_eq!(found.unwrap(), results);
    assert!(writer.slots().eq([1]));
    let (control, group) = control.submit(&next, None).unwrap();
    assert_eq!(writer.head(), group.head());
    assert_eq!(writer.committed_bytes(), control.bytes().len() as u64);

    let writer = writer.stage().unwrap().activate().unwrap();
    let last = writer.generation().clone();
    drop(writer);
    let writer = segments::resume(&path, id, rule, &last, control.head()).unwrap();
    assert!(writer.requests(1).eq(issued.requests().take(1)));
    let end = [sample(1, 0, None), poll(0, 7.)];
    let (writer, _) = writer.commit(4, &end).unwrap();
    let (control, new_group) = control.submit(&end, None).unwrap();
    assert!(writer.requests(0).eq(new_group.requests()));
    assert_eq!(writer.head(), control.head());
    let mut bytes = Vec::new();
    segments::reader(&path, &last).unwrap().read_to_end(&mut bytes).unwrap();
    assert_eq!(bytes, control.bytes());
    // A copy as of an earlier boundary in the same generation, beside the writer.
    let (copied, end) = (recovery_path("exported"), writer.committed_bytes());
    let before = Head { next: 4, sha256: segments::part(&path, &last).unwrap().start().unwrap().0.to_owned() };
    let start = segments::part(&path, &last).unwrap().start().unwrap().1;
    segments::export(&path, &last, start, &copied).unwrap();
    assert_eq!(segments::resume(&copied, id, rule, &last, &before).unwrap().committed_bytes(), start);
    let mut copy = Vec::new();
    segments::reader(&copied, &last).unwrap().read_to_end(&mut copy).unwrap();
    assert_eq!(copy, bytes[..start as usize]);
    assert!(segments::export(&path, &last, end, &copied).is_err());
    fs::remove_dir_all(&copied).unwrap();
    assert!(segments::export(&path, &last, end + 1, &copied).is_err());
    fs::remove_dir_all(copied).unwrap();
    let mut checkpoint = Vec::new();
    let snapshot = writer.snapshot(&mut checkpoint).unwrap();
    journal::Replica::open(id, rule, io::Cursor::new(checkpoint), &snapshot,
                           io::empty(), control.head()).unwrap();
    drop(writer);
    fs::remove_dir_all(path).unwrap();
}

#[test]
fn following_a_segment_keeps_finished_groups_and_cuts_an_unfinished_one() {
    use journal::segments;
    use std::{fs::{self, File}, os::unix::fs::FileExt};

    let path = recovery_path("following");
    let rule = StepProgress::new(1.0, 100.0, 2.0).unwrap();
    let batches = [[poll(0, 3.)], [sample(0, 0, None)], [poll(0, 7.)]];
    let mut writer = segments::create(&path, ID, rule).unwrap();
    let mut number = 0;
    // Once in the first segment, which starts with a header, and once after a rotation.
    for (round, first) in [(0, 0), (1, 2)] {
        let seen = (writer.head().clone(), writer.committed_bytes());
        let pin = writer.generation().clone();
        let mut ends = vec![seen.clone()];
        for i in 0..2 {
            writer = writer.commit(first + i, &batches[(first + i) as usize % 3]).unwrap().0;
            ends.push((writer.head().clone(), writer.committed_bytes()));
        }
        drop(writer);
        let events = path.join(format!("{number:016x}/events"));
        let whole = fs::read(&events).unwrap();
        let follow = |(head, end): &(journal::Head, u64)| segments::follow(&path, ID, rule, &pin, head, *end);
        let size = |n: usize| whole.len() - (ends[2].1 - ends[n].1) as usize;
        // Cut at the boundaries, beside them, and inside the length and digest.
        let cuts = [size(0), size(0) + 1, size(0) + 9, size(1) - 1, size(1), size(1) + 3, size(1) + 80, size(2) - 64, size(2) - 1, size(2)];
        // A file system can also keep the length of that one write, with zeros for blocks it lost.
        let zeros = |from: usize, to: usize, end: usize| [&whole[..from], &vec![0; to - from], &whole[to..end]].concat();
        let end = |cut: usize| (0..=2).map(size).find(|&end| cut <= end).unwrap();
        let mut left: Vec<_> = cuts.into_iter().flat_map(|cut| [(cut, whole[..cut].to_vec()), (cut, zeros(cut, end(cut), end(cut)))]).collect();
        for n in [0, 1] {
            left.extend([(0, 40), (2, 80), (9, 90)].map(|(from, to)| (size(n), zeros(size(n) + from, size(n) + to, size(n + 1)))));
            left.push((size(n), zeros(size(n), size(n) + 40, size(n + 1) - 7)));
        }
        for (cut, bytes) in left {
            fs::write(&events, &bytes).unwrap();
            let finished = (0..=2).rev().find(|&n| size(n) <= cut).unwrap();
            let (writer, later) = follow(&seen).unwrap();
            assert_eq!((writer.head(), writer.committed_bytes()), (&ends[finished].0, ends[finished].1), "round {round}, cut {cut} of {}", bytes.len());
            assert!(later.iter().map(|g| (&g.head, g.end)).eq(ends[1..=finished].iter().map(|(h, n)| (h, *n))));
            assert_eq!(fs::read(&events).unwrap(), &whole[..size(finished)]);
        }
        // Damage and wrong boundaries are refused, and the file stays as it was.
        let torn = &whole[..size(2) - 1];
        fs::write(&events, torn).unwrap();
        let wrong = Identity { stream: "other", ..ID };
        assert!(segments::follow(&path, wrong, rule, &pin, &seen.0, seen.1).is_err());
        assert_eq!(fs::read(&events).unwrap(), torn);
        // No flipped bit makes a finished group look unfinished, least of all one in its length. A flipped space is zero.
        let file = File::options().write(true).open(&events).unwrap();
        file.write_all_at(&whole, 0).unwrap();
        let part = segments::part(&path, &pin).unwrap();
        // Reject invalid save ranges before an allocation or a rewrite.
        assert!(part.save(ends[1].1, seen.1).is_err());
        assert!(part.save(seen.1, ends[2].1 + 1).is_err());
        assert!(part.save(seen.1, u64::MAX).is_err());
        assert_eq!(fs::read(&events).unwrap(), whole);
        for at in size(0)..whole.len() {
            let zero = Some(0).filter(|_| whole[at] != 0 && at + 1 < whole.len());
            for byte in (0..8).map(|bit| whole[at] ^ (1 << bit)).chain(zero) {
                file.write_all_at(&[byte], at as u64).unwrap();
                let (mut found, mut from) = (part.group::<Input>(seen.1), seen.1);
                while let Ok(Some(group)) = &found { from = group.end; found = part.group::<Input>(from); }
                assert!(found.is_err(), "round {round}, {byte} for byte {at}, stopped at {from}");
            }
            file.write_all_at(&whole[at..=at], at as u64).unwrap();
        }
        // A group without its length, and zeros in more than one write. Each starts only once the one before it is saved.
        let damaged = [(size(1), size(1) + 4), (size(1) - 9, size(1)), (size(0), size(1)), (size(0) + 9, whole.len()), (size(1) - 9, size(1) + 9)];
        for bytes in &damaged.map(|(from, to)| zeros(from, to, whole.len())) {
            fs::write(&events, bytes).unwrap();
            assert!(follow(&seen).is_err());
            assert_eq!(&fs::read(&events).unwrap(), bytes);
        }
        // No single unfinished write can occupy more than a frame.
        fs::write(&events, &whole[..size(0)]).unwrap();
        let too_big = size(0) as u64 + 4 + (16 << 20) + 64 + 1;
        fs::OpenOptions::new().write(true).open(&events).unwrap().set_len(too_big).unwrap();
        assert!(follow(&seen).is_err(), "discarded a tail too large for one write");
        assert_eq!(fs::metadata(&events).unwrap().len(), too_big);
        let elsewhere = (seen.0.clone(), seen.1 + 1);
        let ahead = (ends[1].0.clone(), ends[2].1);
        // From here the last bytes look like a write that never completed.
        let inside = (ends[2].0.clone(), ends[2].1 - 2);
        for (bytes, from) in [(&whole, &elsewhere), (&whole, &ahead), (&whole, &inside)] {
            fs::write(&events, bytes).unwrap();
            assert!(follow(from).is_err());
            assert_eq!(&fs::read(&events).unwrap(), bytes);
        }
        fs::write(&events, &whole[..size(1)]).unwrap();
        assert!(follow(&ends[2]).is_err());
        fs::write(&events, &whole).unwrap();

        // One group by position, without the lock or the ones before it.
        writer = follow(&ends[2]).unwrap().0;
        let part = segments::part(&path, &pin).unwrap();
        let group = part.group::<Input>(ends[1].1).unwrap().unwrap();
        assert_eq!((&group.parent, group.events.as_slice()), (&ends[1].0.sha256, &batches[(first + 1) as usize % 3][..]));
        assert!(part.group::<Input>(ends[2].1).unwrap().is_none());
        assert_eq!(part.previous().is_some(), round == 1);
        writer = writer.stage().unwrap().activate().unwrap();
        number += 1;
    }
    drop(writer);
    fs::remove_dir_all(path).unwrap();
}

#[test]
fn an_active_segment_checks_its_snapshot_and_tail_while_an_audit_checks_the_archive() {
    use journal::segments;
    use std::fs;

    let path = recovery_path("sealed");
    let rule = StepProgress::new(1.0, 100.0, 2.0).unwrap();
    let writer = segments::create(&path, ID, rule).unwrap();
    let (writer, _) = writer.commit(0, &[poll(0, 3.)]).unwrap();
    let writer = writer.stage().unwrap().activate().unwrap();
    let previous = writer.head().clone();
    let attempted = [sample(0, 0, None)];
    let (writer, _) = writer.commit(1, &attempted).unwrap();
    let pin = writer.generation().clone();
    let head = writer.head().clone();
    drop(writer);
    let reopen = || segments::resume(&path, ID, rule, &pin, &head);
    let audit = || history(segments::reader(&path, &pin)?, ID, rule, &head);
    let edit = |file: &std::path::Path| {
        let bytes = fs::read(file).unwrap();
        let mut other = bytes.clone();
        *other.last_mut().unwrap() ^= 1;
        fs::write(file, other).unwrap();
        bytes
    };
    assert!(audit().is_ok());
    let old = path.join("0000000000000000/events");
    let sealed = edit(&old);
    assert!(reopen().is_ok());
    assert!(audit().is_err());
    fs::write(old, sealed).unwrap();

    let dir = path.join("0000000000000001");
    let snapshot = dir.join("snapshot");
    let original = edit(&snapshot);
    assert!(reopen().is_err());
    assert!(audit().is_ok());
    fs::write(snapshot, original).unwrap();
    let events = dir.join("events");
    let writer = reopen().unwrap();
    let original = edit(&events);
    assert!(writer.stage().is_err());
    assert_eq!(segments::active(&path).unwrap(), pin);
    assert!(reopen().is_err());
    assert!(audit().is_err());
    fs::write(&events, &original[..original.len() - 1]).unwrap();
    assert!(segments::resolve(&path, ID, rule, &pin, &previous, &attempted).is_err());
    assert_eq!(fs::read(&events).unwrap(), &original[..original.len() - 1]);
    let mut broken = original.clone();
    broken[0] ^= 1;
    fs::write(&events, broken).unwrap();
    assert!(reopen().is_err());
    fs::write(&events, original).unwrap();
    let selector = path.join("CURRENT");
    let original = edit(&selector);
    assert!(reopen().is_err());
    fs::write(selector, original).unwrap();
    assert!(reopen().is_ok());
    fs::remove_dir_all(path).unwrap();
}

#[test]
fn resolve_a_lost_append_response_keeps_the_lock_and_original_effect_ids() {
    struct LostReply(Local, usize);
    impl Store for LostReply {
        fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
            self.0.persist(frame)?;
            self.1 += 1;
            if self.1 == 3 {
                return Err(io::Error::other("lost reply after persistence"));
            }
            Ok(())
        }
    }

    let path = recovery_path("lost");
    let writer = Journal::create(LostReply(Local::create(&path).unwrap(), 0), ID, Review).unwrap();
    let (writer, prefix) = writer.commit(0, &[turn(0, 1, 1)]).unwrap();
    let attempted = [turn(0, 1, 2), turn(2, 3, 3)];
    assert!(Journal::resolve(&path, ID, Review, prefix.head(), &attempted).is_err());
    assert!(writer.commit(1, &attempted).is_err());
    let bytes = std::fs::read(&path).unwrap();
    assert!(Journal::resume(&path, ID, Review, prefix.head()).is_err());
    let (writer, recovered) = Journal::resolve(&path, ID, Review, prefix.head(), &attempted).unwrap();
    let batch = recovered.unwrap();
    assert_eq!(batch.head(), writer.head());
    assert_eq!(batch.head().next, 3);
    assert_eq!(batch.requests().count(), 2);
    assert!(Journal::resume(&path, ID, Review, batch.head()).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), bytes);
    let verified = history(bytes.as_slice(), ID, Review, batch.head()).unwrap();
    assert!(batch.requests().eq(verified.groups().last().unwrap().1.requests()));

    // A snapshot after resolution must point to the recovered end.
    let mut snapshot = Vec::new();
    let cut = writer.snapshot(&mut snapshot).unwrap();
    let (writer, next) = writer.commit(3, &[turn(1, 3, 1)]).unwrap();
    assert_eq!(next.receipts()[0].decision, Outcome::Dependent(1));
    drop(writer);
    assert!(Journal::resolve(&path, ID, Review, prefix.head(), &attempted).is_err());
    let (restored, _) = journal::recover_from_snapshot(
        std::fs::File::open(&path).unwrap(), ID, Review, io::Cursor::new(snapshot), &cut, next.head(),
    ).unwrap();
    assert_eq!(restored.next_offset(), 4);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn resolve_accepts_an_unchanged_file_but_refuses_torn_or_competing_batches() {
    let path = recovery_path("pending");
    let writer = Journal::create(Local::create(&path).unwrap(), ID, Review).unwrap();
    let initial = writer.head().clone();
    let prefix = std::fs::metadata(&path).unwrap().len() as usize;
    drop(writer);
    let attempted = [turn(0, 1, 1), turn(2, 3, 2)];
    let resolve = |inputs: &[Event<Turn>]| Journal::resolve(&path, ID, Review, &initial, inputs);
    assert!(resolve(&[]).is_err());
    assert!(resolve(&[Event { run: 1, ..attempted[0] }]).is_err());
    let (writer, absent) = resolve(&attempted).unwrap();
    assert!(absent.is_none());
    assert_eq!(writer.head(), &initial);
    assert!(resolve(&attempted).is_err());
    let (writer, committed) = writer.commit(0, &attempted).unwrap();
    drop(writer);
    let bytes = std::fs::read(&path).unwrap();
    assert!(resolve(&attempted[..1]).is_err());
    assert!(resolve(&[attempted[1], attempted[0]]).is_err());
    let mut wrong = initial.clone();
    wrong.sha256 = committed.head().sha256.clone();
    assert!(Journal::resolve(&path, ID, Review, &wrong, &attempted).is_err());
    // Same header and events, different effects under this implementation.
    assert!(Journal::resolve(&path, ID, Drift, &initial, &attempted).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), bytes);
    let mut corrupt = bytes.clone();
    *corrupt.last_mut().unwrap() ^= 1;
    let extra = [&bytes[..], &bytes[prefix..]].concat();
    for bad in [&bytes[..prefix + 1], &bytes[..prefix + 4], &bytes[..bytes.len() - 1],
                &corrupt, &extra[..bytes.len() + 1], &extra] {
        std::fs::write(&path, bad).unwrap();
        assert!(resolve(&attempted).is_err());
        assert_eq!(std::fs::read(&path).unwrap(), bad);
    }
    std::fs::remove_file(path).unwrap();
}

#[test]
fn resolve_binds_the_exact_submitted_encoding_even_for_equal_numbers() {
    let path = recovery_path("zero");
    let rule = StepProgress::new(1., 12., 2.).unwrap();
    let writer = Journal::create(Local::create(&path).unwrap(), ID, rule).unwrap();
    let initial = writer.head().clone();
    assert_eq!(poll(0, 0.), poll(0, -0.));
    let (writer, committed) = writer.commit(0, &[poll(0, -0.)]).unwrap();
    drop(writer);
    assert!(Journal::resolve(&path, ID, rule, &initial, &[poll(0, 0.)]).is_err());
    let (writer, resolved) = Journal::resolve(&path, ID, rule, &initial, &[poll(0, -0.)]).unwrap();
    assert_eq!(resolved.unwrap().head(), committed.head());
    drop(writer);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn journal_inputs_decode_once_on_recovery_and_must_round_trip_on_commit() {
    use std::cell::Cell;
    thread_local! { static READS: Cell<u32> = const { Cell::new(0) }; }

    fn decode<'de, D: serde::Deserializer<'de>>(d: D) -> Result<u32, D::Error> {
        READS.set(READS.get() + 1);
        serde::Deserialize::deserialize(d)
    }

    #[derive(PartialEq, serde::Serialize, serde::Deserialize)]
    struct Value {
        #[serde(deserialize_with = "decode")]
        number: u32,
        #[serde(skip)]
        lost: bool,
    }

    #[derive(serde::Serialize)]
    struct Echo;

    impl Rule for Echo {
        type Input = Value;
        type State = ();
        type Decision = u32;
        type Effect = ();

        fn transition(&self, _: &mut (), _: At, item: &Value, _: &mut Vec<()>) -> u32 {
            item.number
        }
    }

    // The same rule with a reader of its own inputs, which adds SKEW to each number it reads.
    #[derive(serde::Serialize)]
    struct Reads<const SKEW: u32>;

    impl<const SKEW: u32> Rule for Reads<SKEW> {
        type Input = Value;
        type State = ();
        type Decision = u32;
        type Effect = ();

        fn transition(&self, _: &mut (), _: At, item: &Value, _: &mut Vec<()>) -> u32 {
            item.number
        }

        fn read_input(json: &[u8]) -> Option<(Value, usize)> {
            let digits = json.strip_prefix(b"{\"number\":")?;
            let end = digits.iter().position(|b| *b == b'}')?;
            let number: u32 = std::str::from_utf8(&digits[..end]).ok()?.parse().ok()?;
            // A reported length beyond the frame must also fall back.
            if SKEW == u32::MAX { return Some((Value { number, lost: false }, usize::MAX)); }
            Some((Value { number: number.checked_add(SKEW)?, lost: false }, json.len() - digits.len() + end + 1))
        }
    }

    let event = |number, lost| Event { run: 0, input: Value { number, lost } };
    let mut bytes = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, Echo).unwrap();
    let (writer, _) = writer.commit(0, &[event(1, false), event(2, false)]).unwrap();
    let cut = writer.committed_bytes() as usize;
    let (writer, tip) = writer.commit(2, &[event(3, false)]).unwrap();
    let err = writer.commit(3, &[event(4, true)]).err().unwrap();
    assert_eq!(err.to_string(), "input does not round trip");
    READS.set(0);
    recover(bytes.as_slice(), ID, Echo, Some(tip.head())).unwrap();
    assert_eq!(READS.get(), 3);

    // A rule that reads its own inputs spares the general decoder every one of them. A reader
    // that gets them wrong changes nothing: its inputs do not encode to the bytes on record,
    // so the general decoder reads those, once each.
    READS.set(0);
    let (_, head) = recover(bytes.as_slice(), ID, Reads::<0>, Some(tip.head())).unwrap();
    assert_eq!((READS.get(), &head), (0, tip.head()));
    let (_, head) = recover(bytes.as_slice(), ID, Reads::<1>, Some(tip.head())).unwrap();
    assert_eq!((READS.get(), &head), (3, tip.head()));

    READS.set(0);
    let (_, head) = recover(bytes.as_slice(), ID, Reads::<{ u32::MAX }>, Some(tip.head())).unwrap();
    assert_eq!((READS.get(), &head), (3, tip.head()));

    // The last frame again with its input spelled `+3`, under a length and a checksum of its
    // own. The reader takes that for a number and the encoder never writes it, so the refusal
    // is the general decoder's, word for word.
    assert_eq!("+3".parse(), Ok(3u32));
    let body = String::from_utf8(bytes[cut + 4..bytes.len() - 64].to_vec()).unwrap().replace(":3}", ":+3}");
    let mut spelled = bytes[..cut].to_vec();
    spelled.extend_from_slice(&(body.len() as u32).to_le_bytes());
    spelled.extend_from_slice(body.as_bytes());
    spelled.extend_from_slice(itl_engine::journal::sha256_hex(body.as_bytes()).as_bytes());
    let general = recover(spelled.as_slice(), ID, Echo, None).err().unwrap().to_string();
    assert!(general.starts_with("expected value"), "{general}");
    assert_eq!(recover(spelled.as_slice(), ID, Reads::<0>, None).err().unwrap().to_string(), general);
}

#[test]
fn a_codec_that_changes_signed_zero_cannot_issue_a_receipt_or_snapshot_pin() {
    fn normalize<'de, D: serde::Deserializer<'de>>(d: D) -> Result<f64, D::Error> {
        let value: f64 = serde::Deserialize::deserialize(d)?;
        Ok(if value == 0. { 0. } else { value })
    }

    #[derive(Default, PartialEq, serde::Serialize, serde::Deserialize)]
    struct Value(#[serde(deserialize_with = "normalize")] f64);

    #[derive(serde::Serialize)]
    struct Negate;
    impl Rule for Negate {
        type State = Value;
        type Input = Value;
        type Decision = ();
        type Effect = ();

        fn transition(&self, state: &mut Value, _: At, input: &Value, _: &mut Vec<()>) {
            state.0 = -input.0;
        }
    }

    let event = |input| Event { run: 0, input: Value(input) };
    let mut bytes = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, Negate).unwrap();
    let (writer, _) = writer.commit(0, &[event(0.)]).unwrap();
    assert!(writer.snapshot(Vec::new()).is_err());
    let (writer, tip) = writer.commit(1, &[event(1.)]).unwrap();
    writer.snapshot(Vec::new()).unwrap();
    assert!(writer.commit(2, &[event(2.), event(-0.)]).is_err());
    let (owner, _) = recover(bytes.as_slice(), ID, Negate, Some(tip.head())).unwrap();
    assert_eq!(owner.state(0).unwrap().0, -1.);
}

#[test]
fn a_pin_rejects_rollback_and_replay_rejects_edits_and_spliced_groups() {
    let mut bytes = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, Review).unwrap();
    let (writer, first) = writer.commit(0, &[turn(0, 1, 1)]).unwrap();
    let (writer, second) = writer.commit(1, &[turn(0, 1, 2)]).unwrap();
    drop(writer);
    let size = |data: &[u8]| 4 + u32::from_le_bytes(data[..4].try_into().unwrap()) as usize + 64;
    let header = size(&bytes);
    let cut = header + size(&bytes[header..]);
    assert!(recover(&bytes[..cut], ID, Review, Some(first.head())).is_ok());
    assert!(recover(&bytes[..cut], ID, Review, Some(second.head())).is_err());
    for end in [cut + 1, cut + 4, bytes.len() - 1] {
        assert!(recover(&bytes[..end], ID, Review, None).is_err());
    }
    let spliced = [&bytes[..header], &bytes[cut..]].concat();
    assert!(recover(spliced.as_slice(), ID, Review, None).is_err());
    bytes[cut + 10] ^= 1;
    assert!(recover(bytes.as_slice(), ID, Review, None).is_err());
}

// Simulate code drift even when the reader supplies the same version and
// serialized configuration. A checksum of the original bytes still passes.
#[derive(serde::Serialize)]
struct Drift;

impl Rule for Drift {
    type State = <Review as Rule>::State;
    type Input = Turn;
    type Decision = Outcome;
    type Effect = turns::Digest;

    fn transition(&self, state: &mut Self::State, at: At, turn: &Turn, effects: &mut Vec<Self::Effect>) -> Outcome {
        let decision = Review.transition(state, at, turn, effects);
        if at.offset == 1 {
            effects.clear();
        }
        decision
    }
}

#[test]
fn replay_detects_changed_effects_even_when_the_state_and_decisions_match() {
    let mut bytes = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, Review).unwrap();
    let (_, batch) = writer.commit(0, &[turn(0, 1, 1), turn(0, 1, 2)]).unwrap();
    let error = history(bytes.as_slice(), ID, Drift, batch.head()).err().unwrap();
    assert_eq!(error.to_string(), "outcome differs at offset 1");
}

#[path = "../examples/workload/mod.rs"]
mod workload;

#[test]
fn partitioning_the_skewed_workload_preserves_order_intents_and_golden_state() {
    use workload::{generate, Decision, Run, Scheduler};
    let mut serial = vec![Run::default(); 256];
    let mut streams: [Vec<_>; 7] = std::array::from_fn(|_| Vec::new());
    let mut expected: [Vec<_>; 7] = std::array::from_fn(|_| Vec::new());
    for seq in 1..=10_000 {
        let input = generate(seq, serial.len(), 50);
        let id = input.run as usize;
        let decision = serial[id].step(&input);
        let effect = (decision != Decision::Idle).then_some(serial[id].intent);
        expected[id % 7].push((decision, effect));
        streams[id % 7].push(Event { run: (id / 7) as u32, input });
    }
    let mut digest = 0u64;
    for (i, events) in streams.iter().enumerate() {
        let mut owner = Owner::new(Scheduler, serial.len().div_ceil(7));
        for batch in events.chunks(31) {
            owner.replay(owner.next_offset(), batch, |at, decision, effects| {
                let (want, intent) = expected[i][at.offset as usize];
                assert!(decision == want);
                assert_eq!(effects, intent.as_slice());
            }).unwrap();
        }
        for id in (i..serial.len()).step_by(7) {
            let result = owner.state((id / 7) as u32).unwrap();
            assert_eq!(result, &serial[id]);
            digest = digest.wrapping_add(result.digest(id));
        }
    }
    assert_eq!(digest, 0xefae_0e38_f5b5_cad6);
}

mod snapshot {
    use itl_engine::journal::{recover, recover_from_snapshot, Identity, Journal, SnapshotPin, Store};
    use itl_engine::{At, Event, Rule};
    use std::cell::Cell;
    use std::io::{self, Cursor};

    const ID: Identity = Identity { stream: "totals", revision: "sum/v1", slots: 3 };

    struct Capture<'a>(&'a mut Vec<u8>);

    impl Store for Capture<'_> {
        fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
            self.0.extend_from_slice(frame);
            Ok(())
        }
    }

    #[derive(Clone, Copy, serde::Serialize)]
    struct Sum<'a> {
        scale: u64,
        #[serde(skip)]
        calls: &'a Cell<usize>,
        #[serde(skip)]
        drift: bool,
    }

    impl Rule for Sum<'_> {
        type Input = u64;
        type State = u64;
        type Decision = u64;
        type Effect = u64;

        fn transition(&self, total: &mut u64, at: At, value: &u64, effects: &mut Vec<u64>) -> u64 {
            self.calls.set(self.calls.get() + 1);
            *total += self.scale * value;
            if !self.drift {
                effects.push(at.offset);
            }
            *total
        }
    }

    #[test]
    fn v1_frame_bytes_and_rechecks_survive_buffer_reuse() {
        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let mut log = Vec::new();
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let (_, tip) = writer.commit(0, &[
            Event { run: 2, input: 3 }, Event { run: 0, input: 5 }, Event { run: 2, input: 7 },
        ]).unwrap();

        // Independent v1 bytes and SHA-256 values. Every variant has the
        // correct length and checksum, including the noncanonical one.
        fn frame(bytes: &mut Vec<u8>, body: &str, checksum: &str) {
            bytes.extend_from_slice(&(body.len() as u32).to_le_bytes());
            bytes.extend_from_slice(body.as_bytes());
            bytes.extend_from_slice(checksum.as_bytes());
        }
        let fixture = |separator: &str, state: u32, checksum: &str| {
            let mut bytes = Vec::new();
            let parent = "f7883c51f5cc8b5665941b91b456f24b3d423f2c9c7fdc5b3189aeb9ddf8bd0b";
            frame(&mut bytes,
                  r#"["itl-journal/v1",{"stream":"totals","revision":"sum/v1","slots":3},{"scale":2}]"#,
                  parent);
            let events = r#"[{"run":2,"input":3},{"run":0,"input":5},{"run":2,"input":7}]"#;
            let body = format!("[\"{parent}\",0,{separator}{events}]\n[6,[0]]\n[10,[1]]\n[20,[2]]\n[0,10]\n[2,{state}]");
            frame(&mut bytes, &body, checksum);
            bytes
        };
        let canonical = fixture("", 20, "6d3e03aff34acb5b8548d0e264e62fb1075eb56ccbaea290c23a1b7e77a50ad9");
        assert_eq!(log, canonical);
        recover(&log[..], ID, rule, Some(tip.head())).unwrap();
        let spaced = fixture(" ", 20, "0f48fa8039fc2fcde03b4d9fab8e8089bfb2ca877253ea586749d41b68f1c1fc");
        calls.set(0);
        let error = recover(&spaced[..], ID, rule, None).err().unwrap();
        assert_eq!(error.to_string(), "input encoding differs at offset 0");
        assert_eq!(calls.get(), 0);
        let wrong = fixture("", 10, "fcf1af3565e3f14575608060e246c4b35ff0b449c653ae1e5ce1b0fb466acc63");
        let error = recover(&wrong[..], ID, rule, None).err().unwrap();
        assert_eq!(error.to_string(), "state differs after batch at offset 0");
    }

    #[test]
    fn snapshot_recovery_skips_the_prefix_and_rechecks_every_tail_outcome() {
        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let (mut log, mut saved) = (Vec::new(), Vec::new());
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let (writer, prefix) = writer.commit(0, &[Event { run: 0, input: 3 }, Event { run: 1, input: 5 }]).unwrap();
        let pin = writer.snapshot(&mut saved).unwrap();
        let (writer, tip) = writer.commit(2, &[Event { run: 0, input: 7 }]).unwrap();
        let mut final_state = Vec::new();
        let final_pin = writer.snapshot(&mut final_state).unwrap();
        drop(writer);

        let (full, _) = recover(&log[..], ID, rule, Some(tip.head())).unwrap();
        for (bytes, snapshot_pin, count) in [(&saved, &pin, 1), (&final_state, &final_pin, 0)] {
            calls.set(0);
            let (mut branch, head) = recover_from_snapshot(
                Cursor::new(&log), ID, rule, Cursor::new(bytes), snapshot_pin, tip.head(),
            ).unwrap();
            assert_eq!(calls.get(), count);
            assert_eq!(&head, tip.head());
            for run in 0..ID.slots {
                assert_eq!(branch.state(run), full.state(run));
            }
            branch.replay(head.next, &[Event { run: 2, input: 1 }], |at, d, e| {
                assert_eq!((at.offset, d, e), (3, 2, &[3][..]));
            }).unwrap();
        }
        let drift = Sum { drift: true, ..rule };
        let error = recover_from_snapshot(
            Cursor::new(&log), ID, drift, Cursor::new(&saved), &pin, tip.head(),
        ).err().unwrap();
        assert_eq!(error.to_string(), "outcome differs at offset 2");
        assert!(recover_from_snapshot(
            Cursor::new(&log), ID, rule, Cursor::new(&saved), &pin, prefix.head(),
        ).is_err());
    }

    #[test]
    fn writable_restart_authenticates_every_frame_but_runs_only_the_tail() {
        let path = super::recovery_path("restore");
        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let mut writer = Journal::create(super::Local::create(&path).unwrap(), ID, rule).unwrap();
        let mut cuts = Vec::new();
        let mut heads = vec![writer.head().clone()];
        let event = |n| Event { run: (n % 3) as u32, input: n + 1 };
        for n in 0..=4 {
            let mut bytes = Vec::new();
            let pin = writer.snapshot(&mut bytes).unwrap();
            cuts.push((bytes, pin, writer.committed_bytes() as usize));
            if n < 4 {
                writer = writer.commit(n, &[event(n)]).unwrap().0;
                heads.push(writer.head().clone());
            }
        }
        let reopen = |n: usize, rule, head: usize| Journal::resume_from_snapshot(
            &path, ID, rule, Cursor::new(&cuts[n].0), &cuts[n].1, &heads[head],
        );
        assert!(reopen(4, rule, 4).is_err()); // writer still owns the file
        drop(writer);
        for n in 0..=4 {
            calls.set(0);
            let writer = reopen(n, rule, 4).unwrap();
            assert_eq!(calls.get(), 4 - n);
            assert_eq!(writer.committed_bytes() as usize, cuts[4].2);
            assert_eq!(writer.owner().state(0), Some(&10));
            assert!(Journal::resume(&path, ID, rule, &heads[4]).is_err());
        }
        assert!(reopen(2, rule, 3).is_err()); // intact successor beyond pin
        assert!(reopen(4, rule, 3).is_err());
        assert!(reopen(3, Sum { drift: true, ..rule }, 4).is_err());
        let original = std::fs::read(&path).unwrap();
        // The last frame and its digest remain intact. Re-sealing the
        // damaged earlier frame still breaks its successor's parent link.
        let mut damaged = original.clone();
        let first = cuts[0].2 + 4;
        let end = cuts[1].2 - 64;
        damaged[end - 2] ^= 1;
        std::fs::write(&path, &damaged).unwrap();
        assert!(reopen(3, rule, 4).is_err());
        let hash = super::journal::sha256_hex(&damaged[first..end]);
        damaged[end..end + 64].copy_from_slice(hash.as_bytes());
        std::fs::write(&path, &damaged).unwrap();
        let err = reopen(3, rule, 4).err().unwrap();
        assert_eq!(err.to_string(), "broken parent link before snapshot");
        assert_eq!(std::fs::read(&path).unwrap(), damaged);
        std::fs::write(&path, &original).unwrap();
        let resolve = |n: usize, attempt| Journal::resolve_from_snapshot(
            &path, ID, rule, Cursor::new(&cuts[2].0), &cuts[2].1, &heads[n], &[event(attempt)],
        );
        assert!(resolve(3, 4).is_err());
        assert!(resolve(2, 2).is_err());
        let (writer, recovered) = resolve(3, 3).unwrap();
        let group = recovered.unwrap();
        let (key, effect) = group.requests().next().unwrap();
        assert_eq!((key.batch, key.offset, *effect), (heads[4].sha256.as_str(), 3, 3));
        drop(writer);
        let (writer, missing) = resolve(4, 4).unwrap();
        assert!(missing.is_none());
        let (writer, committed) = writer.commit(4, &[event(4)]).unwrap();
        let mut bytes = Vec::new();
        let pin = writer.snapshot(&mut bytes).unwrap();
        drop(writer);
        let full = Journal::resume(&path, ID, rule, committed.head()).unwrap();
        assert_eq!(full.owner().state(1), Some(&14));
        let mut other = Vec::new();
        assert_eq!(full.snapshot(&mut other).unwrap(), pin);
        assert_eq!(bytes, other);
        drop(full);
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn every_snapshot_fork_preserves_the_entire_tail_and_original_batch_identities() {
        use itl_engine::journal::{history, history_from_snapshot};

        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let mut log = Vec::new();
        let mut snapshots = Vec::new();
        let mut writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        for n in [2, 1, 4, 3, 0] {
            let first = writer.head().next;
            let mut bytes = Vec::new();
            let pin = writer.snapshot(&mut bytes).unwrap();
            snapshots.push((first, pin, bytes));
            if n > 0 {
                let events = (first..first + n)
                    .map(|i| Event { run: (i % 3) as u32, input: i + 1 }).collect::<Vec<_>>();
                writer = writer.commit(first, &events).unwrap().0;
            }
        }
        let head = writer.head().clone();
        drop(writer);
        let full = history(&log[..], ID, rule, &head).unwrap();
        assert_eq!(full.first_offset(), 0);
        for (first, pin, bytes) in snapshots {
            calls.set(0);
            let tail = history_from_snapshot(
                Cursor::new(&log), ID, rule, Cursor::new(&bytes), &pin, &head,
            ).unwrap();
            assert_eq!(calls.get() as u64, head.next - first);
            assert_eq!(tail.first_offset(), first);
            assert!(tail.groups().flat_map(|(_, group)| group.requests()).eq(
                full.groups().flat_map(|(_, group)| group.requests()).filter(|(id, _)| id.offset >= first)
            ));
            for offset in 0..=head.next + 1 {
                if offset < first || offset > head.next {
                    assert!(tail.prefix(offset).is_err());
                    assert!(tail.suffix(offset).is_err());
                    continue;
                }
                let cold = full.prefix(offset).unwrap();
                calls.set(0);
                let warm = tail.prefix(offset).unwrap();
                assert_eq!(calls.get() as u64, offset - first);
                assert_eq!(warm.next_offset(), offset);
                for id in 0..ID.slots {
                    assert_eq!(warm.state(id), cold.state(id));
                    assert_eq!(tail.owner().state(id), full.owner().state(id));
                }
                let mut suffix = tail.suffix(offset).unwrap();
                for (event, receipt, batch) in full.suffix(0).unwrap().skip(offset as usize) {
                    let (input, row, head) = suffix.next().unwrap();
                    assert_eq!((input, row.at, row.decision, &row.effects, head),
                               (event, receipt.at, receipt.decision, &receipt.effects, batch));
                }
                assert!(suffix.next().is_none());
            }
            let rejects = |journal: &[u8], rule, expected| {
                assert!(history_from_snapshot(
                    Cursor::new(journal), ID, rule, Cursor::new(&bytes), &pin, expected,
                ).is_err());
            };
            let mut extra = log.clone();
            extra.push(0);
            rejects(&extra, rule, &head);
            rejects(&log[..log.len() - 1], rule, &head);
            let mut other = head.clone();
            other.sha256.replace_range(0..1, "!");
            rejects(&log, rule, &other);
            if first != head.next {
                rejects(&log, Sum { drift: true, ..rule }, &head);
            }
        }
    }

    #[test]
    fn pinned_updates_are_atomic_across_short_reads_wrong_ancestry_and_extra_bytes() {
        use itl_engine::journal::{history, simulation::Simulation, Head};

        let calls = Cell::new(0);
        let rule = Sum { scale: 1, calls: &calls, drift: false };
        let writer = Simulation::new(ID, rule).unwrap();
        let mut view = history(writer.bytes(), ID, rule, writer.head()).unwrap();
        let empty = writer.head().clone();
        assert_eq!(view.head(), &empty);
        let header = writer.bytes().len();
        let first = [Event { run: 1, input: 7 }];
        let (writer, prefix) = writer.submit(&first, None).unwrap();
        let start = writer.bytes().len();
        view.extend(&writer.bytes()[header..], prefix.head()).unwrap();
        let (writer, middle) = writer.submit(&[Event { run: 1, input: 4 }], None).unwrap();
        let last = writer.bytes().len();
        let (writer, tip) = writer.submit(&[Event { run: 2, input: 2 }, first[0]], None).unwrap();
        let suffix = &writer.bytes()[start..];
        let fork = Simulation::new(ID, rule).unwrap().submit(&[Event { run: 1, input: 0 }], None).unwrap().0;
        let boundary = fork.bytes().len();
        let (fork, other) = fork.submit(&first, None).unwrap();

        let mut rejects = |input: &[u8], head: &Head| {
            assert!(view.extend(input, head).is_err());
            assert_eq!(view.head(), prefix.head());
            assert_eq!(view.owner().next_offset(), 1);
            assert_eq!(view.owner().state(1), Some(&7));
            assert_eq!(view.owner().state(2), Some(&0));
            assert_eq!(view.groups().len(), 1);
        };
        for n in 0..suffix.len() {
            rejects(&suffix[..n], tip.head());
        }
        rejects(&[], &empty);
        rejects(&fork.bytes()[boundary..], other.head());
        rejects(&writer.bytes()[last..], tip.head());
        rejects(suffix, middle.head());
        rejects(suffix, &Head { next: tip.head().next, sha256: empty.sha256.clone() });
        rejects(&[suffix, &[0]].concat(), tip.head());
        calls.set(0);
        view.extend(&[][..], prefix.head()).unwrap();
        view.extend(suffix, tip.head()).unwrap();
        assert_eq!(calls.get(), 3);
        assert_eq!(view.head(), tip.head());
        assert_eq!(view.owner().state(1), Some(&18));
        assert_eq!(view.owner().state(2), Some(&2));
        assert!(view.groups().flat_map(|(_, group)| group.requests()).eq(
            prefix.requests().chain(middle.requests()).chain(tip.requests())
        ));
        assert_eq!(view.index().edit(1, &9, |_, _, _| {}).unwrap().state, 23);

        let mut prior = view.into_revision(&prefix.head().sha256).unwrap();
        assert_eq!(prior.head(), prefix.head());
        assert_eq!(prior.groups().len(), 1);
        assert!(prior.groups().next().unwrap().1.requests().eq(prefix.requests()));
        assert_eq!(prior.owner().next_offset(), 1);
        assert_eq!(prior.owner().state(1), Some(&7));
        assert_eq!(prior.owner().state(2), Some(&0));
        prior.extend(suffix, tip.head()).unwrap();
        assert_eq!(prior.owner().state(1), Some(&18));
        assert_eq!(prior.owner().state(2), Some(&2));
        assert!(prior.into_revision(&other.head().sha256).is_err());
    }

    #[test]
    fn a_snapshot_only_view_checks_each_later_outcome_before_retaining_the_suffix() {
        use itl_engine::journal::history_from_snapshot;
        let calls = Cell::new(0);
        let rule = Sum { scale: 1, calls: &calls, drift: false };
        let (mut saved, mut log) = (Vec::new(), Vec::new());
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let (writer, prefix) = writer.commit(0, &[Event { run: 1, input: 3 }]).unwrap();
        let pin = writer.snapshot(&mut saved).unwrap();
        let boundary = writer.committed_bytes() as usize;
        let (_, tip) = writer.commit(1, &[Event { run: 1, input: 7 }]).unwrap();
        let (start, suffix) = log.split_at(boundary);
        for drift in [true, false] {
            let mut view = history_from_snapshot(
                Cursor::new(start), ID, Sum { drift, ..rule }, Cursor::new(&saved), &pin, prefix.head(),
            ).unwrap();
            assert_eq!(view.groups().len(), 0);
            assert_eq!(view.head(), prefix.head());
            let result = view.extend(suffix, tip.head());
            if drift {
                assert!(result.unwrap_err().to_string().contains("outcome differs"));
                assert_eq!(view.owner().state(1), Some(&3));
                assert_eq!(view.head(), prefix.head());
            } else {
                result.unwrap();
                assert_eq!(view.head(), tip.head());
                assert_eq!(view.first_offset(), 1);
                assert!(view.prefix(0).is_err());
                assert_eq!(view.prefix(1).unwrap().state(1), Some(&3));
                assert_eq!(view.owner().state(1), Some(&10));
                assert_eq!(view.index().edit(1, &2, |_, _, _| {}).unwrap().state, 5);
                assert!(view.groups().flat_map(|(_, group)| group.requests()).eq(tip.requests()));
            }
        }
    }

    #[test]
    fn cached_slot_states_follow_the_snapshot_and_only_precede_the_first_edit() {
        use itl_engine::journal::{history, history_from_snapshot};
        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let (mut log, mut saved) = (Vec::new(), Vec::new());
        let events: Vec<_> = (0..90).map(|i| Event { run: i % 3, input: u64::from(i) }).collect();
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let writer = writer.commit(0, &events[..9]).unwrap().0;
        let pin = writer.snapshot(&mut saved).unwrap();
        let (writer, _) = writer.commit(9, &events[9..54]).unwrap();
        let (_, tip) = writer.commit(54, &events[54..]).unwrap();
        let full = history(&log[..], ID, rule, tip.head()).unwrap();
        let tail = history_from_snapshot(
            Cursor::new(&log), ID, rule, Cursor::new(&saved), &pin, tip.head(),
        ).unwrap();
        let mut index = tail.index();
        assert_eq!(index.checkpoint_every(4, |at, &total| {
            let expected = (u64::from(at.run)..at.offset).step_by(3).sum::<u64>();
            assert_eq!(total, 2 * expected);
            at.run != 2 && at.offset != 69
        }), 11);
        assert_eq!(index.work(8), None);
        assert_eq!(index.work(18), Some(27)); // before the first checkpoint
        assert_eq!(index.work(21), Some(23));
        assert_eq!(index.work(69), Some(11)); // declined, resume before 57
        assert_eq!(index.work(70), Some(7));
        assert_eq!(index.work(89), Some(27)); // no state from another slot
        calls.set(0);
        for bad in [vec![5, 40], vec![72, 72], vec![76, 70], vec![83, 90]] {
            let edits = bad.iter().map(|&i| (i, &3)).collect::<Vec<_>>();
            assert!(index.edits(&edits, |_, _, _| panic!()).is_none());
        }
        assert_eq!(calls.get(), 0);

        // Cover both the linear scan with different starts and the sparse
        // merge with two late edits on one slot.
        for positions in [vec![21, 24, 70, 86], vec![81, 82, 87, 88], vec![66, 69, 70], vec![82]] {
            let mut starts = [None; 3];
            let mut work = 0;
            for &i in &positions {
                let slot = &mut starts[(i % 3) as usize];
                if slot.is_none() {
                    *slot = Some(i);
                    work += index.work(i).unwrap();
                }
            }
            let mut expected = Vec::new();
            let changes = positions.iter().map(|&i| (i, i + 1000)).collect::<Vec<_>>();
            let cold = full.compare_edits(changes.clone(), |step| {
                let at = step.recorded.at;
                if starts[at.run as usize].is_some_and(|n| n <= at.offset) {
                    expected.push((at, step.decision, step.effects.to_vec()));
                }
            }).unwrap();
            let edits = changes.iter().map(|(i, x)| (*i, x)).collect::<Vec<_>>();
            calls.set(0);
            let mut seen = Vec::new();
            let states = index.edits(&edits, |at, d, fx| seen.push((at, d, fx.to_vec()))).unwrap();
            assert_eq!(calls.get(), work);
            assert_eq!(seen, expected);
            assert_eq!(states.iter().map(|state| state.replayed).sum::<usize>(), work);
            for state in states { assert_eq!(Some(&state.state), cold.state(state.run)); }
        }
        assert_eq!(index.checkpoint_every(27, |_, _| panic!()), 0);
        assert_eq!(index.work(82), Some(27));
        assert_eq!(index.checkpoint_every(1, |_, _| true), 78);
        assert_eq!(index.work(89), Some(1));
        assert_eq!(index.checkpoint_every(0, |_, _| panic!()), 0);
        assert_eq!(index.work(89), Some(27));
    }

    #[test]
    fn coordinated_replay_preserves_offsets_across_snapshots_and_touches_each_slot_once() {
        use itl_engine::journal::{history, history_from_snapshot};
        use itl_engine::ReplayIndex;

        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let (mut log, mut saved) = (Vec::new(), Vec::new());
        let events: Vec<_> = (0..18).map(|i| Event { run: i % 3, input: u64::from(i) }).collect();
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let writer = writer.commit(0, &events[..5]).unwrap().0;
        let pin = writer.snapshot(&mut saved).unwrap();
        let (writer, middle) = writer.commit(5, &events[5..11]).unwrap();
        let (_, tip) = writer.commit(11, &events[11..]).unwrap();
        let full = history(&log[..], ID, rule, tip.head()).unwrap();
        let tail = history_from_snapshot(
            Cursor::new(&log), ID, rule, Cursor::new(&saved), &pin, tip.head(),
        ).unwrap();
        let index = tail.index();
        calls.set(0);
        for bad in [vec![], vec![4, 5], vec![5, 18], vec![5, u64::MAX], vec![6, 5], vec![5, 6, 6]] {
            let edits = bad.iter().map(|&n| (n, &99)).collect::<Vec<_>>();
            assert!(index.edits(&edits, |_, _, _| panic!()).is_none());
            let edits = bad.into_iter().map(|n| (n, 99)).collect();
            assert!(tail.compare_edits(edits, |_| panic!()).is_err());
        }
        assert_eq!(calls.get(), 0);
        let changes = vec![(8, 19), (10, 20), (11, 0), (17, 17)];
        let mut expected = Vec::new();
        let cold = full.compare_edits(changes.clone(), |step| {
            let at = step.recorded.at;
            assert_eq!(step.head, if at.offset < 11 { middle.head() } else { tip.head() });
            assert_eq!(*step.original, at.offset);
            assert_eq!(step.original != step.proposed, matches!(at.offset, 8 | 10 | 11));
            if at.run != 0 {
                expected.push((at, step.decision, step.effects.to_vec()));
            }
        }).unwrap();
        let warm = tail.compare_edits(changes.clone(), |_| {}).unwrap();
        for run in 0..3 {
            assert_eq!(cold.state(run), warm.state(run));
            assert_eq!(full.owner().state(run), tail.owner().state(run));
        }
        let edits = changes.iter().map(|(at, input)| (*at, input)).collect::<Vec<_>>();
        calls.set(0);
        let mut seen = Vec::new();
        let states = index.edits(&edits, |at, d, fx| seen.push((at, d, fx.to_vec()))).unwrap();
        assert_eq!(calls.get(), 9);
        assert_eq!(seen, expected);
        assert_eq!(states.iter().map(|s| (s.run, s.replayed)).collect::<Vec<_>>(), [(2, 5), (1, 4)]);
        for state in states {
            assert_eq!(Some(&state.state), cold.state(state.run));
        }
        assert!(ReplayIndex::from_events(&rule, 2, events.clone()).is_err());
        let owned = ReplayIndex::from_events(&rule, 3, events).unwrap();
        let mut seen = Vec::new();
        let states = owned.edits(&edits, |at, d, fx| seen.push((at, d, fx.to_vec()))).unwrap();
        assert_eq!(seen, expected);
        assert_eq!(calls.get(), 9 + 12);
        assert_eq!(states.len(), 2);
        assert_eq!(owned.event(8).unwrap().input, 8);
        assert!(owned.event(18).is_none());
    }

    #[test]
    fn an_index_rebuilds_only_the_edited_slot_from_the_verified_cut() {
        use itl_engine::journal::{history, history_from_snapshot};

        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let (mut log, mut saved) = (Vec::new(), Vec::new());
        let events: Vec<_> = (0..18).map(|i| Event { run: i % 3, input: u64::from(i) }).collect();
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let writer = writer.commit(0, &events[..5]).unwrap().0;
        let pin = writer.snapshot(&mut saved).unwrap();
        let writer = writer.commit(5, &events[5..10]).unwrap().0;
        let (_, tip) = writer.commit(10, &events[10..]).unwrap();
        let full = history(&log[..], ID, rule, tip.head()).unwrap();
        let tail = history_from_snapshot(
            Cursor::new(&log), ID, rule, Cursor::new(&saved), &pin, tip.head(),
        ).unwrap();
        calls.set(0);
        for (index, count) in [(full.index(), 6), (tail.index(), 4)] {
            let mut outcomes = Vec::new();
            let before = calls.get();
            let result = index.edit(7, &30, |at, d, effects| {
                outcomes.push((at.offset, d, effects[0]));
            }).unwrap();
            assert_eq!(calls.get() - before, count);
            assert_eq!(result.replayed, count);
            assert_eq!(outcomes, [(7, 70, 7), (10, 90, 10), (13, 116, 13), (16, 148, 16)]);
            assert_eq!(result.state, 148);
        }
        assert_eq!(calls.get(), 10);
        assert!(tail.index().edit(4, &0, |_, _, _| panic!()).is_none());
        assert_eq!(tail.owner().state(1), Some(&102));
        assert_eq!(full.owner().state(1), Some(&102));
    }

    #[test]
    fn snapshot_pages_index_boundary_and_final_head_are_independently_checked() {
        let calls = Cell::new(0);
        let rule = Sum { scale: 2, calls: &calls, drift: false };
        let (mut log, mut saved) = (Vec::new(), Vec::new());
        let writer = Journal::create(Capture(&mut log), ID, rule).unwrap();
        let (writer, _) = writer.commit(0, &[Event { run: 0, input: 4 }]).unwrap();
        let pin = writer.snapshot(&mut saved).unwrap();
        let (_, tip) = writer.commit(1, &[Event { run: 1, input: 3 }]).unwrap();
        let rejects = |journal: &[u8], snapshot: &[u8], p: &SnapshotPin| {
            assert!(recover_from_snapshot(
                Cursor::new(journal), ID, rule, Cursor::new(snapshot), p, tip.head(),
            ).is_err());
        };
        let mut changed = saved.clone();
        changed[0] ^= 1;
        rejects(&log, &changed, &pin);
        rejects(&log, &saved[..saved.len() - 1], &pin);
        rejects(&log, &saved, &SnapshotPin { index_offset: 1, ..pin.clone() });
        rejects(&log[..log.len() - 1], &saved, &pin);
        let mut extra = log.clone();
        extra.push(0);
        rejects(&extra, &saved, &pin);
        let mut alternate = Vec::new();
        let writer = Journal::create(Capture(&mut alternate), ID, rule).unwrap();
        let (_, other) = writer.commit(0, &[Event { run: 0, input: 3 }]).unwrap();
        let error = recover_from_snapshot(
            Cursor::new(&alternate), ID, rule, Cursor::new(&saved), &pin, other.head(),
        ).err().unwrap();
        assert_eq!(error.to_string(), "journal differs at snapshot boundary");
        for (id, config) in [
            (Identity { revision: "sum/v2", ..ID }, rule),
            (Identity { stream: "other", ..ID }, rule),
            (ID, Sum { scale: 3, ..rule }),
        ] {
            let mut other_log = Vec::new();
            let writer = Journal::create(Capture(&mut other_log), id, config).unwrap();
            let (_, head) = writer.commit(0, &[Event { run: 0, input: 4 }]).unwrap();
            let error = recover_from_snapshot(
                Cursor::new(&other_log), id, config, Cursor::new(&saved), &pin, head.head(),
            ).err().unwrap();
            assert_eq!(error.to_string(), "incompatible snapshot or journal");
        }
    }

    #[test]
    fn a_failed_snapshot_write_leaves_the_writer_usable_and_all_pages_are_pinned() {
        #[derive(serde::Serialize)]
        struct Text;
        impl Rule for Text {
            type Input = usize;
            type State = String;
            type Decision = ();
            type Effect = ();

            fn transition(&self, state: &mut String, _: At, size: &usize, _: &mut Vec<()>) {
                *state = "x".repeat(*size);
            }
        }

        let (mut log, mut saved) = (Vec::new(), Vec::new());
        let writer = Journal::create(Capture(&mut log), ID, Text).unwrap();
        assert!(writer.snapshot(&mut [0; 2][..]).is_err());
        let (writer, tip) = writer.commit(0, &[
            Event { run: 0, input: 1 << 20 }, Event { run: 2, input: 13 },
        ]).unwrap();
        let pin = writer.snapshot(&mut saved).unwrap();
        drop(writer);
        let restore = |data: &[u8]| recover_from_snapshot(
            Cursor::new(&log), ID, Text, Cursor::new(data), &pin, tip.head(),
        );
        let (state, _) = restore(&saved).unwrap();
        assert_eq!(state.state(0).unwrap().len(), 1 << 20);
        assert!(state.state(1).unwrap().is_empty());
        assert_eq!(state.state(2).unwrap().len(), 13);
        saved[pin.index_offset as usize - 2] ^= 1;
        assert_eq!(restore(&saved).err().unwrap().to_string(), "corrupt snapshot page");
    }
}

#[test]
fn explanations_follow_the_declared_input_order_and_keep_the_first_marked_vertex() {
    use dependencies::{Cause, Error, Graph};
    // Consumer 0 names two affected inputs. Input 1 was visited first
    // but 3 takes priority. The local edit to 4 is hidden by 2.
    let graph = Graph::new(&[vec![3, 1], vec![], vec![], vec![4], vec![2], vec![]]).unwrap();
    let changes = [1, 2, 4];
    let trace = graph.explain(&changes, &[1, 3, 0]).unwrap();
    assert_eq!(trace, [
        Some(Cause { source: 2, via: 3, first: Some(3) }),
        Some(Cause { source: 1, via: 1, first: Some(1) }),
        Some(Cause { source: 2, via: 2, first: None }),
        Some(Cause { source: 2, via: 4, first: Some(3) }),
        Some(Cause { source: 2, via: 2, first: None }),
        None,
    ]);
    assert_eq!(graph.explain(&[6], &[]), Err(Error::Unknown(6)));
    assert_eq!(graph.explain(&[], &[6]), Err(Error::Unknown(6)));
    for bits in 0..64 {
        let seeds: Vec<_> = (0..6).filter(|n| bits & (1 << n) != 0).collect();
        let masks: Vec<_> = seeds.iter().map(|&k| (k, 1)).collect();
        let marks = graph.propagate(&masks).unwrap();
        let reasons = graph.explain(&seeds, &[3, 4]).unwrap();
        for (id, reason) in reasons.iter().enumerate() {
            assert_eq!(marks[id] != 0, reason.is_some());
            if let Some(c) = reason {
                assert!(seeds.contains(&c.source));
                assert_eq!(marks[id] & 256 != 0, id != c.via as usize);
                assert_eq!(reasons[c.via as usize].unwrap().source, c.source);
            }
        }
    }
}

#[test]
fn a_reused_graph_preserves_merges_gaps_and_independent_output_inventories() {
    use dependencies::{Error, Graph};
    let graph = Graph::new(&[vec![3, 2], vec![], vec![], vec![], vec![0], vec![4]]).unwrap();
    assert_eq!(graph.order(), [3, 2, 1, 0, 4, 5]); // First mention, then FIFO.
    assert_eq!(graph.routes(&[2, 3], &[vec![4], vec![1], vec![2, 3]]).unwrap(),
               [vec![3, 0, 4], vec![], vec![2]]);
    assert_eq!(graph.required(&[4]).unwrap(), [3, 2, 0, 4]);
    let marks = graph.propagate(&[(2, 1), (3, 2), (4, 1)]).unwrap();
    assert_eq!((marks[1], marks[2], marks[3], marks[4], marks[5]), (0, 1, 2, 771, 771));
    assert_eq!(graph.propagate(&[(8, 1)]), Err(Error::Unknown(8)));
    assert!(matches!(Graph::new(&[vec![1], vec![0]]), Err(Error::Cycle)));
    assert!(matches!(Graph::new(&[vec![1]]), Err(Error::Unknown(1))));
    assert!(graph.sweep(&[vec![0]], &[vec![1], vec![6]], |_, _| panic!()).is_err());

    // Exercise both sides of each 64-bit boundary. Cross-check each edit
    // with scalar propagation and independent reverse reachability.
    let keys: Vec<_> = (0..6).collect();
    let edits: Vec<_> = (0..131).map(|i| vec![i % 6, (i / 5) % 6]).collect();
    for size in [1, 63, 64, 65, 129] {
        let outputs: Vec<_> = (0..size).map(|i| vec![i % 6]).collect();
        let mut inverse = vec![vec![false; size as usize]; 6];
        graph.consumers(&outputs, &keys, |id, i| {
            inverse[id as usize][i as usize] = true;
            Ok(())
        }).unwrap();
        let mut forward = vec![vec![false; outputs.len()]; edits.len()];
        graph.sweep(&edits, &outputs, |edit, i| {
            assert!(!std::mem::replace(&mut forward[edit as usize][i as usize], true));
            Ok(())
        }).unwrap();
        for (i, sources) in edits.iter().enumerate() {
            let seeds = sources.iter().map(|&id| (id, 1)).collect::<Vec<_>>();
            let scalar = graph.propagate(&seeds).unwrap();
            for (j, target) in outputs.iter().enumerate() {
                assert_eq!(forward[i][j], scalar[target[0] as usize] != 0);
                assert_eq!(forward[i][j], sources.iter().any(|&k| inverse[k as usize][j]));
            }
        }
    }
}

#[test]
fn a_guard_moves_all_its_occurrences_or_refuses_the_whole_selection() {
    use budget::{Error, Index, Observation, Policy};
    let base = Policy { multiplier: 4., floor: 300. };
    let proposal = Policy { multiplier: 2., ..base };
    let a = Observation {
        guard: 7, estimate: 200., explicit: None, ceiling: 900., before: 800., allowed: Some(400.),
    };
    let b = Observation { guard: 8, ..a };
    let fixed = Observation { explicit: Some(0.), before: 0., allowed: None, ..a };
    let capped = Observation { ceiling: 300., before: 300., allowed: None, ..a };
    let rows = [b, a, fixed, capped, b, Observation { guard: 9, allowed: None, ..a }];
    let index = Index::new(base, proposal, &rows).unwrap();
    assert_eq!(index.select(&[7, 8]).unwrap(), [0, 1, 4]);
    assert_eq!(index.select(&[7, 9]), Err(Error::Unreviewed(5)));
    assert_eq!(index.select(&[7, 7]), Err(Error::RepeatedGuard(7)));
    assert_eq!(index.select(&[1]), Err(Error::UnknownGuard(1)));
    assert_eq!(index.select(&[7]).unwrap(), [1]);
    assert!(matches!(Index::new(proposal, base, &rows), Err(Error::Baseline(0))));
}

#[test]
fn a_successful_exit_does_not_close_an_incomplete_or_interrupted_stream() {
    use stream::{Decision, Interruption as Why, Signal::*, Stream};
    let thread = [1; 32];
    let tool = [2; 32];
    let answer = [3; 32];
    let close = Close { success: true, answer: Some(answer) };
    let checked = |inputs: Vec<_>| {
        let mut owner = Owner::new(Stream { resume: Some(thread) }, 1);
        let tape: Vec<_> = inputs.into_iter().map(|input| Event { run: 0, input }).collect();
        let mut result = Vec::new();
        owner.replay(0, &tape, |_, d, effects| {
            assert!(effects.is_empty());
            result.push(d);
        }).unwrap();
        result
    };
    let ok = checked(vec![Bind(thread), Start, Begin(tool), End(tool), Message(answer), Complete, close, close]);
    assert_eq!(ok[6], Decision::Closed { thread: Some(thread), tools: 1, interruption: None, reply: Some(answer) });
    assert_eq!(ok[7], Decision::AfterClose);
    for (stream, expected) in [
        (vec![Bind(thread), Start, Begin(tool), Message(answer), Complete], Why::Outstanding),
        (vec![Bind(thread), Start, Message(answer), Activity, Complete], Why::MissingAnswer),
        (vec![Bind(thread), Start, Message(answer), Begin(tool), End(tool), Complete], Why::MissingAnswer),
        (vec![Bind(thread), Start, Message(answer)], Why::Incomplete),
        (vec![Bind(thread), Start, End(tool), Failed], Why::Unmatched),
        (vec![Bind(thread), Start, Begin(tool), End(tool), Begin(tool)], Why::Duplicate),
        (vec![Bind(tool), Start, Failed], Why::WrongThread),
        (vec![Start, Bind(thread), Complete], Why::Order),
    ] {
        let closed = checked(stream.into_iter().chain([close]).collect());
        assert!(matches!(closed.last(), Some(Decision::Closed {
            interruption: Some(reason), reply: None, ..
        }) if *reason == expected));
    }
}

#[test]
fn delivery_recovers_a_partial_inventory_and_never_acknowledges_a_different_effect() {
    use delivery::{verify, Error, Input, Inventory, Item, Plan, Status::*};
    use journal::recover_from_snapshot;
    use std::io::Cursor;

    let item = |id: &str| Item(id.to_owned(), format!("{id}-digest"));
    let items = vec![item("a"), item("b"), item("c")];
    let plan = Plan::new(2, items.clone()).unwrap();
    assert!(Plan::new(1, vec![item("a"), item("a")]).is_err());
    let issue = Input::Issue(items[..2].to_vec());
    let mut inventory = Inventory::from([("b".into(), "b-digest".into())]);
    let id = Identity { stream: "delivery", revision: "fixed/v1", slots: 1 };
    let mut log = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut log, fail: false }, id, plan.clone()).unwrap();
    let (writer, group) = writer.commit(0, &[Event { run: 0, input: issue.clone() }]).unwrap();
    assert_eq!(group.requests().map(|(_, r)| r).collect::<Vec<_>>(), [&items[0], &items[1]]);
    let mut snapshot = Vec::new();
    let pin = writer.snapshot(&mut snapshot).unwrap();
    drop(writer);

    let (mut restored, _) = recover_from_snapshot(
        Cursor::new(&log), id, plan.clone(), Cursor::new(&snapshot), &pin, group.head(),
    ).unwrap();
    assert_eq!(restored.reconcile(0, &inventory).unwrap(), [Pending, Visible, Unrequested]);
    assert_eq!(restored.reconcile(1, &inventory), Err(Error::InvalidState));
    assert_eq!(restored.delivery_position(1), Ok((0, 2)));
    assert_eq!(restored.delivery_input(0, Some(inventory.clone())), Err(Error::UnexpectedAcknowledgement));
    let wrong = Input::Acknowledge(inventory.clone());
    restored.replay(1, &[Event { run: 0, input: wrong.clone() }], |_, result, effects| {
        assert_eq!(result, Err(Error::UnexpectedAcknowledgement));
        assert!(effects.is_empty());
    }).unwrap();
    assert_eq!(restored.reconcile(0, &inventory).unwrap(), [Pending, Visible, Unrequested]);

    inventory.insert("a".into(), "a-digest".into());
    let ack = Input::Acknowledge(inventory.clone());
    // The input is admissible now but the intervening refusal means
    // this history cannot be imported as a successful v1 prefix.
    assert_eq!(restored.delivery_input(0, Some(inventory.clone())), Ok(ack.clone()));
    assert_eq!(restored.delivery_position(1), Err(Error::InvalidState));
    assert_eq!(restored.delivery_position(2), Err(Error::InvalidState));
    let partial = vec![issue.clone(), ack.clone()];
    assert_eq!(verify(plan.clone(), vec![issue.clone(), wrong, ack.clone()], &inventory),
               Err(Error::UnexpectedAcknowledgement));
    assert_eq!(verify(plan.clone(), vec![issue.clone(), issue], &inventory), Err(Error::UnexpectedBatch));
    assert_eq!(verify(plan.clone(), partial.clone(), &inventory).unwrap(), [Acknowledged, Acknowledged, Unrequested]);
    let mut unsolicited = inventory.clone();
    unsolicited.insert("c".into(), "c-digest".into());
    assert_eq!(verify(plan.clone(), partial.clone(), &unsolicited), Err(Error::UnsolicitedOutput));
    inventory.remove("b");
    assert_eq!(verify(plan, partial, &inventory), Err(Error::MissingOrConflictingOutput));
}

#[test]
fn cover_sparse_effects_and_deep_selection() {
    use itl_engine::cover::{minimum, Error, Group};
    let group = |id, targets, primary, extra, reach, weight| Group {
        id, targets, primary, extra, reach, weight,
    };
    let a = u32::MAX;
    let pair = || vec![
        group(a, vec![a - 1, a - 1], vec![70], vec![a], vec![65], 5),
        group(3, vec![a], vec![70], vec![a], vec![65], 3),
        group(5, vec![a, a - 1], vec![70], vec![a], vec![1, 2], 1),
        group(4, vec![a, a - 1], vec![70, 71], vec![], vec![], 1),
        group(2, vec![a, a - 1], vec![70], vec![a, 1], vec![], 1),
    ];
    assert_eq!(minimum(pair()).unwrap(), [3, a]);
    let mut tied = pair();
    tied.push(group(8, vec![a, a - 1], vec![70], vec![a], vec![65], 8));
    tied.push(group(7, vec![a, a - 1], vec![70], vec![a], vec![65], 8));
    assert_eq!(minimum(tied).unwrap(), [7]);
    let mut duplicate = pair();
    duplicate.push(group(a, vec![], vec![], vec![], vec![], 0));
    assert_eq!(minimum(duplicate), Err(Error::Duplicate(a)));

    // Two providers at each step. Without memoization this would explore
    // exponentially many branches. With recursion it would overflow the stack.
    let deep = (0..8192).rev().map(|i| group(i, vec![i / 2], vec![], vec![], vec![], 1)).collect();
    assert_eq!(minimum(deep).unwrap(), (0..8192).step_by(2).collect::<Vec<_>>());
    let wide = (0..100_001).map(|i| group(i, vec![1], vec![], vec![], vec![], 1)).collect();
    assert_eq!(minimum(wide), Err(Error::Budget));
}

#[test]
fn a_compressed_trace_is_bound_to_the_requested_polls_and_final_clock() {
    use timeout::{Reading, Trace};
    let mut trace = Trace {
        timeout: 1.0, samples: vec![Reading(2.0, Some(0.), 4), Reading(4.0, Some(0.02), 4)],
        last: Some(4.0),
    };
    let end = trace.replay(10.0, 2.0).unwrap();
    assert_eq!(end.stopped, Some(Stop::Stalled));
    assert!(end.overran);
    assert!(end.pending.is_none());
    trace.last = Some(5.0);
    assert_eq!(trace.replay(10.0, 2.0), Err(Invalid::BadTime));
    trace.samples.pop();
    assert_eq!(trace.replay(10.0, 2.0), Err(Invalid::MissingSample));
    trace.last = None;
    assert_eq!(trace.replay(10.0, 2.0), Err(Invalid::BadTime));
    trace.samples.clear();
    assert_eq!(trace.replay(10.0, 2.0), Ok(timeout::State::default()));
    trace.last = Some(11.0);
    assert_eq!(trace.replay(10.0, 2.0).unwrap().stopped, Some(Stop::Ceiling));
}

#[test]
fn a_second_arm_can_disprove_an_individually_valid_journal() {
    use timeout::{shared, Reading, Trace};
    let first = Trace { timeout: 3., samples: vec![Reading(5., None, 0)], last: Some(5.) };
    let preview = Trace {
        timeout: 1., samples: vec![Reading(2., None, 0), Reading(4., Some(0.), 0)], last: Some(4.),
    };
    assert!(first.replay(10., 2.).is_ok());
    assert!(preview.replay(10., 2.).is_ok());
    assert_eq!(shared(&[first.clone(), preview.clone()], 10., 2.), Err(Invalid::UnexpectedSample));
    let mut fixed = Trace { samples: vec![Reading(4., Some(0.), 0)], ..first };
    let results = shared(&[fixed.clone(), preview.clone()], 10., 2.).unwrap();
    assert_eq!(results[0].stopped, None);
    assert_eq!(results[1].stopped, Some(Stop::Stalled));
    fixed.samples[0].1 = None;
    assert_eq!(shared(&[fixed, preview], 10., 2.), Err(Invalid::ConflictingSample));
}

#[test]
fn budget_forks_validate_both_arms_and_count_each_crossing_once() {
    use budget::forks::{Forks, Invalid, Stage, Trial};
    use budget::{Observation, Policy};

    let base = Policy { multiplier: 4., floor: 300. };
    let edit = Policy { multiplier: 2., ..base };
    let old = Observation {
        guard: 11, estimate: 100., explicit: None, ceiling: 900., before: 400., allowed: Some(300.),
    };
    let stage = Stage { explicit: None, before: 400., after: 300., elapsed: Some(400.) };
    let a = Trial {
        budget: old, passed: true, intended: true,
        stages: vec![stage.clone(), stage.clone(), Stage { elapsed: Some(300.), ..stage }],
    };
    let mut b = Trial { budget: Observation { guard: 12, ..old }, intended: false, ..a.clone() };
    b.stages.truncate(1);
    b.stages[0].elapsed = Some(300.);
    let tied = Trial {
        budget: Observation { estimate: 75., before: 300., ..old }, stages: vec![], ..a.clone()
    };
    let mut trials = [a, b, tied];
    let index = Forks::new(base, edit, &trials).unwrap();
    let all = index.restrict(&[], &[]).unwrap();
    assert_eq!(all.pending, [0, 1]);
    assert_eq!((all.crossings, all.changed_stages, all.first_unexpected), (1, 4, Some(1)));
    let part = index.restrict(&[11], &[0, 0]).unwrap();
    assert_eq!(part.substitute, [0, 2]);
    assert_eq!(part.restored, [0]);
    assert_eq!(part.covered, [0]);
    assert_eq!(part.pending, [1]);
    assert_eq!((part.covered_passes, part.crossings, part.changed_stages), (1, 0, 1));
    assert_eq!(index.restrict(&[], &[3]), Err(Invalid::Position(3)));
    assert_eq!(index.restrict(&[], &[]).unwrap(), all);
    trials[0].stages[1].before = 399.;
    assert!(matches!(Forks::new(base, edit, &trials), Err(Invalid::Stage(0, 1))));
    trials[0].budget.allowed = Some(299.);
    assert!(matches!(Forks::new(base, edit, &trials), Err(Invalid::Budget(0))));
}

#[test]
fn shared_contexts_propagate_a_cause_without_overwriting_a_fork_parent() {
    use causal::{Cause, Decision, State, Step, Test};
    let steps = [
        Step { position: 2, reads: vec![0], writes: vec![1], test: Test::AtLeast(10, false) },
        Step { position: 4, reads: vec![], writes: vec![0], test: Test::AtLeast(9, false) },
        Step { position: 5, reads: vec![1], writes: vec![2], test: Test::Changed },
        Step { position: 7, reads: vec![], writes: vec![3], test: Test::Changed },
        Step { position: 8, reads: vec![3, 2], writes: vec![4], test: Test::Same },
        Step { position: 9, reads: vec![4, 2], writes: vec![2], test: Test::Same },
        Step { position: 12, reads: vec![], writes: vec![2], test: Test::Changed },
    ];
    let edit = causal::Review { bound: Some(10) };
    let mut complete = State::default();
    let decisions = edit.replay(&mut complete, 15, &steps).unwrap();
    assert_eq!(decisions, [
        Decision::Changed, Decision::Same, Decision::Dependent(Cause(2, 2)), Decision::Changed,
        Decision::Dependent(Cause(2, 5)), Decision::Dependent(Cause(2, 5)), Decision::Dependent(Cause(2, 9)),
    ]);
    assert!(!complete.blocked().contains_key(&0));
    assert_eq!(complete.blocked()[&1], Cause(2, 2));
    assert_eq!(complete.blocked()[&2], Cause(2, 12));
    // The ordinary durable owner runs the same transition. It records a
    // duplicate position as a refusal without changing the context map.
    let mut bytes = Vec::new();
    let journal = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, edit).unwrap();
    let inputs = steps.iter().cloned().map(|input| Event { run: 0, input }).collect::<Vec<_>>();
    let (journal, committed) = journal.commit(0, &inputs).unwrap();
    assert_eq!(committed.receipts().iter().map(|r| r.decision.unwrap()).collect::<Vec<_>>(), decisions);
    let (_, duplicate) = journal.commit(inputs.len() as u64, &inputs[..1]).unwrap();
    assert_eq!(duplicate.receipts()[0].decision, Err(causal::Invalid::Order));
    let (restored, _) = recover(bytes.as_slice(), ID, edit, Some(duplicate.head())).unwrap();
    assert_eq!(restored.state(0).unwrap().blocked(), complete.blocked());
    for cut in 0..=steps.len() {
        let end = if cut == 0 { 0 } else { steps[cut - 1].position };
        let mut prefix = State::default();
        assert_eq!(edit.replay(&mut prefix, end, &steps[..cut]).unwrap(), decisions[..cut]);
        let mut restored = State::restore(end, prefix.blocked().clone()).unwrap();
        assert_eq!(edit.replay(&mut restored, 15, &steps[cut..]).unwrap(), decisions[cut..]);
        assert_eq!(restored, complete);
    }
}

#[test]
fn all_thresholds_replay_only_reachable_comparisons_across_shared_contexts() {
    use causal::{regions, Decision, Invalid, Outcome::*, Review, State, Step, Test::{self, AtLeast}};
    let steps = [
        Step { position: 1, reads: vec![], writes: vec![u32::MAX], test: AtLeast(1, false) },
        Step { position: 3, reads: vec![], writes: vec![4], test: AtLeast(5, true) },
        Step { position: 4, reads: vec![4], writes: vec![u32::MAX], test: AtLeast(3, true) },
        Step { position: 7, reads: vec![u32::MAX], writes: vec![5], test: AtLeast(0, false) },
        Step { position: 9, reads: vec![4], writes: vec![4], test: Test::Same },
        Step { position: 10, reads: vec![], writes: vec![6], test: AtLeast(u64::MAX, false) },
        Step { position: u64::MAX, reads: vec![6], writes: vec![], test: AtLeast(2, true) },
    ];
    let bands = regions(&steps, 0, u64::MAX).unwrap();
    assert_eq!(bands.iter().map(|b| (b.first, b.last)).collect::<Vec<_>>(),
               [(0, 1), (2, 3), (4, 5), (6, u64::MAX)]);
    assert_eq!(bands[0].changes, [(0, Changed), (1, Same), (2, Dependent), (3, Dependent),
                                  (4, Same), (5, Changed), (6, Dependent)]);
    assert_eq!(bands[1].changes, [(0, Same), (2, Same), (3, Same)]);
    assert_eq!(bands[2].changes, [(2, Changed), (3, Dependent)]);
    assert_eq!(bands[3].changes, [(1, Changed), (2, Dependent), (4, Dependent)]);
    let mut current = vec![Dependent; steps.len()];
    for region in &bands {
        for &(i, outcome) in &region.changes {
            current[i] = outcome;
        }
        for n in [region.first, region.last] {
            let mut state = State::default();
            let all = Review { bound: Some(n) }.replay(&mut state, u64::MAX, &steps).unwrap();
            assert!(current.iter().zip(all).all(|(&a, b)| matches!((a, b),
                (Same, Decision::Same) | (Changed, Decision::Changed) | (Dependent, Decision::Dependent(_)))));
        }
    }
    assert_eq!(regions(&steps, 3, 3).unwrap()[0].changes.len(), steps.len());
    assert_eq!(regions(&[], 0, u64::MAX).unwrap()[0].changes, []);
    assert_eq!(regions(&steps, 1, 0), Err(Invalid::Order));
    for position in [0, 1] {
        let mut bad = steps.clone();
        bad[1].position = position;
        assert_eq!(regions(&bad, 0, 1), Err(Invalid::Order));
    }
}

#[test]
fn equal_totals_can_hide_different_evidence_at_a_single_boundary() {
    use causal::{survey, Invalid, Outcome, Step, Test};
    let steps = [
        Step { position: 7, reads: vec![], writes: vec![0], test: Test::Changed },
        Step { position: 8, reads: vec![], writes: vec![1], test: Test::AtLeast(u64::MAX - 1, true) },
        Step { position: 9, reads: vec![], writes: vec![2], test: Test::AtLeast(u64::MAX - 1, false) },
    ];
    let all = survey(&steps, 0, u64::MAX, |i, outcome| {
        let changed = outcome == Outcome::Changed;
        (changed, [changed as u64, if changed && i != 0 { u64::MAX } else { 0 }])
    }).unwrap();
    assert_eq!(all.len(), 2);
    assert_eq!(all[0].last, u64::MAX - 1);
    assert_eq!(all[1].first, u64::MAX);
    assert!(all.iter().all(|s| s.earliest == Some(7) && s.totals == [2, u64::MAX]));
    assert_eq!(survey(&steps, 0, 0, |_, _| (false, [u64::MAX])), Err(Invalid::Overflow));
    let empty = survey(&[], 0, 0, |_, _| (true, [8])).unwrap();
    assert_eq!(empty[0].totals, [0]);
    assert_eq!(empty[0].earliest, None);
}

#[test]
fn invalid_causal_ranges_leave_the_previous_prefix_intact() {
    use causal::{Cause, Invalid, State, Step, Test};
    for cause in [Cause(0, 1), Cause(4, 3), Cause(2, 6)] {
        assert_eq!(State::restore(5, [(1, cause)]), Err(Invalid::State));
    }
    assert_eq!(State::restore(5, [(1, Cause(2, 3)); 2]), Err(Invalid::State));
    let edit = causal::Review { bound: Some(10) };
    let mut state = State::restore(5, [(4, Cause(2, 4))]).unwrap();
    let raw = serde_json::to_vec(&state).unwrap();
    assert_eq!(serde_json::from_slice::<State>(&raw).unwrap(), state);
    assert!(serde_json::from_str::<State>(r#"{"through":0,"blocked":{"1":[99,99]}}"#).is_err());
    assert!(serde_json::from_str::<State>(r#"{"through":3,"blocked":{"1":[1,1],"1":[2,3]}}"#).is_err());
    let before = state.clone();
    let step = |position| Step { position, reads: vec![4], writes: vec![u32::MAX], test: Test::Same };
    assert_eq!(edit.replay(&mut state, 4, &[]), Err(Invalid::Order));
    for positions in [[5, 6], [8, 7], [6, 6], [6, 9]] {
        assert_eq!(edit.replay(&mut state, 8, &positions.map(step)), Err(Invalid::Order));
        assert_eq!(state, before);
    }
}

mod resource_reviews {
    use super::resources::{Error, Index, Observation, Resources, Tie, ALL, PRESERVED, RATE, SIZE, SLOTS};

    const EPS: f64 = 1e-9;

    fn units(slots: u64, rate: f64, size: u64) -> Resources {
        Resources { slots, rate, size }
    }

    #[test]
    fn only_tightened_dimensions_require_complete_reservations() {
        let limit = units(4, 8., 16);
        let row = |exact| Some(Observation {
            limit, need: units(2, 4., 8), single: 1., exact, labels: [true, false],
        });
        let rows = vec![None, row(0), row(SLOTS), row(RATE | SIZE), row(ALL)];
        let index = Index::new(EPS, rows, vec![]).unwrap();
        let caps = [units(2, 8., 16), units(4, 4., 8), units(1, 3., 7), limit];
        let summaries = index.sweep(&caps).unwrap();
        let p = PRESERVED;
        let expected = [[0, 0, p, 0, p], [0, 0, 0, p, p], [0, ALL, ALL, ALL, ALL], [0, p, p, p, p]];
        for (i, cap) in caps.into_iter().enumerate() {
            let report = index.review(cap).unwrap();
            assert_eq!(report.decisions, expected[i]);
            assert_eq!(report.summary, summaries[i]);
        }
        assert_eq!(summaries[0].unknown, 3);
        assert_eq!(summaries[2].first, Some(1));
        assert_eq!(summaries[2].multiple, 4);
        assert_eq!(summaries[2].gates, [4, 4, 4]);
        assert_eq!(summaries[2].changed, [4, 4, 0]);
        assert_eq!((summaries[3].first, summaries[3].preserved), (None, 4));
        assert_eq!(index.sweep(&[limit, units(1, f64::NAN, 2)]), Err(Error::Invalid));
    }

    #[test]
    fn tolerance_applies_to_the_full_sum_and_never_the_individual_request() {
        let row = Observation {
            limit: units(3, 3., 3), need: units(2, 2., 2), single: 1., exact: 0, labels: [true, true],
        };
        let rows = vec![Some(row), Some(Observation { labels: [true, false], ..row }),
                        Some(Observation { single: 2., need: units(1, 2., 1), ..row })];
        let tie = Tie { base: units(1, 1., 1), members: vec![0, 1] };
        let index = Index::new(EPS, rows, vec![tie]).unwrap();
        // Subtracting the base first leaves slightly less than one unit
        // even after adding the tolerance. Either tied claim can still fit.
        let report = index.review(units(3, 1.999999999, 3)).unwrap();
        assert_eq!(report.decisions, [0, 0, RATE]);
        assert_eq!(report.ties, [(0, [1, 1, 0])]);
        assert_eq!(report.summary.changed, [1, 1, 1]);
        assert_eq!(report.summary.extra, [1, 1, 0]);
    }

    #[test]
    fn protected_limits_keep_ordered_witnesses_and_count_only_known_fits() {
        use super::resources::Witness;
        let row = |need, single, labels| Some(Observation {
            limit: units(8, 9., 200), need, single, exact: 0, labels,
        });
        let rows = vec![
            None, row(units(3, 4., 30), 2., [true, false]), row(units(3, 3., 70), 1., [false, true]),
            row(units(4, 3., 60), 1., [false, true]), row(units(1, 6.25, 50), 6.25, [false, true]),
            row(units(2, 6.25, 50), 6.25, [false, true]), row(units(8, 9., 200), 8., [true, false]),
        ];
        let ties = vec![Tie { base: units(2, 2., 10), members: vec![1, 2] }];
        let index = Index::new(EPS, rows, ties).unwrap();
        let caps = [units(1, 1., 10), units(4, 6.25, 90), units(8, 9., 200), units(1, 1., 10)];
        let (peaks, trials) = index.protect(1, &caps).unwrap();
        assert_eq!(peaks.need, caps[1]);
        assert_eq!(peaks.witnesses, [
            Witness { row: 3, group: None }, Witness { row: 4, group: None },
            Witness { row: 2, group: Some(0) },
        ]);
        assert_eq!(trials.len(), caps.len());
        for (i, trial) in trials.iter().enumerate() {
            assert_eq!(trial.original, index.review(caps[i]).unwrap().summary);
            let cap = if i == 2 { caps[2] } else { caps[1] };
            assert_eq!(trial.proposal, cap);
            assert_eq!(trial.covered.summary, index.review(cap).unwrap().summary);
            assert_eq!(trial.covered.preserved, if i == 2 { 4 } else { 0 });
        }
        assert_eq!(index.peaks(0).unwrap().unwrap().need, caps[2]);
        assert!(index.protect(2, &caps).is_err());
        assert!(index.protect(1, &[caps[0], units(4, f64::NAN, 90)]).is_err());
        let missing = Index::new(0., vec![None], vec![]).unwrap();
        assert_eq!(missing.peaks(1), Ok(None));
        assert!(missing.protect(1, &caps).is_err());
    }

    #[test]
    fn streaming_reservations_recover_the_same_decisions_as_a_sweep() {
        use super::{recover, Event, Journal, Memory, ID};
        use super::resources::Gate;

        let row = Observation {
            limit: units(5, 8., 50), need: units(3, 4., 10), single: 2., exact: ALL, labels: [true, false],
        };
        let rows = vec![None, Some(row), Some(Observation { need: units(4, 6., 25), ..row })];
        let cap = units(3, 4., 20);
        let gate = Gate::new(cap, EPS).unwrap();
        let expected = Index::new(EPS, rows.clone(), vec![]).unwrap().review(cap).unwrap();
        let events = rows.into_iter().map(|input| Event { run: 0, input }).collect::<Vec<_>>();
        let mut bytes = Vec::new();
        let journal = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, gate).unwrap();
        let (journal, first) = journal.commit(0, &events).unwrap();
        assert_eq!(first.receipts().iter().map(|r| r.decision.unwrap()).collect::<Vec<_>>(), expected.decisions);
        assert_eq!(first.requests().count(), 0);
        let invalid = Some(Observation { need: units(6, 4., 10), ..row });
        let (_, refused) = journal.commit(3, &[Event { run: 0, input: invalid }]).unwrap();
        assert!(refused.receipts()[0].decision.is_err());
        let (owner, _) = recover(bytes.as_slice(), ID, gate, Some(refused.head())).unwrap();
        assert_eq!(owner.state(0), Some(&expected.summary));
    }

    #[test]
    fn impossible_or_repeated_reservations_cannot_enter_the_index() {
        let base = units(0, 0., 0);
        let row = Observation {
            limit: units(4, 4., 4), need: units(1, 1., 1), single: 1., exact: 0, labels: [false; 2],
        };
        let tie = |members| Tie { base, members };
        let build = |second, ties| Index::new(EPS, vec![Some(row), Some(second), Some(row), None], ties);
        let bad = Observation { need: units(1, 1., 5), ..row };
        assert!(matches!(build(bad, vec![]), Err(Error::Baseline(1))));
        for members in [vec![0, 0], vec![0, 3], vec![1, 9]] {
            assert!(matches!(build(row, vec![tie(members)]), Err(Error::Tie(0))));
        }
        let overlap = vec![tie(vec![0, 1]), tie(vec![1, 2])];
        assert!(matches!(build(row, overlap), Err(Error::Tie(1))));
        let partial = Observation { exact: SLOTS, ..row };
        assert!(matches!(build(partial, vec![tie(vec![0, 1])]), Err(Error::Tie(0))));
        // The whole rate is 2^53 + 1, which rounds down to 2^53 in f64.
        let high = units(2, (1u64 << 53) as f64, 2);
        let rows = vec![Some(Observation { limit: high, need: units(1, high.rate, 1), single: high.rate, ..row }),
                        Some(Observation { limit: high, ..row })];
        assert!(matches!(Index::new(EPS, rows, vec![tie(vec![0, 1])]), Err(Error::Tie(0))));
    }

    #[test]
    fn an_exhausted_packing_search_returns_no_partial_sweep() {
        // Every subset has a different rate. All except the full set fit
        // the proposed limit, exceeding the 50,000-state bound.
        let limit = units(16, 65_535., 16);
        let rows = (0..16).map(|i| {
            let single = (1u64 << i) as f64;
            Some(Observation { limit, need: units(1, single, 1), single, exact: 0, labels: [false; 2] })
        }).collect();
        let tie = Tie { base: units(0, 0., 0), members: (0..16).collect() };
        let index = Index::new(EPS, rows, vec![tie]).unwrap();
        assert_eq!(index.sweep(&[limit, units(16, 65_534., 16)]), Err(Error::TooManyStates));
        assert_eq!(index.review(units(15, 65_535., 16)), Err(Error::TooManyStates));
        assert_eq!(index.review(limit).unwrap().summary.preserved, 16);
    }

    #[test]
    fn simultaneous_bounds_match_all_subsets_for_each_population() {
        let mut seed = 9427u64;
        let mut draw = |n| {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            seed % n
        };
        for _ in 0..256 {
            let count = 2 + draw(7) as u32;
            let peers = draw(4);
            let base = units(peers, peers as f64, 2 * peers);
            let rows: Vec<_> = (0..count).map(|_| {
                let single = (1 + draw(19)) as f64 / 4.;
                let need = units(peers + 1, base.rate + single, base.size + 1 + draw(8));
                Observation { limit: units(12, 48., 80), need, single, exact: 0,
                              labels: [draw(2) == 1, draw(2) == 1] }
            }).collect();
            let tie = Tie { base, members: (0..count).rev().collect() };
            let index = Index::new(EPS, rows.iter().copied().map(Some).collect(), vec![tie]).unwrap();
            let cap = units(peers + 1 + draw(count as u64), base.rate + (1 + draw(64)) as f64 / 4.,
                            base.size + 1 + draw(24));
            let report = index.review(cap).unwrap();
            let mut remaining = Vec::new();
            for (r, &decision) in rows.iter().zip(&report.decisions) {
                // Each individual request still carries its full fractional rate.
                let hit = if r.need.rate > cap.rate { RATE } else { 0 }
                    | if r.need.size > cap.size { SIZE } else { 0 };
                assert_eq!(decision, hit);
                if hit == 0 { remaining.push(r); }
            }
            // Try every choice of survivors. A different choice can
            // minimize losses for each of the overlapping populations.
            let mut expected = [usize::MAX; 3];
            for mask in 0..1usize << remaining.len() {
                let mut need = base;
                let mut lost = [0; 3];
                for (i, r) in remaining.iter().enumerate() {
                    if mask & (1 << i) != 0 {
                        need.slots += 1;
                        need.rate += r.single.floor();
                        need.size += r.need.size - base.size;
                    } else {
                        lost[0] += 1;
                        lost[1] += usize::from(r.labels[0]);
                        lost[2] += usize::from(r.labels[1]);
                    }
                }
                if need.slots <= cap.slots && need.rate <= cap.rate && need.size <= cap.size {
                    for k in 0..3 { expected[k] = expected[k].min(lost[k]); }
                }
            }
            assert_eq!(report.summary.extra, expected, "rows={rows:?}, cap={cap:?}");
            let ties = if expected[0] == 0 { vec![] } else { vec![(0, expected)] };
            assert_eq!(report.ties, ties);
        }
    }
}

#[test]
fn replacement_lines_exclude_the_consumer_and_require_one_strictly_earlier_witness() {
    use precedence::{resolve, Outcome::*, Record, Request};
    let mut facts = [
        Record(None, Excluded), Record(Some(0), Completed(10)), Record(Some(0), Completed(2)),
        Record(Some(2), Completed(7)), Record(None, Uncertain), Record(Some(4), Completed(5)),
        Record(None, Completed(1)), Record(Some(6), Completed(1)),
    ];
    let requests = [
        Request(6, Some(7), vec![0, 1, 2, 4, 5]),
        Request(3, Some(7), vec![0, 2, 0]),
        Request(2, Some(10), vec![0, 2]),
        Request(4, Some(6), vec![4]),
        Request(6, None, vec![0]),
    ];
    let found = resolve(&facts, &requests).unwrap();
    assert_eq!(found.relevant, (0..=6).collect::<Vec<_>>());
    assert_eq!(found.providers, [
        vec![None, None, None, None, Some(5)],
        vec![Some(2), Some(2), Some(2)],
        vec![None, Some(3)],
        vec![Some(5)],
        vec![None],
    ]);
    assert!(resolve(&facts, &[Request(8, None, vec![])]).is_err());
    assert!(resolve(&facts, &[Request(0, None, vec![8])]).is_err());
    facts[0].0 = Some(3);
    assert_eq!(resolve(&facts, &requests), Err(dependencies::Error::Cycle));
}

#[test]
fn gate_recovery_preserves_missing_inputs_and_all_known_blockers() {
    use precedence::{Decision, Finding::*, Gate, Source, Step, Visibility::*};
    let step = |supported, visibility, sources| Event {
        run: 0, input: Step { supported, selected: true, visibility, sources },
    };
    let parent = |i| Source(Some(i), false, false);
    let lost = Source(None, false, true);
    let open = Source(None, true, false);
    let mut bytes = Vec::new();
    let log = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, Gate).unwrap();
    let (log, _) = log.commit(0, &[
        step(true, Earlier, vec![]), step(true, Later, vec![parent(0)]),
        step(true, Unknown, vec![]), step(true, Earlier, vec![parent(8)]),
    ]).unwrap();
    let mut snapshot = Vec::new();
    let pin = log.snapshot(&mut snapshot).unwrap();
    let (log, batch) = log.commit(4, &[
        step(true, Later, vec![lost, parent(2)]), step(true, Earlier, vec![parent(2), lost]),
        step(true, Unknown, vec![parent(1), parent(4), open]),
        step(false, Later, vec![parent(6)]), step(true, Earlier, vec![parent(7)]),
    ]).unwrap();
    assert!(batch.receipts().iter().map(|r| &r.decision).eq([
        Decision(MissingResult, vec![]), Decision(MissingDecision, vec![]),
        Decision(Dependent, vec![0, 2]), Decision(MissingBaseline, vec![0]),
        Decision(MissingDecision, vec![]),
    ].iter()));
    assert_eq!(batch.requests().count(), 0);
    let state = log.owner().state(0).unwrap().clone();
    drop(log);
    let (restored, _) = journal::recover_from_snapshot(
        io::Cursor::new(bytes), ID, Gate, io::Cursor::new(snapshot), &pin, batch.head(),
    ).unwrap();
    assert_eq!(restored.state(0), Some(&state));
}

#[test]
fn parallel_cutovers_match_independent_replay_across_uneven_groups() {
    use precedence::{rollout::cutovers, Finding::*, Gate, Source, State, Step, Visibility::*};
    let steps: Vec<_> = (0..158).map(|i: u32| Step {
        supported: i % 23 != 0,
        selected: i % 5 != 0,
        visibility: if i % 3 == 0 { Later } else if i % 7 == 0 { Unknown } else { Earlier },
        sources: vec![Source(i.checked_sub(1).filter(|_| i % 4 != 0), i % 17 == 0, i % 19 == 0),
                      Source(i.checked_sub(13).filter(|_| i % 6 == 0), false, false)],
    }).collect();
    let labels: Vec<_> = (0..steps.len()).map(|i| [i % 3 == 1, i % 7 == 2, i % 4 != 1]).collect();
    let cuts: Vec<_> = (0..151).filter(|i| i % 11 != 3).collect();
    let summaries = cutovers(&steps, &labels, 151, &cuts).unwrap();
    assert_eq!(summaries.len(), cuts.len());
    for (&start, s) in cuts.iter().zip(summaries) {
        let mut state = State::default();
        let mut counts = [0; 6];
        let (mut first, mut lost) = (None, None);
        for (i, row) in steps.iter().enumerate() {
            let single = Step {
                selected: row.selected && (start..151).contains(&i),
                sources: row.sources.clone(), ..*row
            };
            let at = At { run: 0, offset: i as u64 };
            let d = Gate.transition(&mut state, at, &single, &mut Vec::new()).0;
            let [allowed, protected, passed] = labels[i];
            if d == Changed {
                first.get_or_insert(i);
                counts[0] += 1;
                counts[1] += usize::from(!allowed);
            }
            counts[2] += usize::from(d == Dependent);
            counts[3] += usize::from(!matches!(d, Same | Changed | Dependent));
            if d != Same && protected {
                lost.get_or_insert(i);
                counts[4] += 1;
            }
            counts[5] += usize::from(passed && matches!(d, Changed | Dependent));
        }
        assert_eq!(counts, [s.direct, s.unexpected, s.dependent, s.unknown, s.lost, s.passes]);
        assert_eq!((first, lost), (s.first, s.first_lost));
    }
    for cuts in [&[0, 0][..], &[2, 1], &[151]] {
        assert!(cutovers(&steps, &labels, 151, cuts).is_none());
    }
    assert!(cutovers(&steps, &labels[1..], 151, &[]).is_none());
}

#[test]
fn sparse_branches_copy_only_touched_slots_and_detach_without_recloning_them() {
    use std::{cell::Cell, rc::Rc};

    #[derive(Default)]
    struct Slot(u64, Rc<Cell<usize>>);
    impl Clone for Slot {
        fn clone(&self) -> Self {
            self.1.set(self.1.get() + 1);
            Self(self.0, self.1.clone())
        }
    }

    #[derive(Clone)]
    struct Add;
    impl Rule for Add {
        type Input = u64;
        type State = Slot;
        type Decision = u64;
        type Effect = At;

        fn transition(&self, state: &mut Slot, at: At, value: &u64, out: &mut Vec<At>) -> u64 {
            state.0 += value;
            if *value > 0 { out.push(at); }
            state.0
        }
    }

    let input = |run, input| Event { run, input };
    let mut parent = Owner::new(Add, 4);
    parent.replay(0, &[input(2, 7)], |_, _, _| {}).unwrap();
    let clones = || (0..4).map(|i| parent.state(i).unwrap().1.get()).collect::<Vec<_>>();
    let mut first = parent.branch();
    let mut second = parent.branch();
    assert_eq!(first.next_offset(), 1);
    assert!(first.state(4).is_none());
    assert!(std::ptr::eq(first.state(2).unwrap(), parent.state(2).unwrap()));
    let invalid = [input(2, 5), input(4, 0)];
    assert_eq!(first.replay(2, &invalid, |_, _, _| panic!()),
               Err(ReplayError::Discontinuity { expected: 1, found: 2 }));
    assert_eq!(first.replay(1, &invalid, |_, _, _| panic!()),
               Err(ReplayError::UnknownRun(At { offset: 2, run: 4 })));
    assert_eq!(first.touched(), 0);
    assert_eq!(clones(), [0, 0, 0, 0]);
    let mut seen = Vec::new();
    first.replay(1, &[input(2, 5), input(0, 0), input(2, 1)], |at, decision, outputs| {
        seen.push((at.offset, decision, outputs.to_vec()));
    }).unwrap();
    assert_eq!(seen, [(1, 12, vec![At { run: 2, offset: 1 }]), (2, 0, vec![]),
                      (3, 13, vec![At { run: 2, offset: 3 }])]);
    assert_eq!(first.touched(), 2);
    assert_eq!(first.touched_states().map(|(i, a, b)| (i, a.0, b.0)).collect::<Vec<_>>(),
               [(0, 0, 0), (2, 7, 13)]);
    assert_eq!(clones(), [1, 0, 1, 0]);
    let mut detached = first.into_owner();
    assert_eq!(clones(), [1, 1, 1, 1]);
    assert_eq!(detached.next_offset(), 4);
    assert_eq!(detached.state(2).unwrap().0, 13);
    second.replay(1, &[input(2, 20)], |_, _, _| {}).unwrap();
    assert_eq!(second.state(2).unwrap().0, 27);
    assert_eq!(parent.state(2).unwrap().0, 7);
    parent.replay(1, &[input(2, 23)], |_, _, _| {}).unwrap();
    detached.replay(4, &[input(2, 1)], |_, _, _| {}).unwrap();
    assert_eq!(parent.state(2).unwrap().0, 30);
    assert_eq!(detached.state(2).unwrap().0, 14);
}

#[test]
fn branching_a_pinned_prefix_needs_no_clone_of_the_rule_or_its_scratch() {
    struct Fixed;
    impl Rule for Fixed {
        type Input = u32;
        type State = Vec<u32>;
        type Decision = usize;
        type Effect = u32;
        fn transition(
            &self, state: &mut Vec<u32>, _: At, count: &u32, out: &mut Vec<u32>,
        ) -> usize {
            assert!(out.is_empty());
            state.push(*count);
            out.extend(0..*count);
            state.len()
        }
    }

    let mut owner = Owner::new(Fixed, 2);
    owner.replay(0, &[Event { run: 1, input: 8192 }], |_, _, _| {}).unwrap();
    let mut branch = owner.branch();
    branch.replay(1, &[Event { run: 1, input: 1 }], |at, n, out| {
        assert_eq!(at.offset, 1);
        assert_eq!(n, 2);
        assert_eq!(out, [0]);
    }).unwrap();
    assert_eq!(branch.state(1).unwrap(), &[8192, 1]);
    assert_eq!(owner.state(1).unwrap(), &[8192]);
}

#[test]
fn sibling_comparison_includes_rerouted_events_and_refuses_unrelated_prefixes() {
    let mut owner = runner();
    owner.replay(0, &[poll(0, 0.5)], |_, _, _| {}).unwrap();
    let mut original = owner.branch();
    let mut edited = owner.branch();
    original.replay(1, &[poll(1, 0.5)], |_, _, _| {}).unwrap();
    assert_eq!(original.compare(&edited, |_, _, _| panic!()), Err(ComparisonError::DifferentOffset));
    edited.replay(1, &[poll(0, 2.)], |_, _, _| {}).unwrap();
    assert_eq!(original.compare(&runner().branch(), |_, _, _| panic!()), Err(ComparisonError::DifferentParent));
    let mut visited = Vec::new();
    original.compare(&edited, |slot, a, b| {
        visited.push(slot);
        assert_eq!(Some(a), original.state(slot));
        assert_eq!(Some(b), edited.state(slot));
        if slot == 0 {
            assert_eq!(Some(a), owner.state(slot));
        } else {
            assert_eq!(Some(b), owner.state(slot));
        }
    }).unwrap();
    assert_eq!(visited, [0, 1]);
    let mut same = Vec::new();
    original.compare(&original, |slot, a, b| {
        assert_eq!(a, b);
        same.push(slot);
    }).unwrap();
    assert_eq!(same, [1]);
}

#[test]
fn conditional_calls_share_exact_inputs_but_keep_admission_local() {
    use conditional::{Error, Occurrence, Plan, Request, Source::{Call, Fixed}};
    let request = |key, steps, observation| Occurrence {
        request: Some(Request { question: key, recorded: 8, parts: steps }),
        observation,
    };
    let plan = Plan::new([
        request("a", vec![(Call("x"), 7), (Call("x"), 7)], Some("shared")),
        request("b", vec![(Call("x"), 7)], Some("shared")),
        request("c", vec![(Call("x"), 7), (Call("y"), 5)], Some("hidden")),
        request("a", vec![(Fixed(0), 0)], Some("fixed")),
        request("a", vec![(Fixed(0), 1)], None),
        Occurrence { request: None, observation: Some("standalone") },
        Occurrence { request: None, observation: None },
    ]);
    assert_eq!(plan.questions(), ["a", "b", "c"]);
    assert_eq!(plan.arguments(), ["x", "y"]);
    assert_eq!(plan.observations(), ["shared", "hidden", "fixed", "standalone"]);
    assert_eq!(plan.positions().collect::<Vec<_>>(), [Some(0), Some(1), Some(2), Some(0), Some(0), None, None]);

    // Two interleaved attempts. The same measured value has two distinct
    // call encodings. The second attempt merges them but changes a parent.
    let one = plan.expand(&[("8", 8), ("8.0", 8), ("8", 8)]).unwrap();
    let two = plan.expand(&[("6", 6), ("8", 8), ("8", 8)]).unwrap();
    assert_eq!(one.questions(), [(0, 0), (1, 0), (0, 1)]);
    assert_eq!(one.parts(), [Call(0), Call(0), Call(1), Call(0), Call(2), Fixed(0), Fixed(0)]);
    assert_eq!(two.questions(), [(0, 0), (1, 0), (1, 1)]);
    let result = two.resolve(&[7, 7, 5]).unwrap();
    assert_eq!(result.changed, [true, false, false, true, true, false, false]);
    assert_eq!(result.questions, [0, 1, 3]);
    let result = one.resolve(&[6, 7, 5]).unwrap();
    assert_eq!(result.changed, [true, false, true, false, true, false, false]);
    assert_eq!(result.admitted, [None, Some(0), None, Some(2), None, Some(3), None]);
    assert_eq!(result.questions, [0, 2, 3]);

    let same = [("8", 8); 3];
    assert_eq!(plan.expand(&same[..2]).err(), Some(Error::FirstCount));
    assert_eq!(plan.expand(&[("8", 8), ("8", 7), ("8", 8)]).err(), Some(Error::InconsistentIdentity));
    assert_eq!(plan.expand(&same).unwrap().resolve(&[7]), Err(Error::SecondCount));
    assert_eq!(plan.expand(&same).unwrap().resolve(&[7, 5, 5]), Err(Error::SecondCount));
    assert_eq!(plan.expand(&same).unwrap().resolve(&[7, 5]).unwrap().questions, [0, 1, 2, 3]);
}

#[test]
fn interruptions_preserve_every_effect_or_end_at_the_torn_frame() {
    use journal::simulation::{sweep, Cut, Simulation};
    let schedule: Vec<_> = (1..=11).collect();
    for lanes in [1, 3, 4] {
        let outputs = sweep(&schedule, lanes, |i, &v| Ok(v - i)).unwrap();
        assert_eq!(outputs, vec![1; 11]);
        let err = sweep(&schedule, lanes, |i, _| match i {
            3 | 5 => Err(io::Error::other(format!("trial {i}"))),
            _ => Ok(()),
        }).unwrap_err();
        assert_eq!(err.to_string(), "trial 3");
    }
    let first = [turn(1, 2, 1), turn(2, 3, 2)];
    let next = [turn(2, 4, 1), turn(5, 6, 2), turn(7, 8, 2)];
    let open = |cut| Simulation::new(ID, Review).unwrap().submit(&first, cut).unwrap();
    let (base, original) = open(None);
    let start = base.bytes().len();
    let (control, expected) = base.submit(&next, None).unwrap();
    assert_eq!(expected.requests().count(), 2);
    for a in [None, Some(Cut::Before), Some(Cut::LostReply)] {
        for b in [None, Some(Cut::Before), Some(Cut::LostReply)] {
            let (sim, head) = open(a);
            assert!(head.requests().eq(original.requests()));
            let (sim, tail) = sim.restart().unwrap().submit(&next, b).unwrap();
            assert!(tail.requests().eq(expected.requests()));
            assert_eq!(tail.receipts()[0].decision, Outcome::Dependent(1));
            let sim = sim.restart().unwrap();
            assert_eq!(sim.bytes(), control.bytes());
            assert_eq!(sim.head(), control.head());
            assert_eq!(sim.owner().state(0), control.owner().state(0));
        }
    }
    let len = control.bytes().len() - start;
    for n in [1, 2, 3, 4, 5, len / 2, len - 65, len - 64, len - 1] {
        let error = open(None).0.submit(&next, Some(Cut::Inside(n))).err().unwrap();
        assert_eq!(error.kind(), io::ErrorKind::UnexpectedEof);
    }
    for n in [0, len, usize::MAX] {
        let error = open(None).0.submit(&next, Some(Cut::Inside(n))).err().unwrap();
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
    }
    let bad = [Event { run: 1, ..next[0] }];
    assert!(open(None).0.submit(&bad, Some(Cut::LostReply)).is_err());
}

#[test]
fn repeated_interruptions_preserve_earlier_reservations_and_absolute_checkpoint_positions() {
    use journal::simulation::{Checkpoint, Cut, Memory};
    use resources::ledger::{Decision::*, Input::*, Invalid, Ledger};
    let id = Identity { stream: "credits", revision: "ledger/v1", slots: 2 };
    let log = Journal::create(Memory::default(), id, Ledger { limit: 9 }).unwrap();
    let control = log.track_pending().unwrap();
    let at = |run, input| Event { run, input };
    let issues = [at(1, Reserve(5)), at(0, Reserve(2))];
    let first = [at(0, Settle { request: 1, charge: 3 }), at(1, Settle { request: 0, charge: 4 }),
                 at(1, Reserve(3))];
    let last = [at(1, Settle { request: 4, charge: 3 }), at(0, Settle { request: 1, charge: 1 })];
    let empty = Checkpoint::capture(&control).unwrap();
    let (control, _) = control.commit(0, &issues).unwrap();
    let base = Checkpoint::capture(&control).unwrap();
    let start = control.committed_bytes() as usize;
    let (control, decisions) = control.commit(2, &first).unwrap();
    assert_eq!(decisions, [Err(Invalid::Overdrawn), Ok(Settled), Ok(Admit)]);
    let middle = control.committed_bytes() as usize;
    let (control, _) = control.commit(5, &last).unwrap();
    let mut expected = Vec::new();
    let pin = control.snapshot(&mut expected).unwrap();
    let control = control.into_writer();
    let (replayed, _) = empty.start().unwrap().submit(&issues, Some(Cut::LostReply)).unwrap();
    assert_eq!(replayed.head(), base.head());
    for loss in [None, Some(Cut::LostReply), Some(Cut::Before)] {
        let trial = base.start().unwrap();
        let (trial, observed) = trial.submit(&first, loss).unwrap();
        assert_eq!(observed, decisions);
        let trial = trial.restart().unwrap();
        assert!(trial.slots().eq([0, 1]));
        let (old, reservation) = trial.requests(0).next().unwrap();
        assert_eq!((old.batch, old.offset, reservation.amount), (base.head().sha256.as_str(), 1, 2));
        assert_eq!(trial.requests(1).next().unwrap().0.offset, 4);
        let rotated = trial.checkpoint().unwrap();
        for (trial, begin) in [(rotated.start().unwrap(), middle), (trial, start)] {
            let (trial, _) = trial.submit(&last, Some(Cut::Before)).unwrap();
            let trial = trial.restart().unwrap();
            assert_eq!(trial.slots().len(), 0);
            assert_eq!(trial.suffix(), &control.bytes()[begin..]);
            assert_eq!(trial.head(), control.head());
            let mut actual = Vec::new();
            assert_eq!(trial.snapshot(&mut actual).unwrap(), pin);
            assert_eq!(actual, expected);
        }
    }
    for n in 1..middle - start {
        let error = base.start().unwrap().submit(&first, Some(Cut::Inside(n))).err().unwrap();
        assert_eq!(error.kind(), io::ErrorKind::UnexpectedEof);
    }
    assert_eq!(base.start().unwrap().slots().len(), 2);
}

#[test]
fn simulation_excludes_staged_exchanges_and_keeps_alternative_replies_separate() {
    use exchange::{Input::*, Plan, Request, State};
    use journal::{simulation::{Checkpoint, Cut}, Conditional};
    let id = Identity { stream: "witness", revision: "exchange/v1", slots: 1 };
    let rule = Plan { attempts: 1, rounds: 2, report: true };
    let mut writer = Conditional::new(id, rule).unwrap();
    let request = Request { attempt: 1, round: 1, subject: [8; 32] };
    let event = |input| [Event { run: 0, input }];
    writer.stage(0, &event(Start(request))).unwrap();
    let head = writer.proposal().unwrap().0.clone();
    writer.confirm(&head).unwrap();
    let reply = event(Finish(Some(request.subject)));
    writer.stage(1, &reply).unwrap();
    let base = Checkpoint::capture(&writer).unwrap();
    assert_eq!(base.head(), &head);
    let trial = base.start().unwrap();
    assert_eq!(trial.requests(0).next().unwrap().1, &request);
    let (failed, _) = trial.submit(&event(Finish(None)), Some(Cut::Before)).unwrap();
    assert_eq!(failed.owner().state(0), Some(&State::Complete));
    let (ok, _) = base.start().unwrap().submit(&reply, Some(Cut::LostReply)).unwrap();
    assert_eq!(ok.owner().state(0), Some(&State::Ready { attempt: 1, round: 2 }));
    assert_ne!(failed.head(), ok.head());
    assert_eq!(writer.proposal(), Some((ok.head(), ok.suffix())));
    assert_eq!(writer.head(), &head);
    assert_eq!(writer.slots().len(), 1);
}

#[test]
fn recovered_delivery_restores_only_missing_outputs_before_proposing_a_separate_ack() {
    use delivery::{Action, Error, Input, Inventory, Item, Plan};
    use journal::simulation::{Cut, Simulation};
    let items: Vec<_> = (0..5).map(|i| Item(format!("k{i}"), format!("d{i}"))).collect();
    let plan = Plan::new(4, items.clone()).unwrap();
    let issue = Input::Issue(items[..4].to_vec());
    assert_eq!(plan.proposal(0, None), Ok(Some(0..4)));
    assert_eq!(plan.proposal(1, None), Err(Error::UnexpectedBatch));
    let sim = Simulation::new(ID, plan.clone()).unwrap();
    let (sim, group) = sim.submit(&[Event { run: 0, input: issue }], Some(Cut::LostReply)).unwrap();
    let sim = sim.restart().unwrap();
    assert_eq!(group.requests().count(), 4);
    for visible in 0..16 {
        let (mut found, mut missing) = (Inventory::new(), Vec::new());
        for (i, item) in items[..4].iter().enumerate() {
            if visible >> i & 1 == 0 {
                missing.push(item);
            } else {
                found.insert(item.0.clone(), item.1.clone());
            }
        }
        let next = sim.owner().next_action(0, &found).unwrap();
        if missing.is_empty() {
            assert_eq!(plan.proposal(1, Some(&found)), Ok(None));
            assert_eq!(next, Action::Propose(Input::Acknowledge(found.clone())));
        } else {
            assert_eq!(plan.proposal(1, Some(&found)), Err(Error::UnexpectedAcknowledgement));
            assert_eq!(next, Action::Missing(missing));
        }
        found.insert("k4".into(), "d4".into());
        assert_eq!(sim.owner().next_action(0, &found), Err(Error::UnsolicitedOutput));
    }
    let inventory: Inventory = items[..4].iter().map(|Item(k, v)| (k.clone(), v.clone())).collect();
    let ack = Event { run: 0, input: Input::Acknowledge(inventory.clone()) };
    let (sim, group) = sim.submit(&[ack], Some(Cut::Before)).unwrap();
    assert!(group.requests().next().is_none());
    assert_eq!(sim.owner().next_action(0, &Inventory::new()), Err(Error::MissingOrConflictingOutput));
    assert_eq!(sim.owner().next_action(0, &inventory), Ok(Action::Propose(Input::Issue(items[4..].to_vec()))));
    assert_eq!(plan.proposal(2, None), Ok(Some(4..5)));
    assert_eq!(plan.proposal(5, None), Err(Error::InvalidState));
}

#[test]
fn seeded_delivery_exercises_every_batch_and_retains_the_control() {
    use delivery::{experiment, Item, Plan};
    let items: Vec<_> = (0..65).map(|i| Item(format!("k{i}"), format!("d{i}"))).collect();
    let plan = Plan::new(64, items).unwrap();
    let a = experiment::run(&plan, 63, 42, 8).unwrap();
    let b = experiment::run(&plan, 64, u64::MAX, 1).unwrap();
    assert_eq!(a.head, b.head);
    assert_eq!(a.events, b.events);
    assert_eq!(a.head.next, 4);
    let id = Identity { stream: "review", revision: "delivery/v1", slots: 1 };
    let mut journal = journal::Conditional::new(id, plan.clone()).unwrap();
    let mut bytes = journal.header().to_vec();
    for (i, event) in a.events.iter().enumerate() {
        journal.stage(i as u64, std::slice::from_ref(event)).unwrap();
        let (head, frame) = journal.proposal().unwrap();
        let end = head.clone();
        bytes.extend_from_slice(frame);
        assert_eq!(journal.confirm(&end).unwrap(), [Ok(())]);
    }
    let pin = journal::sha256_hex(&bytes);
    assert!(experiment::against(&plan, 63, 42, 1, "another", &pin).is_err());
    let verified = experiment::against(&plan, 63, 42, 8, id.stream, &pin).unwrap();
    assert_eq!(&verified.head, journal.head());
    assert_ne!(verified.head, a.head);
    assert_eq!(verified.events, a.events);
    assert_eq!((a.interrupted, a.visible.len()), (1, 64));
    assert_eq!((b.interrupted, b.visible.len()), (3, 65));
    assert_eq!((a.duplicates, a.conflicts), (16, 8));
    assert_eq!(a.reused + a.missing, a.batches[0] * 64 + a.batches[1]);
    assert!(a.batches.iter().all(|&n| n > 0));
    assert!(a.absent > 0 && a.lost > 0 && a.lost + a.absent == 16);
    assert!(experiment::run(&plan, 65, 42, 1).is_err());
    assert!(experiment::run(&plan, 1, 42, usize::MAX).is_err());
}

#[test]
fn delivery_export_checks_both_commitments_and_ignores_an_unconfirmed_successor() {
    use delivery::{Input, Item, Plan};
    use journal::{sha256_hex, Conditional, Head};
    let id = Identity { stream: "example", revision: "delivery/v1", slots: 1 };
    let items = vec![Item("a".into(), "b".into()), Item("c".into(), "d".into())];
    let mut writer = Conditional::new(id, Plan::new(2, items.clone()).unwrap()).unwrap();
    let mut remote = Head { next: 0, sha256: sha256_hex(writer.header()) };
    let mut outputs = delivery::Inventory::new();
    let mut events = Vec::new();
    for input in [Input::Issue(items), Input::Acknowledge(
        [("a".to_owned(), "b".to_owned()), ("c".into(), "d".into())].into()
    )] {
        let event = Event { run: 0, input };
        writer.stage(remote.next, std::slice::from_ref(&event)).unwrap();
        assert_eq!(writer.delivery_events(id, &remote, &outputs).unwrap(), events);
        let (head, frame) = writer.proposal().unwrap();
        let successor = Head { next: head.next, sha256: sha256_hex(frame) };
        assert!(writer.delivery_events(id, &successor, &outputs).is_err());
        writer.confirm(&head.clone()).unwrap();
        assert!(writer.delivery_events(id, &remote, &outputs).is_err());
        remote = successor;
        events.push(event);
        outputs.insert("c".into(), "d".into());
        if remote.next == 2 {
            assert!(writer.delivery_events(id, &remote, &outputs).is_err());
            outputs.insert("a".into(), "b".into());
        }
        assert!(writer.delivery_events(Identity { stream: "different", ..id }, &remote, &outputs).is_err());
        assert!(writer.delivery_events(id, writer.head(), &outputs).is_err());
        assert_eq!(writer.delivery_events(id, &remote, &outputs).unwrap(), events);
    }
}

#[test]
fn repeated_delivery_interrupts_the_replacement_on_the_same_branch() {
    use delivery::{experiment, Item, Plan};
    let items = (0..81).map(|n| Item(format!("file{n}"), format!("bytes{n}"))).collect();
    let plan = Plan::new(16, items).unwrap();
    let one = experiment::run(&plan, 37, 42, 1).unwrap();
    let all = experiment::repeated(&plan, 37, 42, 10, None).unwrap();
    assert!(one.repair_cut.is_none());
    let mut repaired = one.visible.clone();
    repaired.insert("file38".into(), "bytes38".into());
    assert_eq!(all.repair_cut, Some(repaired));
    assert_eq!((all.head, all.events, all.visible), (one.head, one.events, one.visible));
    assert_eq!(all.interrupted, 5);
    assert_eq!(all.batches, [10; 6]);
    assert_eq!(all.reused + all.missing, 810);
    assert_eq!(all.absent + all.lost, 120);
    assert_eq!((all.conflicts, all.duplicates), (60, 120));
    let again = all.repairs.unwrap();
    assert_eq!(again.remaining + again.restored, all.missing);
    assert!(again.complete >= 10 && again.remaining > 0);
    assert!(experiment::repeated(&plan, 0, 42, 1, Some(("a", "bad"))).is_err());
}

#[test]
fn handoffs_bind_one_result_per_source_before_using_partial_clocks() {
    use precedence::handoffs::{check, Finding::*, Source, Use};
    let sources = [
        Source(Some(-1), Some(2)),
        Source(None, Some(2)),
        Source(Some(3), None),
        Source(Some(3), Some(2)),
    ];
    let uses = [
        Use(0, 7, Some(0), Some(0)),
        Use(0, 7, Some(0), Some(2)),
        Use(0, 7, Some(0), None),
        Use(0, 8, Some(0), Some(2)),
        Use(0, 7, Some(1), Some(2)),
        Use(1, 8, Some(0), Some(-1)),
        Use(2, 9, None, Some(2)),
        Use(3, 9, None, None),
    ];
    assert_eq!(check(&sources, &uses).unwrap(), [
        Early, Matched, Gap, Conflict, Conflict, Impossible, Impossible, Impossible,
    ]);
    assert_eq!(check(&sources[..3], &uses), Err(dependencies::Error::Unknown(3)));
}

#[test]
fn indexed_edits_match_every_decision_request_and_state_on_interleaved_slots() {
    // Sample replies are bound to partition offsets. Renumbering one slot
    // or applying a replacement to the wrong poll would change these.
    let tape = [
        poll(0, 2.0), poll(1, 3.0), sample(1, 1, None), sample(0, 0, Some(0.0)),
        poll(0, 4.0), poll(1, 6.0), sample(0, 4, Some(0.5)), sample(1, 5, None),
    ];
    for cut in 0..=tape.len() {
        let mut owner = runner();
        owner.replay(0, &tape[..cut], |_, _, _| {}).unwrap();
        let first = cut as u64;
        let index = owner.index(first, &tape[cut..]).unwrap();
        assert!(owner.index(first + 1, &[]).is_err());
        assert!(owner.index(first, &[poll(0, 1.0), poll(2, 1.0)]).is_err());
        for offset in 0..=tape.len() {
            let mut output = Vec::new();
            let replacement = Input::Poll(13.0);
            let changed = index.edit(offset as u64, &replacement, |at, decision, effects| {
                output.push((at, decision, effects.to_vec()));
            });
            if !(cut..tape.len()).contains(&offset) {
                assert!(changed.is_none() && output.is_empty());
                assert_eq!(index.work(offset as u64), None);
                continue;
            }
            let changed = changed.unwrap();
            let mut full = owner.fork();
            let mut events = tape;
            events[offset].input = replacement;
            let mut wanted = Vec::new();
            full.replay(first, &events[cut..], |at, decision, effects| {
                if at.offset >= offset as u64 && at.run == events[offset].run {
                    wanted.push((at, decision, effects.to_vec()));
                }
            }).unwrap();
            assert_eq!(output, wanted);
            assert_eq!(changed.run, events[offset].run);
            assert_eq!(Some(&changed.state), full.state(changed.run));
            assert_eq!(changed.replayed, events[cut..].iter().filter(|e| e.run == changed.run).count());
            assert_eq!(index.work(offset as u64), Some(changed.replayed));
        }
        assert_eq!(owner.next_offset(), first);
    }
}

#[test]
fn a_gap_allows_an_absent_predecessor_but_cannot_reassign_one() {
    use continuity::{gaps, Error, Invalid, Occurrence};
    let first = Occurrence {
        issuer: 0, receipt: 10, stream: 0, origin: None, position: 1, parent: None,
        resume: None, observed: Some(5), complete: true,
    };
    let other = Occurrence { stream: 1, issuer: 1, receipt: 11, observed: Some(6), ..first };
    let third = Occurrence {
        position: 3, issuer: 2, receipt: 12, resume: Some(5), parent: Some(20), ..first
    };
    let fourth = Occurrence { position: 4, issuer: 3, receipt: 13, parent: Some(12), ..third };
    assert_eq!(gaps(&[first, other, third, fourth]), Ok(vec![false, false, true, false]));
    for parent in [10, 11, 12] {
        let bad = Occurrence { parent: Some(parent), ..third };
        assert_eq!(gaps(&[first, other, bad]), Err(Error { offset: 2, reason: Invalid::Parent }));
    }
    for bad in [
        Occurrence { receipt: 20, ..other },
        Occurrence { position: 2, parent: Some(20), resume: Some(6), ..other },
    ] {
        assert_eq!(gaps(&[first, third, bad]), Err(Error { offset: 2, reason: Invalid::Parent }));
    }
    for (edit, reason) in [
        (Occurrence { issuer: 0, ..fourth }, Invalid::Issuer),
        (Occurrence { resume: Some(6), ..fourth }, Invalid::Owner),
        (Occurrence { position: 3, ..fourth }, Invalid::Position),
        (Occurrence { parent: None, ..fourth }, Invalid::Parent),
        (Occurrence { resume: Some(8), ..fourth }, Invalid::Resume),
    ] {
        assert_eq!(gaps(&[first, other, third, edit]), Err(Error { offset: 3, reason }));
    }
    let interrupted = Occurrence { complete: false, observed: None, ..third };
    assert_eq!(gaps(&[interrupted, fourth]), Ok(vec![true, false]));
}

#[test]
fn tentative_starts_never_replace_an_issuer_or_take_an_already_bound_position() {
    use continuity::{gaps, Error, Invalid, Log, Occurrence, Starts};
    let policy = Starts::RetryUnbound;
    let failed = Occurrence {
        issuer: 1, receipt: 11, stream: 0, origin: None, position: 1, parent: None,
        resume: None, observed: None, complete: false,
    };
    let retry = Occurrence { issuer: 2, receipt: 12, observed: Some(7), complete: true, ..failed };
    let next = Occurrence {
        issuer: 3, receipt: 13, position: 2, resume: Some(7), parent: Some(12), ..failed
    };
    let error = |offset, reason| Err(Error { offset, reason });
    let full = [failed, retry, next];
    assert_eq!(gaps(&full), error(1, Invalid::Position));
    assert_eq!(policy.gaps(&full, None), Ok(vec![false, true, false]));
    assert_eq!(policy.gaps(&[failed, next], None), error(1, Invalid::Parent));
    assert_eq!(policy.gaps(&[failed, retry, Occurrence { parent: Some(11), ..next }], None),
               error(2, Invalid::Parent));
    for (bad, reason) in [
        (Occurrence { issuer: 1, ..retry }, Invalid::Issuer),
        (Occurrence { receipt: 11, ..retry }, Invalid::Parent),
        (Occurrence { resume: Some(7), ..retry }, Invalid::Position),
        (Occurrence { parent: Some(11), ..retry }, Invalid::Position),
    ] {
        assert_eq!(policy.gaps(&[failed, bad], None), error(1, reason));
    }
    assert_eq!(policy.gaps(&[Occurrence { observed: Some(7), ..failed }, retry], None),
               error(1, Invalid::Position));
    let other = Occurrence { issuer: 4, receipt: 14, stream: 1, ..failed };
    let later = Occurrence { issuer: 5, receipt: 15, stream: 1, resume: Some(8), parent: Some(16), ..next };
    let visible = [failed, other, next, later];
    assert_eq!(policy.gaps(&visible, Some(&[0, 1, 2, 3])), error(2, Invalid::Parent));
    assert_eq!(policy.gaps(&visible, Some(&[0, 1, 3, 4])), error(3, Invalid::Parent));
    assert_eq!(policy.gaps(&visible, Some(&[0, 1, 4, 5])), Ok(vec![false, false, true, true]));
    assert_eq!(policy.gaps(&visible, Some(&[0, 2, 2, 3])), error(2, Invalid::Offset));
    assert_eq!(policy.gaps(&visible, Some(&[0, 2])), error(2, Invalid::Offset));
    let wrong = Occurrence { parent: next.parent, ..later };
    assert_eq!(policy.gaps(&[failed, other, next, wrong], Some(&[0, 1, 4, 5])), error(3, Invalid::Parent));

    let id = |n| [n as u8; 32];
    let rows = full.map(|r| (Occurrence {
        receipt: id(r.receipt), issuer: id(r.issuer), stream: id(r.stream), origin: r.origin.map(id), position: r.position,
        parent: r.parent.map(id), resume: r.resume.map(id), observed: r.observed.map(id), complete: r.complete,
    }, u64::from(!r.complete)));
    let mut log = Log::new(policy);
    assert_eq!(log.append(0, &rows[..1]), Ok(vec![false]));
    let root = log.index().root().unwrap();
    let mut bad = rows;
    bad[2].0.parent = Some(id(11));
    assert_eq!(log.append(1, &bad[1..]), error(2, Invalid::Parent));
    assert_eq!(log.index().root(), Ok(root));
    assert_eq!(log.append(1, &rows[1..]), Ok(vec![true, false]));
    assert_eq!(log.index().select(1, &[]).unwrap().positions, [0, 2]);
}

#[test]
fn a_refused_suffix_preserves_the_authenticated_cut_and_all_stream_claims() {
    use continuity::{Error, Invalid, Log, Occurrence};
    use evidence::{Index, Record};

    let a = Occurrence {
        receipt: [1; 32], issuer: [11; 32], stream: [21; 32], origin: None, position: 1,
        parent: None, resume: None, observed: Some([31; 32]), complete: true,
    };
    let b = Occurrence {
        receipt: [2; 32], issuer: [12; 32], stream: [22; 32], origin: None, position: 9,
        resume: Some([32; 32]), observed: None, complete: false, parent: Some([40; 32]),
    };
    let c = Occurrence {
        receipt: [3; 32], issuer: [13; 32], position: 2,
        parent: Some(a.receipt), resume: a.observed, ..a
    };
    let d = Occurrence {
        receipt: [4; 32], issuer: [14; 32], position: 4,
        parent: Some([41; 32]), resume: a.observed, ..a
    };
    let e = Occurrence {
        receipt: [5; 32], issuer: [15; 32], position: 5, parent: Some(d.receipt), ..d
    };
    let mut log = Log::default();
    assert_eq!(log.append(0, &[(a, 0), (b, 2)]), Ok(vec![false, true]));
    let old = log.index().root().unwrap();
    for offset in [1, 3, usize::MAX] {
        assert_eq!(log.append(offset, &[(c, 0)]), Err(Error { offset: 2, reason: Invalid::Offset }));
    }
    let tail = [(c, 0), (d, 3), (e, 4)];
    for (wrong, reason) in [
        (Occurrence { receipt: [40; 32], ..e }, Invalid::Parent),
        (Occurrence { receipt: [41; 32], ..e }, Invalid::Parent),
        (Occurrence { issuer: b.issuer, ..e }, Invalid::Issuer),
        (Occurrence { issuer: c.issuer, ..e }, Invalid::Issuer),
        (Occurrence { observed: b.resume, ..e }, Invalid::Owner),
        (Occurrence { position: 4, ..e }, Invalid::Position),
        (Occurrence { parent: Some(c.receipt), ..e }, Invalid::Parent),
        (Occurrence { resume: Some([99; 32]), ..e }, Invalid::Resume),
    ] {
        let mut bad = tail;
        bad[2].0 = wrong;
        assert_eq!(log.append(2, &bad), Err(Error { offset: 4, reason }));
        assert_eq!(log.index().root(), Ok(old));
    }
    assert_eq!(log.append(2, &tail), Ok(vec![false, true, false]));
    let full: Index = [(a, 0), (b, 2)].into_iter().chain(tail)
        .map(|(row, labels)| Record { labels, digest: row.receipt }).collect();
    assert_eq!(log.index().root(), full.root());
    assert_eq!(log.index().since(2, 2), full.since(2, 2));
    assert_eq!(log.index().since(2, 2).unwrap().positions, [3]);
    log.index().root().unwrap().verify_prefix(old, &log.index().consistency(2).unwrap()).unwrap();
}

#[test]
fn late_joins_share_one_slot_even_across_interleaved_histories() {
    use dependencies::Graph;
    let graph = Graph::new(&[vec![4], vec![], vec![], vec![1, 2], vec![], vec![3, 3], vec![]]).unwrap();
    assert_eq!(graph.components(), [0, 1, 1, 1, 0, 1, 2]);
    assert!(Graph::new(&[]).unwrap().components().is_empty());

    let mut interrupted = turn(30, 40, 1).input;
    interrupted.reply = None;
    let turns = [
        turn(1, 10, 1).input, turn(2, 20, 1).input, turn(3, 11, 1).input,
        turn(1, 20, 1).input, interrupted, turn(2, 10, 1).input,
        turn(3, 40, 1).input, turn(2, 20, 1).input,
    ];
    let losses = turns::survey(&turns).unwrap();
    assert_eq!(losses, [
        vec![0, 3, 5, 7], vec![1, 3, 5, 7], vec![2], vec![3, 7], vec![], vec![5, 7], vec![], vec![7],
    ]);
    assert!(turns::survey(&[turn(1, 2, 2).input]).is_none());
    assert!(turns::survey(&vec![turns[0]; 2049]).is_none());
}

#[test]
fn all_survey_edits_match_the_unpartitioned_rule_across_word_boundaries() {
    let mut tape: Vec<_> = (0..155).map(|i| turn(i % 17, (i % 13) + 17, 1)).collect();
    let turns: Vec<_> = tape.iter().map(|e| e.input).collect();
    for (i, row) in turns::survey(&turns).unwrap().iter().enumerate() {
        tape[i].input.requested[0] ^= 1;
        let mut expected = Vec::new();
        Owner::new(Review, 1).replay(0, &tape, |at, decision, effects| {
            if !matches!(decision, Outcome::Recorded(_)) {
                expected.push(at.offset as u32);
            }
            assert_eq!(!effects.is_empty(), at.offset == i as u64);
        }).unwrap();
        assert_eq!(row, &expected);
        tape[i].input.requested[0] ^= 1;
    }
}

#[test]
fn resume_matches_only_outstanding_committed_ids_across_slots_and_refusals() {
    use delivery::{Error, Input::*, Inventory, Item, Plan};
    use std::fs;
    let path = recovery_path("outstanding");
    let items: Vec<_> = (0..5).map(|i| Item(format!("k{i}"), format!("d{i}"))).collect();
    let plan = Plan::new(4, items.clone()).unwrap();
    let id = Identity { slots: 2, ..ID };
    let issue = |run| Event { run, input: Issue(items[..4].to_vec()) };
    let outputs = |n: usize| items[..n].iter().map(|Item(k, v)| (k.clone(), v.clone())).collect::<Inventory>();
    let ack = |run, n| Event { run, input: Acknowledge(outputs(n)) };
    let writer = Journal::create(Local::create(&path).unwrap(), id, plan.clone()).unwrap();
    let (writer, a) = writer.commit(0, &[issue(0), issue(0), issue(1)]).unwrap();
    let (writer, b) = writer.commit(3, &[ack(0, 2), ack(1, 4), issue(0)]).unwrap();
    let resume = |pin: &journal::Head| Journal::resume_pending(&path, id, plan.clone(), pin);
    assert!(resume(b.head()).is_err());
    drop(writer);
    assert!(resume(a.head()).is_err());
    let mut wrong = b.head().clone();
    wrong.sha256 = a.head().sha256.clone();
    assert!(resume(&wrong).is_err());
    let view = resume(b.head()).unwrap();
    assert!(resume(b.head()).is_err());
    assert!(view.slots().eq([0]));
    assert!(view.requests(0).eq(a.requests().take(4)));
    assert!(view.requests(1).next().is_none());
    assert_eq!(view.missing(2, &outputs(0)), Err(Error::InvalidState));
    assert_eq!(view.missing(1, &outputs(3)), Err(Error::MissingOrConflictingOutput));
    assert_eq!(view.missing(0, &outputs(5)), Err(Error::UnsolicitedOutput));
    let mut visible = outputs(3);
    visible.remove("k1");
    let missing = view.missing(0, &visible).unwrap();
    assert!(missing.iter().copied().eq(a.requests().take(4).skip(1).step_by(2)));
    visible.insert("k2".into(), "edited".into());
    assert_eq!(view.missing(0, &visible), Err(Error::MissingOrConflictingOutput));
    assert!(view.missing(0, &outputs(4)).unwrap().is_empty());
    assert!(view.slots().eq([0])); // Visibility alone cannot settle it.

    let next = Event { run: 0, input: Issue(items[4..].to_vec()) };
    let (writer, c) = view.into_writer().commit(6, &[ack(0, 4), next]).unwrap();
    drop(writer);
    let view = resume(c.head()).unwrap();
    assert!(view.missing(0, &outputs(4)).unwrap().into_iter().eq(c.requests()));
    assert_eq!(view.requests(0).next().unwrap().0.offset, 7);
    drop(view);
    let bytes = fs::read(&path).unwrap();
    fs::write(&path, &bytes[..bytes.len() - 1]).unwrap();
    assert!(resume(c.head()).is_err());
    fs::remove_file(path).unwrap();
}

#[test]
fn checkpoint_keeps_partial_deliveries_and_resolves_the_exact_successor() {
    use delivery::{Input::*, Inventory, Item, Plan};
    use std::{fs, io::Cursor};
    let path = recovery_path("pending-checkpoint");
    let id = Identity { slots: 2, ..ID };
    let items: Vec<_> = (0..5).map(|i| Item(format!("k{i}"), format!("d{i}"))).collect();
    let plan = Plan::new(4, items.clone()).unwrap();
    let outputs = |n: usize| items[..n].iter().map(|Item(k, v)| (k.clone(), v.clone())).collect::<Inventory>();
    let issue = |run| Event { run, input: Issue(items[..4].to_vec()) };
    let ack = |run, n| Event { run, input: Acknowledge(outputs(n)) };
    let writer = Journal::create(Local::create(&path).unwrap(), id, plan.clone()).unwrap();
    let (writer, _) = writer.track_pending().unwrap().commit(0, &[issue(1), issue(0)]).unwrap();
    let issued = writer.head().clone();
    assert!(writer.snapshot(&mut [0; 4][..]).is_err());
    let mut bytes = Vec::new();
    let pin = writer.snapshot(&mut bytes).unwrap();
    let writer = writer.into_writer();
    let mut plain = Vec::new();
    let plain_pin = writer.snapshot(&mut plain).unwrap();
    let (writer, last) = writer.commit(2, &[ack(0, 2), ack(1, 4), issue(0)]).unwrap();
    assert!(writer.track_pending().is_err());

    let open = |data, cut, head| Journal::resume_pending_from_snapshot(
        &path, id, plan.clone(), Cursor::new(data), cut, head,
    );
    assert!(open(&plain, &plain_pin, last.head()).is_err());
    assert!(Journal::resume_from_snapshot(&path, id, plan.clone(), Cursor::new(&bytes), &pin, last.head()).is_err());
    assert!(open(&bytes, &pin, &issued).is_err());
    let mut edited = bytes.clone();
    edited[pin.index_offset as usize - 2] ^= 1;
    assert!(open(&edited, &pin, last.head()).is_err());

    let next = [ack(0, 4), Event { run: 0, input: Issue(items[4..].to_vec()) }];
    let resolve = |attempt| Journal::resolve_pending_from_snapshot(
        &path, id, plan.clone(), Cursor::new(&bytes), &pin, last.head(), attempt,
    );
    let (view, absent) = resolve(&next).unwrap();
    assert!(absent.is_none());
    assert!(open(&bytes, &pin, last.head()).is_err());
    assert!(view.slots().eq([0]));
    let mut visible = outputs(3);
    visible.remove("k1");
    let missing = view.missing(0, &visible).unwrap();
    for ((key, value), i) in missing.iter().zip([1, 3]) {
        assert_eq!((key.batch, key.offset, key.ordinal, *value), (issued.sha256.as_str(), 1, i, &items[i]));
    }
    assert_eq!(missing.len(), 2);
    let (writer, decisions) = view.commit(5, &next).unwrap();
    let head = writer.head().clone();
    drop(writer);
    assert!(resolve(&next[..1]).is_err());
    let (view, found) = resolve(&next).unwrap();
    assert_eq!(found.unwrap(), decisions);
    assert_eq!(view.head(), &head);
    let (key, value) = view.requests(0).next().unwrap();
    assert_eq!((key.batch, key.offset, key.ordinal, value), (head.sha256.as_str(), 6, 0, &items[4]));
    let mut restored = Vec::new();
    let restored_pin = view.snapshot(&mut restored).unwrap();
    drop(view);
    let full = Journal::resume_pending(&path, id, plan, &head).unwrap();
    let mut audited = Vec::new();
    assert_eq!(full.snapshot(&mut audited).unwrap(), restored_pin);
    assert_eq!(audited, restored);
    drop(full);
    fs::remove_file(path).unwrap();
}

#[test]
fn tracking_rejects_overlap_before_persistence_and_lossy_effect_checkpoints() {
    #[derive(serde::Serialize)]
    struct Send;
    #[derive(PartialEq, serde::Serialize, serde::Deserialize)]
    struct Payload { #[serde(skip)] flag: bool }
    impl Rule for Send {
        type State = ();
        type Input = bool;
        type Decision = ();
        type Effect = Payload;
        fn transition(&self, _: &mut (), _: At, issue: &bool, effects: &mut Vec<Payload>) {
            if *issue {
                effects.push(Payload { flag: true });
            }
        }
    }
    impl journal::SingleFlight for Send {
        fn settles(issue: &bool, _: &()) -> bool { !issue }
    }
    let path = recovery_path("lossy-request");
    let fresh = Journal::create(Local::create(&path).unwrap(), ID, Send).unwrap().track_pending().unwrap();
    let mut empty = Vec::new();
    let cut = fresh.snapshot(&mut empty).unwrap();
    let event = |input| Event { run: 0, input };
    let initial = fresh.head().clone();
    assert!(fresh.commit(0, &[event(true), event(false), event(false)]).is_err());
    let view = Journal::resume_pending_from_snapshot(&path, ID, Send, io::Cursor::new(&empty), &cut, &initial).unwrap();
    let (view, _) = view.commit(0, &[event(true)]).unwrap();
    assert!(view.snapshot(Vec::new()).is_err());
    let head = view.head().clone();
    assert!(view.commit(1, &[event(true)]).is_err());
    let view = Journal::resume_pending_from_snapshot(&path, ID, Send, io::Cursor::new(&empty), &cut, &head).unwrap();
    assert!(view.requests(0).next().unwrap().1.flag);
    let (view, _) = view.commit(1, &[event(false)]).unwrap();
    view.snapshot(Vec::new()).unwrap();
    std::fs::remove_file(path).unwrap();
}

#[test]
fn refused_samples_leave_the_request_at_its_original_poll() {
    use journal::simulation::Simulation;
    let id = Identity { slots: 2, ..ID };
    let sim = Simulation::new(id, StepProgress::new(1.0, 20.0, 2.0).unwrap()).unwrap();
    let (sim, group) = sim.submit(&[poll(1, 3.0), poll(0, 2.0)], None).unwrap();
    let (sim, _) = sim.submit(&[sample(0, 1, None), sample(1, 1, None), poll(1, 4.0)], None).unwrap();
    let view = sim.restart_pending().unwrap();
    assert!(view.slots().eq([1]));
    assert!(view.requests(1).eq(group.requests().take(1)));
    let (sim, _) = view.into_writer().submit(&[sample(1, 0, None)], None).unwrap();
    assert_eq!(sim.restart_pending().unwrap().slots().len(), 0);
}

#[test]
fn an_inconsistent_single_flight_contract_cannot_erase_a_request() {
    use journal::{simulation::Simulation, SingleFlight};
    #[derive(Clone, serde::Serialize)]
    struct Broken;
    #[derive(serde::Serialize)]
    struct Message;
    impl Rule for Broken {
        type State = ();
        type Input = bool;
        type Decision = ();
        type Effect = Message;
        fn transition(&self, _: &mut (), _: At, issue: &bool, effects: &mut Vec<Message>) {
            if *issue {
                effects.push(Message);
            }
        }
    }
    impl SingleFlight for Broken {
        fn settles(issue: &bool, _: &()) -> bool { !issue }
    }
    let event = |input| Event { run: 0, input };
    let mut remote = journal::Conditional::new(ID, Broken).unwrap();
    for invalid in [vec![event(false)], vec![event(true), event(true)]] {
        assert!(remote.stage(0, &invalid).is_err());
        assert!(remote.proposal().is_none());
        assert_eq!(remote.head().next, 0);
        assert_eq!(remote.slots().len(), 0);
        let sim = Simulation::new(ID, Broken).unwrap().submit(&invalid, None).unwrap().0;
        assert!(sim.restart_pending().is_err());
    }
    let (sim, _) = Simulation::new(ID, Broken).unwrap().submit(&[event(true)], None).unwrap();
    assert_eq!(sim.restart_pending().unwrap().requests(0).count(), 1);
}

#[test]
fn inventory_accounts_for_both_sides_and_never_breaks_ties_in_input_order() {
    use bindings::{check, Record, Status::*};
    let row = |key: &str, owner: &str, value: Option<&str>| {
        Record(key.into(), owner.into(), value.map(str::to_owned))
    };
    let entry = |key| row(key, "one", Some("sha"));
    let expected = [
        entry("a"), entry("b"), entry("b"), entry("c"), entry("d"), entry("e"),
        entry("f"), row("g", "one", None), entry("h"), entry(""),
    ];
    let mut observed = [
        entry("i"), entry("b"), entry("a"), entry("c"), row("d", "two", Some("sha")),
        row("e", "one", Some("other")), row("f", "one", None), entry("g"), entry("c"), entry(""),
    ];
    let left = [Matched, Ambiguous, Ambiguous, Ambiguous, WrongSubject, Conflict, Unreadable,
                Unbound, Missing, Ambiguous];
    let mut right = [Unexpected, Ambiguous, Matched, Ambiguous, WrongSubject, Conflict,
                     Unreadable, Unbound, Ambiguous, Ambiguous];
    for _ in 0..observed.len() {
        let (a, b) = check(&expected, &observed);
        assert_eq!(a, left);
        assert_eq!(b, right);
        observed.rotate_left(1);
        right.rotate_left(1);
    }
}

#[test]
fn many_references_can_share_a_source_but_a_context_cannot_break_a_tie() {
    use bindings::{origins, Status::*};

    let a = Some((1, Some(11)));
    let b = Some((2, Some(12)));
    let c = Some((3, None));
    let references = [a, b, a, c, None, Some((1, None)), Some((1, Some(12))), Some((4, Some(11)))];
    for pair in [[b, Some((2, None))], [Some((2, None)), b], [b, b]] {
        let sources = [None, a, pair[0], c, pair[1]];
        assert_eq!(origins(&sources, &references), [
            Ok(1), Err(Ambiguous), Ok(1), Err(Unreadable), Err(Unbound),
            Err(Unreadable), Err(Conflict), Err(Missing),
        ]);
    }
}

#[test]
fn reverse_job_counts_match_forward_replay_across_joins_and_blocked_replies() {
    let g = dependencies::Graph::new(&[vec![1, 2], vec![3], vec![3], vec![], vec![]]).unwrap();
    assert_eq!(g.reach_counts([(0, true), (1, true), (0, false)]).unwrap(),
               [(2, 1), (3, 2), (2, 1), (3, 2), (0, 0)]);
    assert_eq!(g.reach_counts([(5, false)]), Err(dependencies::Error::Unknown(5)));

    let mut rows: Vec<_> = (0..197).map(|i| turn(i % 19, i % 13 + 19, 1).input).collect();
    rows[152].gap = true;
    rows[125].reply = None;
    let index = turns::Forks::new(rows).unwrap();
    let links: Vec<_> = (0..450).map(|i| (i % 197, i % 5 != 0)).collect();
    let counts = index.exposure(&links).unwrap();
    for (i, lost) in index.survey().unwrap().iter().enumerate() {
        let matched = links.iter().filter(|(j, _)| lost.contains(&(*j as u32)));
        assert_eq!(counts[i], (matched.clone().count(), matched.filter(|(_, tag)| *tag).count()));
    }
    assert_eq!(counts[125], (0, 0));
    assert_eq!(index.exposure(&[(197, true)]), None);
}

#[test]
fn an_external_cursor_exposes_only_exact_confirmed_records_and_retains_its_last_good_cut() {
    use journal::{sequence::{Mismatch, Sequence}, sha256_hex, Head};
    // The projection here is just a running sum, with no delivery or
    // workflow types. A full audit must never move the live cursor.
    let mut sequence = Sequence::new(b"numbers", 0);
    let start = sequence.end().clone();
    let one = format!("1/{}/2", start.sha256).into_bytes();
    sequence.push(one.clone(), 2);
    let middle = sequence.end().clone();
    let two = format!("2/{}/7", middle.sha256).into_bytes();
    sequence.push(two.clone(), 9);
    let tip = sequence.end().clone();
    let mut cursor = sequence.follow();
    let a = one.as_slice();
    let b = two.as_slice();
    assert_eq!(cursor.check([a, b], &tip.sha256), Ok(&9));
    assert_eq!(cursor.head(), &start);
    assert_eq!(cursor.preview(), Some(a));
    assert_eq!(cursor.accept([a, a]), Err(Mismatch::Position(2)));
    assert_eq!(cursor.state(), &0);
    assert_eq!(cursor.resolve(Some(a), [], &start, |s| *s == 0), Ok(false));
    assert_eq!(cursor.resolve(Some(b), [], &start, |_| true), Err(Mismatch::Position(1)));
    assert_eq!(cursor.resolve(None, [a], &middle, |_| true), Err(Mismatch::Position(1)));
    assert_eq!(cursor.resolve(Some(a), [b], &middle, |_| true), Err(Mismatch::Position(1)));
    assert_eq!(cursor.resolve(Some(a), [a, b], &tip, |_| true), Err(Mismatch::Position(2)));
    for wrong in [start.clone(), tip.clone(), Head { next: 1, sha256: sha256_hex(b"other") },
                  Head { next: 2, sha256: middle.sha256.clone() }] {
        assert_eq!(cursor.resolve(Some(a), [a], &wrong, |_| panic!()), Err(Mismatch::Head));
    }
    assert_eq!(cursor.resolve(Some(a), [a], &middle, |s| *s == 0), Err(Mismatch::Outputs));
    assert_eq!(cursor.state(), &0);
    assert_eq!(cursor.records().len(), 0);
    assert_eq!(cursor.resolve(Some(a), [a], &middle, |s| *s == 2), Ok(true));
    assert_eq!(cursor.resolve(None, [], &middle, |s| *s == 2), Ok(false));
    assert_eq!(cursor.head(), &middle);
    assert_eq!(cursor.accept([a]), Err(Mismatch::Position(2)));
    assert_eq!(cursor.records().collect::<Vec<_>>(), [a]);
    cursor.accept([b]).unwrap();
    assert_eq!(cursor.head(), &tip);
    assert_eq!(cursor.preview(), None);
    assert_eq!(cursor.resolve(Some(b), [], &tip, |_| true), Err(Mismatch::Position(3)));
    assert_eq!(cursor.records().collect::<Vec<_>>(), [a, b]);
    assert_eq!(cursor.check([a], &middle.sha256), Ok(&2));
    assert_eq!(cursor.state(), &9);
}

#[test]
fn an_uncertain_delivery_requires_both_a_fenced_position_and_matching_outputs() {
    use delivery::{chain::{Chain, Mismatch}, Inventory, Item, Plan};
    use journal::{sha256_hex, Head};
    let plan = Plan::new(3, vec![
        Item("z".into(), "1".into()), Item("a".into(), "2".into()), Item("b".into(), "3".into()),
    ]).unwrap();
    let mut chain = Chain::new(plan, b"header", |i, previous, _| {
        Some(format!("{i}/{previous}").into_bytes())
    }).unwrap();
    let issue = chain.propose(None).unwrap().to_vec();
    let first = Head { next: 1, sha256: sha256_hex(&issue) };
    let mut visible = Inventory::from([("a".to_owned(), "2".to_owned())]);
    let record = issue.as_slice();
    assert!(chain.missing(&visible).is_err());
    assert!(chain.pending().is_empty());
    assert_eq!(chain.resolve(Some(record), [record], &first, &visible), Ok(true));
    assert_eq!(chain.missing(&visible), Ok(vec![0, 2]));
    assert!(chain.propose(Some(&visible)).is_err());
    let all = Inventory::from_iter(chain.pending().iter().map(|Item(k, v)| (k.clone(), v.clone())));
    let ack = chain.propose(Some(&all)).unwrap().to_vec();
    let last = Head { next: 2, sha256: sha256_hex(&ack) };
    let record = ack.as_slice();
    assert_eq!(chain.resolve(Some(record), [record], &last, &visible), Err(Mismatch::Outputs));
    visible.insert("wrong".into(), "3".into());
    assert_eq!(chain.resolve(Some(record), [], &first, &visible), Err(Mismatch::Outputs));
    assert_eq!(chain.head(), &first);
    assert_eq!(chain.pending().len(), 3);
    assert_eq!(chain.resolve(Some(record), [], &first, &all), Ok(false));
    assert_eq!(chain.resolve(Some(record), [record], &last, &all), Ok(true));
    assert_eq!(chain.delivered().len(), 3);
    assert!(chain.pending().is_empty());
    assert!(chain.missing(&visible).is_err());
    assert!(chain.propose(None).is_err());
}

#[test]
fn a_prepared_delivery_checks_the_whole_prefix_against_its_original_cut() {
    use delivery::{chain::{Chain, Mismatch, Record}, Inventory, Item, Plan, Status::*};
    use journal::sha256_hex;
    let plan = Plan::new(2, vec![
        Item("z".into(), "1".into()), Item("a".into(), "2".into()), Item("b".into(), "3".into()),
    ]).unwrap();
    let mut rows = Vec::new();
    let chain = Chain::new(plan, b"start", |i, previous, record| {
        let body = match record {
            Record::Issue(range) => format!("issue {range:?}"),
            Record::Acknowledge(outputs) => format!("ack {outputs:?}"),
        };
        let row = format!("{i}/{previous}/{body}").into_bytes();
        rows.push(row.clone());
        Some(row)
    }).unwrap();
    assert_eq!(rows.len(), 4);
    let mut key = sha256_hex(b"start");
    for (i, row) in rows.iter().enumerate() {
        assert!(row.starts_with(format!("{}/{key}/", i + 1).as_bytes()));
        key = sha256_hex(row);
    }
    let mut outputs = Inventory::new();
    let check = |n: usize, head: &str, inventory: &Inventory| {
        chain.check(rows.iter().take(n).map(Vec::as_slice), head, inventory)
    };
    assert_eq!(check(0, &sha256_hex(b"start"), &outputs).unwrap(), [Unrequested; 3]);
    assert_eq!(check(1, &key, &outputs), Err(Mismatch::Head));
    outputs.insert("a".into(), "2".into());
    assert_eq!(check(1, &sha256_hex(&rows[0]), &outputs).unwrap(), [Pending, Visible, Unrequested]);
    assert_eq!(check(2, &sha256_hex(&rows[1]), &outputs), Err(Mismatch::Outputs));
    outputs.extend([("z".into(), "1".into()), ("b".into(), "3".into())]);
    assert_eq!(check(3, &sha256_hex(&rows[2]), &outputs).unwrap(), [Acknowledged, Acknowledged, Visible]);
    assert_eq!(check(4, &key, &outputs).unwrap(), [Acknowledged; 3]);
    rows[1].push(b' ');
    assert_eq!(chain.check(rows.iter().map(Vec::as_slice), &key, &outputs), Err(Mismatch::Position(2)));
}

#[test]
fn authenticated_frames_keep_the_original_request_through_refusals_and_replay() {
    use exchange::{Error, Input::*, Plan, Request, State::*};
    use journal::{Feed, Link};
    let plan = Plan { attempts: 2, rounds: 1, report: false };
    let start = || Feed::open(plan, 2, [0; 32]).unwrap();
    let link = |i: u8| Link { offset: u64::from(i), previous: [i - 1; 32], digest: [i; 32] };
    let request = Request { attempt: 1, round: 1, subject: [44; 32] };
    let event = |run, input| Event { run, input };
    let first = event(0, Start(request));
    assert!(Feed::open(plan, 0, [0; 32]).is_err());
    assert!(start().accept(link(1), event(2, Start(request))).is_err());
    assert!(start().accept(Link { previous: [9; 32], ..link(1) }, first).is_err());
    assert!(start().accept(Link { offset: 2, ..link(1) }, first).is_err());
    for _ in 0..2 {
        let (cursor, result) = start().accept(link(1), first).unwrap();
        assert_eq!(result, Ok(Pending(request)));
        let (cursor, _) = cursor.accept(link(2), event(1, Start(request))).unwrap();
        let (cursor, result) = cursor.accept(link(3), event(0, Finish(Some([9; 32])))).unwrap();
        assert_eq!(result, Err(Error::WrongSubject));
        assert_eq!(cursor.head().next, 4);
        assert!(cursor.slots().eq([0, 1]));
        for i in 0..2 {
            let (key, effect) = cursor.requests(i).next().unwrap();
            assert_eq!(*effect, request);
            assert_eq!(key.batch, digest_hex([1 + i as u8; 32]));
            assert_eq!((key.offset, key.ordinal), (u64::from(i + 1), 0));
        }
        let (cursor, _) = cursor.accept(link(4), event(1, Finish(None))).unwrap();
        assert!(cursor.slots().eq([0]));
        let (cursor, _) = cursor.accept(link(5), event(0, Finish(Some(request.subject)))).unwrap();
        assert_eq!(cursor.slots().len(), 0);
        assert!(cursor.accept(link(5), first).is_err());
    }
}

#[test]
fn exchange_obligations_cannot_be_reordered_or_satisfied_by_a_sibling_request() {
    use exchange::{Error, Input::*, Plan, Request, State::*};
    let plan = Plan { attempts: 2, rounds: 2, report: true };
    let ask = |attempt, round| Request { attempt, round, subject: [attempt as u8 + 10 * round as u8; 32] };
    let a = ask(1, 1);
    let b = ask(1, 2);
    let c = ask(2, 1);
    let initial = exchange::State::default();
    for malformed in [Plan { attempts: 0, ..plan }, Plan { rounds: 0, ..plan }] {
        assert_eq!(malformed.advance(initial, Start(a)), Err(Error::InvalidPosition));
    }
    let next = Ready { attempt: 2, round: 1 };
    let steps = [
        (Start(b), Err(Error::Order)),
        (Start(a), Ok(Pending(a))),
        (Finish(Some(b.subject)), Err(Error::WrongSubject)),
        (Start(a), Err(Error::Order)),
        (Finish(Some(a.subject)), Ok(Ready { attempt: 1, round: 2 })),
        (Report(1), Err(Error::Order)),
        (Start(b), Ok(Pending(b))),
        (Finish(Some(b.subject)), Ok(Confirm { attempt: 1 })),
        (Start(c), Err(Error::Order)),
        (Report(2), Err(Error::Order)),
        (Report(1), Ok(next)),
        (Start(c), Ok(Pending(c))),
        (Finish(None), Ok(Complete)),
        (Report(2), Err(Error::AlreadyComplete)),
    ];
    let events = steps.map(|(input, _)| Event { run: 0, input });
    let mut log = journal::simulation::Simulation::new(ID, plan).unwrap();
    for (i, event) in events.iter().enumerate() {
        let (writer, batch) = log.submit(std::slice::from_ref(event), None).unwrap();
        assert_eq!(batch.receipts()[0].decision, steps[i].1);
        let restored = writer.restart_pending().unwrap();
        let pending: Vec<_> = restored.requests(0).map(|(id, req)| (id.offset, *req)).collect();
        match i {
            1..=3 => assert_eq!(pending, [(1, a)]),
            6 => assert_eq!(pending, [(6, b)]),
            11 => assert_eq!(pending, [(11, c)]),
            _ => assert!(pending.is_empty()),
        }
        log = restored.into_writer();
    }
    let view = history(log.bytes(), ID, plan, log.head()).unwrap();
    assert_eq!(view.owner().state(0), Some(&Complete));
    let issued = view.groups().flat_map(|(_, batch)| batch.requests().map(|(id, r)| (id.offset, *r)));
    assert!(issued.eq([(1, a), (6, b), (11, c)]));
    let once = Plan { attempts: 1, rounds: 1, report: false };
    assert_eq!(once.advance(Pending(a), Finish(Some(a.subject))), Ok(Complete));
    assert_eq!(once.advance(Confirm { attempt: 1 }, Report(1)), Err(Error::InvalidPosition));
}

#[test]
fn policy_sweeps_keep_independent_coverage_and_never_borrow_a_changed_requests_signal() {
    use budget::sweep::{Counts, Error, Index, Proposal, Request, Row, Stage, Terms};
    use budget::Policy;

    let terms = |multiplier, threshold| Terms { budget: Policy { multiplier, floor: 1.0 }, threshold };
    let edit = |multiplier, threshold| Proposal {
        terms: terms(multiplier, threshold), protect: 0, allow: 1, keep: vec![],
    };
    let sample = |elapsed| Stage { explicit: None, before: 4.0, elapsed };
    let request = || Request {
        estimate: 1.0, explicit: None, ceiling: 5.0, before: 4.0,
        stages: vec![sample(Some(2.0)), sample(Some(4.0)), sample(Some(3.0)), sample(None),
                     Stage { explicit: Some(0.0), before: 0.0, elapsed: Some(1.0) }],
    };
    let row = |group, request, signal| Row { group, request, signal, passed: true, linked: Some(true) };
    let original = terms(4.0, 2.0);
    let data = vec![
        row(0, Some(request()), Some((2.0, false))), row(63, None, Some((1.5, false))),
        row(0, Some(request()), None), row(0, None, None),
    ];
    let index = Index::new(original, data).unwrap();
    let trials = [
        edit(4.0, 2.0), edit(4.0, 1.0), edit(2.0, 1.0),
        Proposal { keep: vec![0, 0, 2], ..edit(2.0, 1.0) },
        Proposal { protect: 1 << 63, ..edit(4.0, 1.0) }, edit(2.0, 1.0),
    ];
    let rows = index.sweep(&trials).unwrap();
    assert_eq!(rows[0], Counts { preserved: 2, unknown: 2, linked_open: 3, ..Counts::default() });
    assert_eq!(rows[1], Counts { intended: 1, unexpected: 1, unknown: 2, first: Some(0),
                                first_unexpected: Some(1), linked_changes: 2, linked_open: 2, ..Counts::default() });
    assert_eq!(rows[2], Counts { intended: 2, unknown: 2, first: Some(0), open: 2, changed_steps: 8,
                                crossings: 2, crossing_passes: 2, first_crossing: Some(0), linked_open: 4,
                                ..Counts::default() });
    assert_eq!(rows[3], Counts { preserved: 1, unknown: 3, linked_open: 3, ..Counts::default() });
    assert_eq!((rows[4].linked_changes, rows[4].unexpected), (1, 0));
    assert_eq!(rows[5], rows[2]);
    assert_eq!(index.sweep(&[edit(4.0, f64::NAN)]), Err(Error::Terms));
    assert_eq!(index.sweep(&[Proposal { keep: vec![4], ..edit(4.0, 2.0) }]), Err(Error::Position(4)));
    assert_eq!(index.sweep(&trials).unwrap(), rows);
    for bad in [row(64, None, None), row(0, None, Some((2.0, true))),
                row(0, Some(Request { before: 2.0, ..request() }), None),
                row(0, Some(Request { estimate: -0.0, ..request() }), None)] {
        assert!(matches!(Index::new(original, vec![bad]), Err(Error::Baseline(0))));
    }
}

#[test]
fn monotone_budget_windows_match_full_replay_at_every_tick() {
    use budget::{Policy, sweep::{Error, Index, Proposal, Request, Row, Stage, Terms, window::{Criterion, Grid}}};
    let terms = |multiplier| Terms { budget: Policy { multiplier, floor: 1.25 }, threshold: 2. };
    let row = |i: usize| {
        let estimate = (i % 19 + 1) as f64 / 7.;
        let explicit = (i % 11 == 0).then_some(5.25);
        let ceiling = 3. + (i % 13) as f64 / 3.;
        let before = explicit.unwrap_or((4. * estimate).max(1.25)).min(ceiling);
        let stages = [None, Some(0.), Some(2.), Some(3.75)].into_iter().enumerate().map(|(k, cap)| {
            let limit = before.min(cap.unwrap_or(before));
            let elapsed = match (i + k) % 5 {
                0 => None,
                1 => Some(limit),
                2 => Some(limit + 0.125),
                _ => Some(2.625),
            };
            Stage { explicit: cap, before: limit, elapsed }
        }).collect();
        let request = (i % 17 != 0).then_some(Request { estimate, explicit, ceiling, before, stages });
        Row { group: (i % 4) as u8, request, signal: None, passed: i % 3 == 0, linked: None }
    };
    let index = Index::new(terms(4.), (0..121).map(row).collect()).unwrap();
    let grid = Grid { first: 16, last: 64, scale: 16 };
    let targets: Vec<_> = (0..121).filter(|i| i % 3 == 1).collect();
    for protect in [0, 1, 10, u64::MAX] {
        let window = index.window(grid, protect, &targets, |_, _| Criterion::Crossing).unwrap();
        let mut initial = 0;
        for tick in grid.first..=grid.last {
            let proposal = Proposal { terms: terms(f64::from(tick) / 16.), protect, allow: !0, keep: vec![] };
            let mut actual = Vec::new();
            let mut i = 0;
            let counts = index.review(&proposal, |d| {
                for (k, (_, _, crossed)) in d.stages().enumerate() {
                    if crossed { actual.push((i, k)); }
                }
                i += 1;
            }).unwrap();
            let event = window.events.iter().rev().find(|e| e.tick <= tick).unwrap();
            assert_eq!((event.open, event.changed_steps), (counts.open, counts.changed_steps));
            let mut projected = Vec::new();
            for &(pos, ref parts) in &window.hits {
                for &(stage, last) in parts {
                    if tick <= last { projected.push((pos, stage)); }
                }
            }
            assert_eq!(actual, projected);
            let hits = targets.iter().filter(|&&id| actual.iter().any(|&(i, _)| id == i)).count();
            if tick == grid.first { initial = hits; }
            assert_eq!(initial, window.targets);
            assert_eq!(hits == initial, tick <= window.upper);
            assert_eq!(counts.crossing_passes == 0, tick >= window.lower);
        }
    }
    for bad in [Grid { scale: 0, ..grid }, Grid { last: 63, ..grid }, Grid { first: 65, ..grid }] {
        assert_eq!(index.window(bad, 0, &[], |_, _| unreachable!()), Err(Error::Terms));
    }
    for ids in [vec![0], vec![999], vec![1, 1]] {
        assert!(matches!(index.window(grid, 0, &ids, |_, _| unreachable!()), Err(Error::Position(_))));
    }
}

#[test]
fn a_window_can_cover_billions_of_choices_without_rounding_the_end_of_an_interval() {
    use budget::{Policy, sweep::{Error, Index, Request, Row, Stage, Terms, window::{Criterion, Grid}}};
    let terms = Terms { budget: Policy { multiplier: 4., floor: 1. }, threshold: 2. };
    let grid = Grid { first: 1, last: 4_000_000_000, scale: 1_000_000_000 };
    let request = Request { estimate: 1., explicit: None, ceiling: 10., before: 4.,
                            stages: (0..4).map(|_| Stage { explicit: None, before: 4., elapsed: None }).collect() };
    let row = Row { group: 63, request: Some(request), signal: None, passed: false, linked: None };
    let index = Index::new(terms, vec![row]).unwrap();
    let window = index.window(grid, 0, &[0], |_, stage| Criterion::Room {
        end: (stage != 2).then_some(3.), duration: [Some(0.), Some(1.), Some(2.), None][stage],
    }).unwrap();
    assert_eq!(window.hits, vec![(0, vec![(0, 2_999_999_999), (1, 2_000_000_000)])]);
    assert_eq!(window.upper, 2_999_999_999);
    assert_eq!((window.missing_clocks, window.missing_windows), (1, 1));
    assert_eq!(window.events.len(), 2);
    assert_eq!(index.window(grid, 0, &[], |_, _| Criterion::Room { end: Some(10.1), duration: None }),
               Err(Error::Baseline(0)));
}

#[test]
fn sparse_disclosure_covers_each_subset_and_authenticates_hidden_labels() {
    use evidence::{Error, Index, Record};
    let records: Vec<_> = (0..9u8).map(|i| Record { labels: 1 << i, digest: [i; 32] }).collect();
    let mut index = Index::default();
    assert_eq!(index.root(), Err(Error::Empty));
    assert!(index.select(0, &[]).is_err());
    for (i, record) in records.iter().enumerate() {
        index.push(*record);
        let root = index.root().unwrap();
        assert_eq!(root.count, i as u64 + 1);
        if i == 4 {
            // Independent canonical byte vector from Python hashlib.
            let hex: String = root.node.digest.iter().map(|b| format!("{b:02x}")).collect();
            assert_eq!(hex, "84ff570f3b8e38519eb6307060b68d99d41d8c4a92e0dce6c8df9c6b39de109a");
        }
        for mask in 0..(1u64 << root.count) {
            let selection = index.select(mask, &[]).unwrap();
            let positions: Vec<_> = (0..root.count).filter(|p| mask & (1 << p) != 0).collect();
            assert_eq!(selection.positions, positions);
            let shown: Vec<_> = positions.iter().map(|&p| (p, records[p as usize])).collect();
            let mut proof = selection.hidden;
            assert_eq!(index.select(0, &positions).unwrap().hidden, proof);
            assert_eq!(root.verify(&shown, &proof), Ok(root.node.labels & !mask));
            proof.push(root.node);
            assert_eq!(root.verify(&shown, &proof), Err(Error::Shape));
            proof.pop();
            if let Some(node) = proof.last_mut() {
                node.labels ^= 1;
                assert_eq!(root.verify(&shown, &proof), Err(Error::Mismatch));
                proof.pop();
                assert_eq!(root.verify(&shown, &proof), Err(Error::Shape));
            }
        }
    }
    let root = index.root().unwrap();
    for invalid in [&[9][..], &[u64::MAX], &[1, 1], &[1, 0]] {
        assert_eq!(index.select(1, invalid).unwrap_err(), Error::Position);
        let bad: Vec<_> = invalid.iter().map(|&p| (p, records[0])).collect();
        assert_eq!(root.verify(&bad, &[]), Err(Error::Position));
    }
    let chosen = index.select(3, &[1, 8]).unwrap();
    assert_eq!(chosen.positions, [0, 1, 8]);
    let mut shown = [(0, records[0]), (1, records[1]), (8, records[8])];
    shown[0].1.digest[0] ^= 1;
    assert_eq!(root.verify(&shown, &chosen.hidden), Err(Error::Mismatch));
    let huge = evidence::Root { count: u64::MAX, ..root };
    assert_eq!(huge.verify(&[(u64::MAX - 1, records[0])], &[]), Err(Error::Shape));
}

#[test]
fn partial_disclosures_compose_and_narrow_without_reading_hidden_rows() {
    use evidence::{Disclosure, Error, Index, Record};
    let records: Vec<_> = (0..7u8).map(|i| Record { labels: 1 << (i % 3), digest: [i; 32] }).collect();
    let index: Index = records.iter().copied().collect();
    let root = index.root().unwrap();
    let packet = |bits: u32| {
        let positions: Vec<u64> = (0..7).filter(|i| bits & (1 << i) != 0).collect();
        let proof = index.select(0, &positions).unwrap();
        let shown: Vec<_> = positions.iter().map(|&i| (i, records[i as usize])).collect();
        (shown, proof.hidden)
    };
    for a in 0..128 {
        let (left, proof) = packet(a);
        for b in [0, 1, 36, 85, 127 - a] {
            let (right, path) = packet(b);
            let mut view = Disclosure::new(root).unwrap();
            view.include(&left, &proof).unwrap();
            view.include(&right, &path).unwrap();
            view.include(&left, &proof).unwrap();
            for mask in 0..4 {
                let expected = index.select(mask, &[]).unwrap();
                let missing = |i: &u64| (a | b) & (1 << i) == 0;
                let n = expected.positions.iter().copied().filter(missing).count() as u64;
                let (lo, hi) = view.bounds(mask);
                assert!(lo <= n && n <= hi);
                match view.select(mask, &[]) {
                    Ok(actual) => assert_eq!(actual, expected),
                    Err(Error::Withheld { start, len }) => {
                        assert!(expected.positions.iter().any(|&i| (start..start + len).contains(&i)));
                        assert!((start..start + len).all(|i| missing(&i)));
                    }
                    _ => panic!("valid query"),
                }
                let first = index.first(mask).unwrap();
                assert_eq!(view.first(mask).ok(), (!first.positions.iter().any(missing)).then_some(first));
            }
            let ids: Vec<u64> = (0..7).filter(|i| (a | b) & (1 << i) != 0).collect();
            assert_eq!(view.select(0, &ids).unwrap(), index.select(0, &ids).unwrap());
            assert_eq!(view.select(0, &[6, 6]), Err(Error::Position));
        }
    }
}

#[test]
fn failed_disclosure_never_enlarges_a_verified_view() {
    use evidence::{Disclosure, Error, Index, Record};
    let row = Record { labels: 1 << 63, digest: [0; 32] };
    let index: Index = [row; 5].into_iter().collect();
    let root = index.root().unwrap();
    let mut view = Disclosure::new(root).unwrap();
    let first = index.first(row.labels).unwrap();
    view.include(&[(0, row)], &first.hidden).unwrap();
    let mut extra = index.select(0, &[0, 4]).unwrap().hidden;
    extra.push(root.node);
    assert_eq!(view.include(&[(0, row), (4, row)], &extra), Err(Error::Shape));
    extra.pop();
    extra[0].labels = 0;
    assert_eq!(view.include(&[(0, row), (4, row)], &extra), Err(Error::Mismatch));
    assert_eq!(view.bounds(row.labels), (3, 4));
    assert_eq!(view.select(0, &[4]), Err(Error::Withheld { start: 4, len: 1 }));
    assert_eq!(view.first(row.labels).unwrap(), first);
    assert!(Disclosure::new(evidence::Root { count: 0, ..root }).is_err());
    let huge = Disclosure::new(evidence::Root { count: u64::MAX, ..root }).unwrap();
    assert_eq!(huge.bounds(row.labels), (1, u64::MAX));
    assert_eq!(huge.first(row.labels), Err(Error::Withheld { start: 0, len: u64::MAX }));
}

#[test]
fn growing_evidence_preserves_every_earlier_cut_and_rejects_rewritten_prefixes() {
    use evidence::{Error, Index, Record};
    let mut index = Index::default();
    let mut roots = Vec::new();
    let mut fork = Index::default();
    for i in 0..129u8 {
        let record = Record { labels: 1 << (i % 64), digest: [i; 32] };
        index.push(record);
        fork.push(if i == 7 { Record { digest: [0; 32], ..record } } else { record });
        let root = index.root().unwrap();
        roots.push(root);
        assert_eq!(index.consistency(0), Err(Error::Position));
        assert_eq!(index.consistency(root.count + 1), Err(Error::Position));
        if root.count > 17 && ![31, 32, 33, 63, 64, 65, 127, 128, 129].contains(&root.count) {
            continue;
        }
        for &old in &roots {
            let proof = index.consistency(old.count).unwrap();
            assert!(proof.len() <= 9);
            root.verify_prefix(old, &proof).unwrap();
        }
    }
    let root = index.root().unwrap();
    let other = fork.root().unwrap();
    for old in roots {
        let mut proof = fork.consistency(old.count).unwrap();
        assert_eq!(other.verify_prefix(old, &proof).is_ok(), old.count <= 7);
        assert!(root.verify_prefix(old, &proof).is_err());
        proof.push(root.node);
        assert_eq!(root.verify_prefix(old, &proof), Err(Error::Shape));
    }
}

#[test]
fn revisions_decode_only_unequal_pairs_and_keep_unbound_attribution_in_scope() {
    use revisions::{Change::*, Observation, reconcile};
    use std::collections::BTreeMap;
    use std::cell::Cell;
    // Identity, observation, attribution, locator. The first and last
    // records are one-sided and never need projection.
    let a = (Some(1), true, 3, 4);
    let b = (None, true, 3, 4);
    let old: BTreeMap<_, _> = [(0, a), (2, b), (3, a), (4, a), (5, b), (6, b), (8, b)].into();
    let new: BTreeMap<_, _> = [
        (1, a), (2, (None, true, 3, 9)), (3, (Some(1), true, 2, 7)), (4, (Some(2), true, 3, 4)),
        (5, (None, true, 4, 4)), (6, b), (7, a), (8, a), (9, b),
    ].into();
    let visits = Cell::new(0);
    let kinds = reconcile(&old, &new, PartialEq::eq, |&(context, inputs, attribution, _)| {
        visits.set(visits.get() + 1);
        Ok::<_, ()>(Observation { context, inputs, attribution })
    }).unwrap();
    assert_eq!(visits.get(), 10);
    assert_eq!(kinds, [Absent, Added, References, References, Replaced, Revised, Identical, Added, Revised, Added]);
    let result = reconcile(&old, &new, PartialEq::eq, |_| Err::<Observation<(), (), ()>, _>("bad observation"));
    assert_eq!(result, Err("bad observation"));
}

mod occupancy_checks {
    use super::*;
    use resources::occupancy::{project, Active, Claim, Clocks, Error, Invalid, Ledger, Occupied, Record};

    fn claim(n: u64, active: &[u64], at: Option<i64>, end: i64) -> Claim {
        Claim { group: Some(7), own: Active(n, Some(1)),
                active: active.iter().map(|&id| Active(id, Some(1))).collect(),
                clocks: Clocks(at, at, Some(end)) }
    }

    #[test]
    fn a_missing_claim_cannot_erase_a_charge_or_reappear_after_release() {
        let mut state = resources::occupancy::State::default();
        let mut apply = |input| Ledger.transition(&mut state, At { offset: 0, run: 0 }, &input, &mut vec![]);
        assert_eq!(apply(claim(3, &[1], Some(-1), 0)),
                   Ok(Occupied { earliest: Some(-1), peers: vec![], missing: 1 }));
        let mut next = claim(4, &[1, 3], None, 3);
        next.active[0].1 = None;
        assert_eq!(apply(next).unwrap().peers, [3]);
        for (list, issue) in [
            (&[1, 1][..], Invalid::Membership), (&[2], Invalid::Reappeared(2)),
            (&[0], Invalid::Membership), (&[5], Invalid::Membership), (&[3, 1], Invalid::Membership),
        ] {
            assert_eq!(apply(claim(5, list, Some(3), 4)), Err(issue));
        }
        let mut changed = claim(5, &[1, 3, 4], None, 7);
        changed.active[0].1 = Some(2);
        assert_eq!(apply(changed), Err(Invalid::Changed(1)));
        let mut bad = claim(5, &[], None, 3);
        bad.group = None;
        assert_eq!(apply(bad), Err(Invalid::Identity));
        // All refusals leave the same previous membership intact.
        assert_eq!(apply(claim(5, &[1, 3, 4], None, 3)).unwrap().peers, [3, 4]);
        assert_eq!(apply(claim(6, &[], None, 2)), Err(Invalid::Clocks));
        assert_eq!(apply(claim(6, &[], None, 3)).unwrap().earliest, Some(3));
        assert_eq!(apply(claim(7, &[1], Some(4), 6)), Err(Invalid::Reappeared(1)));
    }

    #[test]
    fn a_released_finish_constrains_later_claims_across_a_restart_and_a_fork() {
        use journal::simulation::{Cut, Simulation};
        let id = Identity { stream: "slots", revision: "observed/v1", slots: 2 };
        let first = claim(1, &[], Some(0), 10);
        let mut second = claim(2, &[], None, 14);
        second.clocks.1 = Some(12);
        let third = claim(3, &[2], Some(5), 17);
        let rows = [
            Record::Claim(0, third.clone()), Record::Claim(0, first.clone()), Record::Claim(0, second.clone()),
        ];
        assert_eq!(project(&rows, 10), Err(Error(0, Invalid::Clocks)));
        let mut writer = Simulation::new(id, Ledger).unwrap();
        let tape = [Event { run: 0, input: first }, Event { run: 0, input: second }];
        writer = writer.submit(&tape, Some(Cut::LostReply)).unwrap().0.restart().unwrap();
        let mut fork = writer.owner().fork();
        let requests = [Event { run: 0, input: third.clone() }, Event { run: 1, input: third }];
        let (_, committed) = writer.submit(&requests, None).unwrap();
        assert_eq!(committed.receipts()[0].decision, Err(Invalid::Clocks));
        assert_eq!(committed.receipts()[1].decision.as_ref().unwrap().missing, 1);
        let tied = Event { run: 0, input: claim(3, &[2], Some(10), 17) };
        fork.replay(2, &[tied], |_, d, _| assert_eq!(d.unwrap().peers, [2])).unwrap();
        // A known start also survives an absent finish and release clock.
        let mut prior = claim(1, &[], None, 0);
        prior.clocks = Clocks(None, Some(6), None);
        assert_eq!(project(&[Record::Claim(0, prior), Record::Claim(0, claim(2, &[], Some(5), 9))], 0),
                   Err(Error(1, Invalid::Clocks)));
    }

    #[test]
    fn clock_bounds_are_strict_and_do_not_bind_a_claim_to_an_interval() {
        use Record::Interval;
        let interval = |group, a, s, f| Interval(Some(group), Clocks(Some(a), Some(s), Some(f)));
        let records = [
            interval(3, 5, 5, 7), interval(2, 5, 5, 6), interval(3, 0, 1, 7),
            interval(3, 5, 5, 9), interval(2, 5, 5, 8), interval(3, 2, 2, 5),
            interval(3, 3, 7, 7), Interval(None, Clocks::default()),
            Record::Claim(1, claim(2, &[1], Some(5), 6)), Record::Claim(1, claim(1, &[], Some(5), 7)),
        ];
        let projection = project(&records, 4).unwrap();
        assert_eq!(projection.order, [2, 5, 6, 0, 1, 3, 4, 9, 8, 7]);
        assert_eq!(projection.ties, [vec![0, 3], vec![1, 4]]);
        assert_eq!(projection.peers, [
            Some(vec![2]), Some(vec![]), Some(vec![]), Some(vec![2]), Some(vec![]),
            Some(vec![2]), Some(vec![]), None, Some(vec![9]), Some(vec![]),
        ]);
        assert_eq!(project(&records, 3), Err(Error(3, Invalid::TooLarge)));
        let repeated = [Record::Claim(1, claim(2, &[], None, 9)), Record::Claim(1, claim(2, &[], None, 5))];
        assert_eq!(project(&repeated, 0), Err(Error(1, Invalid::Sequence)));
    }
}

#[test]
fn only_the_last_message_survives_every_capture_cut_and_overflow() {
    use stream::{CaptureError, Decision, Recorder, Signal::*, Stream};
    let rule = Stream { resume: Some([1; 32]) };
    let final_id = [9; 32];
    let tape = [
        Bind([1; 32]), Start, Message([2; 32]), Begin([3; 32]), Message([4; 32]),
        End([3; 32]), Message(final_id), Complete,
    ];
    let close = Close { success: true, answer: Some(final_id) };
    assert!(matches!(Recorder::new(rule, 0), Err(CaptureError::EmptyLimit)));
    for cap in 1..=tape.len() + 1 {
        for cut in 0..=tape.len() {
            let mut writer = Recorder::new(rule, cap).unwrap();
            writer.append(0, &tape[..cut]).unwrap();
            let offset = cut as u64;
            assert_eq!(writer.append(offset + 1, &[Error]), Err(CaptureError::Offset));
            assert_eq!(writer.append(offset, &[Failed, close]), Err(CaptureError::CloseInBatch));
            assert_eq!(writer.next_offset(), offset);
            writer.append(offset, &tape[cut..]).unwrap();
            assert_eq!(writer.next_offset(), tape.len() as u64);
            let (projection, observed) = writer.finish(true, Some(final_id));
            let mut expected = tape[..cap.min(tape.len())].to_vec();
            if let Some(last) = expected.iter().rposition(|m| matches!(m, Message(_))) {
                let hidden = if cap < tape.len() { last + 1 } else { last };
                for item in &mut expected[..hidden] {
                    if matches!(item, Message(_)) {
                        *item = Activity;
                    }
                }
            }
            if cap < tape.len() {
                expected[cap - 1] = Invalid;
            }
            assert_eq!(projection, expected);
            let mut full = Owner::new(rule, 1);
            let events: Vec<_> = expected.into_iter().chain([close]).map(|input| Event { run: 0, input }).collect();
            let mut final_decision = Decision::Pending;
            full.replay(0, &events, |_, decision, _| final_decision = decision).unwrap();
            assert_eq!(observed, final_decision);
            assert_eq!(matches!(observed, Decision::Closed { reply: Some(_), .. }), cap >= tape.len());
        }
    }
}

#[test]
fn prerequisite_baseline_separates_support_from_declaration_and_checks_both_clocks() {
    use precedence::baseline::{project, Evidence, Gap, Observation, ResultKind::*, Use, Violation};
    let use_at = |id| Use(id, Evidence::Matched, vec![0]);
    let mut observations = [
        Observation(None, Success, Some(0), Some(1), Some(5), Some(10)),
        Observation(None, Success, Some(6), Some(7), None, None),
        Observation(None, Excluded, None, Some(6), None, None),
    ];
    let checks = [use_at(1), use_at(2), Use(1, Evidence::Incomplete, vec![0, 0])];
    let rows = project(&observations, &checks).unwrap().decisions;
    assert_eq!(rows[0].edges[0].provider, Some(0));
    assert_eq!(rows[0].edges[0].delay, Some(4));
    assert_eq!(rows[0].edges[0].visibility, precedence::Visibility::Later);
    assert_eq!(rows[1].gap, Some(Gap::Undated));
    assert_eq!(rows[1].edges[0].provider, None);
    assert!(rows[1].edges[0].declared);
    assert_eq!(rows[2].gap, Some(Gap::Incomplete));
    assert_eq!(rows[2].edges, [rows[0].edges[0]; 2]);

    for stamp in [4, 5] {
        observations[1].2 = Some(stamp);
        let row = &project(&observations, &checks).unwrap().decisions[0];
        assert_eq!(row.gap, Some(Gap::Witness));
        assert!(!row.edges[0].declared);
    }
    observations[1].2 = Some(6);
    for bad in [
        Observation(None, Success, Some(4), Some(1), Some(5), None),
        Observation(None, Success, Some(7), None, Some(5), None),
        Observation(None, Success, None, Some(6), Some(5), None),
        Observation(None, Success, None, None, Some(5), Some(4)),
    ] {
        observations[0] = bad;
        let rows = project(&observations, &checks).unwrap().decisions;
        assert_eq!(rows[0].violations, [if bad.5.is_some() {
            Violation::ProviderVisibility
        } else {
            Violation::ProviderClocks
        }]);
        assert!(!rows[1].edges[0].declared);
    }
    observations[0] = Observation(None, Success, None, None, Some(-2), Some(i64::MAX));
    observations[1].2 = Some(-1);
    assert_eq!(project(&observations, &checks), Err(dependencies::Error::TooLarge));
    assert_eq!(project(&[], &checks), Err(dependencies::Error::Unknown(1)));
}

#[test]
fn prerequisite_baseline_uses_only_unique_witnesses_even_on_overlapping_lines() {
    use precedence::baseline::{project, Evidence, Gap, Observation, ResultKind::*, Use};
    let mut observations = [
        Observation(Some(2), Success, None, None, Some(2), Some(8)),
        Observation(Some(2), Success, Some(8), Some(9), Some(10), None),
        Observation(Some(3), Excluded, None, None, None, None),
        Observation(None, Excluded, None, None, None, None),
        Observation(Some(3), Success, None, None, Some(11), None),
    ];
    let uses = [Use(1, Evidence::Matched, vec![0, 2, 3, 3])];
    for (kind, time, expected) in [
        (Success, Some(11), Some(0)), (Success, Some(8), None),
        (Unknown, Some(11), None), (Excluded, Some(1), Some(0)),
    ] {
        observations[4].1 = kind;
        observations[4].4 = time;
        let p = project(&observations, &uses).unwrap();
        assert_eq!(p.relevant, [0, 1, 2, 3, 4]);
        let row = &p.decisions[0];
        assert_eq!(row.gap, expected.is_none().then_some(Gap::Witness));
        for (i, (edge, provider)) in row.edges.iter().zip([Some(0), Some(0), expected, expected]).enumerate() {
            assert_eq!(edge.provider, provider);
            assert_eq!(edge.declared, i == 0);
            assert_eq!(edge.visibility, precedence::Visibility::Unknown);
            assert_eq!(edge.delay, provider.map(|_| 0));
        }
    }
}

#[test]
fn simultaneous_evidence_losses_match_one_branch_per_scenario() {
    use precedence::{rollout::{losses, Basis}, Finding, Gate, Source, State, Step, Visibility};
    // Observation 2 is the unique witness, but hiding either 1 or 3
    // also conceals a potential success. A loss under 4 matters only
    // to the later requests for 4, never to decision 4 itself.
    let parents = [None, Some(0), Some(0), Some(1), None, Some(4), None, None];
    let bases = [
        Basis(4, vec![0, 0]), Basis(6, vec![4, 4]), Basis(7, vec![6]),
    ];
    let step = |sources| Step { supported: true, selected: true, visibility: Visibility::Later, sources };
    let steps = [
        step(vec![Source(None, false, false)]),
        step(vec![Source(Some(0), false, false)]),
        step(vec![Source(Some(1), false, false), Source(None, true, false)]),
    ];
    let labels = [[false, false, true], [true, true, true], [true, true, false]];
    let cases: Vec<Vec<u32>> = (0..256).map(|mask| {
        (0..8).filter(|i| mask & (1 << i) != 0).collect()
    }).collect();
    let all = losses(&steps, &labels, &parents, &bases, &cases).unwrap();
    assert_eq!(all.len(), cases.len());
    for (lost, summary) in cases.iter().zip(all) {
        let mut state = State::default();
        let mut missing = 0;
        let mut counts = [0; 4];
        for (i, template) in steps.iter().enumerate() {
            let mut s = step(template.sources.clone());
            let required: &[u32] = match i {
                0 => &[0, 1, 2, 3, 4],
                1 => &[4, 5, 6],
                _ => &[6, 7],
            };
            s.supported = !required.iter().any(|id| lost.contains(id));
            missing += usize::from(!s.supported);
            let at = At { offset: i as u64, run: 0 };
            match Gate.transition(&mut state, at, &s, &mut Vec::new()).0 {
                Finding::Changed => counts[0] += 1,
                Finding::Dependent => counts[1] += 1,
                Finding::Same => counts[2] += 1,
                _ => counts[3] += 1,
            }
        }
        assert_eq!([summary.direct, summary.dependent, 0, summary.unknown], counts);
        assert_eq!(summary.missing, missing);
        assert_eq!(summary.first, (counts[0] > 0).then_some(0));
    }
    for invalid in [vec![vec![8]], vec![vec![0]; 4097]] {
        assert!(losses(&steps, &labels, &parents, &bases, &invalid).is_none());
    }
    let mut cycle = parents;
    cycle[0] = Some(3);
    assert!(losses(&steps, &labels, &cycle, &bases, &cases).is_none());
    assert!(losses(&steps, &labels, &parents, &bases[..2], &cases).is_none());
}

#[test]
fn detailed_budget_decisions_preserve_operand_identity_and_quarantine_contradictions() {
    use budget::sweep::{Error, Index, Outcome, Proposal, Request, Row, Stage, Terms};
    use budget::{Policy, Source};

    let terms = |multiplier| Terms { budget: Policy { multiplier, floor: 4.0 }, threshold: 2.0 };
    let request = || Request {
        estimate: 2., explicit: None, ceiling: 8., before: 8.,
        stages: vec![
            Stage { explicit: Some(4.), before: 4., elapsed: Some(5.) },
            Stage { explicit: None, before: 8., elapsed: Some(8.) },
        ],
    };
    let row = |request, signal| Row { group: 3, passed: true, linked: Some(true), request, signal };
    let data = vec![
        row(Some(request()), Some((2., false))),
        row(Some(request()), None),
        row(None, Some((2., true))),
        row(Some(Request { before: 5., ..request() }), Some((2., false))),
    ];
    let (index, bad) = Index::audit(terms(4.), data).unwrap();
    assert_eq!(bad, [2, 3]);
    let mut p = Proposal { terms: Terms { threshold: 1., ..terms(2.) }, protect: 0, allow: 8, keep: vec![1] };
    let mut observed = Vec::new();
    let got = index.review(&p, |d| {
        observed.push((d.outcome, d.limit, d.signal, d.open, d.stages().collect::<Vec<_>>()));
    }).unwrap();
    assert_eq!(observed, [
        (Outcome::Intended, Some((4., Source::Product)), None, true, vec![(4., true, false), (4., false, true)]),
        (Outcome::Unknown, Some((8., Source::Product)), None, false, vec![(4., true, false), (8., false, false)]),
        (Outcome::Unknown, None, None, false, vec![]),
        (Outcome::Unknown, None, None, false, vec![]),
    ]);
    let proposals = std::slice::from_ref(&p);
    let mut stages = Vec::new();
    let counts = index.sweep_stages(proposals, |i, row, stage, after| {
        stages.push((i, row, stage, after));
    }).unwrap();
    assert_eq!(stages, [(0, 0, 1, 4.)]);
    assert_eq!(counts, index.sweep(proposals).unwrap());
    assert_eq!(counts, [got]);
    let classify = |changed: &[u32], missing: &[u32]| (changed.to_vec(), missing.to_vec());
    let answers = index.sweep_requests(proposals, classify).unwrap();
    assert_eq!(answers[0].0, counts[0]);
    assert_eq!(answers[0].1, (vec![0], vec![2, 3]));
    p.terms.budget.multiplier = 4.;
    let answers = index.sweep_requests(std::slice::from_ref(&p), classify).unwrap();
    assert_eq!(answers[0].1, (vec![], vec![1, 2, 3]));
    let mut results = Vec::new();
    index.review(&p, |d| results.push((d.limit.is_some(), d.signal))).unwrap();
    assert_eq!(results, [(true, Some(true)), (false, None), (false, None), (false, None)]);
    p.keep.push(4);
    assert_eq!(index.review(&p, |_| panic!()), Err(Error::Position(4)));
}

#[test]
fn comparing_one_edit_keeps_original_batch_ids_and_the_pinned_snapshot_prefix() {
    let mut bytes = Vec::new();
    let mut snapshot = Vec::new();
    let log = Journal::create(Memory { bytes: &mut bytes, fail: false }, ID, Review).unwrap();
    let (log, _) = log.commit(0, &[turn(1, 2, 2)]).unwrap();
    let cut = log.snapshot(&mut snapshot).unwrap();
    let boundary = log.committed_bytes() as usize;
    let (log, first) = log.commit(1, &[turn(1, 3, 1), turn(4, 5, 2)]).unwrap();
    let (log, last) = log.commit(3, &[turn(6, 5, 1), turn(7, 3, 1)]).unwrap();
    drop(log);
    let full = history(&bytes[..], ID, Review, last.head()).unwrap();
    let tail = journal::history_from_tail(
        ID, Review, io::Cursor::new(&snapshot), &cut, &bytes[boundary..], last.head(),
    ).unwrap();
    let file = journal::history_from_snapshot(
        io::Cursor::new(bytes), ID, Review, io::Cursor::new(snapshot), &cut, last.head(),
    ).unwrap();
    assert_eq!(file.head(), tail.head());
    assert_eq!(file.owner().state(0), tail.owner().state(0));
    let edit = turn(4, 5, 1).input;
    let mut seen = Vec::new();
    let fork = tail.compare_edit(2, edit, |step| {
        let i = step.recorded.at.offset;
        assert_eq!(step.head, if i == 2 { first.head() } else { last.head() });
        assert_eq!(step.original == step.proposed, i != 2);
        assert!(step.effects.is_empty());
        seen.push((i, step.recorded.decision, step.decision));
    }).unwrap();
    let saved = Outcome::Recorded([7; 32]);
    assert_eq!(seen, [
        (2, Outcome::Fresh, saved), (3, Outcome::Dependent(2), saved),
        (4, Outcome::Dependent(0), Outcome::Dependent(0)),
    ]);
    let cold = full.compare_edit(2, edit, |_| {}).unwrap();
    assert_eq!(fork.state(0), cold.state(0));
    assert_ne!(fork.state(0), tail.owner().state(0));
    assert_eq!(full.owner().state(0), tail.owner().state(0));
    assert!(tail.groups().next().unwrap().1.requests().eq(first.requests()));
    for n in [0, 5, 6] {
        assert!(tail.compare_edit(n, edit, |_| panic!()).is_err());
    }
}

#[test]
fn coordinated_prompt_edits_keep_late_joins_together_and_do_not_reissue_blocked_requests() {
    let pin = [12; 32];
    let mut rows = vec![turn(9, 10, 1).input; 516];
    rows[0].reply = None;
    rows[256] = turn(0, 3, 1).input;
    rows[257] = turn(1, 4, 1).input;
    rows[258] = turn(2, 5, 1).input;
    rows[259] = turn(2, 5, 1).input;
    rows[511] = turn(0, 3, 1).input;
    rows[512] = turn(1, 3, 1).input; // joins edits 256 and 257
    rows[513] = turn(1, 4, 1).input;
    rows[514] = turn(6, 4, 1).input;
    rows[515] = turn(2, 5, 1).input;
    let forks = turns::Forks::new(rows.clone()).unwrap();
    let original = turns::trace(pin, &rows, None).unwrap();
    let edits = [(256, [2; 32]), (257, [3; 32]), (512, [4; 32]), (515, [1; 32])];
    let expected = [
        (256, Outcome::Fresh), (257, Outcome::Fresh), (511, Outcome::Dependent(256)),
        (512, Outcome::Dependent(256)), (513, Outcome::Dependent(256)), (514, Outcome::Dependent(256)),
    ];
    assert_eq!(forks.changes(&edits).unwrap(), expected);
    assert_eq!(forks.checked_changes(&edits).unwrap(), expected);
    for &(i, key) in &edits {
        rows[i as usize].requested = key;
    }
    let both = turns::trace_edits(pin, &rows, &[256, 257, 512, 515]).unwrap();
    assert_eq!(both.journal, original.journal);
    assert_eq!(both.head, original.head);
    assert_eq!(both.requests, [(256, digest_hex([2; 32])), (257, digest_hex([3; 32]))]);
    assert_eq!(both.receipts[515], original.receipts[515]);
    assert!(turns::Forks::new(rows.clone()).is_none());
    for bad in [&[256, 257][..], &[256, 257, 512, 512], &[256, 512, 257], &[256, 257, 512, 516]] {
        assert!(turns::trace_edits(pin, &rows, bad).is_err());
    }
    rows[512].requested = rows[512].before;
    let independent = turns::trace_edits(pin, &rows, &[256, 257]).unwrap();
    assert_eq!(independent.requests, both.requests);
    assert_eq!(independent.after_state, both.after_state);
    let changed: Vec<_> = independent.receipts.iter().zip(&both.receipts).enumerate()
        .filter_map(|(i, (a, b))| (a != b).then_some(i)).collect();
    assert_eq!(changed, [512]);
    assert!(forks.changes(&[(1, [2; 32]), edits[0]]).is_none());
    assert!(forks.changes(&[edits[1], edits[0]]).is_none());
    assert_eq!(forks.checked_changes(&edits).unwrap(), expected);
}

#[test]
fn turn_trace_binds_the_selection_and_tracks_a_prompt_across_a_batch_boundary() {
    let pin = [4; 32];
    let mut rows = vec![turn(0, 1, 1).input; 258];
    rows[255] = turn(2, 3, 1).input;
    rows[256] = turn(4, 3, 1).input;
    let base = turns::trace(pin, &rows, None).unwrap();
    assert_eq!(base.before_state, base.after_state);
    assert_eq!(base, turns::trace(pin, &rows, Some(255)).unwrap());
    assert_ne!(base.head, turns::trace([5; 32], &rows, None).unwrap().head);

    rows[255].requested = [2; 32];
    let fork = turns::trace(pin, &rows, Some(255)).unwrap();
    assert_eq!(fork.head, base.head);
    assert_eq!(fork.journal, base.journal);
    // A different edit starts from the checkpoint after the first group.
    let mut later = rows.clone();
    later[255].requested = later[255].before;
    later[256].requested = [3; 32];
    let last = turns::trace(pin, &later, Some(256)).unwrap();
    assert_eq!(last.journal, base.journal);
    assert_eq!(last.after_state, journal::sha256_hex(br#"{"3":256,"4":256}"#));
    assert_eq!(last.requests, [(256, digest_hex([3; 32]))]);
    assert_eq!(fork.before_state, base.before_state);
    assert_eq!(fork.after_state, journal::sha256_hex(br#"{"2":255,"3":255,"4":255}"#));
    assert_eq!(fork.requests, [(255, digest_hex([2; 32]))]);
    for (i, (before, after)) in fork.receipts.iter().enumerate() {
        assert_eq!(before, &base.receipts[i].0);
        assert_eq!(before != after, i == 255 || i == 256);
    }
    assert!(turns::trace(pin, &rows, None).is_err());
    assert!(turns::trace(pin, &rows, Some(256)).is_err());
    rows[255].gap = true;
    assert!(turns::trace(pin, &rows, Some(255)).is_err());
    rows[255].requested = rows[255].before;
    assert!(turns::trace(pin, &rows, Some(256)).is_err());
    assert!(turns::trace(pin, &rows, Some(rows.len())).is_err());
    assert!(turns::trace(pin, &[], None).is_err());
}

mod stall_comparison {
    use super::*;
    use timeout::comparison::{Arm, Change, Decision::*, Evidence, Gap, Sequence, Summary};
    use timeout::Reading;

    fn paired() -> Evidence {
        let live = Arm { samples: vec![], last: Some(6.), stopped: None, overran: false };
        let preview = Arm {
            samples: vec![Reading(2., None, 4), Reading(4., Some(0.), 4)],
            last: Some(4.), stopped: Some(Stop::Stalled), overran: true,
        };
        Evidence { window: Some(2.), live: Some(live), preview: Some((1., Some(preview))) }
    }

    #[test]
    fn complete_clocks_distinguish_an_earlier_stop_from_an_unmeasured_request() {
        let build = |e: Evidence, times| e.prepare_on(8., 12., Some(6.), 0., Some(times));
        let step = build(paired(), vec![0.25, 2., 3., 4., 6.]).unwrap();
        let decide = |n| Sequence::default().compare(0, &step, n).unwrap().unwrap();
        // A change below the preview threshold still requests exactly the
        // recorded samples. At equality the first request moves to poll 2.
        assert_eq!(decide(0.25), Measured { change: Change::Stop, samples: 2, stop: Some(3) });
        assert_eq!(decide(2.), Missing { samples: 0, poll: 2 });
        assert_eq!(decide(3.), Missing { samples: 1, poll: 4 });
        assert_eq!(decide(6.), Measured { change: Change::Same, samples: 0, stop: None });
        for threshold in [0.25, 2., 3.] {
            let mut sequence = Sequence::default();
            sequence.compare(5, &step, threshold).unwrap();
            assert_eq!(sequence.compare(6, &step, 6.), Ok(Some(Blocked(5))));
        }
        for bad in [vec![2., 6.], vec![1.5, 2., 4., 6.], vec![2., 4., 3., 6.],
                    vec![2., 4., f64::NAN, 6.], vec![2., 4., 5.9]] {
            assert!(build(paired(), bad).is_err());
        }
        let mut disputed = paired();
        disputed.live.as_mut().unwrap().overran = true;
        assert_eq!(build(disputed, vec![2., 4., 6.]).unwrap_err(), Invalid::DecisionMismatch);
    }

    #[test]
    fn repeated_times_keep_position_and_candidates_can_mix_both_observed_arms() {
        use timeout::{Timeline, Trace, Trial::*};
        let live = Trace {
            timeout: 3., last: Some(6.),
            samples: vec![Reading(4., Some(1.), 3), Reading(6., Some(1.), 3)],
        };
        let shadow = Trace {
            timeout: 0., last: Some(6.),
            samples: vec![Reading(1., None, 1), Reading(3., Some(1.), 3), Reading(5., Some(1.), 4)],
        };
        let times = vec![1., 2., 3., 4., 5., 6.];
        let (clock, states) = Timeline::verify(times.clone(), 12., 2., &[live, shadow]).unwrap();
        assert_eq!(states[0].stopped, Some(Stop::Stalled));
        assert_eq!(states[1].stopped, None);
        assert_eq!(clock.replay(2., 1.), Ok(Complete { samples: 2, stop: Some((3, Stop::Stalled)) }));
        assert_eq!(clock.replay(1., 1.), Ok(Missing { samples: 0, poll: 1 }));
        assert_eq!(clock.replay(4., 1.), Ok(Complete { samples: 2, stop: None }));
        assert_eq!(clock.replay(3., f64::NAN), Err(Invalid::BadLimits));
        let same = Trace { timeout: 0., last: Some(1.), samples: vec![
            Reading(1., None, 1), Reading(1., Some(0.), 2), Reading(1., Some(0.), 2),
        ] };
        let (clock, _) = Timeline::verify(vec![1.; 3], 12., 0., &[same.clone()]).unwrap();
        assert_eq!(clock.replay(0., 0.), Ok(Complete { samples: 3, stop: Some((2, Stop::Stalled)) }));
        assert_eq!(Timeline::verify(vec![1.; 4], 12., 0., &[same]).unwrap_err(), Invalid::AfterStop);
        let hard = Trace { timeout: 9., last: Some(2.), samples: Vec::new() };
        let (clock, _) = Timeline::verify(vec![1., 2.], 1., 1., &[hard]).unwrap();
        assert_eq!(clock.replay(1., 0.), Ok(Complete { samples: 0, stop: Some((1, Stop::Ceiling)) }));
    }

    #[test]
    fn reuse_ends_strictly_before_the_first_sample_and_only_blocks_one_sequence() {
        let step = paired().prepare(8., 12., Some(6.), 0.).unwrap();
        let mut summary = Summary::default();
        for (i, (after, expected)) in [
            (1., Matched(Change::Stop, false)),
            (2f64.next_down(), Matched(Change::Stop, true)),
            (2., Open(Gap::SkippedSample)),
            (1f64.next_down(), Open(Gap::EarlierPoll)),
            (4f64.next_up(), TooShort),
            (9., Open(Gap::LaterThreshold)),
        ].into_iter().enumerate() {
            let mut sequence = Sequence::default();
            assert_eq!(sequence.compare(0, &step, 8.), Ok(None));
            assert_eq!(sequence.compare(1, &step, after), Ok(Some(expected)));
            summary.observe(i as u32, expected);
            assert_eq!(sequence.compare(2, &step, f64::NAN), Err(Invalid::BadLimits));
            let next = if expected == TooShort { Matched(Change::Stop, false) } else { Blocked(1) };
            assert_eq!(sequence.compare(3, &step, 1.), Ok(Some(next)));
            summary.observe(i as u32, next);
        }
        assert_eq!(summary, Summary {
            changed_steps: 12, short: 1, stop: 3, open: 3, matched: 3, equivalent: 1, blocked: 5,
            first_stop: Some(0), first_open: Some(2), ..Summary::default()
        });
    }

    #[test]
    fn distinguish_missing_measurements_empty_clocks_and_a_hard_ceiling() {
        let check = |e: Evidence, wall| {
            let step = e.prepare(8., 10., wall, 0.001).unwrap();
            Sequence::default().compare(0, &step, 2.).unwrap().unwrap()
        };
        let mut e = Evidence::default();
        assert_eq!(check(e.clone(), None), Open(Gap::NoWindow));
        e.window = Some(8.);
        assert_eq!(check(e.clone(), None), Open(Gap::NoClock));
        assert_eq!(check(e.clone(), Some(9.998)), TooShort);
        assert_eq!(check(e.clone(), Some(9.999)), Open(Gap::NoPreview));
        e.preview = Some((1., None));
        assert_eq!(check(e.clone(), Some(15.)), Open(Gap::Incomplete));
        e.window = Some(8f64.next_up());
        assert_eq!(check(e.clone(), Some(15.)), TooShort);
        let arm = Arm { samples: vec![], last: None, stopped: None, overran: false };
        e.live = Some(arm.clone());
        assert_eq!(check(e.clone(), None), NoPoll);
        e.preview = Some((1., Some(arm)));
        assert_eq!(check(e, None), Matched(Change::Same, true));
    }

    #[test]
    fn never_compile_a_disputed_measurement_or_claim_into_coverage() {
        let mut e = paired();
        assert_eq!(e.clone().prepare(8., 12., Some(5.), 0.001).unwrap_err(), Invalid::BadTime);
        e.live.as_mut().unwrap().overran = true;
        assert_eq!(e.prepare(8., 12., None, 0.).unwrap_err(), Invalid::DecisionMismatch);
        let mut e = paired();
        e.live = None;
        assert_eq!(e.prepare(8., 12., None, 0.).unwrap_err(), Invalid::MissingSample);
        let mut e = paired();
        e.live = Some(Arm {
            samples: vec![Reading(4., Some(1.), 4)], last: Some(4.), overran: true, stopped: None,
        });
        assert_eq!(e.prepare(3., 12., None, 0.).unwrap_err(), Invalid::ConflictingSample);
    }
}

#[test]
fn first_difference_proofs_cover_the_prefix_on_both_sides_of_every_cut() {
    use evidence::{Boundary, Error, Index, Record};

    let records: Vec<_> = (0..35).map(|n| Record { digest: [n; 32], labels: n as u64 % 3 }).collect();
    let left: Index = records.iter().copied().collect();
    let a = left.root().unwrap();
    assert_eq!(left.common_prefix(&Index::default()), 0);
    for len in 1..=records.len() {
        for first in 0..=len {
            let mut changes = records[..len].to_vec();
            if first < len {
                changes[first].labels ^= 1;
            }
            if first + 1 < len {
                changes[len - 1].digest[0] ^= 1;
            }
            let right: Index = changes.iter().copied().collect();
            let b = right.root().unwrap();
            let pos = first as u64;
            assert_eq!(left.common_prefix(&right), pos);
            assert_eq!(right.common_prefix(&left), pos);
            let path = |index: &Index, k| {
                if k == index.count() { vec![] } else { index.select(0, &[k]).unwrap().hidden }
            };
            let mut x = path(&left, pos);
            let y = path(&right, pos);
            let old = Boundary { record: records.get(first).copied(), hidden: &x };
            let new = Boundary { record: changes.get(first).copied(), hidden: &y };
            assert_eq!(a.verify_boundary(b, pos, old, new), Ok(()));
            assert_eq!(b.verify_boundary(a, pos, new, old), Ok(()));
            if first < len {
                assert_eq!(a.verify_boundary(a, pos, old, old), Err(Error::Mismatch));
                assert!(a.verify_boundary(b, pos, old, Boundary::default()).is_err());
                // Matching suffixes and even an actual second difference
                // cannot establish that the prefix before them matched.
                let later = len as u64;
                assert!(a.verify_boundary(b, later, Boundary {
                    record: records.get(len).copied(), hidden: &path(&left, later),
                }, Boundary::default()).is_err());
            }
            x.push(a.node);
            assert!(a.verify_boundary(b, pos, Boundary {
                record: records.get(first).copied(), hidden: &x,
            }, new).is_err());
        }
    }
}

#[test]
fn earliest_label_checks_the_entire_prefix_but_allows_hidden_matches_in_the_suffix() {
    use evidence::{Error, Index, Record};
    let mut index = Index::default();
    let mut records = Vec::new();
    assert!(index.first(1).is_err());
    for i in 0..67u8 {
        let record = Record { labels: (1 << (i % 9)) | if i > 42 { 1 << 63 } else { 0 }, digest: [i; 32] };
        records.push(record);
        index.push(record);
        let root = index.root().unwrap();
        for mask in [0, 1, 7, 256, 1024, 1 << 63, u64::MAX] {
            let expected = records.iter().position(|r| r.labels & mask != 0);
            let proof = index.first(mask).unwrap();
            assert_eq!(proof.positions, expected.map(|n| n as u64).as_slice());
            let shown = expected.map(|n| (n as u64, records[n]));
            let omitted = records.iter().enumerate().filter(|(j, _)| Some(*j) != expected)
                .fold(0, |labels, (_, r)| labels | r.labels);
            assert_eq!(root.verify_first(mask, shown.as_slice(), &proof.hidden), Ok(omitted));
            if expected.is_some() {
                assert_eq!(root.verify_first(mask, &[], &[root.node]), Err(Error::Mismatch));
            }
        }
        // Each leaf is genuine, yet only one of them is the earliest.
        let path = index.select(0, &[i as u64]).unwrap();
        let actual = [(i as u64, record)];
        let accepted = root.verify_first(1, &actual, &path.hidden).is_ok();
        assert_eq!(accepted, i == 0);
        assert_eq!(root.verify_first(1, &[actual[0], actual[0]], &path.hidden), Err(Error::Shape));
    }
}

#[test]
fn observation_impact_separates_changed_inputs_from_lost_context_and_restarts_each_trial() {
    use dependencies::{Error, Graph, impact::{Counts, Output, State::*, Study}};

    // Input 0 supplies 1 and 2. The last observation also depends on
    // context 3 through a join. Input 4 is always missing.
    let graph = Graph::new(&[vec![], vec![0], vec![0], vec![], vec![], vec![2, 3]]).unwrap();
    let output = |primary, context, tagged| Output { primary, context, tagged };
    let outputs = [
        output(vec![1], vec![], true),
        output(vec![2, 4], vec![3], false),
        output(vec![], vec![3], true),
        output(vec![2], vec![5], false),
    ];
    let mut study = Study::new(&graph, &outputs, &[3], &[4]).unwrap();
    let result = study.trial([], []).unwrap();
    assert_eq!(result.states, [Available, Blocked, Blocked, Blocked]);
    assert_eq!(result.counts, Counts { tagged: 1, indirect: 3, context_only: 2, incomplete: 1 });
    let result = study.trial([0, 1], [1]).unwrap();
    assert_eq!(result.states, [Blocked; 4]);
    assert_eq!(result.counts, Counts { tagged: 2, indirect: 3, context_only: 1, incomplete: 2 });
    assert_eq!(result.vertices().collect::<Vec<_>>(), [
        (Blocked, false), (Blocked, true), (Blocked, false), (Blocked, false), (Unknown, false), (Blocked, false),
    ]);
    assert!(matches!(study.trial([1, 6], []), Err(Error::Unknown(6))));
    assert_eq!(study.trial([], [0]).unwrap().states, [Unknown, Blocked, Blocked, Blocked]);
    assert_eq!(study.trial([], []).unwrap().states[0], Available);
    assert!(matches!(Study::new(&graph, &[output(vec![], vec![6], false)], &[], &[]), Err(Error::Unknown(6))));
}

#[test]
fn detached_checkpoint_tracks_unsettled_requests_across_exact_nonseekable_suffixes() {
    use journal::Replica;
    use resources::ledger::{Input::*, Ledger};
    use std::io::{Cursor, Read};

    struct Slow<'a>(&'a [u8]);
    impl Read for Slow<'_> {
        fn read(&mut self, mut buf: &mut [u8]) -> io::Result<usize> {
            if buf.len() > 1 { buf = &mut buf[..1]; }
            self.0.read(buf)
        }
    }

    let id = Identity { stream: "balance", revision: "ledger/v1", slots: 2 };
    let rule = Ledger { limit: 9 };
    let at = |run, input| Event { run, input };
    let mut log = Vec::new();
    let writer = Journal::create(Memory { bytes: &mut log, fail: false }, id, rule).unwrap();
    let mut plain = Vec::new();
    let state_pin = writer.snapshot(&mut plain).unwrap();
    let start = writer.committed_bytes() as usize;
    let writer = writer.track_pending().unwrap();
    let mut empty = Vec::new();
    let initial = writer.snapshot(&mut empty).unwrap();
    let (writer, _) = writer.commit(0, &[at(1, Reserve(9)), at(0, Reserve(5))]).unwrap();
    let mut saved = Vec::new();
    let pin = writer.snapshot(&mut saved).unwrap();
    let cut = writer.head().clone();
    let first = writer.committed_bytes() as usize;
    let (writer, _) = writer.commit(2, &[at(0, Settle { request: 1, charge: 3 }), at(1, Reserve(2))]).unwrap();
    let second = writer.committed_bytes() as usize;
    let middle = writer.head().clone();
    let (writer, _) = writer.commit(4, &[at(0, Reserve(6))]).unwrap();
    let end = writer.head().clone();
    drop(writer);

    let verified = Replica::open(id, rule, Cursor::new(&empty), &initial, Slow(&log[start..]), &end).unwrap();
    let open = || Replica::open(id, rule, Cursor::new(&saved), &pin, io::empty(), &cut).unwrap();
    let view = open().advance(Slow(&log[first..second]), &middle).unwrap();
    assert!(view.slots().eq([1]));
    let view = view.advance(Slow(&log[second..]), &end).unwrap();
    assert_eq!(view.head(), &end);
    assert_eq!(view.owner().state(0).unwrap().spent, 3);
    for (run, amount, batch, offset) in [(0, 6, &end, 4), (1, 9, &cut, 0)] {
        assert!(view.requests(run).eq(verified.requests(run)));
        let (key, value) = view.requests(run).next().unwrap();
        assert_eq!((value.amount, key.batch, key.offset), (amount, batch.sha256.as_str(), offset));
    }
    let tail = &log[first..];
    for partial in 0..tail.len() {
        assert!(open().advance(&tail[..partial], &end).is_err());
    }
    assert!(open().advance(tail, &middle).is_err());
    assert!(open().advance(&log[second..], &end).is_err());
    assert!(open().advance(io::empty(), &middle).is_err());
    let wrong = journal::Head { next: end.next, sha256: cut.sha256.clone() };
    assert!(open().advance(tail, &wrong).is_err());
    let mut other = tail.to_vec();
    other[8] ^= 1;
    assert!(open().advance(other.as_slice(), &end).is_err());
    for (identity, config) in [(Identity { stream: "other", ..id }, rule),
                               (Identity { revision: "v2", ..id }, rule),
                               (Identity { slots: 1, ..id }, rule), (id, Ledger { limit: 8 })] {
        assert!(Replica::open(identity, config, Cursor::new(&saved), &pin, io::empty(), &cut).is_err());
    }
    assert!(Replica::open(id, rule, Cursor::new(&plain), &state_pin, &log[start..], &end).is_err());
    assert!(journal::history_from_tail(id, rule, Cursor::new(&saved), &pin, tail, &end).is_err());
    saved[0] ^= 1;
    assert!(Replica::open(id, rule, Cursor::new(&saved), &pin, tail, &end).is_err());
}

mod admission_index {
    use super::resources::{admissions::{compile, Budget, Charge, Error, Request, Snapshot},
                           occupancy::{Active, Claim, Clocks, Record}, Resources, PRESERVED, RATE, SIZE, SLOTS};

    fn request(snapshot: Option<Snapshot>) -> Option<Request> {
        Some(Request {
            slots: 5, eligible: true, reserve: false, labels: [true, false],
            budget: Some(Budget { limit: Charge(6.0, 60), requested: Charge(1.5, 10), snapshot }),
        })
    }

    fn claim(n: u64, active: &[(u64, u32)], own: u32) -> Record {
        Record::Claim(0, Claim {
            group: Some(1), clocks: Clocks(Some(n as i64), None, None), own: Active(n, Some(own)),
            active: active.iter().map(|&(k, index)| Active(k, Some(index))).collect(),
        })
    }

    #[test]
    fn one_admission_index_keeps_missing_charges_and_both_probes_in_order() {
        let charges = [Charge(1.5, 11), Charge(0.75, 6)];
        let records = [claim(3, &[(1, 0), (2, 1)], 0), claim(1, &[], 0)];
        let mut later = request(Some(Snapshot {
            floor: 8, probes: vec![(charges[0], Some(19)), (Charge(2.5, 20), Some(28))],
        })).unwrap();
        later.reserve = true;
        let mut earlier = request(Some(Snapshot { floor: 0, probes: vec![(charges[0], None)] })).unwrap();
        earlier.eligible = false;
        let mut requests = [Some(later), Some(earlier)];
        let (index, view) = compile(&records, &requests, &charges, false, 0.0, 1).unwrap();
        assert_eq!(view.order, [1, 0]);
        assert_eq!(view.peers[0], Some(vec![1]));
        assert_eq!(view.demand, [Some(((4, 4.75, 37), true)), Some(((1, 1.5, 11), false))]);
        let cap = Resources { slots: 3, rate: 4.5, size: 36 };
        let report = index.review(cap).unwrap();
        assert_eq!(report.decisions, [0, SLOTS | RATE | SIZE]);
        assert_eq!(report.summary.first, Some(1));
        assert_eq!(report.summary.changed, [1, 1, 0]);
        let (_, covered) = index.protect(0, &[cap]).unwrap();
        assert_eq!(index.review(covered[0].proposal).unwrap().decisions, [0, PRESERVED]);
        for i in [0, 1] {
            let snapshot = requests[0].as_mut().unwrap().budget.as_mut().unwrap().snapshot.as_mut().unwrap();
            let available = snapshot.probes[i].1.take().unwrap();
            snapshot.probes[i].1 = Some(available - 1);
            assert_eq!(compile(&records, &requests, &charges, false, 0.0, 1).err(), Some(Error::Floor(0)));
            let snapshot = requests[0].as_mut().unwrap().budget.as_mut().unwrap().snapshot.as_mut().unwrap();
            snapshot.probes[i].1 = Some(available);
        }
        requests[0].as_mut().unwrap().reserve = false;
        assert_eq!(compile(&records, &requests, &charges, false, 0.0, 1).err(), Some(Error::Charge(0)));
    }

    #[test]
    fn interval_rates_are_lower_bounds_and_depend_on_each_visible_source() {
        let at = |t| Record::Interval(Some(1), Clocks(Some(t), Some(t), Some(9)));
        let records = [at(5), at(1), at(5), Record::Interval(None, Clocks::default())];
        let mut requests = [request(None), request(None), request(None), None];
        let (index, view) = compile(&records, &requests, &[], false, 0.0, 2).unwrap();
        assert_eq!(view.order, [1, 0, 2, 3]);
        assert_eq!(view.demand[0], Some(((2, 2.5, 20), true)));
        assert_eq!(view.ties, [(vec![0, 2], (3, 3.0, 30), 1)]);
        let cap = Resources { slots: 2, rate: 3.0, size: 30 };
        let report = index.review(cap).unwrap();
        assert_eq!(report.decisions, [0; 4]);
        assert_eq!(report.ties, [(0, [1, 1, 0])]);
        requests[1].as_mut().unwrap().eligible = false;
        let (index, view) = compile(&records, &requests, &[], false, 0.0, 2).unwrap();
        assert_eq!(view.demand[0], Some(((2, 2.5, 20), false)));
        assert!(view.ties.is_empty());
        assert!(index.peaks(0).unwrap().is_none());
        for r in requests.iter_mut().flatten() {
            r.budget = None;
            r.eligible = true;
        }
        let (slots, _) = compile(&records, &requests, &[], true, 0.0, 2).unwrap();
        assert_eq!(slots.review(cap).unwrap().ties, report.ties);
        assert_eq!(compile(&records, &requests[..3], &[], true, 0.0, 2).err(), Some(Error::Shape));
    }

    #[test]
    fn ambiguous_totals_or_dangling_reservations_never_yield_a_gate() {
        let records = [claim(4, &[(1, 1), (2, 2)], 0)];
        let requests = [request(Some(Snapshot { floor: 0, probes: vec![(Charge(1.5, 10), None)] }))];
        let charges = [Charge(1.5, 10), Charge(0.1, 1), Charge(0.2, 1)];
        assert_eq!(compile(&records, &requests, &charges, false, 0.0, 0).err(), Some(Error::Precision));
        assert_eq!(compile(&records, &requests, &charges[..2], false, 0.0, 0).err(), Some(Error::Charge(0)));
        let overflow = [charges[0], Charge(1.0, u64::MAX), Charge(1.0, 1)];
        assert_eq!(compile(&records, &requests, &overflow, false, 0.0, 0).err(), Some(Error::Precision));
        let mut unmeasured = claim(2, &[], 0);
        if let Record::Claim(_, c) = &mut unmeasured { c.own.1 = None; }
        let more = [claim(3, &[(2, 1)], 0), unmeasured];
        let requests = [requests.into_iter().next().unwrap(), request(None)];
        assert_eq!(compile(&more, &requests, &charges, false, 0.0, 1).err(), Some(Error::Charge(0)));
    }
}

#[test]
fn a_sparse_reader_advances_over_ragged_cuts_without_reopening_the_prefix() {
    use evidence::{Disclosure, Error, Index, Record};
    let mut index = Index::default();
    let mut records = Vec::new();
    let mut known = Vec::new();
    let mut view = None;
    for n in [1u64, 3, 7, 8, 8, 14, 17, 29, 32, 33, 65, 73] {
        let old = index.count();
        for i in old..n {
            let r = Record { labels: 1 << (i % 4), digest: [i as u8; 32] };
            records.push(r);
            index.push(r);
        }
        let root = index.root().unwrap();
        let mask = 1 << (n % 4);
        let packet = if old == 0 {
            view = Some(Disclosure::new(root).unwrap());
            index.select(mask, &[]).unwrap()
        } else {
            assert_eq!(index.since(old, 0).unwrap().hidden, index.consistency(old).unwrap());
            index.since(old, mask).unwrap()
        };
        let shown: Vec<_> = packet.positions.iter().map(|&p| (p, records[p as usize])).collect();
        assert_eq!(packet.positions, (old..n).filter(|&i| records[i as usize].labels & mask != 0).collect::<Vec<_>>());
        let reader = view.as_mut().unwrap();
        if old == 0 {
            reader.include(&shown, &packet.hidden).unwrap();
        } else {
            let prior = reader.root();
            let before = reader.select(0, &known).unwrap();
            let mut extra = packet.hidden.clone();
            extra.push(root.node);
            assert_eq!(reader.advance(root, mask, &shown, &extra), Err(Error::Shape));
            extra.pop();
            extra[0].labels ^= 2;
            assert_eq!(reader.advance(root, mask, &shown, &extra), Err(Error::Mismatch));
            if !shown.is_empty() {
                let none = index.since(old, 0).unwrap();
                assert_eq!(reader.advance(root, mask, &[], &none.hidden), Err(Error::Mismatch));
                assert_eq!(reader.advance(root, 0, &shown, &packet.hidden), Err(Error::Position));
            }
            assert_eq!(reader.root(), prior);
            assert_eq!(reader.select(0, &known).unwrap(), before);
            reader.advance(root, mask, &shown, &packet.hidden).unwrap();
            if old != n {
                assert_eq!(reader.advance(prior, mask, &[], &[]), Err(Error::Position));
            }
        }
        known.extend(&packet.positions);
        assert_eq!(reader.select(0, &known).unwrap(), index.select(0, &known).unwrap());
        assert_eq!(reader.root(), root);
        for label in 1..16 {
            let whole = index.select(label, &[]).unwrap();
            let missing = whole.positions.iter().filter(|i| !known.contains(i)).count() as u64;
            let (low, high) = reader.bounds(label);
            assert!(low <= missing && missing <= high);
            assert_eq!(reader.select(label, &[]).ok(), (missing == 0).then_some(whole));
        }
    }
}

#[test]
fn a_valid_selection_from_a_different_history_cannot_replace_a_sparse_prefix() {
    use evidence::{Disclosure, Error, Index, Record};
    let r = Record { labels: 1, digest: [1; 32] };
    let prior: Index = [r; 3].into_iter().collect();
    let mut view = Disclosure::new(prior.root().unwrap()).unwrap();
    let mut changed = [r; 5];
    changed[2].digest[5] ^= 1;
    let later: Index = changed.into_iter().collect();
    let proof = later.since(3, 1).unwrap();
    assert_eq!(view.advance(later.root().unwrap(), 1, &[(3, r), (4, r)], &proof.hidden), Err(Error::Mismatch));
    assert_eq!(view.root(), prior.root().unwrap());
    assert_eq!(view.bounds(1), (1, 3));
    let valid: Index = [r; 5].into_iter().collect();
    view.advance(valid.root().unwrap(), 1, &[(3, r), (4, r)], &valid.since(3, 1).unwrap().hidden).unwrap();
    assert!(matches!(view.first(1), Err(Error::Withheld { .. })));
    let open = valid.select(0, &[0]).unwrap();
    view.include(&[(0, r)], &open.hidden).unwrap();
    assert_eq!(view.first(1).unwrap(), open);
}

#[test]
fn retained_projections_share_topology_but_isolate_output_order_gaps_and_reverse_causes() {
    use dependencies::{Error, Graph, impact::{Output, Projection, State::*}};
    use std::sync::Arc;
    let graph = Arc::new(Graph::new(&[vec![], vec![0], vec![0], vec![1, 2], vec![]]).unwrap());
    let question = || Output { primary: vec![1, 3], context: vec![4], tagged: false };
    let mut small = Projection::new(graph.clone(), vec![question()], &[], &[]).unwrap();
    let mut outputs: Vec<_> = (0..130).map(|_| question()).collect();
    outputs[64] = Output { primary: vec![], context: vec![], tagged: true };
    outputs[65] = Output { primary: vec![2], context: vec![], tagged: false };
    let mut wide = Projection::new(graph, outputs, &[], &[4]).unwrap();
    assert_eq!(wide.trial([1], []).unwrap().states[64..66], [Unknown, Available]);
    let mut seen = [vec![], vec![], vec![], vec![]];
    wide.consumers(&[4, 0, 1, 4], |i, n| { seen[i as usize].push(n); Ok(()) }).unwrap();
    assert_eq!(seen[0], (0..64).chain(66..130).collect::<Vec<_>>());
    assert_eq!(seen[1], (0..64).chain(65..130).collect::<Vec<_>>());
    assert_eq!(seen[0], seen[2]);
    assert_eq!(seen[0], seen[3]);
    assert_eq!(wide.consumers(&[0, 5], |_, _| panic!()), Err(Error::Unknown(5)));
    assert!(matches!(wide.trial([0, 5], []), Err(Error::Unknown(5))));
    assert_eq!(wide.trial([], []).unwrap().states[0], Unknown);
    assert_eq!(small.trial([], []).unwrap().states, [Available]);
    assert_eq!(small.trial([4], []).unwrap().states, [Blocked]);
    assert_eq!(wide.trial([0, 1], []).unwrap().counts.incomplete, 128);
}

#[test]
fn external_proposals_wait_for_their_own_confirmation_and_preserve_committed_requests() {
    use exchange::{Input::*, Plan, Request, State::*};
    use journal::{Feed, Link};
    let plan = Plan { attempts: 1, rounds: 1, report: false };
    let mut view = Feed::open(plan, 2, [0; 32]).unwrap();
    let first = Link { previous: [0; 32], offset: 1, digest: [1; 32] };
    let sibling = Link { digest: [9; 32], ..first };
    let request = Request { attempt: 1, round: 1, subject: [3; 32] };
    let start = Event { run: 1, input: Start(request) };
    let initial = view.head();
    assert!(view.stage(first, start, |_| false).is_err());
    assert_eq!(view.staged(), None);
    view.stage(first, start, Result::is_ok).unwrap();
    assert!(view.stage(sibling, start, Result::is_ok).is_err());
    assert!(view.confirm(sibling).is_err());
    assert!(view.cancel(sibling).is_err());
    assert_eq!(view.head(), initial);
    assert_eq!(view.slots().len(), 0);
    assert_eq!(view.owner().state(1), Some(&Ready { attempt: 1, round: 1 }));
    assert_eq!(view.staged(), Some(first));
    view.cancel(first).unwrap();
    assert!(view.confirm(first).is_err());
    view.stage(sibling, start, Result::is_ok).unwrap();
    assert_eq!(view.confirm(sibling).unwrap(), Ok(Pending(request)));
    assert!(view.confirm(sibling).is_err());
    let close = Link { previous: sibling.digest, offset: 2, digest: [2; 32] };
    let finish = Event { run: 1, input: Finish(Some(request.subject)) };
    assert!(view.stage(first, finish, |_| panic!()).is_err());
    assert!(view.stage(close, start, Result::is_ok).is_err());
    view.stage(close, finish, Result::is_ok).unwrap();
    assert!(view.confirm(Link { previous: first.digest, ..close }).is_err());
    let (id, item) = view.requests(1).next().unwrap();
    assert_eq!((id.batch, id.offset, id.ordinal, *item), (digest_hex(sibling.digest).as_str(), 1, 0, request));
    assert_eq!(view.confirm(close).unwrap(), Ok(Complete));
    assert_eq!(view.slots().len(), 0);
    assert_eq!(view.head().next, 3);
}

#[test]
fn tracked_file_resolution_folds_the_successor_once_under_the_original_lock() {
    use exchange::{Input::*, Plan, Request};
    let path = recovery_path("resolve-tracked");
    let plan = Plan { attempts: 2, rounds: 1, report: false };
    let start = |n| Event { run: 0, input: Start(Request { attempt: n, round: 1, subject: [n as u8; 32] }) };
    let finish = Event { run: 0, input: Finish(None) };
    let proposed = [finish, start(2)];
    let journal = Journal::create(Local::create(&path).unwrap(), ID, plan).unwrap();
    let (tracked, _) = journal.track_pending().unwrap().commit(0, &[start(1)]).unwrap();
    let previous = tracked.head().clone();
    let resolve = || Journal::resolve_pending(&path, ID, plan, &previous, &proposed);
    assert!(resolve().is_err());
    drop(tracked);
    let (tracked, found) = resolve().unwrap();
    assert!(found.is_none());
    assert_eq!(tracked.requests(0).next().unwrap().0.batch, previous.sha256);
    let (tracked, expected) = tracked.commit(1, &proposed).unwrap();
    let head = tracked.head().clone();
    drop(tracked);
    assert!(Journal::resolve_pending(&path, ID, plan, &previous, &[finish]).is_err());
    let (tracked, found) = resolve().unwrap();
    assert_eq!(found, Some(expected));
    let (id, request) = tracked.requests(0).next().unwrap();
    assert_eq!((id.batch, id.offset, request.attempt), (head.sha256.as_str(), 2, 2));
    assert!(resolve().is_err());
    drop(tracked.commit(3, &[finish]).unwrap());
    assert!(resolve().is_err());
    std::fs::remove_file(path).unwrap();
}

#[test]
fn one_selection_authenticates_every_edit_and_the_first_remaining_match() {
    use evidence::{Disclosure, Error, Index, Record};
    let base: Vec<_> = (0..11u8).map(|i| Record {
        labels: (i % 3) as u64, digest: [i; 32],
    }).collect();
    let index: Index = base.iter().copied().collect();
    let root = index.root().unwrap();
    let at = |positions: &[u64], rows: &[Record]| positions.iter().map(|&i| (i, rows[i as usize])).collect::<Vec<_>>();
    for positions in [vec![], vec![1], vec![1, 2, 3, 10], vec![0, 1, 4, 7, 10]] {
        let mut child = base.clone();
        for &i in &positions {
            child[i as usize] = Record { labels: 4 | i % 2 * 2, digest: [0xff; 32] };
        }
        let edits = at(&positions, &child);
        let rebuilt: Index = child.iter().copied().collect();
        for mask in [0, 1, 2, 3, 4, u64::MAX] {
            for first in [true, false] {
                let result = index.select_after(&edits, &[4, 3, 0], mask, first).unwrap();
                assert_eq!(result.root, rebuilt.root().unwrap());
                assert_eq!(result.totals, (0..3).map(|i| child.iter().map(|r| (r.labels >> i) & 1)
                    .sum::<u64>()).collect::<Vec<_>>());
                let matches = if first { rebuilt.first(mask) } else { rebuilt.select(mask, &[]) }.unwrap();
                assert_eq!(result.matches, matches.positions);
                let mut required = positions.clone();
                required.extend(matches.positions);
                required.sort_unstable();
                required.dedup();
                assert_eq!(result.proof, index.select(0, &required).unwrap());
                assert_eq!(result.proof, rebuilt.select(0, &required).unwrap());
                let mut view = Disclosure::new(root).unwrap();
                view.include(&at(&required, &base), &result.proof.hidden).unwrap();
                assert_eq!(view.select_after(&edits, &[4, 3, 0], mask, first), Ok(result));
                assert_eq!(view.root(), root);
                if let Some(missing) = required.pop() {
                    let mut partial = Disclosure::new(root).unwrap();
                    partial.include(&at(&required, &base), &index.select(0, &required).unwrap().hidden).unwrap();
                    assert!(matches!(partial.select_after(&edits, &[], mask, first),
                        Err(Error::Withheld { start, len }) if start <= missing && missing < start + len));
                }
            }
        }
    }
}

#[test]
fn sparse_revisions_match_rebuilding_every_subset_without_changing_the_parent() {
    use evidence::{Disclosure, Error, Index, Record};
    let original: Vec<_> = (0..7u8).map(|i| Record {
        labels: 1 << 63 | (i as u64 & 3), digest: [i; 32],
    }).collect();
    let totals = |rows: &[Record]| -> Vec<u64> {
        (0..64).map(|i| rows.iter().map(|r| (r.labels >> i) & 1).sum()).collect()
    };
    let parent: Index = original.iter().copied().collect();
    let root = parent.root().unwrap();
    let before = totals(&original);
    for subset in 0..128 {
        let positions: Vec<u64> = (0..7).filter(|i| subset & (1 << i) != 0).collect();
        let shown: Vec<_> = positions.iter().map(|&i| (i, original[i as usize])).collect();
        let proof = parent.select(0, &positions).unwrap();
        let mut view = Disclosure::new(root).unwrap();
        view.include(&shown, &proof.hidden).unwrap();
        let mut child = original.clone();
        let edits: Vec<_> = positions.iter().map(|&i| {
            let r = Record { labels: (i + 1) % 5, digest: [255; 32] };
            child[i as usize] = r;
            (i, r)
        }).collect();
        let expected = child.iter().copied().collect::<Index>().root().unwrap();
        assert_eq!(view.revise(&edits, &before).unwrap(), (expected, totals(&child)));
        assert_eq!(parent.revise(&edits, &before).unwrap(), (expected, totals(&child)));
        assert_eq!(view.revise(&edits, &[]).unwrap(), (expected, vec![]));
        if let Some(i) = (0..7).find(|i| !positions.contains(i)) {
            assert!(matches!(view.revise(&[(i, original[0])], &[]),
                Err(Error::Withheld { start, len }) if start <= i && i < start + len));
        }
        assert_eq!(view.root(), root);
        assert_eq!(view.select(0, &positions).unwrap(), proof);
    }
    for bad in [vec![7], vec![1, 1], vec![6, 0]] {
        let edits: Vec<_> = bad.into_iter().map(|i| (i, original[0])).collect();
        assert_eq!(parent.revise(&edits, &[]), Err(Error::Position));
    }
    assert_eq!(parent.revise(&[], &[0; 65]), Err(Error::Shape));
    assert_eq!(parent.revise(&[], &[0]), Err(Error::Mismatch));
    assert_eq!(parent.revise(&[(1, original[0])], &[0]), Err(Error::Mismatch));
    assert_eq!(parent.revise(&[(0, original[1])], &[7]), Err(Error::Mismatch));
}

#[test]
fn streamed_observations_need_a_complete_bounded_projection_before_close() {
    use stream::{Decision, Interruption, ReadError, Signal::*, Stream};
    let key = [1; 32];
    let rule = Stream { resume: Some(key) };
    let close = Close { success: true, answer: Some(key) };
    let tape = [Bind(key), Start, Begin(key), End(key), Message(key), Complete];
    let rows = || tape.into_iter().map(Ok::<_, &str>);
    assert_eq!(rule.read(rows(), 6, true, Some(key)), Ok((6, Decision::Closed {
        thread: Some(key), tools: 1, interruption: None, reply: Some(key),
    })));
    assert_eq!(rule.read(rows(), 5, true, Some(key)), Err(ReadError::TooLong));
    assert_eq!(rule.read(rows().chain([Ok(close)]), 7, true, Some(key)), Err(ReadError::EarlyClose));
    for cut in 0..=tape.len() {
        let inputs = rows().take(cut).chain([Err("broken")]).chain(rows().skip(cut));
        assert_eq!(rule.read(inputs, 7, true, Some(key)), Err(ReadError::Input("broken")));
    }
    let late = rows().chain([Ok(Failed), Err("late")]);
    assert_eq!(rule.read(late, 8, true, Some(key)), Err(ReadError::Input("late")));
    assert_eq!(rule.read(rows().chain([Ok(Failed)]), 7, true, Some(key)), Ok((7, Decision::Closed {
        thread: Some(key), tools: 1, interruption: Some(Interruption::Failed), reply: None,
    })));
}

#[test]
fn frontier_counts_distinct_active_edits_and_each_reached_reference_once() {
    use dependencies::{Error, Frontier, Graph};
    // Forward references, joins, repeated edges, two independent roots.
    let g = Graph::new(&[vec![2, 1], vec![3, 3], vec![3], vec![], vec![], vec![4, 0]]).unwrap();
    let refs = [(0, [true, false]), (0, [true, true]), (5, [false, true]), (1, [true, true])];
    let changes: Vec<_> = (0..137).map(|i| match i % 4 {
        0 => vec![0, 3, 3, 5],
        1 => vec![2, 4, 5],
        2 => vec![],
        _ => vec![2, 1, 4],
    }).collect();
    let totals = g.frontiers(&changes, &refs).unwrap();
    for (i, &actual) in totals.iter().enumerate() {
        let (active, reached) = [(1, [3, 3]), (2, [2, 2]), (0, [0, 0]), (3, [3, 3])][i % 4];
        assert_eq!(actual, Frontier { active, reached });
    }
    assert_eq!(g.frontiers(&changes, &[(6, [false])]), Err(Error::Unknown(6)));
    assert_eq!(g.frontiers(&[vec![0], vec![7]], &refs), Err(Error::Unknown(7)));
    let heavy = vec![(5, [true]); 65_537];
    assert_eq!(g.frontiers(&[vec![3, 4]], &heavy).unwrap(), [Frontier { active: 2, reached: [65_537] }]);
}

#[test]
fn every_prompt_combination_counts_the_same_losses_and_requests_as_live_transitions() {
    let mut tape = vec![
        turn(0, 10, 1), turn(1, 11, 1), turn(2, 10, 1), turn(2, 11, 1),
        turn(0, 11, 1), turn(3, 12, 1), turn(4, 13, 1), turn(1, 11, 1),
        turn(3, 10, 1), turn(5, 11, 1), turn(6, 13, 1),
    ];
    tape[4].input.reply = None;
    tape[6].input.gap = true;
    let parent = turns::Forks::new(tape.iter().map(|e| e.input).collect()).unwrap();
    let links = [(0, true), (3, false), (3, true), (4, true), (6, true), (8, false), (9, true)];
    let proposals: Vec<Vec<_>> = (0..256).map(|mask| {
        [0, 1, 2, 3, 4, 5, 8].into_iter().enumerate()
            .filter(|(i, _)| mask & (1 << i) != 0)
            .map(|(_, i)| (i, [if mask & 128 != 0 && i % 2 == 0 { 1 } else { 2 }; 32]))
            .collect()
    }).collect();
    let rows = parent.sweep(&proposals, &links).unwrap();
    assert_eq!(rows.len(), proposals.len());
    for (edits, &actual) in proposals.iter().zip(&rows) {
        for event in &mut tape { event.input.requested = event.input.before; }
        for &(i, key) in edits { tape[i as usize].input.requested = key; }
        let mut expected = turns::Summary::default();
        Owner::new(Review, 1).replay(0, &tape, |at, decision, effects| {
            let i = at.offset as usize;
            if !effects.is_empty() {
                expected.first.get_or_insert(at.offset);
                expected.fresh += effects.len();
                assert_eq!(effects, [tape[i].input.requested]);
            }
            match decision {
                Outcome::Recorded(_) => expected.recorded += 1,
                Outcome::Unknown => expected.unknown += 1,
                Outcome::Dependent(_) => expected.dependent += 1,
                Outcome::Fresh => assert!(!effects.is_empty()),
            }
            if matches!(parent.baseline()[i], Outcome::Recorded(_)) && parent.baseline()[i] != decision {
                for &(_, tag) in links.iter().filter(|&&(pos, _)| pos == i) {
                    expected.lost += 1;
                    expected.tagged += usize::from(tag);
                }
            }
        }).unwrap();
        assert_eq!(actual, expected);
    }
    for bad in [vec![2, 2], vec![3, 0], vec![6], vec![7], vec![11], vec![u64::MAX]] {
        let edits = bad.into_iter().map(|i| (i, [1; 32])).collect();
        assert!(parent.sweep(&[vec![], edits], &links).is_none());
    }
    assert!(parent.sweep(&proposals, &[(11, false)]).is_none());
    assert_eq!(parent.sweep(&proposals, &links), Some(rows));
}

#[test]
fn late_prompt_edits_keep_early_blockers_across_cached_and_declined_cuts() {
    // The last joins connect these earlier, independent contexts. The
    // history has one small blocked map and later exceeds the cache guard.
    let mut rows = vec![turn(0, 1, 1).input; 1536];
    rows[0] = turn(2, 3, 1).input;
    rows[0].reply = None;
    for k in 0..40 {
        let other = 10 + k as u32;
        rows[512 + k] = turn(other, 3, 1).input;
        rows[1400 + k] = turn(1, other, 1).input;
    }
    let forks = turns::Forks::new(rows).unwrap();
    for i in [255, 256, 257, 511, 768, 1024, 1399] {
        let changes = forks.checked_changes(&[(i, [2; 32])]).unwrap();
        assert_eq!(changes.first(), Some(&(i, Outcome::Fresh)));
        assert_eq!(changes.last().unwrap().0, 1399);
        assert!(changes.iter().skip(1).all(|&(_, d)| d == Outcome::Dependent(i)));
    }
    assert!(forks.changes(&[(1400, [2; 32])]).is_none());
}

#[test]
fn conditional_batches_recover_identical_frames_and_only_confirmed_requests() {
    use journal::{simulation::Simulation, Conditional, Replica};
    use resources::ledger::{Decision::*, Input::*, Invalid, Ledger};
    let id = Identity { slots: 3, ..ID };
    let rule = Ledger { limit: 10 };
    let event = |run, input| Event { run, input };
    let first = [event(0, Reserve(5)), event(1, Reserve(3))];
    let second = [
        event(0, Settle { request: 0, charge: 4 }), event(0, Reserve(6)),
        event(2, Reserve(1)), event(2, Settle { request: 4, charge: 0 }),
        event(1, Settle { request: 0, charge: 2 }),
    ];
    let mut remote = Conditional::new(id, rule).unwrap();
    let control = Simulation::new(id, rule).unwrap();
    assert_eq!(remote.header(), control.bytes());
    let initial = remote.head().clone();
    assert!(remote.stage(0, &[]).is_err());
    assert!(remote.stage(1, &first).is_err());
    assert!(remote.stage(0, &[first[0], event(3, Reserve(0))]).is_err());
    assert!(remote.proposal().is_none());
    remote.stage(0, &first).unwrap();
    let (control, start) = control.submit(&first, None).unwrap();
    assert_eq!(remote.proposal(), Some((start.head(), &control.bytes()[remote.header().len()..])));
    assert_eq!(remote.head(), &initial);
    assert_eq!(remote.slots().len(), 0);
    remote.cancel(start.head()).unwrap();
    assert!(remote.confirm(start.head()).is_err());
    remote.stage(0, &first).unwrap();
    assert_eq!(remote.confirm(start.head()).unwrap(), [Ok(Admit); 2]);
    let mut checkpoint = Vec::new();
    let pin = remote.snapshot(&mut checkpoint).unwrap();
    let cut = control.bytes().len();
    let (control, end) = control.submit(&second, None).unwrap();
    let tail = &control.bytes()[cut..];
    remote.stage(2, &second).unwrap();
    assert!(remote.stage(2, &second).is_err());
    assert!(remote.cancel(start.head()).is_err());
    assert!(remote.confirm(start.head()).is_err());
    assert!(remote.resolve(tail, start.head()).is_err());
    assert!(remote.resolve(&[], end.head()).is_err());
    assert!(remote.resolve(&[], start.head()).unwrap().is_none());
    for n in 1..tail.len() {
        assert!(remote.resolve(&tail[..n], end.head()).is_err());
    }
    let mut altered = tail.to_vec();
    altered[4] ^= 1;
    assert!(remote.resolve(&altered, end.head()).is_err());
    assert!(remote.resolve(&[tail, tail].concat(), end.head()).is_err());
    assert_eq!(remote.committed_bytes() as usize, cut);
    assert_eq!(remote.head(), start.head());
    assert_eq!(remote.proposal(), Some((end.head(), tail)));
    assert_eq!(remote.snapshot(Vec::new()).unwrap(), pin);
    assert!(remote.requests(0).eq(start.requests().take(1)));
    assert_eq!(remote.owner().state(0).unwrap().spent, 0);
    assert_eq!(remote.resolve(tail, end.head()).unwrap().unwrap(),
               [Ok(Settled), Ok(Admit), Ok(Admit), Ok(Settled), Err(Invalid::WrongRequest)]);
    assert!(remote.resolve(tail, end.head()).is_err());
    assert!(remote.confirm(end.head()).is_err());
    assert!(remote.proposal().is_none());
    assert!(remote.slots().eq([0, 1]));
    assert!(remote.requests(0).eq(end.requests().take(1)));
    assert!(remote.requests(1).eq(start.requests().skip(1)));
    assert_eq!(remote.committed_bytes() as usize, control.bytes().len());

    let read = || io::Cursor::new(control.bytes());
    assert!(Conditional::open(read(), id, rule, start.head()).is_err());
    assert!(Conditional::open(read(), id, Ledger { limit: 11 }, end.head()).is_err());
    let cold = Conditional::open(read(), id, rule, end.head()).unwrap();
    let replica = Replica::open(id, rule, io::Cursor::new(checkpoint), &pin, tail, end.head()).unwrap();
    assert_eq!(cold.snapshot(Vec::new()).unwrap(), remote.snapshot(Vec::new()).unwrap());
    for slot in 0..3 {
        assert_eq!(cold.owner().state(slot), control.owner().state(slot));
        assert!(cold.requests(slot).eq(replica.requests(slot)));
    }
}

#[test]
fn fenced_stream_checks_frame_boundaries_and_restores_a_writable_pending_cut() {
    use journal::{sha256_hex, Conditional, Recovery};
    use resources::ledger::{Input::*, Ledger};
    let id = Identity { slots: 2, ..ID };
    let rule = Ledger { limit: 20 };
    let event = |run, input| Event { run, input };
    let mut live = Conditional::new(id, rule).unwrap();
    let mut frames = Vec::new();
    let mut heads = vec![live.head().clone()];
    let mut cuts = Vec::new();
    for group in [
        vec![event(1, Reserve(4)), event(0, Reserve(3))],
        vec![event(0, Settle { request: 1, charge: 2 }), event(0, Reserve(5))],
        vec![event(1, Settle { request: 1, charge: 1 })], // refused, original issue survives
    ] {
        let mut snapshot = Vec::new();
        let pin = live.snapshot(&mut snapshot).unwrap();
        cuts.push((snapshot, pin));
        live.stage(live.head().next, &group).unwrap();
        let (head, frame) = live.proposal().unwrap();
        heads.push(head.clone());
        frames.push(frame.to_vec());
        live.confirm(heads.last().unwrap()).unwrap();
    }
    let open = |i: usize| {
        let (bytes, pin) = &cuts[i];
        Recovery::from_snapshot(id, rule, io::Cursor::new(bytes), pin, &heads[i]).unwrap()
    };
    let next = [event(1, Settle { request: 0, charge: 2 })];
    live.stage(5, &next).unwrap();
    for (i, mut reading) in [(0, Recovery::new(id, rule).unwrap()), (0, open(0)), (1, open(1)), (2, open(2))] {
        assert_eq!(open(i).finish(&heads[i]).unwrap().snapshot(Vec::new()).unwrap(), cuts[i].1);
        for frame in &frames[i..] {
            reading = reading.push(frame).unwrap();
        }
        let mut restored = reading.finish(live.head()).unwrap();
        assert_eq!(restored.header(), live.header());
        assert_eq!(restored.committed_bytes(), live.committed_bytes());
        assert_eq!(restored.snapshot(Vec::new()).unwrap(), live.snapshot(Vec::new()).unwrap());
        for run in [0, 1] {
            assert!(restored.requests(run).eq(live.requests(run)));
        }
        restored.stage(5, &next).unwrap();
        assert_eq!(restored.proposal(), live.proposal());
    }

    let (bytes, pin) = &cuts[1];
    let restore = |raw: &[u8], base| Recovery::from_snapshot(id, rule, io::Cursor::new(raw), pin, base);
    let mut damaged = bytes.clone();
    damaged[0] ^= 1;
    assert!(restore(&damaged, &heads[1]).is_err());
    assert!(restore(bytes, &heads[2]).is_err());
    let mut other = heads[1].clone();
    other.sha256 = heads[0].sha256.clone();
    assert!(restore(bytes, &other).is_err());
    assert!(open(1).finish(&other).is_err());
    assert!(open(1).finish(live.head()).is_err());
    assert!(open(1).push(&frames[1]).unwrap().finish(&heads[1]).is_err());
    assert!(open(1).push(&frames[0]).is_err());
    assert!(open(1).push(&frames[2]).is_err());
    assert!(open(1).push(&frames[1..].concat()).is_err());
    for end in 0..frames[1].len() {
        assert!(open(1).push(&frames[1][..end]).is_err());
    }
    let mut changed = frames[1].clone();
    let cut = changed.len() - 64;
    changed[cut - 2] ^= 1;
    assert!(open(1).push(&changed).is_err());
    let hash = sha256_hex(&changed[4..cut]);
    changed[cut..].copy_from_slice(hash.as_bytes());
    assert!(open(1).push(&changed).is_err());
}

#[test]
fn streaming_choices_read_before_writing_and_refuse_bad_offsets_atomically() {
    use causal::{Alternatives, Choice, ChoiceError::*};
    assert!(Alternatives::<u64>::new(0).is_none());
    let mut stream = Alternatives::new(65).unwrap();
    assert_eq!(stream.summary(65), None);
    assert_eq!(stream.push(0, &[], &[7, 7], true, &[0, 0, 64]), Ok(()));
    assert_eq!(stream.push(1, &[], &[8], false, &[63]), Ok(()));
    let before = (0..65).map(|i| stream.summary(i)).collect::<Vec<_>>();
    assert_eq!(stream.push(1, &[], &[9], false, &[]), Err(Offset));
    assert_eq!(stream.push(3, &[], &[9], false, &[]), Err(Offset));
    assert_eq!(stream.push(2, &[8], &[9], true, &[1, 65]), Err(Unknown(65)));
    assert_eq!(stream.next_offset(), 2);
    assert!(before.into_iter().eq((0..65).map(|i| stream.summary(i))));

    stream.push(2, &[7], &[9], true, &[0, 1]).unwrap();
    stream.push(3, &[9], &[], false, &[1, 2]).unwrap();
    stream.push(4, &[], &[7], true, &[]).unwrap();
    stream.push(5, &[], &[8, 9], true, &[3]).unwrap();
    let check = |i, same, changed, unknown, dependent, first| {
        assert_eq!(stream.summary(i), Some(Choice { same, changed, unknown, dependent, first }));
    };
    for i in [0, 64] {
        check(i, 0, 1, 1, 4, Some(0));
    }
    check(1, 2, 1, 1, 2, Some(2));
    check(2, 3, 1, 1, 1, Some(3));
    check(3, 3, 0, 2, 1, None);
    check(63, 3, 1, 1, 1, Some(1));
}

#[test]
fn streaming_choices_match_scalar_context_replay_through_late_joins() {
    use causal::{Alternatives, Decision, Review, State, Step, Test};
    let mut stream = Alternatives::new(129).unwrap();
    let mut tape = Vec::new();
    for i in 0..513u64 {
        let step = Step {
            position: i + 1,
            reads: if i % 5 == 2 { vec![i as u32 % 21] } else { vec![] },
            writes: if i % 7 == 2 { vec![] } else { vec![i as u32 % 37] },
            test: Test::AtLeast(i * 31 % 137, i % 17 != 3),
        };
        let changed = (0..129).filter(|&n| (i * 31 % 137 >= n as u64) != (i % 17 != 3)).collect::<Vec<_>>();
        stream.push(i, &step.reads, &step.writes, true, &changed).unwrap();
        tape.push(step);
    }
    for n in 0..129 {
        let rule = Review { bound: Some(n) };
        let decisions = rule.replay(&mut State::default(), 513, &tape).unwrap();
        let observed = stream.summary(n as usize).unwrap();
        assert_eq!(observed.first, decisions.iter().position(|&d| d == Decision::Changed).map(|i| i as u64));
        assert_eq!(observed.same, decisions.iter().filter(|&&d| d == Decision::Same).count() as u64);
        assert_eq!(observed.changed, decisions.iter().filter(|&&d| d == Decision::Changed).count() as u64);
        assert_eq!(observed.unknown, 0);
        assert_eq!(observed.dependent, 513 - observed.same - observed.changed);
    }
}

#[test]
fn growing_prompt_sweeps_keep_the_original_gaps_and_connect_later_sessions() {
    use continuity::Occurrence;
    use turns::{Forks, Observation, Turn, Watch};
    let row = |i, session, run: Option<u8>, parent: Option<u8>, complete| Observation {
        claim: Occurrence {
            issuer: [i; 32], receipt: [i + 10; 32], stream: [session; 32], origin: None, complete,
            observed: Some([session + 20; 32]), resume: parent.map(|_| [session + 20; 32]),
            parent: parent.map(|p| [p + 10; 32]), position: if parent.is_some() { 2 } else { 1 },
        },
        launch: run.map(|n| [n; 32]), before: [i + 40; 32],
    };
    let rows = [
        row(1, 1, Some(8), None, true), row(2, 2, Some(9), None, true),
        row(3, 3, None, None, false), row(4, 2, Some(8), Some(2), true),
        row(5, 1, Some(9), Some(1), true), row(6, 4, Some(9), None, true),
        row(7, 3, Some(8), Some(3), true), row(8, 5, None, Some(100), true),
    ];
    let trials = vec![vec![], vec![(0, [0; 32])], vec![(1, [0; 32]), (2, [0; 32])],
                      vec![(0, rows[0].before)], vec![(2, [0; 32])]];
    let mut watch = Watch::new(&rows[..3], &trials).unwrap();
    let prior = watch.log().index().root().unwrap();
    let before = watch.summaries();
    assert!(watch.append(3, &[]).is_err());
    assert!(watch.append(4, &rows[3..5]).is_err());
    assert_eq!(watch.append(3, &[row(4, 2, Some(8), Some(2), true),
                                 row(1, 6, None, None, true)]).unwrap_err().offset, 4);
    assert_eq!(watch.log().index().root().unwrap(), prior);
    assert_eq!(watch.summaries(), before);
    for end in 3..=rows.len() {
        if end > 3 {
            assert_eq!(watch.append(end - 1, &rows[end - 1..end]).unwrap(), [end == 8]);
        }
        let turns = rows[..end].iter().enumerate().map(|(i, observed)| Turn {
            session: observed.claim.stream[0] as u32,
            launch: observed.launch.map(|run| run[0] as u32),
            gap: i == 7, before: observed.before, requested: observed.before,
            reply: observed.claim.complete.then_some([1; 32]),
        }).collect();
        let full = Forks::new(turns).unwrap();
        assert_eq!(watch.summaries()[1..], full.sweep(&trials, &[]).unwrap());
        assert_eq!(watch.summaries()[0], watch.summaries()[1]);
    }
    assert_eq!(watch.log().index().select(1, &[]).unwrap().positions, [2]);
    for invalid in [vec![(6, rows[6].before)], vec![(7, [0; 32])], vec![(8, [0; 32])],
                    vec![(2, [1; 32]), (1, [2; 32])], vec![(1, [1; 32]), (1, [1; 32])]] {
        assert!(Watch::new(&rows, &[invalid]).is_none());
    }
}

#[test]
fn reduce_regressions_without_moving_a_first_failure_or_losing_a_rare_label() {
    use cover::{regression, Reduction};
    // All labels occur twice. AB wins the first tie, but is redundant
    // once AC and BD have been selected ahead of C and D.
    let groups = vec![vec![0, 1], vec![2, 0, 2], vec![1, u32::MAX], vec![2], vec![u32::MAX], vec![]];
    let selected = regression(groups.clone(), &[], &[]).unwrap();
    assert_eq!(selected, Reduction { groups: vec![1, 2], witnesses: vec![] });

    // The first failing probe is in AB, the first shape in the empty
    // group. Later observations of either cannot move those witnesses.
    let events = [(0, 7), (5, u32::MAX), (1, 7), (2, u32::MAX), (0, 0)];
    let selected = regression(groups.clone(), &[3, 3], &events).unwrap();
    assert_eq!(selected, Reduction { groups: vec![0, 2, 3, 5], witnesses: vec![0, 1, 4] });
    assert!(regression(groups.clone(), &[6], &[]).is_none());
    assert!(regression(groups, &[], &[(1, 0), (u32::MAX, 0)]).is_none());
    assert_eq!(regression(vec![], &[], &[]).unwrap().groups, Vec::<u32>::new());
}

#[test]
fn competing_sources_retract_their_original_counts_after_contexts_meet() {
    use bindings::Status::*;
    use causal::{Attributed, ChoiceError, Origin};
    let claim = |key, value| Some((key, Some(value)));
    let references = [
        (claim(5, 7), true), (claim(5, 7), false), (claim(5, 9), false),
        (Some((5, None)), true), (None, true), (claim(6, 8), true), (claim(7, 9), false),
    ];
    let mut stream = Attributed::new(65, references).unwrap();
    stream.push(0, &[], &[1], true, &[1], claim(5, 7)).unwrap();
    stream.push(1, &[], &[2], true, &[64], None).unwrap();
    stream.push(2, &[2], &[1], true, &[], claim(6, 8)).unwrap();
    assert_eq!(stream.origins()[..2], [Ok(Origin { offset: 0, supported: true }); 2]);
    assert_eq!(stream.origins()[2..5], [Err(Conflict), Err(Unreadable), Err(Unbound)]);
    assert_eq!(stream.origins()[6], Err(Missing));
    assert_eq!(stream.lost(1), Some((3, 2)));
    assert_eq!(stream.lost(64), Some((1, 1)));
    assert_eq!(stream.lost(65), None);
    let before = stream.origins().to_vec();
    for (position, choice, error) in [(3, 0, ChoiceError::Control), (4, 1, ChoiceError::Offset),
                                     (3, 65, ChoiceError::Unknown(65))] {
        assert_eq!(stream.push(position, &[], &[3], false, &[choice], claim(5, 9)), Err(error));
        assert_eq!(stream.choices().next_offset(), 3);
        assert_eq!(stream.origins(), before);
        assert_eq!(stream.lost(1), Some((3, 2)));
    }
    stream.push(3, &[], &[], false, &[], Some((5, None))).unwrap();
    stream.push(4, &[], &[], true, &[], claim(5, 7)).unwrap();
    stream.push(5, &[], &[], false, &[1], claim(7, 9)).unwrap();
    assert_eq!(stream.origins()[..4], [Err(Ambiguous); 4]);
    assert_eq!(stream.origins()[6], Ok(Origin { offset: 5, supported: false }));
    assert_eq!((stream.linked(), stream.supported()), (2, 1));
    assert_eq!(stream.lost(1), Some((1, 1)));
    assert_eq!(stream.lost(64), Some((1, 1)));
    assert_eq!(stream.lost(0), Some((0, 0)));
}

#[test]
fn growing_reference_inventory_matches_a_fresh_join_at_every_cut() {
    use causal::Attributed;
    let refs: Vec<_> = (0..300).map(|n| (n % 18 != 0).then_some((
        n % 37, (n % 11 != 0).then_some(n % 5),
    ))).collect();
    let mut review = Attributed::<usize, _, _>::new(129,
        refs.iter().copied().enumerate().map(|(i, r)| (r, i % 3 == 1))).unwrap();
    let mut sources = Vec::new();
    let mut divergent = vec![[false; 13]; 129];
    let mut losses = Vec::new();
    for i in 0..100 {
        let source = (i % 12 != 0).then_some((i % 38, (i % 7 != 0).then_some(i % 5)));
        let (read, write) = ((i * 7) % 13, (i * 3) % 13);
        let changes: Vec<_> = (1..129).filter(|&n| (i + n * 3) % 11 < 4).collect();
        let available = i % 19 != 4;
        review.push(i as u64, &[read], &[write], available, &changes, source).unwrap();
        sources.push(source);
        losses.push(divergent.iter_mut().enumerate().map(|(n, keys)| {
            keys[write] |= !available || keys[read] || changes.contains(&n);
            keys[write]
        }).collect::<Vec<_>>());
        let links = bindings::origins(&sources, &refs);
        let mut counts = [(0, 0); 129];
        let mut supported = 0;
        for (j, (&link, &result)) in links.iter().zip(review.origins()).enumerate() {
            assert_eq!(link, result.map(|r| r.offset as usize));
            if let Ok(at) = link {
                assert_eq!(result.unwrap().supported, !losses[at][0]);
                if !losses[at][0] {
                    supported += 1;
                    for (n, totals) in counts.iter_mut().enumerate() {
                        if losses[at][n] {
                            totals.0 += 1;
                            totals.1 += u64::from(j % 3 == 1);
                        }
                    }
                }
            }
        }
        assert_eq!(review.linked(), links.iter().filter(|s| s.is_ok()).count());
        assert_eq!(review.supported(), supported);
        for (i, count) in counts.into_iter().enumerate() {
            assert_eq!(review.lost(i), Some(count));
        }
    }
}

#[test]
fn signed_alternatives_require_a_complete_projection_before_revising_links() {
    use bindings::Status;
    use continuity::Occurrence;
    use turns::{Observation, Watch};
    let event = |id, complete: bool| Observation {
        claim: Occurrence {
            issuer: [id; 32], receipt: [id + 10; 32], stream: [id + 20; 32], origin: None,
            parent: None, resume: None, observed: complete.then_some([id + 30; 32]),
            position: 1, complete,
        },
        launch: Some([80; 32]), before: [id + 40; 32],
    };
    let rows = [event(1, true), event(2, true), event(3, false)];
    let links = vec![(Some((1, Some([31; 32]))), true), (Some((2, Some([32; 32]))), false)];
    let edits = [vec![(0, [0; 32])]];
    assert!(Watch::with_references(&rows, &edits, &[], links.clone()).is_none());
    let mut watch = Watch::with_references(&rows[..1], &edits, &[Some(1)], links).unwrap();
    let before = watch.summaries();
    let head = watch.log().index().root().unwrap();
    assert_eq!((before[1].lost, before[1].tagged), (1, 1));
    assert!(watch.append(1, &rows[1..]).is_err());
    assert!(watch.append_with_sources(1, &rows[1..], &[Some(1)]).is_err());
    assert!(watch.append_with_sources(1, &[event(2, true), event(1, true)], &[Some(1), None]).is_err());
    assert_eq!(watch.log().index().root().unwrap(), head);
    assert_eq!(watch.summaries(), before);
    watch.append_with_sources(1, &rows[1..], &[Some(2), Some(1)]).unwrap();
    assert_eq!(watch.review().origins()[0], Err(Status::Ambiguous));
    assert_eq!(watch.review().origins()[1].unwrap().offset, 1);
    assert_eq!(watch.log().index().select(1, &[]).unwrap().positions, [2]);
    let after = watch.summaries();
    assert_eq!((after[1].lost, after[1].tagged), (1, 0));
    assert_eq!(after[1].dependent, 2);
}

#[test]
fn unlocated_evidence_blocks_prior_and_future_matches_without_losing_other_references() {
    use bindings::Status::Ambiguous;
    use causal::Attributed;
    let claim = |key| Some((key, Some(9)));
    let mut stream = Attributed::new(66, [(claim(1), true), (claim(2), true), (claim(3), false)]).unwrap();
    stream.push(0, &[], &[1], true, &[1, 65], claim(1)).unwrap();
    stream.push(1, &[], &[2], true, &[65], claim(3)).unwrap();
    assert_eq!(stream.lost(65), Some((2, 1)));
    for key in [1, 2, 1, 7] { stream.mark_ambiguous(&key); }
    stream.push(2, &[], &[3], true, &[1], claim(2)).unwrap();
    assert_eq!(stream.origins()[..2], [Err(Ambiguous), Err(Ambiguous)]);
    assert_eq!(stream.origins()[2].unwrap().offset, 1);
    assert_eq!((stream.linked(), stream.supported()), (1, 1));
    assert_eq!(stream.lost(65), Some((1, 0)));
    assert_eq!(stream.lost(1), Some((0, 0)));
}

#[test]
fn fork_ancestry_is_immutable_acyclic_and_atomic_across_out_of_order_families() {
    use continuity::{Error, Invalid, Log, Occurrence, Starts};
    let id = |n: u64| sha256(&n.to_le_bytes());
    let fork = |child, parent| (Occurrence {
        issuer: id(child + 100_000), receipt: id(child + 200_000),
        stream: id(child), position: 1, origin: Some(id(parent)), parent: None,
        resume: Some(id(child + 300_000)), observed: Some(id(child + 300_000)), complete: true,
    }, 0);
    let mut log = Log::new(Starts::RetryUnbound);
    let refused = |offset| Err(Error { offset, reason: Invalid::Origin });
    assert_eq!(log.append(0, &[fork(1, 1)]), refused(0));
    let (mut first, _) = fork(1, 2);
    first.resume = None;
    assert_eq!(log.append(0, &[(first, 0)]), refused(0));
    // Two roots still unseen. Either may turn out to be a fork itself.
    assert_eq!(log.append(0, &[fork(1, 2), fork(3, 2), fork(4, 5)]), Ok(vec![true; 3]));
    let cut = log.index().root().unwrap();
    assert_eq!(log.append(3, &[fork(2, 4), fork(5, 3)]), refused(4));
    assert_eq!(log.index().root().unwrap(), cut);
    assert_eq!(log.append(3, &[fork(5, 1)]), Ok(vec![true]));
    assert_eq!(log.append(4, &[fork(2, 4)]), refused(4));
    let (prior, _) = fork(3, 2);
    let next = Occurrence {
        issuer: id(900), receipt: id(901), position: 2,
        parent: Some(prior.receipt), ..prior
    };
    for origin in [None, Some(id(9))] {
        assert_eq!(log.append(4, &[(Occurrence { origin, ..next }, 0)]), refused(4));
    }
    assert_eq!(log.append(4, &[(next, 0)]), Ok(vec![false]));
    let mut chain = Log::default();
    for first in (0..4096).step_by(64) {
        let batch: Vec<_> = (first as u64..first as u64 + 64).map(|n| fork(n, n + 1)).collect();
        assert_eq!(chain.append(first, &batch), Ok(vec![true; 64]));
    }
    assert_eq!(chain.append(4096, &[fork(4096, 0)]), refused(4096));
}

#[test]
fn a_wrong_thread_report_cannot_rebind_an_interrupted_or_omitted_context() {
    use continuity::{gaps, Error, Invalid, Occurrence};
    let first: Occurrence = serde_json::from_str(
        r#"{"receipt":1,"issuer":10,"stream":0,"position":1,"parent":null,"resume":null,"observed":22,"complete":true}"#
    ).unwrap();
    assert_eq!(first.origin, None);
    assert!(!serde_json::to_string(&first).unwrap().contains("origin"));
    let mismatch = Occurrence {
        position: 2, parent: Some(1), receipt: 2, issuer: 11, resume: Some(22),
        observed: Some(23), complete: false, ..first
    };
    let next = Occurrence {
        position: 3, parent: Some(2), receipt: 3, issuer: 12, resume: Some(22), ..first
    };
    let changed = Occurrence { observed: Some(23), resume: Some(23), ..next };
    let error = |offset, reason| Err(Error { offset, reason });
    assert_eq!(gaps(&[first, mismatch, next]), Ok(vec![false; 3]));
    assert_eq!(gaps(&[first, mismatch, changed]), error(2, Invalid::Resume));
    assert_eq!(gaps(&[first, changed]), error(1, Invalid::Resume));
    assert_eq!(gaps(&[first, Occurrence { origin: Some(20), ..next }]), error(1, Invalid::Origin));
    assert_eq!(gaps(&[first, Occurrence { complete: true, ..mismatch }]), error(1, Invalid::Resume));
}

#[test]
fn shared_consequences_can_make_a_joint_change_strictly_better() {
    use dependencies::closure::{Choice, Error, Problem, Step};
    // Neither change pays for the shared observation alone. One of the
    // changes also needs two positions which imply each other.
    let weights = [(2, 0), (3, 0), (0, 2), (0, 1), (0, 0), (7, 0), (0, 4)];
    let edges = [(0, 2), (1, 2), (1, 3), (3, 4), (4, 3), (1, 2), (6, 6)];
    let problem = Problem::new(&weights, &edges).unwrap();
    assert_eq!(problem.steps(), [
        Step { benefit: 0, cost: 4, removed: vec![6] },
        Step { benefit: 5, cost: 3, removed: vec![0, 1, 2, 3, 4] },
    ]);
    let options: Vec<_> = problem.frontier().collect();
    assert_eq!(options.len(), 3);
    assert_eq!(options[0], problem.select(0, 1).unwrap());
    assert_eq!(options[1], Choice { benefit: 12, cost: 3, selected: vec![0, 1, 2, 3, 4, 5] });
    assert_eq!(options[1], problem.select(8, 5).unwrap());
    assert_eq!(options[1], problem.select(5, 3).unwrap());
    assert_eq!(options[2], Choice { benefit: 7, cost: 0, selected: vec![5] });
    assert_eq!(options[2], problem.select(17, 10).unwrap());
    assert_eq!(problem.select(1, 0), Err(Error::ZeroUnit));
    assert!(matches!(Problem::new(&weights, &[(7, 0)]), Err(Error::Unknown(7))));
    assert!(matches!(Problem::new(&weights, &[(0, 7)]), Err(Error::Unknown(7))));
    assert_eq!(Problem::new(&[], &[]).unwrap().frontier().count(), 1);
}

#[test]
fn closure_prices_preserve_single_unit_differences_beyond_float_precision() {
    use dependencies::closure::Problem;
    let m = u32::MAX;
    let weights = [(m, 0), (m, m), (0, m), (m, m), (0, 0)];
    let problem = Problem::new(&weights, &[(0, 1), (1, 2)]).unwrap();
    let all = problem.select(u64::MAX, u64::MAX).unwrap();
    assert_eq!(all.selected, [0, 1, 2, 3, 4]);
    assert_eq!(all.cost, 3 * u64::from(m));
    assert_eq!(problem.select(u64::MAX, u64::MAX - 1).unwrap().selected, [4]);
    assert_eq!(problem.steps().len(), 1);
}

#[test]
fn closure_schedule_matches_every_small_closed_subset_at_every_breakpoint() {
    use dependencies::closure::Problem;
    let edges = [(2u32, 0u32), (3, 0), (1, 4), (4, 5), (2, 5), (5, 6)];
    for seed in 0..48 {
        let weights: Vec<_> = (0..7).map(|i| ((i * seed + 3) % 7, (i + seed) % 5)).collect();
        let problem = Problem::new(&weights, &edges).unwrap();
        let options: Vec<_> = problem.frontier().collect();
        let mut prices = vec![(0, 1), (100, 1)];
        for step in problem.steps() {
            prices.push((step.benefit, step.cost));
            prices.push((step.benefit * 100 + 1, step.cost * 100));
        }
        prices.extend((1..=32).map(|i| (i, 8)));
        let feasible: Vec<_> = (0..128u32).filter(|bits| {
            edges.iter().all(|&(i, j)| bits >> i & 1 <= bits >> j & 1)
        }).collect();
        for (price, unit) in prices {
            let score = |b: u64, c: u64| (unit * b) as i64 - (price * c) as i64;
            let mut best = 0;
            let mut union = 0;
            for &bits in &feasible {
                let value = weights.iter().enumerate().filter(|(i, _)| bits >> i & 1 == 1)
                    .map(|(_, &(b, c))| score(b.into(), c.into())).sum::<i64>();
                if value > best {
                    best = value;
                    union = bits;
                } else if value == best {
                    union |= bits;
                }
            }
            let expected: Vec<u32> = (0..7).filter(|&i| union >> i & 1 == 1).collect();
            let result = problem.select(price, unit).unwrap();
            assert_eq!(result.selected, expected);
            let offered = options.iter().rev().max_by_key(|c| score(c.benefit, c.cost)).unwrap();
            assert_eq!(&result, offered);
        }
    }
}

#[test]
fn a_scope_charges_every_reachable_output_once_and_keeps_fixed_edits() {
    use dependencies::scope::{Error, Plan, Schedule, Withdrawal};
    let plan = Plan::new(6, vec![4, 4], vec![
        (5, vec![1, 2, 2]), (2, vec![2]), (1, vec![0, 4]), (1, vec![4]), (3, vec![]),
    ]).unwrap();
    // Outputs 3 and 5 are unreachable, even at a price of zero.
    assert_eq!(plan.tradeoffs().unwrap(), Schedule {
        reached: vec![0, 1, 2, 4],
        steps: vec![
            Withdrawal { benefit: 1, groups: vec![2], restored: vec![0] },
            Withdrawal { benefit: 7, groups: vec![0, 1], restored: vec![1, 2] },
        ],
    });
    assert_eq!(plan.within(&[2, 4]).unwrap(), [1, 3, 4]);
    assert_eq!(plan.within(&[]).unwrap(), [4]);
    assert_eq!(plan.isolated(&[0, 1, 1, 2, 0, 2]).unwrap(), [true, false, false]);
    assert_eq!(plan.isolated(&[0, 1, 1, 0, 0, 2]).unwrap(), [false, false, false]);
    assert_eq!(plan.isolated(&[0, 1, 1, 0, 0, 3]), Err(Error::Partition));
    assert_eq!(plan.isolated(&[]), Err(Error::Partition));
    assert_eq!(plan.within(&[6]), Err(Error::Unknown(6)));
    assert!(matches!(Plan::new(2, vec![2], vec![]), Err(Error::Unknown(2))));
    assert!(matches!(Plan::new(2, vec![], vec![(1, vec![2])]), Err(Error::Unknown(2))));
    assert!(matches!(Plan::new(2, vec![], vec![(0, vec![1])]), Err(Error::ZeroWeight)));
    assert_eq!(Plan::new(2, vec![1, 0], vec![]).unwrap().tradeoffs().unwrap(),
               Schedule { reached: vec![0, 1], steps: vec![] });
}

#[test]
fn writer_handoff_retries_only_the_original_swap_and_never_adopts_a_grant() {
    use journal::handoff::{Grant, Record, Source};
    let (header, initial, first, next) = ("a".repeat(64), "0".repeat(64), "1".repeat(64), "2".repeat(64));
    let start = Record::register(&header, &initial).unwrap();
    let base = start.current().clone();
    let issued = start.prepare(&base, &first).unwrap();
    assert_eq!(issued.source(), Source::Fresh);
    let disk = issued.encode();
    let candidate = issued.requested().clone();
    let reopen = || Record::open(&header, &disk).unwrap();
    let retry = reopen().prepare(&base, &next).unwrap();
    assert_eq!(retry.source(), Source::Retry);
    assert_eq!(retry.encode(), disk);
    assert_eq!(retry.requested(), &candidate);
    assert!(retry.confirm(&base).is_err());
    // The earlier connection wins after recovery read the predecessor.
    let settled = issued.confirm(&candidate).unwrap().encode();
    let later = reopen().prepare(&candidate, &next).unwrap();
    assert_eq!(later.source(), Source::LostReply);
    assert_eq!(later.previous(), &candidate);
    assert_eq!(later.requested(), &Grant(2, next.clone()));
    assert!(later.confirm(&candidate).is_err());
    let fresh = Record::open(&header, &settled).unwrap().prepare(&candidate, &next).unwrap();
    assert_eq!(fresh.source(), Source::Fresh);
    for foreign in [Grant(0, next.clone()), Grant(1, next.clone()), Grant(2, first.clone())] {
        assert!(reopen().prepare(&foreign, &next).is_err());
        assert!(Record::open(&header, &settled).unwrap().prepare(&foreign, &next).is_err());
    }
    assert!(Record::open(&header, &settled).unwrap().prepare(&base, &next).is_err());
    assert!(reopen().prepare(&candidate, &first).is_err());
}

#[test]
fn an_interrupted_grant_is_recoverable_on_either_side_of_each_durable_write() {
    use journal::handoff::{Record, Source};
    use std::io;
    let (header, initial, first, next) = ("a".repeat(64), "0".repeat(64), "1".repeat(64), "2".repeat(64));
    for cut in 0..=6 {
        let start = Record::register(&header, &initial).unwrap();
        let mut disk = start.encode();
        let mut peer = start.current().clone();
        let mut writes = 0;
        let observed = peer.clone();
        let fault = |at| if cut == at { Err(io::Error::other("interrupted")) } else { Ok(()) };
        let result = start.acquire(&observed, &first, |record| {
            fault(writes)?;
            disk = record.to_vec();
            fault(writes + 1)?;
            writes += 4;
            Ok(())
        }, |previous, requested| {
            fault(2)?;
            assert_eq!(previous, &peer);
            peer = requested.clone();
            fault(3)?;
            Ok(peer.clone())
        });
        assert_eq!(result.is_ok(), cut == 6);
        assert_eq!(peer.0, u64::from(cut >= 3));
        let again = Record::open(&header, &disk).unwrap().prepare(&peer, &next).unwrap();
        assert_eq!(again.source(), match cut {
            1 | 2 => Source::Retry,
            3 | 4 => Source::LostReply,
            _ => Source::Fresh,
        });
        assert_eq!(again.previous(), &peer);
        let won = again.requested().clone();
        assert_eq!(won.0, peer.0 + 1);
        assert_eq!(again.confirm(&won).unwrap().current(), &won);
    }
}

#[test]
fn writer_records_reject_damage_foreign_registrations_and_generation_wrap() {
    use journal::handoff::{Grant, Record, MAX_BYTES};
    let (header, initial, next) = ("a".repeat(64), "0".repeat(64), "1".repeat(64));
    let record = Record::register(&header, &initial).unwrap();
    let mut bytes = record.encode();
    assert!(Record::open(&next, &bytes).is_err());
    assert!(Record::register(&header, &"F".repeat(64)).is_err());
    for i in 0..bytes.len() {
        assert!(Record::open(&header, &bytes[..i]).is_err());
        bytes[i] ^= 1;
        assert!(Record::open(&header, &bytes).is_err());
        bytes[i] ^= 1;
    }
    let current = Grant(u64::MAX, initial.clone());
    let row = |at: u64, pending: Option<Grant>| {
        let mut body = serde_json::to_vec(&("itl-writer/v1", &header, (at, &initial), pending)).unwrap();
        let pin = journal::sha256_hex(&body);
        body.push(b'\n');
        body.extend_from_slice(pin.as_bytes());
        body
    };
    let last = row(u64::MAX - 1, Some(Grant(u64::MAX, next.clone())));
    assert!(last.len() <= MAX_BYTES);
    assert!(Record::open(&header, &last).is_ok());
    let full = Record::open(&header, &row(u64::MAX, None)).unwrap();
    assert!(full.prepare(&current, &next).is_err());
    for (at, generation, stamp) in [(0, 2, &next), (0, 1, &initial), (u64::MAX, 0, &next)] {
        assert!(Record::open(&header, &row(at, Some(Grant(generation, stamp.clone())))).is_err());
    }
}

#[test]
fn canonical_paths_borrow_intact_values_and_check_unselected_siblings() {
    use canonical::select;
    let input = br#"{"":{"n":null},"a":[{"n":1}],"b":false,"\u00e9":{"\ud83d\ude00":[0,0.0,-0.0]}}"#;
    let paths: [&[&str]; 7] = [&[], &["", "n"], &["a", "n"], &["b"], &["é", "😀"], &["é"], &["n"]];
    let found = select(input, paths).unwrap();
    for value in found.iter().flatten() {
        let (a, b) = value.span();
        assert!(std::ptr::eq(value.bytes, &input[a..b]));
    }
    assert_eq!(found[0].unwrap().members, Some(4));
    assert_eq!(found[1].unwrap().bytes, b"null");
    assert!(found[2].is_none());
    assert_eq!(found[3].unwrap().bytes, b"false");
    assert_eq!(found[4].unwrap().bytes, b"[0,0.0,-0.0]");
    assert_eq!(found[5].unwrap().members, Some(1));
    assert!(found[6].is_none());
    assert_eq!(select(input, [&["b"][..]; 64]).unwrap(), [found[3]; 64]);
    assert_eq!(select(input, [&[]; 65]), Err(canonical::Error::TooManyPaths));
    for end in 0..input.len() {
        assert!(select(&input[..end], [&["b"]]).is_err());
    }
    for bad in [r#"{"a":0,"b":1,"b":2}"#, r#"{"a":0,"b":[,]}"#, r#"{"a":0 }"#, r#"{"a":0}{}"#,
                r#"{"a":0,"b":{"c":1,"b":2}}"#, r#"{"a":0,"b":"\u0061"}"#] {
        assert_eq!(select(bad.as_bytes(), [&["a"]]), Err(canonical::Error::Invalid));
    }
    for depth in [128, 129, 100000] {
        let input = format!("{}0{}", "[".repeat(depth), "]".repeat(depth));
        let result = select(input.as_bytes(), []);
        assert_eq!(result, if depth == 128 { Ok([]) } else { Err(canonical::Error::Depth) });
    }
}

#[test]
fn canonical_order_follows_decoded_code_points_and_short_escapes() {
    for valid in [r#"{"\u0000":0,"\b":1,"\t":2,"\n":3,"\u000b":4,"\f":5,"\r":6}"#,
                  r#"{"\"":0,"/":1,"A":2,"\\":3,"\u007f":4}"#,
                  r#"{"\ud800":0,"\udc00":1,"\ue000":2,"\ud800\udc00":3}"#] {
        assert!(canonical::select(valid.as_bytes(), []).is_ok(), "{valid}");
    }
    for bad in [r#"{"\ud800\udc00":1,"\ue000":2}"#, r#"{"\n":1,"\b":2}"#, r#"{"\\":1,"A":2}"#,
                r#""\/""#, r#""\u000a""#, r#""\u0022""#, r#""\u00AF""#, r#""é""#, "\"\x7f\""] {
        assert!(canonical::select(bad.as_bytes(), []).is_err(), "{bad}");
    }
}

#[test]
fn canonical_json_retains_integer_types_and_binary64_ties() {
    for valid in ["1", "1.0", "0", "-0.0", "-5e-324", "0.0001", "-1e-05", "1.234e-05",
                  "1e-06", "1e+16", "2208810334574436.2", "-1.7976931348623157e+308",
                  "18446744073709551616000000000000"] {
        assert!(canonical::select(valid.as_bytes(), []).is_ok(), "{valid}");
    }
    for bad in ["-0", "-00.0", "01", "00.01", ".1", "1.", "1.00", "1e0", "1.0e+16", "1e16",
                "1e-5", "1e-6", "0.00001", "-0.00001", "1e-324", "1e+309", "2208810334574436.3",
                "1e-000000000000000000000006", "Infinity", "NaN", "1e", "1+", "--1"] {
        assert!(canonical::select(bad.as_bytes(), []).is_err(), "{bad}");
    }
}

#[test]
fn a_growing_series_resumes_at_every_block_and_hash_boundary() {
    use series::{Error, Series, Writer};
    let mut writer = Writer::default();
    let mut wire = Vec::new();
    let mut file = Vec::new();
    let mut cuts = Vec::new();
    let mut work = 0;
    for (i, n) in [0, 1, 54, 1, 7, 1, 0, 65, 511, 512, 513, 8192, 8193, 1].into_iter().enumerate() {
        let addition = (0..n).map(|j| (j % 251) as u8).collect::<Vec<_>>();
        let restored = (!wire.is_empty()).then(|| Series::open(&wire, sha256(&wire)).unwrap().resume().unwrap());
        let (entry, part) = writer.advance(&addition).unwrap();
        if let Some(mut next) = restored {
            assert_eq!(next.advance(&addition).unwrap(), (entry, part.clone()));
        }
        file.extend(addition);
        work += file.len() as u64;
        wire.extend(part);
        assert_eq!(entry, series::Entry { sha256: sha256(&file), bytes: file.len(), end: wire.len() });
        cuts.push(entry);
        let reader = Series::open(&wire, sha256(&wire)).unwrap();
        assert_eq!(reader.entries(), cuts);
        assert_eq!(reader.restore(i, entry.sha256, file.len()), Ok(file.clone()));
        assert_eq!(reader.restore(i, [0; 32], file.len()), Err(Error::Member(i)));
        assert_eq!(reader.restore(i + 1, entry.sha256, file.len()), Err(Error::Missing));
    }
    let mut tick = Writer::default();
    for _ in 0..4096 {
        let (_, frame) = tick.advance(b"tick").unwrap();
        assert_eq!(frame.len(), 56);
    }
    let all = Series::open(&wire, sha256(&wire)).unwrap();
    assert_eq!(all.audit(work - 1), Err(Error::Limit));
    assert_eq!(all.audit(work), Ok(()));
    let last = cuts.len() - 1;
    assert_eq!(all.restore(last, sha256(&file), file.len() - 1), Err(Error::Limit));
    for (i, entry) in cuts.iter().enumerate() {
        assert_eq!(all.restore(i, entry.sha256, entry.bytes).unwrap(), file[..entry.bytes]);
    }
}

#[test]
fn series_resynchronises_after_insertions_and_can_branch_without_the_previous_member() {
    use series::{Error, Series, Writer};
    let mut x = 1u64;
    let source: Vec<u8> = (0..131072).map(|_| {
        x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
        (x >> 56) as u8
    }).collect();
    let shifted = [&source[..213], b"insert", &source[213..]].concat();
    let mut writer = Writer::default();
    let (_, mut wire) = writer.push(&source).unwrap();
    let (_, next) = writer.push(&shifted).unwrap();
    assert!(next.len() < source.len() / 4);
    wire.extend(next);
    let (_, same) = writer.push(&source).unwrap();
    assert_eq!(same.len(), 48); // header and a single run
    wire.extend(same);
    let pin = sha256(&wire);
    let all = Series::open(&wire, pin).unwrap();
    let original = all.restore(0, sha256(&source), source.len()).unwrap();
    assert_eq!(original, source);
    assert_eq!(all.restore(1, sha256(&shifted), shifted.len()), Ok(shifted));
    assert_eq!(all.audit(u64::MAX), Ok(()));

    // A fresh outer pin cannot repair a false member claim. Only the two
    // other positions can still be read under their independent pins.
    wire[8] ^= 1;
    assert_eq!(Series::open(&wire, pin).err(), Some(Error::Pin));
    let changed = Series::open(&wire, sha256(&wire)).unwrap();
    assert_eq!(changed.audit(u64::MAX), Err(Error::Member(0)));
    assert_eq!(changed.restore(0, changed.entries()[0].sha256, source.len()), Err(Error::Member(0)));
    assert_eq!(changed.restore(2, sha256(&source), source.len()), Ok(source));
    *wire.last_mut().unwrap() ^= 0x80;
    assert_eq!(Series::open(&wire, sha256(&wire)).err(), Some(Error::Format));
}

#[test]
fn series_refuses_torn_members_and_impossible_block_ranges_even_when_repinned() {
    use series::{Error, Series, Writer};
    let mut writer = Writer::default();
    let (_, mut wire) = writer.push(b"abc").unwrap();
    let (_, tail) = writer.advance(b"").unwrap();
    let cut = wire.len();
    wire.extend(tail);
    let check = |raw: &[u8]| Series::open(raw, sha256(raw)).err();
    for end in 0..wire.len() {
        if end != cut {
            assert!(check(&wire[..end]).is_some());
        }
    }
    // An empty append still creates a new cut with its own commitment.
    let reader = Series::open(&wire, sha256(&wire)).unwrap();
    assert_eq!(reader.restore(1, sha256(b"abc"), 3).unwrap(), b"abc");
    for (start, value) in [(48, 0u32), (48, 8193), (cut + 40, 0x80000000),
                           (cut + 40, 0x80000002), (cut + 44, 1), (cut + 44, u32::MAX)] {
        let mut bad = wire.clone();
        bad[start..start + 4].copy_from_slice(&value.to_le_bytes());
        assert_eq!(check(&bad), Some(Error::Format));
    }
    let mut bad = wire.clone();
    bad[40] = 4; // short literal before the member's end
    assert_eq!(check(&bad), Some(Error::Format));
    bad[40..48].fill(255);
    assert_eq!(check(&bad), Some(Error::Limit));
    wire[cut + 1] ^= 1;
    assert!(matches!(Series::open(&wire, sha256(&wire)).unwrap().resume(), Err(Error::Member(1))));
}

#[test]
fn series_audit_reuses_only_the_same_literal_prefix_and_checks_each_digest() {
    use series::{Error, Series, Writer};
    let mut writer = Writer::default();
    let mut wire = Vec::new();
    let mut offsets = Vec::new();
    // Arbitrary short literals can be referenced by later runs. Mix a
    // partial hash block with full blocks, including a shorter next prefix.
    let blocks = [vec![0u8; 53], vec![1; 11], vec![2; 64], vec![3; 63], vec![4; 7]];
    for block in &blocks {
        offsets.push(wire.len().max(8));
        wire.extend(writer.advance(block).unwrap().1);
    }
    let mut total = Series::open(&wire, sha256(&wire)).unwrap().entries().iter()
        .map(|e| e.bytes as u64).sum::<u64>();
    for runs in [
        vec![(0, 4), (2, 1)], vec![(0, 4), (2, 2)], vec![(0, 4), (2, 3)],
        vec![(0, 4), (2, 3)], vec![(0, 2)], vec![(0, 1), (3, 2), (2, 2)],
        vec![(0, 1), (3, 2), (2, 1)], vec![], vec![(1, 4)], vec![(1, 3), (0, 1)],
    ] {
        let mut file = Vec::new();
        for &(first, count) in &runs {
            for block in &blocks[first..first + count] {
                file.extend_from_slice(block);
            }
        }
        offsets.push(wire.len());
        total += file.len() as u64;
        wire.extend(sha256(&file));
        wire.extend((file.len() as u64).to_le_bytes());
        for (first, count) in runs {
            wire.extend((0x8000_0000 | count as u32).to_le_bytes());
            wire.extend((first as u32).to_le_bytes());
        }
    }
    let all = Series::open(&wire, sha256(&wire)).unwrap();
    assert_eq!(all.audit(total), Ok(()));
    assert_eq!(all.audit(total - 1), Err(Error::Limit));
    for (i, pos) in offsets.into_iter().enumerate() {
        wire[pos] ^= 0x80;
        let edited = Series::open(&wire, sha256(&wire)).unwrap();
        assert_eq!(edited.audit(total), Err(Error::Member(i)));
        wire[pos] ^= 0x80;
    }
}

#[test]
fn reconcile_plays_only_maximal_copies_and_keeps_every_split() {
    use journal::copies::{Cut, Plan};
    let copies: &[&[u8]] = &[b"a", b"abc", b"abxy", b"ab", b"abz", b"aq", b"abxy", b"abxv", b"abcde"];
    let cut = |b: &[u8]| Cut { bytes: b.len() as u64, sha256: sha256(b) };
    for shift in 0..copies.len() {
        let mut files = copies.to_vec();
        files.rotate_left(shift);
        let mut plan = Plan::new(files.iter().map(|f| cut(f)).collect()).unwrap();
        let mut requested = Vec::new();
        while let Some(i) = plan.next_copy() {
            let file = files[i];
            requested.push(file);
            let path: Vec<_> = (1..=file.len()).map(|n| cut(&file[..n])).collect();
            plan.accept(i, &path).unwrap();
        }
        let tree = plan.finish().unwrap();
        let at = |i: usize| {
            let p = tree.points[i];
            &files[p.copy][..p.records]
        };
        assert_eq!(files, tree.copies.iter().map(|&i| at(i)).collect::<Vec<_>>());
        assert_eq!(requested, tree.tips.iter().map(|&i| at(i)).collect::<Vec<_>>());
        requested.sort();
        assert_eq!(requested, [b"abcde".as_slice(), b"abxv", b"abxy", b"abz", b"aq"]);
        assert_eq!(tree.points.len(), 10);
        let splits = tree.forks.iter().map(|(p, children)| {
            let mut names: Vec<_> = children.iter().map(|&i| {
                assert_eq!(tree.points[i].parent, Some(*p));
                at(i)
            }).collect();
            names.sort();
            (at(*p), names)
        }).collect::<Vec<_>>();
        assert_eq!(splits, [
            (b"a".as_slice(), vec![b"ab".as_slice(), b"aq"]),
            (b"ab".as_slice(), vec![b"abc".as_slice(), b"abx", b"abz"]),
            (b"abx".as_slice(), vec![b"abxv".as_slice(), b"abxy"]),
        ]);
    }
}

#[test]
fn reconcile_checks_framing_and_shared_ancestry_before_admitting_a_copy() {
    use journal::copies::{Cut, Error, Plan};
    let c = |n| Cut { bytes: n, sha256: [n as u8; 32] };
    let other = |n| Cut { bytes: n, sha256: [99; 32] };
    assert!(matches!(Plan::new(vec![]), Err(Error::Empty)));
    assert!(matches!(Plan::new(vec![c(0)]), Err(Error::Empty)));
    assert_eq!(Plan::new(vec![c(1)]).unwrap().finish(), Err(Error::Incomplete));
    let mut plan = Plan::new(vec![c(5), c(1), other(4), other(2)]).unwrap();
    assert_eq!(plan.accept(2, &[c(1), other(4)]), Err(Error::Order));
    assert_eq!(plan.accept(0, &[]), Err(Error::Boundary));
    assert_eq!(plan.accept(0, &[c(1), c(4)]), Err(Error::Boundary));
    plan.accept(0, &[c(1), c(2), c(3), c(5)]).unwrap();
    for (path, reason) in [
        (vec![c(0), other(4)], Error::Boundary),
        (vec![c(1), c(2), c(2), other(4)], Error::Boundary),
        (vec![other(1), other(4)], Error::Root),
        (vec![c(1), c(3), other(4)], Error::Parent),
        (vec![c(1), other(2), c(3), other(4)], Error::Parent),
    ] {
        assert_eq!(plan.accept(2, &path), Err(reason));
        assert_eq!(plan.next_copy(), Some(2));
    }
    plan.accept(2, &[c(1), other(4)]).unwrap();
    assert_eq!(plan.next_copy(), Some(3));
    plan.accept(3, &[c(1), other(2)]).unwrap();
    assert_eq!(plan.next_copy(), None);
    assert_eq!(plan.accept(0, &[c(5)]), Err(Error::Order));
    let tree = plan.finish().unwrap();
    assert_eq!(tree.copies, [3, 0, 4, 5]);
    assert_eq!(tree.forks, [(0, vec![1, 4, 5])]);
}

#[test]
fn one_verified_timeline_keeps_the_original_requests_on_both_sides_of_a_split() {
    use journal::{simulation::Simulation, timeline};
    use series::{Series, Writer};
    let id = Identity { slots: 2, ..ID };
    let rule = StepProgress::new(1.0, 20.0, 2.0).unwrap();
    let mut writer = Writer::default();
    let mut wire = Vec::new();
    let mut heads = Vec::new();
    let start = [poll(1, 3.0), poll(0, 2.0)];
    for received in [true, false] {
        let initial = Simulation::new(id, rule).unwrap();
        let (issued, _) = initial.submit(&start, None).unwrap();
        let n = issued.bytes().len();
        if received {
            wire.extend(writer.advance(issued.bytes()).unwrap().1);
            heads.push(issued.head().clone());
        }
        // A reply at the wrong offset is a recorded refusal.
        let (end, _) = issued.submit(&[sample(1, u64::from(!received), None)], None).unwrap();
        let (_, part) = if received { writer.advance(&end.bytes()[n..]) } else { writer.push(end.bytes()) }.unwrap();
        wire.extend(part);
        heads.push(end.head().clone());
    }
    let series = Series::open(&wire, sha256(&wire)).unwrap();
    let total = series.entries().iter().map(|entry| entry.bytes as u64).sum::<u64>();
    let audit = timeline::audit(&series, total, id, rule, &heads).unwrap();
    let tree = audit.tree();
    assert_eq!(tree.points.len(), 4);
    assert_eq!(tree.tips.len(), 2);
    assert_eq!(tree.forks[0].0, tree.copies[0]);
    assert!(audit.at(4).is_none());
    let header = audit.at(0).unwrap();
    assert_eq!(header.head().next, 0);
    assert_eq!(header.requests(0).count(), 0);
    for (i, &point) in tree.copies.iter().enumerate() {
        let view = audit.at(point).unwrap();
        assert_eq!(view.head(), &heads[i]);
        assert!(view.slots().eq(0..if i == 1 { 1 } else { 2 }));
        let (key, effect) = view.requests(0).next().unwrap();
        assert_eq!((key.batch, key.offset, effect.requested_at), (heads[0].sha256.as_str(), 1, 1));
        let found = view.requests(1).next();
        assert_eq!(found.is_some(), i != 1);
        if let Some((key, effect)) = found {
            assert_eq!((key.batch, key.offset, effect.requested_at), (heads[0].sha256.as_str(), 0, 0));
        }
    }
    assert!(timeline::audit(&series, total - 1, id, rule, &heads).is_err());
    assert!(timeline::audit(&series, total, ID, rule, &heads).is_err());
    assert!(timeline::audit(&series, total, id, rule, &heads[1..]).is_err());
    for i in 0..heads.len() {
        let mut wrong = heads.clone();
        wrong[i] = heads[(i + 1) % heads.len()].clone();
        assert!(timeline::audit(&series, total, id, rule, &wrong).is_err());
    }
    wire[8] ^= 1;
    let bad = Series::open(&wire, sha256(&wire)).unwrap();
    assert!(timeline::audit(&bad, total, id, rule, &heads).is_err());
}

#[test]
fn timeline_retains_only_the_last_group_per_slot_at_each_atomic_cut() {
    use journal::{simulation::Memory, timeline};
    use series::{Series, Writer};

    #[derive(serde::Serialize)]
    struct Send;
    #[derive(serde::Serialize)]
    struct Item(u8);
    impl Rule for Send {
        type State = ();
        type Input = u8;
        type Decision = ();
        type Effect = Item;
        fn transition(&self, _: &mut (), _: At, n: &u8, out: &mut Vec<Item>) {
            if *n > 0 {
                out.extend([Item(*n), Item(*n + 1)]);
            }
        }
    }
    impl journal::SingleFlight for Send {
        fn settles(n: &u8, _: &()) -> bool { *n == 0 }
    }
    for inputs in [vec![1, 0, 3], vec![1, 0], vec![1, 2], vec![0, 2]] {
        let mut versions = Writer::default();
        let initial = Journal::create(Memory::default(), ID, Send).unwrap();
        let mut packet = versions.push(initial.bytes()).unwrap().1;
        let mut heads = vec![initial.head().clone()];
        let events: Vec<_> = inputs.iter().copied().map(|input| Event { run: 0, input }).collect();
        let (end, _) = initial.commit(0, &events).unwrap();
        packet.extend(versions.push(end.bytes()).unwrap().1);
        heads.push(end.head().clone());
        let series = Series::open(&packet, sha256(&packet)).unwrap();
        let result = timeline::audit(&series, 8192, ID, Send, &heads);
        if inputs[0] == 0 || inputs[1] != 0 {
            assert!(result.is_err());
            continue;
        }
        let audit = result.unwrap();
        let view = audit.at(audit.tree().tips[0]).unwrap();
        let items: Vec<_> = view.requests(0).map(|(key, value)| {
            assert_eq!(key.batch, heads[1].sha256);
            (key.offset, key.ordinal, value.0)
        }).collect();
        if inputs.len() == 2 {
            assert!(items.is_empty());
        } else {
            assert_eq!(items, [(2, 0, 3), (2, 1, 4)]);
        }
    }
}

#[test]
fn timeline_rejects_a_truncated_frame_an_unpinned_tail_or_a_disputed_duplicate() {
    use journal::{simulation::Simulation, timeline};
    use series::{Series, Writer};
    let rule = StepProgress::new(1.0, 20.0, 2.0).unwrap();
    let initial = Simulation::new(ID, rule).unwrap();
    let header = initial.head().clone();
    let (end, _) = initial.submit(&[poll(0, 2.0)], None).unwrap();
    let correct = end.head().clone();
    let raw = end.bytes();
    let verify = |bytes: &[u8], head| {
        let mut writer = Writer::default();
        let mut packet = writer.push(raw).unwrap().1;
        packet.extend(writer.push(bytes).unwrap().1);
        let series = Series::open(&packet, sha256(&packet)).unwrap();
        timeline::audit(&series, 8192, ID, rule, &[correct.clone(), head])
    };
    let audit = verify(raw, correct.clone()).unwrap();
    assert_eq!(audit.tree().copies, [1, 1]);
    assert!(verify(raw, header).is_err());
    assert!(verify(&raw[..raw.len() - 1], correct.clone()).is_err());
    assert!(verify(&[raw, &[0]].concat(), correct.clone()).is_err());
}

#[test]
fn conditional_differences_follow_call_keys_and_keep_distinct_types() {
    use conditional::difference::{compare, Batch, Error, Examples};
    let left = || Batch { keys: &[0, 2, 3, 5, 7], answers: Some(&["a", "b", "1", "c", "d"]) };
    let right = || Batch { keys: &[1, 2, 3, 4, 7, 8], answers: Some(&["a", "b", "1.0", "c", "e", "f"]) };
    let result = compare(Some(left()), Some(right()), |a, b| (*a, *b) == ("1", "1.0")).unwrap().unwrap();
    assert_eq!(result.identical, 1);
    assert_eq!(result.changed, Examples { count: 1, first: Some((Some(4), Some(4))) });
    assert_eq!(result.representation, Examples { count: 1, first: Some((Some(2), Some(2))) });
    assert_eq!(result.before_only, Examples { count: 2, first: Some((Some(0), None)) });
    assert_eq!(result.after_only, Examples { count: 3, first: Some((None, Some(0))) });
    let pending = Batch { keys: &[2, 3], answers: None };
    let diff = compare(Some(left()), Some(pending), |_, _| unreachable!()).unwrap().unwrap();
    assert_eq!(diff.unresolved, Examples { count: 2, first: Some((Some(1), Some(0))) });
    assert_eq!(diff.before_only.count, 3);
    assert_eq!(compare(Some(left()), None, |_, _| false), Ok(None));
    for keys in [&[1, 1][..], &[2, 0]] {
        let bad = Batch { keys, answers: None };
        assert_eq!(compare(Some(left()), Some(bad), |_, _| false), Err(Error::Order));
    }
    let bad = Batch { keys: &[], ..right() };
    assert_eq!(compare(None, Some(bad), |_, _| false), Err(Error::Length));
}

#[test]
fn aligned_consequences_separate_lost_support_from_changed_values() {
    use conditional::difference::{aligned, Error, Examples};
    let a = [None, Some(false), Some(false), None, Some(true)];
    let b = [None, Some(true), None, Some(true), Some(true)];
    let diff = aligned(&a, &b).unwrap();
    assert_eq!(diff.identical, 1);
    for (i, entry) in [diff.unresolved, diff.changed, diff.before_only, diff.after_only].into_iter().enumerate() {
        assert_eq!(entry, Examples { count: 1, first: Some((Some(i), Some(i))) });
    }
    assert_eq!(aligned(&b[..4], &a), Err(Error::Length));
}

#[test]
fn a_repeated_computation_requires_every_response_under_the_same_context() {
    use conditional::replay::{Conflict, Index, Next, Path};
    let path = |context, exchanges, result| Path { context, exchanges, result };
    let first = || path(1, vec![(10, 5), (11, 5)], 100);
    let second = || path(1, vec![(10, 7), (12, 5)], 200);
    let index = Index::new([first(), second(), first(), path(2, vec![], 300)]).unwrap();
    assert!(index.start(&0).is_none());
    assert_eq!(index.start(&2).unwrap().next_action(), &Next::Complete(300));
    let one = index.start(&1).unwrap();
    assert_eq!(one.next_action(), &Next::Ask(10));
    let a = one.answered(5).unwrap();
    let b = index.start(&1).unwrap().answered(7).unwrap();
    assert_eq!(a.next_action(), &Next::Ask(11));
    assert_eq!(b.next_action(), &Next::Ask(12));
    assert_eq!(a.answered(5).unwrap().next_action(), &Next::Complete(100));
    let done = b.answered(5).unwrap();
    assert_eq!(done.next_action(), &Next::Complete(200));
    assert!(done.answered(5).is_none());
    assert!(index.start(&1).unwrap().answered(5).unwrap().answered(7).is_none());
    let conflict = |other| Index::new([first(), other]).err().unwrap();
    assert_eq!(conflict(path(1, vec![(10, 5), (12, 6)], 100)), Conflict::Request);
    assert_eq!(conflict(path(1, vec![(10, 5)], 100)), Conflict::Result);
    assert_eq!(conflict(path(1, first().exchanges, 200)), Conflict::Result);
}
