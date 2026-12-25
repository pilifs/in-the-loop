use super::*;
use crate::{
    lookup::tests::{agree, copy, event, folder, id, reader, writer, Temp}, rows::Trouble,
    upkeep::{self, downgrade, free, pack, upgrade, State}, Known, Store, APPLICATION, STOP,
};

/// Record an event with a payload of this size, which looks like the one before it.
fn add(dir: &Path, n: u64, size: usize) {
    if n == 0 { event(dir, 0).unwrap(); }
    let open = writer(dir);
    let text = format!("[{n},\"{}\"]", (0..size).map(|i| char::from(b'a' + (i * i % 23) as u8)).collect::<String>());
    let record = open.stage_attachment(APPLICATION, text.into()).unwrap()(id(1000 + n), id(1));
    open.append_with_head(vec![record]).unwrap();
}

fn state(dir: &Path) -> State { upkeep::state(dir).unwrap() }

/// All of a part, wherever it is.
fn content(dir: &Path, part: Part) -> Vec<u8> {
    let mut bytes = vec![];
    Ends::load(dir).unwrap().part(dir, part).unwrap().reader().read_to_end(&mut bytes).unwrap();
    bytes
}

fn stopped(dir: &Path, change: impl Fn(&Path) -> bool, point: &'static str) {
    STOP.set(Some(Box::new(move |reached| if reached == point { Err(Trouble::Busy) } else { Ok(()) })));
    assert!(change(dir), "{point}");
    STOP.set(None);
}

#[test]
fn a_packed_history_says_what_it_said_before() {
    let (temp, twin) = (Temp::new(), Temp::new());
    let (dir, plain) = (temp.dir(), twin.dir());
    // The first events are from the time of the first format.
    let both = |n: u64| for dir in [&dir, &plain] { add(dir, n, (n * 37 % 400) as usize) };
    for n in 0..20 { both(n); }
    let first = reader(&dir);
    upgrade(&dir).unwrap();
    let detached = Store::offline(dir.clone()).unwrap().detach().unwrap();
    let first_head = first.head().unwrap().clone();
    let mut most = 0;
    for round in 1..13 {
        for n in round * 20..round * 20 + 20 { both(n); }
        let before = PARTS.map(|part| content(&dir, part));
        let early = reader(&dir);
        pack(&dir).unwrap();
        if round == 1 || round % 3 == 0 {
            free(&dir).unwrap();
            // Someone who started reading before the old data files moved
            // still sees the same groups and can load their payloads.
            assert_eq!(first.head(), Some(&first_head));
            assert_eq!(first.count(), detached.count());
            for (_, _, _, digest) in detached.attachments(APPLICATION) {
                let expected = crate::payload::load(&plain, digest).unwrap();
                assert_eq!(first.payload(digest).unwrap(), expected);
                assert_eq!(detached.payload(digest).unwrap(), expected);
            }
            assert_eq!(state(&dir).spare, 0);
        }
        // Nothing moved, and whoever was reading goes on.
        for (part, before) in PARTS.into_iter().zip(before) { assert!(content(&dir, part).starts_with(&before)); }
        for lookup in [early, reader(&dir)] { agree(&dir, &lookup); }
        let ends = Ends::load(&dir).unwrap();
        assert!(PARTS.iter().all(|&part| ends.part(&dir, part).unwrap().length - ends.begin_of(part) < part.block()));
        most = most.max(ends.packs.len());
        assert_eq!(ends.head, *reader(&plain).head().unwrap());
    }
    assert!(most <= 4 && most > 1, "{most} packs");
    assert!(!fs::read_dir(&dir).unwrap().any(|file| file.unwrap().file_name().to_string_lossy().starts_with("data-")));
    // The way back gives the files that the other one has always had.
    downgrade(&dir).unwrap();
    let names = |dir: &Path| {
        let mut names: Vec<_> = fs::read_dir(dir).unwrap().map(|file| file.unwrap().file_name())
            .filter(|name| name != "upkeep.lock" && !name.to_string_lossy().starts_with("rows-")).collect();
        names.sort();
        names
    };
    assert_eq!(names(&dir), names(&plain));
    for name in names(&dir) { assert_eq!(fs::read(dir.join(&name)).unwrap(), fs::read(plain.join(&name)).unwrap(), "{name:?}"); }
}

#[test]
fn packing_can_stop_anywhere() {
    let temp = Temp::new();
    let dir = temp.dir();
    for n in 0..30 { add(&dir, n, 100); }
    upgrade(&dir).unwrap();
    let mut n = 30;
    for (change, points) in [(pack as fn(&Path) -> Result<_>, &["written", "compressed", "laid out", "half", "confirmed"][..]), (|dir| free(dir).map(|_| Ends::load(dir).unwrap().head), &["confirmed"])] {
        for point in points {
            for _ in 0..12 { add(&dir, n, 300); n += 1; }
            let before = PARTS.map(|part| content(&dir, part));
            stopped(&dir, |dir| change(dir).is_err(), point);
            // Also as it is after a crash, for somebody who writes first and for somebody who reads first.
            for first in [0, 1] {
                let other = temp.0.join(format!("{point}-{n}-{first}")).join("s");
                folder(other.parent().unwrap());
                copy(&dir, &other);
                if first == 0 { add(&other, 5000, 50); } else { agree(&other, &reader(&other)); }
                for (part, before) in PARTS.into_iter().zip(&before) { assert!(content(&other, part).starts_with(before), "{point}"); }
                pack(&other).unwrap();
                free(&other).unwrap();
                add(&other, 5001, 50);
                agree(&other, &reader(&other));
                assert_eq!(state(&other).spare, 0);
            }
            pack(&dir).unwrap();
        }
    }
}

#[test]
fn others_can_go_on_while_a_history_is_packed() {
    let temp = Temp::new();
    let dir = temp.dir();
    for n in 0..60 { add(&dir, n, 200); }
    upgrade(&dir).unwrap();
    let (at, (send, others)) = (dir.clone(), std::sync::mpsc::channel());
    STOP.set(Some(Box::new(move |reached| {
        if reached != "compressed" { return Ok(()); }
        std::thread::scope(|scope| scope.spawn(|| add(&at, 100, 5000)).join().unwrap());
        // Whoever wants to remove or compress something now has to wait. Otherwise the new pack could go before it counts.
        let at = at.clone();
        send.send(std::thread::spawn(move || { free(&at).unwrap(); pack(&at).unwrap(); free(&at).unwrap() })).unwrap();
        std::thread::sleep(std::time::Duration::from_millis(50));
        Ok(())
    })));
    pack(&dir).unwrap();
    STOP.set(None);
    others.recv().unwrap().join().unwrap();
    agree(&dir, &reader(&dir));
    free(&dir).unwrap();
    agree(&dir, &reader(&dir));
}

#[test]
fn damage_in_a_pack_is_noticed_and_named() {
    let temp = Temp::new();
    let dir = temp.dir();
    for n in 0..80 { add(&dir, n, 300); }
    upgrade(&dir).unwrap();
    pack(&dir).unwrap();
    let ends = Ends::load(&dir).unwrap();
    let (name, stream) = (ends.packs[0].name(), "s");
    let good = fs::read(dir.join(&name)).unwrap();
    let all = |dir: &Path| check(dir, stream, &ends.packs, 0);
    all(&dir).unwrap();
    assert_eq!(upkeep::check_copy(dir.clone()).unwrap().packs, ends.packs.len());
    let wrong = |error: Box<dyn std::error::Error>| assert!(error.to_string().contains(&name), "{error}");
    for at in [3, 60, good.len() / 3, good.len() - 50, good.len() - 1] {
        let mut bytes = good.clone();
        bytes[at] ^= 1;
        fs::write(dir.join(&name), bytes).unwrap();
        wrong(all(&dir).unwrap_err());
        assert!(upkeep::check_copy(dir.clone()).is_err());
        // What it repeats may not go then.
        wrong(free(&dir).unwrap_err());
    }
    fs::write(dir.join(&name), &good[..good.len() - 1]).unwrap();
    wrong(all(&dir).unwrap_err());
    fs::remove_file(dir.join(&name)).unwrap();
    wrong(Store::lock_copy(dir.clone()).unwrap().history().err().unwrap());
    // Any copy of it is as good, unless a symlink replaces the pack file.
    let outside = temp.0.join("elsewhere");
    fs::write(&outside, &good).unwrap();
    fs::set_permissions(&outside, std::os::unix::fs::PermissionsExt::from_mode(0o600)).unwrap();
    std::os::unix::fs::symlink(&outside, dir.join(&name)).unwrap();
    assert!(crate::snapshot::Taken::new(&dir, ends.clone()).is_err());
    fs::remove_file(dir.join(&name)).unwrap();
    fs::write(dir.join(&name), &good).unwrap();
    fs::set_permissions(dir.join(&name), std::os::unix::fs::PermissionsExt::from_mode(0o600)).unwrap();
    assert!(crate::snapshot::Taken::new(&dir, ends.clone()).is_ok());
    all(&dir).unwrap();
    agree(&dir, &reader(&dir));
}
