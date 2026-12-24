use super::*;
use crate::{lookup::tests::{agree, id, reader, session, writer, Temp}, upkeep::upgrade, Known, Lookup, STOP};
use std::thread;

const WAITS: [Duration; 2] = [Duration::from_secs(20); 2];

fn new_history() -> (Temp, PathBuf) {
    let temp = Temp::new();
    upgrade(&temp.dir()).unwrap();
    let dir = temp.dir();
    (temp, dir)
}

/// Somebody asks for a record with this number, and hears if it is new and how many there are then.
fn judge(lookup: &mut Lookup, asked: Asked<Vec<u8>>) -> Option<(bool, u64)> {
    let n: u64 = serde_json::from_slice(match asked { Asked::Own(asked) => asked, Asked::Other(asked) => asked }).ok()?;
    assert_ne!(n, 666, "a request that breaks whoever judges it");
    let new = lookup.record(id(n)).unwrap().is_none();
    if new { lookup.prepare(vec![session(n)]).unwrap(); }
    Some((new, lookup.count()))
}

fn ask(dir: &Path, n: u64) -> Result<(bool, u64)> { asking(dir, &n.to_string(), WAITS) }

fn asking(dir: &Path, asked: &str, waits: [Duration; 2]) -> Result<(bool, u64)> {
    let mut answers = Together { dir: dir.to_owned(), waits, kept: None, aside: None, rest: None }.add(&[asked.into()], Vec::clone, judge)?;
    assert_eq!(answers.len(), 1);
    Ok(answers.remove(0))
}

fn files(dir: &Path) -> Vec<String> {
    let folder = dir.join("waiting");
    if !folder.exists() { return vec![]; }
    fs::read_dir(folder).unwrap().map(|file| file.unwrap().path().extension().unwrap().to_str().unwrap().to_owned()).collect()
}

fn until(done: impl Fn() -> bool) {
    let start = Instant::now();
    while !done() { assert!(start.elapsed() < Duration::from_secs(20)); thread::sleep(Duration::from_millis(1)); }
}

#[test]
fn everybody_gets_the_answer_to_their_own_request_from_a_few_writes() {
    let (_temp, dir) = new_history();
    ask(&dir, 1000).unwrap();
    // All of them wait while somebody holds the lock. Two ask for each record.
    let first = writer(&dir);
    let mut answers: Vec<_> = thread::scope(|scope| {
        let asking: Vec<_> = (0..40).map(|n| { let dir = &dir; scope.spawn(move || (n / 2, ask(dir, n / 2).unwrap())) }).collect();
        until(|| files(&dir).len() == 40);
        drop(first);
        asking.into_iter().map(|one| one.join().unwrap()).collect()
    });
    answers.sort();
    // One of each two was first, and nobody hears of a number that another group has.
    for pair in answers.chunks(2) { assert_eq!((pair[0].0, pair[0].1.0, pair[1].1.0), (pair[1].0, false, true)); }
    let mut places: Vec<_> = answers.iter().filter(|(_, (new, _))| *new).map(|(_, (_, count))| *count).collect();
    places.sort();
    assert_eq!(places, (2..22).collect::<Vec<_>>());
    let open = reader(&dir);
    assert_eq!((open.count(), open.groups(None).unwrap().count()), (21, 21));
    // A write for each of them would have taken 21 turns.
    assert!(writer(&dir).ends.as_ref().unwrap().turns() < 12, "{}", writer(&dir).ends.as_ref().unwrap().turns());
    assert!(files(&dir).is_empty());
    agree(&dir, &open);
}

/// Let somebody ask, and take the request as a helper that stops there.
fn helped_until(point: &str, dir: &Path) -> (bool, u64) {
    let first = writer(dir);
    thread::scope(|scope| {
        let asking = scope.spawn(|| ask(dir, 7).unwrap());
        until(|| files(dir) == ["wait"]);
        let mut helper = first;
        if point == "taken" {
            let path = fs::read_dir(dir.join("waiting")).unwrap().next().unwrap().unwrap().path();
            assert!(helper.take(path).unwrap().is_some());
        } else {
            judge(&mut helper, Asked::Other(b"5")).unwrap();
            assert_eq!(helper.help(&mut judge).unwrap().len(), 1);
            if point != "answered" {
                let point = point.to_owned();
                STOP.set(Some(Box::new(move |reached| if reached == point { Err(crate::rows::Trouble::Busy) } else { Ok(()) })));
                assert!(helper.confirm().is_err());
                STOP.set(None);
            }
        }
        assert_eq!(files(dir), ["taken"]);
        drop(helper);
        asking.join().unwrap()
    })
}

#[test]
fn a_helper_that_stops_at_any_point_never_leaves_a_wrong_answer() {
    for (point, answer) in [("taken", (true, 2)), ("answered", (true, 2)), ("written", (true, 3)), ("confirmed", (true, 3))] {
        let (_temp, dir) = new_history();
        ask(&dir, 1000).unwrap();
        assert_eq!(helped_until(point, &dir), answer, "{point}");
        let open = reader(&dir);
        assert_eq!((open.count(), open.record(id(7)).unwrap().is_some()), (answer.1, true), "{point}");
        assert!(files(&dir).is_empty());
        agree(&dir, &open);
    }
}

#[test]
fn a_request_gets_a_second_helper_but_not_a_third() {
    let (_temp, dir) = new_history();
    ask(&dir, 1000).unwrap();
    let mut first = writer(&dir);
    thread::scope(|scope| {
        let asking = scope.spawn(|| ask(&dir, 7).unwrap());
        until(|| files(&dir) == ["wait"]);
        let path = || fs::read_dir(dir.join("waiting")).unwrap().next().unwrap().unwrap().path();
        for state in ["taken", "again"] {
            assert!(first.take(path()).unwrap().is_some());
            assert_eq!(files(&dir), [state]);
        }
        assert!(first.take(path()).unwrap().is_none());
        assert!(first.help(&mut judge).unwrap().is_empty());
        drop(first);
        assert_eq!(asking.join().unwrap(), (true, 2));
    });
    assert!(files(&dir).is_empty());
}

#[test]
fn whoever_goes_on_after_others_knows_what_they_wrote() {
    for format in [1, 2] {
        let (_temp, dir) = if format == 2 { new_history() } else { let temp = Temp::new(); let dir = temp.dir(); (temp, dir) };
        let mut open = Together { dir: dir.clone(), waits: WAITS, kept: None, aside: None, rest: None };
        let mut add = |numbers: &[u64]| -> Vec<(bool, u64)> {
            let asked: Vec<_> = numbers.iter().map(|n| n.to_string().into_bytes()).collect();
            open.add(&asked, Vec::clone, judge).unwrap()
        };
        assert_eq!(add(&[1, 2, 1]), [(true, 1), (true, 2), (false, 2)]);
        assert_eq!(add(&[3]), [(true, 3)]);
        // Somebody else adds the same, enough to replace the files with the rows several times.
        for n in 4..40 { ask(&dir, n).unwrap(); }
        assert_eq!(add(&[4, 39, 40]), [(false, 39), (false, 39), (true, 40)]);
        for n in 41..80 { assert_eq!(add(&[n]), [(true, n)]); }
        agree(&dir, &reader(&dir));
        // Somebody removes the rows, or puts an earlier copy of the whole history back.
        fs::remove_dir_all(crate::past::made::<Archive>(&dir)).unwrap();
        assert_eq!(add(&[80, 5]), [(true, 80), (false, 80)]);
        let copy = dir.parent().unwrap().join("copy");
        crate::lookup::tests::copy(&dir, &copy);
        assert_eq!(add(&[81, 82]), [(true, 81), (true, 82)]);
        for file in fs::read_dir(&copy).unwrap() {
            let file = file.unwrap();
            if file.path().is_file() { fs::copy(file.path(), dir.join(file.file_name())).unwrap(); }
        }
        assert_eq!(add(&[82, 80]), [(true, 81), (false, 81)]);
        agree(&dir, &reader(&dir));
    }
}

#[test]
fn a_request_that_breaks_its_helper_harms_only_its_owner() {
    let (_temp, dir) = new_history();
    ask(&dir, 1000).unwrap();
    let first = writer(&dir);
    thread::scope(|scope| {
        let bad = scope.spawn(|| ask(&dir, 666).map_err(|error| error.to_string()));
        let strange = scope.spawn(|| asking(&dir, "\"what?\"", WAITS).map_err(|error| error.to_string()));
        until(|| files(&dir).len() == 2);
        let good: Vec<_> = (0..6).map(|n| { let dir = &dir; scope.spawn(move || ask(dir, n).unwrap().0) }).collect();
        until(|| files(&dir).len() == 8);
        drop(first);
        assert!(good.into_iter().all(|one| one.join().unwrap()));
        assert!(bad.join().is_err());
        assert!(strange.join().unwrap().is_err_and(|error| error.contains("cannot be read")));
    });
    assert_eq!(reader(&dir).count(), 7);
    // A process that ends removes its request. If it was killed, the next helper does.
    let folder = dir.join("waiting");
    for state in ["wait", "taken", "new"] { fs::write(folder.join(format!("left.{state}")), sealed(b"8").unwrap()).unwrap(); }
    for file in fs::read_dir(&folder).unwrap() {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(file.unwrap().path(), fs::Permissions::from_mode(0o600)).unwrap();
    }
    assert!(ask(&dir, 9).unwrap().0);
    assert_eq!(files(&dir), ["new"], "one that is just being made can belong to somebody");
    assert_eq!((reader(&dir).count(), reader(&dir).record(id(8)).unwrap()), (8, None));
}

#[test]
fn whoever_gives_up_was_not_recorded_unless_somebody_took_the_request() {
    let (_temp, dir) = new_history();
    ask(&dir, 1000).unwrap();
    let brief = Duration::from_millis(60);
    let first = writer(&dir);
    let error = asking(&dir, "1", [brief; 2]).unwrap_err().to_string();
    assert!(error.contains("kept the history busy"), "{error}");
    assert!(files(&dir).is_empty());
    // Taken, but its helper does not finish in time.
    let mut helper = first;
    thread::scope(|scope| {
        let asking = scope.spawn(|| asking(&dir, "2", [Duration::from_secs(1); 2]).unwrap_err().to_string());
        until(|| files(&dir) == ["wait"]);
        assert_eq!(helper.help(&mut judge).unwrap().len(), 1);
        assert!(asking.join().unwrap().contains("may be recorded or not"));
    });
    helper.confirm().unwrap();
    drop(helper);
    assert_eq!((reader(&dir).record(id(1)).unwrap(), reader(&dir).record(id(2)).unwrap().is_some()), (None, true));
    // Trying again says what is true.
    assert!(!ask(&dir, 2).unwrap().0 && ask(&dir, 1).unwrap().0);
}

#[test]
fn a_waiter_that_takes_the_lock_judges_its_own_request_once_and_caps_unconfirmed_helpers() {
    use std::sync::{Arc, Mutex};

    let (_temp, dir) = new_history();
    ask(&dir, 1000).unwrap();
    // A waiter posts its request, then wins the lock itself: it must never re-judge its own file in help().
    let first = writer(&dir);
    let seen = Arc::new(Mutex::new(Vec::new()));
    let answer = thread::scope(|scope| {
        let dir_ref = &dir;
        let seen_ref = Arc::clone(&seen);
        let asking = scope.spawn(move || {
            let mut together = Together { dir: dir_ref.to_owned(), waits: WAITS, kept: None, aside: None, rest: None };
            together.add(&[b"42".to_vec()], Vec::clone, |lookup, asked| {
                seen_ref.lock().unwrap().push(matches!(asked, Asked::Own(_)));
                judge(lookup, asked)
            }).unwrap()
        });
        until(|| files(&dir) == ["wait"]);
        drop(first);
        asking.join().unwrap()
    });
    assert_eq!(answer, vec![(true, 2)]);
    assert_eq!(*seen.lock().unwrap(), vec![true]);
    assert!(files(&dir).is_empty());
    agree(&dir, &reader(&dir));

    // A helper that wrote an unconfirmed answer and stopped still counts toward the two-helper cap.
    let mut first = writer(&dir);
    thread::scope(|scope| {
        let asking = scope.spawn(|| ask(&dir, 77).unwrap());
        until(|| files(&dir) == ["wait"]);
        let path = || fs::read_dir(dir.join("waiting")).unwrap().next().unwrap().unwrap().path();
        assert_eq!(first.help(&mut judge).unwrap().len(), 1);
        assert_eq!(files(&dir), ["taken"]);
        // Second helper sees the unconfirmed answer and advances it to .again.
        assert!(first.take(path()).unwrap().is_some());
        assert_eq!(files(&dir), ["again"]);
        // A third helper leaves it for its owner.
        assert!(first.take(path()).unwrap().is_none());
        assert!(first.help(&mut judge).unwrap().is_empty());
        drop(first);
        assert_eq!(asking.join().unwrap(), (true, 3));
    });
    assert!(files(&dir).is_empty());
    agree(&dir, &reader(&dir));
}
