//! V1 has no free-text fields. Provider-specific data stays at the boundary.
use serde::{de, Deserialize, Deserializer, Serialize, Serializer};
use std::{fmt, str::FromStr};

/// Scoped to a single repository stream. Producers reuse the ID on retry.
/// Session, invocation and contribution IDs are their opening record IDs.
#[derive(Clone, Copy, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct Id(pub u128);

impl Id {
    // Every record carries one to three IDs and every command replays the
    // whole journal, so neither direction of the codec allocates.
    fn digits(self) -> [u8; 32] {
        let mut text = [0; 32];
        let mut rest = self.0;
        for digit in text.iter_mut().rev() {
            *digit = b"0123456789abcdef"[(rest & 15) as usize];
            rest >>= 4;
        }
        text
    }
}

impl fmt::Display for Id {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(std::str::from_utf8(&self.digits()).map_err(|_| fmt::Error)?)
    }
}

impl From<Id> for String {
    fn from(id: Id) -> Self { id.to_string() }
}

impl Serialize for Id {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let text = self.digits();
        serializer.serialize_str(std::str::from_utf8(&text).map_err(serde::ser::Error::custom)?)
    }
}

impl<'de> Deserialize<'de> for Id {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct Text;

        impl de::Visitor<'_> for Text {
            type Value = Id;

            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str("a string") }

            fn visit_str<E: de::Error>(self, raw: &str) -> Result<Id, E> {
                raw.parse().map_err(E::custom)
            }
        }
        deserializer.deserialize_str(Text)
    }
}

impl FromStr for Id {
    type Err = &'static str;

    fn from_str(raw: &str) -> Result<Self, Self::Err> {
        if raw.len() != 32 || !lower_hex(raw) {
            return Err("expected a 32-digit lowercase ID");
        }
        u128::from_str_radix(raw, 16).map(Id).map_err(|_| "invalid ID")
    }
}

impl TryFrom<String> for Id {
    type Error = &'static str;
    fn try_from(raw: String) -> Result<Self, Self::Error> { raw.parse() }
}

fn lower_hex(raw: &str) -> bool {
    raw.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

/// Full Git object name. The width identifies SHA-1 or SHA-256.
#[derive(Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize, Deserialize)]
#[serde(try_from = "String")]
pub struct Oid(String);

impl TryFrom<String> for Oid {
    type Error = &'static str;
    fn try_from(raw: String) -> Result<Self, Self::Error> {
        if matches!(raw.len(), 40 | 64) && lower_hex(&raw) {
            Ok(Self(raw))
        } else {
            Err("expected a full lowercase Git object ID")
        }
    }
}

impl fmt::Display for Oid {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str(&self.0) }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub enum Source { Git, Jj, Harness, Operator, Extension }

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub enum Client { Codex, Claude, Other }

/// A logical participant may be reused across sessions and client launches.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Agent {
    pub id: Id,
    pub client: Client,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub enum Outcome { Exit(i32), Signal(i32), LaunchFailed }

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub enum Fact {
    Observed { commit: Oid, parents: Vec<Oid> },
    Session { agent: Agent },
    Started {
        session: Id,
        /// Unix milliseconds as reported by the observer. Never orders events.
        at_ms: u64,
        base: Option<Oid>,
        /// SHA-256 of an explicitly selected file, if any.
        instructions: Option<[u8; 32]>,
    },
    Finished { invocation: Id, outcome: Outcome },
    Linked { session: Id, commit: Oid },
    Withdrawn { assertion: Id },
    Gap { invocation: Id },
    /// Preserve a reference even when the application that understands it is absent.
    Extension { topic: u32, cause: Id, sha256: [u8; 32] },
}

/// A place in compact JSON, for [Record::read]. Each step moves past what it took or takes nothing.
struct Cursor<'a> {
    json: &'a [u8],
    at: usize,
}

impl Cursor<'_> {
    fn literal(&mut self, expected: &[u8]) -> Option<()> {
        self.json.get(self.at..)?.starts_with(expected).then(|| self.at += expected.len())
    }

    fn name<T: Copy>(&mut self, names: &[(&[u8], T)]) -> Option<T> {
        names.iter().find_map(|(name, value)| self.literal(name).map(|()| *value))
    }

    fn unsigned(&mut self) -> Option<u64> {
        let start = self.at;
        let mut n = 0u64;
        while let Some(digit) = self.json.get(self.at).map(|b| b.wrapping_sub(b'0')).filter(|d| *d < 10) {
            n = n.checked_mul(10)?.checked_add(digit.into())?;
            self.at += 1;
        }
        (self.at > start).then_some(n)
    }

    fn signed(&mut self) -> Option<i32> {
        if self.literal(b"-").is_some() {
            0i32.checked_sub_unsigned(u32::try_from(self.unsigned()?).ok()?)
        } else {
            i32::try_from(self.unsigned()?).ok()
        }
    }

    fn id(&mut self) -> Option<Id> {
        self.literal(b"\"")?;
        // An ID's digits are as good as random: no step here depends on which digit it is.
        let (mut n, mut hex) = (0u128, true);
        for &digit in self.json.get(self.at..self.at + 32)? {
            let (number, letter) = (digit.wrapping_sub(b'0'), digit.wrapping_sub(b'a'));
            hex &= (number < 10) | (letter < 6);
            n = n << 4 | u128::from(if number < 10 { number } else { letter.wrapping_add(10) });
        }
        self.at += 32;
        self.literal(b"\"").filter(|()| hex).map(|()| Id(n))
    }

    fn oid(&mut self) -> Option<Oid> {
        self.literal(b"\"")?;
        let rest = &self.json[self.at..];
        let name = std::str::from_utf8(&rest[..rest.iter().position(|b| *b == b'"')?]).ok()?;
        self.at += name.len() + 1;
        Oid::try_from(name.to_owned()).ok()
    }

    /// A digest as the encoder writes a byte array: thirty-two numbers.
    fn digest(&mut self) -> Option<[u8; 32]> {
        let mut digest = [0; 32];
        self.literal(b"[")?;
        for (i, byte) in digest.iter_mut().enumerate() {
            if i > 0 {
                self.literal(b",")?;
            }
            *byte = u8::try_from(self.unsigned()?).ok()?;
        }
        self.literal(b"]").map(|()| digest)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub version: u16,
    pub id: Id,
    pub source: Source,
    pub fact: Fact,
}

impl Record {
    pub fn new(id: Id, source: Source, fact: Fact) -> Self {
        Self { version: 1, id, source, fact }
    }

    /// One record from the front of the compact JSON `Serialize` writes for it, and how many
    /// bytes it took: the journal's faster way through a history
    /// ([`itl_engine::Rule::read_input`]). It reads by position, each field's name where the
    /// encoder puts it, and returns `None` for anything else, which the general decoder then
    /// judges. It does not check how a number is spelled: whoever takes a record from here
    /// must find that the record encodes to the bytes read, as the journal does. Every commit
    /// ID goes through the decoder's own check, so no record comes out that the decoder refuses.
    pub fn read(json: &[u8]) -> Option<(Self, usize)> {
        let mut text = Cursor { json, at: 0 };
        text.literal(b"{\"version\":")?;
        let version = u16::try_from(text.unsigned()?).ok()?;
        text.literal(b",\"id\":")?;
        let id = text.id()?;
        text.literal(b",\"source\":\"")?;
        let source = text.name(&[
            (b"Extension\"", Source::Extension), (b"Harness\"", Source::Harness), (b"Git\"", Source::Git),
            (b"Jj\"", Source::Jj), (b"Operator\"", Source::Operator),
        ])?;
        text.literal(b",\"fact\":{\"")?;
        // The commonest first: a step is one start, one end and several extensions.
        let fact = if text.literal(b"Extension\":{\"topic\":").is_some() {
            let topic = u32::try_from(text.unsigned()?).ok()?;
            text.literal(b",\"cause\":")?;
            let cause = text.id()?;
            text.literal(b",\"sha256\":")?;
            Fact::Extension { topic, cause, sha256: text.digest()? }
        } else if text.literal(b"Started\":{\"session\":").is_some() {
            let session = text.id()?;
            text.literal(b",\"at_ms\":")?;
            let at_ms = text.unsigned()?;
            text.literal(b",\"base\":")?;
            let base = if text.literal(b"null").is_some() { None } else { Some(text.oid()?) };
            text.literal(b",\"instructions\":")?;
            let instructions = if text.literal(b"null").is_some() { None } else { Some(text.digest()?) };
            Fact::Started { session, at_ms, base, instructions }
        } else if text.literal(b"Finished\":{\"invocation\":").is_some() {
            let invocation = text.id()?;
            text.literal(b",\"outcome\":")?;
            let outcome = if text.literal(b"\"LaunchFailed\"").is_some() {
                Outcome::LaunchFailed
            } else {
                let kind = text.name(&[
                    (b"{\"Exit\":", Outcome::Exit as fn(i32) -> Outcome), (b"{\"Signal\":", Outcome::Signal),
                ])?;
                let code = text.signed()?;
                text.literal(b"}")?;
                kind(code)
            };
            Fact::Finished { invocation, outcome }
        } else if text.literal(b"Observed\":{\"commit\":").is_some() {
            let commit = text.oid()?;
            text.literal(b",\"parents\":[")?;
            let mut parents = Vec::new();
            while text.literal(b"]").is_none() {
                if !parents.is_empty() {
                    text.literal(b",")?;
                }
                parents.push(text.oid()?);
            }
            Fact::Observed { commit, parents }
        } else if text.literal(b"Linked\":{\"session\":").is_some() {
            let session = text.id()?;
            text.literal(b",\"commit\":")?;
            Fact::Linked { session, commit: text.oid()? }
        } else if text.literal(b"Session\":{\"agent\":{\"id\":").is_some() {
            let id = text.id()?;
            text.literal(b",\"client\":\"")?;
            let client = text.name(&[
                (b"Codex\"", Client::Codex), (b"Claude\"", Client::Claude), (b"Other\"", Client::Other),
            ])?;
            text.literal(b"}")?;
            Fact::Session { agent: Agent { id, client } }
        } else if text.literal(b"Withdrawn\":{\"assertion\":").is_some() {
            Fact::Withdrawn { assertion: text.id()? }
        } else if text.literal(b"Gap\":{\"invocation\":").is_some() {
            Fact::Gap { invocation: text.id()? }
        } else {
            return None;
        };
        text.literal(b"}}}")?;
        Some((Self { version, id, source, fact }, text.at))
    }

    pub(crate) fn valid(&self) -> bool {
        if self.version != 1 {
            return false;
        }
        match (&self.fact, self.source) {
            (Fact::Observed { commit, parents }, Source::Git | Source::Jj) => {
                parents.iter().all(|p| p != commit && p.0.len() == commit.0.len())
            }
            (Fact::Session { .. } | Fact::Started { .. } | Fact::Finished { .. }
                | Fact::Gap { .. }, Source::Harness)
            | (Fact::Linked { .. } | Fact::Withdrawn { .. }, Source::Operator | Source::Harness)
            | (Fact::Extension { .. }, Source::Extension) => true,
            _ => false,
        }
    }
}
