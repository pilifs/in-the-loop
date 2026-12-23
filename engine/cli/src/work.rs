//! Work that every checkout of a repository shares. Each command prints JSON,
//! and none goes on as if a change was recorded when it was not.
use super::{events::check_integers, Result};
use itl_local::{fresh, work::{verify, Applied, Shared, Start, Trouble}};
use itl_work::{Failed, Fault, Filter, Request, State};
use serde_json::{json, Map, Value};
use std::{env, io::{self, Read, Write}, path::Path, time::{SystemTime, UNIX_EPOCH}};

const HELP: &str = r#"itl work  ·  events, work and commands shared by every checkout of this repository

  Start
    itl work init                       Create this repository's journal, or find it
        --take-over                     Use the journal of the repository this one was copied from
        --separate                      Start an empty journal for this copy instead

  Change   Prints {"request", "head", "repeated", "replies"}. A reply's "changed" is false if it was already so.
    itl work apply                      Read one JSON request from stdin. Make all its changes or none
    itl work claim CONSUMER --seconds N Take the oldest due work. "work" is empty if there is none
        [--limit N | --event ID | --group KEY]
                                        --group also takes all due work with the same kind, item or declared key value
    itl work renew CONSUMER EVENT... --claim ID --seconds N
    itl work settle CONSUMER EVENT --claim ID --outcome done|retry|blocked|waiting [--after SECONDS] [--detail JSON]
    itl work release CONSUMER EVENT --claim ID
                                        Give back work without counting a try
    itl work retry CONSUMER EVENT [--leased] [--detail JSON]
                                        Make unfinished work due now. --leased also takes it from its worker
    itl work pause | activate           Stop or allow new claims. Work claimed before a pause cannot finish as done
        --id ID                         Repeat a change after exit 7 with the same ID, and it happens once
        --by NAME                       Say who asks, for people who read the history

  Look
    itl work show EVENT                 One event, with its answer if it is a command, and each consumer's progress
    itl work show --item ITEM           The selected command, its generation and the latest event of an item
    itl work show --name NAME           A named value and its generation
    itl work list [--consumer NAME [--state STATE]] [--kind K] [--item I] [--key NAME=VALUE]
        [--command-state STATE]
                                        Events in recorded order. All conditions must hold. Use one value per key
    itl work list --items [PREFIX]      Items by name
        [--after SEQ_OR_ITEM] [--limit N]
                                        Continue from "after" in the last page. 50 at a time without --limit
    itl work status                     The head, whether work is paused, and how far each consumer is

  Keep
    itl work audit                      Reread the whole history and compare everything derived from it
    itl work backup DIRECTORY           Copy the journal into a private folder and check the copy
    itl work verify BACKUP              Check a backup. Compare its head with one you kept
    itl work restore BACKUP             Bring a backup back where no journal exists. It starts paused

  A request   {"id": "...", "expect": HEAD, "changes": [CHANGE, ...]}   Only "id" and "changes" are required
    {"record": {"id", "kind", "item", "data", "keys": {}, "latest", "generation", "consumers": [NAME, {"name", "after"}]}}
    {"issue": {"id", "kind", "item", "data", "keys": {}, "consumers": [], "expect": GENERATION, "select": true}}
    {"answer": {"command", "state", "answer", "from": [STATE, ...]}}     The state "completed" is final
    {"claim": {"consumer", "seconds", "limit", "event", "group"}}        The request's ID names the claim
    {"renew": {"consumer", "events": [], "claim", "seconds"}}
    {"settle": {"consumer", "event", "claim", "outcome", "after", "detail"}}
    {"release": {"consumer", "event", "claim"}}      {"retry": {"consumer", "event", "leased", "detail"}}
    {"cover": {"consumer", "event", "detail"}}       {"put": {"name", "value", "expect": GENERATION}}
    {"pause": {}}      {"activate": {}}

  Exit codes
    0  Done                                          5  This ID already means something else. Never retry
    2  Wrong usage, or storage that needs a person   6  Refused, with the reason first. Read the present again
    3  Invalid input                                 7  Not recorded, or unknown. Repeat with the same ID"#;

/// What went wrong, as the exit code tells it.
#[derive(Debug)]
pub struct Failure { pub code: i32, text: String }

impl std::fmt::Display for Failure {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { f.write_str(&self.text) }
}

impl std::error::Error for Failure {}

fn fail<T>(code: i32, text: impl Into<String>) -> Result<T> { Err(Failure { code, text: text.into() }.into()) }

fn usage<T>(text: impl std::fmt::Display) -> Result<T> { fail(2, format!("{text}. See itl work --help")) }

fn trouble(trouble: Trouble) -> Failure {
    let code = match trouble { Trouble::Busy | Trouble::Io(_) => 7, Trouble::Setup(_) | Trouble::Rows(_) | Trouble::Journal(_) => 2 };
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

    fn json(&self, name: &str) -> Result<Option<Value>> {
        let Some(text) = self.get(name) else { return Ok(None) };
        match serde_json::from_str(text).map_err(|e| e.to_string()).and_then(|value| check_integers(text.as_bytes()).map_err(|e| e.to_string()).map(|()| value)) {
            Ok(value) => Ok(Some(value)),
            Err(e) => fail(3, format!("{name} needs JSON: {e}")),
        }
    }
}

fn now() -> u64 { SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |time| time.as_millis() as u64) }

fn shared() -> Result<Shared> { Ok(Shared::find(&env::current_dir()?).map_err(trouble)?) }

fn print(value: &impl serde::Serialize) -> Result<()> {
    let mut text = serde_json::to_vec(value)?;
    text.push(b'\n');
    Ok(io::stdout().write_all(&text)?)
}

fn warn(warning: Option<String>) {
    if let Some(warning) = warning { eprintln!("itl: warning: {warning}"); }
}

fn apply(request: &Request) -> Result<()> {
    let shared = shared()?;
    // Say which ID to repeat, since the caller may not have chosen it.
    let again = |failure: Failure| match failure.code {
        7 => Failure { text: format!("{}. Repeat with --id {}", failure.text, request.id), ..failure },
        _ => failure,
    };
    let Applied { replies, repeated, head, warning } = shared.apply_with_clock(request, now).map_err(|failed| again(refused(failed)))?;
    warn(warning);
    print(&json!({"request": request.id, "head": head, "repeated": repeated, "replies": replies}))
        .map_err(|e| again(Failure { code: 7, text: format!("recorded, but the reply was lost: {e}") }).into())
}

/// Send one change that was given as command-line options.
fn change(name: &str, args: &Args, body: Value) -> Result<()> {
    let id = match args.get("--id") { Some(id) => id.to_owned(), None => fresh()?.to_string() };
    let mut change = Map::new();
    change.insert(name.into(), body);
    match serde_json::from_value(json!({"id": id, "by": args.get("--by"), "changes": [change]})) {
        Ok(request) => apply(&request),
        Err(e) => fail(3, e.to_string()),
    }
}

/// Put the options that were given into a change.
fn with(mut body: Value, more: [(&str, Option<Value>); 3]) -> Value {
    for (name, value) in more { if let Some(value) = value { body[name] = value; } }
    body
}

fn state(name: &str) -> Result<State> {
    match serde_json::from_value(name.into()) {
        Ok(state) => Ok(state),
        Err(_) => usage("a state is pending, leased, retry, blocked, waiting or done"),
    }
}

fn list(args: &Args) -> Result<()> {
    let limit = args.number("--limit")?.unwrap_or(50);
    if let (Some(_), [] | [_]) = (args.get("--items"), args.words.as_slice()) {
        if args.options.iter().any(|(name, _)| !matches!(*name, "--items" | "--after" | "--limit")) { return usage("--items takes a prefix, --after and --limit"); }
        let (prefix, after) = (args.words.first().unwrap_or(&""), args.get("--after").unwrap_or(""));
        return look(|draft, _| {
            let items = draft.items(prefix, after, limit)?;
            let after = items.last().filter(|_| items.len() == limit).map(|item| item.item.clone());
            Ok(json!({"items": items, "after": after}))
        });
    }
    if !args.words.is_empty() { return usage("list takes only options"); }
    let mut filter = Filter {
        consumer: args.get("--consumer").map(str::to_owned), state: args.get("--state").map(state).transpose()?,
        commands: args.get("--command-state").map(str::to_owned).into_iter().collect(), after: args.number("--after")?.unwrap_or(0), limit, ..Filter::default()
    };
    if filter.state.is_some() && filter.consumer.is_none() { return usage("--state needs --consumer"); }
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
    look(|draft, _| {
        let events = draft.list(&filter)?;
        let after = events.last().filter(|_| events.len() == limit).map(|event| event.seq);
        Ok(json!({"events": events, "after": after}))
    })
}

type Present<'a> = itl_work::Draft<&'a itl_local::work::View>;

fn look(ask: impl Fn(&Present, &itl_local::work::View) -> std::result::Result<Value, Fault<Trouble>>) -> Result<()> {
    let (answer, warning) = shared()?.read(ask).map_err(refused)?;
    warn(warning);
    print(&answer)
}

fn unknown<T>(what: &str, name: &str) -> std::result::Result<T, Fault<Trouble>> {
    Err(Fault::Refused(itl_work::Reason::Unknown, format!("no {what} {name}")))
}

fn stdin() -> Result<Request> {
    const MAX: u64 = 8 * 1024 * 1024;
    let mut bytes = Vec::new();
    io::stdin().take(MAX + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX { return fail(3, "a request holds at most 8 MiB"); }
    let request = serde_json::from_slice(&bytes).map_err(|e| Failure { code: 3, text: e.to_string() })?;
    check_integers(&bytes).map_err(|e| Failure { code: 3, text: e.to_string() })?;
    Ok(request)
}

pub fn run(args: &[&str]) -> Result<()> {
    let (command, rest) = match args { [] | ["--help" | "-h" | "help", ..] => ("", &[][..]), [command, rest @ ..] => (*command, rest) };
    if command.is_empty() || rest.contains(&"--help") || rest.first() == Some(&"-h") {
        return Ok(writeln!(io::stdout(), "{HELP}")?);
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
        "apply" => {
            if !rest.is_empty() { return usage("apply reads its request from stdin"); }
            apply(&stdin()?)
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
            let [consumer, events @ ..] = &args.words[..] else { return usage("renew needs a consumer and events") };
            args.need("--seconds")?;
            change("renew", &args, json!({"consumer": consumer, "events": events, "claim": args.need("--claim")?, "seconds": args.number::<f64>("--seconds")?}))
        }
        "settle" => {
            let args = parse(&["--claim", "--outcome", "--after", "--detail", "--id", "--by"], &[])?;
            let [consumer, event] = args.words[..] else { return usage("settle needs a consumer and an event") };
            let body = json!({"consumer": consumer, "event": event, "claim": args.need("--claim")?, "outcome": args.need("--outcome")?});
            change("settle", &args, with(body, [("after", args.number::<f64>("--after")?.map(Value::from)), ("detail", args.json("--detail")?), ("", None)]))
        }
        "release" => {
            let args = parse(&["--claim", "--id", "--by"], &[])?;
            let [consumer, event] = args.words[..] else { return usage("release needs a consumer and an event") };
            change("release", &args, json!({"consumer": consumer, "event": event, "claim": args.need("--claim")?}))
        }
        "retry" => {
            let args = parse(&["--detail", "--id", "--by"], &["--leased"])?;
            let [consumer, event] = args.words[..] else { return usage("retry needs a consumer and an event") };
            let body = json!({"consumer": consumer, "event": event, "leased": args.get("--leased").is_some()});
            change("retry", &args, with(body, [("detail", args.json("--detail")?), ("", None), ("", None)]))
        }
        "pause" | "activate" => {
            let args = parse(&["--id", "--by"], &[])?;
            if !args.words.is_empty() { return usage(format!("{command} takes only options")); }
            change(command, &args, json!({}))
        }
        "show" => {
            let args = parse(&["--item", "--name"], &[])?;
            match (args.words.as_slice(), args.options.as_slice()) {
                ([id], []) => look(|draft, _| match draft.show(id)? { Some(shown) => Ok(json!(shown)), None => unknown("event", id) }),
                ([], [("--item", item)]) => look(|draft, _| Ok(json!(draft.item(item)?))),
                ([], [("--name", name)]) => look(|draft, _| {
                    let (generation, value) = draft.named(name)?;
                    Ok(json!({"name": name, "generation": generation, "value": value}))
                }),
                _ => usage("show needs an event, --item or --name"),
            }
        }
        "list" => list(&parse(&["--consumer", "--state", "--kind", "--item", "--key", "--command-state", "--after", "--limit"], &["--items"])?),
        "status" => {
            if !rest.is_empty() { return usage("status takes nothing"); }
            look(|draft, view| {
                let consumers = draft.consumers()?.iter().map(|name| draft.progress(name)).collect::<std::result::Result<Vec<_>, _>>()?;
                let (paused, generation) = draft.mode()?;
                Ok(json!({"head": view.head(), "requests": view.count(), "events": draft.count()?, "paused": paused, "generation": generation, "consumers": consumers}))
            })
        }
        "audit" => {
            if !rest.is_empty() { return usage("audit takes nothing"); }
            print(&shared()?.audit().map_err(trouble)?)
        }
        "backup" | "verify" | "restore" => {
            let [path] = rest else { return usage(format!("{command} needs one folder")) };
            let path = Path::new(path);
            match command {
                "backup" => print(&shared()?.backup(path).map_err(trouble)?),
                "verify" => print(&verify(path).map_err(trouble)?),
                _ => {
                    let (shared, audited) = Shared::restore(&here()?, path, now()).map_err(trouble)?;
                    print(&json!({"id": shared.id(), "path": shared.path().to_string_lossy(), "paused": true, "restored": audited}))
                }
            }
        }
        _ => usage(format!("unknown command {command}")),
    }
}
