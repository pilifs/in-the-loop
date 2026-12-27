use super::*;
use crate::{ends::tests::content, fresh, lookup::tests::find, rows, STOP};
use itl_engine::journal::segments;
use itl_work::{Filter, Reason, State};
use serde_json::{json, Value};
use std::fs;

// Syncs cost nothing in memory. No test here can show what a power cut does.
struct Temp(PathBuf);

impl Temp {
    fn new() -> Self {
        let shm = Path::new("/dev/shm");
        let base = if shm.is_dir() { shm.to_owned() } else { std::env::temp_dir() };
        let dir = base.join(format!("itl-work-{}", fresh().unwrap()));
        folder(&dir);
        Self(dir)
    }

    fn journal(&self) -> Shared { Shared::create(&self.0.join("j")).unwrap() }
}

impl Drop for Temp {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
}

fn folder(path: &Path) { DirBuilder::new().mode(0o700).create(path).unwrap(); }

/// The folder's name is the journal's ID, so a copy needs a parent of its own.
fn copy(from: &Path, to: &Path) {
    folder(to);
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

/// Enough after that for the rows to go to a table twice.
fn more() -> impl Iterator<Item = Request> { (0..24).map(|n| request(100 + n, json!([{"put": {"name": "more", "value": n, "expect": n}}]))) }

fn replies(applied: &Applied) -> Value { serde_json::to_value(&applied.replies).unwrap() }

fn rows_of(shared: &Shared) -> PathBuf { made::<Entries>(shared.path()) }

fn named(dir: &Path, end: &str) -> Vec<PathBuf> {
    fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.to_str().unwrap().ends_with(end)).collect()
}

fn journal_trouble(fault: &Fault<Trouble>) -> bool { matches!(fault, Fault::Storage(Trouble::Journal(_) | Trouble::Missing)) }

#[test]
fn a_writer_that_stops_at_any_point_loses_and_repeats_nothing() {
    let temp = Temp::new();
    let shared = temp.journal();
    let script: Vec<_> = script().into_iter().chain(more()).collect();
    // Freeze the folder at every point that the writer passes.
    let stops = Rc::new(RefCell::new(Vec::new()));
    let mut control = Vec::new();
    for (i, request) in script.iter().enumerate() {
        let (stops, base, live) = (stops.clone(), temp.0.clone(), shared.path().to_owned());
        STOP.set(Some(Box::new(move |point| {
            let mut stops = stops.borrow_mut();
            let at = base.join(stops.len().to_string());
            folder(&at);
            copy(&live, &at.join("j"));
            stops.push((i, point.to_owned(), at.join("j")));
            Ok(())
        })));
        control.push(shared.apply(request, 0).unwrap());
        assert!(control[i].warning.is_none(), "{:?}", control[i].warning);
    }
    STOP.set(None);
    let end = shared.audit().unwrap();
    assert_eq!(end.entries as usize, script.len());
    for (point, least) in [("written", 30), ("confirmed", 30), ("logged", 30), ("compacted", 2), ("switched", 2)] {
        assert!(stops.borrow().iter().filter(|(_, p, _)| p == point).count() >= least, "{point}");
    }

    for (i, point, dir) in stops.borrow().iter() {
        let again = Shared::open(dir.clone()).unwrap();
        for (n, request) in script.iter().enumerate().skip(*i).take(3) {
            let applied = again.apply(request, 0).unwrap();
            // Only the interrupted request can already be there.
            assert_eq!(applied.repeated, n == *i, "request {n} after {point} in {i}");
            assert_eq!(replies(&applied), replies(&control[n]), "request {n} after {point} in {i}");
            assert_eq!((&applied.head, applied.warning), (&control[n].head, None), "request {n} after {point} in {i}");
        }
        // The same digest means the same entries in the same order.
        assert_eq!(again.audit().unwrap().head, control[script.len().min(i + 3) - 1].head, "after {point} in {i}");
    }
}

#[test]
fn unfinished_writes_are_redone_and_lost_entries_are_noticed() {
    let temp = Temp::new();
    let shared = temp.journal();
    let script = script();
    for request in &script[..4] { shared.apply(request, 0).unwrap(); }
    let base = temp.0.join("base");
    copy(shared.path(), &base);
    let applied = shared.apply(&script[4], 0).unwrap();
    let next = shared.apply(&script[5], 0).unwrap().head;
    // A repeat names the head it left behind, never one its caller has not read.
    assert_eq!(shared.apply(&script[4], 0).unwrap().head, applied.head);
    let whole = content(&shared.path().join("events"));
    let before = content(&base.join("events"));
    let entry = Ends::load(&base).unwrap().events as usize..shared.read(|_, view| Ok(view.group(before.len() as u64)?.end)).unwrap().0 as usize;
    // Cut the journal anywhere in the new entry, before it was confirmed. After
    // a power cut, zeros can take the place of what is missing.
    for cut in entry.clone().step_by(entry.len() / 9).chain([entry.end - 1, entry.end]) {
        for zeros in [false, true] {
            let place = temp.0.join(format!("{cut}-{zeros}"));
            folder(&place);
            let dir = place.join("j");
            copy(&base, &dir);
            fs::write(dir.join("events"), if zeros { [&whole[..cut], &vec![0; entry.end - cut]].concat() } else { whole[..cut].to_vec() }).unwrap();
            let again = Shared::open(dir).unwrap();
            let there = cut == entry.end;
            assert_eq!(again.read(|_, view| Ok(view.count())).unwrap().0, 4 + u64::from(there));
            let repeat = again.apply(&script[4], 0).unwrap();
            assert_eq!((repeat.repeated, &repeat.head, replies(&repeat)), (there, &applied.head, replies(&applied)), "{cut} {zeros}");
            assert_eq!(again.apply(&script[5], 0).unwrap().head, next);
            assert_eq!(again.audit().unwrap(), shared.audit().unwrap());
        }
    }
    // Keep the same stream ID. A power cut can leave two clean old slots
    // and old rows even though the writer confirmed the next entry.
    let place = temp.0.join("interrupted");
    folder(&place);
    let dir = place.join("j");
    copy(&base, &dir);
    let again = Shared::open(dir.clone()).unwrap();
    assert_eq!(again.read(|_, view| Ok(view.count())).unwrap().0, 4);
    fs::write(dir.join("events"), &whole[..entry.end]).unwrap();
    STOP.set(Some(Box::new(|point| if point == "written" { Err(Trouble::Busy) } else { Ok(()) })));
    let failed = again.read(|_, view| Ok(view.count()));
    STOP.set(None);
    assert!(matches!(failed, Err(Failed { fault: Fault::Storage(Trouble::Unsure(_)), .. })));
    assert_eq!(again.read(|_, view| Ok(view.count())).unwrap().0, 5);
    // What was confirmed and is gone is damage, whatever else is there. Nobody cuts anything then.
    let (events, ends) = (shared.path().join("events"), shared.path().join("ends"));
    let slots = fs::read(&ends).unwrap();
    for without in [None, Some(0), Some(1)] {
        let mut left = slots.clone();
        if let Some(slot) = without { left[slot * 4096..][..4096].fill(0); }
        fs::write(&ends, left).unwrap();
        // The rows have seen the last entry, so losing the slot that confirmed it doesn't hide that it is gone.
        for text in [whole[..entry.end].to_vec(), whole[..whole.len() - 1].to_vec(), [&whole[..whole.len() - 9], &[0; 9]].concat()] {
            let zeros = text.len() == whole.len();
            fs::write(&events, &text).unwrap();
            let newest = Ends::load(shared.path()).unwrap().head.sha256 == next;
            // With both slots this only shows once somebody reads the last entry, or adds to it.
            let lost = shared.apply(&script[6], 0).unwrap_err();
            assert!(journal_trouble(&lost.fault), "{without:?} {newest} {zeros}: {lost:?}");
            assert!(shared.read(|draft, _| draft.consumers()).is_err());
            assert_eq!(fs::read(&events).unwrap(), text);
        }
    }
    fs::write(&ends, &slots).unwrap();
    fs::write(&events, &whole).unwrap();
    assert_eq!(shared.audit().unwrap().head, next);
}

/// One flipped bit in an entry's length can make everything after it look
/// like one unfinished write. It must not vanish, least of all quietly.
#[test]
fn a_damaged_length_drops_nothing() {
    let temp = Temp::new();
    let shared = temp.journal();
    let script = script();
    for request in &script[..6] { shared.apply(request, 0).unwrap(); }
    let (good, events, rows) = (shared.audit().unwrap(), shared.path().join("events"), rows_of(&shared));
    let whole = content(&events);
    let mut at = tail::beginning(Entries::identity("j"), &Entries).unwrap().0.len();
    let mut places = vec![];
    while at < whole.len() { places.push(at); at = shared.read(|_, view| Ok(view.group(at as u64)?.end)).unwrap().0 as usize; }
    assert_eq!(places.len(), 6);
    for (place, (byte, bit)) in places.iter().flat_map(|place| [(2, 1), (1, 64), (0, 1)].map(|flip| (place, flip))) {
        let mut damaged = whole.clone();
        damaged[place + byte] ^= bit;
        for without_rows in [false, true] {
            fs::write(&events, &damaged).unwrap();
            if without_rows { fs::remove_dir_all(&rows).unwrap(); }
            assert!(matches!(shared.audit(), Err(Trouble::Journal(_))));
            let read = shared.read(|draft, _| { for id in ["e1", "x", "e2"] { draft.show(id)?.unwrap(); } Ok(()) });
            // The rows can still answer what does not need the damaged entry. Nothing is ever missing from an answer.
            assert_eq!(read.is_err(), without_rows || [places[0], places[2], places[5]].contains(place), "{place} {byte}");
            let mut faults: Vec<_> = read.err().into_iter().collect();
            // Another entry can go in as long as this one is not needed for it. A replay finds it.
            match shared.apply(&script[6], 0) { Err(error) => faults.push(error), Ok(_) => assert!(matches!(shared.audit(), Err(Trouble::Journal(_)))) }
            for error in faults { assert!(journal_trouble(&error.fault), "{place} {byte}: {error:?}"); }
            assert!(content(&events).starts_with(&damaged));
            // As it was.
            fs::remove_dir_all(shared.path()).unwrap();
            shared_again(&temp, &script[..6]);
            assert_eq!(shared.audit().unwrap(), good, "{place} {byte}");
        }
    }
}

fn shared_again(temp: &Temp, script: &[Request]) {
    let shared = temp.journal();
    for request in script { shared.apply(request, 0).unwrap(); }
}

#[test]
fn damaged_rows_are_made_again_and_a_damaged_journal_is_refused() {
    let temp = Temp::new();
    let shared = temp.journal();
    let rows = rows_of(&shared);
    let script: Vec<_> = script().into_iter().chain(more()).collect();
    shared.apply(&script[0], 0).unwrap();
    fs::remove_dir_all(&rows).unwrap();
    assert!(shared.apply(&script[1], 0).unwrap().warning.is_some());
    for request in &script[2..] { shared.apply(request, 0).unwrap(); }
    let good = shared.audit().unwrap();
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
        ("tip", Box::new(|| { flip(&rows.join("tip"), 0); })),
        ("missing tip", Box::new(|| fs::remove_file(rows.join("tip")).unwrap())),
        ("everything but the journal", Box::new(|| fs::remove_dir_all(&rows).unwrap())),
    ] {
        // Whoever only reads may leave the rows to the next one.
        damage();
        let (answer, _) = ask();
        assert_eq!(answer, (State::Done, good.head.clone()), "{what}");
        assert!(shared.apply(&script[0], 0).unwrap().repeated);
        assert_eq!(shared.audit().unwrap(), good, "{what}");
        assert!(ask().1.is_none(), "{what}");
        // Whoever writes first makes them.
        damage();
        let applied = shared.apply(&script[0], 0).unwrap();
        assert!(applied.repeated && applied.warning.is_some_and(|why| why.contains("made the rows again")), "{what}");
        assert_eq!(shared.audit().unwrap(), good, "{what}");
    }
    // An entry is only read for what it holds. The audit reads them all.
    let events = shared.path().join("events");
    let whole = flip(&events, tail::beginning(Entries::identity("j"), &Entries).unwrap().0.len() + 2000);
    assert!(shared.read(|draft, _| draft.consumers()).unwrap().1.is_none());
    assert!(matches!(shared.audit(), Err(Trouble::Journal(_))));
    assert!(matches!(shared.rebuild(), Err(Trouble::Journal(_))));
    assert_eq!(rows::load::<Value>(&rows.join("tip")).map(|tip| tip.is_object()).ok(), Some(true));
    fs::write(&events, whole).unwrap();
    shared.rebuild().unwrap();
    assert_eq!(shared.audit().unwrap(), good);
    // The last entry is read each time.
    flip(&events, content(&events).len() - 100);
    assert!(journal_trouble(&shared.apply(&request(99, json!([{"pause": {}}])), 0).unwrap_err().fault));
}

#[test]
fn an_audit_names_whole_rows_of_another_journal_and_still_misses_what_only_they_know() {
    let (temp, other) = (Temp::new(), Temp::new());
    let (shared, others) = (temp.journal(), other.journal());
    for request in &script()[..6] { shared.apply(request, 0).unwrap(); }
    let good = shared.audit().unwrap();
    let swap = || {
        fs::remove_dir_all(rows_of(&shared)).unwrap();
        folder(&rows_of(&shared));
        for file in fs::read_dir(rows_of(&others)).unwrap().map(|file| file.unwrap()) { fs::copy(file.path(), rows_of(&shared).join(file.file_name())).unwrap(); }
    };
    let more: Vec<_> = more().collect();
    for request in &more[..4] { others.apply(request, 0).unwrap(); }
    swap();
    assert!(matches!(shared.audit(), Err(Trouble::Rows(_))));
    shared.rebuild().unwrap();
    assert_eq!(shared.audit().unwrap(), good);
    // One that cannot be read says nothing of the journal either.
    shared.apply(&script()[6], 0).unwrap();
    let (log, good) = (named(&rows_of(&shared), ".log").remove(0), shared.audit().unwrap());
    fs::remove_file(&log).unwrap();
    folder(&log);
    assert!(matches!(shared.audit(), Err(Trouble::Rows(_))));
    fs::remove_dir(&log).unwrap();
    shared.rebuild().unwrap();
    assert_eq!(shared.audit().unwrap(), good);
    // No earlier copy comes back here. So if the rows know more, entries are gone, though all that is left is sound.
    for request in &more[4..8] { others.apply(request, 0).unwrap(); }
    swap();
    assert!(matches!(shared.audit(), Err(Trouble::Missing)));
}

#[test]
fn a_tip_that_lost_one_of_its_tables_is_noticed() {
    let temp = Temp::new();
    let shared = temp.journal();
    // The first table is too large to be merged with the one after it.
    let many = (0..60).map(|i| json!({"record": event("K", &format!("e{i}"), json!([]), json!([]))}));
    let first = request(0, kinds().as_array().unwrap().iter().cloned().chain(many).collect());
    shared.apply(&first, 0).unwrap();
    for request in more() { shared.apply(&request, 0).unwrap(); }
    let (tip, good) = (rows_of(&shared).join("tip"), shared.audit().unwrap());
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
        let at = temp.0.join(name);
        folder(&at);
        let shared = Shared::create(&at.join("j")).unwrap();
        let passed = Rc::new(RefCell::new(0));
        let count = passed.clone();
        STOP.set(Some(Box::new(move |_| {
            *count.borrow_mut() += 1;
            if *count.borrow() == broken { Err(Trouble::Io(io::Error::other("full"))) } else { Ok(()) }
        })));
        // One program keeps what it knows, the other starts anew.
        let (mut writer, mut errors, mut warnings) = (shared.writer(), 0, 0);
        for (n, request) in script.iter().enumerate() {
            let mut apply = || if (n + broken) % 3 > 0 { writer.one(request, || 0) } else { shared.apply(request, 0) };
            // The caller cannot tell whether it was recorded, so it asks again.
            let applied = apply().or_else(|error| { errors += 1; assert!(matches!(error.fault, Fault::Storage(Trouble::Io(_))), "{error:?}"); apply() }).unwrap();
            warnings += usize::from(applied.warning.or(writer.upkeep()).is_some());
        }
        STOP.set(None);
        let audited = shared.audit().unwrap();
        fs::remove_dir_all(at).unwrap();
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
    let rows = rows_of(&shared);
    let keep = [
        shared.path().join("operator.log"), shared.path().join("new-notes"),
        shared.path().join("1234567890abcdef.log"), shared.path().join(format!("{}.table", fresh().unwrap())), rows.join("new-notes"),
    ];
    shared.apply(&request(1000, kinds()), 0).unwrap();
    let unfinished = [shared.path().to_owned(), rows.clone()].map(|dir| dir.join(format!("new-{}", fresh().unwrap())));
    for path in keep.iter().chain(&unfinished) { fs::write(path, b"keep").unwrap(); }
    for i in 0..60 {
        let id = format!("e{i}");
        shared.apply(&request(3 * i, json!([{"record": event("K", &id, json!([]), json!(["c"]))}])), 0).unwrap();
        shared.apply(&request(3 * i + 1, json!([{"claim": {"consumer": "c", "seconds": 5}}])), 0).unwrap();
        shared.apply(&request(3 * i + 2, json!([{"settle": {"consumer": "c", "event": id, "claim": format!("r{}", 3 * i + 1), "outcome": "done"}}])), 0).unwrap();
    }
    shared.pack(true).unwrap();
    let audited = shared.audit().unwrap();
    assert_eq!((audited.entries, audited.packs), (181, 1));
    for path in &keep { assert_eq!(fs::read(path).unwrap(), b"keep"); }
    assert!(!unfinished.iter().any(|path| path.exists()));
    let tables = shared.read(|_, view| Ok(view.layers.borrow().tables.len())).unwrap().0;
    assert!(tables <= 4, "{tables}");
    // What the last new table replaced stays until the next one.
    let (old, logs) = (named(&rows, ".table").len() - tables, named(&rows, ".log").len());
    assert!(old <= 3 && logs <= 2, "{old} {logs}");
    // The lock, the tip, the notes and perhaps a table that nobody has gone on from yet.
    assert!([3, 4].contains(&(fs::read_dir(&rows).unwrap().count() - tables - old - logs)));
    // Work that was opened and finished before its rows went to a table is not there as open.
    let open = shared.read(|_, view| {
        let layers = view.layers.borrow();
        let open = |table: &rows::Table| table.scan().map(|rows| rows.filter(|row| matches!(row, Ok((key, Some(_))) if key.starts_with("o\t"))).count());
        Ok(layers.tables.iter().map(open).sum::<Result<usize>>()?)
    }).unwrap().0;
    assert!(open <= tables, "{open}");
}

/// While one makes a table of the rows, others go on. Nothing that they add is missing after that.
#[test]
fn others_write_while_the_rows_go_to_a_table() {
    let temp = Temp::new();
    let shared = temp.journal();
    let put = |n: u64| request(n as usize, json!([{"put": {"name": format!("n{n}"), "value": n, "expect": 0}}]));
    let (at, done) = (shared.path().to_owned(), Rc::new(RefCell::new(0)));
    let count = done.clone();
    STOP.set(Some(Box::new(move |reached| {
        if reached != "compacted" || *count.borrow() == 2 { return Ok(()); }
        // Enough for a table of their own, but one at a time makes them.
        *count.borrow_mut() += 1;
        let (first, at) = (1000 * *count.borrow(), at.clone());
        std::thread::spawn(move || {
            let shared = Shared::open(at).unwrap();
            for n in first..first + 30 { assert!(shared.apply(&put(n), 0).unwrap().warning.is_none()); }
        }).join().unwrap();
        Ok(())
    })));
    for n in 0..60 {
        assert!(shared.apply(&put(n), 0).unwrap().warning.is_none());
        // Every row is in the files, and no command has to look into the journal for one.
        assert_eq!(shared.read(|_, view| Ok(view.base.get().is_some())).unwrap(), (true, None));
    }
    STOP.set(None);
    assert_eq!((*done.borrow(), shared.audit().unwrap().entries), (2, 120));
    assert!(shared.read(|_, view| Ok(view.lines)).unwrap().0 < 2 * super::super::past::LINES);
}

/// A new table counts once somebody goes on from it. What does not fit the rows any more is only dropped.
#[test]
fn a_table_that_nobody_can_use_is_dropped() {
    let temp = Temp::new();
    let shared = temp.journal();
    let put = |n: u64| request(n as usize, json!([{"put": {"name": format!("n{n}"), "value": n, "expect": 0}}]));
    let (rows, mut n) = (rows_of(&shared), 0);
    let mut waiting = || {
        while !rows.join("next").exists() { shared.apply(&put(n), 0).unwrap(); n += 1; }
        (fs::read(rows.join("next")).unwrap(), named(&rows, ".table"))
    };
    // Without the upkeep, which would make a new one at once.
    let next = |what: &str| {
        assert_eq!(shared.writer().one(&put(1000 + what.len() as u64), || 0).unwrap().warning, None, "{what}");
        assert!(!rows.join("next").exists(), "{what}");
        shared.audit().unwrap();
    };
    let old = waiting().0;
    next("it fits");
    waiting();
    fs::write(rows.join("next"), &old).unwrap();
    next("one that is older");
    waiting();
    fs::write(rows.join("next"), &old[..old.len() / 2]).unwrap();
    next("half of one that is older");
    let before = waiting().1;
    let made = named(&rows, ".table").into_iter().filter(|table| !tables(&rows, "tip").contains(table)).collect::<Vec<_>>();
    assert!(!made.is_empty() && before.len() > made.len());
    for table in made { fs::remove_file(table).unwrap(); }
    next("one whose table is gone, as after an older itl");
    waiting();
    fs::remove_file(rows.join("tip")).unwrap();
    // Then all are made again.
    assert!(shared.writer().one(&put(2000), || 0).unwrap().warning.is_some());
    assert!(!rows.join("next").exists());
    shared.audit().unwrap();
}

/// The tables that a listing names.
fn tables(rows: &Path, name: &str) -> Vec<PathBuf> {
    let listing: Value = serde_json::from_slice(&fs::read(rows.join(name)).unwrap()).unwrap();
    listing["tip"]["tables"].as_array().unwrap().iter().map(|table| rows.join(table["name"].as_str().unwrap())).collect()
}

#[test]
fn a_backup_needs_the_requested_head_and_all_of_its_files() {
    let (temp, into) = (Temp::new(), Temp::new());
    let shared = temp.journal();
    let empty = shared.backup(&into.0).unwrap();
    let script: Vec<_> = script().into_iter().chain(more()).collect();
    for request in &script[..30] { shared.apply(request, 0).unwrap(); }
    shared.pack(true).unwrap();
    for request in &script[30..] { shared.apply(request, 0).unwrap(); }
    let full = shared.backup(&into.0).unwrap();
    assert_eq!((full.audited.packs, &full.audited), (1, &shared.audit().unwrap()));
    assert!(!shared.backup(&into.0).unwrap().new);

    // A different, valid backup at the right path is not a copy of this head.
    let other = Temp::new();
    copy(&empty.path, &other.0.join(full.path.file_name().unwrap()));
    assert!(shared.backup(&other.0).is_err());

    for file in fs::read_dir(full.path.join("j")).unwrap() {
        let path = file.unwrap().path();
        let whole = fs::read(&path).unwrap();
        // The second slot can be older, and nobody needs the short file that only an older itl looks for.
        if whole.is_empty() || path.ends_with("ends") { continue; }
        for damaged in [whole[..whole.len() - 1].to_vec(), [&whole[..], b"x"].concat()] {
            fs::write(&path, damaged).unwrap();
            assert!(verify(&full.path).is_err(), "{path:?}");
        }
        fs::remove_file(&path).unwrap();
        assert!(verify(&full.path).is_err(), "missing {path:?}");
        fs::write(&path, whole).unwrap();
        fs::set_permissions(&path, std::os::unix::fs::PermissionsExt::from_mode(0o600)).unwrap();
    }
    assert_eq!(verify(&full.path).unwrap(), full.audited);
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
        let ends = Ends::load(shared.path()).unwrap();
        let events = [Event { run: 0, input: Json::of(&entry) }];
        let (frame, head) = tail::frame(Entries::identity("j"), Entries, &ends.head, &events).unwrap();
        ends.commit(shared.path(), &[&frame], &[], &head).unwrap();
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
        let before = fs::read(shared.path().join("events")).unwrap();
        // Also if it has to make its rows again.
        for _ in 0..2 {
            let error = shared.apply(&script[2], 0).unwrap_err();
            assert!(matches!(&error.fault, Fault::Storage(Trouble::Setup(why)) if why.contains(says)), "{error:?}");
            assert!(matches!(shared.audit(), Err(Trouble::Setup(_))) && matches!(shared.rebuild(), Err(Trouble::Setup(_))));
            assert_eq!(fs::read(shared.path().join("events")).unwrap(), before);
            let _ = fs::remove_dir_all(rows_of(&shared));
        }
    }
    // One that cannot follow from those before it is damage, and is named although much comes after it.
    fs::remove_dir_all(shared.path()).unwrap();
    copy(&whole.0.join("j"), shared.path());
    write(entry("strange", json!({"paused": {"generation": 7}})));
    for n in 0..9 { write(merge(entry(&format!("more-{n}"), Value::Null), json!({"later": "x".repeat(600)}))); }
    let error = shared.audit().unwrap_err();
    assert!(matches!(&error, Trouble::Journal(why) if why.contains("mode out of order")), "{error:?}");
}

/// Another version of itl has rows with another number. So each finds the
/// journal as the other left it, and its own rows as it left them itself.
#[test]
fn versions_take_turns_on_one_journal_with_rows_of_their_own() {
    let (temp, alone) = (Temp::new(), Temp::new());
    let (shared, control) = (temp.journal(), alone.journal());
    let rows = rows_of(&shared);
    let turn = |from: usize, to: usize| {
        let aside = |version: usize| shared.path().join(format!("rows-1{version}"));
        fs::rename(&rows, aside(from)).unwrap();
        if aside(to).exists() { fs::rename(aside(to), &rows).unwrap(); }
    };
    let mut again = 0;
    for (n, request) in script().iter().chain(&more().collect::<Vec<_>>()).enumerate() {
        let applied = shared.apply(request, 0).unwrap();
        assert_eq!((applied.repeated, replies(&applied), &applied.head), (false, replies(&control.apply(request, 0).unwrap()), &control.audit().unwrap().head));
        again += usize::from(applied.warning.is_some());
        assert!(shared.apply(request, 0).unwrap().repeated);
        turn(n % 2, (n + 1) % 2);
    }
    // Each goes on from its own rows. Only the second one had none at first.
    assert_eq!(again, 1);
    assert_eq!(shared.audit().unwrap(), control.audit().unwrap());
}

#[test]
fn a_lease_can_expire_while_the_writer_waits_or_makes_new_rows() {
    let temp = Temp::new();
    let shared = temp.journal();
    let script = script();
    for request in script[..3].iter().cloned().chain(more()) { shared.apply(&request, 0).unwrap(); }
    let before = shared.audit().unwrap();
    // Damage that shows only during the decision, after the first look at the clock.
    let (table, mut bytes, at) = named(&rows_of(&shared), ".table").into_iter().find_map(|table| {
        let bytes = fs::read(&table).unwrap();
        find(&bytes, "leased").map(|at| (table, bytes, at))
    }).unwrap();
    bytes[at..at + 6].copy_from_slice(b"strang");
    fs::write(&table, bytes).unwrap();
    let reads = std::cell::Cell::new(0);
    let finish = shared.apply_with_clock(&script[3], || {
        assert!(matches!(File::open(shared.path()).unwrap().try_lock(), Err(fs::TryLockError::WouldBlock)));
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
    let shared = temp.journal();
    let events = (0..40).map(|i| json!({"record": event("K", &format!("e{i}"), json!([]), json!(["c"]))}));
    shared.apply(&request(0, kinds().as_array().unwrap().iter().cloned().chain(events).collect()), 0).unwrap();
    let dir = shared.path().to_owned();
    let workers: Vec<_> = (0..4).map(|worker| {
        let dir = dir.clone();
        std::thread::spawn(move || {
            let shared = Shared::open(dir).unwrap();
            for i in 0.. {
                // Some have another version of itl. Each still gets its own answer.
                let ask = |step: &str, changes: Value| Request { itl: Some(format!("v{}", worker % 2)), ..ask(format!("{worker}-{i}-{step}"), changes) };
                let claimed = shared.apply(&ask("claim", json!([{"claim": {"consumer": "c", "seconds": 60}}])), 0).unwrap();
                assert!(!claimed.repeated);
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

/// Whoever has the lock decides for others as they would themselves, and only
/// if they have the same version of itl. Refusals arrive as such.
#[test]
fn others_that_wait_get_their_own_answer_from_one_write() {
    let temp = Temp::new();
    let shared = temp.journal();
    shared.apply(&request(0, kinds()), 0).unwrap();
    let turns = || Ends::load(shared.path()).unwrap().turns();
    let before = turns();
    let first = Open::<Entries>::add_to(shared.path(), PATIENT).unwrap();
    let asks: Vec<_> = (0..24).map(|n| {
        let changes = match n % 4 {
            0 | 1 => json!([{"record": event("K", &format!("e{n}"), json!([]), json!(["c"]))}]),
            2 => json!([{"pause": {}}, {"answer": {"command": "none", "state": "s"}}]),
            _ => json!([{"record": event("Strange", "s", json!([]), json!([]))}]),
        };
        Request { itl: Some(if n % 4 == 1 { "other" } else { "one" }.into()), call: Some(Call { id: format!("call-{n}") }), ..request(n + 1, changes) }
    }).collect();
    let answers: Vec<_> = std::thread::scope(|scope| {
        let asking: Vec<_> = asks.iter().map(|ask| { let dir = shared.path().to_owned(); scope.spawn(move || Shared::open(dir).unwrap().apply(ask, 0)) }).collect();
        while fs::read_dir(shared.path().join("waiting")).map_or(0, |files| files.count()) < asks.len() { std::thread::yield_now(); }
        drop(first);
        asking.into_iter().map(|one| one.join().unwrap()).collect()
    });
    for (n, answer) in answers.into_iter().enumerate() {
        match (n % 4, answer) {
            (0 | 1, Ok(applied)) => {
                assert_eq!((applied.repeated, &replies(&applied)[0]["event"]), (false, &json!(format!("e{n}"))));
                let entry = shared.read(|draft, _| Ok(serde_json::to_value(draft.show(&format!("e{n}"))?.unwrap().recorded).unwrap())).unwrap().0;
                assert_eq!((&entry["itl"], &entry["call"]["id"]), (&json!(if n % 4 == 1 { "other" } else { "one" }), &json!(format!("call-{n}"))));
            }
            (2, Err(Failed { change: Some(1), fault: Fault::Refused(Reason::Unknown, _) })) => {}
            (3, Err(Failed { change: Some(0), fault: Fault::Refused(Reason::Undeclared, _) })) => {}
            (_, answer) => panic!("{n}: {answer:?}"),
        }
    }
    assert_eq!(shared.audit().unwrap().entries, 13);
    // Twelve entries, and nobody waited for a write of their own.
    assert!(turns() - before < 12, "{}", turns() - before);
}

/// Record a history as an older itl did, with a new segment after each three entries.
fn older(dir: &Path, script: &[Request]) -> Vec<Value> {
    let shared = Shared::create(dir).unwrap();
    let mut replies = vec![];
    let mut writer = segments::create(dir.join("journal"), Entries::identity("j"), Entries).unwrap();
    for (n, request) in script.iter().enumerate() {
        replies.push(self::replies(&shared.apply(request, 0).unwrap_or_else(|_| shared_of(dir).apply(request, 0).unwrap())));
        let ends = Ends::load(dir).unwrap();
        let at = ends.events;
        let events = content(&dir.join("events"));
        let group = tail::group::<Json>(&mut &events[writer.committed_bytes() as usize..], writer.committed_bytes()).unwrap();
        writer = writer.commit(group.first, &group.events).unwrap().0;
        assert_eq!((writer.committed_bytes(), writer.head()), (at, &ends.head));
        if n % 3 == 2 { writer = writer.stage().unwrap().activate().unwrap(); }
    }
    for name in ["events", "ends"] { fs::remove_file(dir.join(name)).unwrap(); }
    fs::remove_dir_all(made::<Entries>(dir)).unwrap();
    replies
}

/// The same journal, whatever else is in its folder.
fn shared_of(dir: &Path) -> Shared { Shared { dir: dir.to_owned(), id: "j".into() } }

#[test]
fn a_journal_of_an_older_itl_goes_on_where_it_was() {
    let (temp, alone) = (Temp::new(), Temp::new());
    let (dir, control) = (temp.0.join("j"), alone.journal());
    let script = script();
    let said = older(&dir, &script[..10]);
    for request in &script[..10] { control.apply(request, 0).unwrap(); }
    let good = control.audit().unwrap();
    let journal = dir.join("journal");
    let last = || {
        let number = serde_json::to_value(segments::active(&journal).unwrap()).unwrap()["number"].as_u64().unwrap();
        journal.join(format!("{number:016x}/events"))
    };
    // Nobody uses it before somebody has moved it.
    assert!(matches!(Shared::open(dir.clone()), Err(Trouble::Setup(why)) if why.contains("itl work upgrade")));
    let (whole, upgrade) = (fs::read(last()).unwrap(), |rows: Option<&Path>| {
        for name in ["events", "ends"] { let _ = fs::remove_file(dir.join(name)); }
        older::copy(&journal, "j", None, rows, &dir)
    });
    // A write that never finished goes, and damage is refused.
    for left in [&[][..], &[0; 40], &whole[whole.len() - 200..whole.len() - 90], b"\x99\x01\0\0[\"0"] {
        fs::write(last(), [&whole[..], left].concat()).unwrap();
        match left { [0x99, ..] | [] | [0, ..] => upgrade(None).unwrap(), _ => assert!(matches!(upgrade(None), Err(Trouble::Journal(_)))) }
    }
    for damaged in [whole[..whole.len() - 100].to_vec(), { let mut bytes = whole.clone(); bytes[whole.len() - 80] ^= 1; bytes }] {
        // The older rows have seen the last entry.
        fs::write(last(), damaged).unwrap();
        let (rows, start) = (temp.0.join("rows"), segments::part(&journal, &segments::active(&journal).unwrap()).unwrap().start().unwrap().1);
        let _ = fs::remove_dir_all(&rows);
        folder(&rows);
        let ends = Ends::load(control.path()).unwrap();
        let line = rows::Line { from: start, end: ends.events, head: ends.head, rows: vec![] };
        let mut text = vec![];
        line.put(&mut text);
        rows::Line::write(&rows.join(format!("{start:016x}.log")), 0, &text).unwrap();
        assert!(matches!(upgrade(Some(&rows)), Err(Trouble::Journal(_))));
    }
    fs::write(last(), &whole).unwrap();
    upgrade(None).unwrap();
    fs::rename(&journal, dir.join("journal-1")).unwrap();
    let shared = Shared::open(dir.clone()).unwrap();
    assert_eq!(content(&dir.join("events")), content(&control.path().join("events")));
    for (request, said) in script.iter().zip(&said) {
        let again = shared.apply(request, 0).unwrap();
        assert!(again.repeated);
        assert_eq!(replies(&again), replies(&control.apply(request, 0).unwrap()), "{said}");
    }
    assert_eq!(shared.audit().unwrap(), good);
    // A backup that an older itl made is still good.
    let backup = temp.0.join("backup");
    folder(&backup);
    copy(&dir.join("journal-1"), &backup.join("journal"));
    let label = json!({"id": "j", "head": {"next": good.entries, "sha256": good.head}, "end": Ends::load(&dir).unwrap().events});
    fs::write(backup.join("backup.json"), label.to_string()).unwrap();
    assert_eq!(verify(&backup).unwrap(), good);
    fs::write(backup.join("backup.json"), label.to_string().replace(&good.head, &"0".repeat(64))).unwrap();
    assert!(verify(&backup).is_err());
}
