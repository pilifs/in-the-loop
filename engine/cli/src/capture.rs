//! The child runs exactly once, even if either recording step fails.
use crate::{observed, Result};
use itl_local::{fresh, Store};
use itl_adapters::{git, harness};
use itl_engine::sha256;
use itl_standard::{Agent, Client, Fact, Id, Outcome, Record, Source};
use std::{
    env, ffi::OsString, fs::File, io::{Read, Write},
    os::unix::{fs::OpenOptionsExt, process::ExitStatusExt},
    path::{Path, PathBuf}, time::{SystemTime, UNIX_EPOCH},
};

#[derive(Default)]
struct Options {
    agent: Option<Id>,
    session: Option<Id>,
    instructions: Option<PathBuf>,
}

fn fingerprint(path: &Path) -> Result<[u8; 32]> {
    const LIMIT: u64 = 1024 * 1024;
    let file = File::options().read(true).custom_flags(libc::O_NONBLOCK | libc::O_NOFOLLOW).open(path)?;
    if !file.metadata()?.is_file() { return Err("expected a regular instruction file".into()); }
    let mut bytes = Vec::new();
    file.take(LIMIT + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT { return Err("instruction file exceeds 1 MiB".into()); }
    Ok(sha256(&bytes))
}

struct Capture {
    root: PathBuf,
    invocation: Id,
}

impl Capture {
    fn start(client: Client, options: Options) -> Result<Self> {
        let root = git::root(&env::current_dir()?)?;
        let at_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
        let head = git::resolve(&root, "HEAD").ok();
        let mut gap = false;
        let instructions = match options.instructions {
            None => None,
            Some(path) => match fingerprint(&path) {
                Ok(value) => Some(value),
                Err(_) => {
                    let _ = writeln!(std::io::stderr(), "itl: capture gap, instruction fingerprint unavailable");
                    gap = true;
                    None
                }
            },
        };
        let store = Store::writer(&root)?;
        let mut rows = vec![];
        let (session, agent) = if let Some(session) = options.session {
            let agent = store.view().session(session).ok_or("unknown session")?;
            if agent.client != client { return Err("session belongs to another client".into()); }
            (session, agent)
        } else {
            let session = fresh()?;
            let agent = Agent { id: options.agent.map(Ok).unwrap_or_else(fresh)?, client };
            rows.push(Record::new(session, Source::Harness, Fact::Session { agent }));
            (session, agent)
        };
        let base = head.map(|c| observed(&store, &mut rows, c, Source::Git)).transpose()?;
        let invocation = fresh()?;
        rows.push(Record::new(invocation, Source::Harness,
            Fact::Started { session, at_ms, base, instructions }));
        if gap {
            rows.push(Record::new(fresh()?, Source::Harness, Fact::Gap { invocation }));
        }
        store.append(rows)?;
        let _ = writeln!(std::io::stderr(), "itl: session {session}  invocation {invocation}  agent {}", agent.id);
        Ok(Self { root, invocation })
    }

    fn finish(self, outcome: Outcome) -> Result<()> {
        Store::writer(&self.root)?.append(vec![Record::new(fresh()?, Source::Harness,
            Fact::Finished { invocation: self.invocation, outcome })])
    }
}

pub fn run(args: &[OsString]) -> Result<i32> {
    let mut options = Options::default();
    let mut iter = args.iter();
    let usage = "expected itl run [--instructions FILE] [--agent ID | --session ID] -- PROGRAM [ARGS...]";
    loop {
        let key = iter.next().ok_or(usage)?;
        if key == "--" { break; }
        let value = iter.next().ok_or(usage)?;
        match key.to_str() {
            Some("--instructions") if options.instructions.is_none() => options.instructions = Some(value.into()),
            Some("--session") if options.session.is_none() && options.agent.is_none() =>
                options.session = Some(value.to_str().ok_or(usage)?.parse()?),
            Some("--agent") if options.session.is_none() && options.agent.is_none() =>
                options.agent = Some(value.to_str().ok_or(usage)?.parse()?),
            _ => return Err(usage.into()),
        }
    }
    let program = iter.next().ok_or(usage)?;
    let client = match harness::kind(program) {
        "claude" => Client::Claude,
        "codex" => Client::Codex,
        _ => Client::Other,
    };
    let recording = Capture::start(client, options);
    if let Err(e) = &recording {
        let _ = writeln!(std::io::stderr(), "itl: capture gap ({e}), continuing without recording");
    }
    let result = harness::run(program, iter.as_slice());
    let outcome = match &result {
        Ok(status) => match status.signal() {
            Some(signal) => Outcome::Signal(signal),
            None => Outcome::Exit(status.code().unwrap_or(1)),
        },
        Err(_) => Outcome::LaunchFailed,
    };
    if let Ok(capture) = recording {
        if let Err(e) = capture.finish(outcome) {
            let _ = writeln!(std::io::stderr(), "itl: capture gap ({e}), completion unconfirmed");
        }
    }
    match outcome {
        Outcome::Exit(code) => Ok(code),
        Outcome::Signal(signal) => {
            // SAFETY: Reproduce the child's termination after saving its outcome.
            // Only this single-threaded CLI process is signalled.
            unsafe {
                // A crashing child must not produce a second core dump
                // containing the wrapper's arguments and private history.
                if libc::prctl(libc::PR_SET_DUMPABLE, 0, 0, 0, 0) != 0 {
                    return Ok(128 + signal);
                }
                libc::signal(signal, libc::SIG_DFL);
                libc::raise(signal);
            }
            Ok(128 + signal)
        }
        Outcome::LaunchFailed => {
            let e = result.unwrap_err();
            let _ = writeln!(std::io::stderr(), "itl: could not launch command ({e})");
            Ok(if e.kind() == std::io::ErrorKind::NotFound { 127 } else { 126 })
        }
    }
}
