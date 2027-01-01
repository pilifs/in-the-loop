//! `itl events append --stream` through the exact binary. It has to answer like single commands, however its lines arrive.
use serde_json::{json, Value};
use std::{fs::File, io::{Read, Seek, Write}, path::PathBuf, process::{Command, Stdio}, thread::sleep, time::Duration};

struct Place { home: tempfile::TempDir }

impl Place {
    fn new(second_format: bool) -> Self {
        let place = Self { home: tempfile::tempdir().unwrap() };
        std::fs::create_dir(place.repo()).unwrap();
        for args in [&["init", "-q"][..], &["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-q", "--allow-empty", "-m", "start"]] {
            assert!(place.run("git", args).status().unwrap().success());
        }
        if second_format { assert!(place.itl(&["history", "upgrade"]).output().unwrap().status.success()); }
        place
    }

    fn repo(&self) -> PathBuf { self.home.path().join("repo") }

    fn run(&self, program: &str, args: &[&str]) -> Command {
        self.isolated(Command::new(program), args)
    }

    fn isolated(&self, mut command: Command, args: &[&str]) -> Command {
        command.args(args).current_dir(self.repo()).env_clear().env("PATH", "/usr/bin:/bin").env("HOME", self.home.path())
            .env("GIT_CONFIG_NOSYSTEM", "1").env("GIT_CONFIG_GLOBAL", "/dev/null");
        command
    }

    fn itl(&self, args: &[&str]) -> Command { self.run(env!("CARGO_BIN_EXE_itl"), args) }

    /// Write these pieces one after the other. Returns the exit status, what it printed and its last words.
    fn append(&self, stream: bool, pieces: &[&[u8]]) -> (i32, String, String) {
        let [mut out, mut err] = [(); 2].map(|()| tempfile::tempfile_in(self.home.path()).unwrap());
        let args = ["events", "append", "--stream"];
        let mut program = self.itl(&args[..2 + usize::from(stream)]).stdin(Stdio::piped())
            .stdout(out.try_clone().unwrap()).stderr(err.try_clone().unwrap()).spawn().unwrap();
        let mut input = program.stdin.take().unwrap();
        for (n, piece) in pieces.iter().enumerate() {
            // It can have ended already.
            if input.write_all(piece).and_then(|()| input.flush()).is_err() { break; }
            // The end comes at once, so that it often arrives together with the last line.
            if n % 4 == 1 && n + 1 < pieces.len() { sleep(Duration::from_millis(3)); }
        }
        drop(input);
        let status = program.wait().unwrap().code().unwrap();
        let read = |file: &mut File| { let mut text = String::new(); file.rewind().unwrap(); file.read_to_string(&mut text).unwrap(); text };
        (status, read(&mut out), read(&mut err))
    }

    fn stream(&self, pieces: &[&[u8]]) -> Vec<Value> {
        let (status, out, err) = self.append(true, pieces);
        assert_eq!((status, err.as_str()), (0, ""));
        out.lines().map(|line| serde_json::from_str(line).unwrap()).collect()
    }

    /// A single command, with its answer in the words of a stream.
    fn once(&self, batch: &str) -> Value {
        match self.append(false, &[batch.as_bytes()]) {
            (0, out, _) => serde_json::from_str(&out).unwrap(),
            (status, _, err) => json!({"error": err.trim_end().strip_prefix("itl: ").unwrap(), "status": status}),
        }
    }

    /// What is recorded, except when.
    fn events(&self) -> Vec<Value> {
        let pages = String::from_utf8(self.itl(&["events", "changes", "--stream"]).output().unwrap().stdout).unwrap();
        let mut events: Vec<_> = pages.lines().flat_map(|page| serde_json::from_str::<Value>(page).unwrap()["events"].as_array().unwrap().clone()).collect();
        for event in &mut events { event.as_object_mut().unwrap().remove("recorded_ms").unwrap(); }
        events
    }
}

fn event(key: &str, data: &str) -> String {
    format!(r#"{{"source":"s","key":"{key}","kind":"K","version":1,"occurred":null,"inputs":[],"data":{data}}}"#)
}

#[test]
fn a_stream_answers_like_single_commands_however_its_lines_arrive() {
    let (a, needs) = (event("a", r#"{"n":-0.0,"wide":1e300,"text":"é \" \\ \u00e9"}"#), event("n", "{}").replace("[]", r#"["00000000000000000000000000000001"]"#));
    let other_form = r#" {"key": "a", "data": {"wide": 1.0e+300, "n": 0.0, "text": "\u00e9 \u0022 \\ é"}, "inputs": [], "source": "s", "kind": "K", "occurred": null, "version": 1} "#;
    let batches = [
        // One in a line of its own, then the same in another form, also twice in one batch.
        a.clone(), other_form.into(), format!("{},{}", event("b", r#"{"n":-0.0}"#), event("b", r#"{"n":0.0}"#)), String::new(),
        // Refusals of all kinds between others.
        event("a", "{}"), "{".into(), event("c", r#"{"n":18446744073709551617}"#), event("c", r#"{"x":1,"x":2}"#), event("", "{}"), needs,
        format!("{},{}", event("c", r#"{"n":1}"#), event("c", r#"{"n":1.0}"#)),
        format!("{},{a},{}", event("c", r#"{"n":[0.1,5e-324,1.2345678901234568e20]}"#), event("d", &format!(r#"{{"long":"{}"}}"#, "x".repeat(70_000)))),
        event("last", "{}"),
    ].map(|batch| format!("[{batch}]"));
    for second_format in [false, true] {
        let (single, streamed) = (Place::new(second_format), Place::new(second_format));
        let said: Vec<_> = batches.iter().map(|batch| single.once(batch)).collect();
        let count = |answer: &Value| answer["added"].as_array().map_or_else(|| -answer["status"].as_i64().unwrap(), |added| added.len() as i64);
        assert_eq!(said.iter().map(count).collect::<Vec<_>>(), [1, 0, 1, 0, -5, -3, -3, -3, -2, -2, -5, 2, 1]);
        // Cut it anywhere, also within a letter. The last line has no end.
        let text = batches.join("\n").into_bytes();
        let pieces: Vec<_> = text[..900].chunks(37).chain(text[900..].chunks(30_011)).collect();
        assert_eq!(streamed.stream(&pieces), said);
        assert_eq!(streamed.events(), single.events());
        // Again, all at once.
        let again: Vec<_> = streamed.stream(&[&text, b"\n"]).iter().map(count).collect();
        assert_eq!(again, [0, 0, 0, 0, -5, -3, -3, -3, -2, -2, -5, 0, 0]);
        for _ in 0..4 { assert_eq!(streamed.stream(&[b"[]\n[]\n"]).len(), 2); }
        assert_eq!(streamed.events().len(), 5);
    }
}

#[test]
fn a_stream_keeps_the_order_of_many_lines_and_ends_at_one_that_is_too_long() {
    let place = Place::new(true);
    // So much that several threads read it.
    let text: String = (0..1500).map(|n| format!("[{}]\n", event(&format!("{n}"), &format!(r#"{{"text":"{}"}}"#, "x".repeat(n % 7 * 100))))).collect();
    let (status, out, err) = place.append(true, &[text.as_bytes(), &vec![b' '; (8 << 20) + 1], b"\n[]\n"]);
    assert_eq!((status, err.as_str()), (3, "itl: invalid event payload: event batch exceeds 8 MiB\n"));
    let said: Vec<Value> = out.lines().map(|line| serde_json::from_str(line).unwrap()).collect();
    let events: Vec<_> = place.events();
    assert_eq!((said.len(), events.len()), (1500, 1500));
    for (n, (answer, event)) in said.iter().zip(&events).enumerate() {
        assert_eq!((&answer["added"], event["key"].as_str().unwrap()), (&json!([event["id"]]), n.to_string().as_str()));
    }
}

#[test]
fn a_complete_oversized_event_line_stops_before_the_next_batch() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    const LIMIT: usize = 8 << 20;
    let place = Place::new(false);
    // A regular file delivers the extra byte and the LF in the same read.
    // Waiting for a sleep between pipe writes cannot force that boundary.
    let mut input = tempfile::tempfile_in(place.home.path()).unwrap();
    writeln!(input, "[{}]", event("before", "{}")).unwrap();
    writeln!(input, "[]{}", " ".repeat(LIMIT - 2)).unwrap();
    writeln!(input, "[]{}", " ".repeat(LIMIT - 1)).unwrap();
    writeln!(input, "[{}]", event("after", "{}")).unwrap();
    input.rewind().unwrap();
    let done = place.isolated(Command::new(env!("CARGO_BIN_EXE_itl")), &["events", "append", "--stream"])
        .stdin(input).output().unwrap();
    assert_eq!(done.status.code(), Some(3));
    assert_eq!(done.stderr, b"itl: invalid event payload: event batch exceeds 8 MiB\n");
    let answers: Vec<Value> = String::from_utf8(done.stdout).unwrap().lines().map(|s| serde_json::from_str(s).unwrap()).collect();
    let events = place.events();
    assert_eq!(events.len(), 1);
    assert_eq!(events[0]["key"], "before");
    assert_eq!(answers, [json!({"added":[events[0]["id"]]}), json!({"added":[]})]);
}

/// As if no file could get larger than 16 KB. Whoever writes more gets an error then, like on a full disk.
const SMALL_DISK: &str = "trap '' XFSZ; ulimit -f 32; exec \"$@\"";

#[test]
fn a_disk_that_is_nearly_full_takes_every_event_that_fits() {
    let place = Place::new(true);
    let add = |n: usize, disk: &str| {
        let event = json!([{"source": "manual/disk", "key": n.to_string(), "kind": "Seen", "version": 1, "occurred": null, "inputs": [], "data": {}}]);
        let mut program = place.run("sh", &["-c", disk, "sh", env!("CARGO_BIN_EXE_itl"), "events", "append"])
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        program.stdin.take().unwrap().write_all(event.to_string().as_bytes()).unwrap();
        let out = program.wait_with_output().unwrap();
        out.status.success().then(|| serde_json::from_slice::<Value>(&out.stdout).unwrap()["added"].as_array().unwrap().len())
    };
    // From the first one on, the zeros that itl writes ahead would need more room than there is.
    let fit = (0..60).take_while(|n| add(*n, SMALL_DISK) == Some(1)).count();
    assert!((20..60).contains(&fit), "{fit}");
    assert_eq!(add(0, SMALL_DISK), Some(0), "what is there already needs no room");
    // With more room it goes on where it was.
    assert!(add(fit, "exec \"$@\"").is_some() && add(fit + 1, "exec \"$@\"") == Some(1));
    let check = place.itl(&["history", "check"]).output().unwrap();
    assert!(check.status.success() && String::from_utf8(check.stdout).unwrap().contains(&format!(" {} payloads", fit + 2)), "{fit}");
}
