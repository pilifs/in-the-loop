//! The values stream's module (`llm-dlc/loops/application-core-values.md`): value adapters for bounded Strings and
//! one bounded immutable-list family, used by object construction, by result and field observation, by effect
//! snapshots and by JVM replay. Registered by Phase 0 of `llm-dlc/loops/application-core.md`, so that the stream
//! starts without editing a shared file.
//!
//! **A String** ([`StringAdapter`]) is its UTF-16 code units, any of them, of at most an explicit number: the
//! domain's `max_length`, an input-domain bound and part of the claim. Null is a value of its own, apart from every
//! content, when the domain is nullable. The adapter:
//! - declares the domain and the evidence of the model behind it ([`string_model`]: the own checker's String
//!   semantics, `tested` by sampled JVM conformance, never `proved`);
//! - gives the own checker the bound ([`StringAdapter::bound`], `bmc::Parameters::max_string_length`);
//! - reads a String argument out of the checker's witness ([`StringAdapter::read`]): its code units, null, or the
//!   same object as an earlier argument;
//! - encodes a String the interpreter holds as a witness holds it ([`ValueAdapter::encode`]: a snapshot of a
//!   result, a field or a payload), and rebuilds one on the interpreter for a replay ([`ValueAdapter::rebuild`]).
//!
//! A String longer than the bound is never cut to it: encoding or rebuilding one is refused, naming the bound.
//!
//! **A list** ([`ListAdapter`]) is one of the JDK's immutable lists (`List.of`, `List.copyOf` of one of them) of at
//! most `max_length` elements, each an object of an application class the construction plan makes. The own checker
//! runs the list models' bytecode (`lib/models`, [`crate::models::CHECKER_RUNS`]), so a list has no symbolic
//! representation of its own: a harness makes one as an application would, by `List.of` over objects it made,
//! from choices the checker is free in ([`ListAdapter::choices`], [`ListAdapter::java`]). The adapter:
//! - declares the domain and the evidence of the model behind it ([`list_model`], with a digest of the models'
//!   bytecode, so that a change in them changes the model's identity);
//! - writes the harness's Java that makes the list: a length, and for each element after the first the made object
//!   it is, so that any two elements may be one object ([`ListAdapter::admitted`], [`ListAdapter::java`]);
//! - reads the list out of the checker's witness, its elements as the plan's nodes ([`ListAdapter::read`]);
//! - encodes a list the interpreter holds as a witness holds it, and rebuilds one by the interpreter's own `List.of`
//!   for a replay ([`ValueAdapter::encode`], [`ValueAdapter::rebuild`]), its elements the plan's objects
//!   ([`Nodes`]).
//!
//! A list outside the family (an `ArrayList`), longer than the bound, or with an element the plan didn't make, is
//! refused by each, never cut or copied into the family.
//!
//! **Each modelled operation** has a record of its own in [`OPERATIONS`] ([`OperationEvidence`]): what implements it
//! in each engine, the JDK it was sampled on, the inputs it admits, the exceptions it was seen to throw, what it
//! leaves out and its level (`tested`), with the boundary cases that sample it (`lib/tests/values.rs` runs them on
//! the JVM, in the interpreter and in the own checker, and checks the record's exceptions against them).
//!
//! **A claim's value domain** is resolved under this tool's models before it is checked or keyed ([`resolve`]): its
//! kind and bounds as stated, its evidence the model's own, so that a change of the String or list model's identity
//! (or of the list models' bytecode) changes the claim of every check over that family, and no other. A claim stated
//! under another model, JDK, or a level its model doesn't have is refused by name.
//!
//! **A snapshot rule** (how an adapter reads, encodes and rebuilds its values, the witness a cached refutation
//! holds) is part of its model's identity too: a digest of what the adapter does on fixed samples
//! ([`STRING_SNAPSHOT`], [`LIST_SNAPSHOT`]), which a unit test holds to the code. A change of the rule fails it until
//! the new digest is recorded, and recording it changes the claims over that family, as a model change does.
//!
//! **Where checks take them.** A regression check takes a String parameter (Phase 5 of
//! `llm-dlc/loops/application-core.md`): its harness passes the parameter to both versions as the one String it
//! is, the own checker makes it of at most the bound's code units ([`StringAdapter::bound`]), the witness is read
//! by the rule [`StringAdapter::read`] applies ([`string_units`]) and rebuilt for a replay by the one
//! [`ValueAdapter::rebuild`] applies ([`new_string`]), and the statement states the bound and the model. It takes a
//! list parameter too (`harness::Slot::List`): its harness makes `max_length` objects of the element class in each
//! version, by their constructor, and the list from the adapter's choices in the shape [`ListAdapter::java`] writes
//! (in bytecode, `List.of` called through `harness::LISTS_CLASS`), skipping what [`ListAdapter::admitted`] doesn't
//! admit; the witness's list is read by [`ListAdapter::read`] and rebuilt over each version's objects by
//! [`ValueAdapter::rebuild`]. Anywhere else, [`adapter`] refuses a list, naming the values stream.

use std::collections::BTreeMap;

use crate::classfile::Type;
use crate::interp::{JStr, Machine, Native, Object, Value};
use crate::spec::plans::{ElementKind, EvidenceLevel, ModelEvidence, ValueDomain, ValueKind, WitnessValue};
use crate::spec::{Part, Unsupported};

/// One kind of value a check can make symbolic, compare, snapshot, encode in a witness and rebuild for replay. Each
/// implementation declares its domain: its bounds, and the evidence its model has.
pub trait ValueAdapter {
    /// The domain it makes values of.
    fn domain(&self) -> &ValueDomain;
    /// A concrete value the interpreter holds, as a witness holds it; an object of the construction plan as its
    /// node in `nodes`.
    fn encode(&self, machine: &Machine<'_>, value: Value, nodes: &Nodes) -> Result<WitnessValue, Unsupported>;
    /// The value a witness holds, made on `machine` for a replay; a node as its object in `nodes`.
    fn rebuild(&self, machine: &mut Machine<'_>, witness: &WitnessValue, nodes: &Nodes) -> Result<Value, Unsupported>;
}

/// The objects of a construction plan, by node id, as one version's run (a replay, a snapshot) holds them: how a
/// witness names an object it doesn't hold the content of. A String needs none.
#[derive(Debug, Clone, Default)]
pub struct Nodes {
    by_id: BTreeMap<u32, Value>,
}

impl Nodes {
    pub fn new() -> Nodes {
        Nodes::default()
    }

    /// Node `id` is `object` in this run.
    pub fn insert(&mut self, id: u32, object: Value) {
        self.by_id.insert(id, object);
    }

    pub fn get(&self, id: u32) -> Option<Value> {
        self.by_id.get(&id).copied()
    }

    /// The node `object` is, by identity: the first id it was given.
    pub fn id_of(&self, object: Value) -> Option<u32> {
        let Value::Ref(r) = object else { return None };
        self.by_id.iter().find(|(_, v)| matches!(v, Value::Ref(o) if *o == r)).map(|(id, _)| *id)
    }
}

/// The adapter for values of `ty` (a parameter's, a field's, a result's or a payload's), of at most `max_length`
/// elements or code units, if a check can take it. Asked where a check meets a `String` or a `List`; its refusal
/// is added to the check's.
///
/// A String's is the [`StringAdapter`], not nullable, as an array parameter of a regression check isn't null. A
/// list's adapter needs its elements' class, which the type alone doesn't name: a regression check makes a
/// [`ListAdapter`] of the class its parameter's generic signature names, and every other place a list is met (a
/// property's parameter, a result, a field, a payload) is refused here, by name.
pub fn adapter(ty: &Type, max_length: u32) -> Result<Box<dyn ValueAdapter>, Unsupported> {
    if is_string(ty) {
        return Ok(Box::new(StringAdapter::new(max_length, false)));
    }
    if is_list(ty) {
        return Err(Unsupported::new(Part::Values, "a java.util.List in this check: a regression check takes a list parameter (values::ListAdapter, an immutable List.of of objects it makes by their constructor, its element class from the parameter's generic signature), and no other place a list is met takes one yet"));
    }
    Err(Unsupported::new(Part::Values, format!("a value adapter for {}: the values stream builds it (llm-dlc/loops/application-core-values.md)", ty.java_name())))
}

/// Whether `ty` is `java.util.List`.
pub fn is_list(ty: &Type) -> bool {
    matches!(ty, Type::Object(name) if name == LIST)
}

/// Whether `ty` is `java.lang.String`.
pub fn is_string(ty: &Type) -> bool {
    matches!(ty, Type::Object(name) if name == STRING)
}

/// A String's code units as the own checker's witness spells them, one decimal number each: the rule
/// [`StringAdapter::read`] and the checks' witness reader ([`crate::jbmc::JbmcResult::arguments`]) share, so the
/// snapshot digest covers both. Refused, never mended, when one isn't a code unit.
pub fn string_units(raw: &[String]) -> Result<Vec<u16>, String> {
    raw.iter().map(|u| u.parse::<u16>().map_err(|_| format!("{u:?} is not a code unit"))).collect()
}

/// A fresh String of `units` on `machine`: how [`ValueAdapter::rebuild`] and a check's replay make a witness's
/// String, a new object each time, as `new String(char[])` makes one on the JVM.
pub fn new_string(machine: &mut Machine<'_>, units: &[u16]) -> Value {
    machine.new_string(JStr::from_units(units.to_vec()))
}

/// Whether `ty` is one the values stream's adapters are for: a String, or a `java.util.List`. Every other type is
/// another stream's or unsupported, and [`adapter`] isn't asked.
pub fn is_adapted(ty: &Type) -> bool {
    is_string(ty) || matches!(ty, Type::Object(name) if name == LIST)
}

const STRING: &str = "java/lang/String";
const LIST: &str = "java/util/List";

/// The String model's identity, to be bumped whenever its semantics change, so that evidence cached under the old
/// one is not reused (V3 wires it into the claim key): the own checker's `bmc::Engine::string_method` and
/// `bmc::Engine::concatenation`, and the interpreter's `interp::JStr`, which replays. Model 2 added `hashCode`, and
/// runs a modelled method on a String whatever class the call names (`Object.equals`, `CharSequence.length`), as
/// the JVM dispatches it: a map's keys are compared so. Model 3 added `endsWith`, `indexOf`, `substring`,
/// `toLowerCase` on ASCII, `split` at one character and `chars` (for example 286's claims, which state a wildcard
/// match with them), each with its record. Model 4 added `getBytes(UTF_8)`, `matches` of a constant regular
/// expression and `toString` (for example 287's claims, over a password's bytes and a stored hash's shape). Model 5
/// lowers an ASCII String under the default locale the path set, and under a Locale it is given (`toLowerCase(Locale)`),
/// Turkish and Azeri among them (for example 288's claims, which make the default locale an input). Model 6 gives
/// an `int`, a `short` or a `byte` in the compiler's concatenation its decimal digits, where the String it made had
/// no content before (for example 290, whose registrations are named `"servlet" + i`). Model 7 adds `getBytes(String)`
/// with a constant name the JDK takes for UTF-8 (for example 307, whose previous version converts so), and
/// `getBytes(US_ASCII)` (307's mutation control). Model 9 adds UTF-16 array slice construction and code-point reads. Model 11 adds trim with exact code units and unchanged-receiver identity.
/// Model 12 admits intern only on a receiver already known to be its canonical literal.
/// Model 14 compares bounded UTF-16 code units through both String comparison descriptors.
pub const STRING_MODEL: &str = "jvmcontract String model 14: lib/src/bmc (Engine::string_method, on a String receiver whatever class the call names; Engine::concatenation; strings; locale; regex's split and matches; bytes' getBytes), lib/models (java.util.stream, for chars), lib/src/interp (JStr)";

/// The JDK whose `java.lang.String` the model was sampled against (`lib/tests/values.rs`, on the JVM).
pub const STRING_MODEL_JDK: &str = "25.0.5";

/// The String snapshot rule's digest: how [`StringAdapter`] reads a String out of the own checker's witness
/// (`read`), encodes one for a result, field or payload snapshot or a witness (`encode`, and the shared
/// `WitnessValue`'s serialized form), and rebuilds one for a replay (`rebuild`), over fixed samples (the unit test
/// `the_snapshot_rules_are_pinned_to_the_digests_the_models_identities_carry`). It is part of the String model's
/// identity ([`string_model`]'s source), so a claim's key and its cached evidence move with the rule: a change of
/// the rule fails that test until its new digest is recorded here, which changes the key of every claim over a String
/// and of no other.
pub const STRING_SNAPSHOT: &str = "81c91ecd5e8063ac321a932f8ce2c812b60bef0cc0cbe5a138e2f8ce8b234a01";

/// The evidence of the String model: what it is, the JDK it was sampled on, its level (`tested`: sampled JVM
/// conformance and replayed witnesses, not a proof), and what it leaves out.
pub fn string_model() -> ModelEvidence {
    ModelEvidence {
        source: format!("{STRING_MODEL}; snapshot sha256 {STRING_SNAPSHOT}"),
        jdk: STRING_MODEL_JDK.into(),
        level: EvidenceLevel::Tested,
        leaves_out: vec![
            "every String method that has no record in values::OPERATIONS (the records include length, isEmpty, charAt, codePointAt, the char-array slice constructor, getChars on proven ranges, toCharArray, concat, equals, equalsIgnoreCase on units below U+0100, hashCode, startsWith, endsWith, the four indexOf, lastIndexOf of a character, the two substring, trim, intern of a known canonical literal, toLowerCase on ASCII with and without a Locale, split at one character, the native concrete zero-limit split, chars, getBytes of UTF-8 by the charset or one of its names and of US-ASCII by the charset, matches of a constant regular expression and toString), and any concatenation but the compiler's of Strings, chars, ints, shorts, bytes and constants: each is a named gap".into(),
            "the content of a long, a floating-point number or a boolean made into a String (their formatting), which has none: asking for it ends the path with no verdict. An int, a short or a byte in the compiler's concatenation, or appended to a StringBuilder, is its decimal digits".into(),
            format!("the content of a concatenation that could pass {} code units (bmc::MAX_STRING_CONTENT): a named limit, never a truncated String", crate::bmc::MAX_STRING_CONTENT),
            "intern on a runtime String whose canonical literal is unknown, and the identity of a String made at run time beyond its being a fresh object".into(),
        ],
    }
}

/// The adapter for Strings of at most `max_length` code units, null among them when `nullable`.
#[derive(Debug, Clone)]
pub struct StringAdapter {
    domain: ValueDomain,
}

/// A String argument as the own checker's witness holds it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Witnessed {
    /// A String of its own, or null.
    Value(WitnessValue),
    /// The same object as the argument in this earlier slot.
    SameAs(u32),
}

impl StringAdapter {
    pub fn new(max_length: u32, nullable: bool) -> StringAdapter {
        StringAdapter { domain: ValueDomain { kind: ValueKind::String {}, nullable, max_length, model: string_model() } }
    }

    /// The bound, as the own checker takes it. Whether a String parameter may be null, or one object with another,
    /// is the check's [`crate::bmc::Parameters::nullable`] and [`crate::bmc::Parameters::may_alias`], as for an
    /// array; `nullable` must agree with this domain's.
    pub fn bound(&self, parameters: &mut crate::bmc::Parameters) {
        parameters.max_string_length = Some(self.domain.max_length);
    }

    /// The String argument in `slot` of the own checker's witness (`bmc::Outcome`'s or `jbmc::JbmcResult`'s raw
    /// maps): its code units, null, or the same object as an earlier argument. Refused, never cut or widened,
    /// when it is outside the domain: longer than the bound, null where the domain isn't nullable, or not code
    /// units.
    pub fn read(&self, raw_arrays: &BTreeMap<u32, Option<Vec<String>>>, raw_same: &BTreeMap<u32, u32>, slot: u32) -> Result<Witnessed, Unsupported> {
        if let Some(&first) = raw_same.get(&slot) {
            return Ok(Witnessed::SameAs(first));
        }
        let gap = |what: String| Unsupported::new(Part::Values, format!("the witness's String in slot {slot}: {what}"));
        match raw_arrays.get(&slot) {
            None => Err(gap("the witness has none".into())),
            Some(None) if self.domain.nullable => Ok(Witnessed::Value(WitnessValue::Null {})),
            Some(None) => Err(gap("null, outside a domain that isn't nullable".into())),
            Some(Some(raw)) => {
                let units = string_units(raw).map_err(gap)?;
                self.within(units.len()).map_err(gap)?;
                Ok(Witnessed::Value(WitnessValue::String { units }))
            }
        }
    }

    fn within(&self, length: usize) -> Result<(), String> {
        if length > self.domain.max_length as usize {
            return Err(format!("{length} code units, beyond the domain's bound of {}: never cut to it", self.domain.max_length));
        }
        Ok(())
    }
}

impl ValueAdapter for StringAdapter {
    fn domain(&self) -> &ValueDomain {
        &self.domain
    }

    fn encode(&self, machine: &Machine<'_>, value: Value, _: &Nodes) -> Result<WitnessValue, Unsupported> {
        let gap = |what: String| Unsupported::new(Part::Values, format!("a String to encode: {what}"));
        match value {
            Value::Null if self.domain.nullable => Ok(WitnessValue::Null {}),
            Value::Null => Err(gap("null, outside a domain that isn't nullable".into())),
            Value::Ref(_) => {
                let Some(s) = machine.units_of(value) else {
                    return Err(gap("an object that is not a String".into()));
                };
                self.within(s.len()).map_err(gap)?;
                Ok(WitnessValue::String { units: s.into_units() })
            }
            other => Err(gap(format!("{other:?}, not a reference"))),
        }
    }

    fn rebuild(&self, machine: &mut Machine<'_>, witness: &WitnessValue, _: &Nodes) -> Result<Value, Unsupported> {
        let gap = |what: String| Unsupported::new(Part::Values, format!("a String to rebuild: {what}"));
        match witness {
            WitnessValue::Null {} if self.domain.nullable => Ok(Value::Null),
            WitnessValue::Null {} => Err(gap("null, outside a domain that isn't nullable".into())),
            WitnessValue::String { units } => {
                self.within(units.len()).map_err(gap)?;
                Ok(new_string(machine, units))
            }
            other => Err(gap(format!("{other:?}, not a String's"))),
        }
    }
}

/// The list model's identity, to be bumped whenever its semantics change outside the models' bytecode (the
/// interpreter's natives, which replay, or how the checker runs the models); [`list_model`] adds the digest of the
/// bytecode itself.
pub const LIST_MODEL: &str = "jvmcontract list model 3: lib/models (java.util.List and java.util.ImmutableCollections), including caller-owned varargs and element searches; lib/src/interp replays the checked operations";

/// The JDK whose immutable lists the models were written after and sampled against (`lib/tests/values.rs`,
/// `lib/tests/conformance.rs`, on the JVM).
pub const LIST_MODEL_JDK: &str = "25.0.5";

/// The most elements a list parameter constructed by the adapter has. A caller's varargs array
/// is checked separately, at the caller's own array and loop bounds.
pub const MAX_LIST_LENGTH: u32 = 10;

/// The SHA-256 of the list models' bytecode, in class path order: every model of `java.util.List` and
/// `java.util.ImmutableCollections` the own checker runs.
pub fn list_model_digest() -> String {
    let mut bytes = Vec::new();
    for model in crate::models::MODELS.iter().filter(|m| crate::models::CHECKER_RUNS.contains(&m.name) && crate::models::of_the_list_family(m.name)) {
        bytes.extend_from_slice(model.name.as_bytes());
        bytes.push(0);
        bytes.extend_from_slice(&(model.bytes.len() as u64).to_be_bytes());
        bytes.extend_from_slice(model.bytes);
    }
    crate::digest::sha256_hex(&bytes)
}

/// The list snapshot rule's digest, as [`STRING_SNAPSHOT`] is the String's: how [`ListAdapter`] names a harness's
/// choices and makes a list from them (`choices`, `admitted`, `java`), reads a list out of the checker's witness
/// (`read`), encodes one as the plan's nodes (`encode`) and rebuilds it for a replay (`rebuild`: its class, and the
/// one empty list). Part of the list model's identity ([`list_model`]'s source), beside the bytecode's digest.
pub const LIST_SNAPSHOT: &str = "57eb1647b41b037fe7a23e18551b4467dbb2b8f363dee9fa5f71297ba94c0fc5";

/// The evidence of the list model: what it is (with its bytecode's digest), the JDK it follows, its level
/// (`tested`: the models are the JDK's lists written out by hand, sampled by JVM conformance and replayed witnesses,
/// not a proof), and what it leaves out.
pub fn list_model() -> ModelEvidence {
    ModelEvidence {
        source: format!("{LIST_MODEL}; models sha256 {}; snapshot sha256 {LIST_SNAPSHOT}", list_model_digest()),
        jdk: LIST_MODEL_JDK.into(),
        level: EvidenceLevel::Tested,
        leaves_out: vec![
            "every List implementation but the JDK's immutable List12, ListN and its one empty list: a list made otherwise (an ArrayList) is refused as an input, and copyOf of one reaches its JDK calls, named gaps".into(),
            format!("list parameters with more than {MAX_LIST_LENGTH} elements: the harness uses the fixed-arity factories"),
            "lists of Strings (ElementKind::String, with its elements' bound): the adapter makes lists of an application class's objects only, and refuses a list of Strings by name".into(),
            "the models' methods beyond the calls values::OPERATIONS samples (including equals, hashCode, toArray, addAll and sort): the own checker meets each as the JDK call it is, though JBMC runs the models' bytecode for them".into(),
            "the interpreter's getClass of a list of one or two elements, which names ListN where the JVM's is List12".into(),
        ],
    }
}

/// The `HashMap` model's identity, to be bumped whenever its semantics change outside the model's bytecode (the
/// interpreter's natives, which replay); [`map_model`] adds the digest of the bytecode itself.
pub const MAP_MODEL: &str = "jvmcontract HashMap profile 2: the selected JDK bytecode for freshly constructed default maps and their live views, with the portable lib/models HashMap and Node for other model-backed maps and JBMC";

/// The JDK whose `java.util.HashMap` the model was written after and sampled against (`lib/tests/values.rs`).
pub const MAP_MODEL_JDK: &str = "25.0.5";

/// The classes of the `HashMap` model.
pub fn of_the_map_model(name: &str) -> bool {
    name == "java/util/HashMap" || name.starts_with("java/util/HashMap$")
}

/// The SHA-256 of the `HashMap` model's bytecode, in class path order.
pub fn map_model_digest() -> String {
    let mut bytes = Vec::new();
    for model in crate::models::MODELS.iter().filter(|m| crate::models::CHECKER_RUNS.contains(&m.name) && of_the_map_model(m.name)) {
        bytes.extend_from_slice(model.name.as_bytes());
        bytes.push(0);
        bytes.extend_from_slice(&(model.bytes.len() as u64).to_be_bytes());
        bytes.extend_from_slice(model.bytes);
    }
    crate::digest::sha256_hex(&bytes)
}

/// The evidence of the `HashMap` model: a map the code under check makes and fills (an enum's map of its names,
/// filled by its class initializer), never an input. `tested`: the JDK's map written out by hand as one chain of
/// entries, sampled by JVM conformance.
pub fn map_model() -> ModelEvidence {
    ModelEvidence {
        source: format!("{MAP_MODEL}; models sha256 {}", map_model_digest()),
        jdk: MAP_MODEL_JDK.into(),
        level: EvidenceLevel::Tested,
        leaves_out: vec![
            "every Map but a java.util.HashMap made by HashMap() or HashMap(int): another map's constructor (TreeMap, HashMap(int, float), HashMap(Map)) is the JDK call it names. The own checker alone also has a java.util.LinkedHashMap made by LinkedHashMap(), with its values in insertion order (lib/models/java/util/LinkedHashMap.java, whose evidence is claims.M in lib/tests/claims.rs)".into(),
            "the portable model implements put, get, containsKey, size and isEmpty. For an exact fresh HashMap() with a JDK image, the native checker executes the JDK table, entries, keySet and entrySet views and iterators on one heap. An observed or model-backed map needs its own view evidence.".into(),
            "a key whose hashCode or equals the own checker doesn't run: a String is hashed and compared by content and null is a key, and an application key runs its own overrides. With a JDK image an inherited Object.hashCode shares the object's stable, possibly colliding System.identityHashCode. The portable model alone leaves that hash open".into(),
            "the table: the order in which the entries of one hash are compared, and resizing, which a key whose equals and hashCode only compute does not observe".into(),
            "a map as an input: no adapter makes one, so a map parameter or a map inside an object is refused".into(),
        ],
    }
}

/// The JDK static calls over references that the own checker and the interpreter reproduce
/// (`bmc::models_jdk_reference_static`): their identity, to be bumped whenever either changes.
pub const CALLS_MODEL: &str = "jvmcontract reference calls 2: lib/src/bmc (Engine::call_jdk_static: Objects.requireNonNull, Pattern.compile; regex.rs: a constant with a class, a group or a count), lib/src/jdk_facts.rs (plain_regex), lib/src/interp (natives)";

/// The JDK those calls were sampled on (`lib/tests/values.rs`).
pub const CALLS_MODEL_JDK: &str = "25.0.5";

/// The evidence of the reference calls: `tested`, by JVM conformance on the sampled cases.
pub fn calls_model() -> ModelEvidence {
    ModelEvidence {
        source: CALLS_MODEL.into(),
        jdk: CALLS_MODEL_JDK.into(),
        level: EvidenceLevel::Tested,
        leaves_out: vec![
            "Objects.requireNonNull's forms with a message supplier, and every other method of java.util.Objects: each is a named gap".into(),
            "what a Pattern of the plain form does: the one compile returns is an object with no content, and each of its methods (matcher, split, pattern) is the JDK call it names, a gap. The own checker alone compiles a constant with a class, a group, alternatives or a counted quantifier (bmc/regex.rs) to a Pattern whose matcher(..).matches() it decides; the interpreter has none of it, and a witness past one is replayed on a JVM".into(),
            "Pattern.compile of a regular expression that is not a constant of the plain form (jdk_facts::plain_regex) or of the own checker's syntax (bmc/regex.rs), and Pattern.compile(String, int): named gaps".into(),
        ],
    }
}

/// The adapter for immutable lists of at most `max_length` objects of one application class, null among them when
/// `nullable`.
///
/// **The shape a harness makes** (`tests/fixtures/values/values/Lists.java`'s `list`): the harness makes
/// `max_length` objects by the construction plan, `m0` to `m{k-1}`, and the list from int choices the checker is
/// free in ([`ListAdapter::choices`]): whether it is null (where `nullable`), its length `n` (0 to `max_length`),
/// and for each element `i` after the first the made object it is (`m0` to `mi`), so that every pattern of
/// duplicates and aliases among the elements is a choice. Element 0 is `m0`. The list is `List.of` over the first
/// `n` elements: the JDK's own list, the empty one shared, as the application would make it.
#[derive(Debug, Clone)]
pub struct ListAdapter {
    domain: ValueDomain,
    class: String,
}

impl ListAdapter {
    /// A list of objects of `element` (an `ElementKind::Object`'s Java class name), of at most `max_length`. A
    /// list of Strings, or one longer than [`MAX_LIST_LENGTH`], is refused by name: the domain bounds a list of
    /// Strings' elements, but no acceptance case needs one, so no harness, witness or replay makes it.
    pub fn new(element: ElementKind, max_length: u32, nullable: bool) -> Result<ListAdapter, Unsupported> {
        let class = match &element {
            ElementKind::Object { class } => class.clone(),
            ElementKind::String { max_length: units } => return Err(Unsupported::new(Part::Values, format!("a list of Strings, each of at most {units} code units: the list adapter makes lists of an application class's objects only, and no acceptance case needs a list of Strings, so no harness, witness or replay makes one"))),
        };
        if max_length > MAX_LIST_LENGTH {
            return Err(Unsupported::new(Part::Values, format!("a list of up to {max_length} elements: the adapter makes lists by List.of's fixed forms, of at most {MAX_LIST_LENGTH}, and its array form is outside the family")));
        }
        Ok(ListAdapter { domain: ValueDomain { kind: ValueKind::List { element }, nullable, max_length, model: list_model() }, class })
    }

    /// The elements' class, as the domain names it (`basket.Line`).
    pub fn element_class(&self) -> &str {
        &self.class
    }

    /// The names of the harness's int choices for the list called `name`, in order: `{name}Null` (where
    /// `nullable`), `{name}Length`, then `{name}Pick1` to `{name}Pick{k-1}`.
    pub fn choices(&self, name: &str) -> Vec<String> {
        let mut out = Vec::new();
        if self.domain.nullable {
            out.push(format!("{name}Null"));
        }
        out.push(format!("{name}Length"));
        out.extend((1..self.domain.max_length).map(|i| format!("{name}Pick{i}")));
        out
    }

    /// The Java condition the choices of `name` are admitted under: the length within the bound, each pick an
    /// object made so far, and the null choice 0 or 1. A harness returns before the check where it is false.
    pub fn admitted(&self, name: &str) -> String {
        let mut parts = Vec::new();
        if self.domain.nullable {
            parts.push(format!("({name}Null == 0 || {name}Null == 1)"));
        }
        parts.push(format!("0 <= {name}Length && {name}Length <= {}", self.domain.max_length));
        parts.extend((1..self.domain.max_length).map(|i| format!("0 <= {name}Pick{i} && {name}Pick{i} <= {i}")));
        parts.join(" && ")
    }

    /// Java statements declaring the list `target` (a `java.util.List<{class}>`, with locals `{target}0` and on) and
    /// making it from the choices of `name`, over `made`, the `max_length` objects the harness made by the plan for
    /// this version, whose class is `class` (the version's Java name for the element class:
    /// `before.basket.Line`). Each version makes its own list, from the same choices.
    pub fn java(&self, name: &str, target: &str, class: &str, made: &[String]) -> Result<String, Unsupported> {
        let k = self.domain.max_length as usize;
        if made.len() != k {
            return Err(Unsupported::new(Part::Values, format!("the list {name}: {} objects made, where the adapter picks among {k}", made.len())));
        }
        let mut out = String::new();
        for i in 0..k {
            let mut pick = made[i].clone();
            for j in (0..i).rev() {
                pick = format!("{name}Pick{i} == {j} ? {} : {pick}", made[j]);
            }
            out.push_str(&format!("{class} {target}{i} = {pick};\n"));
        }
        let of = |n: usize| format!("java.util.List.<{class}>of({})", (0..n).map(|i| format!("{target}{i}")).collect::<Vec<_>>().join(", "));
        let mut list = of(k);
        for n in (0..k).rev() {
            list = format!("{name}Length == {n} ? {} : {list}", of(n));
        }
        if self.domain.nullable {
            list = format!("{name}Null == 1 ? null : {list}");
        }
        out.push_str(&format!("java.util.List<{class}> {target} = {list};\n"));
        Ok(out)
    }

    /// The list the checker's witness gives, from the values of its choices (in [`ListAdapter::choices`]' order)
    /// and the nodes of the objects it made (`made`, in order): null, or its elements as nodes, in order, a node at
    /// two indices one object. Refused, never cut, when a choice is outside what [`ListAdapter::admitted`] admits.
    pub fn read(&self, choices: &[i64], made: &[u32]) -> Result<WitnessValue, Unsupported> {
        let gap = |what: String| Unsupported::new(Part::Values, format!("the witness's list: {what}"));
        let k = self.domain.max_length as usize;
        if choices.len() != self.choices("").len() || made.len() != k {
            return Err(gap(format!("{} choices and {} objects made, where the domain has {} and {k}", choices.len(), made.len(), self.choices("").len())));
        }
        let mut rest = choices;
        if self.domain.nullable {
            match rest[0] {
                1 => return Ok(WitnessValue::Null {}),
                0 => {}
                other => return Err(gap(format!("the null choice {other}, not 0 or 1"))),
            }
            rest = &rest[1..];
        }
        let length = rest[0];
        if !(0..=k as i64).contains(&length) {
            return Err(gap(format!("{length} elements, outside the domain's 0 to {k}: never cut to it")));
        }
        let mut elements = Vec::new();
        for i in 0..length as usize {
            let pick = if i == 0 { 0 } else { rest[i] };
            if !(0..=i as i64).contains(&pick) {
                return Err(gap(format!("element {i} the made object {pick}, outside 0 to {i}")));
            }
            elements.push(WitnessValue::Node { id: made[pick as usize] });
        }
        Ok(WitnessValue::List { elements })
    }

    fn within(&self, length: usize) -> Result<(), String> {
        if length > self.domain.max_length as usize {
            return Err(format!("{length} elements, beyond the domain's bound of {}: never cut to it", self.domain.max_length));
        }
        Ok(())
    }
}

impl ValueAdapter for ListAdapter {
    fn domain(&self) -> &ValueDomain {
        &self.domain
    }

    /// The elements as the plan's nodes, in order. A list outside the family (a mutable one, another class), longer
    /// than the bound, or holding an object `nodes` doesn't name (one the run made) is refused.
    fn encode(&self, machine: &Machine<'_>, value: Value, nodes: &Nodes) -> Result<WitnessValue, Unsupported> {
        let gap = |what: String| Unsupported::new(Part::Values, format!("a list to encode: {what}"));
        let r = match value {
            Value::Null if self.domain.nullable => return Ok(WitnessValue::Null {}),
            Value::Null => return Err(gap("null, outside a domain that isn't nullable".into())),
            Value::Ref(r) => r,
            other => return Err(gap(format!("{other:?}, not a reference"))),
        };
        let (Some(_), Object::Native(Native::List { elements, mutable: false })) = (machine.immutable_list_kind(r), machine.heap.get(r)) else {
            return Err(gap(format!("a {}, not one of the JDK's immutable lists List.of and List.copyOf make", machine.class_of(r).replace('/', "."))));
        };
        self.within(elements.len()).map_err(gap)?;
        let elements = elements
            .iter()
            .enumerate()
            .map(|(i, e)| match nodes.id_of(*e) {
                Some(id) => Ok(WitnessValue::Node { id }),
                None => Err(gap(format!("element {i} is no object of the construction plan"))),
            })
            .collect::<Result<Vec<_>, _>>()?;
        Ok(WitnessValue::List { elements })
    }

    /// The list made by the interpreter's `List.of` over the nodes' objects: the JDK's class for its length, the one
    /// empty list for none.
    fn rebuild(&self, machine: &mut Machine<'_>, witness: &WitnessValue, nodes: &Nodes) -> Result<Value, Unsupported> {
        let gap = |what: String| Unsupported::new(Part::Values, format!("a list to rebuild: {what}"));
        match witness {
            WitnessValue::Null {} if self.domain.nullable => Ok(Value::Null),
            WitnessValue::Null {} => Err(gap("null, outside a domain that isn't nullable".into())),
            WitnessValue::List { elements } => {
                self.within(elements.len()).map_err(gap)?;
                let values = elements
                    .iter()
                    .enumerate()
                    .map(|(i, e)| match e {
                        WitnessValue::Node { id } => nodes.get(*id).ok_or_else(|| gap(format!("element {i} is node {id}, which the run hasn't made"))),
                        other => Err(gap(format!("element {i} is {other:?}, not a node of the plan"))),
                    })
                    .collect::<Result<Vec<_>, _>>()?;
                Ok(machine.immutable_list(values))
            }
            other => Err(gap(format!("{other:?}, not a list's"))),
        }
    }
}

/// The words a claim uses for "the values stream's String model, whichever this tool has" (the frozen claims of
/// `lib/tests/fixtures/application-core/golden/`), which [`resolve`] replaces with the model's identity.
pub const STATED_STRING_MODEL: &str = "the values stream's String model";

/// The same for the list model.
pub const STATED_LIST_MODEL: &str = "the values stream's List.of/List.copyOf model";

/// The words a claim uses for a part the tool computes (the frozen claims' `jdk`).
pub const COMPUTED: &str = "computed by cache::key";

/// The models a claim's value domains are resolved under: the tool's own ([`ValueModels::current`]), or, in a test,
/// a changed one, to see which claims a change of model reaches.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ValueModels {
    pub string: ModelEvidence,
    pub list: ModelEvidence,
}

impl ValueModels {
    /// This tool's: [`string_model`] and [`list_model`] (with its bytecode's digest).
    pub fn current() -> ValueModels {
        ValueModels { string: string_model(), list: list_model() }
    }

    /// `stated` (a String or list domain as a claim states it) as the check runs it and the claim key digests it:
    /// its kind, nullability and bound as stated, and the evidence of the model behind it, this one's. So the key
    /// of every claim over a String changes when the String model's identity does, the key of every claim over a
    /// list when the list model's identity or bytecode does, and no other key.
    ///
    /// The claim's evidence must be this model's, or say which model in the words of [`STATED_STRING_MODEL`] and
    /// [`STATED_LIST_MODEL`], with its JDK this model's or [`COMPUTED`]. Refused by name, never resolved to this
    /// model:
    /// - another identity: a claim made under another String or list model (an earlier one, or other bytecode)
    ///   states semantics this tool doesn't have, and its evidence isn't this model's;
    /// - another JDK;
    /// - a level that claims more than the model has: `tested` of a model that isn't tested or proved, `proved` of
    ///   one that isn't proved (sampled conformance is never relabelled a proof);
    /// - a domain the adapters refuse: a list of Strings, a list longer than [`MAX_LIST_LENGTH`].
    ///
    /// What the claim says the model leaves out is replaced by what it does leave out: the model's record is the
    /// evidence, and a claim that names less still runs under all of it.
    pub fn resolve(&self, stated: &ValueDomain) -> Result<ValueDomain, Unsupported> {
        let (model, words, family) = match &stated.kind {
            ValueKind::String {} => (&self.string, STATED_STRING_MODEL, "String"),
            ValueKind::List { element } => {
                ListAdapter::new(element.clone(), stated.max_length, stated.nullable)?;
                (&self.list, STATED_LIST_MODEL, "list")
            }
        };
        let claimed = &stated.model;
        if claimed.source != words && claimed.source != model.source {
            return Err(Unsupported::new(Part::Values, format!("a {family} domain stated under the model \"{}\": this tool's {family} model is \"{}\", and evidence of another model's semantics isn't this one's; the claim is restated under this model (or as \"{words}\"), never run or reused under it", claimed.source, model.source)));
        }
        if claimed.jdk != COMPUTED && claimed.jdk != model.jdk {
            return Err(Unsupported::new(Part::Values, format!("a {family} domain stated on JDK {}: this tool's {family} model was sampled on JDK {}", claimed.jdk, model.jdk)));
        }
        if strength(claimed.level) > strength(model.level) {
            return Err(Unsupported::new(Part::Values, format!("a {family} domain stated as {:?}: this tool's {family} model is {:?}, and a claim never borrows a stronger level than its model has", claimed.level, model.level)));
        }
        Ok(ValueDomain { kind: stated.kind.clone(), nullable: stated.nullable, max_length: stated.max_length, model: model.clone() })
    }
}

/// [`ValueModels::resolve`] under this tool's models.
pub fn resolve(stated: &ValueDomain) -> Result<ValueDomain, Unsupported> {
    ValueModels::current().resolve(stated)
}

impl ValueModels {
    /// `claim` with every value domain it carries resolved ([`ValueModels::resolve`]): a planned domain's adapted
    /// values, at its roots, inside its nodes and in its setup calls, in each version; and the environment's
    /// modelled results, an adapted response's domain and the adapted values of an object response's plan. So two
    /// claims that state one model, one in [`STATED_STRING_MODEL`]'s or [`STATED_LIST_MODEL`]'s words and one by
    /// its identity, are one claim, and a claim stated under another model, another JDK or a stronger level is
    /// refused here, by the domain's path and [`ValueModels::resolve`]'s reason. Resolving a resolved claim
    /// changes nothing. The claim key resolves a claim before digesting it (`spec::cache::key`).
    pub fn resolve_claim(&self, claim: &crate::spec::CanonicalClaim) -> Result<crate::spec::CanonicalClaim, Unsupported> {
        use crate::spec::plans::{ConstructionPlan, ModelledResult, PlanValue, Returned};
        let resolve = |at: &str, d: &mut ValueDomain| -> Result<(), Unsupported> {
            *d = self.resolve(d).map_err(|u| Unsupported::new(u.part, format!("{at}: {}", u.what)))?;
            Ok(())
        };
        let value = |at: &str, v: &mut PlanValue| match v {
            PlanValue::Adapted { domain, .. } => resolve(at, domain),
            _ => Ok(()),
        };
        let plan = |at: &str, p: &mut ConstructionPlan| -> Result<(), Unsupported> {
            for r in &mut p.roots {
                value(&format!("{at}'s root {}", r.name), &mut r.value)?;
            }
            for n in &mut p.nodes {
                for (i, a) in n.args.iter_mut().enumerate() {
                    value(&format!("{at}'s node {}'s argument {i}", n.id), a)?;
                }
            }
            for (k, s) in p.setup.iter_mut().enumerate() {
                for (i, a) in s.args.iter_mut().enumerate() {
                    value(&format!("{at}'s setup call {k}'s argument {i}"), a)?;
                }
            }
            Ok(())
        };
        let mut out = claim.clone();
        if let Some(crate::spec::ObjectDomain { made_by: crate::spec::Construction::Planned { before, after }, .. }) = &mut out.domain {
            plan("the previous version's plan", before)?;
            plan("the new version's plan", after)?;
        }
        for call in out.environment.iter_mut().flat_map(|e| e.calls.iter_mut()) {
            let Some(model) = &mut call.model else { continue };
            for result in &mut model.results {
                match result {
                    ModelledResult::Returns { value: Returned::Adapted { domain } } => resolve(&format!("the modelled call {}'s result", call.call), domain)?,
                    ModelledResult::Returns { value: Returned::Object { plan: p, .. } } => plan(&format!("the modelled call {}'s response", call.call), p)?,
                    _ => {}
                }
            }
        }
        Ok(out)
    }
}

/// [`ValueModels::resolve_claim`] under this tool's models.
pub fn resolve_claim(claim: &crate::spec::CanonicalClaim) -> Result<crate::spec::CanonicalClaim, Unsupported> {
    ValueModels::current().resolve_claim(claim)
}

/// What a level says of agreement with the JVM: nothing beyond a model's existence (implemented, modelled, trusted),
/// sampled conformance (tested), or a proof.
fn strength(level: EvidenceLevel) -> u8 {
    match level {
        EvidenceLevel::Implemented | EvidenceLevel::Modelled | EvidenceLevel::Trusted => 0,
        EvidenceLevel::Tested => 1,
        EvidenceLevel::Proved => 2,
    }
}

/// Which of the values models an operation belongs to.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum Family {
    /// [`string_model`].
    String,
    /// [`list_model`].
    List,
    /// [`map_model`].
    Map,
    /// [`calls_model`].
    Call,
}

/// The evidence of one modelled operation (V3): what implements it in each engine, the JDK it was sampled on, the
/// inputs it admits, the exceptions it was seen to throw, what it leaves out, and its level. `sampled_by` names the
/// boundary cases of `lib/tests/fixtures/values/values/Operations.java` that sample it; `lib/tests/values.rs` runs
/// each on the JVM, in the interpreter and in the own checker, which must agree, and checks that the exceptions they
/// throw are exactly `throws`. Sampled conformance is `tested`, never `proved`.
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize)]
pub struct OperationEvidence {
    /// The operation, as the bytecode names it: `owner.name(descriptor)`, or the instruction.
    pub operation: &'static str,
    pub family: Family,
    /// What implements it: in the own checker, in the interpreter (the replay), and for JBMC.
    pub source: &'static str,
    pub admits: &'static str,
    /// The exceptions it was seen to throw on the JVM, by class, each sampled by a case; nothing else is.
    pub throws: &'static [&'static str],
    pub leaves_out: &'static [&'static str],
    pub level: EvidenceLevel,
    /// The methods of `values.Operations` whose cases sample it.
    pub sampled_by: &'static [&'static str],
    /// The calls it is, as the bytecode names them, `name` and descriptor (`get(I)Ljava/lang/Object;`), on its
    /// family's classes: a list call from outside the list models that none of the list records names is outside the
    /// models, and the own checker meets it as the JDK call it is, a named gap ([`samples_list_call`]). None for an
    /// instruction (a literal, a concatenation).
    pub calls: &'static [&'static str],
}

impl OperationEvidence {
    /// The JDK it was sampled on.
    pub fn jdk(&self) -> &'static str {
        match self.family {
            Family::String => STRING_MODEL_JDK,
            Family::List => LIST_MODEL_JDK,
            Family::Map => MAP_MODEL_JDK,
            Family::Call => CALLS_MODEL_JDK,
        }
    }

    /// The model it is part of, whose identity a claim's key carries.
    pub fn model(&self) -> ModelEvidence {
        match self.family {
            Family::String => string_model(),
            Family::List => list_model(),
            Family::Map => map_model(),
            Family::Call => calls_model(),
        }
    }
}

const NPE: &str = "java.lang.NullPointerException";
const SIOOBE: &str = "java.lang.StringIndexOutOfBoundsException";
const STRINGS_SOURCE: &str = "the own checker: bmc::strings, formulas over the String's content; the interpreter: interp::natives (string_method); JBMC: its own String model, not this one";
const REGEX_SOURCE: &str = "the own checker: bmc::regex (Engine::string_split, Engine::string_matches); the interpreter: none, a witness is run on a JVM; JBMC: its own String model, not this one";
const LOCALE_SOURCE: &str = "the own checker: bmc::strings and bmc::locale, a formula over the String's content and what the path knows of the Locale; the interpreter: none, a witness is run on a JVM; JBMC: its own String model, not this one";
const BYTES_SOURCE: &str = "the own checker: bmc::bytes (Engine::string_bytes), a formula over the String's content; the interpreter: none, a witness is run on a JVM; JBMC: its own String model, not this one";
const STREAM_SOURCE: &str = "the stream models' bytecode (lib/models/java/util/stream/CharsStream.java, IntStream.java), run by the own checker alone; the interpreter: none, a witness is run on a JVM; JBMC: not given the models";
const STRING_SOURCE: &str = "the own checker: bmc::Engine::string_method on the String's content; the interpreter: interp::JStr; JBMC: its own String model, not this one";
const MAP_SOURCE: &str = "selected JDK map bytecode in the interpreter and for fresh default HashMaps in the native checker; the portable HashMap model in JBMC and for model-backed maps";
const CALLS_SOURCE: &str = "the own checker: bmc::Engine::call_jdk_static; the interpreter: interp::natives; JBMC: the JDK's own bytecode, or its stub";
const IAE: &str = "java.lang.IllegalArgumentException";
const LIST_SOURCE: &str = "the list models' bytecode (lib/models/java/util/List.java, ImmutableCollections.java), run by the own checker and JBMC; the interpreter: interp::ImmutableList";

/// Every operation of the values models, with its evidence. An operation not here is outside the models: a named
/// gap where a check reaches it.
pub const OPERATIONS: &[OperationEvidence] = &[
    OperationEvidence {
        operation: "ldc of a java.lang.String constant",
        family: Family::String,
        source: "the own checker: bmc::Engine's literal, one interned object with its content; the interpreter: interp::Machine's literal",
        admits: "a literal's code units as the class file holds them: NUL, surrogate pairs and isolated surrogates kept (classfile::ConstantPool::utf16, BootstrapArg::Units)",
        throws: &[],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["literalUnit", "literalInterned", "literalLoneSurrogate", "literalsOfLoneSurrogates"],
        calls: &[],
    },
    OperationEvidence {
        operation: "invokedynamic makeConcatWithConstants (java.lang.invoke.StringConcatFactory)",
        family: Family::String,
        source: "the own checker: bmc::Engine::concatenation; the interpreter: its string concatenation over interp::JStr",
        admits: "Strings, null (as \"null\"), chars and the recipe's constants, in order",
        throws: &[],
        leaves_out: &[
            "the content of a number, a boolean or an object made into a String: the result has none, and asking for it ends the path with no verdict",
            "the content of a result that could pass bmc::MAX_STRING_CONTENT code units: a named limit, never a truncated String",
        ],
        level: EvidenceLevel::Tested,
        sampled_by: &["concatenated", "withChar"],
        calls: &[],
    },
    OperationEvidence {
        operation: "java.lang.String.length()I",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "a String with content: a parameter up to its bound, a literal, a concatenation within the cap",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["length", "lengthThroughCharSequence"],
        calls: &["length()I"],
    },
    OperationEvidence {
        operation: "java.lang.String.isEmpty()Z",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "a String with content",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["isEmpty", "isEmptyThroughCharSequence"],
        calls: &["isEmpty()Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.isBlank()Z",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a bounded String of ASCII units, including empty",
        throws: &[NPE],
        leaves_out: &["symbolic verification of a string containing non-ASCII code units"],
        level: EvidenceLevel::Tested,
        sampled_by: &["isBlank"],
        calls: &["isBlank()Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.charAt(I)C",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "a String with content and any int index",
        throws: &["java.lang.StringIndexOutOfBoundsException", NPE],
        leaves_out: &["the exception's message"],
        level: EvidenceLevel::Tested,
        sampled_by: &["charAt", "charAtThroughCharSequence"],
        calls: &["charAt(I)C"],
    },
    OperationEvidence {
        operation: "java.lang.String.equals(Ljava/lang/Object;)Z",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "a String with content, and as the argument the same object, null, an object of another class, or a String with content",
        throws: &[NPE],
        leaves_out: &["a String argument with no content (a number made into a String), which is a named gap"],
        level: EvidenceLevel::Tested,
        sampled_by: &["equalsContent", "equalsItself", "equalsAnotherClass", "equalNotSame", "equalsThroughObject"],
        calls: &["equals(Ljava/lang/Object;)Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.equalsIgnoreCase(Ljava/lang/String;)Z", family: Family::String, source: STRINGS_SOURCE,
        admits: "a String with content, and as the argument null or a String with content, by the case of the letters below U+0100",
        throws: &[NPE], leaves_out: &["a unit from U+0100 on beside another one, where no other place tells the two Strings apart"],
        level: EvidenceLevel::Tested, sampled_by: &["sameButForCase"], calls: &["equalsIgnoreCase(Ljava/lang/String;)Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.compareToIgnoreCase(Ljava/lang/String;)I", family: Family::String, source: STRINGS_SOURCE,
        admits: "two Strings with content, by the small forms of A to Z, called on one of them or through String.CASE_INSENSITIVE_ORDER",
        throws: &[NPE], leaves_out: &["a unit from U+0080 on beside another one, where no earlier place tells the two Strings apart"],
        level: EvidenceLevel::Tested, sampled_by: &["orderedButForCase", "orderedByTheComparator"], calls: &["compareToIgnoreCase(Ljava/lang/String;)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.startsWith(Ljava/lang/String;I)Z", family: Family::String, source: STRINGS_SOURCE,
        admits: "two UTF-16 strings and any signed offset, including the empty prefix at the end",
        throws: &[NPE], leaves_out: &["negative offset with a null prefix without the selected JDK's early false return"],
        level: EvidenceLevel::Tested, sampled_by: &["prefixAt"], calls: &["startsWith(Ljava/lang/String;I)Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.startsWith(Ljava/lang/String;)Z",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "a String with content, and a String with content or null as the prefix",
        throws: &[NPE],
        leaves_out: &["startsWith(String, int)"],
        level: EvidenceLevel::Tested,
        sampled_by: &["startsWith"],
        calls: &["startsWith(Ljava/lang/String;)Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.<init>([CII)V", family: Family::String, source: STRINGS_SOURCE,
        admits: "a freshly constructed String copies the requested offset and count from a known UTF-16 array",
        throws: &[NPE, "java.lang.StringIndexOutOfBoundsException"], leaves_out: &[], level: EvidenceLevel::Tested,
        sampled_by: &["copiedRange"], calls: &["<init>([CII)V"],
    },
    OperationEvidence {
        operation: "java.lang.String.codePointAt(I)I", family: Family::String, source: STRINGS_SOURCE,
        admits: "a UTF-16 String and any int index; a high surrogate combines only with its following low surrogate",
        throws: &[NPE, "java.lang.StringIndexOutOfBoundsException"], leaves_out: &[], level: EvidenceLevel::Tested,
        sampled_by: &["codePointAtUnit"], calls: &["codePointAt(I)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.getChars(II[CI)V", family: Family::String, source: STRINGS_SOURCE,
        admits: "proven source and destination ranges, copying raw UTF-16 units and preserving every other destination cell",
        throws: &[NPE], leaves_out: &["a range whose validity depends on the input or is false"], level: EvidenceLevel::Tested,
        sampled_by: &["copiedUnits", "unitsInLongBuffer"], calls: &["getChars(II[CI)V"],
    },
    OperationEvidence {
        operation: "java.lang.String.toCharArray()[C", family: Family::String, source: STRINGS_SOURCE,
        admits: "a fresh, independently mutable char array of every UTF-16 unit, including the empty string and isolated surrogates",
        throws: &[NPE], leaves_out: &[], level: EvidenceLevel::Tested,
        sampled_by: &["separateUnits"], calls: &["toCharArray()[C"],
    },
    OperationEvidence {
        operation: "java.lang.String.endsWith(Ljava/lang/String;)Z",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content, and a String with content or null as the suffix",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["endsWith"],
        calls: &["endsWith(Ljava/lang/String;)Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.indexOf(I)I",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content and any int: a code unit, a supplementary code point as its surrogate pair, and -1 for a value that is no code point",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["indexOfChar"],
        calls: &["indexOf(I)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.lastIndexOf(I)I",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content and any int: the last index of a code unit, or of a supplementary code point's surrogate pair, and -1 for none and for a value that is no code point",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["lastIndexOfChar"],
        calls: &["lastIndexOf(I)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.lastIndexOf(II)I",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "any code point and signed start: the last matching UTF-16 start index no greater than fromIndex, or -1; a supplementary pair may end past fromIndex",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["lastIndexOfCharFrom"],
        calls: &["lastIndexOf(II)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.indexOf(II)I",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content, any int as the character and any int as the start: below zero is zero, at or past the length finds nothing",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["indexOfCharFrom"],
        calls: &["indexOf(II)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.indexOf(Ljava/lang/String;)I",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content, and a String with content or null to find: the empty String is found at 0",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["indexOfString"],
        calls: &["indexOf(Ljava/lang/String;)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.indexOf(Ljava/lang/String;I)I",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content, a String with content or null to find, and any int as the start: below zero is zero, past the length is the length, where the empty String is still found",
        throws: &[NPE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["indexOfStringFrom"],
        calls: &["indexOf(Ljava/lang/String;I)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.concat(Ljava/lang/String;)Ljava/lang/String;",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "bounded UTF-16 receiver and suffix, including isolated surrogates; an empty suffix returns the receiver",
        throws: &[NPE],
        leaves_out: &["concatenations above the checker's content bound"],
        level: EvidenceLevel::Tested,
        sampled_by: &["concatUnits"],
        calls: &["concat(Ljava/lang/String;)Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.substring(I)Ljava/lang/String;",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content and any int: the String itself from 0, the literal \"\" from its length, a new String between",
        throws: &[NPE, SIOOBE],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["substringFrom"],
        calls: &["substring(I)Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.substring(II)Ljava/lang/String;",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String with content and any two ints: the String itself for its whole range, the literal \"\" for any other empty range, a new String otherwise",
        throws: &[NPE, SIOOBE],
        leaves_out: &["subSequence(int, int)"],
        level: EvidenceLevel::Tested,
        sampled_by: &["substring"],
        calls: &["substring(II)Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.intern()Ljava/lang/String;",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "the same receiver for a String already established as the JVM canonical literal",
        throws: &[NPE],
        leaves_out: &["the identity of a canonical instance for any other receiver"],
        level: EvidenceLevel::Tested,
        sampled_by: &["canonicalLiteral"],
        calls: &["intern()Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.trim()Ljava/lang/String;",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a bounded UTF-16 string, its original receiver when unchanged, and the units between the first and last unit above U+0020",
        throws: &[NPE],
        leaves_out: &["whether a changed result shares the identity of a different String with the same contents"],
        level: EvidenceLevel::Tested,
        sampled_by: &["trimmedUnits"],
        calls: &["trim()Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.toLowerCase()Ljava/lang/String;",
        family: Family::String,
        source: STRINGS_SOURCE,
        admits: "a String whose code units are all ASCII: A to Z lowered, and the String itself when it has none, I lowered to U+0131 where the default locale is Turkish or Azeri. The default is the Locale the path set last with Locale.setDefault(Locale), one of Locale's constants or of Locale.forLanguageTag of a constant plain tag (bmc::locale); where the path set none, the JVM's own, taken to be none of tr, az and lt (bmc::strings::LOCALE_ASSUMPTION, which a statement lists)",
        throws: &[NPE],
        leaves_out: &["a String with a code unit outside ASCII, lowered by Unicode's tables, its context (a final sigma) and the locale's rules: a named gap", "a default that is a Locale the engine knows nothing of (one a JDK call it does not model made): a named gap", "the JVM's own default locale where its language is tr, az or lt: assumed away, and stated", "a default set through Locale.setDefault(Locale.Category, Locale), which toLowerCase() does not read, and Locale.getDefault(): the JDK calls they were"],
        level: EvidenceLevel::Tested,
        sampled_by: &["toLowerCase", "toLowerCaseUnder"],
        calls: &["toLowerCase()Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.toLowerCase(Ljava/util/Locale;)Ljava/lang/String;",
        family: Family::String,
        source: LOCALE_SOURCE,
        admits: "a String whose code units are all ASCII and a Locale that is one of Locale's constants or Locale.forLanguageTag of a constant tag of the plain form (a language, then optionally a script, then optionally a region): A to Z lowered, I to U+0131 where the language is tr or az, and the String itself when it has no capital",
        throws: &[NPE],
        leaves_out: &["a String with a code unit outside ASCII: a named gap", "any other Locale (new Locale(...), a builder's, a tag with a variant or an extension): the JDK calls they were", "whether two Locales are one object: a comparison of two by reference is refused"],
        level: EvidenceLevel::Tested,
        sampled_by: &["toLowerCaseIn"],
        calls: &["toLowerCase(Ljava/util/Locale;)Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.split(Ljava/lang/String;I)[Ljava/lang/String;",
        family: Family::String,
        source: REGEX_SOURCE,
        admits: "a String with content, a constant regex of one character that stands for itself or of a backslash and one character that is no ASCII letter or digit (the JDK's own fast path), and a negative constant limit: every part kept, each as substring makes it, and the String itself as the one part where the character does not occur. At zero limit, including split(String), the native checker splits concrete UTF-16 text at the fast-path character or at a separator surrounded by Java regex whitespace; it discards trailing empty pieces",
        throws: &[NPE],
        leaves_out: &["positive limits, unsupported regular expressions and symbolic text at limit zero; the default-limit native boundary cases run in claims.SpringStartup"],
        level: EvidenceLevel::Tested,
        sampled_by: &["split", "splitByNull"],
        calls: &["split(Ljava/lang/String;I)[Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.split(Ljava/lang/String;)[Ljava/lang/String;",
        family: Family::String,
        source: REGEX_SOURCE,
        admits: "concrete UTF-16 text split at a fast-path literal or at a comma, colon, semicolon, less-than, equals or greater-than sign surrounded on both sides by Java default-regex whitespace; a miss retains the receiver, leading empty pieces survive and trailing empty pieces are removed",
        throws: &[NPE],
        leaves_out: &["symbolic text, other regex forms and the interpreter's regex calls"],
        level: EvidenceLevel::Tested,
        sampled_by: &["splitDefault"],
        calls: &["split(Ljava/lang/String;)[Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.chars()Ljava/util/stream/IntStream;",
        family: Family::String,
        source: STREAM_SOURCE,
        admits: "a String with content: its code units in order, each zero-extended to an int, as a sequential stream of the stream models",
        throws: &[NPE],
        leaves_out: &["the stream's methods beyond the models' (lib/models/java/util/stream): each is the JDK call it names, a gap", "codePoints()"],
        level: EvidenceLevel::Tested,
        sampled_by: &["chars"],
        calls: &["chars()Ljava/util/stream/IntStream;"],
    },
    OperationEvidence {
        operation: "java.lang.String.getBytes(Ljava/nio/charset/Charset;)[B",
        family: Family::String,
        source: BYTES_SOURCE,
        admits: "a String with content and StandardCharsets.UTF_8: a new byte array of the String's UTF-8 encoding, one byte for a unit below 0x80, two below 0x800, four for a high surrogate followed by a low one, the one byte '?' for a surrogate in no such pair, three for any other unit; with StandardCharsets.US_ASCII, its US-ASCII encoding: a unit below 0x80 is that byte, a high surrogate followed by a low one is one '?', and any other unit '?'",
        throws: &[NPE],
        leaves_out: &["any other charset: the JDK call it names, a gap", "getBytes(), and a String with no content"],
        level: EvidenceLevel::Tested,
        sampled_by: &["getBytes", "getBytesByNull", "getBytesAscii"],
        calls: &["getBytes(Ljava/nio/charset/Charset;)[B"],
    },
    OperationEvidence {
        operation: "java.lang.String.getBytes(Ljava/lang/String;)[B",
        family: Family::String,
        source: BYTES_SOURCE,
        admits: "a String with content and a constant charset name Charset.forName takes for UTF-8 (UTF-8, UTF8 or unicode-1-1-utf-8, in any case of ASCII letters): the encoding getBytes(UTF_8) gives",
        throws: &[NPE],
        leaves_out: &["any other name, and one that is not a constant: the JDK call it names, a gap (a name the JDK has no charset for throws UnsupportedEncodingException)", "a String with no content"],
        level: EvidenceLevel::Tested,
        sampled_by: &["getBytesNamed", "getBytesNamedNull"],
        calls: &["getBytes(Ljava/lang/String;)[B"],
    },
    OperationEvidence {
        operation: "java.lang.String.matches(Ljava/lang/String;)Z",
        family: Family::String,
        source: REGEX_SOURCE,
        admits: "a String with content and a constant regular expression of the checker's syntax (bmc/regex.rs: characters, escapes, classes and their negations and ranges, the shorthands of ASCII, groups, alternatives, the quantifiers ? * + and {n}, {n,}, {n,m}, the anchors \\A, ^ and \\z): whether it matches the whole String",
        throws: &[NPE],
        leaves_out: &["any other regex (a reluctant or possessive quantifier, a back reference, look-around, $, a flag, a Unicode class) and one that is not a constant: refused or the JDK call it names, never matched", "an input with a surrogate unit where the expression has something a surrogate could match (a dot, but for one `.*` that ends the expression, which takes the rest of the input by unit as by code point; a negated class; a class with one in a range): the JDK call it names, a gap, since the JDK matches by code point", "what a group captured"],
        level: EvidenceLevel::Tested,
        sampled_by: &["matches", "matchesByNull"],
        calls: &["matches(Ljava/lang/String;)Z"],
    },
    OperationEvidence {
        operation: "java.lang.String.toString()Ljava/lang/String;",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "any String, by whatever class the call names (Object, CharSequence): the String itself",
        throws: &[NPE],
        leaves_out: &["toString of any other object: the JDK call it names, a gap"],
        level: EvidenceLevel::Tested,
        sampled_by: &["toString", "toStringAsObject"],
        calls: &["toString()Ljava/lang/String;"],
    },
    OperationEvidence {
        operation: "java.lang.String.compareTo(Ljava/lang/String;)I",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "two bounded strings of UTF-16 code units; the signed difference of the first unequal unsigned units or the length difference after a common prefix",
        throws: &[NPE],
        leaves_out: &["a String whose content is unavailable"],
        level: EvidenceLevel::Tested,
        sampled_by: &["compareUnits"],
        calls: &["compareTo(Ljava/lang/String;)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.compareTo(Ljava/lang/Object;)I",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "the erased bridge casts its argument to String before comparing UTF-16 content",
        throws: &[NPE, "java.lang.ClassCastException"],
        leaves_out: &["a receiver whose runtime class is unknown"],
        level: EvidenceLevel::Tested,
        sampled_by: &["compareBridge"],
        calls: &["compareTo(Ljava/lang/Object;)I"],
    },
    OperationEvidence {
        operation: "java.lang.String.hashCode()I",
        family: Family::String,
        source: STRING_SOURCE,
        admits: "a String with content: s[0]*31^(n-1) + ... + s[n-1] over its code units in int arithmetic, 0 for the empty String",
        throws: &[NPE],
        leaves_out: &["a String with no content (a number made into a String), which is a named gap"],
        level: EvidenceLevel::Tested,
        sampled_by: &["hashCode", "hashCodeOfConcatenation", "hashCodeThroughObject"],
        calls: &["hashCode()I"],
    },
    OperationEvidence {
        operation: "java.util.List.of: its fixed forms, () to (E, E, E, E, E, E, E, E, E, E)",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "0 to 10 elements, any two of which may be one object; the elements are the objects given, never copies",
        throws: &[NPE],
        leaves_out: &[
            "the identity of a list beyond the pinned JDK's: List.of() is the one empty list, and any other a fresh list, as JDK 25.0.5 makes them",
        ],
        level: EvidenceLevel::Tested,
        sampled_by: &["ofWithNull", "ofKeepsDuplicates", "elementsAreTheObjects", "emptyIsShared", "otherwiseFresh"],
        calls: &[
            "of()Ljava/util/List;",
            "of(Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
            "of(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/util/List;",
        ],
    },
    OperationEvidence {
        operation: "java.util.List.of([Ljava/lang/Object;)Ljava/util/List;", family: Family::List, source: LIST_SOURCE,
        admits: "a caller-owned reference array, including repeated references; replacing a slot has no effect on the list and mutating an element is visible",
        throws: &[NPE], leaves_out: &["canonical empty-list identity is scoped to the tested JDK and list models"],
        level: EvidenceLevel::Tested, sampled_by: &["callerArray"], calls: &["of([Ljava/lang/Object;)Ljava/util/List;"],
    },
    OperationEvidence {
        operation: "java.util.List.contains, indexOf and lastIndexOf", family: Family::List, source: LIST_SOURCE,
        admits: "search by the query object's equals method, in order for contains and indexOf and in reverse order for lastIndexOf",
        throws: &[NPE], leaves_out: &["an unmodelled equals implementation keeps its own proof boundary"],
        level: EvidenceLevel::Tested, sampled_by: &["searchOrder"],
        calls: &["contains(Ljava/lang/Object;)Z", "indexOf(Ljava/lang/Object;)I", "lastIndexOf(Ljava/lang/Object;)I"],
    },
    OperationEvidence {
        operation: "java.util.List.copyOf(Ljava/util/Collection;)Ljava/util/List;",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "a list of the family, which it returns itself, or null",
        throws: &[NPE],
        leaves_out: &["every other Collection: copyOf of one (an ArrayList) reaches its JDK calls, named gaps"],
        level: EvidenceLevel::Tested,
        sampled_by: &["copyOfIsTheList"],
        calls: &["copyOf(Ljava/util/Collection;)Ljava/util/List;"],
    },
    OperationEvidence {
        operation: "java.util.List.size()I",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "a list of the family",
        throws: &[],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["size"],
        calls: &["size()I"],
    },
    OperationEvidence {
        operation: "java.util.List.isEmpty()Z",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "a list of the family",
        throws: &[],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["isEmptyList"],
        calls: &["isEmpty()Z"],
    },
    OperationEvidence {
        operation: "java.util.List.get(I)Ljava/lang/Object;",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "a list of the family and any int index",
        throws: &["java.lang.IndexOutOfBoundsException", "java.lang.ArrayIndexOutOfBoundsException"],
        leaves_out: &["the exception's message", "the interpreter's getClass of a list of one or two, which names ListN (the replay's, not the checker's)"],
        level: EvidenceLevel::Tested,
        sampled_by: &["get"],
        calls: &["get(I)Ljava/lang/Object;"],
    },
    OperationEvidence {
        operation: "java.util.List.iterator()Ljava/util/Iterator; with Iterator.hasNext()Z and next()Ljava/lang/Object;",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "a list of the family: the enhanced for's path",
        throws: &["java.util.NoSuchElementException"],
        leaves_out: &["listIterator, forEach and the other ways of walking a list"],
        level: EvidenceLevel::Tested,
        sampled_by: &["iterated", "nextPastTheEnd"],
        calls: &["iterator()Ljava/util/Iterator;", "hasNext()Z", "next()Ljava/lang/Object;"],
    },
    OperationEvidence {
        operation: "java.util.List's changes: add(Ljava/lang/Object;)Z, set(ILjava/lang/Object;)Ljava/lang/Object;, remove(I)Ljava/lang/Object;, clear()V, Iterator.remove()V",
        family: Family::List,
        source: LIST_SOURCE,
        admits: "a list of the family, empty included: each change is refused",
        throws: &["java.lang.UnsupportedOperationException"],
        leaves_out: &["the other changes (addAll, removeIf, sort and the like), which the models refuse as written but no case samples"],
        level: EvidenceLevel::Tested,
        sampled_by: &["add", "set", "removeAt", "clear", "iteratorRemove"],
        calls: &[
            "add(Ljava/lang/Object;)Z",
            "set(ILjava/lang/Object;)Ljava/lang/Object;",
            "remove(I)Ljava/lang/Object;",
            "clear()V",
            "remove()V",
        ],
    },
    OperationEvidence {
        operation: "java.util.HashMap.<init>()V and <init>(I)V",
        family: Family::Map,
        source: MAP_SOURCE,
        admits: "no argument, or any int as the initial capacity: an empty map",
        throws: &[IAE],
        leaves_out: &["the capacity itself, which nothing observes", "the exception's message"],
        level: EvidenceLevel::Tested,
        sampled_by: &["mapNew", "mapOfCapacity"],
        calls: &["<init>()V", "<init>(I)V"],
    },
    OperationEvidence {
        operation: "java.util.HashMap.put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;",
        family: Family::Map,
        source: MAP_SOURCE,
        admits: "a map of the model; as the key a String with content or null, as the value any reference or null: a key equal to one held replaces its value and returns the old one, another is added and returns null",
        throws: &[],
        leaves_out: &["a key whose hashCode or equals is a gap (Object's own hashCode), named where it is called"],
        level: EvidenceLevel::Tested,
        sampled_by: &["mapPut", "mapPutReplaces", "mapPutNullKey"],
        calls: &["put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"],
    },
    OperationEvidence {
        operation: "java.util.HashMap.get(Ljava/lang/Object;)Ljava/lang/Object;",
        family: Family::Map,
        source: MAP_SOURCE,
        admits: "a map of the model, called as a HashMap or as the Map it is; as the key a String with content, held or not, another object of the same content, or null",
        throws: &[],
        leaves_out: &["a key whose hashCode or equals is a gap, named where it is called"],
        level: EvidenceLevel::Tested,
        sampled_by: &["mapGet", "mapGetEqualKey", "mapGetNullKey", "mapGetNullValue", "mapGetCollidingKeys"],
        calls: &["get(Ljava/lang/Object;)Ljava/lang/Object;"],
    },
    OperationEvidence {
        operation: "java.util.HashMap.containsKey(Ljava/lang/Object;)Z",
        family: Family::Map,
        source: MAP_SOURCE,
        admits: "a map of the model; as the key a String with content or null: true for a key held with a null value too",
        throws: &[],
        leaves_out: &["a key whose hashCode or equals is a gap, named where it is called"],
        level: EvidenceLevel::Tested,
        sampled_by: &["mapContainsKey", "mapContainsNullValued"],
        calls: &["containsKey(Ljava/lang/Object;)Z"],
    },
    OperationEvidence {
        operation: "java.util.HashMap.size()I",
        family: Family::Map,
        source: MAP_SOURCE,
        admits: "a map of the model: the number of its keys, a key put twice counted once",
        throws: &[],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["mapSize"],
        calls: &["size()I"],
    },
    OperationEvidence {
        operation: "java.util.HashMap.isEmpty()Z",
        family: Family::Map,
        source: MAP_SOURCE,
        admits: "a map of the model",
        throws: &[],
        leaves_out: &[],
        level: EvidenceLevel::Tested,
        sampled_by: &["mapIsEmpty"],
        calls: &["isEmpty()Z"],
    },
    OperationEvidence {
        operation: "java.util.Objects.requireNonNull(Ljava/lang/Object;)Ljava/lang/Object; and (Ljava/lang/Object;Ljava/lang/String;)Ljava/lang/Object;",
        family: Family::Call,
        source: CALLS_SOURCE,
        admits: "any reference, with or without a message: the reference itself, or a NullPointerException for null",
        throws: &[NPE],
        leaves_out: &["the exception's message", "the form with a message supplier"],
        level: EvidenceLevel::Tested,
        sampled_by: &["requireNonNull", "requireNonNullWithMessage"],
        calls: &["requireNonNull(Ljava/lang/Object;)Ljava/lang/Object;", "requireNonNull(Ljava/lang/Object;Ljava/lang/String;)Ljava/lang/Object;"],
    },
    OperationEvidence {
        operation: "java.util.regex.Pattern.compile(Ljava/lang/String;)Ljava/util/regex/Pattern;",
        family: Family::Call,
        source: CALLS_SOURCE,
        admits: "null, or a constant regular expression of the plain form (jdk_facts::plain_regex: characters that stand for themselves, each followed by at most one of + * ?, ^ first and $ last), which the JDK compiles whatever it is: a new Pattern each time; in the own checker also a constant of its regex syntax with a class, a group, alternatives or a counted quantifier (bmc/regex.rs)",
        throws: &[NPE],
        leaves_out: &["every other regular expression, and one that is not a constant: a named gap, since whether it compiles is the JDK's parser's to say", "the Pattern's content, but for matcher(..).matches() on one the own checker compiled from its regex syntax: its methods are the JDK calls they name, each a gap"],
        level: EvidenceLevel::Tested,
        sampled_by: &["patternCompile", "patternsAreFresh", "patternMatches"],
        calls: &["compile(Ljava/lang/String;)Ljava/util/regex/Pattern;"],
    },
];

/// Whether a call `name(descriptor)` into the list models, from outside them, is one a list record of [`OPERATIONS`]
/// samples. Any other the models implement (`equals`, `hashCode`, `toArray`, `addAll` or `sort`) is outside the models: the own checker and its gap scan meet it as the JDK call it is, a
/// named gap under strict ([`crate::bmc::gaps::outside_the_list_records`]), instead of running bytecode no case
/// samples. The models' own calls among themselves (`contains` calling `indexOf`, `next` calling `get`) are theirs.
pub fn samples_list_call(name: &str, descriptor: &str) -> bool {
    OPERATIONS.iter().filter(|r| r.family == Family::List).flat_map(|r| r.calls).any(|c| c.strip_prefix(name).is_some_and(|d| d == descriptor))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::classpath::ClassPath;

    #[test]
    fn each_operation_has_one_record_of_its_family_tested_never_proved_and_serialized_with_its_cases() {
        let mut names: Vec<&str> = OPERATIONS.iter().map(|r| r.operation).collect();
        names.sort();
        names.dedup();
        assert_eq!(names.len(), OPERATIONS.len(), "one record per operation");
        for record in OPERATIONS {
            assert_eq!(record.level, EvidenceLevel::Tested, "{}", record.operation);
            assert_eq!(record.model().jdk, record.jdk());
            let json = serde_json::to_value(record).unwrap();
            assert_eq!(json["level"], "tested");
            assert!(json["sampled_by"].as_array().is_some_and(|c| !c.is_empty()), "{}", record.operation);
        }
        assert_eq!(OPERATIONS.iter().filter(|r| r.family == Family::String).count(), 39);
        assert!(OPERATIONS.iter().any(|r| r.family == Family::List && r.throws.contains(&"java.lang.ArrayIndexOutOfBoundsException")));
    }

    /// The calls a record names are its own: a String record's is its operation, each a method the checker models
    /// on content; a list record's are methods the list models implement with code. A list call runs on the models
    /// only where a record names it, and only from outside them is any other one a gap.
    #[test]
    fn a_list_call_runs_on_the_models_only_where_a_record_samples_it() {
        for record in OPERATIONS {
            match (record.family, record.operation.strip_prefix("java.lang.String.")) {
                (Family::String, Some(member)) => {
                    assert_eq!(record.calls, [member], "{}", record.operation);
                    let (name, descriptor) = member.split_at(member.find('(').unwrap());
                    assert!(crate::bmc::models_string_method(STRING, name, descriptor)
                        || name == "<init>" && crate::bmc::gaps::modelled_jdk_call(STRING, name, descriptor), "{member}");
                }
                (Family::String, None) => assert!(record.calls.is_empty(), "{}: an instruction", record.operation),
                (Family::List | Family::Map | Family::Call, _) => assert!(!record.calls.is_empty(), "{}", record.operation),
            }
        }
        // The HashMap model has code for exactly the calls its records name, so that a method no case samples is
        // the JDK call it names; and the reference calls are the ones the checker reproduces.
        let map: Vec<&str> = OPERATIONS.iter().filter(|r| r.family == Family::Map).flat_map(|r| r.calls).copied().collect();
        let model = crate::models::class("java/util/HashMap").unwrap().unwrap();
        let mut modelled: Vec<String> = model.methods.iter().filter(|m| m.code.is_some() && !m.is_private()).map(|m| format!("{}{}", m.name, m.descriptor)).collect();
        modelled.sort();
        let mut named: Vec<String> = map.iter().map(|c| c.to_string()).collect();
        named.sort();
        assert_eq!(modelled, named, "the HashMap model's methods and its records' calls");
        for (record, owner) in OPERATIONS.iter().filter(|r| r.family == Family::Call).map(|r| (r, r.operation.split_once('(').unwrap().0.rsplit_once('.').unwrap().0.replace('.', "/"))) {
            for call in record.calls {
                let (name, descriptor) = call.split_at(call.find('(').unwrap());
                assert!(crate::bmc::models_jdk_reference_static(&owner, name, descriptor), "{}", record.operation);
            }
        }
        let models: Vec<crate::classfile::ClassFile> = crate::models::MODELS.iter().filter(|m| crate::models::of_the_list_family(m.name)).map(|m| crate::models::class(m.name).unwrap().unwrap()).collect();
        assert_eq!(models.len(), 6, "List, ImmutableCollections and its four list classes");
        for call in OPERATIONS.iter().filter(|r| r.family == Family::List).flat_map(|r| r.calls) {
            let (name, descriptor) = call.split_at(call.find('(').unwrap());
            assert!(models.iter().any(|cf| cf.method(name, descriptor).is_some_and(|m| m.code.is_some())), "{call}: no list model implements it");
            assert!(samples_list_call(name, descriptor), "{call}");
        }
        let object = "Ljava/lang/Object;";
        assert!(samples_list_call("of", &format!("({})Ljava/util/List;", object.repeat(10))));
        for (name, descriptor) in [("equals", "(Ljava/lang/Object;)Z"), ("hashCode", "()I"), ("remove", "(Ljava/lang/Object;)Z"), ("addAll", "(Ljava/util/Collection;)Z"), ("sort", "(Ljava/util/Comparator;)V"), ("toArray", "()[Ljava/lang/Object;"), ("length", "()I"), ("get", "(J)Ljava/lang/Object;")] {
            assert!(!samples_list_call(name, descriptor), "{name}{descriptor}");
            assert!(crate::bmc::gaps::outside_the_list_records("shop/Basket", "java/util/ImmutableCollections$AbstractImmutableList", name, descriptor));
            assert!(!crate::bmc::gaps::outside_the_list_records("java/util/ImmutableCollections$ListN", "java/util/ImmutableCollections$AbstractImmutableList", name, descriptor), "the models' own calls");
            assert!(!crate::bmc::gaps::outside_the_list_records("shop/Basket", "shop/Line", name, descriptor), "an application method");
        }
        assert!(!crate::bmc::gaps::outside_the_list_records("shop/Basket", "java/util/ImmutableCollections$ListN", "get", "(I)Ljava/lang/Object;"));
    }

    #[test]
    fn a_string_has_its_adapter_and_a_list_is_refused_by_name_where_its_element_class_is_unknown() {
        let string = adapter(&Type::Object(STRING.into()), 8).expect("a regression check takes a String");
        let d = string.domain();
        assert_eq!((d.kind.clone(), d.nullable, d.max_length), (ValueKind::String {}, false, 8));
        assert_eq!(d.model, string_model());
        let ty = Type::Object(LIST.into());
        assert!(is_adapted(&ty));
        // A regression check makes its list parameter's adapter from the element class its signature names; the
        // type alone names none, so everywhere else a list is refused.
        let list = adapter(&ty, 8).err().expect("a list's adapter needs its element class");
        assert_eq!(list.part, Part::Values);
        assert!(list.what.contains("a regression check takes a list parameter") && list.what.contains("values::ListAdapter"), "{list}");
        assert!(list.what.contains("no other place a list is met takes one yet"), "{list}");
        assert!(is_list(&ty) && !is_list(&Type::Object(STRING.into())));
        assert!(is_adapted(&Type::Object(STRING.into())) && is_string(&Type::Object(STRING.into())));
        assert!(!is_adapted(&Type::Int) && !is_adapted(&Type::Object("shop/Quote".into())));
        assert_eq!(string_units(&["86".into(), "55296".into()]), Ok(vec![86, 0xd800]));
        assert!(string_units(&["65536".into()]).is_err() && string_units(&["-1".into()]).is_err());
    }

    #[test]
    fn a_strings_domain_states_its_bound_and_its_models_evidence() {
        let a = StringAdapter::new(5, true);
        let d = a.domain();
        assert_eq!((d.kind.clone(), d.nullable, d.max_length), (ValueKind::String {}, true, 5));
        assert_eq!(d.model.level, EvidenceLevel::Tested, "sampled conformance is tested, never proved");
        assert_eq!(d.model.jdk, STRING_MODEL_JDK);
        assert!(d.model.leaves_out.iter().any(|l| l.contains("MAX_STRING_CONTENT")));
        let mut p = crate::bmc::Parameters::default();
        a.bound(&mut p);
        assert_eq!(p.max_string_length, Some(5));
        // The domain is the shared type, and writes back the same.
        let json = serde_json::to_value(d).unwrap();
        assert_eq!(serde_json::from_value::<ValueDomain>(json).unwrap(), *d);
    }

    fn raw(units: &[u16]) -> Option<Vec<String>> {
        Some(units.iter().map(u16::to_string).collect())
    }

    #[test]
    fn a_witnessed_string_is_its_code_units_null_or_an_earlier_argument_and_never_cut() {
        let a = StringAdapter::new(3, true);
        let arrays = BTreeMap::from([(0, raw(&[0xD800, 0, 0xDE00])), (1, None), (3, raw(&[1, 2, 3, 4])), (4, Some(vec!["65536".into()]))]);
        let same = BTreeMap::from([(2, 0)]);
        assert_eq!(a.read(&arrays, &same, 0).unwrap(), Witnessed::Value(WitnessValue::String { units: vec![0xD800, 0, 0xDE00] }));
        assert_eq!(a.read(&arrays, &same, 1).unwrap(), Witnessed::Value(WitnessValue::Null {}));
        assert_eq!(a.read(&arrays, &same, 2).unwrap(), Witnessed::SameAs(0));
        let long = a.read(&arrays, &same, 3).unwrap_err();
        assert!(long.what.contains("4 code units, beyond the domain's bound of 3"), "{long}");
        assert!(a.read(&arrays, &same, 4).unwrap_err().what.contains("not a code unit"));
        assert!(a.read(&arrays, &same, 5).unwrap_err().what.contains("has none"));
        let strict = StringAdapter::new(3, false);
        assert!(strict.read(&arrays, &same, 1).unwrap_err().what.contains("isn't nullable"));
    }

    #[test]
    fn a_string_rebuilt_on_the_interpreter_encodes_as_the_same_code_units_and_nothing_longer_is_cut() {
        let cp = ClassPath::new().with_default_jdk();
        let mut m = Machine::new(&cp);
        let a = StringAdapter::new(4, true);
        let none = Nodes::new();
        for units in [vec![], vec![0], vec![0xD83D, 0xDE00], vec![0xDC00, 0xD800, 0xFFFF, 0x41]] {
            let w = WitnessValue::String { units: units.clone() };
            let v = a.rebuild(&mut m, &w, &none).unwrap();
            assert_eq!(m.units_of(v).unwrap().units(), &units[..]);
            assert_eq!(a.encode(&m, v, &none).unwrap(), w);
        }
        assert_eq!(a.rebuild(&mut m, &WitnessValue::Null {}, &none).unwrap(), Value::Null);
        assert_eq!(a.encode(&m, Value::Null, &none).unwrap(), WitnessValue::Null {});
        let five = WitnessValue::String { units: vec![1; 5] };
        assert!(a.rebuild(&mut m, &five, &none).unwrap_err().what.contains("beyond the domain's bound of 4"));
        let long = m.new_string(JStr::from_units(vec![1; 5]));
        assert!(a.encode(&m, long, &none).unwrap_err().what.contains("never cut"));
        assert!(a.encode(&m, Value::Int(3), &none).is_err());
        assert!(a.rebuild(&mut m, &WitnessValue::Node { id: 1 }, &none).is_err());
        let strict = StringAdapter::new(4, false);
        assert!(strict.encode(&m, Value::Null, &none).is_err() && strict.rebuild(&mut m, &WitnessValue::Null {}, &none).is_err());
    }

    fn line() -> ElementKind {
        ElementKind::Object { class: "basket.Line".into() }
    }

    #[test]
    fn a_lists_domain_states_its_element_class_bound_and_the_models_digest() {
        let a = ListAdapter::new(line(), 3, false).unwrap();
        let d = a.domain();
        assert_eq!((d.kind.clone(), d.nullable, d.max_length), (ValueKind::List { element: line() }, false, 3));
        assert_eq!(a.element_class(), "basket.Line");
        assert_eq!(d.model.level, EvidenceLevel::Tested, "sampled conformance is tested, never proved");
        assert_eq!(d.model.jdk, LIST_MODEL_JDK);
        let digest = list_model_digest();
        assert_eq!(digest.len(), 64);
        assert!(d.model.source.contains(&digest), "the model's identity holds its bytecode's digest: {}", d.model.source);
        assert!(d.model.leaves_out.iter().any(|l| l.contains("ArrayList")) && d.model.leaves_out.iter().any(|l| l.contains("getClass")));
        let json = serde_json::to_value(d).unwrap();
        assert_eq!(serde_json::from_value::<ValueDomain>(json).unwrap(), *d);
        // Lists of Strings, and lists past List.of's fixed forms, are refused by name.
        assert!(ListAdapter::new(ElementKind::String { max_length: 4 }, 3, false).unwrap_err().what.contains("a list of Strings, each of at most 4 code units"));
        assert!(ListAdapter::new(line(), MAX_LIST_LENGTH + 1, false).unwrap_err().what.contains("array form"));
        assert!(ListAdapter::new(line(), MAX_LIST_LENGTH, false).is_ok());
    }

    #[test]
    fn a_harness_makes_a_list_by_list_of_over_the_objects_it_picks() {
        let a = ListAdapter::new(line(), 3, true).unwrap();
        assert_eq!(a.choices("lines"), ["linesNull", "linesLength", "linesPick1", "linesPick2"]);
        assert_eq!(a.admitted("lines"), "(linesNull == 0 || linesNull == 1) && 0 <= linesLength && linesLength <= 3 && 0 <= linesPick1 && linesPick1 <= 1 && 0 <= linesPick2 && linesPick2 <= 2");
        let made = ["m0".to_string(), "m1".into(), "m2".into()];
        let java = a.java("lines", "before", "before.basket.Line", &made).unwrap();
        assert_eq!(
            java,
            "before.basket.Line before0 = m0;\n\
             before.basket.Line before1 = linesPick1 == 0 ? m0 : m1;\n\
             before.basket.Line before2 = linesPick2 == 0 ? m0 : linesPick2 == 1 ? m1 : m2;\n\
             java.util.List<before.basket.Line> before = linesNull == 1 ? null : linesLength == 0 ? java.util.List.<before.basket.Line>of() : linesLength == 1 ? java.util.List.<before.basket.Line>of(before0) : linesLength == 2 ? java.util.List.<before.basket.Line>of(before0, before1) : java.util.List.<before.basket.Line>of(before0, before1, before2);\n"
        );
        assert!(a.java("lines", "after", "basket.Line", &made[..2]).is_err(), "it picks among exactly max_length made objects");
        let strict = ListAdapter::new(line(), 1, false).unwrap();
        assert_eq!(strict.choices("xs"), ["xsLength"]);
        assert_eq!(strict.admitted("xs"), "0 <= xsLength && xsLength <= 1");
    }

    #[test]
    fn a_witnessed_list_is_its_elements_as_nodes_in_order_and_never_cut() {
        let a = ListAdapter::new(line(), 3, true).unwrap();
        let made = [7, 8, 9];
        let node = |id| WitnessValue::Node { id };
        let list = |ids: &[u32]| WitnessValue::List { elements: ids.iter().map(|&i| node(i)).collect() };
        assert_eq!(a.read(&[1, 0, 0, 0], &made).unwrap(), WitnessValue::Null {});
        assert_eq!(a.read(&[0, 0, 1, 2], &made).unwrap(), list(&[]));
        assert_eq!(a.read(&[0, 3, 0, 0], &made).unwrap(), list(&[7, 7, 7]), "duplicates: one object three times");
        assert_eq!(a.read(&[0, 3, 1, 1], &made).unwrap(), list(&[7, 8, 8]));
        assert_eq!(a.read(&[0, 2, 1, 5], &made).unwrap(), list(&[7, 8]), "a pick past the length is no element");
        assert!(a.read(&[0, 4, 0, 0], &made).unwrap_err().what.contains("never cut"));
        assert!(a.read(&[0, -1, 0, 0], &made).is_err());
        assert!(a.read(&[0, 2, 2, 0], &made).unwrap_err().what.contains("outside 0 to 1"));
        assert!(a.read(&[2, 0, 0, 0], &made).unwrap_err().what.contains("not 0 or 1"));
        assert!(a.read(&[0, 0, 0], &made).is_err() && a.read(&[0, 0, 0, 0], &made[..2]).is_err());
    }

    #[test]
    fn a_list_rebuilt_on_the_interpreter_is_its_list_of_and_encodes_as_the_same_nodes() {
        let cp = ClassPath::new().with_default_jdk();
        let mut m = Machine::new(&cp);
        let a = ListAdapter::new(line(), 3, true).unwrap();
        // Three objects of the plan, as a replay makes them (any object will do for the adapter: it holds identity).
        let mut nodes = Nodes::new();
        for id in [4, 5, 6] {
            let o = m.new_string(JStr::from_units(vec![id as u16]));
            nodes.insert(id, o);
        }
        let node = |id| WitnessValue::Node { id };
        let mut empties = Vec::new();
        for ids in [vec![], vec![4], vec![4, 4], vec![5, 4, 5], vec![6, 5, 4]] {
            let w = WitnessValue::List { elements: ids.iter().map(|&i| node(i)).collect() };
            let v = a.rebuild(&mut m, &w, &nodes).unwrap();
            let Value::Ref(r) = v else { panic!() };
            let expected = match ids.len() {
                0 => None,
                1 | 2 => Some(crate::interp::ImmutableList::List12),
                _ => Some(crate::interp::ImmutableList::ListN),
            };
            if let Some(kind) = expected {
                assert_eq!(m.immutable_list_kind(r), Some(kind), "{ids:?}: the JDK's class for its length");
            } else {
                empties.push(v);
            }
            assert_eq!(a.encode(&m, v, &nodes).unwrap(), w, "{ids:?}");
        }
        let again = a.rebuild(&mut m, &WitnessValue::List { elements: vec![] }, &nodes).unwrap();
        assert_eq!(again, empties[0], "the one empty list, as List.of() gives");
        assert_eq!(a.rebuild(&mut m, &WitnessValue::Null {}, &nodes).unwrap(), Value::Null);
        assert_eq!(a.encode(&m, Value::Null, &nodes).unwrap(), WitnessValue::Null {});
        // Outside the domain: refused, never cut, copied or invented.
        let four = WitnessValue::List { elements: vec![node(4); 4] };
        assert!(a.rebuild(&mut m, &four, &nodes).unwrap_err().what.contains("beyond the domain's bound of 3"));
        let o = nodes.get(4).unwrap();
        let long = m.immutable_list(vec![o; 4]);
        assert!(a.encode(&m, long, &nodes).unwrap_err().what.contains("never cut"));
        assert!(a.rebuild(&mut m, &WitnessValue::List { elements: vec![node(9)] }, &nodes).unwrap_err().what.contains("hasn't made"));
        assert!(a.rebuild(&mut m, &WitnessValue::List { elements: vec![WitnessValue::Null {}] }, &nodes).is_err());
        let stranger = m.new_string(JStr::from_units(vec![1]));
        let with_stranger = m.immutable_list(vec![stranger]);
        assert!(a.encode(&m, with_stranger, &nodes).unwrap_err().what.contains("no object of the construction plan"));
        let mutable = Value::Ref(m.alloc_native(Native::List { elements: vec![o], mutable: true }));
        assert!(a.encode(&m, mutable, &nodes).unwrap_err().what.contains("java.util.ArrayList"));
        let strict = ListAdapter::new(line(), 3, false).unwrap();
        assert!(strict.encode(&m, Value::Null, &nodes).is_err() && strict.rebuild(&mut m, &WitnessValue::Null {}, &nodes).is_err());
    }

    fn stated(kind: ValueKind, max_length: u32, source: &str, level: EvidenceLevel) -> ValueDomain {
        let model = ModelEvidence { source: source.into(), jdk: COMPUTED.into(), level, leaves_out: vec!["the identity of an empty list".into()] };
        ValueDomain { kind, nullable: true, max_length, model }
    }

    #[test]
    fn a_claims_value_domain_resolves_to_this_tools_model_and_keeps_its_bounds() {
        let list = ValueKind::List { element: line() };
        // In the frozen claims' words: the adapter's domain, with the model's identity, JDK, level and omissions.
        let s = resolve(&stated(ValueKind::String {}, 5, STATED_STRING_MODEL, EvidenceLevel::Modelled)).unwrap();
        assert_eq!(s, *StringAdapter::new(5, true).domain());
        let l = resolve(&stated(list.clone(), 3, STATED_LIST_MODEL, EvidenceLevel::Modelled)).unwrap();
        assert_eq!(l, *ListAdapter::new(line(), 3, true).unwrap().domain());
        assert!(l.model.source.contains(&list_model_digest()) && l.model.source.starts_with(LIST_MODEL));
        // A resolved domain resolves to itself, and the model's own level may be stated.
        assert_eq!(resolve(&s).unwrap(), s);
        assert_eq!(resolve(&l).unwrap(), l);
        // A change of model reaches exactly the domains of its family.
        let mut changed = ValueModels::current();
        changed.list.source = format!("{LIST_MODEL}; models sha256 {}", "0".repeat(64));
        let l2 = changed.resolve(&stated(list.clone(), 3, STATED_LIST_MODEL, EvidenceLevel::Modelled)).unwrap();
        assert_ne!(l2, l);
        assert_eq!(changed.resolve(&stated(ValueKind::String {}, 5, STATED_STRING_MODEL, EvidenceLevel::Modelled)).unwrap(), s);
        changed.string.source = STRING_MODEL.replace("model 1", "model 2");
        assert_ne!(changed.resolve(&stated(ValueKind::String {}, 5, STATED_STRING_MODEL, EvidenceLevel::Modelled)).unwrap(), s);
    }

    #[test]
    fn a_claim_made_under_another_model_jdk_or_a_stronger_level_is_refused_never_resolved() {
        let list = ValueKind::List { element: line() };
        let refused = |d: ValueDomain, words: &str| {
            let gap = resolve(&d).unwrap_err();
            assert_eq!(gap.part, Part::Values);
            assert!(gap.what.contains(words), "{gap}");
        };
        // Under an earlier list model, or the same model with other bytecode: a stored claim of it never matches.
        refused(stated(list.clone(), 3, &LIST_MODEL.replace("model 2", "model 1"), EvidenceLevel::Tested), "this tool's list model is");
        let other = format!("{LIST_MODEL}; models sha256 {}", "0".repeat(64));
        refused(stated(list.clone(), 3, &other, EvidenceLevel::Tested), "evidence of another model's semantics isn't this one's");
        // One family's words for the other's.
        refused(stated(ValueKind::String {}, 3, STATED_LIST_MODEL, EvidenceLevel::Tested), "this tool's String model is");
        refused(stated(list.clone(), 3, STATED_STRING_MODEL, EvidenceLevel::Tested), "this tool's list model is");
        let mut jdk = stated(ValueKind::String {}, 3, STATED_STRING_MODEL, EvidenceLevel::Tested);
        jdk.model.jdk = "21.0.2".into();
        refused(jdk, "sampled on JDK 25.0.5");
        refused(stated(ValueKind::String {}, 3, &string_model().source, EvidenceLevel::Proved), "never borrows a stronger level");
        let mut proved = ValueModels::current();
        proved.string.level = EvidenceLevel::Modelled;
        assert!(proved.resolve(&stated(ValueKind::String {}, 3, &string_model().source, EvidenceLevel::Tested)).unwrap_err().what.contains("stated as Tested"));
        // Weaker levels are the claim's to state; the model's evidence is what the domain carries.
        for level in [EvidenceLevel::Implemented, EvidenceLevel::Modelled, EvidenceLevel::Trusted, EvidenceLevel::Tested] {
            assert_eq!(resolve(&stated(ValueKind::String {}, 3, &string_model().source, level)).unwrap().model.level, EvidenceLevel::Tested);
        }
        // What the adapters refuse.
        refused(stated(ValueKind::List { element: ElementKind::String { max_length: 4 } }, 3, STATED_LIST_MODEL, EvidenceLevel::Tested), "a list of Strings");
        refused(stated(list, MAX_LIST_LENGTH + 1, STATED_LIST_MODEL, EvidenceLevel::Tested), "array form is outside the family");
    }

    /// What a family's snapshot rule does on fixed samples, one line each: every way a value goes between the
    /// interpreter, a snapshot, the own checker's witness and a replay ([`STRING_SNAPSHOT`], [`LIST_SNAPSHOT`]). A
    /// refusal is recorded as one, not by its wording, so that only a change of what is encoded changes the digest.
    fn snapshot_lines(family: Family) -> Vec<String> {
        let cp = ClassPath::new().with_default_jdk();
        let mut m = Machine::new(&cp);
        let json = |w: &WitnessValue| serde_json::to_string(w).unwrap();
        let shown = |r: Result<WitnessValue, Unsupported>| r.map_or("refused".to_string(), |w| json(&w));
        let mut out = Vec::new();
        match family {
            Family::String => {
                let a = StringAdapter::new(4, true);
                let strict = StringAdapter::new(4, false);
                let nodes = Nodes::new();
                let raw: BTreeMap<u32, Option<Vec<String>>> = [
                    (0, Some(vec!["65".to_string(), "0".into()])),
                    (1, None),
                    (2, Some(vec!["55357".into(), "56832".into()])),
                    (3, Some(vec![])),
                    (5, Some(vec!["56320".into()])),
                    (6, Some(vec!["1".into(); 5])),
                    (7, Some(vec!["65536".into()])),
                    (8, Some(vec!["-1".into()])),
                ]
                .into_iter()
                .collect();
                let same = BTreeMap::from([(4, 0)]);
                for slot in 0..10 {
                    for (adapter, label) in [(&a, "nullable"), (&strict, "not nullable")] {
                        let read = match adapter.read(&raw, &same, slot) {
                            Ok(Witnessed::Value(w)) => json(&w),
                            Ok(Witnessed::SameAs(first)) => format!("the same object as slot {first}"),
                            Err(_) => "refused".into(),
                        };
                        out.push(format!("read slot {slot}, {label}: {read}"));
                    }
                }
                for units in [vec![], vec![0x41, 0], vec![0xD800], vec![0xD83D, 0xDE00], vec![0xDC00, 0x41, 0xD800, 0], vec![0x41; 5]] {
                    let v = m.new_string(JStr::from_units(units.clone()));
                    out.push(format!("encode {units:?}: {}", shown(a.encode(&m, v, &nodes))));
                    let w = WitnessValue::String { units: units.clone() };
                    match (a.rebuild(&mut m, &w, &nodes), a.rebuild(&mut m, &w, &nodes)) {
                        (Ok(first), Ok(second)) => {
                            let Value::Ref(r) = first else { panic!("a rebuilt String is a reference") };
                            out.push(format!("rebuild {units:?}: a {}, encoded {}, a fresh object each time: {}", m.class_of(r), shown(a.encode(&m, first, &nodes)), first != second));
                        }
                        _ => out.push(format!("rebuild {units:?}: refused")),
                    }
                }
                for (adapter, label) in [(&a, "nullable"), (&strict, "not nullable")] {
                    let rebuilt = adapter.rebuild(&mut m, &WitnessValue::Null {}, &nodes).map_or("refused".to_string(), |v| format!("{v:?}"));
                    out.push(format!("null, {label}: encoded {}, rebuilt {rebuilt}", shown(adapter.encode(&m, Value::Null, &nodes))));
                }
                out.push(format!("rebuild a list's witness: {}", a.rebuild(&mut m, &WitnessValue::List { elements: vec![] }, &nodes).map_or("refused", |_| "taken")));
            }
            Family::List => {
                let a = ListAdapter::new(line(), 3, true).unwrap();
                let strict = ListAdapter::new(line(), 1, false).unwrap();
                let made = ["m0".to_string(), "m1".into(), "m2".into()];
                out.push(format!("choices: {:?}; {:?}", a.choices("l"), strict.choices("l")));
                out.push(format!("admitted: {}; {}", a.admitted("l"), strict.admitted("l")));
                out.push(format!("java:\n{}{}", a.java("l", "t", "p.C", &made).unwrap(), strict.java("l", "t", "p.C", &made[..1]).unwrap()));
                let ids = [7, 8, 9];
                for choices in [[1, 0, 0, 0], [0, 0, 0, 0], [0, 1, 0, 0], [0, 1, 1, 2], [0, 2, 0, 0], [0, 2, 1, 0], [0, 3, 0, 0], [0, 3, 1, 0], [0, 3, 0, 2], [0, 3, 1, 1], [0, 3, 1, 2], [2, 0, 0, 0], [0, 4, 0, 0], [0, -1, 0, 0], [0, 2, 2, 0], [0, 3, 0, 3]] {
                    out.push(format!("read {choices:?}: {}", shown(a.read(&choices, &ids))));
                }
                for choices in [[0], [1], [2]] {
                    out.push(format!("read {choices:?}, not nullable: {}", shown(strict.read(&choices, &ids[..1]))));
                }
                let mut nodes = Nodes::new();
                for id in ids {
                    let o = m.new_string(JStr::from_units(vec![id as u16]));
                    nodes.insert(id, o);
                }
                let node = |id| WitnessValue::Node { id };
                for list in [vec![], vec![7], vec![7, 7], vec![8, 7], vec![7, 8, 7], vec![9, 8, 7], vec![7; 4], vec![6]] {
                    let objects = list.iter().map(|&id| nodes.get(id).unwrap_or(Value::Null)).collect::<Vec<_>>();
                    if !objects.contains(&Value::Null) {
                        let v = m.immutable_list(objects);
                        out.push(format!("encode {list:?}: {}", shown(a.encode(&m, v, &nodes))));
                    }
                    let w = WitnessValue::List { elements: list.iter().map(|&id| node(id)).collect() };
                    match (a.rebuild(&mut m, &w, &nodes), a.rebuild(&mut m, &w, &nodes)) {
                        (Ok(first), Ok(second)) => {
                            let Value::Ref(r) = first else { panic!("a rebuilt list is a reference") };
                            out.push(format!("rebuild {list:?}: a {} ({:?}), encoded {}, one object both times: {}", m.class_of(r), m.immutable_list_kind(r), shown(a.encode(&m, first, &nodes)), first == second));
                        }
                        _ => out.push(format!("rebuild {list:?}: refused")),
                    }
                }
                let o = nodes.get(7).unwrap();
                let mutable = Value::Ref(m.alloc_native(Native::List { elements: vec![o], mutable: true }));
                out.push(format!("encode a mutable list: {}", shown(a.encode(&m, mutable, &nodes))));
                let stranger = m.new_string(JStr::from_units(vec![1]));
                let with_stranger = m.immutable_list(vec![stranger]);
                out.push(format!("encode a list of an object the plan didn't make: {}", shown(a.encode(&m, with_stranger, &nodes))));
                out.push(format!("rebuild a String's witness as an element: {}", a.rebuild(&mut m, &WitnessValue::List { elements: vec![WitnessValue::String { units: vec![] }] }, &nodes).map_or("refused", |_| "taken")));
                for (adapter, label) in [(&a, "nullable"), (&strict, "not nullable")] {
                    let rebuilt = adapter.rebuild(&mut m, &WitnessValue::Null {}, &nodes).map_or("refused".to_string(), |v| format!("{v:?}"));
                    out.push(format!("null, {label}: encoded {}, rebuilt {rebuilt}", shown(adapter.encode(&m, Value::Null, &nodes))));
                }
            }
            Family::Map | Family::Call => unreachable!("no adapter makes a value of the {family:?} family: it has no snapshot rule"),
        }
        out
    }

    #[test]
    fn the_snapshot_rules_are_pinned_to_the_digests_the_models_identities_carry() {
        for (family, recorded, name) in [(Family::String, STRING_SNAPSHOT, "STRING_SNAPSHOT"), (Family::List, LIST_SNAPSHOT, "LIST_SNAPSHOT")] {
            let lines = snapshot_lines(family).join("\n");
            let digest = crate::digest::sha256_hex(lines.as_bytes());
            assert_eq!(
                digest, recorded,
                "the {family:?} snapshot rule gives other witnesses than the one recorded: if that is meant, record {digest} as values::{name}, which changes the {family:?} model's identity and with it the key of every claim over one. What it gives now:\n{lines}"
            );
        }
        // Each digest is in its model's identity, so the claims a rule reaches (and only they) are resolved anew.
        assert!(string_model().source.ends_with(&format!("; snapshot sha256 {STRING_SNAPSHOT}")), "{}", string_model().source);
        assert!(list_model().source.ends_with(&format!("; snapshot sha256 {LIST_SNAPSHOT}")), "{}", list_model().source);
        assert!(!list_model().source.contains(STRING_SNAPSHOT) && !string_model().source.contains(LIST_SNAPSHOT));
    }
}
