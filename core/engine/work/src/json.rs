//! One spelling per JSON value, kept as text.
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use serde_json::{value::{to_raw_value, RawValue}, Value};

/// Recorded data. Object keys are sorted and there is no spacing, so equal
/// values have equal text. Reading it back never parses the inside.
#[derive(Clone)]
pub struct Json(Box<RawValue>);

impl Json {
    /// Keep the fields of a type in the order they are declared.
    pub fn of(value: &impl Serialize) -> Self { Self(to_raw_value(value).expect("recorded types always encode")) }

    /// Stands for data that an answer leaves out. Data itself is always an object.
    pub(crate) fn nothing() -> Self { Self::of(&()) }

    pub(crate) fn is_nothing(&self) -> bool { self.text() == "null" }

    pub fn text(&self) -> &str { self.0.get() }

    pub fn value(&self) -> Value {
        serde_json::from_str(self.text()).expect("recorded text is JSON")
    }
}

impl From<&Value> for Json {
    fn from(value: &Value) -> Self { Self::of(value) }
}

impl PartialEq for Json {
    fn eq(&self, other: &Self) -> bool { self.text() == other.text() }
}

impl std::fmt::Debug for Json {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { f.write_str(self.text()) }
}

impl Serialize for Json {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> { self.0.serialize(s) }
}

impl<'de> Deserialize<'de> for Json {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> { Box::deserialize(d).map(Self) }
}

/// 128 bits name a value among this repository's own records. The parts must
/// not contain a line break, which holds for names and for encoded JSON.
pub(crate) fn digest(parts: &[&str]) -> String {
    itl_engine::sha256(parts.join("\n").as_bytes())[..16].iter().map(|b| format!("{b:02x}")).collect()
}
