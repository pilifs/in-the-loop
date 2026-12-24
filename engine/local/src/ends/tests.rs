use super::*;
use crate::{lookup::tests::{agree, copy, event, folder, id, read, reader, writer, Temp}, upkeep::{downgrade, state, upgrade}, Known, Store, APPLICATION, STOP};
use std::{path::PathBuf, time::Duration};

/// A history in the second format with this many events, and the same ID for its folder everywhere.
fn history(temp: &Temp, events: u64) -> PathBuf {
    upgrade(&temp.dir()).unwrap();
    for n in 0..events { event(&temp.dir(), 10 + n).unwrap(); }
    temp.dir()
}

/// What a file holds, without the zeros that were written ahead.
pub(crate) fn content(path: &Path) -> Vec<u8> {
    let mut bytes = fs::read(path).unwrap();
    bytes.truncate(bytes.iter().rposition(|byte| *byte != 0).map_or(0, |at| at + 1));
    bytes
}
fn bytes(dir: &Path, name: &str) -> Vec<u8> { if name == "ends" { fs::read(dir.join(name)).unwrap() } else { content(&dir.join(name)) } }
fn live(dir: &Path) -> Result<Store> { Store::live(dir.to_owned(), Duration::ZERO) }
fn opened(dir: &Path) -> Result<Store> { Store::open(dir.to_owned(), true, Duration::ZERO) }
fn missing<T>(result: Result<T>) -> bool { result.err().is_some_and(|error| error.is::<Missing>()) }

#[test]
fn a_writer_that_stops_or_fails_at_any_point_loses_and_repeats_nothing() {
    for point in ["written", "confirmed"] {
        for (already, fails) in [(0, false), (0, true), (3, false), (3, true)] {
            let (temp, frozen) = (Temp::new(), Temp::new());
            let (dir, stopped) = (history(&temp, already), frozen.0.join("at"));
            let (from, to) = (dir.clone(), stopped.clone());
            STOP.set(Some(Box::new(move |reached| {
                if reached != point { return Ok(()); }
                folder(&to);
                copy(&from, &to.join("s"));
                if fails { Err(rows::Trouble::Busy) } else { Ok(()) }
            })));
            assert_eq!(event(&dir, 20).is_err(), fails, "{point}");
            STOP.set(None);
            let expected = 1 + already + u64::from(already == 0);
            for dir in [stopped.join("s"), dir] {
                // A copy says only what was confirmed. A checkout's own history settles the rest first.
                if point == "written" && (fails || dir.starts_with(&stopped)) {
                    assert_eq!(read(&dir).unwrap().unwrap().head().map_or(0, |head| head.next), if already > 0 { 1 + already } else { 0 });
                }
                assert_eq!(live(&dir).unwrap().indexed().unwrap().0.count(), expected + u64::from(already > 0), "{point} after {already}, {fails}");
                event(&dir, 20).unwrap();
                event(&dir, 21).unwrap();
                agree(&dir, &reader(&dir));
                assert_eq!(reader(&dir).count(), 1 + expected + u64::from(already > 0), "{point} after {already}, {fails}");
            }
        }
    }
}

/// What a power cut can leave of bytes that were not synced.
fn left(sent: &[u8]) -> Vec<(&'static str, Vec<u8>)> {
    let zeros = |from: usize, to: usize| { let mut bytes = sent.to_vec(); bytes[from..to].fill(0); bytes };
    vec![
        ("nothing", vec![]), ("a part", sent[..sent.len() / 2].to_vec()), ("its length", vec![0; sent.len()]),
        ("a hole", zeros(sent.len() / 3, sent.len() / 2)), ("no end", zeros(sent.len() - 9, sent.len())), ("everything", sent.to_vec()),
    ]
}

#[test]
fn a_history_goes_on_from_whatever_a_power_cut_left() {
    let temp = Temp::new();
    let dir = history(&temp, 3);
    let base = temp.0.join("base");
    copy(&dir, &base);
    let head = event(&dir, 20).unwrap();
    let old = |name| bytes(&base, name);
    let new = |name| { let all = bytes(&dir, name); all[old(name).len()..].to_vec() };
    // The slots that the last write can have left: the one before it, or its own in any state.
    let slot = |torn: fn(&mut [u8])| {
        let (mut slots, before) = (bytes(&dir, "ends"), old("ends"));
        let at = if slots[..SLOT] == before[..SLOT] { SLOT } else { 0 };
        torn(&mut slots[at..at + SLOT]);
        slots
    };
    let slots = [("old", old("ends")), ("torn", slot(|slot| slot[90..].fill(0))), ("empty", slot(|slot| slot.fill(0)))];
    let mut n = 0;
    for (events, tail) in left(&new("events")) {
        for (payloads, content) in left(&new("payloads")) {
            for (which, slots) in &slots {
                n += 1;
                let dir = temp.0.join(format!("{n}")).join("s");
                folder(dir.parent().unwrap());
                copy(&base, &dir);
                // Half of them had zeros written ahead.
                let ahead = vec![0; if (n + n / 6) % 2 == 0 { 0 } else { 700 }];
                for (name, bytes) in [("events", [&old("events")[..], &tail, &ahead].concat()), ("payloads", [&old("payloads")[..], &content, &ahead].concat()), ("ends", slots.clone())] {
                    fs::write(dir.join(name), bytes).unwrap();
                }
                let what = format!("{events} of the group, {payloads} of its payload, {which} slot, {} zeros ahead", ahead.len());
                // A copy cannot say whether a torn slot confirmed what is there.
                let there = |what| !["nothing", "its length"].contains(&what);
                if *which == "torn" && (there(events) || there(payloads)) { assert!(read(&dir).is_err(), "{what}"); } else { agree(&dir, &reader(&dir)); }
                let whole = events == "everything" && payloads == "everything";
                assert_eq!(writer(&dir).count(), if whole { 5 } else { 4 }, "{what}");
                assert!(!live(&dir).unwrap().unsettled().unwrap() && !Ends::load(&dir).unwrap().torn, "{what}");
                assert_eq!(event(&dir, 20).unwrap(), head, "{what}");
                assert_eq!((bytes(&dir, "events"), bytes(&dir, "payloads")), (bytes(&temp.dir(), "events"), bytes(&temp.dir(), "payloads")), "{what}");
                event(&dir, 21).unwrap();
                agree(&dir, &reader(&dir));
            }
        }
    }
}

/// After a failed sync everybody sees the new slot, and the disk still has what was there before. If a power cut then tears
/// the next one, only that says how far the history goes. It has to say something from the beginning.
#[test]
fn a_new_history_survives_a_lost_slot_and_a_torn_one() {
    let temp = Temp::new();
    let dir = history(&temp, 0);
    let first = bytes(&dir, "ends");
    for n in [20, 21] { event(&dir, n).unwrap(); }
    let (mut slots, turns) = (bytes(&dir, "ends"), Ends::load(&dir).unwrap().turns() as usize);
    let (head, torn) = (reader(&dir).head().unwrap().clone(), SLOT * (turns % 2));
    assert_eq!(turns, 2);
    slots[SLOT - torn..][..SLOT].copy_from_slice(&first[SLOT - torn..][..SLOT]);
    slots[torn + 90..][..SLOT - 90].fill(0);
    fs::write(dir.join("ends"), slots).unwrap();
    drop(writer(&dir));
    assert_eq!(reader(&dir).head(), Some(&head));
    agree(&dir, &reader(&dir));
}

#[test]
fn what_was_confirmed_is_never_cut() {
    let temp = Temp::new();
    let good = history(&temp, 5);
    let (events, payloads, slots) = (bytes(&good, "events"), bytes(&good, "payloads"), bytes(&good, "ends"));
    let newest = if bytes(&good, "ends")[SLOT..2 * SLOT].iter().any(|byte| *byte != 0) && Ends::load(&good).unwrap().turn % 2 == 1 { SLOT } else { 0 };
    let without = |from: usize, to: usize| { let mut slots = slots.clone(); slots[from..to].fill(0); slots };
    // In the last content, right before its digest.
    let flip = |bytes: &[u8]| { let mut bytes = bytes.to_vec(); let at = bytes.len() - 66; bytes[at] ^= 1; bytes };
    let place = |name: &str, files: [&[u8]; 3]| {
        let dir = temp.0.join(name).join("s");
        folder(dir.parent().unwrap());
        copy(&good, &dir);
        for (file, content) in ["events", "payloads", "ends"].iter().zip(files) { fs::write(dir.join(file), content).unwrap(); }
        dir
    };
    // Without its slot the last write still has all of its content.
    let one = without(newest, newest + SLOT);
    let dir = place("slot", [&events, &payloads, &one]);
    assert_eq!(writer(&dir).count(), 6);
    assert_eq!(bytes(&dir, "events"), events);
    agree(&dir, &reader(&dir));
    let refused = [
        ("shorter", [&events[..events.len() - 1], &payloads, &slots]), ("fewer payloads", [&events, &payloads[..payloads.len() - 1], &slots]),
        // The rows know that there was more.
        ("damaged end", [&flip(&events), &payloads, &one]), ("damaged payload", [&events, &flip(&payloads), &one]),
        ("cut end", [&events[..events.len() - 9], &payloads, &one]),
    ];
    for (what, files) in refused {
        let dir = place(what, files);
        assert!(missing(opened(&dir)) && missing(live(&dir)), "{what}");
        for (name, content) in ["events", "payloads", "ends"].iter().zip(files) { assert_eq!(bytes(&dir, name), content, "{what}"); }
    }
    let dir = place("no slots", [&events, &payloads, &without(0, 2 * SLOT)]);
    assert!(opened(&dir).is_err() && live(&dir).is_err());
    fs::remove_file(dir.join("ends")).unwrap();
    assert!(opened(&dir).is_err() && live(&dir).is_err());
    // A damaged payload shows when it is read, and a write that names it again brings it back.
    let dir = place("later", [&events, &flip(&payloads), &slots]);
    let (open, digest) = (reader(&dir), itl_engine::sha256(b"[14]"));
    assert!(open.payload(digest).is_err() && open.payload(itl_engine::sha256(b"[13]")).is_ok());
    let open = writer(&dir);
    let again = open.stage_attachment(APPLICATION, b"[14]".to_vec()).unwrap()(id(30), id(1));
    open.append_with_head(vec![again]).unwrap();
    assert_eq!(reader(&dir).payload(digest).unwrap(), b"[14]");
    agree(&dir, &reader(&dir));
}

#[test]
fn a_history_changes_its_format_and_nothing_else() {
    let temp = Temp::new();
    let dir = temp.dir();
    for n in 0..4 { event(&dir, 10 + n).unwrap(); }
    let first = bytes(&dir, "events");
    let head = reader(&dir).head().unwrap().clone();
    let format = |dir: &Path| state(dir).unwrap().format.unwrap();
    let interrupted = |change: fn(&Path) -> Result<Head>, dir: &Path, point: &'static str| {
        STOP.set(Some(Box::new(move |reached| if reached == point { Err(rows::Trouble::Busy) } else { Ok(()) })));
        assert!(change(dir).is_err());
        STOP.set(None);
        agree(dir, &reader(dir));
    };
    for round in 0..3 {
        interrupted(upgrade, &dir, "prepared");
        assert_eq!(format(&dir), 1);
        if round == 1 { interrupted(upgrade, &dir, "switched"); } else { upgrade(&dir).unwrap(); }
        assert_eq!((format(&dir), upgrade(&dir).unwrap().next), (2, reader(&dir).count()));
        for n in 0..3 { event(&dir, 100 * (round + 1) + n).unwrap(); }
        // The payload of a file from before is not written a second time.
        let (open, before) = (writer(&dir), bytes(&dir, "payloads"));
        let again = open.stage_attachment(APPLICATION, b"[11]".to_vec()).unwrap()(id(1000 * (round + 1)), id(1));
        open.append_with_head(vec![again]).unwrap();
        assert_eq!(bytes(&dir, "payloads"), before);
        agree(&dir, &reader(&dir));

        interrupted(downgrade, &dir, "prepared");
        assert_eq!(format(&dir), 2);
        if round == 1 { interrupted(downgrade, &dir, "switched"); } else { downgrade(&dir).unwrap(); }
        let count = reader(&dir).count();
        assert_eq!((format(&dir), downgrade(&dir).unwrap().next), (1, count));
        event(&dir, 100 * (round + 1) + 50).unwrap();
        agree(&dir, &reader(&dir));
    }
    assert!(bytes(&dir, "events").starts_with(&first));
    assert_eq!(reader(&dir).revision(&head.sha256).unwrap(), Some(head));
    assert!(!dir.join("payloads").exists() && !dir.join("ends").exists());
}

#[test]
fn a_write_rewrites_its_own_slot_before_syncing_it() {
    let temp = Temp::new();
    let dir = history(&temp, 2);
    let slot_at = |turn: u64| SLOT * (turn as usize % 2);
    let read_slot = |turn: u64| -> Option<Ends> {
        let raw = bytes(&dir, "ends");
        let slice = &raw[slot_at(turn)..slot_at(turn) + SLOT];
        let end = slice.iter().rposition(|b| *b != 0)? + 1;
        rows::unseal(&slice[..end]).ok()
    };
    let zero_slot = |turn: u64| {
        let mut raw = bytes(&dir, "ends");
        raw[slot_at(turn)..slot_at(turn) + SLOT].fill(0);
        fs::write(dir.join("ends"), raw).unwrap();
    };
    // Simulate a failed sync that left `before`'s slot unwritten on disk while `before` is in cache.
    let before = Ends::load(&dir).unwrap();
    assert!(!before.torn);
    zero_slot(before.turn);
    let again = before.again(&dir).unwrap();
    assert_eq!(read_slot(before.turn), Some(before.clone()));
    assert_eq!(read_slot(again.turn), Some(again.clone()));

    // The same before an ordinary commit.
    zero_slot(again.turn);
    let next = again.commit(&dir, &[], &[], &again.head).unwrap();
    assert_eq!(read_slot(again.turn), Some(again));
    assert_eq!(read_slot(next.turn), Some(next.clone()));

    // The same when settle() cuts trailing bytes without advancing events.
    let mut events = fs::read(dir.join("events")).unwrap();
    events.push(b'x');
    fs::write(dir.join("events"), events).unwrap();
    zero_slot(next.turn);
    let settled = next.clone().settle::<itl_standard::Archive>(&dir).unwrap();
    assert_eq!(settled, next);
    assert_eq!(read_slot(next.turn), Some(next.clone()));

    // When the other slot is torn, keep() must not overwrite the sole intact slot.
    let torn = Ends { torn: true, ..next.clone() };
    zero_slot(torn.turn);
    let file = open(&dir, "ends").unwrap();
    torn.keep(&file).unwrap();
    assert_eq!(read_slot(torn.turn), None);
}
