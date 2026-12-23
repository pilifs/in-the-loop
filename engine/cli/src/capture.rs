//! Ordinary capture allows launch on recorder failure. A one-use ID or
//! an explicit continuation requires a committed start before launch.
use crate::events::{hooks::{self, Caller}, stream::{Format, Observation, MAX_BYTES}};
use crate::{impact::request::Experiment, observed, sessions::{Detail, InputNames}, Result};
use itl_local::{fresh, Known, Lookup, Store};
use itl_adapters::{git, harness};
use itl_engine::sha256;
use itl_standard::{workflow, Agent, Client, Fact, Id, Outcome, Record, Source};
use std::{
    env, ffi::OsString, fs::File, io::{Read, Write},
    os::unix::{fs::OpenOptionsExt, process::{CommandExt, ExitStatusExt}},
    process::Command,
    path::{Path, PathBuf}, time::{SystemTime, UNIX_EPOCH},
};

#[derive(Default)]
struct Options {
    file_names: bool,
    label: Option<String>,
    once: Option<Id>,
    request: Option<Experiment>,
    agent: Option<Id>,
    session: Option<Id>,
    instructions: Option<PathBuf>,
    context_from: Option<Id>,
    dependencies: Vec<(Id, Option<PathBuf>)>,
    output: Option<PathBuf>,
}

pub(crate) const LIMIT: u64 = 1024 * 1024;

pub(crate) fn fingerprint(path: &Path) -> Result<[u8; 32]> {
    Ok(sha256(&read_file(path)?))
}

pub(crate) fn read_file(path: &Path) -> Result<Vec<u8>> {
    read_bounded(path, LIMIT)
}

pub(crate) fn read_bounded(path: &Path, limit: u64) -> Result<Vec<u8>> {
    let file = File::options().read(true).custom_flags(libc::O_NONBLOCK | libc::O_NOFOLLOW).open(path)?;
    if !file.metadata()?.is_file() { return Err("expected a regular file".into()); }
    let mut bytes = Vec::new();
    file.take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit { return Err(format!("file exceeds {} MiB", limit / LIMIT).into()); }
    Ok(bytes)
}

// Keep just the component the caller supplied. Never resolve parent directories
// or turn a non-UTF-8 name into a different, apparently exact file name.
fn basename(path: &Path) -> Option<String> {
    path.file_name()?.to_str().map(str::to_owned)
}

struct Capture {
    file_names: bool,
    root: PathBuf,
    stream: PathBuf,
    invocation: Id,
    session: Id,
    started: itl_engine::journal::Head,
    output: Option<PathBuf>,
}

type Past = Option<itl_engine::journal::History<itl_standard::Archive>>;

impl Capture {
    fn start(client: Client, options: Options, caller: Option<Caller>) -> Result<Self> {
        let root = git::root(&env::current_dir()?)?;
        let head = git::resolve(&root, "HEAD").ok();
        // What decides whether something may run, or which result it may use, gets a full check of the history.
        let decides = options.once.is_some() || options.request.is_some() || options.context_from.is_some()
            || !options.dependencies.is_empty();
        if decides {
            let (store, archive) = Store::patient_writer(&root)?;
            Self::record(root, store, archive, head, client, options, caller)
        } else {
            let store = Lookup::patient_writer(&root)?;
            Self::record(root, store, None, head, client, options, caller)
        }
    }

    fn record(root: PathBuf, store: impl Known, archive: Past, head: Option<itl_adapters::Commit>, client: Client,
              options: Options, caller: Option<Caller>) -> Result<Self> {
        let at_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis().try_into()?;
        let declared = !options.dependencies.is_empty() || options.context_from.is_some() || options.request.is_some();
        // The same exclusive writer checks the ID and appends the start.
        // Never replay a prior exit as the result of a newly supplied command.
        let invocation = options.once.map(Ok).unwrap_or_else(fresh)?;
        if store.knows(invocation)? {
            let previous = store.invocation(invocation)?
                .ok_or("ID already used by a different kind of observation")?;
            let outcome = previous.outcome.map_or_else(|| "launch and completion unknown".to_string(), |x| format!("{x:?}"));
            let gap = if previous.gap { " with a capture gap" } else { "" };
            return Err(format!("invocation {invocation} already recorded ({outcome}{gap}), see itl show {invocation}").into());
        }
        let mut gap = false;
        let instructions = match options.instructions.as_deref() {
            None => None,
            Some(path) => match fingerprint(path) {
                Ok(value) => Some(value),
                Err(_) => {
                    let _ = writeln!(std::io::stderr(), "itl: capture gap, instruction fingerprint unavailable");
                    gap = true;
                    None
                }
            },
        };
        let mut rows = vec![];
        let (session, agent) = if let Some(session) = options.session {
            let agent = store.session(session)?.ok_or("unknown session")?;
            if agent.client != client && !(client == Client::Other && hooks::conversation(session, agent).is_some()) {
                return Err("session belongs to another client".into());
            }
            (session, agent)
        } else if let Some(caller) = caller {
            rows.extend(caller.introduced(&store)?);
            (caller.session, caller.agent)
        } else {
            let session = fresh()?;
            let agent = Agent { id: options.agent.map(Ok).unwrap_or_else(fresh)?, client };
            rows.push(Record::new(session, Source::Harness, Fact::Session { agent }));
            (session, agent)
        };
        let base = head.map(|c| observed(&store, &mut rows, c, Source::Git)).transpose()?;
        let start = Record::new(invocation, Source::Harness, Fact::Started { session, at_ms, base, instructions });
        rows.push(start);
        if let Some(label) = options.label {
            let data = serde_json::to_vec(&Detail::Label(label))?;
            rows.push(store.stage_attachment(itl_local::DETAIL, &data)?(fresh()?, invocation));
        }
        let mut input_names = vec![];
        let guarded = options.request.is_some();
        if declared {
            let prior = archive.as_ref().map(workflow::Workflow::read).transpose()?;
            if let Some(request) = options.request {
                let digest = request.guard(
                    archive.as_ref().ok_or("no local history for this request")?,
                    prior.as_ref().ok_or("no parent workflow")?, invocation,
                    instructions, &options.dependencies, options.output.as_deref(),
                )?;
                rows.push(workflow::request(fresh()?, invocation, digest));
            }
            if let Some(id) = options.context_from {
                if !prior.as_ref().is_some_and(|w| w.steps.iter().any(|s| s.invocation == id && s.can_continue())) {
                    return Err(format!("expected an earlier exit or signal for --context-from {id}").into());
                }
                rows.extend(workflow::continuation([fresh()?, fresh()?], invocation, id));
            }
            for (parent, path) in options.dependencies {
                let producer = prior.as_ref().and_then(|w| w.steps.iter().find(|s| s.invocation == parent));
                let bytes = match path {
                    Some(path) => match fingerprint(&path) {
                        Ok(pin) if producer.is_some_and(|s| s.output == Some(pin)) => {
                            if options.file_names { input_names.push(basename(&path)); }
                            Some(pin)
                        }
                        _ => {
                            let _ = writeln!(std::io::stderr(), "itl: capture gap, input does not match an observed output of {parent}");
                            gap = true;
                            continue;
                        }
                    },
                    None => None,
                };
                if producer.is_none_or(|s| s.outcome.is_none() && s.pick.is_none()) {
                    let _ = writeln!(std::io::stderr(), "itl: capture gap, no prior completion for {parent}");
                    gap = true;
                    continue;
                }
                rows.push(workflow::consumes(fresh()?, invocation, parent, bytes));
            }
        }
        if options.file_names {
            let selected = options.instructions.as_deref().filter(|_| instructions.is_some()).and_then(basename);
            if selected.is_some() || input_names.iter().any(Option::is_some) {
                let names = InputNames { instructions: selected, files: input_names };
                let data = serde_json::to_vec(&Detail::InputNames(names))?;
                rows.push(store.stage_attachment(itl_local::DETAIL, &data)?(fresh()?, invocation));
            }
        }
        if gap && guarded { return Err("required experiment observation unavailable".into()); }
        if gap {
            rows.push(Record::new(fresh()?, Source::Harness, Fact::Gap { invocation }));
        }
        let stream = store.path().to_path_buf();
        let started = store.append_with_head(rows)?;
        let _ = writeln!(std::io::stderr(), "itl: session {session}  invocation {invocation}  agent {}", agent.id);
        Ok(Self { root, stream, invocation, session, started, output: options.output, file_names: options.file_names })
    }

    fn finish(self, outcome: Outcome, tools: Option<Observation>) -> Result<()> {
        let invocation = self.invocation;
        let mut rows = vec![Record::new(fresh()?, Source::Harness, Fact::Finished { invocation, outcome })];
        let mut output_name = None;
        if let (Some(path), Outcome::Exit(0)) = (self.output, outcome) {
            match fingerprint(&path) {
                Ok(bytes) => {
                    rows.push(workflow::output(fresh()?, invocation, bytes));
                    if self.file_names { output_name = basename(&path); }
                }
                Err(_) => {
                    let _ = writeln!(std::io::stderr(), "itl: capture gap, output fingerprint unavailable");
                    rows.push(Record::new(fresh()?, Source::Harness, Fact::Gap { invocation }));
                }
            }
        }
        // A restored stream can repeat the start row with different input
        // declarations. Accept intervening appends only on our own prefix.
        let store = Lookup::patient_writer(&self.root)?;
        if store.path() != self.stream || store.revision(&self.started.sha256)?.as_ref() != Some(&self.started) {
            return Err("the original start is unavailable in this history".into());
        }
        if let Some(name) = output_name {
            let data = serde_json::to_vec(&Detail::OutputName(name))?;
            rows.push(store.stage_attachment(itl_local::DETAIL, &data)?(fresh()?, invocation));
        }
        let warning = tools.and_then(|turn| turn.stage(&store, &mut rows));
        // Even a blocked diagnostic must leave the completion readable.
        let result = store.append_with_head(rows).map(drop);
        if let Some(error) = warning {
            let _ = writeln!(std::io::stderr(), "itl: tool capture unavailable ({error})");
        }
        result
    }
}

fn launch_failure(error: std::io::Error) -> i32 {
    let _ = writeln!(std::io::stderr(), "itl: could not launch command ({error})");
    if error.kind() == std::io::ErrorKind::NotFound { 127 } else { 126 }
}

// The host owns dispatch. There is no recorded invocation to complete or
// stdout to relay. Replace the wrapper before any child could have started.
fn unobserved(program: &OsString, args: &[OsString], reason: &dyn std::fmt::Display) -> i32 {
    let _ = writeln!(std::io::stderr(), "itl: capture gap ({reason}), continuing without recording");
    let mut command = Command::new(program);
    for (name, _) in env::vars_os() {
        if name.as_encoded_bytes().starts_with(b"ITL_EVENT_") {
            command.env_remove(name);
        }
    }
    launch_failure(command.args(args).exec())
}

pub fn run(args: &[OsString]) -> Result<i32> {
    let mut options = Options::default();
    let mut events = None;
    let mut optional = false;
    let mut tools = None;
    let mut iter = args.iter();
    let usage = "expected itl run [OPTIONS] -- PROGRAM [ARGS...], see itl run --help";
    loop {
        let key = iter.next().ok_or(usage)?;
        if key == "--" { break; }
        if key == "--file-names" {
            if options.file_names { return Err(usage.into()); }
            options.file_names = true;
            continue;
        }
        if key == "--events" || key == "--events-if-available" {
            if events.is_some() { return Err(usage.into()); }
            optional = key == "--events-if-available";
            events = Some(env::current_exe());
            continue;
        }
        let value = iter.next().ok_or(usage)?;
        match key.to_str() {
            Some("--tools") if tools.is_none() => tools = Some(Format::named(value.to_str().ok_or(usage)?)?),
            Some("--request") if options.request.is_none() => {
                let pin = iter.next().and_then(|v| v.to_str()).ok_or("expected --request FILE SHA256")?;
                options.request = Some(Experiment::read(value.as_ref(), pin)?);
            }
            Some("--label") if options.label.is_none() => {
                let label = value.to_str().ok_or(usage)?;
                if label.trim().is_empty() || label.len() > 200 || label.contains(char::is_control) {
                    return Err("choose a one-line label of 1 to 200 bytes".into());
                }
                options.label = Some(label.to_owned());
            }
            Some("--once") if options.once.is_none() =>
                options.once = Some(value.to_str().ok_or(usage)?.parse()?),
            Some("--instructions") if options.instructions.is_none() => options.instructions = Some(value.into()),
            Some("--output") if options.output.is_none() => options.output = Some(value.into()),
            Some("--context-from") if options.context_from.is_none() =>
                options.context_from = Some(value.to_str().ok_or(usage)?.parse()?),
            Some(flag @ ("--uses" | "--input")) => {
                let path = if flag == "--input" { Some(iter.next().ok_or(usage)?.into()) } else { None };
                options.dependencies.push((value.to_str().ok_or(usage)?.parse()?, path));
            }
            Some("--session") if options.session.is_none() && options.agent.is_none() =>
                options.session = Some(value.to_str().ok_or(usage)?.parse()?),
            Some("--agent") if options.session.is_none() && options.agent.is_none() =>
                options.agent = Some(value.to_str().ok_or(usage)?.parse()?),
            _ => return Err(usage.into()),
        }
    }
    if options.request.is_some() && (options.once.is_none() || options.context_from.is_some() || options.session.is_some()) {
        return Err("--request requires --once and a new session without --context-from".into());
    }
    if optional && (options.once.is_some() || options.context_from.is_some()) {
        return Err("--events-if-available cannot guard a launch with --once, --request or --context-from".into());
    }
    let program = iter.next().ok_or(usage)?;
    let events = match events.transpose() {
        Ok(cli) => cli,
        Err(e) if optional => return Ok(unobserved(program, iter.as_slice(), &e)),
        Err(e) => return Err(e.into()),
    };
    let client = match harness::kind(program) {
        "claude" => Client::Claude,
        "codex" => Client::Codex,
        _ => Client::Other,
    };
    let once = options.once;
    let context_from = options.context_from;
    // A command belongs to the conversation of the agent that runs it. Another agent has one of its own.
    let apart = options.session.or(options.agent).is_some() || options.request.is_some()
        || tools.is_some() || hooks::is_agent(program);
    let caller = env::current_dir().ok().filter(|_| !apart).and_then(|dir| hooks::caller(&dir).ok());
    let recording = Capture::start(client, options, caller);
    if let Err(e) = &recording {
        if optional {
            return Ok(unobserved(program, iter.as_slice(), e));
        }
        if let Some(id) = once {
            return Err(format!("skipped launch for --once {id} ({e})").into());
        }
        if let Some(id) = context_from {
            return Err(format!("skipped launch for --context-from {id} ({e})").into());
        }
        if events.is_some() {
            return Err(format!("skipped launch for --events ({e})").into());
        }
        if tools.is_some() {
            return Err(format!("skipped launch for --tools ({e})").into());
        }
        let _ = writeln!(std::io::stderr(), "itl: capture gap ({e}), continuing without recording");
    }
    let (id, session);
    let mut overrides: Vec<(&str, &std::ffi::OsStr)> = Vec::new();
    // The stream already has what the client's hooks would report, see itl agents.
    if tools.is_some() { overrides.push(("ITL_HOOKS", "off".as_ref())); }
    if let Some(cli) = &events {
        let capture = recording.as_ref().unwrap();
        id = capture.invocation.to_string();
        session = capture.session.to_string();
        overrides.extend([("ITL_EVENT_CLI", cli.as_os_str()), ("ITL_EVENT_INVOCATION", id.as_ref()),
                          ("ITL_EVENT_SESSION", session.as_ref()), ("ITL_EVENT_START", capture.started.sha256.as_ref())]);
    }
    let mut observation = None;
    let result = if let Some(format) = tools {
        let step = recording.as_ref().unwrap().invocation;
        harness::run_with_stdout(program, iter.as_slice(), &overrides, MAX_BYTES).map(|(status, bytes)| {
            observation = Some(format.observe(step, bytes));
            status
        })
    } else {
        harness::run_with_env(program, iter.as_slice(), &overrides)
    };
    let outcome = match &result {
        Ok(status) => match status.signal() {
            Some(signal) => Outcome::Signal(signal),
            None => Outcome::Exit(status.code().unwrap_or(1)),
        },
        Err(_) => Outcome::LaunchFailed,
    };
    if let Ok(capture) = recording {
        if let Err(e) = capture.finish(outcome, observation) {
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
        Outcome::LaunchFailed => Ok(launch_failure(result.unwrap_err())),
    }
}
