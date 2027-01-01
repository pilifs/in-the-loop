use itl_engine::{journal::{history, Journal, Store}, At, Event, Owner, Rule};
use itl_standard::{project, Agent, Archive, Client, Decision::*, Fact::*, Id, Index, Oid, Outcome,
                   Record, Source::*, View};

fn oid(digit: &str) -> Oid {
    digit.repeat(40).try_into().unwrap()
}

fn row(id: u128, source: itl_standard::Source, fact: itl_standard::Fact) -> Event<Record> {
    Event { run: 0, input: Record::new(Id(id), source, fact) }
}

fn session(id: u128, agent: u128, client: Client) -> Event<Record> {
    row(id, Harness, Session { agent: Agent { id: Id(agent), client } })
}

fn replay(events: &[Event<Record>], expected: &[itl_standard::Decision]) -> View {
    let mut owner = Owner::new(Index, 1);
    let mut decisions = Vec::new();
    owner.replay(0, events, |_, d, effects| {
        assert!(effects.is_empty());
        decisions.push(d);
    }).unwrap();
    assert_eq!(decisions, expected);
    owner.state(0).unwrap().clone()
}

#[test]
fn v1_session_bytes_and_identifier_spelling_are_stable() {
    let fixture = concat!(
        r#"{"version":1,"id":"0000000000000000000000000000000a","source":"Harness","#,
        r#""fact":{"Session":{"agent":{"id":"0000000000000000000000000000002a","client":"Codex"}}}}"#
    );
    let record = session(10, 42, Client::Codex).input;
    assert_eq!(serde_json::from_str::<Record>(fixture).unwrap(), record);
    assert_eq!(serde_json::to_string(&record).unwrap(), fixture);
    for malformed in [
        fixture.replace("000a", "000A"),
        fixture.replace("000a", "00a"),
        fixture.replace("Harness", "Shell"),
        fixture.replace("\"version\":1", "\"version\":1,\"extra\":1"),
        fixture.replace("\"agent\":", "\"extra\":1,\"agent\":"),
        fixture.replace("\"client\":", "\"extra\":1,\"client\":"),
    ] {
        assert!(serde_json::from_str::<Record>(&malformed).is_err());
    }
    for bad in ["a".repeat(39), "z".repeat(40), "B".repeat(64)] {
        assert!(Oid::try_from(bad).is_err());
    }

    // The journal's faster reader takes every kind of record from its own encoding, or a history
    // is read at the general decoder's speed again. Whatever it takes from other bytes, one of
    // them changed, dropped or doubled, the general decoder reads back from that record's
    // encoding: the journal compares that encoding with the bytes, and the reader owes the rest.
    let long = |digit: &str| Oid::try_from(digit.repeat(64)).unwrap();
    let digest: [u8; 32] = std::array::from_fn(|i| [0, 7, 10, 99, 100, 255][i % 6]);
    let kinds = [
        record,
        Record { version: u16::MAX, ..session(u128::MAX, 0, Client::Claude).input },
        session(12, 13, Client::Other).input,
        row(1, Git, Observed { commit: oid("a"), parents: vec![] }).input,
        row(2, Jj, Observed { commit: long("b"), parents: vec![long("c"), long("d")] }).input,
        row(3, Harness, Started { session: Id(1), at_ms: u64::MAX, base: None, instructions: None }).input,
        row(4, Harness, Started { session: Id(1), at_ms: 0, base: Some(oid("e")), instructions: Some(digest) }).input,
        row(5, Harness, Finished { invocation: Id(3), outcome: Outcome::Exit(i32::MIN) }).input,
        row(6, Harness, Finished { invocation: Id(3), outcome: Outcome::Signal(i32::MAX) }).input,
        row(7, Harness, Finished { invocation: Id(3), outcome: Outcome::LaunchFailed }).input,
        row(8, Operator, Linked { session: Id(1), commit: oid("f") }).input,
        row(9, Operator, Withdrawn { assertion: Id(8) }).input,
        row(10, Harness, Gap { invocation: Id(3) }).input,
        row(11, Extension, itl_standard::Fact::Extension { topic: u32::MAX, cause: Id(3), sha256: digest }).input,
    ];
    let (mut taken, mut respelled) = (0, 0);
    for kind in kinds {
        let bytes = serde_json::to_vec(&kind).unwrap();
        assert_eq!(Record::read(&bytes), Some((kind, bytes.len())));
        for at in 0..bytes.len() {
            let with = |put: &[u8], skip| [&bytes[..at], put, &bytes[at + skip..]].concat();
            for other in [with(b"0", 1), with(b"9", 1), with(b"g", 1), with(b"-", 1), with(b"\"", 1),
                          with(b"", 1), with(&bytes[at..at + 1], 0), with(b"0", 0)] {
                let Some((read, length)) = Record::read(&other) else { continue };
                let encoded = serde_json::to_vec(&read).unwrap();
                assert_eq!(serde_json::from_slice::<Record>(&encoded).ok().as_ref(), Some(&read));
                if encoded == other[..length] { taken += 1 } else { respelled += 1 }
            }
        }
    }
    assert!(taken > 1000 && respelled > 100, "{taken} {respelled}");
}

#[test]
fn retries_keep_the_first_observation_and_preserve_gaps_after_a_late_answer() {
    let begin = |id, at_ms| row(id, Harness, Started {
        session: Id(1), at_ms, base: None, instructions: None,
    });
    let end = |id, outcome| row(id, Harness, Finished { invocation: Id(3), outcome });
    let lost = begin(2, 8);
    let events = [
        lost.clone(), session(1, 7, Client::Codex), lost, begin(3, 20), begin(3, 21),
        row(4, Harness, Gap { invocation: Id(3) }),
        end(5, Outcome::Exit(0)), end(5, Outcome::Exit(0)), end(6, Outcome::Exit(0)),
        end(7, Outcome::Signal(9)), begin(8, 10), session(9, 7, Client::Claude),
    ];
    let view = replay(&events, &[
        MissingCause, Applied, Duplicate, Applied, Conflict, Applied,
        Applied, Duplicate, Duplicate, Conflict, Applied, Conflict,
    ]);
    let calls: Vec<_> = view.invocations().collect();
    assert_eq!(calls.iter().map(|c| c.at_ms).collect::<Vec<_>>(), [20, 10]);
    assert_eq!(view.invocation(Id(2)), None);
    assert_eq!(view.invocation(Id(3)), Some(calls[0]));
    assert!(calls[0].gap);
    assert_eq!(calls[0].outcome, Some(Outcome::Exit(0)));
    assert_eq!(view.record(Id(3)), Some(&events[3].input));
    assert_eq!(view.session(Id(9)), None);
    assert_eq!(view.issues(), &[
        (0, Id(2), MissingCause), (4, Id(3), Conflict), (9, Id(7), Conflict), (11, Id(9), Conflict),
    ]);
}

#[test]
fn a_withdrawal_only_retracts_the_named_claim_from_the_same_source() {
    let link = |session, commit| Linked { session: Id(session), commit: oid(commit) };
    let events = [
        row(1, Git, Observed { commit: oid("a"), parents: vec![] }),
        row(2, Jj, Observed { commit: oid("b"), parents: vec![oid("a")] }),
        session(3, 10, Client::Codex), session(4, 11, Client::Claude),
        row(5, Operator, link(3, "a")), row(6, Harness, link(4, "a")),
        row(7, Operator, link(3, "b")), row(8, Operator, link(4, "b")),
        row(9, Harness, Withdrawn { assertion: Id(5) }),
        row(10, Operator, Withdrawn { assertion: Id(5) }),
        row(11, Operator, Withdrawn { assertion: Id(5) }),
    ];
    let view = replay(&events, &[Applied, Applied, Applied, Applied, Applied, Applied,
                                 Applied, Applied, Invalid, Applied, Duplicate]);
    assert_eq!(view.parents(&oid("b")), Some([oid("a")].as_slice()));
    assert!(view.contributors(&oid("a")).map(|c| c.session).eq([Id(4)]));
    assert!(view.contributors(&oid("b")).map(|c| c.session).eq([Id(3), Id(4)]));
    assert_eq!(view.claims().count(), 4);
    assert_eq!(view.claims().find(|c| c.id == Id(5)).unwrap().withdrawn_by, Some(Id(10)));
}

#[test]
fn invalid_provenance_and_missing_causes_do_not_create_dependencies() {
    let mut future = session(1, 8, Client::Other);
    future.input.version = 2;
    let extension = |id, cause| row(id, itl_standard::Source::Extension,
        itl_standard::Fact::Extension { cause: Id(cause), topic: 5, sha256: [7; 32] });
    let observed = |parents| Observed { commit: oid("a"), parents };
    let events = [
        future, row(2, Operator, observed(vec![])),
        row(3, Git, observed(vec![oid("a")])),
        row(4, Git, observed(vec!["c".repeat(64).try_into().unwrap()])),
        row(5, Git, observed(vec![])), row(6, Jj, observed(vec![oid("b")])),
        row(7, Operator, Linked { session: Id(1), commit: oid("a") }),
        extension(8, 1), extension(9, 6), extension(10, 7), extension(11, 5),
    ];
    let view = replay(&events, &[Invalid, Invalid, Invalid, Invalid, Applied, Conflict,
                                 MissingCause, MissingCause, MissingCause, MissingCause, Opaque]);
    assert_eq!(view.session(Id(1)), None);
    assert_eq!(view.parents(&oid("a")), Some([].as_slice()));
    assert_eq!(view.issues().last(), Some(&(10, Id(11), Opaque)));
    // Every first delivery is kept and found by its ID, whatever was decided about it.
    for (n, event) in events.iter().enumerate() {
        assert_eq!(view.record(Id(n as u128 + 1)), Some(&event.input));
    }
    assert_eq!(view.record(Id(12)), None);
    // Two unrelated records make the same view in either order of arrival, and one of them alone another.
    let pair = [row(1, Git, Observed { commit: oid("a"), parents: vec![] }),
                row(2, Git, Observed { commit: oid("b"), parents: vec![] })];
    let both = replay(&pair, &[Applied, Applied]);
    assert_eq!(both, replay(&[pair[1].clone(), pair[0].clone()], &[Applied, Applied]));
    assert_ne!(both, replay(&pair[..1], &[Applied]));
}

struct Memory<'a>(&'a mut Vec<u8>);

impl Store for Memory<'_> {
    fn persist(&mut self, frame: &[u8]) -> std::io::Result<()> {
        self.0.extend_from_slice(frame);
        Ok(())
    }
}

#[test]
fn a_pinned_archive_supports_independent_views_and_detects_an_edit() {
    struct Sessions;
    impl Rule for Sessions {
        type Input = Record;
        type State = Vec<Id>;
        type Decision = ();
        type Effect = ();
        fn transition(&self, ids: &mut Vec<Id>, _: At, row: &Record, _: &mut Vec<()>) {
            if matches!(row.fact, Session { .. }) { ids.push(row.id); }
        }
    }

    let mut bytes = Vec::new();
    let id = Archive::identity("fixture");
    let events = [session(1, 9, Client::Codex), session(2, 9, Client::Codex)];
    let writer = Journal::create(Memory(&mut bytes), id, Archive).unwrap();
    let (writer, first) = writer.commit(0, &events[..1]).unwrap();
    let (writer, last) = writer.commit(1, &events[1..]).unwrap();
    drop(writer);

    let saved = history(&bytes[..], id, Archive, last.head()).unwrap();
    let index = project(&saved, Index).unwrap();
    assert_eq!(index.state(0), Some(&replay(&events, &[Applied, Applied])));
    assert_eq!(project(&saved, Sessions).unwrap().state(0).unwrap(), &[Id(1), Id(2)]);
    assert!(history(&bytes[..], id, Archive, first.head()).is_err());
    assert!(history(&bytes[..], Archive::identity("other"), Archive, last.head()).is_err());
    let changed = bytes.windows(5).position(|s| s == b"Codex").unwrap();
    bytes[changed] = b'c';
    assert!(history(&bytes[..], id, Archive, last.head()).is_err());
}

#[test]
fn a_trial_keeps_the_original_gap_and_cannot_use_a_late_prerequisite() {
    use itl_standard::workflow::{consumes, output, Trial, TrialWindow, Workflow};
    let start = |id| row(id, Harness, Started {
        session: Id(1), at_ms: 1, base: None, instructions: None,
    });
    let finish = |id, invocation| row(id, Harness, Finished {
        invocation: Id(invocation), outcome: Outcome::Exit(0),
    });
    let uses = |id, invocation, parent| Event {
        run: 0, input: consumes(Id(id), Id(invocation), Id(parent), None),
    };
    let reads = |id, invocation, parent| Event {
        run: 0, input: consumes(Id(id), Id(invocation), Id(parent), Some([7; 32])),
    };
    // A commitment this projection does not interpret: it is counted, and a prefix counts its own.
    let other = |id, cause| row(id, Extension, itl_standard::Fact::Extension { topic: 5, cause: Id(cause), sha256: [7; 32] });
    let mut bytes = Vec::new();
    let id = Archive::identity("overlap");
    let mut writer = Journal::create(Memory(&mut bytes), id, Archive).unwrap();
    let mut heads = vec![];
    for group in [
        vec![session(1, 1, Client::Other), start(2), start(3), finish(4, 3)],
        vec![finish(5, 2), other(40, 2)],
        vec![start(6), uses(7, 6, 2), finish(8, 6)],
        vec![start(9), uses(10, 9, 3), finish(11, 9)],
        vec![start(12), uses(13, 12, 9), finish(14, 12)],
        vec![row(15, Harness, Gap { invocation: Id(3) }), other(41, 3)],
        // A step is named by what was committed before the group that names it: its completion,
        // and the bytes it bound then. The same edges one group early name nothing.
        vec![start(16), finish(17, 16), Event { run: 0, input: output(Id(18), Id(16), [7; 32]) },
             start(19), uses(20, 19, 16), reads(21, 19, 16)],
        vec![start(22), uses(23, 22, 16), reads(24, 22, 16), uses(25, 22, 2)],
        vec![start(26), reads(27, 26, 12)],
    ] {
        let offset = writer.head().next;
        let (next, batch) = writer.commit(offset, &group).unwrap();
        heads.push(batch.head().clone());
        writer = next;
    }
    drop(writer);
    let saved = history(&bytes[..], id, Archive, heads.last().unwrap()).unwrap();
    let pin = |i: usize| heads[i].sha256.as_str();
    let trial = Trial::read(&saved, pin(0), pin(4), Id(12)).unwrap();
    assert_eq!(trial.updated, [Id(2)]);
    assert_eq!(trial.evidence.iter().map(|s| s.invocation).collect::<Vec<_>>(), [Id(9), Id(12)]);
    assert_eq!(trial.excluded_starts, 1);
    assert!(trial.parent.steps[0].outcome.is_none());
    assert!(!trial.parent.steps[1].gap);
    let whole = Workflow::read(&saved).unwrap();
    assert!(whole.steps[1].gap);
    assert_eq!((trial.parent.opaque, trial.extra_opaque, whole.opaque), (0, 1, 2));
    let edges = |id| whole.steps.iter().find(|s| s.invocation == Id(id))
        .map(|s| (s.context.clone(), s.inputs.clone(), s.gap)).unwrap();
    assert_eq!(edges(19), (vec![], vec![], true));
    assert_eq!(edges(22), (vec![Id(16), Id(2)], vec![Id(16)], false));
    assert_eq!(edges(26), (vec![], vec![], true));
    assert!(Workflow::at(&saved, "absent").is_err());
    // The view handed back with a prefix is the view of exactly that prefix: a reader of both replays once.
    for (count, head) in heads.iter().enumerate() {
        let (workflow, index) = Workflow::at_with_view(&saved, &head.sha256).unwrap();
        assert_eq!(workflow.steps, Workflow::at(&saved, &head.sha256).unwrap().steps);
        let mut alone = Owner::new(Index, 1);
        for (events, _) in saved.groups().take(count + 1) {
            alone.replay(alone.next_offset(), events, |_, _, _| {}).unwrap();
        }
        assert_eq!(index.state(0), alone.state(0));
        assert_eq!(index.next_offset(), alone.next_offset());
    }
    // A pair of prefixes is read in one replay, the earlier copied on the way: each is the prefix read alone.
    for (i, j) in (0..heads.len()).flat_map(|i| (0..heads.len()).map(move |j| (i, j))) {
        let Ok(window) = TrialWindow::read(&saved, pin(i), pin(j)) else {
            assert!(i > j);
            continue;
        };
        assert!(i <= j);
        for (prefix, head) in [(window.parent(), pin(i)), (window.later(), pin(j))] {
            let alone = Workflow::at(&saved, head).unwrap();
            assert_eq!((&prefix.revision, &prefix.steps, prefix.opaque, &prefix.arrivals),
                       (&alone.revision, &alone.steps, alone.opaque, &alone.arrivals));
        }
    }
    let many = Trial::read_many(&saved, pin(0), pin(4), &[Id(9), Id(12)]).unwrap();
    assert_eq!(many.additional, [Id(12)]);
    assert_eq!(many.evidence, trial.evidence);
    assert_eq!(many.excluded_starts, 1);
    for extra in [12, 6, 3, 55] {
        assert!(Trial::read_many(&saved, pin(0), pin(4), &[Id(12), Id(extra)]).is_err());
    }
    assert!(Trial::read_many(&saved, pin(0), pin(4), &[]).is_err());
    assert!(Trial::read(&saved, pin(0), pin(4), Id(6)).is_err());
    assert!(Trial::read(&saved, pin(0), pin(4), Id(2)).is_err());
    assert!(Trial::read(&saved, pin(0), pin(5), Id(12)).is_err());
    assert!(Trial::read(&saved, pin(4), pin(0), Id(12)).is_err());
}

#[test]
fn sharing_a_sync_preserves_earliest_pick_and_the_pinned_prefix() -> std::io::Result<()> {
    use itl_engine::{journal::simulation::Memory, selection::{Decision, Order}};
    use itl_standard::workflow::Workflow;

    let start = |id| row(id, Harness, Started {
        session: Id(1), at_ms: 1, base: None, instructions: None,
    });
    let finish = |id, invocation| row(id, Harness, Finished {
        invocation: Id(invocation), outcome: Outcome::Exit(0),
    });
    let starts = [session(1, 10, Client::Codex), start(2), start(3)];
    let finishes = [finish(4, 2), finish(5, 3)];
    let id = Archive::identity("grouped-pick");
    let new = || Journal::create(Memory::default(), id, Archive);
    let choose = |writer: &Journal<Archive, Memory>| {
        let saved = history(writer.bytes(), id, Archive, writer.head()).unwrap();
        Workflow::read(&saved).unwrap().pick(Id(8), Order::Earliest, &[Id(3), Id(2)]).unwrap()
    };

    // Combining the finishes into one logical group would change the result.
    let (merged, _) = new()?.commit(0, &starts)?;
    let (merged, _) = merged.commit(3, &finishes)?;
    assert_eq!(choose(&merged).decision, Decision::Tie(vec![0, 1]));

    let (serial, a) = new()?.commit(0, &starts)?;
    let (serial, b) = serial.commit(3, &finishes[..1])?;
    let (serial, c) = serial.commit(4, &finishes[1..])?;
    let pick = choose(&serial);
    assert_eq!(pick.winner(), Some(Id(2)));
    let seal: Vec<_> = pick.records(&[Id(6), Id(7)]).unwrap().into_iter()
        .map(|input| Event { run: 0, input }).collect();
    let (serial, d) = serial.commit(5, &seal)?;

    let groups: &[&[_]] = &[&starts, &finishes[..1], &finishes[1..], &seal];
    let (shared, receipts) = new()?.commit_groups(0, groups, |_, _| Ok(()))?;
    assert_eq!(shared.bytes(), serial.bytes());
    assert!(receipts.iter().map(|r| r.head()).eq([a.head(), b.head(), c.head(), d.head()]));
    let saved = history(shared.bytes(), id, Archive, shared.head())?;
    let early = Workflow::at(&saved, &b.head().sha256).unwrap();
    assert_eq!(early.steps[0].outcome, Some(Outcome::Exit(0)));
    assert_eq!(early.steps[1].outcome, None);
    assert_eq!(Workflow::read(&saved).unwrap().steps[2].pick.as_ref(), Some(&pick));
    Ok(())
}

#[test]
fn a_pick_binds_the_visible_prefix_and_exposes_a_tied_group() {
    use itl_engine::selection::{Decision, Order};
    use itl_standard::workflow::{TrialWindow, Workflow};
    let start = |id| row(id, Harness, Started {
        session: Id(1), at_ms: 100 - id as u64, base: None, instructions: None,
    });
    let finish = |id, invocation, status| row(id, Harness, Finished {
        invocation: Id(invocation), outcome: Outcome::Exit(status),
    });
    let id = Archive::identity("selections");
    let make = |groups: &[Vec<Event<Record>>]| {
        let mut bytes = Vec::new();
        let mut writer = Journal::create(Memory(&mut bytes), id, Archive).unwrap();
        for group in groups {
            let offset = writer.head().next;
            writer = writer.commit(offset, group).unwrap().0;
        }
        let head = writer.head().clone();
        drop(writer);
        history(&bytes[..], id, Archive, &head).unwrap()
    };
    let empty = make(&[]);
    let head = &empty.head().sha256;
    let same = TrialWindow::read(&empty, head, head).unwrap();
    assert!(same.parent().steps.is_empty() && same.later().steps.is_empty());

    let mut groups = vec![
        vec![session(1, 2, Client::Other), start(2), start(3), start(4), start(5), start(6)],
        vec![finish(7, 3, 1)], vec![finish(8, 4, 0), finish(9, 5, 0)],
        vec![finish(10, 2, 0), finish(11, 4, 0)],
    ];
    let parent = Workflow::read(&make(&groups)).unwrap();
    let ids = [Id(2), Id(3), Id(4), Id(5), Id(6)];
    let first = |items: &[Id]| parent.pick(Id(20), Order::Earliest, items);
    assert_eq!(first(&ids).unwrap().decision, Decision::Tie(vec![2, 3]));
    assert_eq!(first(&ids[..3]).unwrap().winner(), Some(Id(4)));
    assert_eq!(first(&[Id(3), Id(6)]).unwrap().decision, Decision::Empty);
    assert_eq!(parent.pick(Id(20), Order::Listed, &ids).unwrap().winner(), Some(Id(2)));
    for bad in [vec![Id(3), Id(3)], vec![Id(1)], vec![Id(90)], vec![]] {
        assert!(first(&bad).is_err());
    }
    let original = first(&ids).unwrap();
    let records = original.records(&[Id(12), Id(13), Id(14), Id(15), Id(16)]).unwrap();
    let batch = records.into_iter().map(|input| Event { run: 0, input }).collect::<Vec<_>>();
    let mut reordered = batch.clone();
    reordered.swap(0, 1);
    for altered in [reordered, batch[1..].to_vec(), batch[..5].to_vec()] {
        groups.push(altered);
        assert!(Workflow::read(&make(&groups)).is_err());
        groups.pop();
    }
    groups.push(batch.clone());
    groups.push(vec![finish(21, 6, 0)]);
    groups.push(batch.clone());
    let w = Workflow::read(&make(&groups)).unwrap();
    assert_eq!(w.steps.len(), 6);
    assert!(w.steps[5].gap);
    assert_eq!(w.steps[5].pick.as_ref(), Some(&original));
    assert_eq!(original.candidates[4].outcome, None);
    assert_eq!(w.steps[4].outcome, Some(Outcome::Exit(0)));
    let mut suffix = vec![vec![session(25, 2, Client::Other)]];
    let initial = make(&suffix);
    suffix.extend_from_slice(&groups[..4]);
    let staged = Workflow::read(&make(&suffix)).unwrap();
    let choice = staged.pick(Id(20), Order::Listed, &ids).unwrap();
    let entries = choice.records(&[Id(12), Id(13), Id(14), Id(15), Id(16)]).unwrap();
    suffix.push(entries.into_iter().map(|input| Event { run: 0, input }).collect());
    suffix.push(vec![finish(21, 6, 0)]);
    let full = make(&suffix);
    let trial = itl_standard::workflow::Trial::read(
        &full, &initial.head().sha256, &full.head().sha256, Id(20)).unwrap();
    assert!(trial.parent.arrivals.is_empty());
    assert_eq!(trial.arrivals[&Id(6)].at, 6);
    // The same choice with a parent that already contains the pending
    // start must keep that original gap even after the worker returns.
    let parent = &staged.revision;
    let selected = make(&suffix[..6]);
    let pick = |h: &itl_engine::journal::History<Archive>|
        itl_standard::workflow::Trial::read(h, parent, &h.head().sha256, Id(20)).unwrap();
    // The candidate was still pending at the pick. Only the later
    // prefix sees the arrival, including when we revisit the same head.
    for first in [&selected.head().sha256, &full.head().sha256] {
        let window = TrialWindow::read(&full, first, &full.head().sha256).unwrap();
        assert_eq!(window.parent().arrivals, Workflow::at(&full, first).unwrap().arrivals);
        assert_eq!(window.later().arrivals, Workflow::read(&full).unwrap().arrivals);
        assert_eq!(window.later().arrivals[&Id(6)].at, 6);
        assert_eq!(window.parent().arrivals.is_empty(), *first == selected.head().sha256);
    }
    let at_pick = pick(&selected);
    let later = pick(&full);
    assert_eq!(at_pick.evidence, later.evidence);
    assert_eq!(later.updated, [Id(6)]);
    assert!(later.arrivals.is_empty() && later.parent.steps[4].outcome.is_none());
    // A separate direct use of that completion still makes attachment unsafe.
    suffix.push(vec![start(30), Event { run: 0,
        input: itl_standard::workflow::consumes(Id(31), Id(30), Id(6), None) }]);
    let both = make(&suffix);
    for roots in [[Id(20), Id(30)], [Id(30), Id(20)]] {
        assert!(itl_standard::workflow::Trial::read_many(&both, parent, &both.head().sha256, &roots).is_err());
    }
    groups.remove(4);
    assert!(Workflow::read(&make(&groups)).is_err());
}

#[test]
fn a_conversation_marker_binds_an_adjacent_use_of_a_completed_turn() {
    use itl_standard::workflow::{continuation, consumes, Conversation, Workflow};
    let start = |id| row(id, Harness, Started {
        session: Id(1), at_ms: 0, base: None, instructions: None,
    });
    let finish = |outcome| row(3, Harness, Finished { invocation: Id(2), outcome });
    let group = vec![session(1, 8, Client::Other), start(2), finish(Outcome::Exit(1))];
    let [edge, marker] = continuation([Id(5), Id(6)], Id(4), Id(2)).map(|input| Event { run: 0, input });
    let another = Event { run: 0, input: consumes(Id(7), Id(4), Id(2), None) };
    let replay = |groups: &[Vec<Event<Record>>]| {
        let id = Archive::identity("context");
        let mut bytes = Vec::new();
        let mut writer = Journal::create(Memory(&mut bytes), id, Archive).unwrap();
        for rows in groups {
            let offset = writer.head().next;
            writer = writer.commit(offset, rows).unwrap().0;
        }
        let head = writer.head().clone();
        drop(writer);
        Workflow::read(&history(&bytes[..], id, Archive, &head).unwrap())
    };
    let request = |id| Event { run: 0, input: itl_standard::workflow::request(Id(id), Id(4), [3; 32]) };
    let guarded = vec![start(4), request(10)];
    let projected = replay(&[group.clone(), guarded.clone(), guarded.clone()]).unwrap();
    assert_eq!(projected.steps[1].request, Some("03".repeat(32)));
    assert!(replay(&[group.clone(), vec![start(4)], vec![request(10)]]).is_err());
    assert!(replay(&[group.clone(), vec![start(4), request(10), request(11)]]).is_err());
    let pair = vec![start(4), edge.clone(), marker.clone()];
    let w = replay(&[group.clone(), pair.clone(), pair.clone()]).unwrap();
    assert_eq!(w.steps[1].context, [Id(2)]);
    assert_eq!(w.steps[1].conversation, Some(Conversation { previous: Id(2), also_used: false }));
    let mut both = pair.clone();
    both.insert(1, another.clone());
    let w = replay(&[group.clone(), both]).unwrap();
    assert_eq!(w.steps[1].context, [Id(2)]);
    assert!(w.steps[1].conversation.unwrap().also_used);
    // Without the marker an older declaration is still a hard dependency.
    let w = replay(&[group.clone(), pair[..2].to_vec()]).unwrap();
    assert_eq!(w.steps[1].context, [Id(2)]);
    assert!(w.steps[1].conversation.is_none());
    let other = continuation([Id(8), Id(9)], Id(4), Id(2)).map(|input| Event { run: 0, input });
    for groups in [
        vec![group.clone(), vec![start(4), marker.clone()]],
        vec![group.clone(), vec![start(4), another, marker.clone()]],
        vec![group.clone(), pair[..2].to_vec(), vec![marker]],
        vec![group.clone(), [pair.clone(), other.to_vec()].concat()],
        vec![group[..2].to_vec(), pair.clone()],
        vec![[group.clone(), pair.clone()].concat()],
        vec![vec![group[0].clone(), start(2), finish(Outcome::LaunchFailed)], pair],
    ] {
        assert!(replay(&groups).is_err());
    }
}
