//! What an event may hold. Its kind is declared in the journal first, with
//! every fact and its type. No type takes free text, so content can only get
//! in where somebody declared a place for it.
use crate::{
    model::{Actor, Basis, Input, Kind, Role, There, Who},
    request::name,
    Json,
};
use serde_json::{json, value::RawValue, Map, Value};
use std::collections::{BTreeMap, BTreeSet, HashMap};

/// The type of one fact.
#[derive(Debug, PartialEq)]
enum Type {
    Name,
    Path,
    Git,
    Digest,
    Time,
    Number,
    Flag,
    Event,
    /// One of these words.
    Choice(BTreeSet<String>),
    List(Box<Type>),
    Map(Box<Type>, Box<Type>),
    Object(Facts),
    /// Something left out, and where it is kept instead.
    Elsewhere(String),
}

/// Facts by name, and whether each has to be there.
#[derive(Debug, PartialEq)]
pub(crate) struct Facts(BTreeMap<String, (Type, bool)>);

/// The other events that some facts name. Whoever has the rows looks for them.
pub(crate) type Named<'a> = Vec<&'a str>;

const DEEP: usize = 8;

fn word(what: &str, value: &str) -> Result<(), String> {
    let good = value.len() <= 64 && value.starts_with(|c: char| c.is_ascii_alphabetic())
        && value.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'));
    if good { Ok(()) } else { Err(format!("{what} needs up to 64 letters, digits, - and _, starting with a letter")) }
}

fn hex(value: &str, sizes: &[usize]) -> bool {
    sizes.contains(&value.len()) && value.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

/// A file within some folder that is never left, also not by the way of a
/// link's name. Without spaces, so that it is no sentence.
fn path(value: &str) -> bool {
    value.len() <= 4096 && !value.chars().any(|c| c.is_control() || c.is_whitespace())
        && value.split('/').all(|part| part.len() <= 255 && !matches!(part, "" | "." | ".."))
}

/// Equal types as equal text. A type that this itl does not know stays as it is.
pub(crate) fn one_form(value: &Value) -> Json { Json::from(&Type::read(value, 1).map_or_else(|_| value.clone(), |known| known.write())) }

/// UTC in one form, as in 2026-12-23T03:33:20.125Z, so that text sorts by time.
pub(crate) fn time(value: &str) -> bool {
    let form = value.len() == 24 && value.bytes().zip(*b"0000-00-00T00:00:00.000Z").all(|(b, form)| match form {
        b'0' => b.is_ascii_digit(),
        other => b == other,
    });
    if !form { return false; }
    let number = |from: usize, to: usize| value[from..to].parse::<u32>().unwrap_or(u32::MAX);
    let (year, month) = (number(0, 4), number(5, 7));
    let leap = year.is_multiple_of(4) && (!year.is_multiple_of(100) || year.is_multiple_of(400));
    let days = match month { 2 => 28 + u32::from(leap), 4 | 6 | 9 | 11 => 30, 1..=12 => 31, _ => 0 };
    (1..=days).contains(&number(8, 10)) && number(11, 13) < 24 && number(14, 16) < 60 && number(17, 19) < 60
}

impl Type {
    fn read(value: &Value, deep: usize) -> Result<Self, String> {
        if deep > DEEP { return Err(format!("types go at most {DEEP} levels deep")); }
        let inner = |value| Self::read(value, deep + 1).map(Box::new);
        match value {
            Value::String(simple) => Ok(match simple.as_str() {
                "name" => Self::Name,
                "path" => Self::Path,
                "git" => Self::Git,
                "digest" => Self::Digest,
                "time" => Self::Time,
                "number" => Self::Number,
                "flag" => Self::Flag,
                "event" => Self::Event,
                "redacted" => return Err("the type redacted waits for a redaction that can be relied on".into()),
                _ => return Err("this itl does not know the type".into()),
            }),
            Value::Array(words) => {
                if words.is_empty() { return Err("a choice needs words".into()); }
                let mut choices = BTreeSet::new();
                for value in words {
                    let word = value.as_str().unwrap_or_default();
                    name("a word of a choice", word)?;
                    if !choices.insert(word.to_owned()) { return Err("a choice needs different words".into()); }
                }
                Ok(Self::Choice(choices))
            }
            Value::Object(parts) if parts.contains_key("facts") || parts.contains_key("optional") => {
                let part = |name| match parts.get(name) {
                    None => Ok(Map::new()),
                    Some(Value::Object(facts)) => Ok(facts.clone()),
                    Some(_) => Err(format!("{name} needs a table")),
                };
                if parts.keys().any(|name| name != "facts" && name != "optional") { return Err("an object has only facts and optional".into()); }
                let (facts, optional) = (part("facts")?, part("optional")?);
                Facts::read(facts.iter().map(|(n, t)| (n, t.clone())), optional.iter().map(|(n, t)| (n, t.clone())), deep + 1).map(Self::Object)
            }
            Value::Object(parts) => match parts.iter().next() {
                Some((form, of)) if parts.len() == 1 => match (form.as_str(), of) {
                    ("list", of) => Ok(Self::List(inner(of)?)),
                    ("map", Value::Array(of)) if of.len() == 2 => {
                        let key = inner(&of[0])?;
                        if !matches!(*key, Self::Name | Self::Path | Self::Git | Self::Digest) {
                            return Err("a map goes from a name, path, git or digest".into());
                        }
                        Ok(Self::Map(key, inner(&of[1])?))
                    }
                    ("elsewhere", Value::String(what)) => word("what is kept elsewhere", what).map(|()| Self::Elsewhere(what.clone())),
                    _ => Err("this itl does not know the type".into()),
                },
                _ => Err("a type is a name, a list of words or a table with one entry".into()),
            },
            _ => Err("a type is a name, a list of words or a table with one entry".into()),
        }
    }

    fn write(&self) -> Value {
        match self {
            Self::Name => "name".into(),
            Self::Path => "path".into(),
            Self::Git => "git".into(),
            Self::Digest => "digest".into(),
            Self::Time => "time".into(),
            Self::Number => "number".into(),
            Self::Flag => "flag".into(),
            Self::Event => "event".into(),
            Self::Choice(words) => json!(words),
            Self::List(of) => json!({"list": of.write()}),
            Self::Map(key, of) => json!({"map": [key.write(), of.write()]}),
            Self::Object(Facts(all)) => {
                let part = |wanted: bool| all.iter().filter(|(_, (_, needed))| *needed == wanted)
                    .map(|(name, (kind, _))| (name.clone(), kind.write())).collect::<Map<_, _>>();
                let (facts, optional) = (part(true), part(false));
                let mut parts = Map::new();
                if !facts.is_empty() || optional.is_empty() { parts.insert("facts".into(), facts.into()); }
                if !optional.is_empty() { parts.insert("optional".into(), optional.into()); }
                parts.into()
            }
            Self::Elsewhere(what) => json!({"elsewhere": what}),
        }
    }

    /// Whether an event can be found by a fact of this type.
    fn finds(&self) -> bool {
        !matches!(self, Self::Flag | Self::List(_) | Self::Map(..) | Self::Object(_) | Self::Elsewhere(_))
    }

    fn check<'a>(&self, value: &'a Value, at: &str, named: &mut Named<'a>) -> Result<(), String> {
        let expected = |what: &str| Err(format!("{at} is not {what}"));
        let text = |good: &dyn Fn(&str) -> bool| value.as_str().is_some_and(good);
        match self {
            Self::Name if !text(&|text| name("", text).is_ok()) => expected("a name of 1 to 1024 ASCII characters without spaces"),
            Self::Path if !text(&path) => expected("a relative path without spaces that stays in its folder"),
            Self::Git if !text(&|text| hex(text, &[40, 64])) => expected("a Git object"),
            Self::Digest if !text(&|text| hex(text, &[64])) => expected("a SHA-256"),
            Self::Time if !text(&time) => expected("a time like 2026-12-23T03:33:20.125Z"),
            Self::Number if value.as_i64().is_none() => expected("a whole number"),
            Self::Flag if !value.is_boolean() => expected("true or false"),
            Self::Choice(words) if !text(&|text| words.contains(text)) => expected("one of its words"),
            Self::Event => {
                if Input::read(value).and_then(|input| input.check()).is_err() { return expected("an event"); }
                named.extend(value.as_str());
                Ok(())
            }
            Self::List(of) => {
                let Value::Array(values) = value else { return expected("a list") };
                values.iter().enumerate().try_for_each(|(i, value)| of.check(value, &format!("{at}[{i}]"), named))
            }
            Self::Map(key, of) => {
                let Value::Object(values) = value else { return expected("a map") };
                for (i, (name, value)) in values.iter().enumerate() {
                    // Its keys are facts too, so a message does not repeat them.
                    key.check(&Value::String(name.clone()), &format!("key {i} of {at}"), &mut Vec::new())?;
                    of.check(value, &format!("value {i} of {at}"), named)?;
                }
                Ok(())
            }
            Self::Object(facts) => {
                let Value::Object(values) = value else { return expected("an object") };
                facts.check(values, at, named)
            }
            Self::Elsewhere(_) => {
                let Value::Object(place) = value else { return expected("a place, as in {\"in\": \"ledger\", \"id\": \"...\"}") };
                let good = place.contains_key("in") && place.iter().all(|(part, value)| {
                    matches!(part.as_str(), "in" | "id") && value.as_str().is_some_and(|value| name("", value).is_ok())
                });
                if good { Ok(()) } else { expected("a place, as in {\"in\": \"ledger\", \"id\": \"...\"}") }
            }
            _ => Ok(()),
        }
    }
}

impl Facts {
    fn read<'a>(
        facts: impl Iterator<Item = (&'a String, Value)>, optional: impl Iterator<Item = (&'a String, Value)>, deep: usize,
    ) -> Result<Self, String> {
        let mut all = BTreeMap::new();
        for ((name, value), needed) in facts.map(|fact| (fact, true)).chain(optional.map(|fact| (fact, false))) {
            word("a fact's name", name)?;
            let kind = Type::read(&value, deep).map_err(|why| format!("{name}: {why}"))?;
            if all.insert(name.clone(), (kind, needed)).is_some() { return Err(format!("{name} is declared twice")); }
        }
        Ok(Self(all))
    }

    /// Every fact is declared and has its type, and none is missing. The
    /// events that they name are returned, since only a journal knows those.
    pub fn check<'a>(&self, values: &'a Map<String, Value>, at: &str, named: &mut Named<'a>) -> Result<(), String> {
        if let Some(missing) = self.0.iter().find(|(name, (_, needed))| *needed && !values.contains_key(*name)) {
            return Err(format!("{at}.{} is missing", missing.0));
        }
        for (name, value) in values {
            let Some((kind, _)) = self.0.get(name) else {
                // What was never declared could be anything, also as a name.
                let name = if word("", name).is_ok() { format!("{at}.{name}") } else { format!("a fact in {at}") };
                return Err(format!("{name} is not declared"));
            };
            kind.check(value, &format!("{at}.{name}"), named)?;
        }
        Ok(())
    }
}

impl Kind {
    /// Whether both allow the same. The sentence for people may change.
    pub fn allows_like(&self, other: &Self) -> bool {
        // Before canonical spelling, choices could be recorded in any
        // order. Only compare parsed types when both are understood.
        self.role == other.role && self.keys == other.keys && self.latest == other.latest
            && ((self.facts == other.facts && self.optional == other.optional)
                || matches!((self.types(), other.types()), (Ok(a), Ok(b)) if a == b))
    }

    /// Its facts and their types, unless this version of itl cannot check them.
    pub(crate) fn types(&self) -> Result<Facts, String> {
        if let Role::Later(_) = self.role { return Err("this itl knows only the roles input, decision and outcome".into()); }
        fn all(facts: &BTreeMap<String, Json>) -> impl Iterator<Item = (&String, Value)> { facts.iter().map(|(name, kind)| (name, kind.value())) }
        Facts::read(all(&self.facts), all(&self.optional), 1)
    }

    /// Whether it can be declared.
    pub(crate) fn check(&self) -> Result<(), String> {
        name("kind", &self.kind)?;
        if self.version == 0 { return Err("versions start at 1".into()); }
        if self.says.as_ref().is_some_and(|says| says.is_empty() || says.len() > 300 || says.chars().any(char::is_control)) {
            return Err("says needs one sentence of up to 300 bytes".into());
        }
        let types = self.types()?;
        for (key, fact) in &self.keys {
            word("a key", key)?;
            if BUILT_IN.contains(&key.as_str()) { return Err(format!("every event can be found by its {key} already")); }
            match types.0.get(fact) {
                Some((kind, _)) if kind.finds() => {}
                Some(_) => return Err(format!("the key {key} needs a fact with a single value")),
                None => return Err(format!("the key {key} names no declared fact")),
            }
        }
        Ok(())
    }

    /// Whether an event can have this value of a key, or none if it has no such key.
    pub(crate) fn finds(&self, key: &str, value: &str) -> Option<Result<(), String>> {
        let fact = self.keys.get(key)?;
        let kind = self.facts.get(fact).or_else(|| self.optional.get(fact)).map(|kind| Type::read(&kind.value(), 1));
        // Keep the ordinary name check for a type this itl cannot interpret.
        let Some(Ok(kind)) = kind else { return Some(name("the value of a key", value)) };
        let good = match kind {
            // The one way to write a number.
            Type::Number => value.parse::<i64>().is_ok_and(|number| number.to_string() == value).then_some(()).ok_or("a whole number".to_owned()),
            kind => kind.check(&Value::String(value.to_owned()), "", &mut Vec::new()).map_err(|why| why.trim_start_matches(" is not ").to_owned()),
        };
        Some(good.map_err(|what| format!("{key} of {} is {what}, and nothing else can be found", self.kind)))
    }

    /// The names to find an event by, with the values that its facts have.
    pub(crate) fn found_by(&self, data: &Json) -> Result<Vec<(&str, String)>, String> {
        if self.keys.is_empty() { return Ok(vec![]); }
        // Look at the outermost level only. Declared names need no escapes.
        let facts: HashMap<&str, &RawValue> = serde_json::from_str(data.text()).map_err(|e| e.to_string())?;
        self.keys.iter().filter_map(|(key, fact)| Some((key.as_str(), facts.get(fact.as_str())?.get()))).filter_map(|(key, text)| {
            match text.as_bytes()[0] {
                b'"' => Some(serde_json::from_str(text).map(|text| (key, text)).map_err(|e| e.to_string())),
                b'-' | b'0'..=b'9' => Some(Ok((key, text.to_owned()))),
                // An event of another journal is found by its ID too.
                b'{' => Some(serde_json::from_str::<There>(text).map(|there| (key, there.id)).map_err(|e| e.to_string())),
                _ => None,
            }
        }).collect()
    }
}

/// Names that every event can be found by, whatever its kind.
pub(crate) const BUILT_IN: [&str; 4] = ["kind", "item", "input", "actor"];

impl Actor {
    pub(crate) fn check(&self) -> Result<(), String> {
        let Self { kind, client, id, known } = self;
        let good = match kind {
            // Without the client's name nobody can find what the session did.
            Who::Agent => id.is_some() && known.is_some() && (client.is_some() || *known != Some(Basis::Session)),
            Who::Service => id.is_some() && known.is_some() && client.is_none(),
            Who::Person => id.is_none() && known.is_some() && client.is_none(),
            Who::Unknown => id.is_none() && known.is_none() && client.is_none(),
            Who::Later(_) => false,
        };
        if !good || matches!(known, Some(Basis::Later(_))) {
            return Err("an agent has id and known, and client if known is session. A service has id and known, \
                        a person only known, and unknown nothing else. known is session, terminal, process or stated".into());
        }
        client.iter().try_for_each(|client| name("client", client))?;
        id.iter().try_for_each(|id| name("an actor's id", id))
    }
}

impl Input {
    pub(crate) fn check(&self) -> Result<(), String> {
        match self {
            Self::Here(id) => name("an input", id),
            Self::There(there) => name("another journal", &there.journal).and_then(|()| name("an input", &there.id)),
        }
    }
}

/// The IDs that belong to this journal.
pub(crate) fn here(inputs: &[Input]) -> impl Iterator<Item = &str> {
    inputs.iter().filter_map(|input| match input { Input::Here(id) => Some(id.as_str()), Input::There(_) => None })
}

/// Sort, and keep each once, so that equal causes are equal text.
pub(crate) fn in_order(inputs: Vec<Input>) -> Vec<Input> { inputs.into_iter().collect::<BTreeSet<_>>().into_iter().collect() }
