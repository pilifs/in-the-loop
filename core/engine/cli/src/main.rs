//! The product composition root. None of these commands are factory commands.
mod agents;
mod capture;
mod events;
mod catalog;
mod impact;
mod inference;
mod init;
mod lines;
mod named;
mod pick;
mod provenance;
mod report;
mod sessions;
mod shared;
mod work;

use itl_adapters::{git, Commit};
use itl_standard::{Fact, Id, Oid, Record, Source};
use std::{env, ffi::OsString, io::Write, path::{Path, PathBuf}};
use itl_local::{fresh, upkeep::{self, Checked, State}, Known, Store};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

const HELP: &str = "itl  ·  local agent history

  itl COMMAND --help               Show only the lines about one command
  itl version                       Show which source this program was built from
  itl demo DIRECTORY                Try an offline review in a new folder, no project needed
  itl init                         Set up this Git project and list what is left to do
  itl init --history               Add shared questions about your recorded runs and picks
  itl agents [on | off]            Record the agents that work in this repository, and see what arrives
  itl agents git [on | off]        Check or change optional recording of Git commits and rewrites
  itl agents session               Print the session of the agent that runs this command
  itl hook claude | codex | agy    Take one event from an agent on standard input, see itl agents
  itl ask global/outcomes --local  Count unexpected results in this worktree's journal
  itl questions list [--json]      Discover shared and project questions
  itl questions inspect            Locate definitions, bindings and private directories
  itl questions private            Find drafts and saved answers in this worktree
  itl questions verify NAME --export FILE
                                   Copy a replayed answer for review. Keep its inventory separate
  itl questions verify --file ANSWER --pin SHA256 --inventory FILE [--show | --case ID]
                                   Replay a received answer and inspect one case or the whole question
  itl ask SCOPE/NAME --answer NAME Ask another question on a saved answer's input
  itl questions resume NAME --draft TRIAL
                                   Replay a study and edit its question again
  itl questions fields --project NAME [--input NAME]
                                   Explore recorded fields and draft a first question
  itl questions diff SCOPE/NAME TRIAL [--check CASE]
                                   Propose a question and optional fixture checks
  itl questions check SCOPE/NAME   Test reviewed examples against their pinned fixture
  itl questions where ID --local   Find the decisions that reference an invocation
  itl questions where ID --project NAME [--input NAME]
                                   Find the studies that reference a project record
  itl ask SCOPE/NAME [--json]      Answer from pinned evidence, see itl ask --help
  itl questions challenge --help   Try a new rule on one saved or received answer
  itl questions impact NAME        Test one further loss at a time on a saved support view
  itl questions recovery NAME      Find the fewest withheld records needed per conclusion
  itl questions --help             Copy, compare and verify private questions
  itl plugins list                 Show the plugins this repository exposes, without loading any
  itl plugins --help               Check them, or explain a selection and its settings
  itl events [--json] [--from ID | --session NUMBER_OR_ID | --commit REV]
                                   Follow application inputs and results
      [--source NAME] [--source-prefix TEXT] [--kind NAME]  Show matching steps along the trace
      [--at HEAD] [--offline DIR]   Keep event, session and commit links at this revision
  itl events origin                 Identify a native caller or managed attempt as private JSON
  itl events inspect ID [--json] [--at HEAD] [--offline DIRECTORY]
                                   Open one event's recorded data and direct inputs
  itl events inputs ID [--at HEAD] [--offline DIRECTORY]
                                   List typed input references as JSON at one journal revision
  itl events reactions [--from ID | --session NUMBER_OR_ID | --commit REV] [--json] [--at HEAD] [--offline DIR]
                                   Find handler requests and their recorded outcomes
  itl events lookup [--at HEAD] [--offline DIRECTORY]
                                   Read a JSON array of IDs from stdin and return recorded events
  itl events changes [--stream] [--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]
                                   Read a JSON page or stream one page per line to a fixed head
      [--source NAME] [--source-prefix TEXT] [--kind NAME]  Repeat to include more sources or kinds
  itl events import-codex INVOCATION
                                   Read one declared Codex exec JSON stream from standard input
  itl events import-claude INVOCATION
                                   Read one declared Claude Code stream-json recording from standard input
  itl events import-agy INVOCATION
                                   Read one declared agy print-mode JSON stream from standard input
  itl events import-opencode INVOCATION [--checkpoints]
                                   Read one saved OpenCode run --format json stream
  itl events import-pi INVOCATION [--checkpoints]
                                   Read one saved Pi --mode json stream
      --checkpoints                Read agent_client transcript --stream output instead
  itl events worker-checkpoint    Receive one verified offline host checkpoint under its live --events launch
  itl events append [--launch INVOCATION HEAD]
                                   Record a JSON array from stdin, optionally checking its launch
                                   Use [] to reconcile an interrupted write without adding work
      [--stream]                   Take one array per line and answer each with one line
                                   A line over 8 MiB ends the stream with exit 3 after earlier replies
  itl python --events DIRECTORY    Export the application events client
  itl python --work DIRECTORY      Export the client for shared work
  itl work --help                  Hand out work and keep decisions shared by all checkouts of a repository
  itl sessions [--json] [--at HEAD] [--offline DIR]  List sessions by most recent start
  itl show [NUMBER | SESSION | INVOCATION] [--tools [--json]] [--at HEAD] [--offline DIR]
                                   Reopen a session (default latest) or one invocation
                                   A session also shows what its agent did in the shared journal
                                   --tools --json returns recorded calls and outcomes
  itl show SESSION|INVOCATION --tool-summary [--at HEAD] [--offline DIR]
                                   Find failed calls, missing evidence and recorded token use
  itl log                           Show the sessions that recent commits name or that are linked to them
  itl id                            Print a fresh handle for a planned invocation or pick
  itl run -- PROGRAM [ARGS...]      Record one foreground invocation, in the session of a recorded agent that runs it
      [--tools codex|claude|agy|opencode|pi]  Mirror one JSON stream and record tool metadata
      [--events]                    Supply the child with this binary, invocation ID and start revision
      [--events-if-available]       Allow launch without events or tool capture if recording cannot start
      [--label TEXT]                Save a short private description of this step
      [--once ID]                   Before --, launch only on a new recorded start
      [--request FILE SHA256]       Check a planned experiment and its inputs before launch
      [--file-names]                Save base names beside successful file fingerprints
      [--instructions FILE]         Before --, fingerprint one file for comparison
      [--agent ID | --session ID]   Before --, reuse a participant or session
      [--context-from ID]           Declare a previous turn, require recording before launch
      [--uses ID]                   Depend on an invocation or selection value
      [--input ID FILE]             Depend only on the producer's observed bytes
      [--output FILE]               Fingerprint one output after success
  itl pick ID...                    Record the earliest committed success, return pick ID
      [--order earliest|listed]     Or prefer the first success in the supplied list
      [--id ID] [--json]            Retry by stable ID or inspect the visible candidates
  itl impact --protect ID           Trace recorded support for one result
  itl impact --instructions FILE    What if we changed these instruction bytes?
  itl impact --instructions-of ID   Ask about the bytes recorded for one invocation
  itl impact --order listed         Review choosing by list priority across recorded picks
  itl impact --wait PICK ID         What if this choice waited for that candidate?
  itl impact --wait-all             Wait for every listed candidate in every choice
  itl impact ID... [--replace ID]   Review an edit or substitute observed output
      [--match PRODUCER OTHER]      Check an affected file against another run
      [--fresh TURN ATTEMPT]        Check a fresh start and its output with --since
      [--handoff TURN PRODUCER]     Require an earlier file in that fresh start
      [--protect ID]                Explain one outcome and look for matching files
      [--file-budget N]             What could N more matching files protect?
      [--since PARENT]              Apply a later replacement to the original outcomes
      [--prepare FILE]              Save a fresh request for the edit and --protect IDs
  itl impact --request FILE SHA256  Check the selected starts against their original request
  itl impact --request-stdin SHA256  Read the same request from standard input
      [--status]                    Show recorded attempts and outstanding prerequisites
      [--successor FILE]            Prepare replacements after a confirmed failed prerequisite
      [--budget N]                  Price the next experiments with N remaining units
      [--html FILE]                 Save a private interactive budget review
      [--labels FILE]               Add display names from a JSON object keyed by ID
      [--choice FILE]               Check a returned choice against this budget and head
      [--at HEAD]                   Stop at a verified revision of this journal
      [--offline DIRECTORY]         Read a private copy without Git
      [--json]                      Return affected and incomplete outcomes
  itl impact --export               Export the local dependency graph as JSON
  itl impact --head                 Save this journal revision before an experiment
  itl python DIRECTORY              Write the matching itl.py client beside a script
  itl python --inference DIRECTORY  Add itl_inference.py for offline investigations
  itl python --support DIRECTORY   Add itl_support.py for use with itl_inference.py
  itl python --questions DIRECTORY Add itl_questions.py for use with itl_inference.py
  itl python --plugins DIRECTORY   Add itl_plugins.py to resolve this repository's plugins
  itl python --turns DIRECTORY     Add itl_turns.py to explain the turns of recorded agents
  itl python --sessions DIRECTORY  Export offline session readers, comparisons and SQLite index
  itl python --share DIRECTORY      Add itl_share.py for limited disclosure
  itl inference [FROM TO]           What changed in the last two attempts?
  itl inference --source ID         Which later attempts list this input directly?
  itl inference --bypass SOURCE HANDOFF TARGET
                                    How can this source arrive through or around the handoff?
      [--offline DIR] [--at HEAD]   Inspect at a verified journal revision
      [--json]                      Export all visible observations for review
      [--json --questions]          Include the journal origin and alternate pick decisions
  itl compare [FROM TO]             Compare two invocation IDs or the latest two
  itl link --invocation ID [--invocation ID ...] [REV]
                                   Confirm selected steps together (default HEAD)
  itl link SESSION [REV]            Assert a contribution to a commit (default HEAD)
  itl withdraw ASSERTION            Take back a link, keeping its history
  itl why [REV] [--tools] [--json]  Show the sessions that a commit names, what is linked to it, and how it came to land
                                    if this repository has a shared journal, see itl work
  itl why [REV] --origins [--json]  Inspect recorded turns, attempts and integration for this commit
  itl why [REV] --collaboration    Show Git facts, makers, contribution links, rewrites and pair review coverage
                                    In a registered jj workspace without .git, use jj:@- or a full ID
  itl why [REV] --json=v2 [--tools]  Pin writer, shared and private provenance in one report
  itl why --job ID [--json=v2]     Show verified worker submissions of a returned job
  itl why FULL_ID --as-of REPORT    Replay a saved v2 answer in this repository
  itl why REV --review-since REPORT [--pin DIGEST] [--json]
                                    Compare recorded review ranges with a saved v2 report
  itl why [REV] --changed           Look for outputs matching files changed since each parent
  itl why [REV] --file PATH         Find possible contributions by committed file bytes
  itl why COMMIT [--tools] [--json] [--at HEAD] [--offline DIR]  Inspect a full commit ID in recorded history
  itl replay [DIRECTORY]            Verify and rebuild history without running commands
  itl snapshot DIRECTORY [--at HEAD]  Copy the full current history for private replay
  itl path                          Locate this worktree's private history
  itl history [--json]              Show the format of this worktree's history and what it takes on the disk
  itl history upgrade               Check it and keep all payloads in one file, so that a write needs fewer syncs
                                    An older itl refuses the history after this
  itl history downgrade             Check it and give each payload its own file again, for an older itl
  itl history pack [--free]         Compress all but the newest part, and with --free remove the files that it replaces
  itl history check [DIRECTORY]     Read all of it, or of a copy, and look for damage and missing parts
                                    It cannot tell what was never recorded, who recorded it, or whether somebody rewrote it
      [--all]                       Do any of these with the histories of all your worktrees, also of those that are gone
";
const JJ: &str = if cfg!(feature = "jj") {
    "  Use jj:@- or jj:ID for a saved revision in a colocated checkout.\n"
} else { "" };
const SWARM: &str = if cfg!(feature = "swarm") {
    "  itl swarm [AGENTS [PARTITIONS]]   Simulate workers and verify restart locally\n"
} else { "" };

const INBOX_LAB: &str = if cfg!(all(feature = "inbox-lab", target_os = "linux")) {
    "  itl inbox-lab --help             Test shadow recording in a disposable worktree\n"
} else { "" };

/// The whole help text, or the entries about one command. An entry starts with two
/// spaces, and the lines that belong to it have more. Empty if there is no such command.
fn help(command: &[&str]) -> String {
    let text = [HELP, JJ, SWARM, INBOX_LAB].concat();
    if command.is_empty() { return text; }
    let mut wanted = false;
    let mut entries: String = text.split_inclusive('\n').filter(|line| {
        if !line.starts_with("   ") {
            wanted = line.split_whitespace().skip(1).take(command.len()).eq(command.iter().copied());
        }
        wanted
    }).collect();
    if entries.contains("REV") { entries += JJ; }
    entries
}

fn observed(store: &impl Known, rows: &mut Vec<Record>, value: Commit, source: Source) -> Result<Oid> {
    let commit = Oid::try_from(value.id)?;
    let parents = value.parents.into_iter().map(Oid::try_from).collect::<std::result::Result<Vec<_>, _>>()?;
    match store.parents(&commit)? {
        Some(previous) if previous != parents => return Err("conflicting commit ancestry".into()),
        None => rows.push(Record::new(fresh()?, source, Fact::Observed { commit: commit.clone(), parents })),
        _ => {}
    }
    Ok(commit)
}

fn resolve(root: &Path, rev: &str) -> Result<(Commit, Source)> {
    #[cfg(feature = "jj")]
    if let Some(jj) = rev.strip_prefix("jj:") {
        return Ok((itl_adapters::jj::resolve(root, jj)?, Source::Jj));
    }
    Ok((git::resolve(root, rev)?, Source::Git))
}

fn link(root: &Path, session: Id, rev: &str) -> Result<()> {
    let (value, source) = resolve(root, rev)?;
    let store = Store::writer(root)?;
    store.view().session(session).ok_or("unknown session")?;
    let mut rows = vec![];
    let commit = observed(&store, &mut rows, value, source)?;
    if let Some(existing) = store.view().contributors(&commit)
        .find(|c| c.source == Source::Operator && c.session == session)
    {
        println!("existing assertion {}", existing.id);
        return Ok(());
    }
    let id = fresh()?;
    rows.push(Record::new(id, Source::Operator, Fact::Linked { session, commit: commit.clone() }));
    store.append(rows)?;
    println!("assertion {id}  session {session}  commit {commit}");
    Ok(())
}

fn withdraw(root: &Path, assertion: Id) -> Result<()> {
    let store = Store::writer(root)?;
    if let Some(Fact::Extension { topic: itl_local::DETAIL, cause, .. }) =
        store.view().record(assertion).map(|r| &r.fact)
    {
        let details = sessions::Details::invocation(&store, *cause)?;
        let link = details.links.get(&assertion).ok_or("unknown assertion, see itl why")?;
        if link.withdrawn_by.is_none() {
            let bytes = serde_json::to_vec(&sessions::Detail::Withdraw(assertion))?;
            let row = store.attachment(itl_local::DETAIL, fresh()?, link.invocation, &bytes)?;
            store.append(vec![row])?;
        }
        println!("withdrawn assertion {assertion}");
        return Ok(());
    }
    let claim = store.view().claims().find(|c| c.id == assertion && c.source == Source::Operator)
        .ok_or("unknown assertion, see itl why")?;
    if claim.withdrawn_by.is_none() {
        store.append(vec![Record::new(fresh()?, Source::Operator, Fact::Withdrawn { assertion })])?;
    }
    println!("withdrawn assertion {assertion}");
    Ok(())
}

/// Publish all modules together. An interrupted writer must never occupy the import name.
fn export_sessions(directory: &Path) -> Result<i32> {
    use std::{fs, io::ErrorKind};
    const FILES: &[(&str, &[u8])] = &[
        ("itl_events.py", include_bytes!("../../python/itl_events.py")),
        ("itl_session_types.py", include_bytes!("../../python/itl_session_types.py")),
        ("itl_claude.py", include_bytes!("../../python/itl_claude.py")),
        ("itl_codex.py", include_bytes!("../../python/itl_codex.py")),
        ("itl_jsonl.py", include_bytes!("../../python/itl_jsonl.py")),
        ("itl_lineage.py", include_bytes!("../../python/itl_lineage.py")),
        ("itl_antigravity.py", include_bytes!("../../python/itl_antigravity.py")),
        ("itl_session_sources.py", include_bytes!("../../python/itl_session_sources.py")),
        ("itl_responses.py", include_bytes!("../../python/itl_responses.py")),
        ("itl_turns.py", include_bytes!("../../python/itl_turns.py")),
        ("itl_attempts.py", include_bytes!("../../python/itl_attempts.py")),
        ("itl_session_index.py", include_bytes!("../../python/itl_session_index.py")),
        ("itl_sessions.py", include_bytes!("../../python/itl_sessions.py")),
        // Keep one copy of the entry module. Internal relative imports and
        // the consumer's package import must refer to exactly the same types.
        ("__init__.py", b"from .itl_sessions import *\nfrom .itl_sessions import __all__\n"),
    ];
    let vacant = |name: &str| -> Result<()> {
        match fs::symlink_metadata(directory.join(name)) {
            Ok(_) => Err(format!("{name} already exists, choose a different directory").into()),
            Err(e) if e.kind() == ErrorKind::NotFound => Ok(()),
            Err(e) => Err(e.into()),
        }
    };
    vacant("itl_sessions.py")?;
    vacant("itl_sessions")?;
    let path = directory.join("itl_sessions");
    let staging = directory.join(format!(".itl-sessions-{}", fresh()?));
    fs::create_dir(&staging).map_err(|e| format!("cannot stage {} ({e})", path.display()))?;
    let publish = || -> Result<()> {
        for (name, bytes) in FILES {
            fs::File::create_new(staging.join(name))?.write_all(bytes)?;
        }
        vacant("itl_sessions.py")?;
        match itl_local::rename_new(&staging, &path) {
            Ok(()) => Ok(()),
            Err(e) if e.kind() == ErrorKind::AlreadyExists =>
                Err("itl_sessions already exists, choose a different directory".into()),
            Err(e) => Err(e.into()),
        }
    };
    if let Err(err) = publish() {
        let _ = fs::remove_dir_all(&staging);
        return Err(err);
    }
    println!("Wrote {} · Python 3.11+ · from itl_sessions import read_jsonl, compare", path.display());
    Ok(0)
}

fn dispatch(args: &[OsString]) -> Result<i32> {
    #[cfg(all(feature = "inbox-lab", target_os = "linux"))]
    if args.first().is_some_and(|word| word == "inbox-lab") {
        return events::hooks::lab::dispatch(&args[1..]);
    }
    // Answer a request for help before anything runs. A folder can be named --help, but nobody means that.
    let words: Vec<_> = args.iter().map_while(|arg| arg.to_str().filter(|word| !word.starts_with('-'))).collect();
    let asked = args.get(words.len()).is_some_and(|arg| arg == "--help" || arg == "-h");
    let text = match words.as_slice() {
        ["help", _, ..] => return dispatch(&[&args[1..], &["--help".into()]].concat()),
        ["help"] => help(&[]),
        [] if asked || args.is_empty() => help(&[]),
        // These have a help text of their own.
        ["init" | "ask" | "questions" | "plugins" | "work" | "agents", ..] => String::new(),
        command if asked => (1..=command.len()).rev().map(|n| help(&command[..n]))
            .find(|text| !text.is_empty()).unwrap_or_default(),
        _ => String::new(),
    };
    if !text.is_empty() {
        // A reader such as head can stop early.
        let _ = std::io::Write::write_all(&mut std::io::stdout(), text.as_bytes());
        return Ok(0);
    }
    // An agent waits for this. Whatever is wrong, it is not for the agent to deal with.
    if let ["hook", rest @ ..] = words.as_slice() {
        if let ["git", args @ ..] = rest { let _ = events::git::run(args); }
        else if let Some(client) = rest.first() { events::hooks::receive(client); }
        return Ok(0);
    }
    if args.first().is_some_and(|a| a == "run") { return capture::run(&args[1..]); }
    if args.first().is_some_and(|a| a == "init") { return init::run(args); }
    if args.first().is_some_and(|a| a == "questions" || a == "ask" || a == "plugins") {
        return catalog::run(args);
    }
    if args.first().is_some_and(|a| a == "python") {
        use std::io::ErrorKind;
        let (directory, name, bytes): (_, _, &[u8]) = match args {
            [_, flag, dir] if flag == "--sessions" => return export_sessions(Path::new(dir)),
            [_, flag] if flag == "--sessions" => return Err("expected itl python --sessions DIRECTORY".into()),
            [_, dir] => (dir, "itl.py", include_bytes!("../../python/itl.py")),
            [_, flag, dir] if flag == "--events" => (dir, "itl_events.py", include_bytes!("../../python/itl_events.py")),
            [_, flag, dir] if flag == "--work" => (dir, "itl_work.py", include_bytes!("../../python/itl_work.py")),
            [_, flag, dir] if flag == "--share" => (dir, "itl_share.py", include_bytes!("../../python/itl_share.py")),
            [_, flag, dir] if flag == "--support" => (dir, "itl_support.py", include_bytes!("../../python/itl_support.py")),
            [_, flag, dir] if flag == "--questions" => (dir, "itl_questions.py", include_bytes!("../../python/itl_questions.py")),
            [_, flag, dir] if flag == "--plugins" => (dir, "itl_plugins.py", include_bytes!("../../python/itl_plugins.py")),
            [_, flag, dir] if flag == "--turns" => (dir, "itl_turns.py", include_bytes!("../../python/itl_turns.py")),
            [_, flag, dir] if flag == "--inference" => (dir, "itl_inference.py", include_bytes!("../../python/itl_inference.py")),
            _ => return Err("expected itl python [--events | --work | --share | --inference | --questions | --support | --plugins | --turns | --sessions] DIRECTORY".into()),
        };
        let path = Path::new(directory).join(name);
        let mut file = match std::fs::File::create_new(&path) {
            Ok(file) => file,
            Err(e) if e.kind() == ErrorKind::AlreadyExists =>
                return Err(format!("{name} already exists, choose a different directory").into()),
            Err(e) => return Err(format!("cannot create {} ({e})", path.display()).into()),
        };
        file.write_all(bytes)?;
        let hint = match name {
            "itl_events.py" => "from itl_events import Events, event",
            "itl_work.py" => "from itl_work import Work, claim, settle",
            "itl_plugins.py" => "from itl_plugins import load",
            "itl_turns.py" => "from itl_turns import explain",
            "itl.py" => "from itl import History",
            "itl_inference.py" => "from itl_inference import Ledger",
            "itl_support.py" => "from itl_support import Projection, Study · also export --inference",
            "itl_questions.py" => "from itl_questions import evaluate, validate · also export --inference",
            _ => "use with itl.py · from itl_share import Review",
        };
        println!("Wrote {} · Python 3.11+ · {hint}", path.display());
        return Ok(0);
    }
    if let [cmd, directory] = args {
        if cmd == "demo" {
            impact::request::generate_demo(Path::new(directory))?;
            return Ok(0);
        }
        if cmd == "replay" {
            let (store, history) = Store::offline_with_history(PathBuf::from(directory))?;
            report::print(store, true, |s, suffix, out| report::replay(s, history, suffix, out))?;
            return Ok(0);
        }
    }
    let words = args.iter().map(|s| s.to_str().ok_or("expected a UTF-8 command or identifier"))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    match words.as_slice() {
        ["version" | "--version" | "-V"] => writeln!(inference::stdout(), "itl {} ({})", env!("CARGO_PKG_VERSION"), env!("ITL_SOURCE"))?,
        #[cfg(feature = "swarm")]
        ["swarm", params @ ..] if params.len() <= 2 => {
            let agents = params.first().map(|s| s.parse()).transpose()?.unwrap_or(itl_swarm::DEFAULT_AGENTS);
            let parts = params.get(1).map(|s| s.parse()).transpose()?.unwrap_or(itl_swarm::DEFAULT_PARTITIONS.min(agents));
            writeln!(inference::stdout(), "local simulation  {}", itl_swarm::demo(agents, parts)?)?;
        }
        // A copy can lie anywhere.
        ["history", "check", copy] if !copy.starts_with("--") => writeln!(inference::stdout(), "{}", checked(&upkeep::check_copy(PathBuf::from(copy))?))?,
        ["replay" | "compare" | "path" | "snapshot" | "history", ..] => {
            let cwd = env::current_dir()?;
            let root = cwd.ancestors().find(|p| p.join(".git").exists()).ok_or("no Git worktree")?;
            match words.as_slice() {
                ["compare", ids @ ..] => {
                    let (store, history) = Store::read_with_history(root)?;
                    report::print(store, false, |s, _, out| report::compare(s.view(), history, ids, out))?;
                }
                ["replay"] => {
                    let (store, history) = Store::read_with_history(root)?;
                    report::print(store, false, |s, suffix, out| report::replay(s, history, suffix, out))?;
                }
                ["path"] => writeln!(inference::stdout(), "{}", Store::location(root)?.display())?,
                ["snapshot", directory] | ["snapshot", directory, "--at", _] => {
                    let (path, head) = Store::snapshot(root, Path::new(directory), words.get(3).copied())?;
                    eprintln!("Full private history · keep this head separately · {}", head.sha256);
                    println!("{}", path.display());
                }
                ["history", rest @ ..] => return history(root, rest),
                _ => return Err("unexpected argument".into()),
            }
        }
        ["events", rest @ ..] => events::run(rest)?,
        ["work", rest @ ..] => work::run(rest)?,
        ["agents", rest @ ..] => agents::run(rest)?,
        ["id"] => writeln!(inference::stdout(), "{}", fresh()?)?,
        ["pick", rest @ ..] => return pick::run(rest),
        ["impact", rest @ ..] => impact::run(rest)?,
        ["inference", rest @ ..] => inference::run(rest)?,
        [cmd @ ("sessions" | "show"), args @ ..] => {
            let (selection, args) = report::Selection::parse(args)?;
            use sessions::Display;
            let (selector, display) = match (*cmd, args.as_slice()) {
                ("sessions", []) => (None, Display::List),
                ("sessions", ["--json"]) => (None, Display::ListJson),
                ("show", []) => (None, Display::Preview),
                ("show", ["--tools"]) => (None, Display::Tools),
                ("show", ["--tools", "--json"] | ["--json", "--tools"]) => (None, Display::ToolsJson),
                ("show", [id, "--tool-summary"]) if !id.starts_with('-') => (Some(*id), Display::ToolSummary),
                ("show", args) if args.contains(&"--tool-summary") =>
                    return Err("expected show SESSION|INVOCATION --tool-summary [--at HEAD] [--offline DIR]".into()),
                ("show", [id]) => (Some(*id), Display::Preview),
                ("show", [id, "--tools"]) => (Some(*id), Display::Tools),
                ("show", [id, "--tools", "--json"] | [id, "--json", "--tools"]) =>
                    (Some(*id), Display::ToolsJson),
                _ => return Err("expected sessions [--json] or show [NUMBER | SESSION | INVOCATION] [--tools [--json]] [--at HEAD] [--offline DIR]".into()),
            };
            let historical = selection.historical();
            selection.print(|s, history, suffix, out|
                sessions::show(s, history, selector, display, historical, suffix, out))?;
        }
        ["log"] => {
            let root = git::root(&env::current_dir()?)?;
            let commits = git::log(&root, "HEAD", 10)?;
            let store = Store::read(&root)?;
            report::print(store, false, |store, _, out| {
                let details = sessions::Details::display(store, out)?;
                for (named, value) in named::each(store, &commits)?.into_iter().zip(commits) {
                    let oid = Oid::try_from(value.id)?;
                    let mut seen = std::collections::HashSet::new();
                    let sessions = store.view().contributors(&oid).map(|c| c.session)
                        .chain(details.links.values().filter(|l| l.withdrawn_by.is_none() && l.commit == oid).map(|l| l.session))
                        .chain(named)
                        .filter(|id| seen.insert(*id)).map(|id| id.to_string()).collect::<Vec<_>>();
                    let label = if !sessions.is_empty() { sessions.join(" ") }
                        else if details.complete() { "no session evidence".to_owned() }
                        else { "no visible session evidence".to_owned() };
                    writeln!(out, "{oid}  {label}")?;
                }
                report::issues(out, store.view(), false, "")?;
                Ok(())
            })?;
        }
        ["why", rest @ ..] => {
            // A literal path (even "--json" or "--at") belongs to --file.
            let (selection, args) = match rest {
                ["--file", _] | [_, "--file", _] => (report::Selection::default(), rest.to_vec()),
                _ => report::Selection::parse(rest)?,
            };
            use sessions::{Search, Why};
            let (rev, search) = match args.as_slice() {
                ["--changed"] => ("HEAD", Search::Changed),
                [rev, "--changed"] if !rev.starts_with('-') => (*rev, Search::Changed),
                ["--file", path] => ("HEAD", Search::File(path)),
                [rev, "--file", path] if !rev.starts_with('-') => (*rev, Search::File(path)),
                args if args.iter().any(|word| matches!(*word, "--json=v2" | "--as-of" | "--collaboration" | "--job" | "--review-since")) => {
                    if selection.historical() { return Err("use --as-of for v2 provenance".into()); }
                    return provenance::live::run(args);
                }
                _ => {
                    let (mut rev, mut tools, mut json, mut origins) = (None, false, false, false);
                    for arg in args {
                        match arg {
                            "--tools" if !tools => tools = true,
                            "--origins" if !origins => origins = true,
                            "--json" if !json => json = true,
                            word if !word.starts_with('-') && rev.is_none() => rev = Some(word),
                            _ => return Err("expected why [REV] [--tools | --origins] [--json] or why [REV] (--changed | --file PATH)".into()),
                        }
                    }
                    if origins {
                        if tools || selection.historical() { return Err("expected live why [REV] --origins [--json]".into()); }
                        let at = provenance::live::location(rev.unwrap_or("HEAD"))?;
                        let (commit, _) = resolve(&at.root, &at.revision)?;
                        provenance::show(&at.root, commit, json, &mut inference::stdout())?;
                        return Ok(0);
                    }
                    let shared = shared::Shared::find(selection.historical());
                    selection.why(rev.unwrap_or("HEAD"), |s, history, commit, suffix, out|
                        sessions::why(s, history, commit, Why::Contributions { json, tools }, &shared, suffix, out))?;
                    return Ok(0);
                }
            };
            if selection.historical() { return Err("file lookup requires the live checkout".into()); }
            // Read immutable Git objects before taking the journal lock.
            let root = git::root(&env::current_dir()?)?;
            let (commit, _) = resolve(&root, rev)?;
            let lookup = search.lookup(&root, &commit)?;
            let (store, history) = Store::read_with_history(&root)?;
            report::print(store, false, |s, suffix, out|
                sessions::why(s, history, &Oid::try_from(commit.id)?, Why::Suggestions(lookup), &shared::Shared::Absent, suffix, out).map(drop))?;
        }
        ["link", "--invocation", ..] => {
            sessions::link(&git::root(&env::current_dir()?)?, &words[1..])?;
        }
        ["link", session, rest @ ..] if rest.len() <= 1 => {
            link(&git::root(&env::current_dir()?)?, session.parse()?, rest.first().copied().unwrap_or("HEAD"))?;
        }
        ["withdraw", assertion] => withdraw(&git::root(&env::current_dir()?)?, assertion.parse()?)?,
        _ => return Err("unknown command or arguments, see itl help".into()),
    }
    Ok(0)
}

/// Look at how a history is kept, or change that.
fn history(root: &Path, words: &[&str]) -> Result<i32> {
    let (all, words) = match words { [words @ .., "--all"] => (true, words), _ => (false, words) };
    let one = |dir: &Path| -> Result<String> {
        let head = match words {
            ["upgrade"] => upkeep::upgrade(dir)?,
            ["downgrade"] => upkeep::downgrade(dir)?,
            ["pack"] | ["pack", "--free"] => {
                let head = upkeep::pack(dir)?;
                if words.len() > 1 { upkeep::free(dir)?; }
                head
            }
            ["check"] => return Ok(checked(&upkeep::check(dir)?)),
            ["--json"] => return Ok(serde_json::to_string(&upkeep::state(dir)?)?),
            [] => return Ok(state(&upkeep::state(dir)?)),
            _ => return Err("expected history [--json | upgrade | downgrade | pack [--free] | check [DIRECTORY]] [--all]".into()),
        };
        Ok(format!("{}\nThe head is still {}", state(&upkeep::state(dir)?), head.sha256))
    };
    if !all {
        let changes = matches!(words, ["upgrade" | "downgrade" | "pack", ..]);
        if changes { Store::may_write(root)?; }
        let dir = if words == ["upgrade"] { Store::create_location(root)? } else { Store::location(root)? };
        writeln!(inference::stdout(), "{}", one(&dir)?)?;
        return Ok(0);
    }
    let mut bad = 0;
    for dir in itl_local::histories(root)? {
        let folder = dir.file_name().map_or(String::new(), |name| name.to_string_lossy().into_owned());
        let name = &folder[..8];
        // Only the second format has packs.
        if words.first() == Some(&"pack") && upkeep::state(&dir).is_ok_and(|state| state.format == Some(1)) { continue; }
        match one(&dir) {
            // A program gets an object on each line, which says whose it is.
            Ok(said) if words == ["--json"] => {
                let mut state: serde_json::Value = serde_json::from_str(&said)?;
                state["history"] = folder.into();
                writeln!(inference::stdout(), "{state}")?;
            }
            // One row for each history, also with what a check says of the files for faster lookups.
            Ok(said) if words == ["check"] => writeln!(inference::stdout(), "{name} · {}", said.replace('\n', " · "))?,
            Ok(said) => writeln!(inference::stdout(), "{name} · {}", said.lines().next().unwrap_or_default())?,
            Err(error) => {
                bad += 1;
                eprintln!("{name} · {error}");
            }
        }
    }
    Ok(i32::from(bad > 0))
}

fn size(bytes: u64) -> String {
    if bytes < 1_000_000 { format!("{} KB", bytes.div_ceil(1000)) } else { format!("{:.1} MB", bytes as f64 / 1e6) }
}

fn state(state: &State) -> String {
    let Some(format) = state.format else { return "Nothing is recorded in this worktree yet".into() };
    let packs = if state.packs > 0 { format!(" · {} compressed", counted(state.packs, "part")) } else { String::new() };
    let spare = if state.spare > 0 { format!("\n{} of that is there twice, itl history pack --free removes it", size(state.spare)) } else { String::new() };
    format!("Format {format} · {} records · {} files · {}{packs} · {} more for faster lookups{spare}",
            state.records, state.files, size(state.bytes), size(state.rows))
}

fn counted(n: usize, what: &str) -> String { format!("{n} {what}{}", if n == 1 { "" } else { "s" }) }

fn checked(found: &Checked) -> String {
    let read = format!("{} records in {}, {}, {}", found.records,
        counted(found.groups, "group"), counted(found.payloads, "payload"), counted(found.packs, "compressed part"));
    if found.rows { return format!("Everything is there and unchanged: {read}"); }
    // Setting them aside can fail, and not every command makes them again, so this promises neither.
    format!("The recorded data is there and unchanged: {read}\nOnly the files for faster lookups were wrong. itl tried to set them aside, so that a later command makes them again")
}

fn main() {
    let args = env::args_os().skip(1).collect::<Vec<_>>();
    match dispatch(&args) {
        Ok(code) => std::process::exit(code),
        // A short reader such as head has already taken everything it needs.
        // Never apply this to recording commands or to child exit statuses.
        Err(error) if matches!(args.first().and_then(|arg| arg.to_str()),
                Some("log" | "show" | "sessions" | "why" | "replay" | "compare" | "events" | "work"))
            && !args.get(1).is_some_and(|arg| arg == "append" || arg.as_encoded_bytes().starts_with(b"import-"))
            && error.downcast_ref::<std::io::Error>().is_some_and(|e| e.kind() == std::io::ErrorKind::BrokenPipe) => {}
        Err(error) => {
            eprintln!("itl: {error}");
            std::process::exit(if let Some(failure) = error.downcast_ref::<work::Failure>() { failure.code }
                else if error.is::<events::OccurrenceConflict>() && args.get(1).is_none_or(|a| a != "append") { 2 }
                else { events::status(error.as_ref()) });
        }
    }
}
