//! `itl history check` through the exact binary: what it says of the records, and what of the files for faster lookups that
//! follow from them. A check sets wrong ones aside, so each question gets histories of its own.
use std::{fs, io::Write, os::unix::fs::DirBuilderExt, path::{Path, PathBuf}, process::{Command, Output, Stdio}};
use tempfile::TempDir;

/// A home with some projects, each with a history of so many events. Nothing of this machine's own is read.
fn person(projects: &[(&str, usize)]) -> TempDir {
    let home = tempfile::tempdir().unwrap();
    for (project, events) in projects {
        fs::create_dir(home.path().join(project)).unwrap();
        for args in [&["init", "-q"][..], &["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-q", "--allow-empty", "-m", "start"]] {
            assert!(command(&home, project, "git", args).status().unwrap().success());
        }
        for n in 0..*events {
            let event = format!(r#"[{{"source":"made-up","key":"{n}","kind":"Noted","version":1,"inputs":[],"data":{{"of":"{project}"}}}}]"#);
            let mut append = command(&home, project, env!("CARGO_BIN_EXE_itl"), &["events", "append"]).stdin(Stdio::piped()).stdout(Stdio::null()).spawn().unwrap();
            append.stdin.take().unwrap().write_all(event.as_bytes()).unwrap();
            assert!(append.wait().unwrap().success());
        }
    }
    home
}

fn command(home: &TempDir, project: &str, program: &str, args: &[&str]) -> Command {
    let mut command = Command::new(program);
    command.args(args).current_dir(home.path().join(project)).env_clear().env("PATH", "/usr/bin:/bin")
        .env("HOME", home.path()).env("XDG_STATE_HOME", home.path().join("state"))
        .env("GIT_CONFIG_NOSYSTEM", "1").env("GIT_CONFIG_GLOBAL", "/dev/null");
    command
}

fn itl(home: &TempDir, project: &str, args: &[&str]) -> Output { command(home, project, env!("CARGO_BIN_EXE_itl"), args).output().unwrap() }

fn good(out: &Output) -> &str {
    assert!(out.status.success() && out.stderr.is_empty(), "{out:?}");
    std::str::from_utf8(&out.stdout).unwrap()
}

fn history(home: &TempDir, project: &str) -> PathBuf { PathBuf::from(good(&itl(home, project, &["path"])).trim()) }

/// How a row of `--all` begins.
fn name(home: &TempDir, project: &str) -> String { format!("{} · ", &history(home, project).file_name().unwrap().to_str().unwrap()[..8]) }

/// The folder with what follows from the records.
fn lookups(history: &Path) -> PathBuf {
    fs::read_dir(history).unwrap().map(|file| file.unwrap().path())
        .find(|path| path.file_name().unwrap().to_str().unwrap().starts_with("rows-")).unwrap()
}

fn fill(folder: &Path, from: &Path) {
    for file in fs::read_dir(from).unwrap().map(Result::unwrap) { fs::copy(file.path(), folder.join(file.file_name())).unwrap(); }
}

/// Whole files, but those of another history. The records stay as they are.
fn mix_up(history: &Path, other: &Path) {
    let ours = lookups(history);
    for file in fs::read_dir(&ours).unwrap() { fs::remove_file(file.unwrap().path()).unwrap(); }
    fill(&ours, &lookups(other));
}

const SOUND: &str = "Everything is there and unchanged: ";
const RECORDS: &str = "The recorded data is there and unchanged: ";
const WRONG: &str = "Only the files for faster lookups were wrong. itl tried to set them aside";

// guards: esc-d8b0f5b53bf54b27966d30a4992e587e
#[test]
fn wrong_lookup_files_are_named_for_one_history_and_among_all_of_them() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let one = person(&[("clean", 1), ("mixed", 2)]);
    mix_up(&history(&one, "mixed"), &history(&one, "clean"));
    let said = itl(&one, "mixed", &["history", "check"]);
    let lines: Vec<_> = good(&said).lines().collect();
    assert_eq!(lines.len(), 2, "{lines:?}");

    let all = person(&[("clean", 1), ("mixed", 2)]);
    mix_up(&history(&all, "mixed"), &history(&all, "clean"));
    let said = itl(&all, "clean", &["history", "check", "--all"]);
    let rows = |project| {
        let name = name(&all, project);
        good(&said).lines().filter_map(|line| line.strip_prefix(&name)).collect::<Vec<_>>()
    };
    // One row each. The sound one says just what a check of its own does, and the other one the same two things as above.
    assert_eq!(good(&said).lines().count(), 2, "{said:?}");
    assert_eq!(rows("clean"), [good(&itl(&all, "clean", &["history", "check"])).trim_end()]);
    assert_eq!(rows("mixed"), [lines.join(" · ")]);
    assert!(lines[0].starts_with(&format!("{RECORDS}3 records in 2 groups")) && lines[1].starts_with(WRONG), "{lines:?}");
}

#[test]
fn lookup_files_that_are_missing_or_in_a_copy_are_no_fault() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let home = person(&[("clean", 1), ("bare", 2)]);
    let (clean, bare) = (history(&home, "clean"), history(&home, "bare"));
    let sound = good(&itl(&home, "bare", &["history", "check"])).to_owned();
    // A copy leaves them out. Only its records count, also if somebody adds wrong ones.
    let safe = home.path().join("safe");
    fs::DirBuilder::new().mode(0o700).create(&safe).unwrap();
    let copied = String::from_utf8(itl(&home, "bare", &["snapshot", safe.to_str().unwrap()]).stdout).unwrap();
    let check_copy = || itl(&home, "clean", &["history", "check", copied.trim()]);
    assert_eq!(good(&check_copy()), sound);
    let theirs = Path::new(copied.trim()).join(lookups(&bare).file_name().unwrap());
    fs::DirBuilder::new().mode(0o700).create(&theirs).unwrap();
    fill(&theirs, &lookups(&clean));
    assert_eq!(good(&check_copy()), sound);
    assert!(theirs.join("tip").exists());

    fs::remove_file(lookups(&bare).join("tip")).unwrap();
    assert_eq!(good(&itl(&home, "bare", &["history", "check"])), sound);
    assert!(good(&itl(&home, "bare", &["history", "check", "--all"])).contains(&(name(&home, "bare") + &sound)));
}

#[test]
fn damaged_records_still_fail_and_leave_the_other_rows_readable() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let home = person(&[("clean", 1), ("mixed", 2), ("damaged", 3)]);
    for project in ["mixed", "damaged"] { mix_up(&history(&home, project), &history(&home, "clean")); }
    // What a program gets doesn't change: a line for each history, with its full name.
    let states = itl(&home, "clean", &["history", "--json", "--all"]);
    let mut states: Vec<_> = good(&states).lines().map(|line| serde_json::from_str::<serde_json::Value>(line).unwrap()).collect();
    states.sort_by_key(|state| state["records"].as_u64());
    let known: Vec<_> = ["clean", "mixed", "damaged"].iter().zip([2, 3, 4]).map(|(project, records)| {
        let folder = history(&home, project);
        (folder.file_name().unwrap().to_str().unwrap().to_owned(), records)
    }).collect();
    assert_eq!(states.iter().map(|state| (state["history"].as_str().unwrap().to_owned(), state["records"].as_u64().unwrap())).collect::<Vec<_>>(), known);
    for state in &states {
        assert_eq!(state.as_object().unwrap().keys().collect::<Vec<_>>(), ["bytes", "files", "format", "head", "history", "packs", "records", "rows", "spare"]);
    }

    let events = history(&home, "damaged").join("events");
    let mut bytes = fs::read(&events).unwrap();
    let middle = bytes.len() / 2;
    bytes[middle] ^= 1;
    fs::write(&events, bytes).unwrap();

    let said = itl(&home, "clean", &["history", "check", "--all"]);
    let (out, err) = (std::str::from_utf8(&said.stdout).unwrap(), std::str::from_utf8(&said.stderr).unwrap());
    let [clean, mixed, damaged] = ["clean", "mixed", "damaged"].map(|project| name(&home, project));
    assert_eq!(said.status.code(), Some(1));
    assert!(out.lines().count() == 2 && out.contains(&(clean + SOUND)) && out.contains(&(mixed + RECORDS)) && out.matches(WRONG).count() == 1, "{out}");
    assert!(err.lines().count() == 1 && err.starts_with(&damaged) && !err.contains(WRONG), "{err}");
    let alone = itl(&home, "damaged", &["history", "check"]);
    assert!(alone.status.code() == Some(2) && alone.stdout.is_empty(), "{alone:?}");
}

// guards: esc-88ea0e86d0174e28a1a0aac997984c0d
#[test]
fn whole_lookup_files_of_another_history_never_pass_for_damaged_records() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    // The names have other lengths, so that the groups of the first one begin where the others have the middle of one.
    let home = person(&[("a much longer name", 3), ("one", 4), ("two", 4)]);
    let other = history(&home, "a much longer name");
    let events = history(&home, "two").join("events");
    let whole = fs::read(&events).unwrap();
    let mut damaged = whole.clone();
    damaged[whole.len() / 2] ^= 1;
    let all = || itl(&home, "one", &["history", "check", "--all"]);
    let alone = || itl(&home, "two", &["history", "check"]);

    fs::write(&events, &damaged).unwrap();
    let failed = |said: &Output| (said.status.code().unwrap(), String::from_utf8(said.stderr.clone()).unwrap());
    let before = (failed(&all()), failed(&alone()));
    assert_eq!((before.0.0, before.1.0), (1, 2));
    fs::write(&events, &whole).unwrap();

    // Both have wrong files now, and one of them damaged records too. What is said of those doesn't change.
    for project in ["one", "two"] { mix_up(&history(&home, project), &other); }
    fs::write(&events, &damaged).unwrap();
    let mixed = all();
    assert_eq!((failed(&mixed), failed(&alone())), before);
    let row = |said: &Output, project: &str| {
        let (text, name) = (std::str::from_utf8(&said.stdout).unwrap(), name(&home, project));
        text.lines().find_map(|line| line.strip_prefix(&name)).unwrap_or_default().to_owned()
    };
    let wrong = |row: &str| row.starts_with(&format!("{RECORDS}5 records in 4 groups")) && row.contains(WRONG);
    assert!(wrong(&row(&mixed, "one")) && row(&mixed, "two").is_empty(), "{mixed:?}");

    // The other one has sound records again. Alone it says so in two lines, and after that nothing is wrong any more.
    fs::write(&events, &whole).unwrap();
    let two = alone();
    assert!(good(&two).lines().count() == 2 && wrong(good(&two)), "{two:?}");
    let after = all();
    for project in ["one", "two"] { assert!(row(&after, project).starts_with(&format!("{SOUND}5 records in 4 groups")), "{after:?}"); }
}
