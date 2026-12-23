use super::*;
use itl_work::{Filter, Reason, State};
use serde_json::{json, Value};

thread_local! {
    #[allow(clippy::type_complexity)]
    pub(super) static STOP: RefCell<Option<Box<dyn FnMut(&str) -> Result<()>>>> = const { RefCell::new(None) };
}

// Syncs cost nothing in memory. No test here can show what a power cut does.
struct Temp(PathBuf);

impl Temp {
    fn new() -> Self {
        let shm = Path::new("/dev/shm");
        let base = if shm.is_dir() { shm.to_owned() } else { std::env::temp_dir() };
        let dir = base.join(format!("itl-work-{}", fresh().unwrap()));
        DirBuilder::new().mode(0o700).create(&dir).unwrap();
        Self(dir)
    }

    fn journal(&self) -> Shared { limit(Shared::create(&self.0.join("j")).unwrap()) }
}

impl Drop for Temp {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
}

fn limit(shared: Shared) -> Shared { shared.limited(Limits { entries: 3, bytes: 1 << 20 }) }

/// The folder's name is the journal's ID, so a copy needs a parent of its own.
fn copy(from: &Path, to: &Path) {
    DirBuilder::new().mode(0o700).create(to).unwrap();
    for file in fs::read_dir(from).unwrap() {
        let file = file.unwrap();
        let to = to.join(file.file_name());
        if file.path().is_dir() { copy(&file.path(), &to) } else { fs::copy(file.path(), to).unwrap(); }
    }
}

fn ask(id: String, changes: Value) -> Request {
    serde_json::from_value(json!({"id": id, "by": {"kind": "service", "id": "test", "known": "process"}, "changes": changes})).unwrap()
}

fn request(id: usize, changes: Value) -> Request { ask(format!("r{id}"), changes) }

fn merge(mut value: Value, more: Value) -> Value {
    value.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
    value
}

fn kinds() -> Value {
    json!([{"declare": {"kind": "K", "version": 1, "role": "input", "optional": {"run": "name"}, "keys": {"run": "run"}, "latest": true}},
        {"declare": {"kind": "Run", "version": 1, "role": "decision"}}])
}

fn event(kind: &str, id: &str, inputs: Value, consumers: Value) -> Value {
    json!({"id": id, "kind": kind, "version": 1, "item": kind, "actor": {"kind": "unknown"}, "inputs": inputs, "consumers": consumers})
}

/// One of each change, with work that spans several segments.
fn script() -> Vec<Request> {
    let known = |id: &str, consumers: Value| {
        let mut event = event("K", id, json!([]), consumers);
        event["data"] = json!({"run": "a"});
        json!({"record": event})
    };
    let mut command = event("Run", "x", json!(["e1"]), json!(["c"]));
    command["expect"] = json!(0);
    let claim = json!([{"claim": {"consumer": "c", "seconds": 5}}]);
    let settle = |event: &str, claim: usize, outcome: &str| json!([{"settle": {
        "consumer": "c", "event": event, "claim": format!("r{claim}"), "outcome": outcome, "note": "e1"}}]);
    [
        json!([kinds()[0], kinds()[1], known("e1", json!(["c", "d"]))]),
        claim.clone(),
        json!([{"issue": command}, known("e2", json!(["c"]))]),
        settle("e1", 1, "done"),
        claim.clone(),
        json!([{"put": {"name": "cursor", "value": 1, "expect": 0}}, {"cover": {"consumer": "d", "event": "e1"}}]),
        settle("x", 4, "retry"),
        json!([{"answer": {"command": "x", "state": "completed", "answer": "e2"}}]),
        json!([{"claim": {"consumer": "c", "seconds": 5, "limit": 9}}]),
        json!([{"release": {"consumer": "c", "event": "e2", "claim": "r8"}}]),
        settle("x", 8, "blocked"),
        json!([{"retry": {"consumer": "c", "event": "x"}}, {"pause": {}}]),
        json!([{"activate": {}}]),
        claim,
        settle("x", 13, "done"),
    ].into_iter().enumerate().map(|(i, changes)| request(i, changes)).collect()
}

fn replies(applied: &Applied) -> Value { serde_json::to_value(&applied.replies).unwrap() }

#[test]
fn a_writer_that_stops_at_any_point_loses_and_repeats_nothing() {
    let temp = Temp::new();
    let shared = temp.journal();
    let script = script();
    // Freeze the folder at every point that the writer passes.
    let stops = Rc::new(RefCell::new(Vec::new()));
    let mut control = Vec::new();
    for (i, request) in script.iter().enumerate() {
        let (stops, base, live) = (stops.clone(), temp.0.clone(), shared.path().to_owned());
        STOP.set(Some(Box::new(move |point| {
            let mut stops = stops.borrow_mut();
            let folder = base.join(stops.len().to_string());
            DirBuilder::new().mode(0o700).create(&folder).unwrap();
            copy(&live, &folder.join("j"));
            stops.push((i, point.to_owned(), folder.join("j")));
            Ok(())
        })));
        control.push(shared.apply(request, 0).unwrap());
        assert!(control[i].warning.is_none(), "{:?}", control[i].warning);
    }
    STOP.set(None);
    let end = shared.audit().unwrap();
    assert_eq!((end.entries as usize, end.segments), (script.len(), 6));
    let points = ["decided", "committed", "logged", "compacted", "staged", "prepared", "activated", "switched"];
    for point in points { assert!(stops.borrow().iter().filter(|(_, p, _)| p == point).count() >= 5, "{point}"); }

    for (i, point, folder) in stops.borrow().iter() {
        let again = limit(Shared::open(folder.clone()).unwrap());
        for (n, request) in script.iter().enumerate().skip(*i) {
            let applied = again.apply(request, 0).unwrap();
            // Only the interrupted request can already be there.
            assert_eq!(applied.repeated, n == *i && point != "decided", "request {n} after {point} in {i}");
            assert_eq!(replies(&applied), replies(&control[n]), "request {n} after {point} in {i}");
            assert_eq!(applied.warning, None, "request {n} after {point} in {i}");
        }
        // The same digest means the same entries in the same order.
        assert_eq!(again.audit().unwrap().head, end.head, "after {point} in {i}");
    }
}

fn active(shared: &Shared) -> PathBuf {
    let number = segments::active(shared.path().join("journal")).unwrap();
    let number = serde_json::to_value(number).unwrap()["number"].as_u64().unwrap();
    shared.path().join(format!("journal/{number:016x}/events"))
}

fn named(dir: &Path, end: &str) -> Vec<PathBuf> {
    fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.to_str().unwrap().ends_with(end)).collect()
}

#[test]
fn unfinished_writes_are_redone_and_lost_entries_are_noticed() {
    let temp = Temp::new();
    let shared = temp.journal().limited(Limits { entries: 99, bytes: 1 << 20 });
    let script = script();
    for request in &script[..4] { shared.apply(request, 0).unwrap(); }
    let sizes = |shared: &Shared| (fs::read(active(shared)).unwrap(), fs::read(&named(&made(shared.path()), ".log")[0]).unwrap());
    let before = sizes(&shared);
    let applied = shared.apply(&script[4], 0).unwrap();
    let after = sizes(&shared);
    let next = shared.apply(&script[5], 0).unwrap().head;
    // A repeat names the head it left behind, never one its caller has not read.
    assert_eq!(shared.apply(&script[4], 0).unwrap().head, applied.head);
    let (events, log) = (active(&shared), named(&made(shared.path()), ".log").remove(0));
    let restore = |cut: usize, rows: usize, zeros: usize| {
        for (file, whole, start, cut) in [(&events, &after.0, before.0.len(), cut), (&log, &after.1, before.1.len(), rows)] {
            let zero = |from: usize, to: usize| [&whole[..from], &vec![0; to - from], &whole[to..]].concat();
            let lost = whole.len() - cut;
            fs::write(file, match zeros { 0 => whole[..cut].to_vec(), 2 if lost > 0 => zero(start, start + lost.max(5)), _ => zero(cut, whole.len()) }).unwrap();
        }
    };
    // Cut the journal anywhere in the new entry, or the log anywhere in its new
    // line. After a power cut, zeros can take the place of what is missing, at
    // the end or at the start.
    let (e, l) = (before.0.len()..after.0.len(), before.1.len()..after.1.len());
    let cuts = e.clone().step_by(e.len() / 9).chain([e.end - 1]).map(|cut| (cut, l.start, false))
        .chain(l.clone().step_by(l.len() / 9).chain([l.end - 1]).map(|cut| (e.end, cut, true)));
    for ((cut, rows, repeated), zeros) in cuts.flat_map(|cut| [0, 1, 2].map(|zeros| (cut, zeros))) {
        restore(cut, rows, zeros);
        let again = shared.apply(&script[4], 0).unwrap();
        assert_eq!((again.repeated, &again.head, replies(&again)), (repeated, &applied.head, replies(&applied)), "{cut} {rows} {zeros}");
        // The next request leaves a log that needs no more help.
        assert_eq!(shared.apply(&script[5], 0).unwrap().head, next);
        assert_eq!(shared.read(|_, view| Ok(view.late.len())).unwrap().0, 0, "{cut} {rows} {zeros}");
        shared.audit().unwrap();
    }
    // The last entry is complete but has no proof of a successful sync.
    // A read without permission to rewrite it cannot promise it or log it.
    restore(e.end, l.start, 0);
    fs::set_permissions(&events, std::os::unix::fs::PermissionsExt::from_mode(0o400)).unwrap();
    if File::options().write(true).open(&events).is_err() {
        let lost = shared.read(|draft, _| draft.count()).unwrap_err();
        assert!(matches!(lost.fault, Fault::Storage(Trouble::Io(_))), "{lost:?}");
        assert_eq!(fs::read(&log).unwrap(), before.1);
    }
    fs::set_permissions(&events, std::os::unix::fs::PermissionsExt::from_mode(0o600)).unwrap();
    assert_eq!(shared.read(|_, view| Ok(view.head.clone())).unwrap().0.sha256, applied.head);
    // A missing first or second line invalidates all the later rows.
    restore(e.end, l.end, 0);
    let lines: Vec<_> = after.1.split_inclusive(|b| *b == b'\n').collect();
    for missing in [0, 1] {
        fs::write(&log, [&lines[..missing], &lines[missing + 1..]].concat().concat()).unwrap();
        // Somebody who may only read cannot write them again, but gets an answer.
        // The first question leaves its rows for the next one.
        for (mode, late) in [(0o400, lines.len() - missing), (0o600, 0)] {
            fs::set_permissions(&events, std::os::unix::fs::PermissionsExt::from_mode(mode)).unwrap();
            assert_eq!(shared.read(|_, view| Ok(view.late.len())).unwrap().0, late);
        }
        assert_eq!(shared.audit().unwrap().head, applied.head);
    }
    // The log shows that the entry was there, so its loss is damage.
    for zeros in [1, 0] {
        restore(before.0.len(), after.1.len(), zeros);
        let lost = shared.apply(&script[5], 0).unwrap_err();
        assert!(matches!(lost.fault, Fault::Storage(Trouble::Journal(_))), "{lost:?}");
        assert!(shared.read(|draft, _| draft.consumers()).is_err());
    }
    // A rebuild must not discard the log that proves the journal was cut.
    fs::remove_file(made(shared.path()).join("tip")).unwrap();
    let lost = shared.apply(&script[5], 0).unwrap_err();
    assert!(matches!(lost.fault, Fault::Storage(Trouble::Journal(_))), "{lost:?}");
    assert_eq!(fs::read(&log).unwrap(), after.1);
}

/// One flipped bit in an entry's length can make everything after it look
/// like one unfinished write. It must not vanish, least of all quietly.
#[test]
fn a_damaged_length_drops_nothing() {
    let temp = Temp::new();
    let shared = temp.journal().limited(Limits { entries: 99, bytes: 1 << 20 });
    let script = script();
    for request in &script[..6] { shared.apply(request, 0).unwrap(); }
    let (good, events, rows) = (shared.audit().unwrap(), active(&shared), made(shared.path()));
    let whole = fs::read(&events).unwrap();
    let places = shared.read(|_, view| {
        let (mut places, mut at) = (vec![], view.tip.active().0);
        while at < view.end { places.push(whole.len() - (view.end - at) as usize); at = view.group(at)?.end; }
        Ok(places)
    }).unwrap().0;
    assert_eq!(places.len(), 6);
    for (place, (byte, bit)) in places.iter().flat_map(|place| [(2, 1), (1, 64), (0, 1)].map(|flip| (place, flip))) {
        let mut damaged = whole.clone();
        damaged[place + byte] ^= bit;
        for without_rows in [false, true] {
            fs::write(&events, &damaged).unwrap();
            if without_rows { fs::remove_dir_all(&rows).unwrap(); }
            let journal = |trouble: &Trouble| matches!(trouble, Trouble::Journal(_));
            assert!(shared.audit().is_err_and(|trouble| journal(&trouble) || without_rows));
            let read = shared.read(|draft, _| { for id in ["e1", "x", "e2"] { draft.show(id)?.unwrap(); } Ok(()) });
            // The rows can still answer what does not need the damaged entry. Nothing is ever missing from an answer.
            assert_eq!(read.is_err(), without_rows || [places[0], places[2]].contains(place), "{place} {byte}");
            for error in read.err().into_iter().chain([shared.apply(&script[6], 0).unwrap_err()]) {
                assert!(matches!(&error.fault, Fault::Storage(trouble) if journal(trouble)), "{place} {byte}: {error:?}");
            }
            assert_eq!(fs::read(&events).unwrap(), damaged);
            fs::write(&events, &whole).unwrap();
            shared.read(|draft, _| draft.consumers()).unwrap();
            assert_eq!(shared.audit().unwrap(), good, "{place} {byte}");
        }
    }
}

#[test]
fn damaged_rows_are_made_again_and_a_damaged_journal_is_refused() {
    let temp = Temp::new();
    let shared = temp.journal();
    let rows = made(shared.path());
    let script = script();
    shared.apply(&script[0], 0).unwrap();
    // Before the first rotation no table points into the missing folder.
    fs::remove_dir_all(&rows).unwrap();
    assert!(shared.apply(&script[1], 0).unwrap().warning.is_some());
    assert_eq!(named(&rows, ".log").len(), 1);
    for request in &script[2..] { shared.apply(request, 0).unwrap(); }
    let good = shared.audit().unwrap();
    // A readable tip that lost its table list must not let a duplicate
    // request into the journal.
    let mut incomplete = Tip::load(shared.path()).unwrap();
    incomplete.tables.clear();
    incomplete.save(shared.path()).unwrap();
    assert!(shared.apply(&script[0], 0).unwrap().repeated);
    assert_eq!(shared.audit().unwrap(), good);
    let mut incomplete = Tip::load(shared.path()).unwrap();
    incomplete.segments.remove(incomplete.segments.len() - 2);
    incomplete.save(shared.path()).unwrap();
    assert!(shared.apply(&script[0], 0).unwrap().repeated);
    assert_eq!(shared.audit().unwrap(), good);
    // An audit starts at the very first entry.
    let mut incomplete = Tip::load(shared.path()).unwrap();
    incomplete.segments.remove(0);
    incomplete.save(shared.path()).unwrap();
    assert!(matches!(shared.audit(), Err(Trouble::Journal(_))));
    shared.rebuild().unwrap();
    assert_eq!(shared.audit().unwrap(), good);
    let flip = |path: &Path, at: usize| {
        let bytes = fs::read(path).unwrap();
        let mut other = bytes.clone();
        other[at] ^= 1;
        fs::write(path, other).unwrap();
        bytes
    };
    let ask = || shared.read(|draft, view| Ok((draft.show("e1")?.unwrap().consumers[0].state, view.head().to_owned()))).unwrap();
    for (what, damage) in [
        ("table", Box::new(|| { for table in named(&rows, ".table") { flip(&table, 40); } }) as Box<dyn Fn()>),
        ("missing table", Box::new(|| for table in named(&rows, ".table") { fs::remove_file(table).unwrap() })),
        ("tip", Box::new(|| { flip(&made(shared.path()).join("tip"), 0); })),
        ("missing tip", Box::new(|| fs::remove_file(made(shared.path()).join("tip")).unwrap())),
        ("everything but the journal", Box::new(|| fs::remove_dir_all(&rows).unwrap())),
    ] {
        damage();
        let (answer, warning) = ask();
        assert_eq!(answer, (State::Done, good.head.clone()), "{what}");
        assert!(warning.is_some(), "{what}");
        let audited = shared.audit().unwrap();
        assert_eq!((&audited.head, audited.rows), (&good.head, good.rows), "{what}");
        assert!(ask().1.is_none(), "{what}");
    }
    // A sealed segment is only read for what it holds. The audit reads it all.
    let sealed = shared.path().join("journal/0000000000000000/events");
    let whole = flip(&sealed, fs::metadata(&sealed).unwrap().len() as usize - 100);
    assert!(ask().1.is_none());
    assert!(matches!(shared.audit(), Err(Trouble::Journal(_))));
    fs::write(&sealed, whole).unwrap();
    let events = active(&shared);
    flip(&events, fs::metadata(&events).unwrap().len() as usize - 100);
    let request = request(99, json!([{"pause": {}}]));
    assert!(matches!(shared.apply(&request, 0).unwrap_err().fault, Fault::Storage(Trouble::Journal(_))));
}

#[test]
fn the_first_actor_lookup_rebuilds_rows_from_before_the_actor_index() {
    let temp = Temp::new();
    let shared = temp.journal();
    let mut known = event("K", "e", json!([]), json!([]));
    known["actor"] = json!({"kind": "service", "id": "Worker", "known": "process"});
    shared.apply(&request(0, json!([kinds()[0], {"record": known}])), 0).unwrap();
    let before = shared.audit().unwrap();
    // Simulate rows left by the earlier writer, which had no actor index
    // and kept its tables and log under rows/ with the tip next to it.
    let old = shared.path().join("rows");
    fs::rename(made(shared.path()), &old).unwrap();
    fs::rename(old.join("tip"), shared.path().join("tip")).unwrap();
    let log = named(&old, ".log").remove(0);
    let mut line = Line::read(&fs::read(&log).unwrap()).unwrap();
    line.rows.retain(|(key, _)| !key.starts_with("k\tactor\t"));
    fs::write(&log, line.text()).unwrap();

    let check = request(1, json!([{"check": {"keys": {"actor": "Worker"}, "after": 0}}, {"pause": {}}]));
    assert!(matches!(shared.apply(&check, 0), Err(Failed { fault: Fault::Refused(Reason::NewerEvent, _), .. })));
    let filter = Filter { keys: [("actor".into(), "Worker".into())].into(), ..Filter::default() };
    assert_eq!(shared.read(|draft, _| draft.list(&filter)).unwrap().0[0].event.id, "e");
    assert_eq!(shared.audit().unwrap(), before);
    assert_eq!(fs::read_to_string(log).unwrap(), line.text());
}

#[test]
fn a_tip_that_lost_one_of_its_tables_is_noticed() {
    let temp = Temp::new();
    let shared = temp.journal();
    // The first table is too large to be merged with the one after it.
    let many = (0..60).map(|i| json!({"record": event("K", &format!("e{i}"), json!([]), json!([]))}));
    let first = request(0, kinds().as_array().unwrap().iter().cloned().chain(many).collect());
    shared.apply(&first, 0).unwrap();
    for i in 1..6 { shared.apply(&request(i, json!([{"put": {"name": "n", "value": i, "expect": i - 1}}])), 0).unwrap(); }
    let (tip, good) = (made(shared.path()).join("tip"), shared.audit().unwrap());
    let mut whole: Value = serde_json::from_slice(&fs::read(&tip).unwrap()).unwrap();
    assert_eq!(whole["tip"]["tables"].as_array().unwrap().len(), 2);
    whole["tip"]["tables"].as_array_mut().unwrap().remove(0);
    fs::write(&tip, serde_json::to_vec(&whole).unwrap()).unwrap();
    // The first request is only in that table. Without it a repeat would count as new.
    let again = shared.apply(&first, 0).unwrap();
    assert!(again.repeated && again.warning.is_some());
    assert_eq!(shared.audit().unwrap(), good);
}

#[test]
fn a_write_that_fails_at_any_point_changes_nothing_in_the_end() {
    let temp = Temp::new();
    let script = script();
    let run = |name: String, broken: usize| {
        let folder = temp.0.join(name);
        DirBuilder::new().mode(0o700).create(&folder).unwrap();
        let shared = limit(Shared::create(&folder.join("j")).unwrap());
        let passed = Rc::new(RefCell::new(0));
        let count = passed.clone();
        STOP.set(Some(Box::new(move |_| {
            *count.borrow_mut() += 1;
            if *count.borrow() == broken { Err(Trouble::Io(io::Error::other("full"))) } else { Ok(()) }
        })));
        let (mut session, mut errors, mut warnings) = (Some(shared.session().unwrap()), 0, 0);
        for request in &script {
            let applied = session.as_mut().unwrap().apply(request, 0).ok();
            // The caller cannot tell whether it was recorded, so it asks again.
            let applied = applied.unwrap_or_else(|| {
                errors += 1;
                if errors % 2 == 0 { session = None; }
                session.get_or_insert_with(|| shared.session().unwrap()).apply(request, 0).unwrap()
            });
            warnings += usize::from(applied.warning.is_some());
        }
        drop(session);
        STOP.set(None);
        let audited = shared.audit().unwrap();
        fs::remove_dir_all(folder).unwrap();
        (audited.head, Rc::into_inner(passed).unwrap().into_inner(), errors, warnings)
    };
    let (head, points, _, _) = run("control".into(), 0);
    let mut seen = (0, 0);
    for broken in 1..=points {
        let (end, _, errors, warnings) = run(format!("broken-{broken}"), broken);
        assert_eq!((end, errors + warnings), (head.clone(), 1), "point {broken}");
        seen = (seen.0 + errors, seen.1 + warnings);
    }
    assert_eq!(seen, (2 * script.len(), points - 2 * script.len()));
}

#[test]
fn upkeep_keeps_few_files_and_hidden_rows_disappear() {
    let temp = Temp::new();
    let shared = temp.journal();
    let keep = [
        shared.path().join("operator.log"), shared.path().join("new-notes"),
        shared.path().join("1234567890abcdef.log"), shared.path().join(format!("{}.table", fresh().unwrap())),
        made(shared.path()).join("new-notes"),
    ];
    let unfinished = [shared.path().to_owned(), made(shared.path())].map(|dir| dir.join(format!("new-{}", fresh().unwrap())));
    for path in keep.iter().chain(&unfinished) { fs::write(path, b"keep").unwrap(); }
    for i in 0..60 {
        let id = format!("e{i}");
        shared.apply(&request(3 * i, json!([kinds()[0], {"record": event("K", &id, json!([]), json!(["c"]))}])), 0).unwrap();
        shared.apply(&request(3 * i + 1, json!([{"claim": {"consumer": "c", "seconds": 5}}])), 0).unwrap();
        shared.apply(&request(3 * i + 2, json!([{"settle": {"consumer": "c", "event": id, "claim": format!("r{}", 3 * i + 1), "outcome": "done"}}])), 0).unwrap();
    }
    assert_eq!(shared.audit().unwrap().segments, 61);
    for path in &keep { assert_eq!(fs::read(path).unwrap(), b"keep"); }
    assert!(!unfinished.iter().any(|path| path.exists()));
    let view = shared.read(|_, view| Ok((view.tables.len(), view.recent.len()))).unwrap().0;
    assert!(view.0 <= 4 && view.1 == 0, "{view:?}");
    // The tables, the tip and the notes. A new segment has no log yet.
    assert_eq!(fs::read_dir(made(shared.path())).unwrap().count(), view.0 + 2);
    // Work opened and finished in one segment never reaches a table as open.
    let open = shared.read(|_, view| {
        let rows = view.tables.iter().map(|table| table.scan().map(|rows| rows.filter(|r| r.as_ref().unwrap().0.starts_with("o\t")).count()));
        Ok(rows.sum::<Result<usize>>()?)
    }).unwrap().0;
    assert_eq!(open, 0);
}

#[test]
fn a_backup_needs_the_requested_head_and_its_snapshots() {
    let (temp, into) = (Temp::new(), Temp::new());
    let shared = temp.journal();
    let empty = shared.backup(&into.0).unwrap();
    for request in &script()[..6] { shared.apply(request, 0).unwrap(); }
    let full = shared.backup(&into.0).unwrap();
    assert!(!shared.backup(&into.0).unwrap().new);

    // A different, valid backup at the right path is not a copy of this head.
    let other = Temp::new();
    copy(&empty.path, &other.0.join(full.path.file_name().unwrap()));
    assert!(shared.backup(&other.0).is_err());

    // Every entry can still be read without the snapshots, but a restore
    // copies all of them and continues from the last.
    for number in 1..3 {
        let snapshot = full.path.join(format!("journal/{number:016x}/snapshot"));
        let whole = fs::read(&snapshot).unwrap();
        fs::write(&snapshot, &whole[..whole.len() - 1]).unwrap();
        assert!(verify(&full.path).is_err(), "short snapshot {number}");
        fs::remove_file(&snapshot).unwrap();
        assert!(verify(&full.path).is_err(), "missing snapshot {number}");
        fs::write(&snapshot, whole).unwrap();
    }
    assert_eq!(verify(&full.path).unwrap().head, full.audited.head);
    // A later version can say more on the label.
    let label = full.path.join("backup.json");
    let text = fs::read_to_string(&label).unwrap();
    fs::write(&label, text.replacen('{', "{\"later\":1,", 1)).unwrap();
    assert_eq!(verify(&full.path).unwrap().head, full.audited.head);
}

#[test]
fn what_a_newer_itl_wrote_is_passed_on_or_refused_but_never_called_damage() {
    let (temp, into) = (Temp::new(), Temp::new());
    let shared = temp.journal();
    let script = script();
    shared.apply(&script[0], 0).unwrap();
    // Record what this version would never write.
    let write = |entry: Value| {
        let mut session = shared.session().unwrap();
        let view = &session.view;
        let (journal, id) = (shared.path().join("journal"), Entries::identity(shared.id()));
        let (writer, _) = segments::follow(journal, id, Entries, &view.tip.active().1, &view.head, view.end).unwrap();
        let next = view.head.next;
        session.writer = Some(writer.commit(next, &[Event { run: 0, input: Json::of(&entry) }]).unwrap().0);
    };
    let entry = |id: &str, change: Value| json!({"at": 0, "request": id, "asked": "0", "by": {"kind": "unknown"}, "later": {"b": 1, "a": 2}, "changes": [change]});
    write(entry("later", json!({"recorded": {"event": event("K", "e9", json!(["e1"]), json!([])).as_object().map(|event| {
        let mut event = event.clone();
        event.remove("consumers");
        event.insert("data".into(), json!({}));
        event.insert("later".into(), json!(true));
        event
    }), "consumers": []}})));
    let seen = shared.read(|draft, view| Ok((draft.show("e9")?.is_some(), view.head().to_owned()))).unwrap().0;
    assert!(seen.0);
    // Its text is kept as it was, so copies of it are whole too.
    assert_eq!((shared.audit().unwrap().head, shared.backup(&into.0).unwrap().audited.head), (seen.1.clone(), seen.1));
    shared.apply(&script[1], 0).unwrap();

    // It stops at a change it does not know, or an entry that says it takes a newer version.
    let whole = Temp::new();
    copy(shared.path(), &whole.0.join("j"));
    let newer = merge(entry("strange", json!({"paused": {"generation": 1}})), json!({"needs": itl_work::FORMAT + 1, "itl": "4c1d"}));
    for (strange, says) in [(entry("strange", json!({"later": {}})), "Another version wrote it"), (newer, "Another version, 4c1d, wrote it")] {
        fs::remove_dir_all(shared.path()).unwrap();
        copy(&whole.0.join("j"), shared.path());
        write(strange);
        let before = fs::read(active(&shared)).unwrap();
        // Also if it has to make its rows again.
        for _ in 0..2 {
            let error = shared.apply(&script[2], 0).unwrap_err();
            assert!(matches!(&error.fault, Fault::Storage(Trouble::Setup(why)) if why.contains(says)), "{error:?}");
            assert!(matches!(shared.audit(), Err(Trouble::Setup(_) | Trouble::Rows(_))) && matches!(shared.rebuild(), Err(Trouble::Setup(_))));
            assert_eq!(fs::read(active(&shared)).unwrap(), before);
            let _ = fs::remove_dir_all(made(shared.path()));
        }
    }
}

/// Another version of itl has rows with another number. So each finds the
/// journal as the other left it, and its own rows as it left them itself.
#[test]
fn versions_take_turns_on_one_journal_with_rows_of_their_own() {
    let (temp, alone) = (Temp::new(), Temp::new());
    let (shared, control) = (temp.journal(), alone.journal());
    let rows = made(shared.path());
    let turn = |from: usize, to: usize| {
        let aside = |version: usize| shared.path().join(format!("rows-1{version}"));
        fs::rename(&rows, aside(from)).unwrap();
        if aside(to).exists() { fs::rename(aside(to), &rows).unwrap(); }
    };
    let mut again = 0;
    for (n, request) in script().iter().enumerate() {
        let applied = shared.apply(request, 0).unwrap();
        assert_eq!((applied.repeated, replies(&applied), &applied.head), (false, replies(&control.apply(request, 0).unwrap()), &control.audit().unwrap().head));
        again += usize::from(applied.warning.is_some());
        assert!(shared.apply(request, 0).unwrap().repeated);
        turn(n % 2, (n + 1) % 2);
    }
    // One makes its rows again only at first, and when the other began a new segment.
    assert!((2..=6).contains(&again), "{again}");
    // An audit does not make rows, so somebody has to ask first.
    shared.read(|draft, _| draft.consumers()).unwrap();
    assert_eq!(shared.audit().unwrap(), control.audit().unwrap());
}

#[test]
fn a_lease_can_expire_while_the_writer_waits_or_rebuilds() {
    let temp = Temp::new();
    let shared = temp.journal();
    let script = script();
    for request in &script[..3] { shared.apply(request, 0).unwrap(); }
    let before = shared.audit().unwrap();
    // Force a read failure during the decision, after the first clock reading.
    let table = named(&made(shared.path()), ".table").remove(0);
    fs::write(table, b"damaged").unwrap();
    let reads = std::cell::Cell::new(0);
    let finish = shared.apply_with_clock(&script[3], || {
        assert!(matches!(File::open(shared.path()).unwrap().try_lock(), Err(TryLockError::WouldBlock)));
        let at = reads.get() * 5000;
        reads.set(reads.get() + 1);
        at
    });
    assert_eq!(reads.get(), 2);
    assert!(matches!(finish.unwrap_err().fault, Fault::Refused(Reason::LeaseLost, _)));
    assert_eq!(shared.audit().unwrap(), before);
}

#[test]
fn many_workers_finish_each_piece_of_work_once() {
    let temp = Temp::new();
    let shared = temp.journal().limited(Limits { entries: 20, bytes: 1 << 20 });
    let events = (0..40).map(|i| json!({"record": event("K", &format!("e{i}"), json!([]), json!(["c"]))}));
    shared.apply(&request(0, kinds().as_array().unwrap().iter().cloned().chain(events).collect()), 0).unwrap();
    let dir = shared.path().to_owned();
    let workers: Vec<_> = (0..4).map(|worker| {
        let dir = dir.clone();
        std::thread::spawn(move || {
            let shared = Shared::open(dir).unwrap().limited(Limits { entries: 20, bytes: 1 << 20 });
            for i in 0.. {
                let ask = |step: &str, changes: Value| ask(format!("{worker}-{i}-{step}"), changes);
                let claimed = shared.apply(&ask("claim", json!([{"claim": {"consumer": "c", "seconds": 60}}])), 0).unwrap();
                let work = replies(&claimed)[0]["work"].clone();
                let Some(event) = work.get(0).map(|w| w["event"]["id"].clone()) else { return i };
                let settle = json!([{"settle": {"consumer": "c", "event": event, "claim": format!("{worker}-{i}-claim"), "outcome": "done"}}]);
                assert_eq!(replies(&shared.apply(&ask("settle", settle), 0).unwrap()), json!([{"changed": true}]));
            }
            unreachable!()
        })
    }).collect();
    assert_eq!(workers.into_iter().map(|w| w.join().unwrap()).sum::<usize>(), 40);
    assert_eq!(shared.audit().unwrap().entries, 81);
    let done = Filter { consumer: Some("c".into()), state: vec![State::Done], limit: 99, ..Filter::default() };
    assert_eq!(shared.read(|draft, _| Ok(draft.list(&done)?.len())).unwrap().0, 40);
    let refused = shared.apply(&request(1, json!([{"answer": {"command": "none", "state": "s"}}])), 0).unwrap_err();
    assert!(matches!(refused.fault, Fault::Refused(Reason::Unknown, _)));
}
