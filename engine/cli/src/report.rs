//! Pure views of local observations. No provider lookup and no effect runner.
use crate::{events::hooks::kinds, Result};
use std::io::{self, Write};
use itl_local::Store;
use itl_standard::{Id, Invocation, Oid, View};

pub type History = Option<itl_engine::journal::History<itl_standard::Archive>>;

#[derive(Default)]
pub struct Selection<'a> {
    offline: Option<&'a str>,
    at: Option<&'a str>,
}

impl<'a> Selection<'a> {
    pub fn historical(&self) -> bool { self.offline.is_some() || self.at.is_some() }

    // Shared by commands that link to each other. Keep the revision
    // and offline path together across each hop.
    pub fn parse(args: &[&'a str]) -> Result<(Self, Vec<&'a str>)> {
        Self::parse_with_values(args, &[])
    }

    // An application label can itself be "--at" or "--offline". Keep
    // each option and its literal value together for the calling parser.
    pub fn parse_with_values(mut args: &[&'a str], options: &[&str]) -> Result<(Self, Vec<&'a str>)> {
        let mut selection = Self::default();
        let mut rest = Vec::new();
        while let [first, tail @ ..] = args {
            match *first {
                "--at" | "--offline" => {
                    let [value, more @ ..] = tail else { return Err(format!("missing value for {first}").into()); };
                    let slot = if *first == "--at" { &mut selection.at } else { &mut selection.offline };
                    if slot.replace(*value).is_some() { return Err(format!("duplicate {first}").into()); }
                    args = more;
                }
                flag if options.contains(&flag) => {
                    let [value, more @ ..] = tail else { return Err(format!("missing value for {flag}").into()); };
                    rest.extend([*first, *value]);
                    args = more;
                }
                _ => { rest.push(*first); args = tail; }
            }
        }
        Ok((selection, rest))
    }

    pub fn print(self, render: impl FnOnce(&Store, History, &str, &mut Vec<u8>) -> Result<()>) -> Result<()> {
        let (store, history) = match self.offline {
            Some(dir) => Store::offline_at(dir.into(), self.at)?,
            None => Store::read_at(&live(self.at.is_none())?, self.at)?,
        };
        print(store, self.offline.is_some(), |store, suffix, out| {
            let pinned = self.at.map(|pin| format!(" --at {pin}{suffix}"));
            render(store, history, pinned.as_deref().unwrap_or(suffix), out)
        })
    }

    /// Event queries cover only this checkout's observations.
    pub fn commit(self, rev: &str, render: impl FnOnce(&Store, History, &Oid, &str, &mut Vec<u8>) -> Result<()>) -> Result<()> {
        self.why(rev, |s, history, id, suffix, out| render(s, history, id, suffix, out).map(|()| false))
    }

    /// The live renderer says whether its shared journal actually named the
    /// commit. Decide from that same read before releasing the buffered report.
    pub fn why(self, rev: &str, render: impl FnOnce(&Store, History, &Oid, &str, &mut Vec<u8>) -> Result<bool>) -> Result<()> {
        if self.historical() {
            let id = Oid::try_from(rev.to_owned())?;
            return self.print(|store, history, suffix, out| render(store, history, &id, suffix, out).map(drop));
        }
        let root = live(true)?;
        let (id, missing) = match crate::resolve(&root, rev) {
            Ok((commit, _)) => (Oid::try_from(commit.id)?, None),
            Err(error) => {
                let Ok(id) = Oid::try_from(rev.to_ascii_lowercase()) else { return Err(error) };
                (id, Some(error))
            }
        };
        let (store, history) = Store::read_with_history(&root)?;
        print(store, false, |s, suffix, out| {
            let known = render(s, history, &id, suffix, out)?;
            if let Some(error) = missing {
                if s.view().parents(&id).is_none() && !known { return Err(error); }
                eprintln!("itl: local revision unavailable, showing recorded history for {id}");
            }
            Ok(())
        })
    }
}

/// This checkout. A view of the present first adds the agent events that still wait.
pub(crate) fn live(present: bool) -> Result<std::path::PathBuf> {
    let root = itl_adapters::git::root(&std::env::current_dir()?)?;
    if present { crate::events::hooks::catch_up(&root); }
    Ok(root)
}

/// What opens the same journal again without its checkout.
pub fn offline(store: &Store) -> String {
    match store.path().to_str() {
        Some(path) if !path.contains(char::is_control) => format!(" --offline '{}'", path.replace('\'', "'\\''")),
        _ => " --offline SNAPSHOT_DIRECTORY".into(),
    }
}

/// The verified index pins the report. Writers leave its payloads in
/// place, so a long scan need not prevent recording the next invocation.
/// Buffer the report until all selected payload checks have succeeded.
pub fn print(store: Store, offline: bool,
             render: impl FnOnce(&Store, &str, &mut Vec<u8>) -> Result<()>) -> Result<()> {
    let store = store.detach()?;
    let suffix = if offline { self::offline(&store) } else { String::new() };
    let mut output = Vec::new();
    render(&store, &suffix, &mut output)?;
    drop(store);
    Ok(crate::inference::stdout().write_all(&output)?)
}

pub fn issues(out: &mut impl Write, view: &View, detailed: bool, suffix: &str) -> io::Result<()> {
    let mut extensions = 0;
    for (offset, id, issue) in view.issues() {
        if *issue == itl_standard::Decision::Opaque {
            if let Some(itl_standard::Fact::Extension { topic, .. }) = view.record(*id).map(|r| &r.fact) {
                match *topic {
                    itl_local::DETAIL | itl_local::APPLICATION => continue,
                    _ if detailed => writeln!(out, "extension at {offset}  {id}  see itl impact{suffix} for declared inputs")?,
                    _ => extensions += 1,
                }
            }
        } else {
            writeln!(out, "incomplete evidence at {offset}  {id}  {issue:?}")?;
        }
    }
    if extensions != 0 {
        writeln!(out, "extensions recorded  {extensions}  ·  itl replay lists IDs, itl impact follows declared inputs")?;
    }
    Ok(())
}

fn invocation(out: &mut impl Write, view: &View, row: &Invocation) -> io::Result<()> {
    let agent = view.session(row.session).unwrap();
    let status = row.outcome.map(|x| format!("{x:?}")).unwrap_or_else(|| "completion unknown".into());
    writeln!(out, "session {}  invocation {}  {:?}  agent {}  {}{}",
        row.session, row.id, agent.client, agent.id, status, if row.gap { "  capture gap" } else { "" })?;
    let base = row.base.as_ref().map(ToString::to_string).unwrap_or_else(|| "unknown".into());
    let file = row.instructions.map(itl_engine::digest_hex).unwrap_or_else(|| "unknown".into());
    writeln!(out, "  started {} ms since epoch  base {base}  instructions {file}", row.at_ms)?;
    Ok(())
}

pub fn replay(store: &Store, history: History,
              suffix: &str, out: &mut Vec<u8>) -> Result<()> {
    let details = crate::sessions::Details::read(store)?;
    let view = store.view();
    writeln!(out, "{} verified events", store.count())?;
    for row in view.invocations() { invocation(out, view, row)?; }
    for claim in view.claims() {
        writeln!(out, "{}  session {}  {:?} assertion {}{}", claim.commit, claim.session,
            claim.source, claim.id, claim.withdrawn_by.map(|id| format!("  withdrawn by {id}")).unwrap_or_default())?;
    }
    for (id, link) in details.links {
        let state = if link.withdrawn_by.is_some() { "withdrawn" } else { "active" };
        writeln!(out, "{}  invocation {}  {state} Operator assertion {id}", link.commit, link.invocation)?;
    }
    issues(out, view, true, suffix)?;
    crate::events::replay(store, history, suffix, out)
}

fn difference<T: Eq>(a: Option<T>, b: Option<T>) -> &'static str {
    match (a, b) {
        (Some(x), Some(y)) => if x == y { "same" } else { "changed" },
        _ => "unknown",
    }
}

pub fn compare(view: &View, history: History, ids: &[&str], out: &mut Vec<u8>) -> Result<()> {
    let find = |id: Id| view.invocation(id).ok_or("unknown invocation");
    let (a, b) = match ids {
        [] => {
            let mut rev = view.invocations().rev();
            let b = rev.next().ok_or("record two invocations with itl run first")?;
            (rev.next().ok_or("record a second invocation with itl run first")?, b)
        }
        [left, right] => (find(left.parse()?)?, find(right.parse()?)?),
        _ => return Err("expected itl compare [FROM_INVOCATION TO_INVOCATION]".into()),
    };
    let history = history.ok_or("missing journal")?;
    let kind = kinds(view, &history, history.head().next);
    invocation(out, view, a)?;
    invocation(out, view, b)?;
    writeln!(out, "instruction file {}  starting commit {}  client {}  outcome {}",
        difference(a.instructions, b.instructions), difference(a.base.as_ref(), b.base.as_ref()),
        difference(kind(a), kind(b)), difference(a.outcome, b.outcome))?;
    writeln!(out, "A fingerprint measures the selected bytes. Whether the agent read or followed them is unknown.")?;
    issues(out, view, true, "")?;
    Ok(())
}

/// Try for the lock as long as the store itself does. A program that another test is starting has a copy of every open
/// file until it runs, and with it a lock that its owner has already let go.
#[cfg(test)]
fn locked_within(file: &std::fs::File, time: std::time::Duration) -> bool {
    let start = std::time::Instant::now();
    while let Err(error) = file.try_lock() {
        assert!(matches!(error, std::fs::TryLockError::WouldBlock), "{error}");
        if start.elapsed() >= time { return false; }
        std::thread::sleep(std::time::Duration::from_millis(1));
    }
    true
}

// guards: esc-f082243f5514459bb2f5136c7f54defc
#[test]
fn a_lock_whose_copy_goes_away_is_taken_and_one_that_is_kept_is_not() {
    use std::{fs::{File, TryLockError::WouldBlock}, thread, time::Duration};

    let tmp = tempfile::tempdir().unwrap();
    let (reader, writer) = (File::open(tmp.path()).unwrap(), File::open(tmp.path()).unwrap());
    reader.try_lock_shared().unwrap();
    let copy = reader.try_clone().unwrap(); // the same open file, as a starting program has it
    drop(reader);
    assert!(matches!(writer.try_lock(), Err(WouldBlock))); // one try is too early
    assert!(!locked_within(&writer, Duration::from_millis(5)));
    thread::scope(|scope| {
        scope.spawn(|| { thread::sleep(Duration::from_millis(5)); drop(copy); });
        assert!(locked_within(&writer, Duration::from_secs(2)));
    });
}

// guards: esc-f082243f5514459bb2f5136c7f54defc
#[test]
fn a_report_detaches_an_already_unlocked_reader_before_rendering() {
    use itl_engine::{journal::{simulation::Memory, Journal}, Event};
    use itl_standard::{Agent, Archive, Client, Fact, Record, Source};
    use std::fs::File;

    let tmp = tempfile::tempdir().unwrap();
    let path = tmp.path().join("trace");
    let log = Journal::create(Memory::default(), Archive::identity("trace"), Archive).unwrap();
    let session = Record::new(Id(2), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let (log, _) = log.commit(0, &[Event { run: 0, input: session }]).unwrap();
    Store::save_simulation(&path, &log).unwrap();

    let writer = File::open(&path).unwrap();
    let reader = Store::offline(path).unwrap();
    assert!(locked_within(&writer, std::time::Duration::from_secs(2))); // while the reader is still there
    assert_eq!(reader.history().unwrap().head(), log.head());
    print(reader, true, |store, _, _| {
        assert!(store.history().is_err());
        assert!(store.view().session(Id(2)).is_some());
        Ok(())
    }).unwrap();
}
