//! The files in a checkout that say what events may hold, and the journal's
//! copy of them. The files are for people and reviews. The copy decides.
use super::{fail, print, shared, usage, Failure};
use crate::Result;
use itl_local::agents::checkout;
use itl_work::{Actor, Ask, Declare, Kind, Request};
use serde_json::{json, Map, Value};
use std::{
    collections::BTreeMap, env, fs::{self, File}, io::{ErrorKind, Read, Write}, os::unix::fs::OpenOptionsExt, path::Path,
    process::{Command, Stdio},
};

const FOLDER: &str = ".itl/events";
const SCHEMA: &str = "itl-events/v1";
/// Far more than anybody writes by hand.
const LARGEST: u64 = 1 << 20;

/// TOML is read as `itl questions` reads it, by Python. It sees no file, only this text.
const READER: &str = r#"
import json, sys
try:
    import tomllib
except ImportError:
    sys.exit("reading .itl/events needs Python 3.11 or newer")
found = []
for name, text in json.load(sys.stdin):
    try:
        found.append([name, tomllib.loads(text)])
    except ValueError as error:
        sys.exit(f"{name}: {error}")
try:
    print(json.dumps(found, allow_nan=False))
except (TypeError, ValueError):
    sys.exit("a declaration has only text, whole numbers, true, false, lists and tables")
"#;

fn parse(files: &[(String, String)]) -> Result<Vec<(String, Map<String, Value>)>> {
    let path = env::var_os("PATH").unwrap_or_default();
    let path = env::join_paths(env::split_paths(&path).filter(|part| part.is_absolute()))?;
    let mut child = Command::new("python3").env("PATH", path).args(["-I", "-S", "-B", "-c", READER])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()
        .map_err(|e| format!("cannot start Python 3.11+ to read {FOLDER} ({e})"))?;
    // It reads everything before it writes, so neither side can wait for the other.
    let sent = child.stdin.take().expect("piped").write_all(&serde_json::to_vec(files)?);
    let done = child.wait_with_output()?;
    if !done.status.success() { return fail(3, String::from_utf8_lossy(&done.stderr).trim()); }
    sent?;
    Ok(serde_json::from_slice(&done.stdout)?)
}

/// Every kind in the files, by name, with the file it is in.
fn declared(root: &Path) -> Result<BTreeMap<String, (String, Declare)>> {
    // O_NOFOLLOW on the file alone would still follow a linked parent.
    let mut folder = root.to_owned();
    for part in Path::new(FOLDER) {
        folder.push(part);
        match folder.symlink_metadata() {
            Err(e) if e.kind() == ErrorKind::NotFound => return fail(2, format!("no {FOLDER} in this checkout")),
            Err(e) => return Err(e.into()),
            Ok(meta) if !meta.is_dir() => return fail(3, format!("{} must be an ordinary folder", folder.display())),
            Ok(_) => {}
        }
    }
    let mut files = Vec::new();
    for file in fs::read_dir(&folder)? {
        let file = file?;
        let name = file.file_name().to_string_lossy().into_owned();
        if !name.ends_with(".toml") || name.starts_with('.') { continue; }
        let mut text = String::new();
        // Never follow a link out of the checkout or wait on a pipe.
        let file = File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(file.path())
            .map_err(|e| format!("cannot read {FOLDER}/{name} ({e})"))?;
        if !file.metadata()?.is_file() { return fail(3, format!("{FOLDER}/{name} is not an ordinary file")); }
        file.take(LARGEST + 1).read_to_string(&mut text).map_err(|e| format!("cannot read {FOLDER}/{name} ({e})"))?;
        if text.len() as u64 > LARGEST { return fail(3, format!("{FOLDER}/{name} is larger than 1 MiB")); }
        files.push((name, text));
    }
    files.sort();
    let mut kinds = BTreeMap::new();
    for (file, mut tables) in parse(&files)? {
        if tables.remove("schema") != Some(SCHEMA.into()) { return fail(3, format!("{file}: expected schema = \"{SCHEMA}\"")); }
        for (kind, table) in tables {
            let bad = |why: String| Failure { code: 3, text: format!("{file}: {kind}: {why}") };
            let Value::Object(mut table) = table else { return Err(bad("expected a table".into()).into()) };
            if table.insert("kind".into(), kind.clone().into()).is_some_and(|name| name != kind) {
                return Err(bad("kind disagrees with the table name".into()).into());
            }
            let ask: Declare = serde_json::from_value(table.into()).map_err(|e| bad(e.to_string()))?;
            ask.check().map_err(bad)?;
            if let Some((other, _)) = kinds.insert(kind.clone(), (file.clone(), ask)) {
                return fail(3, format!("{kind} is in {other} and in {file}"));
            }
        }
    }
    Ok(kinds)
}

/// How one declaration in a file compares with the journal.
#[derive(Debug, PartialEq)]
enum Compared {
    Same,
    New,
    /// The same facts, with another sentence for people.
    Reworded,
    /// Other facts under a version that the journal has. It never takes them.
    Changed { free: Option<u32> },
}

fn compare(ask: &Declare, journal: &[Kind]) -> Compared {
    let (kind, versions) = (Kind::from(ask), journal.iter().filter(|known| known.kind == ask.kind));
    let last = versions.clone().map(|known| known.version).max().unwrap_or(0);
    match versions.clone().find(|known| known.version == ask.version) {
        None => Compared::New,
        Some(known) if known.allows_like(&kind) => if known.says == kind.says { Compared::Same } else { Compared::Reworded },
        Some(_) => Compared::Changed { free: last.checked_add(1) },
    }
}

fn journal() -> Result<Vec<Kind>> {
    let (kinds, warning) = shared()?.read(|draft, _| draft.kinds()).map_err(super::refused)?;
    super::warn(warning);
    Ok(kinds)
}

fn count(n: usize, what: &str) -> String { format!("{n} {what}{}", if n == 1 { "" } else { "s" }) }

pub(super) fn run(command: Option<&str>, by: impl FnOnce() -> Result<Actor>) -> Result<()> {
    let Some(command) = command else { return print(&json!({"kinds": journal()?})) };
    if !matches!(command, "check" | "update") { return usage("kinds takes check, update or nothing"); }
    let (root, _) = checkout(&env::current_dir()?)?;
    let (files, journal) = (declared(&root)?, journal()?);
    let (mut news, mut changed, mut lacks) = (Vec::new(), Vec::new(), false);
    for (kind, (file, ask)) in &files {
        let version = ask.version;
        match compare(ask, &journal) {
            Compared::Same => {}
            Compared::New => { lacks = true; news.push((ask, format!("{file}: {kind} {version} is new"))); }
            Compared::Reworded => news.push((ask, format!("{file}: {kind} {version} is described in other words in the journal"))),
            Compared::Changed { free } => {
                let next = free.map_or_else(|| "an unused version".to_owned(), |v| format!("version {v}"));
                changed.push(format!("{file}: {kind} {version} is in the journal with other facts. A version never changes, so use {next}"));
            }
        }
    }
    for line in &changed { println!("{line}"); }
    if !changed.is_empty() {
        // Repeating it cannot help. Somebody has to decide on the version.
        return fail(if command == "check" { 1 } else { 5 }, format!("{} to change first, and nothing was copied", count(changed.len(), "kind")));
    }
    for (_, line) in &news { println!("{line}"); }
    if command == "check" {
        // Another checkout may declare them. Or somebody copied a file that never landed.
        let others: Vec<_> = journal.iter().filter(|known| !files.contains_key(&known.kind)).map(|known| format!("{} {}", known.kind, known.version)).collect();
        if !others.is_empty() { println!("No file here declares {}, which the journal has.", others.join(", ")); }
        if lacks { return fail(1, "the journal lacks this. Once the change has landed, run `itl work kinds update`"); }
        if !news.is_empty() { return fail(1, "only words differ. If those here are the newer ones, run `itl work kinds update` once they have landed"); }
        println!("The journal has the {} that the files here declare.", count(files.len(), "kind"));
        // An older checkout goes on with the version that it knows.
        for known in &journal {
            if files.get(&known.kind).is_some_and(|(_, ask)| ask.version < known.version) {
                println!("It also has {} {}, which is newer than this checkout.", known.kind, known.version);
            }
        }
        return Ok(());
    }
    if news.is_empty() { println!("The journal has all {} already.", count(files.len(), "kind")); return Ok(()); }
    let changes = news.iter().map(|(ask, _)| Ask::Declare((*ask).clone())).collect();
    let request = Request { id: format!("kinds-{}", itl_local::fresh()?), by: Some(by()?), code: None, call: None, itl: None, expect: None, changes };
    super::record(request, |_| Ok(()))?;
    println!("Copied {} into the journal.", count(news.len(), "kind"));
    Ok(())
}

#[test]
fn a_file_is_compared_version_by_version() {
    let ask = |version: u32, says: &str, fact: &str| -> Declare {
        serde_json::from_value(json!({"kind": "K", "version": version, "role": "input", "says": says, "facts": {"a": fact}})).unwrap()
    };
    let journal = [Kind::from(&ask(1, "One", "name")), Kind::from(&ask(4, "One", "git"))];
    for (version, says, fact, expected) in [
        (1, "One", "name", Compared::Same), (1, "Two", "name", Compared::Reworded), (1, "One", "git", Compared::Changed { free: Some(5) }),
        (2, "One", "git", Compared::New), (4, "One", "git", Compared::Same), (5, "One", "flag", Compared::New),
    ] { assert_eq!(compare(&ask(version, says, fact), &journal), expected, "{version} {says} {fact}"); }
}
