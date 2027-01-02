use super::*;
use crate::{fresh, past::LINES, sound, upkeep::{state, upgrade}, STOP};
use itl_standard::{Client, View};
use std::{collections::HashMap, fs::{self, DirBuilder}, os::unix::fs::{DirBuilderExt, PermissionsExt}, time::Duration};

// Syncs cost nothing in memory. core/engine/tools/power_cut.py shows what a power cut does.
pub(crate) struct Temp(pub PathBuf);

impl Temp {
    pub(crate) fn new() -> Self {
        let shm = Path::new("/dev/shm");
        let base = if shm.is_dir() { shm.to_owned() } else { std::env::temp_dir() };
        let dir = base.join(format!("itl-lookup-{}", fresh().unwrap()));
        folder(&dir);
        folder(&dir.join("s"));
        Self(dir)
    }

    pub(crate) fn dir(&self) -> PathBuf { self.0.join("s") }
}

/// Run a test with a history in each format.
fn both(test: impl Fn(&Temp, u32)) {
    for format in [1, 2] {
        let temp = Temp::new();
        if format == 2 { upgrade(&temp.dir()).unwrap(); }
        test(&temp, format);
        assert_eq!(state(&temp.dir()).unwrap().format, Some(format));
    }
}

impl Drop for Temp {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
}

pub(crate) fn folder(path: &Path) { DirBuilder::new().mode(0o700).create(path).unwrap(); }

pub(crate) fn copy(from: &Path, to: &Path) {
    folder(to);
    for file in fs::read_dir(from).unwrap() {
        let file = file.unwrap();
        let to = to.join(file.file_name());
        if file.path().is_dir() { copy(&file.path(), &to) } else { fs::copy(file.path(), to).unwrap(); }
    }
}

pub(crate) fn writer(dir: &Path) -> Lookup { Lookup::add_to(dir, Duration::ZERO).unwrap() }
pub(crate) fn read(dir: &Path) -> Result<Option<Lookup>> {
    let Store { lock, access: Access::Reader(journal), payloads, .. } = Store::open(dir.to_owned(), false, Duration::ZERO)? else { return Ok(None) };
    Lookup::read(dir, lock, journal, Rc::new(payloads)).map(Some)
}
pub(crate) fn reader(dir: &Path) -> Lookup { read(dir).unwrap().unwrap() }

/// Record anything, also what no writer would.
fn force(dir: &Path, records: Vec<Record>) {
    let open = writer(dir);
    if open.ends.is_none() && open.past.head.next == 0 { super::super::begin(dir, "s").unwrap(); }
    stage(&open, &records);
    let pending = super::super::group_of(records).unwrap();
    let before = open.past.head.clone();
    let (frame, head) = tail::frame(Archive::identity("s"), Archive, &before, &pending).unwrap();
    match &open.ends {
        None => commit(dir, open.lock.as_ref().unwrap(), &Tip { head: before, pending }, open.past.end, &frame, &head).unwrap(),
        Some(ends) => {
            let (payloads, _) = open.past.beside.take(&pending, ends.payloads, |digest| open.past.beside.holds(digest)).unwrap();
            ends.commit(dir, &[&frame], &[&payloads], &head).unwrap();
        }
    }
}

/// Give a writer the payloads that these records name.
fn stage(open: &impl Known, records: &[Record]) {
    for record in records {
        let Fact::Extension { topic, sha256, .. } = record.fact else { continue };
        let n = (0..3).find(|n| itl_engine::sha256(&[*n]) == sha256).unwrap();
        let _ = open.stage_attachment(topic, vec![n]).unwrap();
    }
}

struct Dice(u64);

impl Dice {
    fn roll(&mut self, sides: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0 % sides
    }
}

const IDS: u64 = 60;
pub(crate) fn id(n: u64) -> Id { Id(u128::from(n) << 100 | u128::from(n)) }
fn oid(n: u64) -> Oid { Oid::try_from(format!("{n:040x}")).unwrap() }

/// Few names, so that repeats, conflicts and missing causes are common.
fn record(dice: &mut Dice) -> Record {
    let mut any = || id(dice.roll(IDS));
    let (new, other) = (any(), any());
    let (source, fact) = match dice.roll(9) {
        0 => (Source::Git, Fact::Observed { commit: oid(dice.roll(5)), parents: vec![oid(9 + dice.roll(2))] }),
        1 => (Source::Harness, Fact::Session { agent: Agent { id: id(dice.roll(4)), client: [Client::Codex, Client::Other][dice.roll(4) as usize / 3] } }),
        2 => (Source::Harness, Fact::Started { session: other, at_ms: dice.roll(3), base: (dice.roll(3) == 0).then(|| oid(dice.roll(6))), instructions: None }),
        3 => (Source::Harness, Fact::Finished { invocation: other, outcome: Outcome::Exit(dice.roll(2) as i32) }),
        4 => (Source::Harness, Fact::Gap { invocation: other }),
        5 => ([Source::Operator, Source::Extension][dice.roll(3) as usize / 2], Fact::Linked { session: other, commit: oid(dice.roll(5)) }),
        6 => (Source::Operator, Fact::Withdrawn { assertion: other }),
        n => (Source::Extension, Fact::Extension { topic: [payload::APPLICATION, payload::DETAIL][n as usize - 7], cause: other, sha256: itl_engine::sha256(&[dice.roll(3) as u8]) }),
    };
    Record::new(new, source, fact)
}

/// Every question gets the answer of a full replay.
pub(crate) fn agree(dir: &Path, lookup: &Lookup) {
    let (store, history) = Store::lock(dir.to_owned(), false).unwrap().indexed().unwrap();
    let (view, history): (&View, _) = (store.view(), history.unwrap());
    let mut launches = HashMap::new();
    for (group, _) in history.groups() { launches.extend(hook_launches(group)); }
    assert_eq!(lookup.head(), Some(history.head()));
    for n in 0..IDS + 2 {
        assert_eq!(lookup.record(id(n)).unwrap().as_ref(), view.record(id(n)), "record {n}");
        assert_eq!(lookup.session(id(n)).unwrap(), view.session(id(n)), "session {n}");
        assert_eq!(lookup.invocation(id(n)).unwrap().as_ref(), view.invocation(id(n)), "invocation {n}");
        assert_eq!(lookup.launch(id(n)).unwrap(), launches.get(&id(n)).copied(), "launch {n}");
        assert_eq!(lookup.parents(&oid(n)).unwrap().as_deref(), view.parents(&oid(n)), "commit {n}");
    }
    let mut attached: Vec<_> = [payload::APPLICATION, payload::DETAIL].iter().flat_map(|&topic| store.attachments(topic)
        .map(move |(offset, id, cause, sha256)| Attachment { offset, topic, id, cause, sha256 })).collect();
    attached.sort_by_key(|row| row.offset);
    let heads: Vec<_> = history.groups().map(|(_, group)| group.head().clone()).collect();
    for after in [None, heads.first(), heads.get(heads.len() / 2), heads.last()] {
        let groups = lookup.groups(after).unwrap().collect::<Result<Vec<_>>>().unwrap();
        let from = after.map_or(0, |head| head.next);
        assert!(groups.iter().map(|group| &group.head).eq(heads.iter().filter(|head| head.next > from)));
        assert!(groups.iter().flat_map(|group| &group.attachments).eq(attached.iter().filter(|row| row.offset >= from)));
    }
    for row in &attached {
        assert_eq!(lookup.attachment(row.id).unwrap().as_ref(), Some(row));
        assert_eq!(lookup.payload(row.sha256).unwrap(), store.payload(row.sha256).unwrap());
    }
    for head in &heads { assert_eq!(lookup.revision(&head.sha256).unwrap().as_ref(), Some(head)); }
    let near = format!("{}{}", &heads[0].sha256[..63], if heads[0].sha256.ends_with('0') { '1' } else { '0' });
    for wrong in [near.as_str(), &"0".repeat(64), "short", ""] { assert_eq!(lookup.revision(wrong).unwrap(), None); }
}

#[test]
fn a_lookup_answers_like_a_full_replay_of_any_history() {
    // Another version of itl trusts rows with the same number. So if one of these digests changes, raise ROWS.
    assert_eq!(Archive::ROWS, 2);
    both(|temp, format| replayed(&temp.dir(), ["e77f04c148725916d85d715445c8a09524cbce71681b4d6cafcdf0dd26bd5578", "68d003049d0fcf9f6937842c91f3c1647ccdd5b901fd5bcd52908055dbcd2124"][format as usize - 1]));
}

fn replayed(dir: &Path, expected: &str) {
    let mut dice = Dice(0x9e37_79b9_7f4a_7c15);
    // The same decisions as a full replay, before anything is written.
    let judge = |records: &[Record]| {
        let events: Vec<_> = records.iter().map(|input| Event { run: 0, input: input.clone() }).collect();
        let open = writer(dir);
        let decided = open.past.enter(&mut Changed::new(), open.past.end, &events).unwrap().0;
        drop(open);
        let mut store = Store::lock(dir.to_owned(), true).unwrap().indexed().unwrap().0;
        let mut expected = vec![];
        store.index.replay(store.count(), &events, |_, decision, _| expected.push(decision)).unwrap();
        assert_eq!(decided, expected);
        decided
    };
    for round in 0..72 {
        let mut records: Vec<_> = (0..1 + dice.roll(5)).map(|_| record(&mut dice)).collect();
        if round % 4 > 0 {
            // There can be evidence of mistakes, though no writer adds any.
            if !judge(&records).into_iter().all(sound) {
                let open = writer(dir);
                stage(&open, &records);
                assert!(open.append_with_head(records.clone()).is_err());
            }
            force(dir, records);
        } else {
            loop {
                let mut fine = judge(&records).into_iter().map(sound);
                if fine.clone().all(|fine| fine) { break; }
                records.retain(|_| fine.next().unwrap());
            }
            if records.is_empty() { records.push(session(IDS + round)); }
            // An older itl writes without the rows.
            if round % 8 == 0 {
                let open = writer(dir);
                stage(&open, &records);
                open.append_with_head(records).unwrap();
            } else {
                let store = Store::lock(dir.to_owned(), true).unwrap().indexed().unwrap().0;
                stage(&store, &records);
                store.append(records).unwrap();
            }
        }
        if round % 6 == 0 || round > 66 { agree(dir, &reader(dir)); }
        if round % 30 == 5 { agree(dir, &Lookup::offline(dir.to_owned()).unwrap()); }
    }
    // The rows survive many rotations, and hold the same as those of a fresh start.
    writer(dir).settle();
    let kept = reader(dir);
    assert!(kept.past.base.get().is_some() && !kept.past.layers.borrow().tables.is_empty());
    let rows = rows(&kept);
    assert_eq!(rows, self::rows(&Lookup::offline(dir.to_owned()).unwrap()));
    assert_eq!(itl_engine::digest_hex(itl_engine::sha256(format!("{rows:?}").as_bytes())), expected);
}

fn rows(lookup: &Lookup) -> Vec<(String, String)> {
    lookup.past.layers.borrow().all().unwrap().map(|row| row.map(|(key, cell)| (key, cell.unwrap().get().to_owned())).unwrap()).collect()
}

#[test]
fn a_table_is_mended_even_if_nobody_asked_for_its_damaged_part() {
    both(|temp, _| {
    let dir = temp.dir();
    let records = |from: u64| (from..from + 400).map(session).collect::<Vec<_>>();
    writer(&dir).append_with_head(records(0)).unwrap();
    // Move all rows to a table.
    let full = || { let mut open = writer(&dir); open.past.lines = LINES; open = open.without_lock(); open.upkeep(); open.warning };
    assert_eq!(full(), None);
    let table = tables(&dir).remove(0);
    let bytes = fs::read(&table).unwrap();
    // The first block has the agents with the lowest IDs.
    fs::write(&table, [&[b' '; 1000], &bytes[1000..]].concat()).unwrap();
    writer(&dir).append_with_head(records(1000)).unwrap();
    assert!(full().is_some());
    // Whoever writes next has to make them again.
    drop(writer(&dir));
    assert!(reader(&dir).past.layers.borrow().all().unwrap().all(|row| row.is_ok()));
    agree(&dir, &reader(&dir));
    });
}

#[test]
fn rows_and_journal_together_do_not_pass_for_another_checkout() {
    both(|temp, _| {
    for n in 0..3 { writer(&temp.dir()).append_with_head(vec![session(n)]).unwrap(); }
    let other = temp.0.join("other");
    copy(&temp.dir(), &other);
    assert!(read(&other).is_err() && Lookup::add_to(&other, Duration::ZERO).is_err());
    });
}

pub(crate) fn session(n: u64) -> Record {
    Record::new(id(n), Source::Harness, Fact::Session { agent: Agent { id: id(1000 + n), client: Client::Other } })
}

/// Where a text begins in a file that also has other bytes.
pub(crate) fn find(bytes: &[u8], text: &str) -> Option<usize> { bytes.windows(text.len()).position(|part| part == text.as_bytes()) }

fn tables(dir: &Path) -> Vec<PathBuf> {
    let mut files: Vec<_> = fs::read_dir(made::<Archive>(dir)).unwrap().map(|file| file.unwrap().path()).filter(|path| path.extension().is_some_and(|e| e == "table")).collect();
    files.sort();
    files
}

#[test]
fn damaged_or_missing_rows_never_hide_what_was_recorded() {
    both(|temp, _| {
    let dir = temp.dir();
    for n in 0..40 { writer(&dir).append_with_head(vec![session(n)]).unwrap(); }
    let tip = made::<Archive>(&dir).join("tip");
    let log = || fs::read_dir(made::<Archive>(&dir)).unwrap().map(|file| file.unwrap().path()).find(|path| path.extension().is_some_and(|e| e == "log"));
    type Damage<'a> = (&'a str, Box<dyn Fn() + 'a>);
    let edit = |path: PathBuf, change: &dyn Fn(Vec<u8>) -> Vec<u8>| fs::write(&path, change(fs::read(&path).unwrap())).unwrap();
    let cases: Vec<Damage> = vec![
        ("no rows", Box::new(|| fs::remove_dir_all(made::<Archive>(&dir)).unwrap())),
        ("no tip", Box::new(|| fs::remove_file(&tip).unwrap())),
        ("no log", Box::new(|| fs::remove_file(log().unwrap()).unwrap())),
        ("half a log", Box::new(|| edit(log().unwrap(), &|bytes| bytes[..bytes.len() / 2].to_vec()))),
        ("a changed line", Box::new(|| edit(log().unwrap(), &|mut bytes| { bytes[100] ^= 1; bytes }))),
        ("no table", Box::new(|| fs::remove_file(&tables(&dir)[0]).unwrap())),
        ("half a table", Box::new(|| edit(tables(&dir)[0].clone(), &|bytes| bytes[..bytes.len() / 2].to_vec()))),
        // The block stays well formed, and only its digest tells that a row is gone.
        ("a row less", Box::new(|| for table in tables(&dir) {
            edit(table, &|mut bytes| {
                if let Some(at) = find(&bytes, &format!("[\"r{}\"", id(3))) {
                    let end = at + find(&bytes[at..], "]],").unwrap() + 3;
                    bytes[at..end].fill(b' ');
                }
                bytes
            });
        })),
        ("a changed filter", Box::new(|| for table in tables(&dir) { edit(table, &|mut bytes| { let at = bytes.len() - 40; bytes[at] ^= 1; bytes }) })),
        ("changed digests of a filter", Box::new(|| for table in tables(&dir) { edit(table, &|mut bytes| { let at = bytes.len() - 1; bytes[at] ^= 1; bytes }) })),
        ("a listing less", Box::new(|| edit(tip.clone(), &|bytes| {
            let text = String::from_utf8(bytes).unwrap();
            let at = text.find("\"tables\":[").unwrap() + 10;
            format!("{}{}", &text[..at], &text[text.find("]}}").unwrap_or(at)..]).into_bytes()
        }))),
    ];
    let next = || session(100 + fs::metadata(dir.join("events")).unwrap().len());
    for (what, damage) in &cases {
        // Some rows are in a table and some in the log.
        while tables(&dir).is_empty() || log().is_none() { writer(&dir).append_with_head(vec![next()]).unwrap(); }
        damage();
        // A question finds it too, and leaves nothing behind that would slow down all others.
        if tip.exists() {
            let open = reader(&dir);
            let known = open.past.base.get().is_none();
            for n in 0..40 { assert!(open.session(id(n)).unwrap().is_some(), "{what}"); }
            assert!(known || open.past.base.get().is_some() || !tip.exists(), "{what}");
        }
        // A name that is taken is never new, and an ID that nobody recorded is never an input.
        let other = Record::new(id(3), Source::Harness, Fact::Session { agent: Agent { id: id(7), client: Client::Codex } });
        assert!(writer(&dir).append_with_head(vec![other]).is_err(), "{what}");
        let lost = Record::new(fresh().unwrap(), Source::Extension, Fact::Extension { topic: 7, cause: id(999), sha256: [0; 32] });
        assert!(writer(&dir).append_with_head(vec![lost]).is_err(), "{what}");
        agree(&dir, &reader(&dir));
        writer(&dir).append_with_head(vec![next()]).unwrap();
        agree(&dir, &reader(&dir));
        assert!(reader(&dir).past.base.get().is_some(), "{what}");
    }
    });
}

// guards: esc-88ea0e86d0174e28a1a0aac997984c0d esc-3bf18b0c90e34b2d99e3c2af45f4a7f6
#[test]
fn a_check_takes_no_rows_for_a_damaged_history_and_no_damaged_history_for_rows() {
    both(|temp, format| {
    let (dir, rows) = (temp.dir(), made::<Archive>(&temp.dir()));
    for n in 10..13 { event(&dir, n).unwrap(); }
    let place = |name: &str| { let place = temp.0.join(name); folder(&place); place.join("s") };
    let (kept, later, other, table) = (place("kept"), place("later"), place("other"), place("table"));
    copy(&dir, &kept);
    // Whoever makes all rows again puts them in a table. Then no log has any of them.
    copy(&dir, &table);
    fs::remove_dir_all(made::<Archive>(&table)).unwrap();
    drop(writer(&table));
    assert_eq!(tables(&table).len(), 1);
    // Rows that know more, as if somebody had put an earlier copy of the history back.
    copy(&dir, &later);
    for n in 13..16 { event(&later, n).unwrap(); }
    // Rows of another history. Their places are in the middle of a group here, or after the end.
    folder(&other);
    if format == 2 { upgrade(&other).unwrap(); }
    for n in 20..23 {
        writer(&other).append_with_head(vec![session(n), session(10 + n)]).unwrap();
        event(&other, 1000 + n).unwrap();
    }

    let check = || crate::upkeep::check(&dir);
    let swap = |from: &Path| { fs::remove_dir_all(&rows).unwrap(); copy(&made::<Archive>(from), &rows); };
    let no_log = || {
        let log = fs::read_dir(&rows).unwrap().map(|file| file.unwrap().path()).find(|path| path.extension().is_some_and(|e| e == "log")).unwrap();
        fs::remove_file(&log).unwrap();
        folder(&log);
    };
    assert!(check().unwrap().rows);
    // A check changes what the next one sees, so say before what each has to answer.
    let [sound, wrong] = [true, false].map(|rows| crate::upkeep::Checked { rows, ..check().unwrap() });
    let (events, whole) = (dir.join("events"), fs::read(dir.join("events")).unwrap());
    let mut damaged = whole.clone();
    damaged[tail::beginning(Archive::identity("s"), &Archive).unwrap().0.len() + 120] ^= 1;
    let flip = || for table in tables(&dir) { let mut bytes = fs::read(&table).unwrap(); bytes[0] ^= 1; fs::write(&table, bytes).unwrap(); };
    let tip = rows.join("tip");
    // Nothing about this one is damaged. Only a comparison tells that rows are missing.
    let lose = || {
        let mut base: serde_json::Value = rows::load(&tip).unwrap();
        base["tables"] = serde_json::json!([]);
        rows::save(&rows, "tip", &base).unwrap();
    };
    let cases: [(&str, &Path, &dyn Fn()); 5] = [("a later state", &later, &|| {}), ("another history", &other, &|| {}),
        ("a folder for its log", &kept, &no_log), ("a damaged table", &table, &flip), ("a table less", &table, &lose)];
    for (what, from, damage) in cases {
        let spoil = || { swap(from); damage(); };
        spoil();
        assert_eq!(check().unwrap(), wrong, "{what}");
        assert!(!tip.exists(), "{what}");
        assert_eq!(check().unwrap(), sound, "{what}");
        assert_eq!(fs::read(&events).unwrap(), whole, "{what}");
        agree(&dir, &reader(&dir));
        // With damaged records it is these that somebody has to know of, and nothing goes away.
        spoil();
        fs::write(&events, &damaged).unwrap();
        let said = |found: Result<bool>| found.unwrap_err().to_string();
        let why = said(Lookup::rows_agree(&dir));
        assert!(tip.exists() && check().is_err() && tip.exists(), "{what}");
        swap(&kept);
        assert_eq!(why, said(Lookup::rows_agree(&dir)), "{what}");
        fs::write(&events, &whole).unwrap();
    }
    // Nothing is removed from a folder that may be somebody else's.
    let elsewhere = made::<Archive>(&other);
    fs::remove_dir_all(&rows).unwrap();
    std::os::unix::fs::symlink(&elsewhere, &rows).unwrap();
    assert!(check().is_err() && elsewhere.join("tip").exists());
    fs::remove_file(&rows).unwrap();
    copy(&elsewhere, &rows);
    fs::set_permissions(&rows, fs::Permissions::from_mode(0o755)).unwrap();
    assert!(check().is_err() && tip.exists());
    });
}

#[test]
fn a_copy_checks_only_payloads_the_full_index_accepts() {
    both(|temp, format| {
        let dir = temp.dir();
        let extension = |n, cause, topic, byte| Record::new(id(n), Source::Extension,
            Fact::Extension { topic, cause: id(cause), sha256: itl_engine::sha256(&[byte]) });
        let end = |n| Record::new(id(n), Source::Harness,
            Fact::Finished { invocation: id(2), outcome: Outcome::Exit(0) });
        let withdraw = |n| Record::new(id(n), Source::Operator, Fact::Withdrawn { assertion: id(11) });
        let early = extension(5, 99, payload::DETAIL, 2);
        force(&dir, vec![
            session(1),
            Record::new(id(2), Source::Harness, Fact::Started { session: id(1), at_ms: 0, base: None, instructions: None }),
            end(3), extension(4, 3, payload::DETAIL, 0), early.clone(),
            Record::new(id(6), Source::Git, Fact::Observed { commit: oid(1), parents: vec![] }),
        ]);
        // Only the first finish and withdrawal count. An opaque extension
        // isn't a cause, and a late cause cannot rescue a rejected delivery.
        force(&dir, vec![
            session(99), early, extension(7, 4, payload::APPLICATION, 2), extension(8, 1, payload::APPLICATION, 0),
            end(9), extension(10, 9, payload::DETAIL, 2),
            Record::new(id(11), Source::Operator, Fact::Linked { session: id(1), commit: oid(1) }),
            withdraw(12), withdraw(13), extension(14, 12, payload::APPLICATION, 1), extension(15, 13, payload::APPLICATION, 2),
            extension(8, 2, payload::DETAIL, 2),
        ]);
        let (store, history) = Store::offline_with_history(dir.clone()).unwrap();
        let names: HashSet<_> = [payload::DETAIL, payload::APPLICATION].into_iter()
            .flat_map(|topic| store.attachments(topic).map(|row| row.3)).collect();
        assert_eq!(names, HashSet::from([itl_engine::sha256(&[0]), itl_engine::sha256(&[1])]));
        let check = || crate::upkeep::check_copy(dir.clone());
        if format == 1 { fs::remove_file(payload::own(&dir, itl_engine::sha256(&[2]))).unwrap(); }
        let found = check().unwrap();
        assert_eq!((found.records, found.groups, found.payloads), (store.count(), history.unwrap().groups().len(), names.len()));
        if format == 1 {
            let missing = payload::own(&dir, itl_engine::sha256(&[1]));
            fs::remove_file(&missing).unwrap();
            assert_eq!(check().unwrap_err().to_string(),
                format!("missing extension payload {}", missing.file_name().unwrap().to_str().unwrap()));
        }
    });
}

#[test]
fn a_damaged_journal_is_refused_also_where_nothing_new_was_written() {
    let temp = Temp::new();
    let dir = temp.dir();
    for n in 0..5 { writer(&dir).append_with_head(vec![session(n)]).unwrap(); }
    let (events, tip) = (dir.join("events"), dir.join("tip"));
    let (good, pinned) = (fs::read(&events).unwrap(), fs::read(&tip).unwrap());
    let flip = |at: usize| { let mut bytes = good.clone(); bytes[at] ^= 1; bytes };
    let cases = [
        ("the last group's text", flip(good.len() - 72), pinned.clone()),
        ("the last digest", flip(good.len() - 1), pinned.clone()),
        ("one byte less", good[..good.len() - 1].to_vec(), pinned.clone()),
        ("one byte more", [&good[..], b"x"].concat(), pinned.clone()),
        ("another head", good.clone(), String::from_utf8(pinned.clone()).unwrap().replace("\"next\":5", "\"next\":4").into_bytes()),
    ];
    for (what, bytes, pin) in cases {
        fs::write(&events, bytes).unwrap();
        fs::write(&tip, pin).unwrap();
        assert!(crate::upkeep::check_copy(dir.clone()).is_err(), "{what}");
        assert!(read(&dir).is_err(), "{what}");
        assert!(Lookup::add_to(&dir, Duration::ZERO).is_err(), "{what}");
    }
    fs::write(&events, &good).unwrap();
    fs::write(&tip, &pinned).unwrap();
    // Damage further back is found by whatever reads it, and by every full read.
    let first = tail::beginning(Archive::identity("s"), &Archive).unwrap().0.len();
    fs::write(&events, flip(first + 120)).unwrap();
    assert!(crate::upkeep::check_copy(dir.clone()).is_err());
    let open = reader(&dir);
    assert!(open.session(id(4)).unwrap().is_some());
    assert!(open.session(id(0)).is_err() && open.groups(None).unwrap().any(|group| group.is_err()));
    assert!(writer(&dir).append_with_head(vec![Record::new(id(0), Source::Harness, session(0).fact)]).is_err());
    assert!(Store::lock(dir.clone(), false).unwrap().indexed().is_err());
    // Rows of a history that was put back to an earlier state are made again.
    fs::write(&events, &good).unwrap();
    let older = Temp::new();
    copy(&dir, &older.0.join("copy"));
    for n in 5..9 { writer(&dir).append_with_head(vec![session(n)]).unwrap(); }
    for file in ["events", "tip"] { fs::copy(older.0.join("copy").join(file), dir.join(file)).unwrap(); }
    agree(&dir, &reader(&dir));
    writer(&dir).append_with_head(vec![session(50)]).unwrap();
    agree(&dir, &reader(&dir));
    assert_eq!(reader(&dir).record(id(6)).unwrap(), None);
}

#[test]
fn with_its_rows_an_unrelated_write_does_not_replay_the_history() {
    both(|temp, _| {
    let dir = temp.dir();
    for n in 0..5 { writer(&dir).append_with_head(vec![session(n)]).unwrap(); }
    let (events, first) = (dir.join("events"), tail::beginning(Archive::identity("s"), &Archive).unwrap().0.len());
    let flip = || { let mut bytes = fs::read(&events).unwrap(); bytes[first + 120] ^= 1; fs::write(&events, bytes).unwrap(); };
    flip();
    // It reads the rows and the last group. Whoever reads all of the history notices the damage.
    assert_eq!(writer(&dir).append_with_head(vec![session(IDS)]).unwrap().next, 6);
    assert!(Store::lock(dir.clone(), false).unwrap().indexed().is_err());
    flip();
    agree(&dir, &reader(&dir));
    });
}

/// One group with a payload.
pub(crate) fn event(dir: &Path, n: u64) -> Result<Head> {
    let open = Lookup::add_to(dir, Duration::ZERO)?;
    let mut rows = vec![];
    if open.session(id(1))?.is_none() { rows.push(session(1)); }
    // A retry of what was recorded adds nothing.
    if open.record(id(n))?.is_some() { return Ok(open.head().unwrap().clone()); }
    rows.push(open.stage_attachment(payload::APPLICATION, format!("[{n}]").into_bytes())?(id(n), id(1)));
    open.append_with_head(rows)
}

#[test]
fn a_writer_that_stops_or_fails_at_any_point_loses_and_repeats_nothing() {
    for point in ["begun", "announced", "written", "confirmed"] {
        for (already, fails) in [(0, false), (0, true), (3, false), (3, true)] {
            if point == "begun" && already > 0 { continue; }
            let (temp, frozen) = (Temp::new(), Temp::new());
            let (dir, stopped) = (temp.dir(), frozen.0.join("at"));
            for n in 0..already { event(&dir, 10 + n).unwrap(); }
            // Freeze the folder as the writer leaves it, or let the writer fail there.
            let (from, to) = (dir.clone(), stopped.clone());
            STOP.set(Some(Box::new(move |reached| {
                if reached != point { return Ok(()); }
                folder(&to);
                copy(&from, &to.join("s"));
                if fails { Err(Trouble::Busy) } else { Ok(()) }
            })));
            assert_eq!(event(&dir, 20).is_err(), fails, "{point}");
            STOP.set(None);
            for dir in [stopped.join("s"), dir] {
                if matches!(point, "announced" | "written") && (fails || dir.starts_with(&stopped)) {
                    assert!(read(&dir).is_err_and(|error| error.is::<super::super::Unfinished>()));
                }
                event(&dir, 20).unwrap();
                event(&dir, 21).unwrap();
                agree(&dir, &reader(&dir));
                let expected = 3 + already;
                assert_eq!(reader(&dir).count(), expected, "{point} after {already}, {fails}");
            }
        }
    }
}

#[test]
fn a_group_that_would_read_differently_is_never_written() {
    both(|temp, format| {
        let dir = temp.dir();
        event(&dir, 10).unwrap();
        let files = || ["events", "payloads", "ends", "tip"].map(|name| fs::read(dir.join(name)).ok());
        let before = files();
        let mut open = writer(&dir);
        for n in 1..5 { open.prepare((0..150).map(|m| session(1000 * n + m)).collect()).unwrap(); }
        // Several threads share the check of that much.
        assert!(open.ready.iter().map(|ready| ready.frame.len()).sum::<usize>() > 64 << 10);
        let frame = &mut open.ready[2].frame;
        let digit = find(frame, "\"id\":\"").unwrap() + 6;
        frame[digit] = if frame[digit] == b'0' { b'1' } else { b'0' };
        assert_eq!(open.confirm().unwrap_err().to_string(), "input does not round trip");
        drop(open);
        assert!(files() == before, "format {format}");
        event(&dir, 11).unwrap();
        agree(&dir, &reader(&dir));
    });
}

#[test]
fn an_interrupted_write_is_finished_from_whatever_a_power_cut_left_of_it() {
    let temp = Temp::new();
    let dir = temp.dir();
    for n in 0..3 { event(&dir, 10 + n).unwrap(); }
    let before = fs::read(dir.join("events")).unwrap();
    let base = temp.0.join("base");
    copy(&dir, &base);
    let intent = temp.0.join("intent");
    let (from, to) = (dir.clone(), intent.clone());
    STOP.set(Some(Box::new(move |point| { if point == "announced" { fs::copy(from.join("tip"), &to).unwrap(); } Ok(()) })));
    let head = event(&dir, 20).unwrap();
    STOP.set(None);
    let after = fs::read(dir.join("events")).unwrap();
    let group = &after[before.len()..];
    let zeros = |from: usize, to: usize| { let mut bytes = group.to_vec(); bytes[from..to].fill(0); bytes };
    let left = [
        ("nothing", vec![]), ("a part", group[..50].to_vec()), ("zeros", vec![0; 90]), ("its length", vec![0; group.len()]),
        ("a hole", zeros(40, 90)), ("no start", zeros(0, 60)), ("no end", zeros(100, group.len())), ("everything", group.to_vec()),
    ];
    let payloads = |dir: &Path| fs::read_dir(dir).unwrap().filter(|file| file.as_ref().unwrap().file_name().to_string_lossy().starts_with("data-")).count();
    let place = |name: &str, tail: &[u8], with_payload: bool| {
        let dir = temp.0.join(name).join("s");
        folder(dir.parent().unwrap());
        let source = if with_payload { temp.dir() } else { base.clone() };
        copy(&source, &dir);
        fs::write(dir.join("events"), [&before[..], tail].concat()).unwrap();
        fs::copy(&intent, dir.join("tip")).unwrap();
        dir
    };
    for (i, (what, tail)) in left.iter().enumerate() {
        let dir = place(&format!("a{i}"), tail, true);
        assert!(writer(&dir).head() == Some(&head), "{what}");
        assert_eq!(fs::read(dir.join("events")).unwrap(), after, "{what}");
        agree(&dir, &reader(&dir));
        // Without its payload the group was never confirmed, or the payload was lost since.
        let dir = place(&format!("b{i}"), tail, false);
        if *what == "everything" {
            assert!(Lookup::add_to(&dir, Duration::ZERO).is_err_and(|error| error.is::<crate::MissingPayload>()));
            assert_eq!(fs::read(dir.join("events")).unwrap(), after);
            continue;
        }
        assert_eq!(writer(&dir).count(), 4, "{what}");
        assert_eq!((fs::read(dir.join("events")).unwrap(), payloads(&dir)), (before.clone(), 3), "{what}");
        let kept = dir.join(format!("unfinished-{}", &head.sha256[..16]));
        assert_eq!(fs::read(kept).unwrap(), fs::read(&intent).unwrap());
        assert_eq!(event(&dir, 20).unwrap(), head);
        agree(&dir, &reader(&dir));
    }
    // Nothing that this write cannot have left is ever cut.
    let strange = [[group, b"x"].concat(), b"something else".to_vec()];
    for (i, tail) in strange.iter().enumerate() {
        let dir = place(&format!("c{i}"), tail, true);
        assert!(Lookup::add_to(&dir, Duration::ZERO).is_err());
        assert_eq!(fs::read(dir.join("events")).unwrap(), [&before[..], tail].concat());
    }
    // Neither is a history whose first writer got no further than the header.
    let (header, _) = tail::beginning(Archive::identity("s"), &Archive).unwrap();
    for (i, text) in [vec![], header[..30].to_vec(), header].iter().enumerate() {
        let dir = temp.0.join(format!("d{i}")).join("s");
        folder(dir.parent().unwrap());
        folder(&dir);
        fs::write(dir.join("events"), text).unwrap();
        fs::set_permissions(dir.join("events"), fs::Permissions::from_mode(0o600)).unwrap();
        assert!(read(&dir).unwrap().is_none());
        event(&dir, 20).unwrap();
        agree(&dir, &reader(&dir));
        fs::remove_file(dir.join("tip")).unwrap();
        assert!(Lookup::add_to(&dir, Duration::ZERO).is_err(), "a history without its head");
    }
}
