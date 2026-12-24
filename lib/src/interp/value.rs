//! Values and heap objects of the interpreter.

use std::collections::BTreeMap;

use crate::classfile::Type;

/// A reference to a heap object: an index into [`Heap`](super::Heap).
pub type Ref = u32;

/// A JVM value on the operand stack or in a local variable. Booleans, bytes, chars and shorts are ints.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Value {
    Int(i32),
    Long(i64),
    Float(f32),
    Double(f64),
    Null,
    Ref(Ref),
}

/// Java decimal floating-point literals (including the optional precision suffix), rounded
/// directly to the requested IEEE width. Hexadecimal syntax has a separate JVM grammar.
pub(crate) fn decimal_float(text: &str, double: bool) -> Option<Value> {
    let text = text.trim_matches(|c: char| c <= ' ');
    let number = text.strip_suffix(['f', 'F', 'd', 'D']).unwrap_or(text);
    // Rust also accepts non-Java spellings of infinity and NaN. Only its decimal-number
    // parser is shared with Java here; in particular a suffix cannot turn a word into a number.
    if !number.bytes().all(|b| b.is_ascii_digit() || matches!(b, b'.' | b'e' | b'E' | b'+' | b'-')) {
        return None;
    }
    if double { number.parse::<f64>().ok().map(Value::Double) }
    else { number.parse::<f32>().ok().map(Value::Float) }
}

impl Value {
    pub fn as_int(self) -> i32 {
        match self {
            Value::Int(v) => v,
            other => panic!("expected int, found {other:?}"),
        }
    }

    pub fn as_long(self) -> i64 {
        match self {
            Value::Long(v) => v,
            other => panic!("expected long, found {other:?}"),
        }
    }

    pub fn as_float(self) -> f32 {
        match self {
            Value::Float(v) => v,
            other => panic!("expected float, found {other:?}"),
        }
    }

    pub fn as_double(self) -> f64 {
        match self {
            Value::Double(v) => v,
            other => panic!("expected double, found {other:?}"),
        }
    }

    pub fn as_ref(self) -> Option<Ref> {
        match self {
            Value::Ref(r) => Some(r),
            Value::Null => None,
            other => panic!("expected reference, found {other:?}"),
        }
    }

    pub fn is_wide(self) -> bool {
        matches!(self, Value::Long(_) | Value::Double(_))
    }

    /// The default value of a field or array element of this type.
    pub fn default_for(t: &Type) -> Value {
        match t {
            Type::Long => Value::Long(0),
            Type::Float => Value::Float(0.0),
            Type::Double => Value::Double(0.0),
            Type::Object(_) | Type::Array(_) => Value::Null,
            _ => Value::Int(0),
        }
    }

    pub fn bool(b: bool) -> Value {
        Value::Int(b as i32)
    }
}

/// The state inherited from a JDK superclass that has no bytecode in the interpreter: `Enum`'s name and ordinal,
/// `Throwable`'s message and cause.
#[derive(Debug, Clone, PartialEq)]
pub enum Base {
    Object,
    /// `text` is the `String` object the constructor was given, which `name()` returns, so that two calls give one
    /// object as on a JVM; `None` before the constructor runs.
    Enum { name: String, ordinal: i32, text: Option<Ref> },
    Throwable { message: Option<Ref>, cause: Option<Ref>, suppressed: Option<Value> },
}

/// A Java String's contents, as the JVM holds them: UTF-16 code units, every one kept. An isolated surrogate, an
/// embedded NUL and a supplementary character's pair are each what they are, so that a String the JVM can hold is
/// never confused with another: a Rust `String` can't hold an isolated surrogate, and turning one into U+FFFD makes
/// two different Java Strings one.
#[derive(Clone, Default, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct JStr(Vec<u16>);

impl JStr {
    pub fn new() -> JStr {
        JStr(Vec::new())
    }

    pub fn from_units(units: Vec<u16>) -> JStr {
        JStr(units)
    }

    pub fn units(&self) -> &[u16] {
        &self.0
    }

    pub fn into_units(self) -> Vec<u16> {
        self.0
    }

    /// The length in code units, as `String.length` counts it.
    pub fn len(&self) -> usize {
        self.0.len()
    }

    pub fn is_empty(&self) -> bool {
        self.0.is_empty()
    }

    /// The text, when every surrogate in it is paired: what a Rust string can hold. An operation whose meaning
    /// depends on Unicode's tables (case, whitespace, digits) asks for it, and is refused without it.
    pub fn text(&self) -> Option<String> {
        String::from_utf16(&self.0).ok()
    }

    /// For a reader: the text, with each isolated surrogate written `\uD800`. Not a Java String's contents, and
    /// not for comparing two of them: only for messages the tool writes about one.
    pub fn display(&self) -> String {
        char::decode_utf16(self.0.iter().copied()).map(|c| c.map(String::from).unwrap_or_else(|e| format!("\\u{:04X}", e.unpaired_surrogate()))).collect()
    }

    pub fn push(&mut self, other: &JStr) {
        self.0.extend_from_slice(&other.0);
    }

    pub fn push_str(&mut self, s: &str) {
        self.0.extend(s.encode_utf16());
    }

    pub fn push_unit(&mut self, unit: u16) {
        self.0.push(unit);
    }

    /// `String.hashCode`.
    pub fn hash_code(&self) -> i32 {
        self.0.iter().fold(0i32, |h, &c| h.wrapping_mul(31).wrapping_add(i32::from(c)))
    }

    /// Whether `other` is in it, from code unit `from`: `indexOf`'s answer, or -1.
    pub fn find(&self, other: &JStr, from: usize) -> i32 {
        let (haystack, needle) = (&self.0, &other.0);
        if needle.is_empty() {
            return from.min(haystack.len()) as i32;
        }
        if needle.len() > haystack.len() {
            return -1;
        }
        (from..=haystack.len() - needle.len()).find(|&i| haystack[i..i + needle.len()] == **needle).map(|i| i as i32).unwrap_or(-1)
    }

    /// The pieces joined with `delimiter` between them, as `String.join` does.
    pub fn join(pieces: &[JStr], delimiter: &JStr) -> JStr {
        let mut out = JStr::new();
        for (i, p) in pieces.iter().enumerate() {
            if i > 0 {
                out.push(delimiter);
            }
            out.push(p);
        }
        out
    }
}

impl From<&str> for JStr {
    fn from(s: &str) -> JStr {
        JStr(s.encode_utf16().collect())
    }
}

impl From<String> for JStr {
    fn from(s: String) -> JStr {
        JStr::from(s.as_str())
    }
}

impl From<&String> for JStr {
    fn from(s: &String) -> JStr {
        JStr::from(s.as_str())
    }
}

impl From<&JStr> for JStr {
    fn from(s: &JStr) -> JStr {
        s.clone()
    }
}

impl std::fmt::Display for JStr {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.display())
    }
}

impl std::fmt::Debug for JStr {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{:?}", self.display())
    }
}

/// An object modelled natively, standing in for a JDK class whose bytecode is not run.
#[derive(Debug, Clone, PartialEq)]
pub enum Native {
    /// `java.lang.String`.
    String(JStr),
    /// An immutable `java.util.List` from `List.of`/`List.copyOf`, or an `ArrayList`.
    List { elements: Vec<Value>, mutable: bool },
    /// `java.util.Set` from `Set.of`, or a `HashSet`/`LinkedHashSet`, its elements in the order they came. `in_order` says
    /// that a JVM lists them so too, as it does those of a `LinkedHashSet`. A `HashSet` lists them by their hashes, and
    /// `Set.of` by the JVM's start.
    Set { elements: Vec<Value>, mutable: bool, in_order: bool },
    /// `java.util.Map` from `Map.of`, or a `HashMap`/`LinkedHashMap`: pairs in the order they came, as for a set.
    Map { entries: Vec<(Value, Value)>, mutable: bool, in_order: bool },
    /// `java.lang.StringBuilder`.
    StringBuilder(JStr),
    /// A boxed primitive: `Integer`, `Long`, `Boolean`, ...: the class name and the value.
    Boxed { class: String, value: Value },
    /// `java.lang.Class`, by the type it denotes.
    Class(Type),
    /// An iterator over a snapshot of a list or set; `immutable` for one of an immutable collection (`List.of`,
    /// `Set.of`), whose `remove` throws `UnsupportedOperationException` as the JDK's does.
    Iterator { elements: Vec<Value>, position: usize, immutable: bool },
    /// The cursor and last returned index of an iterator into a particular mutable ArrayList.
    ArrayListIterator { list: Ref, view: bool, cursor: usize, last: Option<usize>, expected_mod_count: i32 },
    ArrayListSubList { root: Ref, parent: Option<Ref>, offset: usize, length: usize, expected_mod_count: i32 },
    /// An exception of a JDK class: `java.lang.ArithmeticException`, say.
    Throwable { class: String, message: Option<Ref>, cause: Option<Ref>, suppressed: Option<Value> },
    /// A lambda or method reference: the functional interface and its method, the implementation method and the
    /// captured arguments, and the instantiated method type (for boxing adaptations).
    Lambda { interface: String, serializable: bool, sam_name: String, sam_descriptor: Option<String>, implementation: crate::classfile::MethodHandle, captured: Vec<Value>, instantiated: String },
    /// `java.util.Optional`.
    Optional(Option<Value>),
}

/// A heap object.
#[derive(Debug, Clone, PartialEq)]
pub enum Object {
    /// An instance of an application class.
    Instance { class: String, fields: BTreeMap<String, Value>, base: Base },
    /// An array, with its element type.
    Array { element: Type, data: Vec<Value> },
    Native(Native),
}

impl Object {
    /// The class name a JVM would report for this object: `pkg/Decision$Transition`, `[I`, `java/lang/String`.
    pub fn class_name(&self) -> String {
        match self {
            Object::Instance { class, .. } => class.clone(),
            Object::Array { element, .. } => format!("[{}", element.descriptor()),
            Object::Native(n) => n.class_name().to_string(),
        }
    }
}

impl Native {
    pub fn class_name(&self) -> &str {
        match self {
            Native::String(_) => "java/lang/String",
            Native::List { mutable: false, .. } => "java/util/ImmutableCollections$ListN",
            Native::List { mutable: true, .. } => "java/util/ArrayList",
            Native::Set { mutable: false, .. } => "java/util/ImmutableCollections$SetN",
            Native::Set { mutable: true, .. } => "java/util/LinkedHashSet",
            Native::Map { mutable: false, .. } => "java/util/ImmutableCollections$MapN",
            Native::Map { mutable: true, .. } => "java/util/LinkedHashMap",
            Native::StringBuilder(_) => "java/lang/StringBuilder",
            Native::Boxed { class, .. } => class,
            Native::Class(_) => "java/lang/Class",
            Native::Iterator { .. } => "java/util/Iterator",
            Native::ArrayListIterator { view: false, .. } => "java/util/ArrayList$Itr",
            Native::ArrayListIterator { view: true, .. } => "java/util/ArrayList$SubList$1",
            Native::ArrayListSubList { .. } => "java/util/ArrayList$SubList",
            Native::Throwable { class, .. } => class,
            Native::Lambda { interface, .. } => interface,
            Native::Optional(_) => "java/util/Optional",
        }
    }
}

/// The heap: every object ever allocated, with the epoch it was allocated in, for the effect monitor.
#[derive(Debug, Default)]
pub struct Heap {
    objects: Vec<Object>,
    epochs: Vec<u32>,
}

impl Heap {
    pub fn new() -> Heap {
        Heap::default()
    }

    pub fn alloc(&mut self, object: Object, epoch: u32) -> Ref {
        self.objects.push(object);
        self.epochs.push(epoch);
        (self.objects.len() - 1) as Ref
    }

    pub fn get(&self, r: Ref) -> &Object {
        &self.objects[r as usize]
    }

    pub fn get_mut(&mut self, r: Ref) -> &mut Object {
        &mut self.objects[r as usize]
    }

    pub fn epoch(&self, r: Ref) -> u32 {
        self.epochs[r as usize]
    }

    pub fn len(&self) -> usize {
        self.objects.len()
    }

    pub fn is_empty(&self) -> bool {
        self.objects.is_empty()
    }

    /// Forgets every object allocated at or after `len`, after a case has been rendered.
    pub fn truncate(&mut self, len: usize) {
        self.objects.truncate(len);
        self.epochs.truncate(len);
    }

    pub fn string(&self, r: Ref) -> Option<&JStr> {
        match self.get(r) {
            Object::Native(Native::String(s)) => Some(s),
            _ => None,
        }
    }
}
