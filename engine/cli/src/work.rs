//! Work that every checkout of a repository shares. The commands print JSON,
//! and none goes on as if a change was recorded when it was not.
use super::{events::{check_integers, hooks::{asker, left_out, switched_off, Asker}}, lines::lines, Result};
use itl_local::{fresh, work::{verify, Applied, Shared, Start, Trouble}};
use itl_work::{Actor, Basis, Call, Failed, Fault, Filter, Names, Question, Request, Told, Who};
use serde_json::{json, Map, Value};
use std::{collections::VecDeque, env, io::{self, IsTerminal, Read, Write}, path::Path, time::{SystemTime, UNIX_EPOCH}};

mod kinds;

const HELP: &str = r#"itl work  ·  events, work and commands shared by every checkout of this repository

  Start
    itl work init                       Create this repository's journal, or find it
        --take-over                     Use the journal of the repository that this one replaces
        --separate                      Start an empty journal for a copy of another repository

  What events may hold   Files in .itl/events say it. The journal keeps a copy of each version, and the copy counts
    itl work kinds check                Compare the files with the journal. Exits with 1 if it lacks something of them
    itl work kinds update               Copy what is new into the journal. Run it once the change has landed
    itl work kinds                      Print the journal's copy

  Change   Prints {"request", "head", "repeated", "replies"}. A reply's "changed" is false if it was already so.
    itl work apply                      Read one JSON request from stdin. Make all its changes or none.
                                        itl work apply --help lists the changes
        --stream                        Read a request from each line, and print one line about each. For many requests
    itl work claim CONSUMER --seconds N [--limit N | --event ID | --group KEY]
                                        Take the oldest due work. "work" is empty if there is none. --group also
                                        takes all due work with the same kind, item or value of the declared KEY
    itl work renew CONSUMER [EVENT...] --claim ID --seconds N
                                        Keep claimed work for longer. All of it if no event is given. "events" is
                                        what you still hold, which can be nothing if you repeat this later
    itl work settle CONSUMER EVENT --claim ID --outcome done|retry|blocked|waiting [--after SECONDS] [--note EVENT]
                                        --after is for a retry. --note names an event that says more. The next
                                        worker gets it
    itl work release CONSUMER EVENT --claim ID
                                        Give back work without counting a try
    itl work retry CONSUMER EVENT [--leased] [--note EVENT]
                                        Make unfinished work due now, unless somebody holds it. --leased takes it
                                        from its worker
    itl work pause | activate           Stop or allow new claims. Work claimed before a pause cannot finish as done
        --id ID                         Repeat a change after exit 7 with the same ID, and it happens once
        --by agent|service:NAME|person|unknown
                                        Who asks. Not needed for an agent that itl knows, or for you at a terminal,
                                        but always with ITL_HOOKS=off. "agent" is the one that runs this command

  Look
    itl work ask                        Answer several questions from stdin about one moment. itl work ask --help lists them
    itl work show EVENT                 One event, with its answer if it is a command, and each consumer's progress
    itl work show --item ITEM           The selected command, its generation and the latest event of an item
    itl work show --name NAME           A named value and its generation
    itl work list [--consumer NAME [--open | --state STATE,...]] [--kind K] [--item I] [--key NAME=VALUE] [--command-state STATE,...]
                                        Events in recorded order. All conditions must hold. Use one value per key.
                                        --open is what the consumer has not done. --key input=EVENT finds what is based
                                        on an event with this ID, here or in another journal, as its "inputs" say.
                                        --key actor=ID finds what an agent or a service did. Work stays leased until
                                        somebody else takes it. "until" says how long the lease runs
        [--newest] [--no-data]          The last one first. Without what the events say
    itl work list --items [PREFIX]      Items with a selected command or a latest event, by name
        [--after SEQ_OR_ITEM] [--limit N]
                                        Continue from "after" in the last page. 50 at a time without --limit
                                        Use -- before an event ID or item prefix that starts with --, after all options
    itl work status                     The head, whether work is paused, and how far each consumer is

  Keep
    itl work audit                      Reread the whole history and compare everything derived from it
    itl work pack [--free]              Compress the older part. Others can go on meanwhile. --free then removes the
                                        files that this repeats, once it has checked the compressed ones
    itl work upgrade                    Move the journal of an older itl to the present format. After that no older
                                        itl can use it. Its files stay in journal-1 beside the new ones
    itl work backup DIRECTORY           Copy the journal into a private folder and check the copy
    itl work verify BACKUP              Check a backup. Compare its head with one you kept
    itl work restore BACKUP [--by WHO]  Bring a backup back where no journal exists. It starts paused

  Exit codes
    0  Done     1  Only for kinds check         5  This ID already means something else. Never retry
    2  Wrong usage, or storage for a person     6  Refused, with the reason first. Read the present again
    3  Invalid input                            7  Not recorded, or unknown. Repeat with the same ID"#;

/// `itl work apply --help`
const REQUEST: &str = r#"itl work apply  ·  make all changes of one request or none

  {"id", "by": ACTOR, "code": VERSION, "expect": HEAD, "changes": [CHANGE, ...]}

  Repeat a request with the same ID after exit 7, and it happens once. "expect" refuses it if anything was recorded since.
  A kind of event is declared in a file, not here. See itl work kinds in itl work --help.
  With --stream each line is a request, and one line answers it: what the command prints, or {"request", "error", "status"}
  with the exit code that the request alone would have. Lines that are there at the same time are written together.
  Only "id" and "changes" are needed if itl knows the agent that runs the command. With ITL_HOOKS=off it names nobody by
  itself. Then "by" is needed too. To use the current agent, give exactly "by": {"kind": "agent"}.
  This shorthand applies only to "by". An event still needs its own "actor" as described below.

  Changes
    {"record": {"id", "kind", "version", "item", "occurred": TIME, "actor": ACTOR, "inputs": [EVENT or {"in": JOURNAL, "id"}, ...],
                "data": {FACT: VALUE}, "generation", "consumers": [NAME, {"name", "after"}]}}
    {"issue": {the same, but "expect": GENERATION and "select": true instead of "generation"}}
    {"answer": {"command", "state", "answer": EVENT, "from": [STATE, ...]}}     The state "completed" is final
    {"claim": {"consumer", "seconds", "limit", "event", "group"}}        The request's ID names the claim
    {"renew": {"consumer", "events": [], "claim", "seconds"}}            {"release": {"consumer", "event", "claim"}}
    {"settle": {"consumer", "event", "claim", "outcome", "after", "note": EVENT}}      "after" only with the outcome retry
    {"retry": {"consumer", "event", "leased", "note": EVENT}}            {"cover": {"consumer", "event", "note": EVENT}}
    {"put": {"name", "value", "expect": GENERATION}}                     A value is null, a flag, a whole number or a name
    {"pause": {}}  {"activate": {}}

  Checks   Refuse the request if one thing has moved since you read it. Put them before the changes that rely on them.
    {"check": {"item", "generation"}}                                    Another command was selected
    {"check": {"name", "generation"}}                                    The value was set again
    {"check": {"command", "state": [STATE, ...]}}                        The command is in another state
    {"check": {"event", "consumer", "state": [STATE, ...], "try"}}       The consumer's work is in another state or at another try
    {"check": {"keys": {NAME: VALUE}, "after": SEQ}}                     An event with all these keys came after number SEQ

  ACTOR   {"kind": "agent", "client": "claude", "id": SESSION, "known": "session"}, {"kind": "service", "id", "known": "process"},
          {"kind": "person", "known": "terminal"} or {"kind": "unknown"}
  TIME    2026-12-23T03:33:20.125Z. Leave "occurred" out if the source does not say when it happened"#;

/// `itl work ask --help`
const ASK: &str = r#"itl work ask  ·  answer several questions about one moment

  {"questions": [QUESTION, ...]}   prints   {"head", "seq", "answers": [ANSWER, ...]}, in the same order

  "seq" is the number of the last event at that moment. A decision can check that nothing newer came. See itl work apply --help

  Questions
    {"show": EVENT}                  One event, or null if there is none
    {"item": ITEM}                   Its selected command, the generation and the latest event
    {"value": NAME}                  A named value and its generation, which is 0 if it was never set
    {"list": {...}}                  {"events", "after"}. Events for which all of these hold
        "consumer": NAME             Handed to this consumer, and only its side of them
        "open": true                 Not done by it yet
        "state": [STATE, ...]        In one of these states for it
        "commandState": [STATE, ...] Commands in one of these states
        "keys": {NAME: VALUE}        Found by all of these. Any event has kind, item, input and actor
        "newest": true               The last one first
    {"items": {"prefix"}}            {"items", "after"}. Items by name
    {"status": {}}                   Whether work is paused, and how far each consumer is

  In both lists
    "data": false                    Leave out what the events say
    "limit": N, "after"              50 at a time without "limit". Go on from "after" of the last page. It is null at the end"#;

/// What went wrong, as the exit code tells it.
#[derive(Debug)]
pub struct Failure { pub code: i32, text: String }

impl std::fmt::Display for Failure {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { f.write_str(&self.text) }
}

impl std::error::Error for Failure {}

fn fail<T>(code: i32, text: impl Into<String>) -> Result<T> { Err(Failure { code, text: text.into() }.into()) }

/// Why JSON cannot be read as a request, without what was there instead. That
/// can be anything, and this message may be kept in a log.
fn unreadable(e: &serde_json::Error) -> Failure {
    let text = e.to_string();
    let quoted = |found: &str| ["unknown field `", "unknown variant `"].iter().find_map(|what| found.strip_prefix(what)?.strip_suffix('`'))
        .is_some_and(|name| name.len() <= 20 && name.bytes().all(|b| b.is_ascii_alphabetic()));
    // What belongs there comes last, whatever was found.
    let text = match [", expected ", ", there are no "].iter().filter_map(|part| text.rfind(part)).max() {
        // A misspelled word is worth showing.
        Some(at) if !quoted(&text[..at]) => text[at + 2..].to_owned(),
        _ => text,
    };
    Failure { code: 3, text }
}

fn usage<T>(text: impl std::fmt::Display) -> Result<T> { fail(2, format!("{text}. See itl work --help")) }

fn trouble(trouble: Trouble) -> Failure {
    let code = match trouble {
        Trouble::Busy | Trouble::Unsure(_) | Trouble::Io(_) => 7,
        Trouble::Setup(_) | Trouble::Rows(_) | Trouble::Journal(_) | Trouble::Missing => 2,
    };
    Failure { code, text: trouble.to_string() }
}

fn refused(Failed { change, fault }: Failed<Trouble>) -> Failure {
    let (code, text) = match fault {
        Fault::Storage(e) => return trouble(e),
        Fault::Damaged(why) => return trouble(Trouble::Journal(why)),
        Fault::Invalid(why) => (3, why),
        Fault::Conflict(why) => (5, why),
        Fault::Refused(reason, why) => {
            let reason = serde_json::to_value(reason).expect("a reason has a name");
            (6, format!("{}: {why}", reason.as_str().expect("a reason has a name")))
        }
    };
    Failure { code, text: match change { Some(n) if n > 0 => format!("{text} (change {n})"), _ => text } }
}

/// Words in order, and options with their values.
struct Args<'a> { words: Vec<&'a str>, options: Vec<(&'a str, &'a str)> }

impl<'a> Args<'a> {
    fn parse(args: &[&'a str], valued: &[&str], switches: &[&str]) -> Result<Self> {
        let (mut words, mut options) = (vec![], vec![]);
        let mut args = args.iter();
        while let Some(&arg) = args.next() {
            // What follows is no option, whatever it looks like.
            if arg == "--" { words.extend(args); break; }
            if !arg.starts_with("--") { words.push(arg); continue; }
            let value = if switches.contains(&arg) { "" }
                else if !valued.contains(&arg) { return usage(format!("unexpected {arg}")); }
                else { match args.next() { Some(value) => value, None => return usage(format!("{arg} needs a value")) } };
            if arg != "--key" && options.iter().any(|(name, _)| *name == arg) { return usage(format!("{arg} is given twice")); }
            options.push((arg, value));
        }
        Ok(Self { words, options })
    }

    fn all(&self, name: &str) -> impl Iterator<Item = &'a str> + '_ {
        let name = name.to_owned();
        self.options.iter().filter(move |(other, _)| *other == name).map(|(_, value)| *value)
    }

    fn get(&self, name: &str) -> Option<&'a str> { self.all(name).next() }

    fn need(&self, name: &str) -> Result<&'a str> {
        match self.get(name) { Some(value) => Ok(value), None => usage(format!("{name} is missing")) }
    }

    fn number<T: std::str::FromStr>(&self, name: &str) -> Result<Option<T>> {
        match self.get(name).map(str::parse) {
            Some(Err(_)) => usage(format!("{name} needs a number")),
            number => Ok(number.and_then(std::result::Result::ok)),
        }
    }

}

/// Who asks, as given with --by or found without it.
fn by(stated: Option<&str>) -> Result<Actor> {
    let actor = |kind, id: Option<&str>, known| Actor { kind, client: None, id: id.map(str::to_owned), known };
    match stated.map(|who| who.split_once(':').map_or((who, None), |(kind, id)| (kind, Some(id)))) {
        Some(("agent", None)) => agent().or_else(usage),
        Some(("person", None)) => Ok(actor(Who::Person, None, Some(Basis::Stated))),
        Some(("unknown", None)) => Ok(actor(Who::Unknown, None, None)),
        Some(("service", Some(id))) => Ok(actor(Who::Service, Some(id), Some(Basis::Stated))),
        Some(_) => usage("--by is agent, service:NAME, person or unknown"),
        None => found().map_or_else(|| {
            let off = if switched_off() { "with ITL_HOOKS=off, " } else { "" };
            usage(format!("{off}say who asks with --by agent, service:NAME, person or unknown"))
        }, Ok),
    }
}

fn named(Asker { client, conversation, .. }: Asker) -> Actor {
    Actor { kind: Who::Agent, client: Some(client.name.into()), id: Some(conversation), known: Some(Basis::Session) }
}

/// The agent that runs this command. Its client says which one that is.
fn agent() -> std::result::Result<Actor, String> { asker()?.map(named).ok_or_else(|| "no agent runs this command".into()) }

/// That agent, or whoever sits at the terminal if there is none. With
/// ITL_HOOKS=off this names nobody. The job runner sets that as well. It works
/// for everybody, but an agent can have started it, and a wrong name stays.
fn found() -> Option<Actor> {
    if switched_off() { return None; }
    match asker() {
        Ok(Some(asker)) => Some(named(asker)),
        Ok(None) if io::stdin().is_terminal() || io::stderr().is_terminal() =>
            Some(Actor { kind: Who::Person, client: None, id: None, known: Some(Basis::Terminal) }),
        // Nobody, or an agent that cannot be named. That is for the caller to say.
        _ => None,
    }
}

/// The event that starts this command in the journal of some checkout: that
/// of the `itl run --events` around it, or else of the agent's tool call.
fn call() -> Option<Call> {
    let run = env::var("ITL_EVENT_INVOCATION").ok().and_then(|id| id.parse::<itl_standard::Id>().ok());
    // Nothing else records an agent inside such a run, or one that is left out.
    let tool = || if left_out() { None } else { asker().ok().flatten()?.call };
    run.or_else(tool).map(|id| Call { id: id.to_string() })
}

/// This program, as every entry names it, so that a mistake can be traced to
/// one version of it. A development build knows no commit.
fn version() -> Option<String> {
    let source = env!("ITL_SOURCE");
    let commit = source.split([',', ' ']).next()?;
    Some(if source.ends_with("with local changes") { format!("{commit}-changed") } else { commit.into() })
}

fn now() -> u64 { SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |time| time.as_millis() as u64) }

fn shared() -> Result<Shared> { Ok(Shared::find(&env::current_dir()?).map_err(trouble)?) }

/// Another version of itl may have gone on, or the rows are gone. Catch up
/// first. Whatever is wrong with the rows after that is damage.
fn caught_up() -> Result<Shared> {
    let shared = shared()?;
    warn(shared.read(|draft, _| draft.count()).map_err(refused)?.1);
    Ok(shared)
}

fn print(value: &impl serde::Serialize) -> Result<()> { print_to(&mut io::stdout(), value) }

fn print_to(output: &mut impl Write, value: &impl serde::Serialize) -> Result<()> {
    let mut text = serde_json::to_vec(value)?;
    text.push(b'\n');
    Ok(output.write_all(&text)?)
}

fn warn(warning: Option<String>) {
    if let Some(warning) = warning { eprintln!("itl: warning: {warning}"); }
}

/// Say which ID to repeat, since the caller may not have chosen it.
fn again(id: &str, failure: Failure) -> Failure {
    match failure.code {
        7 => Failure { text: format!("{}. Repeat with --id {id}", failure.text), ..failure },
        _ => failure,
    }
}

/// Send a request, tell what came of it, and only then do what upkeep there is.
fn record(mut request: Request, tell: impl FnOnce(Applied) -> Result<()>) -> Result<()> {
    (request.call, request.itl) = (call(), version());
    let mut writer = shared()?.writer();
    let mut applied = writer.one(&request, now).map_err(|failed| again(&request.id, refused(failed)))?;
    warn(applied.warning.take());
    tell(applied)?;
    warn(writer.upkeep());
    Ok(())
}

fn said(id: &str, Applied { replies, repeated, head, .. }: Applied) -> Value {
    json!({"request": id, "head": head, "repeated": repeated, "replies": replies})
}

fn apply(request: Request) -> Result<()> {
    let id = request.id.clone();
    record(request, |applied| {
        print(&said(&id, applied)).map_err(|e| again(&id, Failure { code: 7, text: format!("recorded, but the reply was lost: {e}") }).into())
    })
}

/// A request as somebody wrote it.
fn asked(bytes: &[u8]) -> std::result::Result<Request, Failure> {
    if bytes.len() > crate::lines::LONGEST { return Err(Failure { code: 3, text: LARGE.into() }); }
    let mut request: Request = serde_json::from_slice(bytes).map_err(|e| unreadable(&e))?;
    check_integers(bytes).map_err(|e| Failure { code: 3, text: e.to_string() })?;
    // The files are reviewed like code, so there is no way around them.
    if request.changes.iter().any(|ask| matches!(ask, itl_work::Ask::Declare(_))) {
        return Err(Failure { code: 3, text: "declare a kind in .itl/events, and copy it into the journal with `itl work kinds update`".into() });
    }
    // A program can leave out who asks if it runs for an agent that
    // itl knows, or say no more than that it does.
    request.by = match request.by.take() {
        Some(Actor { kind: Who::Agent, client: None, id: None, known: None }) =>
            Some(agent().map_err(|why| Failure { code: 3, text: format!("by: {why}") })?),
        Some(stated) => Some(stated),
        None if switched_off() => return Err(Failure {
            code: 3, text: r#"with ITL_HOOKS=off, say who asks in "by". {"kind": "agent"} is the agent that runs this command"#.into(),
        }),
        None => found(),
    };
    Ok(request)
}

/// Answer one request per line until the input ends.
fn apply_stream() -> Result<()> {
    let (call, mut output) = (call(), io::stdout().lock());
    let mut open: Option<(Shared, itl_local::work::Writer)> = None;
    lines(|| Failure { code: 3, text: LARGE.into() }.into(), |lines| {
        // The repository can have got another journal since.
        let shared = shared()?;
        if open.as_ref().is_none_or(|(old, _)| old.path() != shared.path()) { let writer = shared.writer(); open = Some((shared, writer)); }
        let (_, writer) = open.as_mut().expect("just opened");
        let mut waiting: VecDeque<_> = lines.into_iter().map(|line| {
            let id = serde_json::from_slice(line).ok().and_then(|line: Value| line["id"].as_str().map(str::to_owned));
            (id, asked(line).map(|request| Request { call: call.clone(), itl: version(), ..request }))
        }).collect();
        while !waiting.is_empty() {
            // The answers keep the order of the lines, so what cannot be read is refused in its turn.
            let ready: Vec<_> = waiting.iter().map_while(|(_, request)| request.as_ref().ok().cloned()).collect();
            let mut answers = if ready.is_empty() { vec![] } else { writer.apply(&ready, now).map_err(trouble)? };
            let refusals = if ready.is_empty() { 1 } else { answers.len() };
            for (id, request) in waiting.drain(..refusals) {
                let answer = match request {
                    Err(failure) => Err(failure),
                    Ok(request) => answers.remove(0).map_err(refused).map(|mut applied| { warn(applied.warning.take()); said(&request.id, applied) }),
                };
                print_to(&mut output, &answer.unwrap_or_else(|Failure { code, text }| json!({"request": id, "error": text, "status": code})))?;
            }
        }
        output.flush()?;
        warn(writer.upkeep_aside());
        Ok(())
    })?;
    if let Some((_, mut writer)) = open { warn(writer.upkeep()); }
    Ok(())
}

/// Send one change that was given as command-line options.
fn change(name: &str, args: &Args, body: Value) -> Result<()> {
    let id = match args.get("--id") { Some(id) => id.to_owned(), None => fresh()?.to_string() };
    let mut change = Map::new();
    change.insert(name.into(), body);
    match serde_json::from_value(json!({"id": id, "by": by(args.get("--by"))?, "changes": [change]})) {
        Ok(request) => apply(request),
        Err(e) => Err(unreadable(&e).into()),
    }
}

/// Put the options that were given into a change.
fn with(mut body: Value, more: [(&str, Option<Value>); 3]) -> Value {
    for (name, value) in more { if let Some(value) = value { body[name] = value; } }
    body
}

fn list(args: &Args) -> Result<()> {
    let data = args.get("--no-data").is_none();
    let limit = args.number("--limit")?;
    if args.get("--items").is_some() {
        let ([] | [_], true) = (args.words.as_slice(), args.options.iter().all(|(name, _)| matches!(*name, "--items" | "--after" | "--limit" | "--no-data"))) else {
            return usage("--items takes a prefix, --after, --limit and --no-data");
        };
        let names = Names::default();
        return tell(&Question::Items(Names {
            prefix: args.words.first().copied().unwrap_or_default().into(), data,
            after: args.get("--after").unwrap_or_default().into(), limit: limit.unwrap_or(names.limit),
        }));
    }
    if !args.words.is_empty() { return usage("list takes only options"); }
    let several = |name: &str| args.get(name).into_iter().flat_map(|names| names.split(',')).map(str::to_owned).collect::<Vec<_>>();
    let Ok(state) = several("--state").into_iter().map(|name| serde_json::from_value(name.into())).collect() else {
        return usage("a state is pending, leased, retry, blocked, waiting or done");
    };
    let mut filter = Filter {
        consumer: args.get("--consumer").map(str::to_owned), open: args.get("--open").is_some(), state,
        command_state: several("--command-state"), newest: args.get("--newest").is_some(), data,
        after: args.number("--after")?.unwrap_or(0), ..Filter::default()
    };
    filter.limit = limit.unwrap_or(filter.limit);
    let mut require = |name: &str, value: &str| -> Result<()> {
        if filter.keys.insert(name.into(), value.into()).is_some_and(|old| old != value) {
            return usage(format!("conflicting values for key {name}"));
        }
        Ok(())
    };
    for key in args.all("--key") {
        let Some((name, value)) = key.split_once('=') else { return usage("--key needs NAME=VALUE") };
        require(name, value)?;
    }
    for (option, name) in [("--kind", "kind"), ("--item", "item")] {
        if let Some(value) = args.get(option) { require(name, value)?; }
    }
    tell(&Question::List(filter))
}

type Present<'a> = itl_work::Draft<&'a itl_local::work::View>;

fn look<T: serde::Serialize>(ask: impl Fn(&Present, &itl_local::work::View) -> std::result::Result<T, Fault<Trouble>>) -> Result<()> {
    let (answer, warning) = shared()?.read(ask).map_err(refused)?;
    warn(warning);
    print(&answer)
}

fn tell(question: &Question) -> Result<()> {
    look(|draft, _| match (draft.tell(question)?, question) {
        (Told::Event(None), Question::Show(id)) => Err(Fault::Refused(itl_work::Reason::Unknown, format!("no event {id}"))),
        (told, _) => Ok(told),
    })
}

/// The answers to several questions, and the moment they are about.
#[derive(serde::Serialize)]
struct Answers {
    head: String,
    /// The number of the last event.
    seq: u64,
    answers: Vec<Told>,
}

const LARGE: &str = "a request holds at most 8 MiB";

fn stdin() -> Result<Vec<u8>> {
    const MAX: u64 = 8 * 1024 * 1024;
    let mut bytes = Vec::new();
    io::stdin().take(MAX + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX { return fail(3, LARGE); }
    Ok(bytes)
}

pub fn run(args: &[&str]) -> Result<()> {
    let (command, rest) = match args { [] | ["--help" | "-h" | "help", ..] => ("", &[][..]), [command, rest @ ..] => (*command, rest) };
    let help = || -> Result<()> { Ok(writeln!(io::stdout(), "{}", match command { "apply" => REQUEST, "ask" => ASK, _ => HELP })?) };
    // For lookups, --help may itself be a name, including a page cursor.
    // Only the option parser knows if it was given as a switch.
    if command.is_empty() || rest.first() == Some(&"-h") || (!matches!(command, "show" | "list") && rest.contains(&"--help")) {
        return help();
    }
    let parse = |valued: &[&str], switches: &[&str]| Args::parse(rest, valued, switches);
    let here = || -> Result<_> { Ok(env::current_dir()?) };
    match command {
        "init" => {
            let args = parse(&[], &["--take-over", "--separate"])?;
            let how = match (args.words.as_slice(), args.options.as_slice()) {
                ([], []) => Start::Fresh,
                ([], [("--take-over", _)]) => Start::TakeOver,
                ([], [("--separate", _)]) => Start::Separate,
                _ => return usage("init takes --take-over or --separate"),
            };
            let (shared, new) = Shared::init(&here()?, how).map_err(trouble)?;
            print(&json!({"id": shared.id(), "path": shared.path().to_string_lossy(), "new": new}))
        }
        "apply" => match rest {
            [] => apply(asked(&stdin()?)?),
            ["--stream"] => apply_stream(),
            _ => usage("apply reads its request from stdin, or many with --stream"),
        }
        "ask" => {
            #[derive(serde::Deserialize)]
            #[serde(deny_unknown_fields)]
            struct Questions { questions: Vec<Question> }
            if !rest.is_empty() { return usage("ask reads its questions from stdin"); }
            let bytes = stdin()?;
            let Questions { questions } = serde_json::from_slice(&bytes).map_err(|e| unreadable(&e))?;
            check_integers(&bytes).map_err(|e| Failure { code: 3, text: e.to_string() })?;
            look(|draft, view| Ok(Answers {
                head: view.head().to_owned(), seq: draft.count()?, answers: questions.iter().map(|question| draft.tell(question)).collect::<std::result::Result<_, _>>()?,
            }))
        }
        "claim" => {
            let args = parse(&["--seconds", "--limit", "--event", "--group", "--id", "--by"], &[])?;
            let [consumer] = args.words[..] else { return usage("claim needs one consumer") };
            args.need("--seconds")?;
            let body = json!({"consumer": consumer, "seconds": args.number::<f64>("--seconds")?});
            change("claim", &args, with(body, [("limit", args.number::<usize>("--limit")?.map(Value::from)),
                ("event", args.get("--event").map(Value::from)), ("group", args.get("--group").map(Value::from))]))
        }
        "renew" => {
            let args = parse(&["--claim", "--seconds", "--id", "--by"], &[])?;
            let [consumer, events @ ..] = &args.words[..] else { return usage("renew needs a consumer") };
            args.need("--seconds")?;
            change("renew", &args, json!({"consumer": consumer, "events": events, "claim": args.need("--claim")?, "seconds": args.number::<f64>("--seconds")?}))
        }
        "settle" => {
            let args = parse(&["--claim", "--outcome", "--after", "--note", "--id", "--by"], &[])?;
            let [consumer, event] = args.words[..] else { return usage("settle needs a consumer and an event") };
            let body = json!({"consumer": consumer, "event": event, "claim": args.need("--claim")?, "outcome": args.need("--outcome")?});
            change("settle", &args, with(body, [("after", args.number::<f64>("--after")?.map(Value::from)), ("note", args.get("--note").map(Value::from)), ("", None)]))
        }
        "release" => {
            let args = parse(&["--claim", "--id", "--by"], &[])?;
            let [consumer, event] = args.words[..] else { return usage("release needs a consumer and an event") };
            change("release", &args, json!({"consumer": consumer, "event": event, "claim": args.need("--claim")?}))
        }
        "retry" => {
            let args = parse(&["--note", "--id", "--by"], &["--leased"])?;
            let [consumer, event] = args.words[..] else { return usage("retry needs a consumer and an event") };
            let body = json!({"consumer": consumer, "event": event, "leased": args.get("--leased").is_some()});
            change("retry", &args, with(body, [("note", args.get("--note").map(Value::from)), ("", None), ("", None)]))
        }
        "pause" | "activate" => {
            let args = parse(&["--id", "--by"], &[])?;
            if !args.words.is_empty() { return usage(format!("{command} takes only options")); }
            change(command, &args, json!({}))
        }
        "kinds" => {
            let args = parse(&["--by"], &[])?;
            let command = match args.words.as_slice() { [] => None, [command] => Some(*command), _ => return usage("kinds takes one word") };
            if command != Some("update") && !args.options.is_empty() { return usage("only kinds update takes --by"); }
            kinds::run(command, || by(args.get("--by")))
        }
        "show" => {
            let args = parse(&["--item", "--name"], &["--help"])?;
            if args.get("--help").is_some() { return help(); }
            match (args.words.as_slice(), args.options.as_slice()) {
                ([id], []) => tell(&Question::Show((*id).into())),
                ([], [("--item", item)]) => tell(&Question::Item((*item).into())),
                ([], [("--name", name)]) => tell(&Question::Value((*name).into())),
                _ => usage("show needs an event, --item or --name"),
            }
        }
        "list" => {
            let args = parse(&["--consumer", "--state", "--kind", "--item", "--key", "--command-state", "--after", "--limit"],
                &["--items", "--open", "--newest", "--no-data", "--help"])?;
            if args.get("--help").is_some() { return help(); }
            list(&args)
        }
        "status" => {
            if !rest.is_empty() { return usage("status takes nothing"); }
            #[derive(serde::Serialize)]
            struct Status { head: String, requests: u64, #[serde(flatten)] told: Told }
            look(|draft, view| Ok(Status { head: view.head().to_owned(), requests: view.count(), told: draft.tell(&Question::Status {})? }))
        }
        "audit" => {
            if !rest.is_empty() { return usage("audit takes nothing"); }
            print(&caught_up()?.audit().map_err(trouble)?)
        }
        "pack" => match rest {
            [] | ["--free"] => print(&caught_up()?.pack(!rest.is_empty()).map_err(trouble)?),
            _ => usage("pack takes only --free"),
        }
        "upgrade" => {
            if !rest.is_empty() { return usage("upgrade takes nothing"); }
            let (shared, new) = Shared::upgrade(&here()?).map_err(trouble)?;
            print(&json!({"id": shared.id(), "path": shared.path().to_string_lossy(), "new": new}))
        }
        "backup" | "verify" | "restore" => {
            let args = parse(if command == "restore" { &["--by"] } else { &[] }, &[])?;
            let [path] = args.words[..] else { return usage(format!("{command} needs one folder")) };
            let path = Path::new(path);
            match command {
                "backup" => print(&caught_up()?.backup(path).map_err(trouble)?),
                "verify" => print(&verify(path).map_err(trouble)?),
                _ => {
                    let (shared, audited) = Shared::restore(&here()?, path, by(args.get("--by"))?, version(), now()).map_err(trouble)?;
                    print(&json!({"id": shared.id(), "path": shared.path().to_string_lossy(), "paused": true, "restored": audited}))
                }
            }
        }
        _ => usage(format!("unknown command {command}")),
    }
}
