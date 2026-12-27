//! The statement of a regression proof, as a class file JBMC can check: a harness that calls the old and the new
//! version of a method on the same symbolic arguments, catches what each throws, and asserts that the results and
//! the exception types agree. An array argument is copied first, so that each version writes into its own, and
//! what the two leave is compared element by element, as an array result is. With a scope expression
//! (`--unchanged-unless`), the harness returns early on the inputs the developer meant to change, so the proof
//! covers everything else. A receiver, parameter or result of record type is made of the record's components,
//! each a primitive: the components are the harness's symbolic parameters, the record is built from them through
//! its canonical constructor (an input both versions' constructors reject is outside the statement, and one only
//! one version's reject is a difference, [`Layout::compares_admission`]), and a record result is compared component
//! by component ([`Layout`]).
//!
//! The harness is written as bytecode directly, with no Java compiler in the loop: the statement is generated,
//! not transcribed, and the tool needs only JBMC. A Java rendering of the same statement is produced alongside it
//! for readers.
//!
//! The second kind of harness states a *property* of one version ([`generate_property`]): on every input that
//! satisfies an assumption, the method returns without throwing and its result satisfies an assertion, which may
//! call the method again to state a law. Array parameters are symbolic arrays of bounded length, and a quantifier
//! in the assertion becomes a loop in the harness; `\old(a[i])` reads a copy of the array taken before the call.

pub mod expr;

use crate::classfile::writer::{ClassWriter, CodeBuilder, Label, MethodWriter};
use crate::classfile::{flags, Cond, Kind, Type};
use crate::Error;

pub use expr::{CallArg, Callee, Expr, Param};

/// The harness class name (default package), and its method.
pub const CLASS: &str = "EquivalenceHarness";
const LIST: &str = "java/util/List";
pub const METHOD: &str = "check";
/// The class of a property harness.
pub const PROPERTY_CLASS: &str = "PropertyHarness";
/// The name of the method's result in a property.
pub const RESULT: &str = "result";

/// The exceptions the harness tells apart, most specific first. Anything else is a RuntimeException or an Error.
pub const EXCEPTIONS: &[&str] = &[
    "java/lang/NumberFormatException",
    "java/lang/ArithmeticException",
    "java/lang/NullPointerException",
    "java/lang/ArrayIndexOutOfBoundsException",
    "java/lang/StringIndexOutOfBoundsException",
    "java/lang/IndexOutOfBoundsException",
    "java/lang/NegativeArraySizeException",
    "java/lang/ClassCastException",
    "java/lang/IllegalStateException",
    "java/lang/IllegalArgumentException",
    "java/lang/UnsupportedOperationException",
    "java/util/NoSuchElementException",
    "java/util/ConcurrentModificationException",
    "java/lang/RuntimeException",
    "java/lang/Error",
];

/// The generated harness.
#[derive(Debug, Clone)]
pub struct Harness {
    /// The class file bytes of `EquivalenceHarness`.
    pub bytes: Vec<u8>,
    /// The same class with the calls replaced by the assertion's failure: an input that reaches the calls (one
    /// outside the scope, that every constructor accepts and the previous version's arguments are computed for)
    /// violates it. A proof of it is a proof that no input in the domain reaches the calls, and the statement's
    /// proof vacuous.
    pub probe: Vec<u8>,
    /// The same statement as Java source, for readers; it is not compiled.
    pub source: String,
    /// The parsed scope expression, if any, for checking replayed counterexamples.
    pub scope: Option<Expr>,
    pub params: Vec<Param>,
    /// The previous version's arguments as expressions over the parameters, when they are not the parameters
    /// themselves, for computing them again on a replayed counterexample.
    pub before_args: Option<Vec<CallArg>>,
    /// The relation the two results must satisfy, when it is not equality, for checking it again on a replayed
    /// counterexample.
    pub relation: Option<Relation>,
}

/// A record class standing in for a value of it: the receiver, a parameter or the result of record type is made of
/// its components, each a primitive, which the harness takes as symbolic parameters and builds the record from
/// through its canonical constructor.
///
/// A parameter may also be an object of an application class made by its constructor (step H2 of
/// `llm-dlc/loops/foundations-heap.md`): the constructor's parameters are primitives or objects made the same way
/// in turn (`Quote(Money amount, int quantity)` of a `Money(long cents)`), and [`RecordType::components`] are the
/// primitive leaves of that construction, named by their path (`amount.cents`, `quantity`), which the harness takes
/// as its symbolic parameters. Such an object may be changed by the method, so [`RecordType::fields`] says what of
/// it both versions' objects are compared on after the calls.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RecordType {
    /// The internal name (`net/example/Backoff`); the previous version's record is the same name under `before/`.
    pub class: String,
    /// The components in declaration order, each of a primitive type: for a class made by its constructor, the
    /// primitive leaves of its construction in order, each named by its path through it.
    pub components: Vec<(String, Type)>,
    /// The constructor's parameters, of primitive types or the classes of [`RecordType::inner`]; a record's are its
    /// components.
    pub params: Vec<(String, Type)>,
    /// How each parameter of a class type is made, in order, a dependency's left out.
    pub inner: Vec<RecordType>,
    /// The parameters (by index into [`RecordType::params`]) that are dependencies: each of an application
    /// interface, passed null, so that the check holds only where the target never reaches one
    /// (`construction::dependency_reached`). The quote family's service takes three (`Rates`, `Offers`, `Events`).
    pub dependencies: Vec<usize>,
    /// What of the object is observed after the calls: none for a record, whose fields the method cannot change
    /// (its components are primitive); its instance fields, followed into the objects they refer to, for a class.
    pub fields: Option<Fields>,
    /// For the previous version's object only, where a correspondence relates it to the new one's (step H5 of
    /// `llm-dlc/loops/foundations-heap.md`): which of the new construction's leaves each of its leaves is made from,
    /// and the equations it is compared under in place of field-by-field equality.
    pub corresponds: Option<Corresponds>,
    /// For a parameter of an interface type the check gives an implementation of ([`crate::given`]): the interface,
    /// which the object is passed as. [`RecordType::class`] is then the generated class, its constructor's
    /// parameters one per accessor, and [`RecordType::fields`] the interface's accessors.
    pub given: Option<String>,
}

/// How the previous version's object is related to the new version's where a correspondence's input equations say
/// so (step H5): the two may have different shapes (`Quote(long cents, int quantity)` before, `Quote(Money amount,
/// int quantity)` now).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Corresponds {
    /// For each leaf of the previous version's construction, in order, what it is made from: the new
    /// construction's leaf the equation naming it gives, or the expression over the new construction's leaves it
    /// gives.
    pub leaves: Vec<Source>,
    /// The equations, each between a primitive field path of the previous version's object and one of the new
    /// one's, or an expression over the new one's. They are assumed of the two objects as made (an input on which
    /// one fails is outside the relation), and compared of them as the calls leave them, and of two results of the
    /// same pair of classes.
    pub equations: Vec<FieldEquation>,
    /// The correspondence's output relations for the parameter's fields as the calls leave them (H5's rest): each
    /// compared in place of the equations about the path it is for, which still make the previous object.
    pub relations: Vec<FieldRelation>,
    /// Whether the two objects have the same shape and no input equation is about them (H5's rest): the equations
    /// are then the identity on every primitive field path, implied rather than stated, so that output relations
    /// for some of its fields have the rest to be compared with. They are neither assumed of the two objects as
    /// made, which come from the same leaves as without a correspondence, nor said in the domain's words.
    pub same_shape: bool,
}

impl Corresponds {
    /// The equations compared of the parameter as the calls leave it: those no output relation takes the place of.
    pub fn compared_equations(&self) -> Vec<FieldEquation> {
        self.equations.iter().filter(|e| !self.relations.iter().any(|r| r.covers(&e.old))).cloned().collect()
    }
}

/// An output relation of a correspondence for an object parameter's field as the calls leave it (H5's rest): a
/// boolean over primitive field paths of both versions' objects, `new.p.dollars * 100 + new.p.cents - old.p.cents <
/// 100`, compared in place of equality for the previous version's path `path` (`cents`; empty for the whole
/// object). A path through null makes it not hold.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FieldRelation {
    /// The previous version's field path it is for, under the parameter: `cents`, `amount.cents`, or empty.
    pub path: String,
    /// As the correspondence writes it.
    pub holds: String,
    pub pieces: Vec<Piece>,
    /// The paths read, each once, in order of first reading.
    pub reads: Vec<RelationRead>,
}

/// A field path a [`FieldRelation`] reads: of the previous version's object (`previous`) or the new one's.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RelationRead {
    pub previous: bool,
    pub path: String,
    pub ty: Type,
}

impl FieldRelation {
    /// Whether it takes the place of equality for the previous version's path `old`: its own path, or one under it.
    pub fn covers(&self, old: &str) -> bool {
        self.path.is_empty() || old == self.path || old.strip_prefix(self.path.as_str()).is_some_and(|rest| rest.starts_with('.'))
    }

    /// The observation id it is for, `field:p.cents`, for the parameter `name`.
    pub fn observation(&self, name: &str) -> String {
        if self.path.is_empty() {
            format!("field:{name}")
        } else {
            format!("field:{name}.{}", self.path)
        }
    }

    /// It written with each read as `name(previous, path)`.
    pub fn text(&self, name: &dyn Fn(bool, &str) -> String) -> String {
        self.pieces.iter().map(|p| match p {
            Piece::Text(t) => t.clone(),
            Piece::Read(i) => name(self.reads[*i].previous, &self.reads[*i].path),
        }).collect()
    }

    /// It compiled over locals, read `i` in the local `slots[i]`; `Err` unless it is a boolean.
    pub fn parse(&self, slots: &[u16]) -> Result<expr::Expr, Error> {
        let params: Vec<Param> = self.reads.iter().zip(slots).enumerate().map(|(i, (r, s))| Param { name: format!("read__{i}"), ty: r.ty.clone(), slot: *s }).collect();
        let text = self.text(&|previous, path| format!("read__{}", self.reads.iter().position(|r| r.previous == previous && r.path == path).unwrap_or(0)));
        let e = expr::parse_value(&text, &params, None, slots.iter().map(|s| s + 2).max().unwrap_or(0))?;
        if e.ty() != expr::Ty::Boolean {
            return Err(Error::new(format!("{} is not a boolean", self.holds.trim())));
        }
        Ok(e)
    }

    /// Whether it holds of the values of its reads, in order; `Err` where it can't be evaluated (a division by zero).
    pub fn eval(&self, values: &[crate::interp::Value]) -> Result<bool, Error> {
        let slots: Vec<u16> = (0..self.reads.len() as u16).map(|i| 2 * i).collect();
        let e = self.parse(&slots)?;
        let mut locals = vec![crate::interp::Value::Int(0); 2 * self.reads.len()];
        for (i, v) in values.iter().enumerate() {
            locals[2 * i] = *v;
        }
        Ok(expr::eval(&e, &locals)? == crate::interp::Value::Int(1))
    }
}

/// An output relation of a correspondence for an identity relation (H5's rest): a boolean over whether the relation
/// holds in each version, `old.result == old.q` and `new.result == new.q`, compared in place of "holds before iff it
/// holds now". `new.result != new.q` says the new version hands back another object, always.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct IdentityRelation {
    /// The two references, as [`Layout::identity_pairs`] gives them: `("result", "q")`.
    pub pair: (String, String),
    /// As the correspondence writes it.
    pub holds: String,
    /// The text, each read of the relation in a version a [`Piece::Read`] of the index of `reads`.
    pub pieces: Vec<Piece>,
    /// Which version's relation each read is, `true` for the previous one's, each once.
    pub reads: Vec<bool>,
}

impl IdentityRelation {
    /// The observation id it is for, `identity:result==q`.
    pub fn observation(&self) -> String {
        format!("identity:{}=={}", self.pair.0, self.pair.1)
    }

    /// Whether it is for the pair `x`, `y`, either way round.
    pub fn is_for(&self, x: &str, y: &str) -> bool {
        (self.pair.0 == x && self.pair.1 == y) || (self.pair.0 == y && self.pair.1 == x)
    }

    /// It written with each read as `name(previous)`.
    pub fn text(&self, name: &dyn Fn(bool) -> String) -> String {
        self.pieces.iter().map(|p| match p {
            Piece::Text(t) => t.clone(),
            Piece::Read(i) => name(self.reads[*i]),
        }).collect()
    }

    /// It compiled over locals, read `i` a boolean in the local `slots[i]`; `Err` unless it is a boolean.
    pub fn parse(&self, slots: &[u16]) -> Result<expr::Expr, Error> {
        let params: Vec<Param> = slots.iter().enumerate().map(|(i, s)| Param { name: format!("read__{i}"), ty: Type::Boolean, slot: *s }).collect();
        let text = self.text(&|previous| format!("read__{}", self.reads.iter().position(|r| *r == previous).unwrap_or(0)));
        let e = expr::parse_value(&text, &params, None, slots.iter().map(|s| s + 2).max().unwrap_or(0))?;
        if e.ty() != expr::Ty::Boolean {
            return Err(Error::new(format!("{} is not a boolean", self.holds.trim())));
        }
        Ok(e)
    }

    /// Whether it holds where the identity relation holds before (`old`) and now (`new`).
    pub fn eval(&self, old: bool, new: bool) -> Result<bool, Error> {
        let slots: Vec<u16> = (0..self.reads.len() as u16).map(|i| 2 * i).collect();
        let e = self.parse(&slots)?;
        let mut locals = vec![crate::interp::Value::Int(0); 2 * self.reads.len()];
        for (i, previous) in self.reads.iter().enumerate() {
            locals[2 * i] = crate::interp::Value::Int(if *previous { old } else { new } as i32);
        }
        Ok(expr::eval(&e, &locals)? == crate::interp::Value::Int(1))
    }
}

/// What a leaf of the previous version's construction is made from, under a correspondence (step H5).
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Source {
    /// The new construction's leaf of this index.
    Leaf(usize),
    /// An expression over the new construction's leaves, each read named by its index among them.
    Computed(Computed),
}

/// An expression over primitive field paths of the new version's object, giving a field of the previous
/// version's (H5's rest): `old.p.cents == new.p.dollars * 100 + new.p.cents` has `dollars * 100 + cents`. Kept as
/// pieces of text and reads, so that it can be written over any root, compiled over any locals and evaluated over
/// any values. Each path it reads is both a field path of the new object and a leaf of its construction, so that it
/// gives the previous leaf before the call and is compared after it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Computed {
    pub pieces: Vec<Piece>,
    /// The paths read, each once, in order of first reading.
    pub reads: Vec<Read>,
    /// The type it gives: the previous version's field's, `int`, `long` or `boolean`.
    pub ty: Type,
}

/// A piece of a [`Computed`] expression: text as written, or the read of this index.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Piece {
    Text(String),
    Read(usize),
}

/// What a [`Computed`] expression reads: a field path of the new object, `dollars`, of the type `ty`, which is the
/// new construction's leaf of index `leaf`; or, where `param` (H5's rest), the new version's primitive parameter
/// named `path`, `n`, or a leaf of another object parameter's construction, `o.count`, the argument it was made
/// from, which is the flat parameter of index `leaf` once [`Layout::new`] lays the parameters out.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Read {
    pub path: String,
    pub ty: Type,
    pub leaf: usize,
    pub param: bool,
}

impl Computed {
    /// The expression written with each read of a field path as `name(path)`: `q.dollars * 100 + q.cents` for `|p|
    /// format!("q.{p}")`; a parameter it reads is written by its name, `n`.
    pub fn text(&self, name: &dyn Fn(&str) -> String) -> String {
        self.text_with(name, &|n| n.to_string())
    }

    /// [`Computed::text`] with each parameter it reads written as `param(name)`, `new.n`.
    pub fn text_with(&self, name: &dyn Fn(&str) -> String, param: &dyn Fn(&str) -> String) -> String {
        self.pieces.iter().map(|p| match p {
            Piece::Text(t) => t.clone(),
            Piece::Read(i) if self.reads[*i].param => param(&self.reads[*i].path),
            Piece::Read(i) => name(&self.reads[*i].path),
        }).collect()
    }

    /// Whether it reads one of the new version's parameters, besides the object's paths.
    pub fn reads_parameters(&self) -> bool {
        self.reads.iter().any(|r| r.param)
    }

    /// The expression compiled over locals: read `i` in the local `slots[i]`, of its type. Its type promotes to the
    /// field's, as [`Computed::ty`] was checked to when the correspondence was read.
    pub fn parse(&self, slots: &[u16]) -> Result<expr::Expr, Error> {
        let params: Vec<Param> = self.reads.iter().zip(slots).enumerate().map(|(i, (r, s))| Param { name: format!("read__{i}"), ty: r.ty.clone(), slot: *s }).collect();
        let text = self.text_over_reads();
        let e = expr::parse_value(&text, &params, None, slots.iter().map(|s| s + 2).max().unwrap_or(0))?;
        let fits = match (expr::ty_of(&self.ty), e.ty()) {
            (Some(expr::Ty::Long), expr::Ty::Int | expr::Ty::Long) | (Some(expr::Ty::Int), expr::Ty::Int) | (Some(expr::Ty::Boolean), expr::Ty::Boolean) => true,
            _ => false,
        };
        if !fits || !matches!(self.ty, Type::Int | Type::Long | Type::Boolean) {
            return Err(Error::new(format!("{} is {}, and the field it gives is {}", self.text(&|p| p.to_string()), match e.ty() { expr::Ty::Int => "an int", expr::Ty::Long => "a long", expr::Ty::Boolean => "a boolean" }, self.ty.java_name())));
        }
        Ok(e)
    }

    fn text_over_reads(&self) -> String {
        self.pieces.iter().map(|p| match p {
            Piece::Text(t) => t.clone(),
            Piece::Read(i) => format!("read__{i}"),
        }).collect()
    }

    /// The value it gives over the values of its reads, in order, widened to [`Computed::ty`]; `Err` where it
    /// divides by zero.
    pub fn eval(&self, values: &[crate::interp::Value]) -> Result<crate::interp::Value, Error> {
        let slots: Vec<u16> = (0..self.reads.len() as u16).map(|i| 2 * i).collect();
        let e = self.parse(&slots)?;
        let mut locals = vec![crate::interp::Value::Int(0); 2 * self.reads.len()];
        for (i, v) in values.iter().enumerate() {
            locals[2 * i] = *v;
        }
        let v = expr::eval(&e, &locals)?;
        Ok(match (v, &self.ty) {
            (crate::interp::Value::Int(x), Type::Long) => crate::interp::Value::Long(i64::from(x)),
            (v, _) => v,
        })
    }
}

/// A leaf of a construction as the harness passes it: the flat parameter of this index, or an expression over
/// flat parameters (the previous version's object under a correspondence, H5's rest), each read the parameter of
/// the index `at` gives in turn.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Leaf {
    Flat(usize),
    Computed(Computed, Vec<usize>),
}

/// One equation of [`Corresponds`]: `old.q.cents == new.q.amount.cents` as the paths `cents` and `amount.cents`
/// from the two objects, of the primitive type `ty`; or, where the new side is an expression over the new object's
/// paths (`computed`), `new` is that expression over bare paths, `dollars * 100 + cents`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FieldEquation {
    pub old: String,
    pub new: String,
    pub ty: Type,
    pub computed: Option<Computed>,
}

impl FieldEquation {
    /// `old.q.cents == new.q.amount.cents`, for the objects named `old_root` and `new_root`; a parameter an
    /// expression reads is `new.n`.
    pub fn text(&self, old_root: &str, new_root: &str) -> String {
        let new_side = match &self.computed {
            Some(c) => c.text_with(&|p| format!("new.{new_root}.{p}"), &|n| format!("new.{n}")),
            None => self.new_side(&format!("new.{new_root}")),
        };
        same_value(&self.ty, &format!("old.{old_root}.{}", self.old), &new_side)
    }

    /// The new side over the object `root`: `root.amount.cents`, or `root.dollars * 100 + root.cents`; a parameter
    /// an expression reads is by its name in the harness's Java, `root.price * n`, and another object's leaf as
    /// its flat parameter, `root.price * o_count`.
    pub fn new_side(&self, root: &str) -> String {
        match &self.computed {
            Some(c) => c.text_with(&|p| format!("{root}.{p}"), &|n| n.replace('.', "_")),
            None => format!("{root}.{}", self.new),
        }
    }

    /// Whether it reads one of the new version's parameters (H5's rest), and so is about the parameter it relates
    /// in this call, not about every object of its classes.
    pub fn reads_parameters(&self) -> bool {
        self.computed.as_ref().is_some_and(Computed::reads_parameters)
    }
}

/// The fields a primitive field path reads from an object laid out by `fields`, each as its declaring class
/// (unrelocated), name, and descriptor, and the type the last one has; none when the path is not one of them.
pub fn field_steps(fields: &Fields, path: &str) -> Option<(Vec<(String, String, String)>, Type)> {
    let (first, rest) = match path.split_once('.') {
        Some((f, rest)) => (f, Some(rest)),
        None => (path, None),
    };
    let (_, kind) = fields.fields.iter().find(|(n, _)| n == first)?;
    match (kind, rest) {
        (FieldKind::Value(t), None) => Some((vec![(fields.class.clone(), first.to_string(), t.descriptor())], t.clone())),
        (FieldKind::Object(inner), Some(rest)) => {
            let (mut steps, t) = field_steps(inner, rest)?;
            steps.insert(0, (fields.class.clone(), first.to_string(), format!("L{};", inner.class)));
            Some((steps, t))
        }
        _ => None,
    }
}

/// The instance fields of a class as the harness reads them back, in declaration order.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Fields {
    /// The internal name of the class declaring them.
    pub class: String,
    pub fields: Vec<(String, FieldKind)>,
}

/// One field of [`Fields`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FieldKind {
    /// A primitive, compared as the results are.
    Value(Type),
    /// An array of primitives (`Type::Array`): null in both, or the same length and elements.
    Array(Type),
    /// A reference to an object of an application class: null in both, or each of its fields as compared in turn.
    Object(Box<Fields>),
    /// A `java.lang.String`: null in both, or the same content (`String.equals`, the values stream's String model),
    /// never its identity, which no claim over a String observes (J1's O2: the quote request's code).
    String,
    /// A reference of a type the check makes no object of (`java.util.Map`), of a receiver or object parameter made
    /// by its constructor. Single-version properties allow identity or null observations
    /// on this field. A paired field-by-field comparison needs the referenced state as well.
    Reference(Type),
}

impl Fields {
    /// Even a nested field can cause the comparison itself to dispatch application code.
    pub(crate) fn calls_accessors(&self) -> bool {
        self.fields.iter().any(|(name, kind)| name.ends_with("()")
            || matches!(kind, FieldKind::Object(inner) if inner.calls_accessors()))
    }

    /// Each primitive or array field by its path (`amount.cents`), with its type, depth first.
    pub fn paths(&self) -> Vec<(String, Type)> {
        let mut out = Vec::new();
        for (name, kind) in &self.fields {
            match kind {
                FieldKind::Value(t) | FieldKind::Array(t) => out.push((name.clone(), t.clone())),
                FieldKind::String => out.push((name.clone(), Type::Object("java/lang/String".into()))),
                FieldKind::Reference(t) => out.push((name.clone(), t.clone())),
                FieldKind::Object(inner) => out.extend(inner.paths().into_iter().map(|(p, t)| (format!("{name}.{p}"), t))),
            }
        }
        out
    }

    /// The classes the fields reach, this one first.
    pub fn classes(&self) -> Vec<String> {
        let mut out = vec![self.class.clone()];
        for (_, kind) in &self.fields {
            if let FieldKind::Object(inner) = kind {
                out.extend(inner.classes());
            }
        }
        out
    }

    /// The same fields with every class under `prefix` (`before/`), as the previous version's classes are in the
    /// harness.
    pub fn under(&self, prefix: &str) -> Fields {
        let kind = |k: &FieldKind| match k {
            FieldKind::Object(inner) => FieldKind::Object(Box::new(inner.under(prefix))),
            other => other.clone(),
        };
        Fields { class: format!("{prefix}{}", self.class), fields: self.fields.iter().map(|(n, k)| (n.clone(), kind(k))).collect() }
    }

    /// Whether `other` (the previous version's) has the same fields: the same names and kinds, in the same order.
    pub fn same_shape(&self, other: &Fields) -> bool {
        self.fields.len() == other.fields.len()
            && self.fields.iter().zip(&other.fields).all(|((n, a), (m, b))| {
                n == m
                    && match (a, b) {
                        (FieldKind::Value(x), FieldKind::Value(y)) | (FieldKind::Array(x), FieldKind::Array(y)) => x == y,
                        (FieldKind::String, FieldKind::String) => true,
                        (FieldKind::Reference(x), FieldKind::Reference(y)) => x == y,
                        (FieldKind::Object(x), FieldKind::Object(y)) => x.same_shape(y),
                        _ => false,
                    }
            })
    }
}

/// Whether a constructor's argument of type `t` is a leaf of its construction, a symbolic parameter of the harness:
/// a primitive, a bounded array of integral or boolean elements (O1 of `llm-dlc/loops/application-core-objects.md`),
/// which the previous version is given its own copy of, as an array parameter is, or a String of the values stream's
/// adapter, of at most the check's bound of code units and never null, the one object both versions are given, as a
/// String parameter is (J1's O2: the quote request's code).
pub fn is_leaf(t: &Type) -> bool {
    t.is_primitive() || expr::element_ty(t).is_some() || crate::values::is_string(t)
}

/// Whether a constructor's parameter `i` of `record`, of type `t`, is an object made in its place: one of the
/// record's inner objects, neither a leaf nor a dependency.
fn is_inner(record: &RecordType, i: usize, t: &Type) -> bool {
    matches!(t, Type::Object(_)) && !record.is_dependency(i) && !is_leaf(t)
}

impl RecordType {
    /// A record of primitive components, made by its canonical constructor.
    pub fn record(class: &str, components: Vec<(String, Type)>) -> RecordType {
        RecordType { class: class.to_string(), params: components.clone(), components, inner: Vec::new(), dependencies: Vec::new(), fields: None, corresponds: None, given: None }
    }

    /// An object of the application class `class` made by its constructor of `params`, each parameter of a class
    /// type made as `inner` says in order, and observed by `fields`.
    pub fn made(class: &str, params: Vec<(String, Type)>, inner: Vec<RecordType>, fields: Fields) -> RecordType {
        RecordType::made_with_dependencies(class, params, inner, Vec::new(), fields)
    }

    /// [`RecordType::made`], with the parameters at `dependencies` passed null ([`RecordType::dependencies`]).
    pub fn made_with_dependencies(class: &str, params: Vec<(String, Type)>, inner: Vec<RecordType>, dependencies: Vec<usize>, fields: Fields) -> RecordType {
        let mut components = Vec::new();
        let mut nested = inner.iter();
        for (i, (name, t)) in params.iter().enumerate() {
            if is_leaf(t) {
                components.push((name.clone(), t.clone()));
            } else if dependencies.contains(&i) {
                continue;
            } else if let Some(made) = nested.next() {
                components.extend(made.components.iter().map(|(c, t)| (format!("{name}.{c}"), t.clone())));
            }
        }
        RecordType { class: class.to_string(), components, params, inner, dependencies, fields: Some(fields), corresponds: None, given: None }
    }

    /// What of the object the two versions may leave different, compared after the calls: its fields, or nothing
    /// for a given implementation, whose fields are final and read by its accessors alone.
    pub fn observed(&self) -> Option<&Fields> {
        self.fields.as_ref().filter(|_| self.given.is_none())
    }

    /// The class the object is passed as: its own, or the interface it is a given implementation of.
    pub fn declared(&self) -> &str {
        self.given.as_deref().unwrap_or(&self.class)
    }

    /// Whether its constructor's parameter `i` is a dependency, passed null.
    pub fn is_dependency(&self, i: usize) -> bool {
        self.dependencies.contains(&i)
    }

    /// Its dependencies and its inner objects', each by its path from `path` (`this.rates`) and its interface (an
    /// internal name).
    pub fn dependency_paths(&self, path: &str) -> Vec<(String, String)> {
        let mut out = Vec::new();
        let mut nested = self.inner.iter();
        for (i, (name, t)) in self.params.iter().enumerate() {
            match t {
                Type::Object(class) if self.is_dependency(i) => out.push((format!("{path}.{name}"), class.clone())),
                t if is_inner(self, i, t) => {
                    if let Some(inner) = nested.next() {
                        out.extend(inner.dependency_paths(&format!("{path}.{name}")));
                    }
                }
                _ => {}
            }
        }
        out
    }

    /// Whether it is a class made by its constructor, rather than a record of primitive components.
    pub fn is_made(&self) -> bool {
        self.fields.is_some()
    }

    /// The flat parameters its leaves are taken from, in order, for an object whose leaves start at `first`: the
    /// next ones, or under a correspondence the new construction's leaves its equations name.
    pub fn leaf_indices(&self, first: usize) -> Vec<usize> {
        self.leaves(first).into_iter().map(|l| match l {
            Leaf::Flat(i) => i,
            // Only the previous version's object under a correspondence has computed leaves, and its callers ask
            // for `leaves`.
            Leaf::Computed(_, at) => at.first().copied().unwrap_or(first),
        }).collect()
    }

    /// As [`RecordType::leaf_indices`], with a leaf an expression gives (H5's rest) as that expression over the
    /// flat parameters it reads.
    pub fn leaves(&self, first: usize) -> Vec<Leaf> {
        match &self.corresponds {
            Some(c) => c.leaves.iter().map(|s| match s {
                Source::Leaf(i) => Leaf::Flat(first + i),
                Source::Computed(e) => Leaf::Computed(e.clone(), e.reads.iter().map(|r| if r.param { r.leaf } else { first + r.leaf }).collect()),
            }).collect(),
            None => (first..first + self.components.len()).map(Leaf::Flat).collect(),
        }
    }

    /// How many objects making it takes: this one and every inner one.
    pub fn objects(&self) -> u32 {
        1 + self.inner.iter().map(RecordType::objects).sum::<u32>()
    }

    /// The constructor's descriptor: one parameter per component for a record.
    pub fn constructor(&self) -> String {
        self.constructor_in(None)
    }

    /// [`RecordType::constructor`] for the class under the package `prefix` (`before`), whose parameters of a class
    /// type are under it too.
    pub fn constructor_in(&self, prefix: Option<&str>) -> String {
        let descriptor = |i: usize, t: &Type| match (t, prefix) {
            (Type::Object(name), Some(p)) if self.is_dependency(i) || self.inner.iter().any(|r| r.class == *name) => format!("L{p}/{name};"),
            _ => t.descriptor(),
        };
        format!("({})V", self.params.iter().enumerate().map(|(i, (_, t))| descriptor(i, t)).collect::<String>())
    }

    /// Every constructor the harness calls to make it, this one's first, by owner and descriptor.
    pub fn constructors(&self) -> Vec<(String, String)> {
        let mut out = vec![(self.class.clone(), self.constructor())];
        for r in &self.inner {
            out.extend(r.constructors());
        }
        out
    }

    /// [`RecordType::constructors`] in a claim's words ([`crate::spec::Construction::Constructors`]), each with its
    /// parameters' types and names: `shop.Quote(shop.Money amount, int quantity)`, then `shop.Money(long cents)`.
    pub fn calls(&self) -> Vec<String> {
        let params = self.params.iter().map(|(n, t)| format!("{} {n}", t.java_name())).collect::<Vec<_>>().join(", ");
        let mut out = vec![format!("{}({params})", self.java_name())];
        for r in &self.inner {
            out.extend(r.calls());
        }
        out
    }

    /// The classes of the objects making it makes, this one's and every inner one's, as Java names.
    pub fn classes(&self) -> Vec<String> {
        let mut out = vec![self.java_name()];
        for r in &self.inner {
            out.extend(r.classes());
        }
        out
    }

    pub fn java_name(&self) -> String {
        self.class.replace('/', ".")
    }

    pub fn simple_name(&self) -> String {
        crate::classfile::simple_name_of(self.declared())
    }

    /// `Backoff(baseMillis: long, capMillis: long)`, for the domain; a class made by its constructor shows the
    /// constructions of its parameters, `Quote(amount: Money(cents: long), quantity: int)`.
    pub fn describe(&self) -> String {
        let mut nested = self.inner.iter();
        let params = self
            .params
            .iter()
            .enumerate()
            .map(|(i, (n, t))| match t {
                Type::Object(_) if self.is_dependency(i) => format!("{n}: null, a dependency of {}", t.java_name()),
                t if is_inner(self, i, t) => format!("{n}: {}", nested.next().map(RecordType::describe).unwrap_or_else(|| t.java_name())),
                _ => format!("{n}: {}", t.java_name()),
            })
            .collect::<Vec<_>>()
            .join(", ");
        format!("{}({params})", self.simple_name())
    }

    /// The domain's words for a parameter `name` of it: `name: Backoff(baseMillis: long, capMillis: long)` for a
    /// record, and for a class made by its constructor `name: a Quote made by its constructor, Quote(amount:
    /// Money(cents: long), quantity: int), from any arguments it accepts`, which is all a result over it claims.
    pub fn domain_part(&self, name: &str) -> String {
        if self.is_made() {
            format!("{name}: a {} made by its constructor, {}, from any arguments it accepts", self.simple_name(), self.describe())
        } else {
            format!("{name}: {}", self.describe())
        }
    }

    /// The domain's words for a parameter `name` of an interface type given an implementation ([`crate::given`]):
    /// `request: an implementation of HttpServletRequest that answers getMethod() (a String of ≤ 8 code units, not
    /// null) with one value on every call, and no other abstract method`.
    pub fn given_part(&self, name: &str, max_array_length: u32) -> String {
        let answers: Vec<String> = self
            .params
            .iter()
            .map(|(accessor, t)| match t {
                t if crate::values::is_string(t) => format!("{accessor}() (a String of ≤ {max_array_length} code units, not null)"),
                Type::Int => format!("{accessor}() (an int)"),
                t => format!("{accessor}() (a {})", t.java_name()),
            })
            .collect();
        match answers.split_last() {
            None => format!("{name}: an implementation of {} that answers none of its abstract methods", self.simple_name()),
            Some((one, [])) => format!("{name}: an implementation of {} that answers {one} with one value on every call, and no other abstract method", self.simple_name()),
            Some((last, rest)) => format!("{name}: an implementation of {} that answers {} and {last}, each with one value on every call, and no other abstract method", self.simple_name(), rest.join(", ")),
        }
    }

    /// For the previous version's object under a correspondence, the domain's words for how it is made: `a Quote
    /// made by its constructor, Quote(cents: long, quantity: int), from the new q's amount.cents and quantity as the
    /// correspondence's input equations say (old.q.cents == new.q.amount.cents, …), and satisfying them`.
    pub fn made_from(&self, name: &str) -> String {
        let Some(c) = &self.corresponds else { return self.domain_part(name) };
        let sources: Vec<String> = self.components.iter().map(|(leaf, _)| c.equations.iter().find(|e| e.old == *leaf).map(|e| e.new.clone()).unwrap_or_else(|| "?".into())).collect();
        let sources = match sources.split_last() {
            Some((last, rest)) if !rest.is_empty() => format!("{} and {last}", rest.join(", ")),
            _ => sources.join(""),
        };
        format!("a {} made by its constructor, {}, from the new {name}'s {sources} as the correspondence's input equations say ({}), and satisfying them", self.simple_name(), self.describe(), c.equations.iter().map(|e| e.text(name, name)).collect::<Vec<_>>().join(", "))
    }

    /// Whether the previous version's record can stand for this one: the same component types in the same order
    /// (a renamed component is the same value); for a class made by its constructor, the same construction
    /// (constructor parameter types, the inner constructions) and the same fields.
    pub fn same_shape(&self, other: &RecordType) -> bool {
        let leaves = self.components.len() == other.components.len() && self.components.iter().zip(&other.components).all(|((_, a), (_, b))| a == b);
        let made = match (&self.fields, &other.fields) {
            (None, None) => true,
            (Some(a), Some(b)) => {
                a.same_shape(b)
                    && self.params.len() == other.params.len()
                    && self.params.iter().zip(&other.params).all(|((_, a), (_, b))| a == b)
                    && self.inner.len() == other.inner.len()
                    && self.inner.iter().zip(&other.inner).all(|(a, b)| a.same_shape(b))
                    && self.dependencies == other.dependencies
            }
            _ => false,
        };
        leaves && made
    }
}

/// Where a reference of [`RefPath`] starts: the result, the receiver made by its constructor (`this`, O1 of
/// `llm-dlc/loops/application-core-objects.md`), the target's argument `args[i]`, or the `j`th of the objects the
/// list `args[i]`'s elements are picked among (`Element(i, j)`, V2).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Root {
    Result,
    Receiver,
    Arg(usize),
    Element(usize, usize),
}

/// The path identity relations name the `j`th of the objects the elements of the list `list` are picked among
/// (`values::ListAdapter`'s `m{j}`): `lines[0]` for the first, which is always the list's element 0 when it has
/// one, and `lines.m1` for another, the element at each index whose pick is it. Comparing the result with each of
/// them, before and now, compares it with each element: both versions' lists pick the same objects.
pub fn element_path(list: &str, j: usize) -> String {
    if j == 0 {
        format!("{list}[0]")
    } else {
        format!("{list}.m{j}")
    }
}

/// A reference that identity relations are observed over, in one version (step H3 of
/// `llm-dlc/loops/foundations-heap.md`): the result, an array parameter or an object parameter made by its
/// constructor, or a field of an object one of those reaches (`q.amount`), by its path.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RefPath {
    pub path: String,
    /// Its static type: a class's internal name as the new version has it (unrelocated), or an array's descriptor.
    pub ty: String,
    pub root: Root,
    /// The reference it is a field of, by index among the same version's paths (always an earlier one), and the
    /// field: its declaring class (unrelocated), name and descriptor. None for a root.
    pub field: Option<(usize, String, String, String)>,
}

impl RefPath {
    /// The field's reference for the version under `prefix` (`before`): its class, and a class in its descriptor,
    /// relocated there.
    pub fn field_in(&self, prefix: Option<&str>) -> Option<(usize, String, String, String)> {
        let (parent, owner, name, descriptor) = self.field.clone()?;
        Some(match prefix {
            Some(p) => {
                let descriptor = match descriptor.strip_prefix('L') {
                    Some(class) => format!("L{p}/{class}"),
                    None => descriptor,
                };
                (parent, format!("{p}/{owner}"), name, descriptor)
            }
            None => (parent, owner, name, descriptor),
        })
    }
}

/// Appends the references among the fields of an object at `path` (index `at` among `out`), depth first.
fn field_refs(out: &mut Vec<RefPath>, path: &str, at: usize, root: Root, fields: &Fields) {
    for (name, kind) in &fields.fields {
        let ty = match kind {
            // A String's identity is never observed: its content is compared.
            FieldKind::Value(_) | FieldKind::String => continue,
            FieldKind::Array(t) => t.descriptor(),
            FieldKind::Object(inner) => inner.class.clone(),
            FieldKind::Reference(t) => t.class_name().map(str::to_string).unwrap_or_else(|| t.descriptor()),
        };
        let descriptor = match kind {
            FieldKind::Object(_) => format!("L{ty};"),
            FieldKind::Reference(t) => t.descriptor(),
            _ => ty.clone(),
        };
        let here = out.len();
        out.push(RefPath { path: format!("{path}.{name}"), ty, root, field: Some((at, fields.class.clone(), name.clone(), descriptor)) });
        if let FieldKind::Object(inner) = kind {
            field_refs(out, &format!("{path}.{name}"), here, root, inner);
        }
    }
}

/// One argument of the target, made from the harness's flat parameters.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Slot {
    /// A primitive or array parameter: its index among the flat parameters.
    Plain(usize),
    /// A record built from the flat parameters from `first` on, one per component: `record` in the new version
    /// and `before` in the previous one (the same components, under `before/`), or none when the previous version
    /// takes the components themselves (a static method the components are passed to by expressions).
    Record { name: String, record: RecordType, before: Option<RecordType>, first: usize },
    /// A list parameter (V2 of `llm-dlc/loops/application-core-values.md`, taken by a regression check at the
    /// merge): one of the JDK's immutable lists, made by `List.of`, of at most `max_length` objects of the
    /// application class `element` (its Java name in the new version, `basket.Line`), as [`crate::values::ListAdapter`]
    /// says. The adapter's int choices are the flat parameters from `choices` on, in the order and under the names
    /// of `ListAdapter::choices`, and they pick each element among `elements`: `max_length` objects, each a
    /// [`Slot::Record`] named `{name}.m{i}` made by its constructor in both versions, so that any two elements may
    /// be one object. Each version's list is made of its own objects, from the same choices; an input outside what
    /// `ListAdapter::admitted` admits is skipped before anything is made.
    List { name: String, element: String, max_length: u32, choices: usize, elements: Vec<Slot> },
}

impl Slot {
    /// The values stream's adapter of a [`Slot::List`], whose rules make, read and rebuild its list.
    pub fn list_adapter(&self) -> Option<crate::values::ListAdapter> {
        match self {
            Slot::List { element, max_length, .. } => crate::values::ListAdapter::new(crate::spec::plans::ElementKind::Object { class: element.clone() }, *max_length, false).ok(),
            _ => None,
        }
    }
}

/// A list parameter for [`Layout::with_lists`]: the elements' class as each version makes it (the previous
/// version's under its own names, unprefixed, as an object parameter's is), and the list's bound.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ListParam {
    pub element: RecordType,
    pub before: Option<RecordType>,
    pub max_length: u32,
}

/// The class the harness calls `java.util.List.of` through, generated beside it ([`list_helper`]): the harness's
/// class file version (49) has no `invokestatic` of an interface's method, so each `of` of `0` to `k` elements is
/// a static method of a class of version 52 that only passes its arguments on, with no branch, so that it needs no
/// `StackMapTable` either.
pub const LISTS_CLASS: &str = "EquivalenceLists";

/// How the target's receiver and arguments are made from the harness's flat parameters, which are the symbolic
/// inputs the checker chooses: a record's components under `name.component`, `this.component` for the receiver's.
#[derive(Debug, Clone)]
pub struct Layout {
    /// The receiver of an instance method, always a [`Slot::Record`] named `this`.
    pub receiver: Option<Slot>,
    pub args: Vec<Slot>,
    /// The flat parameters, in slot order.
    pub params: Vec<Param>,
    /// The result's record in the new version and in the previous one, when the method returns a record of
    /// primitive components in that version. Without a relation between the results, both are of the same shape
    /// and compared component by component; under one, the relation names the components `result.c` and
    /// `previous.c`.
    pub result: (Option<RecordType>, Option<RecordType>),
    /// The fields of the result in the new version and in the previous one, when it is an object of an application
    /// class other than a record of primitive components (step H3): compared field by field, as an object
    /// parameter is, and followed for identity relations.
    pub result_fields: (Option<Fields>, Option<Fields>),
    /// Where the result's classes are related by a correspondence (step H5): the equations two results are compared
    /// under, in place of field-by-field equality, as the objects of a parameter of the same pair of classes are.
    pub result_equations: Option<Vec<FieldEquation>>,
    /// The object parameters that may be null or the same object as an earlier one (step H2), in slot order, each
    /// choice a boolean flat parameter after every leaf ([`Layout::choose`]).
    pub choices: Vec<Choice>,
    /// A correspondence's output relations for identity relations (H5's rest), each compared in place of "holds
    /// before iff it holds now" for its pair of [`Layout::identity_pairs`].
    pub identity_relations: Vec<IdentityRelation>,
    /// The checked exceptions either version declares (`throws`), which the harness tells apart after
    /// [`EXCEPTIONS`]: closing VF-015, under which a checked exception left the harness uncaught and no
    /// equivalence over a method that throws one could be verified ([`Layout::exceptions`]).
    pub checked: Vec<Checked>,
    /// The setup sequence (O3 of `llm-dlc/loops/application-core-objects.md`): calls on the receiver after it is
    /// made and before the target, in order, each in both versions on the same symbolic arguments. Empty for a
    /// constructor-only domain.
    pub setup: Vec<Setup>,
    /// Where the previous version has a dependency closure of its own: the classes relocated under `before/` with
    /// its build, libraries among them, which its descriptor names so ([`Layout::before_descriptor`]). Empty where
    /// both versions run on one class path: only the previous build is relocated then, and its records and results
    /// are known as such.
    pub relocated: std::collections::BTreeSet<String>,
}

/// One call of a setup sequence: a void instance method of the receiver's class, called on the receiver in both
/// versions before the target, its arguments flat parameters of the harness (`setup.0.n`). A call that throws ends
/// that version's history: its exception, the step's own category ([`setup_category`]), is the version's outcome,
/// compared with the other's, and the target is not called; the receiver's fields are compared as the history left
/// them. So an input a setup call rejects in one version only is a difference, never dropped.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Setup {
    /// The method's name.
    pub method: String,
    /// Its descriptor, of primitive parameters and `V`, the same in both versions.
    pub descriptor: String,
    /// The flat parameters that are its arguments, in order.
    pub args: Vec<usize>,
}

/// The category of an exception the setup call `step` threw, the `index`th class the harness tells apart: apart
/// from the target's, and from another step's, so that a history that ends earlier is never one that ends later.
pub fn setup_category(step: usize, index: usize) -> i32 {
    1000 * (step as i32 + 1) + index as i32 + 1
}

/// A checked exception class a version of the target declares in its `throws` clause.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Checked {
    /// The internal name, `org/apache/commons/codec/DecoderException`.
    pub class: String,
    /// Whether it is an application class, which the previous version has under `before/` like every other.
    pub application: bool,
}

/// The checked ones of the exceptions `declared` (a `throws` clause), each with the number of classes above it. An unchecked one
/// is caught by [`EXCEPTIONS`] already.
pub(crate) fn checked_among(cp: &crate::classpath::ClassPath, declared: Vec<String>) -> Vec<(usize, String)> {
    let unchecked = |c: &str| c == "java/lang/RuntimeException" || c == "java/lang/Error";
    declared.into_iter().filter_map(|name| {
        let supers = cp.superclasses(&name);
        (!unchecked(&name) && !supers.iter().any(|s| unchecked(s))).then_some((supers.len(), name))
    }).collect()
}

/// The checked exceptions as a harness catches them: most specific first, so that a declared subclass is told from its declared
/// superclass, with `java/lang/Exception` among them for one that nothing declares. Of none, none: the harness is as it was.
pub(crate) fn as_caught(cp: &crate::classpath::ClassPath, mut found: Vec<(usize, Checked)>) -> Vec<Checked> {
    const EXCEPTION: &str = "java/lang/Exception";
    if !found.is_empty() && !found.iter().any(|(_, c)| c.class == EXCEPTION) {
        found.push((cp.superclasses(EXCEPTION).len(), Checked { class: EXCEPTION.into(), application: false }));
    }
    found.sort_by(|a, b| b.0.cmp(&a.0).then(a.1.class.cmp(&b.1.class)));
    found.into_iter().map(|(_, c)| c).collect()
}

/// How an object parameter made by its constructor may be made otherwise (step H2 of
/// `llm-dlc/loops/foundations-heap.md`): null, or the same object as an earlier parameter of its class, each when a
/// boolean flat parameter of the harness says so. Both versions are given the same choice, so that their identity
/// relations start alike. The first flag that holds decides, null first; a flag naming a parameter that is null
/// itself is passed over, so that a parameter that may not be null never is; with none, the object is its own.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Choice {
    /// The parameter's name (`b`, or `this` for the receiver).
    pub name: String,
    /// The flat parameter that makes it null (`b.null`), where it may be.
    pub null: Option<usize>,
    /// For each earlier parameter it may be the same object as, that one's name and the flat parameter that makes it
    /// so (`b.same.a`).
    pub same: Vec<(String, usize)>,
    /// The earlier parameter it always is, with no flag (O2 of `llm-dlc/loops/application-core-objects.md`): a
    /// construction plan's node at two roots, one object and never two equal copies. That parameter has an object
    /// of its own, never null; this one's leaves are unused.
    pub always: Option<String>,
}

/// What a [`Choice`] made of a parameter on one input.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Made {
    /// An object of its own, made by its constructor from its leaves.
    Own,
    Null,
    /// The same object as the parameter named, which has one of its own.
    Same(String),
}

/// The groups of names that may be one object, from pairs (`--may-alias a,b`), closed under chains: each group in
/// the order of `order`, the groups by their first member.
pub fn alias_groups(pairs: &[(String, String)], order: &[String]) -> Vec<Vec<String>> {
    let mut groups: Vec<Vec<String>> = Vec::new();
    for (a, b) in pairs {
        let mut group: Vec<String> = groups.iter().filter(|g| g.contains(a) || g.contains(b)).flatten().cloned().chain([a.clone(), b.clone()]).collect();
        groups.retain(|g| !g.contains(a) && !g.contains(b));
        group.sort_by_key(|n| order.iter().position(|o| o == n).unwrap_or(usize::MAX));
        group.dedup();
        groups.push(group);
    }
    groups.sort_by_key(|g| g.first().and_then(|n| order.iter().position(|o| o == n)).unwrap_or(usize::MAX));
    groups
}

impl Layout {
    /// The usual layout: every parameter a primitive or an array, passed through.
    pub fn plain(names: &[String], types: &[Type]) -> Layout {
        Layout { receiver: None, args: (0..types.len()).map(Slot::Plain).collect(), params: params(names, types), result: (None, None), result_fields: (None, None), result_equations: None, choices: Vec::new(), identity_relations: Vec::new(), checked: Vec::new(), setup: Vec::new(), relocated: Default::default() }
    }

    /// Lets the object parameters `nullable` be null and those of each group of `groups` be one object (step H2):
    /// each a parameter made by its constructor in both versions (the receiver among them as `this`, which is never
    /// null), the members of a group of one class. Each choice is a boolean flat parameter appended after every leaf,
    /// so that the leaves keep their places. An error names the flag and what is wrong.
    pub fn choose(&mut self, nullable: &[String], groups: &[Vec<String>]) -> Result<(), String> {
        self.choose_in(nullable, groups, false)
    }

    /// [`Layout::choose`] for a regression check, or for a property check (`property`), whose one version makes
    /// each object by its constructor and whose array parameters' choices are the own checker's, given apart.
    pub fn choose_in(&mut self, nullable: &[String], groups: &[Vec<String>], property: bool) -> Result<(), String> {
        self.choose_roots(nullable, groups, property, false)
    }

    /// Choice slots for the paired array emitter, which reconstructs the arrays on each version's heap.
    pub fn choose_arrays(&mut self, nullable: &[String], groups: &[Vec<String>]) -> Result<(), String> {
        self.choose_roots(nullable, groups, false, true)
    }

    fn choose_roots(&mut self, nullable: &[String], groups: &[Vec<String>], property: bool, arrays: bool) -> Result<(), String> {
        let slots: Vec<&Slot> = self.receiver.iter().chain(self.args.iter()).collect();
        let names: Vec<String> = slots
            .iter()
            .map(|s| match s {
                Slot::Plain(i) => self.params[*i].name.clone(),
                Slot::Record { name, .. } | Slot::List { name, .. } => name.clone(),
            })
            .collect();
        let object = |name: &str, flag: &str| -> Result<(String, String), String> {
            let Some(at) = names.iter().position(|n| n == name) else {
                return Err(format!("{flag} {name}: no parameter is named {name}; the parameters are {}", names.join(", ")));
            };
            match slots[at] {
                Slot::Record { record, before: Some(previous), .. } if record.is_made() && previous.is_made() => Ok((record.class.clone(), previous.class.clone())),
                Slot::Record { record, before: None, .. } if property && record.is_made() => Ok((record.class.clone(), record.class.clone())),
                Slot::Record { record, before: None, .. } if record.is_made() => Err(format!("{flag} {name}: the previous version is given {name} by --before-arguments, which a choice of null or of the same object would not reach")),
                Slot::Record { record, .. } => Err(format!("{flag} {name}: {name} is a {}, a record of primitive components, which a regression check compares as a value; only an object made by its constructor may be null or the same as another here", record.simple_name())),
                Slot::List { .. } => Err(format!("{flag} {name}: {name} is a list, never null here, whose elements are the same object or not by its adapter's own choices; only an array parameter or an object made by its constructor may be null or the same as another")),
                Slot::Plain(i) if arrays && matches!(self.params[*i].ty, Type::Array(_)) => {
                    let class = self.params[*i].ty.java_name();
                    Ok((class.clone(), class))
                }
                Slot::Plain(i) if property => Err(format!("{flag} {name}: {name} is a {}, and only an array parameter or an object made by its constructor may be null or the same as another", self.params[*i].ty.java_name())),
                Slot::Plain(i) => {
                    let t = &self.params[*i].ty;
                    let arrays = if matches!(t, Type::Array(_)) { "; an array parameter may be, in a property check (jvmcontract prove)" } else { "" };
                    Err(format!("{flag} {name}: {name} is a {}, and in a regression check only an object parameter made by its constructor may be null or the same as another{arrays}", t.java_name()))
                }
            }
        };
        for name in nullable {
            object(name, "--nullable")?;
            if name == "this" {
                return Err("--nullable this: the receiver of an instance method is never null".into());
            }
        }
        for group in groups {
            let classes = group.iter().map(|n| object(n, "--may-alias").map(|c| (n, c))).collect::<Result<Vec<_>, _>>()?;
            if let Some(((a, ca), (b, cb))) = classes.iter().zip(classes.iter().skip(1)).find(|((_, x), (_, y))| x != y) {
                let what = if ca.0 != cb.0 { format!("a {} and a {}", crate::classfile::simple_name_of(&ca.0), crate::classfile::simple_name_of(&cb.0)) } else { format!("in the previous version a {} and a {}", crate::classfile::simple_name_of(&ca.1), crate::classfile::simple_name_of(&cb.1)) };
                return Err(format!("--may-alias {a},{b}: {what} are never one object"));
            }
        }
        let mut flat: Vec<(String, Type)> = self.params.iter().map(|p| (p.name.clone(), p.ty.clone())).collect();
        let add = |flat: &mut Vec<(String, Type)>, name: String| -> Result<usize, String> {
            if flat.iter().any(|(n, _)| *n == name) {
                return Err(format!("the choice's input {name} has the name of a leaf of the construction; rename the constructor's parameter"));
            }
            flat.push((name, Type::Boolean));
            Ok(flat.len() - 1)
        };
        let mut choices = Vec::new();
        for (at, name) in names.iter().enumerate() {
            let null = if nullable.contains(name) { Some(add(&mut flat, format!("{name}.null"))?) } else { None };
            let mut same = Vec::new();
            if let Some(group) = groups.iter().find(|g| g.contains(name)) {
                for other in group.iter().filter(|o| names.iter().position(|n| n == *o).is_some_and(|p| p < at)) {
                    same.push((other.clone(), add(&mut flat, format!("{name}.same.{other}"))?));
                }
            }
            if null.is_some() || !same.is_empty() {
                choices.push(Choice { name: name.clone(), null, same, always: None });
            }
        }
        let (flat_names, flat_types): (Vec<String>, Vec<Type>) = flat.into_iter().unzip();
        self.params = params(&flat_names, &flat_types);
        self.choices = choices;
        Ok(())
    }

    /// Makes the object parameter `name` always the same object as `other` (O2 of
    /// `llm-dlc/loops/application-core-objects.md`): a construction plan's node at two roots. Called after
    /// [`Layout::choose`]; the later of the two in slot order is the one made the same, and neither may have a
    /// choice of its own, so that the object they are is made by its constructor and never null.
    pub fn share(&mut self, name: &str, other: &str) -> Result<(), String> {
        let order: Vec<(String, String, Option<String>)> = self
            .receiver
            .iter()
            .chain(self.args.iter())
            .filter_map(|s| match s {
                Slot::Record { name, record, before, .. } if record.is_made() => Some((name.clone(), record.class.clone(), before.as_ref().map(|b| b.class.clone()))),
                _ => None,
            })
            .collect();
        let at = |n: &str| order.iter().position(|(x, _, _)| x == n).ok_or_else(|| format!("{n} is no object parameter made by its constructor, which alone may be one object with another"));
        let (i, j) = (at(name)?, at(other)?);
        if i == j {
            return Err(format!("{name} is shared with itself"));
        }
        if order[i].1 != order[j].1 || order[i].2 != order[j].2 {
            return Err(format!("{name} and {other} are a {} and a {}, never one object", crate::classfile::simple_name_of(&order[i].1), crate::classfile::simple_name_of(&order[j].1)));
        }
        let (later, earlier) = if i > j { (&order[i].0, &order[j].0) } else { (&order[j].0, &order[i].0) };
        if let Some(n) = [later, earlier].into_iter().find(|n| self.choice(n).is_some()) {
            return Err(format!("{n} is one object with another and has a choice of null or of another object as well: a shared object of its own is supported"));
        }
        if self.choices.iter().any(|c| c.always.as_deref() == Some(later.as_str())) {
            return Err(format!("{later} is the same object as {earlier}, and another parameter is the same as {later}: name the first of them"));
        }
        self.choices.push(Choice { name: later.clone(), null: None, same: Vec::new(), always: Some(earlier.clone()) });
        Ok(())
    }

    /// The choice of the parameter `name`, if it has one.
    pub fn choice(&self, name: &str) -> Option<&Choice> {
        self.choices.iter().find(|c| c.name == name)
    }

    /// What the choices make of each object parameter on an input whose flat parameter `i` is `flag(i)`, by name, as
    /// the harness decides it: the parameters without a choice are their own objects.
    pub fn made(&self, flag: &dyn Fn(usize) -> bool) -> Vec<(String, Made)> {
        self.made_roots(flag, false)
    }

    pub(crate) fn made_roots(&self, flag: &dyn Fn(usize) -> bool, arrays: bool) -> Vec<(String, Made)> {
        let mut out: Vec<(String, Made)> = Vec::new();
        for slot in self.receiver.iter().chain(self.args.iter()) {
            let name = match slot {
                Slot::Record { name, .. } => name,
                Slot::Plain(i) if arrays && matches!(self.params[*i].ty, Type::Array(_)) => &self.params[*i].name,
                _ => continue,
            };
            let made = match self.choice(name) {
                Some(Choice { always: Some(other), .. }) => Made::Same(other.clone()),
                Some(c) if c.null.is_some_and(flag) => Made::Null,
                Some(c) => c
                    .same
                    .iter()
                    .filter(|(_, i)| flag(*i))
                    .find_map(|(other, _)| match out.iter().find(|(n, _)| n == other).map(|(_, m)| m) {
                        Some(Made::Own) => Some(Made::Same(other.clone())),
                        Some(Made::Same(root)) => Some(Made::Same(root.clone())),
                        _ => None,
                    })
                    .unwrap_or(Made::Own),
                None => Made::Own,
            };
            out.push((name.clone(), made));
        }
        out
    }

    /// [`Layout::made`] on a witness's flat arguments.
    pub fn made_on(&self, arguments: &[crate::jbmc::Argument]) -> Vec<(String, Made)> {
        self.made(&|i| matches!(arguments.get(i), Some(crate::jbmc::Argument::Scalar(crate::interp::Value::Int(x))) if *x != 0))
    }

    /// The flat parameters that are choices' flags: a shrinker keeps them, so that it never merges or splits objects.
    pub fn flags(&self) -> Vec<usize> {
        self.choices.iter().flat_map(|c| c.null.into_iter().chain(c.same.iter().map(|(_, i)| *i))).collect()
    }

    /// The references a version's identity relations are over (step H3): the result when it is an array or an object
    /// with [`Layout::result_fields`] (`ret` the version's return type), each array parameter, each object parameter
    /// made by its constructor, and every reference field those reach. `previous` picks the previous version's
    /// objects; `with_args` leaves the parameters out when false (the previous version's arguments are expressions).
    pub fn references(&self, previous: bool, ret: &Type, with_args: bool) -> Vec<RefPath> {
        let mut out = Vec::new();
        let result_fields = if previous { &self.result_fields.1 } else { &self.result_fields.0 };
        match (result_fields, ret) {
            (Some(fields), _) => {
                out.push(RefPath { path: "result".into(), ty: fields.class.clone(), root: Root::Result, field: None });
                field_refs(&mut out, "result", 0, Root::Result, fields);
            }
            (None, Type::Array(_)) => out.push(RefPath { path: "result".into(), ty: ret.descriptor(), root: Root::Result, field: None }),
            _ => {}
        }
        if !with_args {
            return out;
        }
        // An ordinary receiver (O1) is a named root, `this`, like an object parameter.
        if let Some(Slot::Record { name, record, before, .. }) = &self.receiver {
            let made = if previous { before.as_ref() } else { Some(record) };
            if let Some(fields) = made.and_then(|r| r.fields.as_ref()) {
                let at = out.len();
                out.push(RefPath { path: name.clone(), ty: fields.class.clone(), root: Root::Receiver, field: None });
                field_refs(&mut out, name, at, Root::Receiver, fields);
            }
        }
        for (i, slot) in self.args.iter().enumerate() {
            match slot {
                Slot::Plain(p) if matches!(self.params[*p].ty, Type::Array(_)) => {
                    out.push(RefPath { path: self.params[*p].name.clone(), ty: self.params[*p].ty.descriptor(), root: Root::Arg(i), field: None });
                }
                Slot::Record { name, record, before, .. } => {
                    let made = if previous { before.as_ref() } else { Some(record) };
                    if let Some(fields) = made.and_then(|r| r.fields.as_ref()) {
                        let at = out.len();
                        out.push(RefPath { path: name.clone(), ty: fields.class.clone(), root: Root::Arg(i), field: None });
                        field_refs(&mut out, name, at, Root::Arg(i), fields);
                    }
                }
                // A list's objects (V2), each a root of its own: the result may be one of them. Their fields are
                // primitive (`equivalence` refuses an element class with a reference field).
                Slot::List { name, elements, .. } => {
                    for (j, e) in elements.iter().enumerate() {
                        let Slot::Record { record, before, .. } = e else { continue };
                        let made = if previous { before.as_ref() } else { Some(record) };
                        if let Some(fields) = made.and_then(|r| r.fields.as_ref()) {
                            out.push(RefPath { path: element_path(name, j), ty: fields.class.clone(), root: Root::Element(i, j), field: None });
                        }
                    }
                }
                Slot::Plain(_) => {}
            }
        }
        out
    }

    /// The object of a list a [`Root::Element`] names: the record slot it is made by.
    pub fn element(&self, i: usize, j: usize) -> Option<&Slot> {
        match self.args.get(i) {
            Some(Slot::List { elements, .. }) => elements.get(j),
            _ => None,
        }
    }

    /// The identity relations compared, each as "holds in the previous version iff in the new one" (step H3), as
    /// pairs of paths: every two references both versions have under the same paths, of the same static type in
    /// one of them. References of different static types are never the same object, since a class an input or a
    /// result is followed into extends `Object` directly, so those pairs are left out. Physical identities are
    /// never compared across versions.
    pub fn identity_pairs(&self, ret: &Type, before_ret: &Type, with_args: bool) -> Vec<(String, String)> {
        let new = self.references(false, ret, with_args);
        let old = self.references(true, before_ret, with_args);
        let ty_in = |refs: &[RefPath], path: &str| refs.iter().find(|r| r.path == path).map(|r| r.ty.clone());
        let mut pairs = Vec::new();
        for (i, x) in new.iter().enumerate() {
            for y in &new[i + 1..] {
                // Two objects of one list are two objects, made apart, in both versions.
                if matches!((x.root, y.root), (Root::Element(a, _), Root::Element(b, _)) if a == b) {
                    continue;
                }
                let (Some(ox), Some(oy)) = (ty_in(&old, &x.path), ty_in(&old, &y.path)) else { continue };
                if x.ty == y.ty || ox == oy {
                    pairs.push((x.path.clone(), y.path.clone()));
                }
            }
        }
        pairs
    }

    /// The correspondence's output relation compared for the identity relation `x == y` in place of "holds before
    /// iff it holds now", if it has one.
    pub fn identity_relation(&self, x: &str, y: &str) -> Option<&IdentityRelation> {
        self.identity_relations.iter().find(|r| r.is_for(x, y))
    }

    /// Lays out the receiver (new record, and the previous one when the previous version has it) and the
    /// parameters, of which `records[i]` says which are records (new, and previous when it has one), flattening
    /// each record into its components.
    pub fn new(receiver: Option<(RecordType, Option<RecordType>)>, names: &[String], types: &[Type], records: &[Option<(RecordType, Option<RecordType>)>], result: (Option<RecordType>, Option<RecordType>)) -> Layout {
        Layout::with_lists(receiver, names, types, records, &[], result)
    }

    /// As [`Layout::new`], with the list parameters `lists[i]` names ([`Slot::List`]): each laid out as the
    /// adapter's choices, then its `max_length` objects' leaves, as an object parameter's.
    pub fn with_lists(receiver: Option<(RecordType, Option<RecordType>)>, names: &[String], types: &[Type], records: &[Option<(RecordType, Option<RecordType>)>], lists: &[Option<ListParam>], result: (Option<RecordType>, Option<RecordType>)) -> Layout {
        let mut flat: Vec<(String, Type)> = Vec::new();
        let flatten = |flat: &mut Vec<(String, Type)>, name: &str, record: &RecordType| {
            for (c, t) in &record.components {
                flat.push((format!("{name}.{c}"), t.clone()));
            }
        };
        let receiver = receiver.map(|(record, before)| {
            flatten(&mut flat, "this", &record);
            Slot::Record { name: "this".into(), record, before, first: 0 }
        });
        let mut args = Vec::new();
        for (i, ((name, t), record)) in names.iter().zip(types).zip(records).enumerate() {
            let first = flat.len();
            if let Some(Some(list)) = lists.get(i) {
                let element = list.element.java_name();
                let adapter = crate::values::ListAdapter::new(crate::spec::plans::ElementKind::Object { class: element.clone() }, list.max_length, false);
                flat.extend(adapter.map(|a| a.choices(name)).unwrap_or_default().into_iter().map(|c| (c, Type::Int)));
                let mut elements = Vec::new();
                for m in 0..list.max_length {
                    let at = flat.len();
                    let made = format!("{name}.m{m}");
                    flatten(&mut flat, &made, &list.element);
                    elements.push(Slot::Record { name: made, record: list.element.clone(), before: list.before.clone(), first: at });
                }
                args.push(Slot::List { name: name.clone(), element, max_length: list.max_length, choices: first, elements });
                continue;
            }
            match record {
                Some((record, before)) => {
                    flatten(&mut flat, name, record);
                    args.push(Slot::Record { name: name.clone(), record: record.clone(), before: before.clone(), first });
                }
                None => {
                    flat.push((name.clone(), t.clone()));
                    args.push(Slot::Plain(first));
                }
            }
        }
        // A parameter an input equation's expression reads (H5's rest) is the flat parameter of its name.
        for slot in &mut args {
            let Slot::Record { before: Some(previous), .. } = slot else { continue };
            let Some(c) = &mut previous.corresponds else { continue };
            for source in &mut c.leaves {
                let Source::Computed(e) = source else { continue };
                for r in e.reads.iter_mut().filter(|r| r.param) {
                    r.leaf = flat.iter().position(|(n, _)| *n == r.path).unwrap_or(usize::MAX);
                }
            }
            for equation in &mut c.equations {
                let Some(e) = &mut equation.computed else { continue };
                for r in e.reads.iter_mut().filter(|r| r.param) {
                    r.leaf = flat.iter().position(|(n, _)| *n == r.path).unwrap_or(usize::MAX);
                }
            }
        }
        let (flat_names, flat_types): (Vec<String>, Vec<Type>) = flat.into_iter().unzip();
        Layout { receiver, args, params: params(&flat_names, &flat_types), result, result_fields: (None, None), result_equations: None, choices: Vec::new(), identity_relations: Vec::new(), checked: Vec::new(), setup: Vec::new(), relocated: Default::default() }
    }

    /// Appends the setup call `method` of `descriptor` (O3), whose arguments are the new flat parameters `args`,
    /// named by their path (`setup.0.n`). Called before [`Layout::choose`], whose flags come after every leaf.
    pub fn add_setup(&mut self, method: &str, descriptor: &str, args: &[(String, Type)]) -> Result<(), String> {
        if !self.choices.is_empty() {
            return Err("a setup call is laid out before the choices of null or one object".into());
        }
        let mut flat: Vec<(String, Type)> = self.params.iter().map(|p| (p.name.clone(), p.ty.clone())).collect();
        let mut at = Vec::new();
        for (name, t) in args {
            if flat.iter().any(|(n, _)| n == name) {
                return Err(format!("the setup call's argument {name} has the name of another input"));
            }
            flat.push((name.clone(), t.clone()));
            at.push(flat.len() - 1);
        }
        let (flat_names, flat_types): (Vec<String>, Vec<Type>) = flat.into_iter().unzip();
        self.params = params(&flat_names, &flat_types);
        self.setup.push(Setup { method: method.to_string(), descriptor: descriptor.to_string(), args: at });
        Ok(())
    }

    /// The setup sequence as a witness or a domain says it: `this.take(setup.0.n)`, each call on its arguments'
    /// names, or on their values as `value` gives them.
    pub fn setup_text(&self, value: &dyn Fn(usize) -> String) -> Vec<String> {
        self.setup.iter().map(|s| format!("this.{}({})", s.method, s.args.iter().map(|i| value(*i)).collect::<Vec<_>>().join(", "))).collect()
    }

    /// The flat parameters' types: the harness method's.
    pub fn types(&self) -> Vec<Type> {
        self.params.iter().map(|p| p.ty.clone()).collect()
    }

    /// The target's parameter types.
    pub fn target_types(&self) -> Vec<Type> {
        self.args
            .iter()
            .map(|s| match s {
                Slot::Plain(i) => self.params[*i].ty.clone(),
                Slot::Record { record, .. } => Type::Object(record.declared().to_string()),
                Slot::List { .. } => Type::Object(LIST.into()),
            })
            .collect()
    }

    /// The previous version's descriptor as relocated: its parameters and result, with every record of this layout
    /// under `before/`, since the previous version's classes are.
    pub fn before_descriptor(&self, params: &[Type], ret: &Type) -> String {
        self.before_descriptor_with(params, ret, &[])
    }

    /// As [`Layout::before_descriptor`], with the records the previous version takes that this layout has no
    /// counterpart of (built from expressions) relocated too.
    pub fn before_descriptor_with(&self, params: &[Type], ret: &Type, also: &[Option<RecordType>]) -> String {
        let relocated = |t: &Type| match t {
            Type::Object(name) => {
                // A given implementation is passed as the interface the previous version has: its own copy, or both's.
                let known = self.args.iter().any(|s| matches!(s, Slot::Record { before: Some(b), .. } if b.class == *name || b.given.as_ref().is_some_and(|g| g.strip_prefix("before/") == Some(name))))
                    || self.relocated.contains(name)
                    || self.result.1.as_ref().is_some_and(|previous| previous.class == *name)
                    || self.result_fields.1.as_ref().is_some_and(|previous| previous.class == *name)
                    || also.iter().flatten().any(|r| r.class == *name);
                if known {
                    format!("Lbefore/{name};")
                } else {
                    t.descriptor()
                }
            }
            _ => t.descriptor(),
        };
        format!("({}){}", params.iter().map(relocated).collect::<String>(), relocated(ret))
    }

    /// Whether the previous version is called on a receiver: the new version's receiver has a previous record.
    pub fn before_receiver(&self) -> bool {
        matches!(&self.receiver, Some(Slot::Record { before: Some(_), .. }))
    }

    /// The receiver and the arguments that are records, the receiver first.
    pub fn records(&self) -> Vec<&Slot> {
        self.receiver
            .iter()
            .chain(self.args.iter())
            .flat_map(|s| match s {
                Slot::Record { .. } => vec![s],
                Slot::List { elements, .. } => elements.iter().collect(),
                Slot::Plain(_) => Vec::new(),
            })
            .collect()
    }

    /// These calls are made by the observer, outside the target and constructor closures.
    pub(crate) fn calls_accessors(&self) -> bool {
        self.result_fields.0.iter().chain(&self.result_fields.1).any(Fields::calls_accessors)
            || self.records().into_iter().any(|s| match s {
                Slot::Record { record, before, .. } => std::iter::once(record).chain(before)
                    .any(|r| r.fields.as_ref().is_some_and(Fields::calls_accessors)),
                _ => false,
            })
    }

    /// The dependencies the inputs' constructions pass null ([`RecordType::dependencies`]), in the previous version
    /// and in the new, each by its path (`this.rates`) and its interface, an internal name without the previous
    /// version's `before/` prefix.
    pub fn dependencies(&self) -> (Vec<(String, String)>, Vec<(String, String)>) {
        let (mut before, mut after) = (Vec::new(), Vec::new());
        for slot in self.records() {
            let Slot::Record { name, record, before: old, .. } = slot else { continue };
            after.extend(record.dependency_paths(name));
            before.extend(old.as_ref().unwrap_or(record).dependency_paths(name));
        }
        (before, after)
    }

    /// The list parameters ([`Slot::List`]), in order.
    pub fn lists(&self) -> Vec<&Slot> {
        self.args.iter().filter(|s| matches!(s, Slot::List { .. })).collect()
    }

    /// Whether the regression harness compares the two versions' admission of an input (O2's negative control of
    /// a narrower new constructor, `llm-dlc/loops/application-core-objects.md`): an input that one version's
    /// constructors reject and the other's accept is a difference, not skipped, so that a constructor which rejects
    /// inputs admitted before can't shrink the claim to the inputs both accept. It holds when every object is made
    /// in both versions, of the same shape. An object made through a correspondence's input equations (step H5),
    /// or in the new version only, keeps the stated assumption that an input either constructor rejects is skipped.
    pub fn compares_admission(&self) -> bool {
        let records = self.records();
        !records.is_empty() && records.iter().all(|s| matches!(s, Slot::Record { before: Some(p), .. } if p.corresponds.as_ref().is_none_or(|c| c.same_shape)))
    }

    /// The exception classes the harness tells apart, as internal names, in the order its handlers catch them:
    /// a call's category is the index of the first that catches it, plus one. They are [`EXCEPTIONS`], then
    /// [`Layout::checked`], which is empty for a target without a `throws` clause (so its harness, and the proofs
    /// cached for it, are as before). The previous version's (`prefix`, `before`) has its application classes under
    /// the prefix, as the relocated build does.
    pub fn exceptions(&self, prefix: Option<&str>) -> Vec<String> {
        let checked = self.checked.iter().map(|c| match prefix {
            Some(p) if c.application => format!("{p}/{}", c.class),
            _ => c.class.clone(),
        });
        EXCEPTIONS.iter().map(|e| e.to_string()).chain(checked).collect()
    }

    /// What the harness makes the inputs with: every constructor it calls, in a claim's words under the version
    /// that calls it (`before: shop.Quote(long cents, int quantity)`, `after: shop.Money(long cents)`), and the
    /// classes of the objects they make, each sorted and once. A record the previous version is not given (its
    /// components passed by `--before-arguments`) is the new version's alone.
    pub fn made_with(&self) -> (Vec<String>, Vec<String>) {
        let mut calls = std::collections::BTreeSet::new();
        let mut classes = std::collections::BTreeSet::new();
        for slot in self.records() {
            let Slot::Record { record, before, .. } = slot else { continue };
            for (version, r) in [("before", before.as_ref()), ("after", Some(record))] {
                let Some(r) = r else { continue };
                calls.extend(r.calls().into_iter().map(|c| format!("{version}: {c}")));
                classes.extend(r.classes());
            }
        }
        (calls.into_iter().collect(), classes.into_iter().collect())
    }

    /// The claim roots of the check's inputs (O2 of `llm-dlc/loops/application-core-objects.md`, for the reuse
    /// stream's claim key): in each version, every method the harness calls to make the receiver, the arguments
    /// and the receiver's state, so that an edit of any of them alone changes the claim. They are each object's
    /// constructors, the inner objects' included ([`RecordType::constructors`], a plan's chosen descriptor among
    /// them), then the setup calls on the receiver ([`Layout::setup`]), in order and each once. The previous
    /// version's are under the names its classes have in its own build, without the `before/` prefix of the
    /// relocated build (a record's own names are unprefixed already), and include those of a receiver or record
    /// it is given by `--before-arguments` (`previous`). The target itself is not among them.
    pub fn construction_roots(&self, previous: Option<&BeforeMethod>) -> ConstructionRoots {
        let unprefixed = |class: &str| class.strip_prefix("before/").unwrap_or(class).to_string();
        let inits = |r: &RecordType| r.constructors().into_iter().map(|(owner, d)| crate::classfile::MemberRef::new(&unprefixed(&owner), "<init>", &d));
        let (mut before, mut after) = (Vec::new(), Vec::new());
        for slot in self.records() {
            if let Slot::Record { record, before: previous_record, .. } = slot {
                after.extend(inits(record));
                before.extend(inits(previous_record.as_ref().unwrap_or(record)));
            }
        }
        if let Some(p) = previous {
            for r in p.receiver.iter().chain(p.records.iter().flatten()) {
                before.extend(inits(r));
            }
        }
        // The setup calls are on the receiver, of the target's class in each version.
        let receiver_class = |version: bool| match &self.receiver {
            Some(Slot::Record { record, before: b, .. }) => Some(if version { record.class.clone() } else { b.as_ref().map(|b| b.class.clone()).or_else(|| previous.and_then(|p| p.receiver.as_ref()).map(|r| r.class.clone())).unwrap_or_else(|| record.class.clone()) }),
            _ => None,
        };
        for (roots, version) in [(&mut after, true), (&mut before, false)] {
            if let Some(class) = receiver_class(version) {
                roots.extend(self.setup.iter().map(|s| crate::classfile::MemberRef::new(&unprefixed(&class), &s.method, &s.descriptor)));
            }
            let mut seen = std::collections::HashSet::new();
            roots.retain(|m| seen.insert(m.clone()));
        }
        ConstructionRoots { before, after }
    }

    pub fn has_records(&self) -> bool {
        self.receiver.is_some() || self.result.0.is_some() || self.result.1.is_some() || self.args.iter().any(|s| matches!(s, Slot::Record { .. }))
    }

    /// `this: Backoff(baseMillis: long, capMillis: long) × attempt: int`; an array parameter is `a: int[] of
    /// length ≤ 8, not null`, as [`domain`] says.
    pub fn domain(&self, max_array_length: u32) -> String {
        let parts: Vec<(String, bool)> = self
            .receiver
            .iter()
            .chain(self.args.iter())
            .map(|s| match s {
                Slot::Plain(i) => {
                    let p = &self.params[*i];
                    if crate::values::is_string(&p.ty) {
                        (string_part(&p.name, max_array_length), false)
                    } else {
                        (format!("{}: {}", p.name, p.ty.java_name()), matches!(p.ty, Type::Array(_)))
                    }
                }
                // A plan's node at two roots (O2): the earlier root's object, which its own part describes.
                Slot::Record { name, .. } if self.choice(name).is_some_and(|c| c.always.is_some()) => (format!("{name}: the same object as {}", self.choice(name).and_then(|c| c.always.clone()).unwrap_or_default()), false),
                Slot::Record { name, record, before: Some(previous), .. } if previous.corresponds.as_ref().is_some_and(|c| !c.same_shape) => (format!("{}{}; in the previous version, {}", record.domain_part(name), self.or_null(name), previous.made_from(name)), false),
                Slot::Record { name, record, .. } if record.given.is_some() => (format!("{}{}", record.given_part(name, max_array_length), self.or_null(name)), false),
                Slot::Record { name, record, .. } => (format!("{}{}{}", record.domain_part(name), arrays_of(record, max_array_length), self.or_null(name)), false),
                Slot::List { name, max_length, elements, .. } => match elements.first() {
                    Some(Slot::Record { record, .. }) => (list_part(name, *max_length, record), false),
                    _ => (format!("{name}: the empty List.of(), not null"), false),
                },
            })
            .collect();
        let mut text = domain(parts, max_array_length);
        if self.params.iter().filter(|p| crate::values::is_string(&p.ty)).count() > 1 {
            text = format!("{text}; no two the same String object");
        }
        if !self.setup.is_empty() {
            let calls = self.setup_text(&|i| self.params[i].name.clone());
            let args: Vec<String> = self.setup.iter().flat_map(|s| &s.args).map(|i| format!("{}: {}", self.params[*i].name, self.params[*i].ty.java_name())).collect();
            let args = if args.is_empty() { String::new() } else { format!(" × {}", args.join(" × ")) };
            text = format!("{text}; this after the setup {}{args}", calls.join(" then "));
        }
        let groups = self.alias_groups();
        if groups.is_empty() {
            return text;
        }
        let listed = |names: &[String]| match names {
            [init @ .., last] if !init.is_empty() => format!("{} and {last}", init.join(", ")),
            _ => names.join(""),
        };
        let shared: Vec<String> = groups.iter().map(|g| format!("{} may be the same object", listed(g))).collect();
        format!("{text}; {}", shared.join("; "))
    }

    /// `, or null` for a parameter its choice lets be null.
    fn or_null(&self, name: &str) -> &'static str {
        if self.choice(name).is_some_and(|c| c.null.is_some()) {
            ", or null"
        } else {
            ""
        }
    }

    /// The groups of object parameters that may be one object, by name in slot order.
    pub fn alias_groups(&self) -> Vec<Vec<String>> {
        let pairs: Vec<(String, String)> = self.choices.iter().flat_map(|c| c.same.iter().map(|(o, _)| (o.clone(), c.name.clone()))).collect();
        let order: Vec<String> = self.receiver.iter().chain(self.args.iter()).filter_map(|s| if let Slot::Record { name, .. } = s { Some(name.clone()) } else { None }).collect();
        alias_groups(&pairs, &order)
    }
}

/// `, each array of length ≤ 4, not null, its own` for an object whose construction takes arrays (O1), each a leaf
/// of its own; empty for one that takes none.
fn arrays_of(record: &RecordType, max_array_length: u32) -> String {
    let mut out = String::new();
    if record.components.iter().any(|(_, t)| matches!(t, Type::Array(_))) {
        out.push_str(&format!(", each array of its construction of length ≤ {max_array_length}, not null, and no two the same array"));
    }
    // A String leaf (J1's O2) is bounded as a String parameter is ([`string_part`]).
    if record.components.iter().any(|(_, t)| crate::values::is_string(t)) {
        out.push_str(&format!(", each String of its construction of ≤ {max_array_length} code units, not null"));
    }
    out
}

/// The domain of a proof, from each parameter's `name: type` and whether it is an array: the parts joined by
/// ` × `. An array parameter is `of length ≤ N, not null`, and with two or more of them the domain ends `; no two
/// the same array`, since both engines give each array parameter an array of its own (JBMC under
/// `--java-assume-inputs-non-null`). A claim the JVM refutes only with a null or a shared array is outside the
/// domain, and the domain says so (step 1d of `llm-dlc/loops/sound-verdicts.md`).
/// Whether `t` is `String[]`: an array parameter whose cells are Strings of the check's bound, or null.
pub fn is_string_array(t: &Type) -> bool {
    matches!(t, Type::Array(element) if crate::values::is_string(element))
}

/// A String parameter's part of a domain: `code: String of ≤ 8 code units, not null`, any UTF-16 code units
/// (`values::StringAdapter`'s domain, its bound the check's).
pub fn string_part(name: &str, max_length: u32) -> String {
    format!("{name}: String of ≤ {max_length} code units, not null")
}

/// A list parameter's part of a domain ([`Slot::List`], `values::ListAdapter`'s domain): `lines: an immutable
/// List.of of ≤ 3 elements, not null, each a Line made by its constructor, Line(unitCents: long, quantity: int),
/// from any arguments it accepts, any two of them possibly one object`.
pub fn list_part(name: &str, max_length: u32, element: &RecordType) -> String {
    format!("{name}: an immutable List.of of ≤ {max_length} elements, not null, each a {} made by its constructor, {}, from any arguments it accepts, any two of them possibly one object", element.simple_name(), element.describe())
}

pub fn domain(parts: Vec<(String, bool)>, max_array_length: u32) -> String {
    let arrays = parts.iter().filter(|(_, array)| *array).count();
    let joined = parts
        .into_iter()
        .map(|(part, array)| if array { format!("{part} of length ≤ {max_array_length}, not null") } else { part })
        .collect::<Vec<_>>()
        .join(" × ");
    if arrays > 1 {
        format!("{joined}; no two the same array")
    } else {
        joined
    }
}

/// [`domain`] for plain parameters, some arrays among them null perhaps (`nullable`, by name: `a: int[] of length
/// ≤ 8, or null`) or one array with others (`groups`, by name: `; a and b may be the same array`), the rest of
/// them no two the same array. With neither, it is [`domain`]'s text.
pub fn domain_of(params: &[Param], max_array_length: u32, nullable: &[String], groups: &[Vec<String>]) -> String {
    let is_array = |p: &Param| matches!(p.ty, Type::Array(_));
    let has_strings = params.iter().any(|p| crate::values::is_string(&p.ty) || is_string_array(&p.ty));
    let has_objects = params.iter().any(|p| crate::bmc::reference_inputs::heap_array(&p.ty));
    if nullable.is_empty() && groups.is_empty() && !has_strings && !has_objects {
        return domain(params.iter().map(|p| (format!("{}: {}", p.name, p.ty.java_name()), is_array(p))).collect(), max_array_length);
    }
    let or_null = |p: &Param| if nullable.contains(&p.name) { "or null" } else { "not null" };
    let joined = params
        .iter()
        .map(|p| match (is_array(p), nullable.contains(&p.name)) {
            // A String is a value of at most the bound in code units, and a String[] an array of such, null among them.
            _ if crate::values::is_string(&p.ty) => format!("{}: String of ≤ {max_array_length} code units, {}", p.name, or_null(p)),
            _ if is_string_array(&p.ty) => format!("{}: String[] of length ≤ {max_array_length}, {}, each element a String of ≤ {max_array_length} code units of its own or null", p.name, or_null(p)),
            _ if crate::bmc::reference_inputs::row_element(&p.ty).is_some() => format!("{}: {} of length ≤ {max_array_length}, {}, each row null or of length ≤ {max_array_length} with unrestricted elements, any rows may share an array", p.name, p.ty.java_name(), or_null(p)),
            _ if crate::bmc::reference_inputs::component(&p.ty).is_some() => format!("{}: {} of length ≤ {max_array_length}, {}, cells null or fresh exact component instances with arbitrary int fields, any cells may share an instance", p.name, p.ty.java_name(), or_null(p)),
            (true, true) => format!("{}: {} of length ≤ {max_array_length}, or null", p.name, p.ty.java_name()),
            (true, false) => format!("{}: {} of length ≤ {max_array_length}, not null", p.name, p.ty.java_name()),
            (false, _) => format!("{}: {}", p.name, p.ty.java_name()),
        })
        .collect::<Vec<_>>()
        .join(" × ");
    let listed = |names: &[String]| match names {
        [one] => one.clone(),
        [init @ .., last] => format!("{} and {last}", init.join(", ")),
        [] => String::new(),
    };
    let mut tail: Vec<String> = groups.iter().map(|g| format!("{} may be the same array", listed(g))).collect();
    let arrays: Vec<&Param> = params.iter().filter(|p| is_array(p)).collect();
    let together = |a: &str, b: &str| groups.iter().any(|g| g.iter().any(|n| n == a) && g.iter().any(|n| n == b));
    let others = arrays.iter().enumerate().any(|(i, a)| arrays[i + 1..].iter().any(|b| !together(&a.name, &b.name)));
    if others {
        tail.push(if groups.is_empty() { "no two the same array" } else { "no other two the same array" }.to_string());
    }
    if tail.is_empty() {
        joined
    } else {
        format!("{joined}; {}", tail.join("; "))
    }
}

/// The relation between the previous version's result and the new one's (`--results-agree-when`): a boolean
/// expression over the new parameters, `previous` (the previous version's result, in the slot `previous`) and
/// `result` (the new version's, in the slot `result`), which must hold whenever both versions return. A result
/// that is a record of primitive components is in the expression as its components, `previous.c` and `result.c`,
/// each read from the record into a slot of its own; two record results that are both null agree, and one null
/// alone does not. A result that is an object of an application class (step H5 of
/// `llm-dlc/loops/foundations-heap.md`) is in it by its field paths, `previous.cents` and `result.amount.cents`,
/// read through the object where the harness evaluates it; two null objects agree, one alone does not, and a path
/// through a null field does not hold.
#[derive(Debug, Clone)]
pub struct Relation {
    pub expr: Expr,
    pub previous: u16,
    pub result: u16,
    /// The previous version's result record and the slots its components are read into, when it is a record.
    pub previous_components: Option<(RecordType, Vec<u16>)>,
    /// The new version's, likewise.
    pub result_components: Option<(RecordType, Vec<u16>)>,
    /// The first slot after those the components take, or 0 when neither result is a record.
    pub slots_end: u16,
    /// The previous version's result, when it is an object read by its field paths: its fields (under `before/`).
    pub previous_object: Option<Fields>,
    /// The new version's, likewise.
    pub result_object: Option<Fields>,
    /// The previous version's objects the relation reads by their field paths as the call left them (H5's rest),
    /// by the new version's name of the parameter and the local the object is in.
    pub previous_objects: Vec<(String, u16)>,
}

impl Relation {
    /// Whether the previous version's result is a reference the relation reads (a record or an object), so that a
    /// null one agrees only with a null one.
    pub fn previous_read(&self) -> bool {
        self.previous_components.is_some() || self.previous_object.is_some()
    }

    /// Likewise for the new version's result.
    pub fn result_read(&self) -> bool {
        self.result_components.is_some() || self.result_object.is_some()
    }
}

/// The name of the previous version's result in a result relation.
pub const PREVIOUS: &str = "previous";

/// The prefix of the previous version's parameters in a result relation (H5's rest): a correspondence's `old.n`
/// is `before$n` there, `old.q.cents` `before$q.cents`. `$` keeps it apart from the new version's names, which
/// are its parameters' as compiled.
pub const BEFORE: &str = "before$";

/// The previous version's parameters a result relation reads, by [`BEFORE`]'s names, each once in the order
/// read, and whether it is read as a whole (not followed by a field).
fn previous_reads(text: &str) -> Vec<(String, bool)> {
    let mut out: Vec<(String, bool)> = Vec::new();
    let mut rest = text;
    while let Some(at) = rest.find(BEFORE) {
        let starts = at == 0 || !rest[..at].ends_with(|c: char| c.is_alphanumeric() || c == '_' || c == '$' || c == '.');
        let after = &rest[at + BEFORE.len()..];
        let end = after.find(|c: char| !(c.is_alphanumeric() || c == '_' || c == '$')).unwrap_or(after.len());
        rest = &after[end..];
        if !starts || end == 0 {
            continue;
        }
        let whole = !rest.trim_start().starts_with('.');
        let name = after[..end].to_string();
        match out.iter_mut().find(|(n, _)| *n == name) {
            Some((_, w)) => *w |= whole,
            None => out.push((name, whole)),
        }
    }
    out
}

/// The claim roots of a check's inputs in each version ([`Layout::construction_roots`]): the methods the harness
/// calls to make them, which a claim key's closures must cover along with the target.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ConstructionRoots {
    pub before: Vec<crate::classfile::MemberRef>,
    pub after: Vec<crate::classfile::MemberRef>,
}

/// The previous version of the method, when it is not the target under the same name with the same parameters:
/// a method renamed or moved, or whose parameters were reordered, added, removed or retyped. The arguments it
/// is called with are expressions over the new version's parameters (`--before-arguments`); without them, the
/// parameters must be the same and are passed through. A record the previous version takes, as its receiver or
/// a parameter, that the new version has no record of the same shape for is built from the new parameters by a
/// constructor call among the arguments, `new Window(this.lo, this.hi)`, the receiver's first.
#[derive(Debug, Clone)]
pub struct BeforeMethod {
    /// The internal name of the class as it was, before relocation (`net/example/Clock`).
    pub owner: String,
    pub method: String,
    pub descriptor: String,
    pub params: Vec<Type>,
    /// The parameter names, for the report.
    pub names: Vec<String>,
    /// The arguments as written, one per parameter (one more, first, for a receiver built by an expression),
    /// separated by commas.
    pub arguments: Option<String>,
    /// The record the previous version is a method of, when its receiver is built by an expression among the
    /// arguments: the new version is static, or a method of a record of other components.
    pub receiver: Option<RecordType>,
    /// By parameter, the record of primitive components it is, built by an expression among the arguments.
    pub records: Vec<Option<RecordType>>,
    /// The previous version's return type.
    pub ret: Type,
    /// The relation its result and the new one's must satisfy, as written, when it is not equality: a boolean
    /// expression over the new parameters, `previous` and `result`.
    pub relation: Option<String>,
}

impl BeforeMethod {
    /// `pkg.Class#method(args)`, or `method(args)` when the class is `class_internal`; with a receiver built by an
    /// expression, `method(args) on new Rec(...)`.
    pub fn display(&self, class_internal: &str) -> String {
        let name = if self.owner == class_internal { self.method.clone() } else { format!("{}#{}", self.owner.replace('/', "."), self.method) };
        match &self.arguments {
            Some(a) if self.receiver.is_some() => {
                let pieces = split_arguments(a);
                match pieces.split_first() {
                    Some((receiver, rest)) => format!("{name}({}) on {receiver}", rest.join(", ")),
                    None => format!("{name}({a})"),
                }
            }
            Some(a) => format!("{name}({a})"),
            None => format!("{name}({})", self.names.join(", ")),
        }
    }

    /// What the arguments stand for, in order: the receiver when it is built by an expression, then each
    /// parameter, with its name, type and the record it is when it is one.
    pub fn expected(&self) -> Vec<(String, Type, Option<&RecordType>)> {
        let receiver = self.receiver.as_ref().map(|r| ("this".to_string(), Type::Object(r.class.clone()), Some(r)));
        let records = self.records.iter().map(Option::as_ref).chain(std::iter::repeat(None));
        receiver.into_iter().chain(self.names.iter().zip(&self.params).zip(records).map(|((n, t), r)| (n.clone(), t.clone(), r))).collect()
    }

    /// The types of the arguments as given: the receiver's, when it is built by an expression, then the parameters'.
    pub fn argument_types(&self) -> Vec<Type> {
        self.expected().into_iter().map(|(_, t, _)| t).collect()
    }

    /// The previous version's descriptor as relocated under `before/`: every record it takes or returns is there.
    pub fn relocated_descriptor(&self, layout: &Layout) -> String {
        layout.before_descriptor_with(&self.params, &self.ret, &self.records)
    }

    /// The expressions of `--before-arguments` as written, one per flat parameter of the previous version (a record
    /// built by `new R(a, b)` as one per component, `a` and `b`), in the order [`Self::parse_arguments`] computes
    /// them; empty without expressions.
    pub fn argument_sources(&self) -> Vec<String> {
        let Some(text) = &self.arguments else { return Vec::new() };
        let mut out = Vec::new();
        for piece in split_arguments(text) {
            let inner = piece
                .strip_prefix("new")
                .filter(|rest| rest.starts_with(char::is_whitespace))
                .and_then(|rest| rest.trim_end().strip_suffix(')'))
                .and_then(|rest| rest.split_once('('))
                .map(|(_, inner)| inner);
            match inner {
                Some(inner) => out.extend(split_arguments(inner)),
                None => out.push(piece),
            }
        }
        out
    }

    /// Parses the arguments against the new version's parameters: each must have the type of the parameter it is
    /// passed as (an `int` expression for a `byte`, `short` or `char` parameter is narrowed as a cast is), and an
    /// array parameter is passed by name. `first_free_slot` is for a quantifier's variable.
    pub fn parse_arguments(&self, params: &[Param], args: &[Slot], first_free_slot: u16) -> Result<Option<Vec<CallArg>>, Error> {
        let Some(text) = &self.arguments else {
            // Passed through as the new version's are: each plain parameter, and each object the layout makes in
            // both versions as the previous version's class.
            let new: Vec<Type> = args
                .iter()
                .map(|a| match a {
                    Slot::Plain(i) => params[*i].ty.clone(),
                    Slot::Record { record, before, .. } => Type::Object(before.as_ref().unwrap_or(record).class.clone()),
                    Slot::List { .. } => Type::Object(LIST.into()),
                })
                .collect();
            if new != self.params {
                return Err(Error::new(format!(
                    "the previous version takes ({}) and the new one ({}); give the previous version's arguments as expressions over the new parameters with --before-arguments",
                    self.params.iter().map(Type::java_name).collect::<Vec<_>>().join(", "),
                    new.iter().map(Type::java_name).collect::<Vec<_>>().join(", ")
                )));
            }
            return Ok(None);
        };
        let expected = self.expected();
        for (name, t, record) in &expected {
            if record.is_none() && expr::ty_of(t).is_none() && expr::element_ty(t).is_none() {
                return Err(Error::new(format!("the previous version's parameter {name} has type {}; an argument can be given for integral and boolean parameters, for arrays of those, and for records whose components are primitive", t.java_name())));
            }
        }
        let pieces = split_arguments(text);
        // A receiver to build comes first, whatever follows.
        if let (Some(r), Some(first)) = (&self.receiver, pieces.first()) {
            if !first.starts_with("new") {
                self.parse_record(r, "this", first, params, first_free_slot)?;
            }
        }
        if pieces.len() != expected.len() {
            let plural = |n: usize| if n == 1 { "argument".to_string() } else { format!("{n} arguments") };
            let what = match &self.receiver {
                Some(r) => format!("{} takes {} after its receiver, a {} to build first", self.method, plural(self.params.len()), r.simple_name()),
                None => format!("{} takes {}", self.method, plural(self.params.len())),
            };
            return Err(Error::new(format!("{what}, {} given", pieces.len())));
        }
        let mut args = Vec::new();
        for (i, ((name, t, record), piece)) in expected.iter().zip(&pieces).enumerate() {
            let position = match &self.receiver {
                Some(_) if i == 0 => "the receiver".to_string(),
                Some(_) => format!("argument {i}"),
                None => format!("argument {}", i + 1),
            };
            args.push(match record {
                Some(record) => self.parse_record(record, name, piece, params, first_free_slot)?,
                None => parse_argument(&self.method, &position, t, piece, params, first_free_slot)?,
            });
        }
        Ok(Some(args))
    }

    /// `new Window(lo, hi)`: the previous version's record `record`, built from one expression per component.
    fn parse_record(&self, record: &RecordType, name: &str, piece: &str, params: &[Param], first_free_slot: u16) -> Result<CallArg, Error> {
        let simple = record.simple_name();
        let hint = || format!("new {simple}({})", record.components.iter().map(|(c, _)| c.clone()).collect::<Vec<_>>().join(", "));
        let inner = piece
            .strip_prefix("new")
            .filter(|rest| rest.starts_with(char::is_whitespace))
            .map(str::trim_start)
            .and_then(|rest| rest.strip_suffix(')'))
            .and_then(|rest| rest.split_once('('))
            .filter(|(class, _)| class.trim() == simple || class.trim() == record.java_name())
            .map(|(_, inner)| inner);
        let Some(inner) = inner else {
            let what = if name == "this" { format!("the previous version is a method of the record {simple}; build its receiver") } else { format!("the previous version's parameter {name} is the record {simple}; build it") };
            return Err(Error::new(format!("{what} from the new parameters as the first argument, {}", hint())));
        };
        let values = split_arguments(inner);
        if values.len() != record.components.len() {
            return Err(Error::new(format!("{simple} has {} components, {} given; build it as {}", record.components.len(), values.len(), hint())));
        }
        let mut components = Vec::new();
        for ((c, t), value) in record.components.iter().zip(&values) {
            match parse_argument(&format!("new {simple}"), &format!("the component {c}"), t, value, params, first_free_slot)? {
                CallArg::Value(e) => components.push(e),
                _ => return Err(Error::new(format!("the component {c} of {simple} must be a value"))),
            }
        }
        Ok(CallArg::Record(record.clone(), components))
    }

    /// Parses the result relation, if one was given, over the new parameters, `previous` (the previous version's
    /// result of type `self.ret`, in slot `previous`) and `result` (the new version's of type `ret`, in slot
    /// `result`). A result that is a record (`records`: the new version's, the previous one's) is in the
    /// expression as its components, `result.c` and `previous.c`, in slots from `first_free_slot` on, and one that
    /// is an object of an application class (`objects`: the new version's fields, the previous one's) by its field
    /// paths. Without a relation, the return types must be the same, and the results are compared for equality.
    /// Without `--before-arguments`, the relation may also read the previous version's parameters (H5's rest), by
    /// the names [`BEFORE`] gives them: a primitive one, `before$n`, as the new version's in its place (`args`), and
    /// an object made by its constructor by its field paths as the call left the previous version's object,
    /// `before$q.cents` (`previous_objects`: by the new version's name, the local it is in and its fields).
    #[allow(clippy::too_many_arguments)]
    pub fn parse_relation(&self, params: &[Param], args: &[Slot], previous_objects: &[(String, u16, Fields)], ret: &Type, records: &(Option<RecordType>, Option<RecordType>), objects: &(Option<Fields>, Option<Fields>), previous: u16, result: u16, first_free_slot: u16) -> Result<Option<Relation>, Error> {
        let Some(text) = &self.relation else {
            if self.ret != *ret {
                return Err(Error::new(format!(
                    "the previous version returns {} and the new one {}; say how the results are related with --results-agree-when, a boolean expression over the new parameters, previous and result",
                    self.ret.java_name(),
                    ret.java_name()
                )));
            }
            return Ok(None);
        };
        for (side, t, record, object) in [("previous", &self.ret, &records.1, &objects.1), ("new", ret, &records.0, &objects.0)] {
            if expr::ty_of(t).is_none() && expr::element_ty(t).is_none() && record.is_none() && object.is_none() {
                return Err(Error::new(format!("the {side} version returns {}; a relation can be given between integral, boolean and array results, records of primitive components, and objects of application classes", t.java_name())));
            }
        }
        for p in params {
            if p.name == PREVIOUS || p.name == RESULT {
                return Err(Error::new(format!("the parameter {} has the name the relation uses for a result", p.name)));
            }
        }
        let mut names = params.to_vec();
        let mut next = first_free_slot;
        let mut components = |name: &str, t: &Type, slot: u16, record: &Option<RecordType>| -> Option<(RecordType, Vec<u16>)> {
            match record {
                Some(record) => {
                    let mut slots = Vec::new();
                    for (c, t) in &record.components {
                        names.push(Param { name: format!("{name}.{c}"), ty: t.clone(), slot: next });
                        slots.push(next);
                        next += t.slots();
                    }
                    Some((record.clone(), slots))
                }
                None => {
                    names.push(Param { name: name.into(), ty: t.clone(), slot });
                    None
                }
            }
        };
        let previous_components = components(PREVIOUS, &self.ret, previous, &records.1);
        let result_components = components(RESULT, ret, result, &records.0);
        // An object result is read by its field paths, the previous version's through its classes under before/.
        let previous_object = records.1.is_none().then(|| objects.1.as_ref().map(|f| f.under("before/"))).flatten();
        let result_object = records.0.is_none().then(|| objects.0.clone()).flatten();
        let mut read: Vec<(String, Fields)> = [(PREVIOUS, &previous_object), (RESULT, &result_object)].into_iter().filter_map(|(n, f)| f.clone().map(|f| (n.to_string(), f))).collect();
        // The previous version's parameters it reads (H5's rest): a primitive one as the new version's in its
        // place, an object by its field paths as the call left the previous version's.
        let mut previous_read = Vec::new();
        for (name, whole) in previous_reads(text) {
            let shown = format!("old.{name}");
            if self.arguments.is_some() {
                return Err(Error::new(format!("the result relation reads {shown}: the previous version's parameters are read only where it gets the new version's arguments, without --before-arguments")));
            }
            let Some(i) = self.names.iter().position(|n| *n == name) else {
                return Err(Error::new(format!("the result relation reads {shown}, which is not a parameter of the previous version ({})", self.names.join(", "))));
            };
            let at = format!("{BEFORE}{name}");
            match args.get(i) {
                Some(Slot::Plain(k)) if !whole => return Err(Error::new(format!("the result relation reads a field of {shown}, which is a {}, not an object", params[*k].ty.java_name()))),
                Some(Slot::Plain(k)) if params[*k].ty.is_primitive() => names.push(Param { name: at, ty: params[*k].ty.clone(), slot: params[*k].slot }),
                Some(Slot::Plain(k)) => return Err(Error::new(format!("the result relation reads {shown}, a {}: it reads the previous version's primitive parameters as a whole and its objects' primitive field paths", params[*k].ty.java_name()))),
                Some(Slot::Record { name: new_name, .. }) => match previous_objects.iter().find(|(n, _, _)| n == new_name) {
                    Some(_) if whole => return Err(Error::new(format!("the result relation reads {shown} as a whole; read a primitive field path of it, {shown}.f, as the call left it"))),
                    Some((_, slot, fields)) => {
                        if !names.iter().any(|p| p.name == at) {
                            names.push(Param { name: at.clone(), ty: Type::Object(fields.class.clone()), slot: *slot });
                            read.push((at, fields.clone()));
                            previous_read.push((new_name.clone(), *slot));
                        }
                    }
                    None => return Err(Error::new(format!("the result relation reads {shown}, which is not an object the previous version gets made by its constructor"))),
                },
                Some(Slot::List { .. }) => return Err(Error::new(format!("the result relation reads {shown}, a list, which it has no terms for"))),
                None => return Err(Error::new(format!("the result relation reads {shown}, which is not a parameter of the previous version ({})", self.names.join(", ")))),
            }
        }
        let expr = expr::parse_over_objects(text, &names, None, next, None, &read).map_err(|e| Error::new(format!("in the result relation: {e}")))?;
        if expr.ty() != expr::Ty::Boolean {
            return Err(Error::new("in the result relation: the expression must be boolean"));
        }
        let slots_end = if previous_components.is_some() || result_components.is_some() { next } else { 0 };
        Ok(Some(Relation { expr, previous, result, previous_components, result_components, slots_end, previous_object, result_object, previous_objects: previous_read }))
    }
}

/// Splits an argument list at the commas outside parentheses and brackets.
fn split_arguments(text: &str) -> Vec<String> {
    let mut out = Vec::new();
    let mut depth = 0i32;
    let mut current = String::new();
    for c in text.chars() {
        match c {
            '(' | '[' => depth += 1,
            ')' | ']' => depth -= 1,
            ',' if depth == 0 => {
                out.push(current.trim().to_string());
                current.clear();
                continue;
            }
            _ => {}
        }
        current.push(c);
    }
    if !current.trim().is_empty() || !out.is_empty() {
        out.push(current.trim().to_string());
    }
    out
}

/// One argument of the previous version: an array parameter passed by name, or a value of the parameter's type
/// (an `int` expression for a `byte`, `short` or `char` parameter is narrowed as a cast is).
fn parse_argument(method: &str, position: &str, t: &Type, piece: &str, params: &[Param], first_free_slot: u16) -> Result<CallArg, Error> {
    if let Some(p) = params.iter().find(|p| p.name == piece && matches!(p.ty, Type::Array(_))) {
        if p.ty != *t {
            return Err(Error::new(format!("{position} of {method} must be {}, {} is {}", t.java_name(), p.name, p.ty.java_name())));
        }
        return Ok(CallArg::Array(p.name.clone(), p.slot));
    }
    let e = expr::parse_value(piece, params, None, first_free_slot)?;
    let ok = match expr::ty_of(t) {
        Some(expr::Ty::Boolean) => e.ty() == expr::Ty::Boolean,
        Some(expr::Ty::Int) => e.ty() == expr::Ty::Int,
        Some(expr::Ty::Long) => e.ty() != expr::Ty::Boolean,
        _ => false,
    };
    if !ok {
        let wanted = match expr::ty_of(t) {
            Some(expr::Ty::Boolean) => "boolean".to_string(),
            Some(expr::Ty::Int) => "int".to_string(),
            Some(expr::Ty::Long) => "a number".to_string(),
            None => format!("the {} parameter {}", t.java_name(), params.iter().find(|p| p.ty == *t).map(|p| p.name.as_str()).unwrap_or("itself")),
        };
        return Err(Error::new(format!("{position} of {method} must be {wanted}")));
    }
    Ok(CallArg::Value(e))
}

/// Lays out the method's parameters in local-variable slots, as the static harness method receives them.
pub fn params(names: &[String], types: &[Type]) -> Vec<Param> {
    let mut slot = 0;
    names
        .iter()
        .zip(types)
        .map(|(name, ty)| {
            let p = Param { name: name.clone(), ty: ty.clone(), slot };
            slot += ty.slots();
            p
        })
        .collect()
}

fn kind_of(t: &Type) -> Kind {
    match t {
        Type::Long => Kind::Long,
        Type::Float => Kind::Float,
        Type::Double => Kind::Double,
        Type::Object(_) | Type::Array(_) => Kind::Ref,
        _ => Kind::Int,
    }
}

/// Generates the harness for `class_internal.method(params) -> ret`, comparing it with `before/class_internal`.
/// Each array parameter is copied before the calls, exactly as long, so that the version before writes into the
/// copy and the version after into the array itself, and the two are compared element by element afterwards;
/// `max_array_length` bounds the copying and comparing loops. An array result is compared the same way. A record
/// among the receiver and the arguments (`layout`) is built from its components in both versions before the calls,
/// and the input is skipped when a constructor throws; a record result is compared component by component.
pub fn generate(class_internal: &str, method: &str, layout: &Layout, ret: &Type, unchanged_unless: Option<&str>, max_array_length: u32, before: Option<&BeforeMethod>) -> Result<Harness, Error> {
    crate::phases::timed(crate::phases::Step::Harness, || generate_untimed(class_internal, method, layout, ret, unchanged_unless, max_array_length, before))
}

fn generate_untimed(class_internal: &str, method: &str, layout: &Layout, ret: &Type, unchanged_unless: Option<&str>, max_array_length: u32, before: Option<&BeforeMethod>) -> Result<Harness, Error> {
    // This harness compares array elements as primitive values. A reference
    // needs an observation of its own, which the element loop cannot emit.
    // String[] inputs supported by the paired property check take another path.
    let unsupported_array = |t: &Type| matches!(t, Type::Array(element) if !element.is_primitive());
    if unsupported_array(ret) {
        return Err(Error::new(format!("{method} returns {}. This check compares only arrays with primitive elements.", ret.java_name())));
    }
    if let Some(p) = layout.params.iter().find(|p| unsupported_array(&p.ty)) {
        return Err(Error::new(format!("parameter {} has type {}. This check compares only arrays with primitive elements.", p.name, p.ty.java_name())));
    }
    let mut harness = generate_in(class_internal, method, layout, ret, unchanged_unless, max_array_length, before, false)?;
    harness.probe = generate_in(class_internal, method, layout, ret, unchanged_unless, max_array_length, before, true)?.bytes;
    Ok(harness)
}

/// Whether a harness skips some inputs before the calls: the probe is only worth running when it does.
pub fn skips_inputs(layout: &Layout, unchanged_unless: Option<&str>, before: Option<&BeforeMethod>) -> bool {
    unchanged_unless.is_some() || !layout.records().is_empty() || before.is_some_and(|b| b.arguments.is_some())
}

/// Emits the harness's failure: `throw new AssertionError()`.
fn emit_failure(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder) {
    let assertion_error = pool.class("java/lang/AssertionError");
    let init = pool.method_ref("java/lang/AssertionError", "<init>", "()V");
    code.op_u16(0xbb, assertion_error); // new
    code.op(0x59); // dup
    code.op_u16(0xb7, init); // invokespecial
    code.op(0xbf); // athrow
}

#[allow(clippy::too_many_arguments)]
fn generate_in(class_internal: &str, method: &str, layout: &Layout, ret: &Type, unchanged_unless: Option<&str>, max_array_length: u32, before: Option<&BeforeMethod>, probe: bool) -> Result<Harness, Error> {
    let params = &layout.params;
    let descriptor = format!("({}){}", layout.target_types().iter().map(Type::descriptor).collect::<String>(), ret.descriptor());
    let check_descriptor = format!("({})V", params.iter().map(|p| p.ty.descriptor()).collect::<String>());
    let arg_slots: u16 = params.iter().map(|p| p.ty.slots()).sum();
    let records = layout.records();
    // A record the previous version has no counterpart of is passed to it as its components, by expressions.
    if before.is_none_or(|b| b.arguments.is_none()) && records.iter().any(|s| matches!(s, Slot::Record { before: None, .. })) {
        return Err(Error::new("the previous version takes the record's components; give its arguments as expressions over them with --before-arguments"));
    }

    // Locals after the parameters: a copy of each array parameter, then a, ea, b, eb, then the index of the
    // copying and comparing loops, which the scope's quantifiers reuse.
    let copies: Vec<(u16, u16, Type)> = params
        .iter()
        .filter_map(|p| match &p.ty {
            Type::Array(element) => Some((p.slot, (**element).clone())),
            _ => None,
        })
        .enumerate()
        .map(|(i, (slot, element))| (slot, arg_slots + i as u16, element))
        .collect();
    let is_void = *ret == Type::Void;
    let ret_kind = kind_of(ret);
    // The previous version's result has its own type when a relation between the results is given.
    let before_ret = before.map(|b| &b.ret).unwrap_or(ret);
    let before_ret_kind = kind_of(before_ret);
    let a = arg_slots + copies.len() as u16;
    let ea = a + if is_void { 0 } else { before_ret.slots() };
    let b = ea + 1;
    let eb = b + if is_void { 0 } else { ret.slots() };
    let index = eb + 1;
    // Each record among the receiver and the arguments, built in both versions: the new one's object, then the
    // previous one's.
    let objects = index + 1;
    let object_slots = |i: usize| (objects + 2 * i as u16, objects + 2 * i as u16 + 1);
    // The declared change is over the flat parameters; where a parameter is given an implementation of its
    // interface ([`crate::given`]), over that object too, the new version's, as the method reads it:
    // `request != null && !request.getMethod().equals("GET")`.
    let scope = match unchanged_unless {
        Some(src) => {
            let given: Vec<(Param, Fields)> = records
                .iter()
                .enumerate()
                .filter_map(|(i, slot)| match slot {
                    Slot::Record { name, record, .. } if record.given.is_some() => record.fields.clone().map(|f| (Param { name: name.clone(), ty: Type::Object(record.class.clone()), slot: object_slots(i).0 }, f)),
                    _ => None,
                })
                .collect();
            let visible: Vec<Param> = params.iter().cloned().chain(given.iter().map(|(p, _)| p.clone())).collect();
            let read: Vec<(String, Fields)> = given.into_iter().map(|(p, f)| (p.name, f)).collect();
            let scope = expr::parse_over_objects(src, &visible, None, index, None, &read)?;
            if scope.ty() != expr::Ty::Boolean {
                return Err(Error::new("the expression must be boolean"));
            }
            // Read once the objects are made, so before any constructor could reject the input in one version
            // only: with a given implementation alone, none can.
            if scope.reads_objects() {
                if let Some(other) = records.iter().find_map(|s| match s {
                    Slot::Record { name, record, .. } if record.given.is_none() => Some(name),
                    _ => None,
                }) {
                    return Err(Error::new(format!("--unchanged-unless reads an object the check gives an implementation of ({}), and {other} is an object or a record made by its constructor: the declared change would be decided after a constructor could reject the input, which is not supported yet", read.iter().map(|(n, _)| n.as_str()).collect::<Vec<_>>().join(", "))));
                }
            }
            Some(scope)
        }
        None => None,
    };
    // Each list parameter's list in each version, the new one's then the previous one's, then the elements one is
    // made of, picked.
    let lists = layout.lists();
    let list_locals = objects + 2 * records.len() as u16;
    let list_slot = |l: usize, previous: bool| list_locals + 2 * l as u16 + u16::from(previous);
    let picked = list_locals + 2 * lists.len() as u16;
    let widest = lists.iter().map(|s| if let Slot::List { max_length, .. } = s { *max_length as u16 } else { 0 }).max().unwrap_or(0);
    // The previous version's arguments, when they are expressions: computed into locals after the objects, with a
    // quantifier's variable after those.
    let temps = picked + widest;
    let before_args = match before {
        Some(b) => b.parse_arguments(params, &layout.args, temps + b.argument_types().iter().map(Type::slots).sum::<u16>())?,
        None => None,
    };
    let relation = match before {
        Some(b) if is_void || b.ret == Type::Void => {
            if b.relation.is_some() || b.ret != *ret {
                return Err(Error::new(format!("the previous version returns {} and the new one {}; a regression proof relates the results of two methods that return", b.ret.java_name(), ret.java_name())));
            }
            None
        }
        Some(bm) => {
            // The previous version's objects made by their constructor, which the relation may read as the call
            // left them (H5's rest).
            let previous_objects: Vec<(String, u16, Fields)> = records
                .iter()
                .enumerate()
                .filter_map(|(i, slot)| match slot {
                    Slot::Record { name, before: Some(previous), .. } => previous.fields.as_ref().map(|f| (name.clone(), object_slots(i).1, f.under("before/"))),
                    _ => None,
                })
                .collect();
            bm.parse_relation(params, &layout.args, &previous_objects, ret, &layout.result, &layout.result_fields, a, b, temps + bm.argument_types().iter().map(Type::slots).sum::<u16>())?
        }
        None => None,
    };
    let bound = i32::try_from(max_array_length).unwrap_or(i32::MAX);

    let mut writer = ClassWriter::new(CLASS);
    writer.source_file = Some(format!("{CLASS}.java"));
    writer.default_constructor();
    let mut code = CodeBuilder::new();
    code.max_locals = arg_slots;
    code.max_stack = 16 + 4 * arg_slots;

    // The scope: return early on the inputs the developer meant to change. One that reads an object is decided
    // once the objects are made, below.
    if let Some(scope) = scope.as_ref().filter(|s| !s.reads_objects()) {
        let proceed = code.label();
        expr::emit(scope, &mut code, &mut writer.pool);
        code.if_zero(Cond::Eq, proceed);
        code.return_(None);
        code.bind(proceed);
    }

    // A list's choices outside what its adapter admits (`ListAdapter::admitted`: the length within the bound, each
    // pick an object made so far) are no list of the domain, and skipped before anything is made.
    for slot in &lists {
        let Slot::List { max_length, choices, .. } = slot else { continue };
        let (skip, admitted) = (code.label(), code.label());
        let length = params[*choices].slot;
        code.load(Kind::Int, length);
        code.if_zero(Cond::Lt, skip);
        code.load(Kind::Int, length);
        code.iconst(*max_length as i32);
        code.if_icmp(Cond::Gt, skip);
        for i in 1..*max_length as usize {
            let pick = params[choices + i].slot;
            code.load(Kind::Int, pick);
            code.if_zero(Cond::Lt, skip);
            code.load(Kind::Int, pick);
            code.iconst(i as i32);
            code.if_icmp(Cond::Gt, skip);
        }
        code.goto(admitted);
        code.bind(skip);
        code.return_(None);
        code.bind(admitted);
    }

    // The copies: as long as the array, filled by a loop of at most the bound's iterations.
    for (slot, copy, element) in &copies {
        code.load(Kind::Ref, *slot);
        code.op(0xbe); // arraylength
        code.op_u8(0xbc, newarray_code(element)); // newarray
        code.store(Kind::Ref, *copy);
        let loop_ = code.label();
        let done = code.label();
        code.iconst(0);
        code.store(Kind::Int, index);
        code.bind(loop_);
        code.load(Kind::Int, index);
        code.iconst(bound);
        code.if_icmp(Cond::Ge, done);
        code.load(Kind::Int, index);
        code.load(Kind::Ref, *slot);
        code.op(0xbe); // arraylength
        code.if_icmp(Cond::Ge, done);
        code.load(Kind::Ref, *copy);
        code.load(Kind::Int, index);
        code.load(Kind::Ref, *slot);
        code.load(Kind::Int, index);
        code.op(array_load(element));
        code.op(array_store(element));
        code.iinc(index, 1);
        code.goto(loop_);
        code.bind(done);
    }

    // The records, from their components, in both versions: the new version's objects, then the previous one's. An
    // input both versions' constructors reject is outside the statement, and skipped as the scope skips an input;
    // one that only one version's reject is a difference (O2, [`Layout::compares_admission`]), unless an object is
    // made in one version only or through a correspondence's input equations, where any rejection is skipped. An
    // array leaf of the previous version's object is its copy, so that the two versions' heaps are apart, while
    // each version's objects share what its arrays are.
    let copied_params: Vec<Param> = params.iter().map(|p| match copies.iter().find(|(slot, _, _)| *slot == p.slot) {
        Some((_, copy, _)) => Param { slot: *copy, ..p.clone() },
        None => p.clone(),
    }).collect();
    if !records.is_empty() {
        // One version's objects, in order: the previous version's when `previous_version`.
        let emit_version = |code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, previous_version: bool| {
            for (i, slot) in records.iter().enumerate() {
                let Slot::Record { name, record, before: previous, first } = slot else { unreachable!("records() returns records") };
                let (new_local, old_local) = object_slots(i);
                let (made, prefix, local) = match (previous_version, previous) {
                    (false, _) => (record, None, new_local),
                    (true, Some(p)) => (p, Some("before"), old_local),
                    (true, None) => continue,
                };
                // A choice (step H2): null where its flag says so, or the same object as an earlier parameter that
                // is not null, in both versions alike; otherwise an object of its own.
                let done = code.label();
                // A plan's node at two roots (O2): the same object as the earlier one, always, and no other choice.
                let always = layout.choice(name).and_then(|c| c.always.as_ref());
                if let Some(other) = always {
                    let at = records.iter().position(|s| matches!(s, Slot::Record { name: n, .. } if n == other)).expect("an earlier object parameter");
                    let (other_new, other_old) = object_slots(at);
                    code.load(Kind::Ref, if prefix.is_some() { other_old } else { other_new });
                    code.store(Kind::Ref, local);
                }
                if let Some(c) = layout.choice(name) {
                    if let Some(flag) = c.null {
                        let own = code.label();
                        code.load(Kind::Int, params[flag].slot);
                        code.if_zero(Cond::Eq, own);
                        code.op(0x01); // aconst_null
                        code.store(Kind::Ref, local);
                        code.goto(done);
                        code.bind(own);
                    }
                    for (other, flag) in &c.same {
                        let next = code.label();
                        let at = records.iter().position(|s| matches!(s, Slot::Record { name: n, .. } if n == other)).expect("a parameter of the group");
                        let (other_new, other_old) = object_slots(at);
                        let other_local = if prefix.is_some() { other_old } else { other_new };
                        code.load(Kind::Int, params[*flag].slot);
                        code.if_zero(Cond::Eq, next);
                        code.load(Kind::Ref, other_local);
                        code.if_null(next);
                        code.load(Kind::Ref, other_local);
                        code.store(Kind::Ref, local);
                        code.goto(done);
                        code.bind(next);
                    }
                }
                if always.is_none() {
                    let leaf_params = if prefix.is_some() { &copied_params } else { params };
                    emit_construct(code, pool, made, prefix, leaf_params, &mut made.leaves(*first).into_iter());
                    code.store(Kind::Ref, local);
                }
                code.bind(done);
            }
        };
        // JBMC matches a handler by the exception's own class, not a superclass it has no model of: each class the
        // harness tells apart has a handler, and Throwable last. A handler pops the exception and goes to `then`.
        let catch_all = |code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, start: Label, end: Label, then: Label| {
            let handler = code.label();
            code.bind(handler);
            code.op(0x57); // pop the exception
            code.goto(then);
            for exception in EXCEPTIONS.iter().chain(["java/lang/Throwable"].iter()) {
                let catch_type = pool.class(exception);
                code.handler(start, end, handler, Some(catch_type));
            }
        };
        let built = code.label();
        let skipped = code.label();
        if layout.compares_admission() {
            // The new version's objects; then the previous version's, once where the new ones were made and once
            // where they were rejected, so that which version rejects the input is where the code is.
            let (new_start, new_end, new_rejected) = (code.label(), code.label(), code.label());
            code.bind(new_start);
            emit_version(&mut code, &mut writer.pool, false);
            code.bind(new_end);
            let (old_start, old_end, old_rejected) = (code.label(), code.label(), code.label());
            code.bind(old_start);
            emit_version(&mut code, &mut writer.pool, true);
            code.bind(old_end);
            code.goto(built);
            catch_all(&mut code, &mut writer.pool, new_start, new_end, new_rejected);
            catch_all(&mut code, &mut writer.pool, old_start, old_end, old_rejected);
            // The previous version's constructors reject what the new version's accept: a difference.
            code.bind(old_rejected);
            emit_failure(&mut code, &mut writer.pool);
            // The new version's reject it: a difference, unless the previous version's reject it too.
            code.bind(new_rejected);
            let (both_start, both_end) = (code.label(), code.label());
            code.bind(both_start);
            emit_version(&mut code, &mut writer.pool, true);
            code.bind(both_end);
            emit_failure(&mut code, &mut writer.pool);
            catch_all(&mut code, &mut writer.pool, both_start, both_end, skipped);
        } else {
            let (start, end) = (code.label(), code.label());
            code.bind(start);
            emit_version(&mut code, &mut writer.pool, false);
            emit_version(&mut code, &mut writer.pool, true);
            code.bind(end);
            code.goto(built);
            catch_all(&mut code, &mut writer.pool, start, end, skipped);
        }
        code.bind(skipped);
        code.return_(None);
        code.bind(built);
        code.max_locals = code.max_locals.max(temps);
        // Under a correspondence (step H5), the two objects as made must satisfy its equations: an input on which
        // they do not is outside the relation, and skipped.
        let outside = code.label();
        let inside = code.label();
        let mut related = false;
        for (i, slot) in records.iter().enumerate() {
            let Slot::Record { record, before: Some(previous), .. } = slot else { continue };
            let (Some(c), Some(fields), Some(old_fields)) = (&previous.corresponds, &record.fields, &previous.fields) else { continue };
            // Implied equations of two objects of the same shape (H5's rest) are only compared.
            if c.same_shape {
                continue;
            }
            let (new_local, old_local) = object_slots(i);
            let scratch = code.max_locals;
            let used = compare_corresponding(&mut code, &mut writer.pool, old_local, new_local, old_fields, fields, &c.equations, &[], params, scratch, outside);
            code.max_locals = code.max_locals.max(used);
            related = true;
        }
        if related {
            code.goto(inside);
            code.bind(outside);
            code.return_(None);
            code.bind(inside);
        }
    }

    // A scope that reads an object: decided on the new version's, as made. An input on which the expression throws
    // (a path through a null object) is not one it holds of, so not among those the change is meant for, and the
    // versions are compared on it.
    if let Some(scope) = scope.as_ref().filter(|s| s.reads_objects()) {
        let (start, end, handler, proceed) = (code.label(), code.label(), code.label(), code.label());
        code.bind(start);
        expr::emit(scope, &mut code, &mut writer.pool);
        code.bind(end);
        code.if_zero(Cond::Eq, proceed);
        code.return_(None);
        code.bind(handler);
        code.op(0x57); // pop the exception
        code.bind(proceed);
        // Each class the harness tells apart has a handler, as for a call (JBMC matches by the exception's own).
        for exception in EXCEPTIONS.iter().chain(["java/lang/Throwable"].iter()) {
            let catch_type = writer.pool.class(exception);
            code.handler(start, end, handler, Some(catch_type));
        }
    }

    // The previous version's arguments, from the new parameters; an input for which one cannot be computed (a
    // division by zero in the expression, a record its constructor rejects) is outside the relation, and skipped
    // as the scope skips an input.
    let before_types: Vec<Type> = match before {
        Some(b) => b.argument_types(),
        None => params.iter().map(|p| p.ty.clone()).collect(),
    };
    if let Some(args) = &before_args {
        let map_start = code.label();
        let map_end = code.label();
        let mapped = code.label();
        code.bind(map_start);
        let mut slot = temps;
        for (arg, t) in args.iter().zip(&before_types) {
            match arg {
                CallArg::Value(e) => {
                    expr::emit_promoted(e, expr::ty_of(t).unwrap_or(expr::Ty::Int), &mut code, &mut writer.pool);
                    match t {
                        Type::Byte => code.op(0x91),  // i2b
                        Type::Char => code.op(0x92),  // i2c
                        Type::Short => code.op(0x93), // i2s
                        _ => {}
                    }
                    code.store(kind_of(t), slot);
                }
                CallArg::Array(_, from) => {
                    let copy = copies.iter().find(|(s, _, _)| s == from).map(|(_, copy, _)| *copy).unwrap_or(*from);
                    code.load(Kind::Ref, copy);
                    code.store(Kind::Ref, slot);
                }
                CallArg::Record(record, components) => {
                    expr::emit_record(record, &format!("before/{}", record.class), components, &mut code, &mut writer.pool);
                    code.store(Kind::Ref, slot);
                }
            }
            slot += t.slots();
        }
        code.bind(map_end);
        code.goto(mapped);
        let handler = code.label();
        code.bind(handler);
        code.op(0x57); // pop the exception
        code.return_(None);
        // As for the records built from the components: JBMC matches a handler by the exception's own class.
        for exception in EXCEPTIONS.iter().chain(["java/lang/Throwable"].iter()) {
            let catch_type = writer.pool.class(exception);
            code.handler(map_start, map_end, handler, Some(catch_type));
        }
        code.bind(mapped);
        code.max_locals = code.max_locals.max(slot);
        for arg in args {
            code.max_locals = code.max_locals.max(arg.slots_used());
        }
    }

    let (before_class, before_method, before_descriptor) = match before {
        Some(b) => (b.owner.as_str(), b.method.as_str(), b.relocated_descriptor(layout)),
        None => (class_internal, method, layout.before_descriptor(&layout.target_types(), ret)),
    };
    let before_owner = format!("before/{before_class}");
    // Each list, in each version, from its choices over that version's objects, in the shape `ListAdapter::java`
    // writes: element 0 the first object, element i the object its pick names among the first i + 1; then
    // `List.of` over the first `length` of them, through [`LISTS_CLASS`].
    for (l, slot) in lists.iter().enumerate() {
        let Slot::List { max_length, choices, elements, .. } = slot else { continue };
        let k = *max_length as usize;
        for previous in [false, true] {
            let made = |j: usize| {
                let at = records.iter().position(|r| *r == &elements[j]).expect("a list's object is a record");
                let (new_local, old_local) = object_slots(at);
                if previous { old_local } else { new_local }
            };
            for i in 0..k {
                code.load(Kind::Ref, made(i));
                code.store(Kind::Ref, picked + i as u16);
                for j in 0..i {
                    let next = code.label();
                    code.load(Kind::Int, params[choices + i].slot);
                    code.iconst(j as i32);
                    code.if_icmp(Cond::Ne, next);
                    code.load(Kind::Ref, made(j));
                    code.store(Kind::Ref, picked + i as u16);
                    code.bind(next);
                }
            }
            let done = code.label();
            for n in 0..=k {
                let next = code.label();
                if n < k {
                    code.load(Kind::Int, params[*choices].slot);
                    code.iconst(n as i32);
                    code.if_icmp(Cond::Ne, next);
                }
                for i in 0..n {
                    code.load(Kind::Ref, picked + i as u16);
                }
                let of = writer.pool.method_ref(LISTS_CLASS, "of", &list_of_descriptor(n));
                code.op_u16(0xb8, of); // invokestatic
                code.store(Kind::Ref, list_slot(l, previous));
                code.goto(done);
                code.bind(next);
            }
            code.bind(done);
        }
    }
    code.max_locals = code.max_locals.max(temps);
    // The probe: every input that gets this far fails it, and the calls below are never reached.
    if probe {
        emit_failure(&mut code, &mut writer.pool);
    }
    for (owner, value_slot, flag_slot, on_copies) in [(before_owner.as_str(), a, ea, true), (class_internal, b, eb, false)] {
        let value_kind = if on_copies { before_ret_kind } else { ret_kind };
        if !is_void {
            match value_kind {
                Kind::Int => code.iconst(0),
                Kind::Long => code.op(0x09),
                Kind::Float => code.op(0x0b),
                Kind::Double => code.op(0x0e),
                Kind::Ref => code.op(0x01),
            }
            code.store(value_kind, value_slot);
        }
        code.iconst(0);
        code.store(Kind::Int, flag_slot);
        let try_start = code.label();
        let try_end = code.label();
        let join = code.label();
        // The setup sequence (O3), on this version's receiver: a call that throws ends the history, its category
        // the version's outcome, and the target is not called.
        if !layout.setup.is_empty() {
            let receiver = layout.receiver.as_ref().ok_or_else(|| Error::new("a setup sequence is called on a receiver, and the target is static"))?;
            let at = records.iter().position(|r| *r == receiver).expect("the receiver is a record");
            let (new_local, old_local) = object_slots(at);
            for (k, step) in layout.setup.iter().enumerate() {
                let (start, end, next) = (code.label(), code.label(), code.label());
                code.bind(start);
                code.load(Kind::Ref, if on_copies { old_local } else { new_local });
                for i in &step.args {
                    code.load(kind_of(&params[*i].ty), params[*i].slot);
                }
                let setup = writer.pool.method_ref(owner, &step.method, &step.descriptor);
                code.op_u16(0xb6, setup); // invokevirtual
                code.bind(end);
                code.goto(next);
                for (e, exception) in layout.exceptions(on_copies.then_some("before")).iter().enumerate() {
                    let handler = code.label();
                    code.bind(handler);
                    code.op(0x57); // pop the exception
                    code.iconst(setup_category(k, e));
                    code.store(Kind::Int, flag_slot);
                    code.goto(join);
                    let catch_type = writer.pool.class(exception);
                    code.handler(start, end, handler, Some(catch_type));
                }
                code.bind(next);
            }
        }
        code.bind(try_start);
        // The object of this version standing for a record: the previous version's for the calls on the copies.
        let object_of = |slot: &Slot| -> Option<u16> {
            let i = records.iter().position(|r| *r == slot)?;
            let (new_local, old_local) = object_slots(i);
            Some(if on_copies { old_local } else { new_local })
        };
        // The previous version is called on a receiver only when it has one: the same record as the new version's,
        // or one built by an expression, first among its arguments; a static one gets the components.
        let built_receiver = on_copies && before.is_some_and(|b| b.receiver.is_some());
        let on_receiver = if on_copies { layout.before_receiver() || built_receiver } else { layout.receiver.is_some() };
        if let (Some(receiver), true, false) = (&layout.receiver, on_receiver, built_receiver) {
            code.load(Kind::Ref, object_of(receiver).expect("the receiver is a record"));
        }
        if on_copies && before_args.is_some() {
            let mut slot = temps;
            for t in &before_types {
                code.load(kind_of(t), slot);
                slot += t.slots();
            }
        } else {
            for arg in &layout.args {
                match arg {
                    Slot::Plain(i) => {
                        let p = &params[*i];
                        match copies.iter().find(|(slot, _, _)| *slot == p.slot) {
                            Some((_, copy, _)) if on_copies => code.load(Kind::Ref, *copy),
                            _ => code.load(kind_of(&p.ty), p.slot),
                        }
                    }
                    Slot::Record { .. } => code.load(Kind::Ref, object_of(arg).expect("an argument record")),
                    Slot::List { .. } => code.load(Kind::Ref, list_slot(lists.iter().position(|l| *l == arg).expect("a list parameter"), on_copies)),
                }
            }
        }
        let target = if on_copies { writer.pool.method_ref(owner, before_method, &before_descriptor) } else { writer.pool.method_ref(owner, method, &descriptor) };
        code.op_u16(if on_receiver { 0xb6 } else { 0xb8 }, target); // invokevirtual, invokestatic
        if !is_void {
            code.store(value_kind, value_slot);
        }
        code.bind(try_end);
        code.goto(join);
        // Each class the harness tells apart, the checked exceptions either version declares after the listed ones
        // (VF-015), under the previous version's names for its call.
        for (i, exception) in layout.exceptions(on_copies.then_some("before")).iter().enumerate() {
            let handler = code.label();
            code.bind(handler);
            code.op(0x57); // pop the exception
            code.iconst(i as i32 + 1);
            code.store(Kind::Int, flag_slot);
            code.goto(join);
            let catch_type = writer.pool.class(exception);
            code.handler(try_start, try_end, handler, Some(catch_type));
        }
        code.bind(join);
    }

    // The assertion: ea == eb && (ea != 0 || a == b) && each array parameter is left as its copy was; with a
    // relation between the results, it takes the place of a == b, and a relation that throws (a division by zero)
    // does not hold.
    let fail = code.label();
    let ok = code.label();
    code.load(Kind::Int, ea);
    code.load(Kind::Int, eb);
    code.if_icmp(Cond::Ne, fail);
    if !is_void {
        let arrays = code.label();
        code.load(Kind::Int, ea);
        code.if_zero(Cond::Ne, arrays);
        if let Some(r) = &relation {
            // A record or object result: two null ones agree, a null beside one or a primitive does not, and
            // otherwise a record's components are read into the relation's slots.
            match (r.previous_read(), r.result_read()) {
                (true, true) => {
                    let both = code.label();
                    code.load(Kind::Ref, a);
                    code.if_nonnull(both);
                    code.load(Kind::Ref, b);
                    code.if_null(arrays);
                    code.goto(fail);
                    code.bind(both);
                    code.load(Kind::Ref, b);
                    code.if_null(fail);
                }
                (true, false) => {
                    code.load(Kind::Ref, a);
                    code.if_null(fail);
                }
                (false, true) => {
                    code.load(Kind::Ref, b);
                    code.if_null(fail);
                }
                (false, false) => {}
            }
            for (side, components) in [(0, &r.previous_components), (1, &r.result_components)] {
                let Some((record, slots)) = components else { continue };
                let owner = if side == 0 { format!("before/{}", record.class) } else { record.class.clone() };
                for ((name, t), slot) in record.components.iter().zip(slots) {
                    let field = writer.pool.field_ref(&owner, name, &t.descriptor());
                    code.load(Kind::Ref, if side == 0 { a } else { b });
                    code.op_u16(0xb4, field); // getfield
                    code.store(kind_of(t), *slot);
                }
            }
            let relate_start = code.label();
            let relate_end = code.label();
            code.bind(relate_start);
            expr::emit(&r.expr, &mut code, &mut writer.pool);
            code.bind(relate_end);
            code.if_zero(Cond::Eq, fail);
            code.goto(arrays);
            let handler = code.label();
            code.bind(handler);
            code.op(0x57); // pop the exception
            code.goto(fail);
            let throwable = writer.pool.class("java/lang/Throwable");
            code.handler(relate_start, relate_end, handler, Some(throwable));
            code.max_locals = code.max_locals.max(r.expr.slots_used()).max(r.slots_end);
        }
        match ret {
            _ if relation.is_some() => {}
            Type::Array(element) => {
                let compare = code.label();
                code.load(Kind::Ref, a);
                code.if_nonnull(compare);
                code.load(Kind::Ref, b);
                code.if_null(arrays);
                code.goto(fail);
                code.bind(compare);
                code.load(Kind::Ref, b);
                code.if_null(fail);
                code.load(Kind::Ref, a);
                code.op(0xbe); // arraylength
                code.load(Kind::Ref, b);
                code.op(0xbe); // arraylength
                code.if_icmp(Cond::Ne, fail);
                compare_arrays(&mut code, &mut writer.pool, a, b, element, None, index, fail);
            }
            Type::Object(_) if layout.result.0.is_some() && layout.result.1.is_some() => {
                // Two records agree when both are null or every component agrees, read from the fields.
                let (Some(record), Some(previous)) = (&layout.result.0, &layout.result.1) else { unreachable!("checked") };
                let compare = code.label();
                code.load(Kind::Ref, a);
                code.if_nonnull(compare);
                code.load(Kind::Ref, b);
                code.if_null(arrays);
                code.goto(fail);
                code.bind(compare);
                code.load(Kind::Ref, b);
                code.if_null(fail);
                for ((name, t), (old_name, _)) in record.components.iter().zip(&previous.components) {
                    let old_field = writer.pool.field_ref(&format!("before/{}", previous.class), old_name, &t.descriptor());
                    let new_field = writer.pool.field_ref(&record.class, name, &t.descriptor());
                    compare_values(&mut code, &mut writer.pool, t, fail, &|code, side| {
                        code.load(Kind::Ref, if side == 0 { a } else { b });
                        code.op_u16(0xb4, if side == 0 { old_field } else { new_field }); // getfield
                    });
                }
            }
            Type::Object(_) if layout.result_fields.0.is_some() && layout.result_fields.1.is_some() && layout.result_equations.is_some() => {
                // Under a correspondence (step H5), two results agree when both are null or its equations hold of
                // them, as of a parameter's objects of the same classes.
                let (Some(fields), Some(old_fields), Some(equations)) = (&layout.result_fields.0, &layout.result_fields.1, &layout.result_equations) else { unreachable!("checked") };
                let scratch = code.max_locals.max(index + 1);
                let used = compare_corresponding(&mut code, &mut writer.pool, a, b, old_fields, fields, equations, &[], params, scratch, fail);
                code.max_locals = code.max_locals.max(used);
            }
            Type::Object(_) if layout.result_fields.0.is_some() && layout.result_fields.1.is_some() => {
                // Two objects of an application class agree when both are null or their fields do, followed into
                // the objects they refer to, as an object parameter's are.
                let (Some(fields), Some(old_fields)) = (&layout.result_fields.0, &layout.result_fields.1) else { unreachable!("checked") };
                let compare = code.label();
                code.load(Kind::Ref, a);
                code.if_nonnull(compare);
                code.load(Kind::Ref, b);
                code.if_null(arrays);
                code.goto(fail);
                code.bind(compare);
                code.load(Kind::Ref, b);
                code.if_null(fail);
                let scratch = code.max_locals.max(index + 1);
                let used = compare_fields(&mut code, &mut writer.pool, a, b, old_fields, fields, scratch, index, fail);
                code.max_locals = code.max_locals.max(used);
            }
            Type::Object(_) => {
                let equals = writer.pool.method_ref("java/util/Objects", "equals", "(Ljava/lang/Object;Ljava/lang/Object;)Z");
                code.load(Kind::Ref, a);
                code.load(Kind::Ref, b);
                code.op_u16(0xb8, equals);
                code.if_zero(Cond::Eq, fail);
            }
            _ => compare_values(&mut code, &mut writer.pool, ret, fail, &|code, side| code.load(ret_kind, if side == 0 { a } else { b })),
        }
        code.bind(arrays);
    }
    for (slot, copy, element) in &copies {
        compare_arrays(&mut code, &mut writer.pool, *slot, *copy, element, Some(bound), index, fail);
    }
    // Each object made by its constructor, as both versions leave it: its fields compared, followed into the
    // objects they refer to, two locals a level for the pair being compared.
    let mut scratch = code.max_locals.max(index + 1);
    for (i, slot) in records.iter().enumerate() {
        let Slot::Record { name, record, before: Some(previous), .. } = slot else { continue };
        let (Some(fields), Some(old_fields)) = (record.observed(), previous.observed()) else { continue };
        let (new_local, old_local) = object_slots(i);
        // A parameter its choice made null is null in both versions, and has no fields to compare.
        let compared = code.label();
        if layout.choice(name).is_some_and(|c| c.null.is_some()) {
            code.load(Kind::Ref, new_local);
            code.if_null(compared);
        }
        let used = match &previous.corresponds {
            // Under output relations for its fields (H5's rest), each in place of the equations about its path.
            Some(c) => compare_corresponding(&mut code, &mut writer.pool, old_local, new_local, old_fields, fields, &c.compared_equations(), &c.relations, params, scratch, fail),
            None => compare_fields(&mut code, &mut writer.pool, old_local, new_local, old_fields, fields, scratch, index, fail),
        };
        code.bind(compared);
        scratch = scratch.max(used);
    }
    code.max_locals = code.max_locals.max(scratch);
    // The identity relations within each version, compared as "holds before iff it holds now" (step H3): each
    // version's references into locals, a field of a null reference null, then each pair compared by `if_acmp`.
    // A version that threw has a null result in both, so the relations over it agree there.
    let with_args = before.is_none_or(|b| b.arguments.is_none());
    let pairs = layout.identity_pairs(ret, before_ret, with_args);
    if !pairs.is_empty() {
        let mut base = scratch;
        let mut locals: Vec<Vec<(String, u16)>> = Vec::new();
        for (previous, version_ret) in [(true, before_ret), (false, ret)] {
            let refs = layout.references(previous, version_ret, with_args);
            let prefix = previous.then_some("before");
            let mut placed = Vec::new();
            for (k, r) in refs.iter().enumerate() {
                let local = base + k as u16;
                match r.field_in(prefix) {
                    None => {
                        let from = match r.root {
                            Root::Result => if previous { a } else { b },
                            Root::Receiver => {
                                let (new_local, old_local) = object_slots(0);
                                if previous { old_local } else { new_local }
                            }
                            Root::Arg(i) => match &layout.args[i] {
                                Slot::Plain(p) => {
                                    let p = &params[*p];
                                    match copies.iter().find(|(slot, _, _)| *slot == p.slot) {
                                        Some((_, copy, _)) if previous => *copy,
                                        _ => p.slot,
                                    }
                                }
                                slot => {
                                    let at = records.iter().position(|r| *r == slot).expect("an argument record");
                                    let (new_local, old_local) = object_slots(at);
                                    if previous { old_local } else { new_local }
                                }
                            },
                            Root::Element(i, j) => {
                                let slot = layout.element(i, j).expect("a list's object");
                                let at = records.iter().position(|r| *r == slot).expect("a list's object record");
                                let (new_local, old_local) = object_slots(at);
                                if previous { old_local } else { new_local }
                            }
                        };
                        code.load(Kind::Ref, from);
                        code.store(Kind::Ref, local);
                    }
                    Some((parent, owner, name, descriptor)) => {
                        let read = code.label();
                        let done = code.label();
                        code.load(Kind::Ref, base + parent as u16);
                        code.if_nonnull(read);
                        code.op(0x01); // aconst_null
                        code.store(Kind::Ref, local);
                        code.goto(done);
                        code.bind(read);
                        let field = writer.pool.field_ref(&owner, &name, &descriptor);
                        code.load(Kind::Ref, base + parent as u16);
                        code.op_u16(0xb4, field); // getfield
                        code.store(Kind::Ref, local);
                        code.bind(done);
                    }
                }
                placed.push((r.path.clone(), local));
            }
            base += refs.len() as u16;
            locals.push(placed);
        }
        let at = |version: usize, path: &str| locals[version].iter().find(|(p, _)| p == path).map(|(_, l)| *l).expect("a path of both versions");
        for (x, y) in &pairs {
            // Under an output relation for it (H5's rest): whether it holds in each version, a boolean each, then
            // the relation over them.
            if let Some(relation) = layout.identity_relation(x, y) {
                let slots: Vec<u16> = (0..relation.reads.len() as u16).map(|j| base + 2 * j).collect();
                let Ok(compiled) = relation.parse(&slots) else {
                    // Refused when the correspondence was read; never agree on one.
                    code.goto(fail);
                    continue;
                };
                for (previous, slot) in relation.reads.iter().zip(&slots) {
                    let version = if *previous { 0 } else { 1 };
                    let apart = code.label();
                    code.iconst(0);
                    code.store(Kind::Int, *slot);
                    code.load(Kind::Ref, at(version, x));
                    code.load(Kind::Ref, at(version, y));
                    code.if_acmpne(apart);
                    code.iconst(1);
                    code.store(Kind::Int, *slot);
                    code.bind(apart);
                }
                expr::emit(&compiled, &mut code, &mut writer.pool);
                code.if_zero(Cond::Eq, fail);
                code.max_locals = code.max_locals.max(base + 2 * relation.reads.len() as u16 + 2);
                continue;
            }
            let apart_before = code.label();
            let next = code.label();
            code.load(Kind::Ref, at(0, x));
            code.load(Kind::Ref, at(0, y));
            code.if_acmpne(apart_before);
            code.load(Kind::Ref, at(1, x));
            code.load(Kind::Ref, at(1, y));
            code.if_acmpne(fail);
            code.goto(next);
            code.bind(apart_before);
            code.load(Kind::Ref, at(1, x));
            code.load(Kind::Ref, at(1, y));
            code.if_acmpne(next);
            code.goto(fail);
            code.bind(next);
        }
        code.max_locals = code.max_locals.max(base);
    }
    code.goto(ok);
    code.bind(fail);
    emit_failure(&mut code, &mut writer.pool);
    code.bind(ok);
    code.return_(None);
    code.max_locals = code.max_locals.max(index + 1);

    writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: METHOD.into(), descriptor: check_descriptor, code: Some(code) });
    let source = source(class_internal, method, layout, ret, unchanged_unless, scope.as_ref().is_some_and(Expr::reads_objects), before);
    Ok(Harness { bytes: writer.to_bytes(), probe: Vec::new(), source, scope, params: params.to_vec(), before_args, relation })
}

/// Emits a jump to `fail` unless the objects in the locals `old` (of the previous version's class, under `before/`,
/// laid out as `old_fields`) and `new` (as `fields`) have the same fields: each primitive equal, each array null in
/// both or of the same length and elements, each object null in both or compared so in turn, through the locals from
/// `scratch` on. `index` is the loops' counter. Returns the first local it left unused.
#[allow(clippy::too_many_arguments)]
fn compare_fields(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, old: u16, new: u16, old_fields: &Fields, fields: &Fields, scratch: u16, index: u16, fail: Label) -> u16 {
    let mut used = scratch;
    for ((name, kind), (old_name, old_kind)) in fields.fields.iter().zip(&old_fields.fields) {
        let descriptor = |k: &FieldKind, prefix: &str| match k {
            FieldKind::Value(t) | FieldKind::Array(t) => t.descriptor(),
            FieldKind::String => "Ljava/lang/String;".to_string(),
            FieldKind::Reference(t) => t.descriptor(),
            FieldKind::Object(f) => format!("L{prefix}{};", f.class),
        };
        // An interface's accessor (`getKey()`, [`expr::accessor_name`]) is called where a field is read.
        let mut member = |owner: &str, name: &str, descriptor: String| match name.strip_suffix("()") {
            Some(method) => (pool.interface_method_ref(owner, method, &format!("(){descriptor}")), true),
            None => (pool.field_ref(owner, name, &descriptor), false),
        };
        let old_field = member(&format!("before/{}", old_fields.class), old_name, descriptor(old_kind, "before/"));
        let new_field = member(&fields.class, name, descriptor(kind, ""));
        let read = |code: &mut CodeBuilder, (member, called): (u16, bool)| {
            if called {
                code.op_u16(0xb9, member); // invokeinterface
                code.op_u8(1, 0); // its count, the receiver, and the zero byte
            } else {
                code.op_u16(0xb4, member); // getfield
            }
        };
        match (kind, old_kind) {
            (FieldKind::Value(t), _) => compare_values(code, pool, t, fail, &|code, side| {
                code.load(Kind::Ref, if side == 0 { old } else { new });
                read(code, if side == 0 { old_field } else { new_field });
            }),
            (FieldKind::Array(t), _) => {
                let (x, y) = (scratch, scratch + 1);
                for (local, object, field) in [(x, old, old_field), (y, new, new_field)] {
                    code.load(Kind::Ref, object);
                    read(code, field);
                    code.store(Kind::Ref, local);
                }
                let element = match t {
                    Type::Array(e) => (**e).clone(),
                    other => other.clone(),
                };
                let compare = code.label();
                let done = code.label();
                code.load(Kind::Ref, x);
                code.if_nonnull(compare);
                code.load(Kind::Ref, y);
                code.if_null(done);
                code.goto(fail);
                code.bind(compare);
                code.load(Kind::Ref, y);
                code.if_null(fail);
                code.load(Kind::Ref, x);
                code.op(0xbe); // arraylength
                code.load(Kind::Ref, y);
                code.op(0xbe); // arraylength
                code.if_icmp(Cond::Ne, fail);
                compare_arrays(code, pool, x, y, &element, None, index, fail);
                code.bind(done);
                used = used.max(scratch + 2);
            }
            (FieldKind::Object(inner), FieldKind::Object(old_inner)) => {
                let (x, y) = (scratch, scratch + 1);
                for (local, object, field) in [(x, old, old_field), (y, new, new_field)] {
                    code.load(Kind::Ref, object);
                    read(code, field);
                    code.store(Kind::Ref, local);
                }
                let compare = code.label();
                let done = code.label();
                code.load(Kind::Ref, x);
                code.if_nonnull(compare);
                code.load(Kind::Ref, y);
                code.if_null(done);
                code.goto(fail);
                code.bind(compare);
                code.load(Kind::Ref, y);
                code.if_null(fail);
                let deeper = compare_fields(code, pool, x, y, old_inner, inner, scratch + 2, index, fail);
                code.bind(done);
                used = used.max(deeper).max(scratch + 2);
            }
            // By content: null in both, or `x.equals(y)`, which the own checker models over the content it holds.
            (FieldKind::String, FieldKind::String) => {
                let (x, y) = (scratch, scratch + 1);
                for (local, object, field) in [(x, old, old_field), (y, new, new_field)] {
                    code.load(Kind::Ref, object);
                    read(code, field);
                    code.store(Kind::Ref, local);
                }
                let compare = code.label();
                let done = code.label();
                code.load(Kind::Ref, x);
                code.if_nonnull(compare);
                code.load(Kind::Ref, y);
                code.if_null(done);
                code.goto(fail);
                code.bind(compare);
                code.load(Kind::Ref, x);
                code.load(Kind::Ref, y);
                let equals = pool.method_ref("java/lang/String", "equals", "(Ljava/lang/Object;)Z");
                code.op_u16(0xb6, equals); // invokevirtual
                code.if_zero(Cond::Eq, fail);
                code.bind(done);
                used = used.max(scratch + 2);
            }
            (FieldKind::Object(_) | FieldKind::String | FieldKind::Reference(_), _) => code.goto(fail),
        }
    }
    used
}

/// Emits a jump to `fail` unless the previous version's object in the local `old` and the new version's in `new`
/// agree under `equations` (step H5): both null, or neither, and each equation's two field paths reading the same,
/// where a path through a null reads as absent and two absent agree, and each of `relations` holding of the two,
/// where a path through null makes it fail. Uses the locals from `scratch` on and returns the first it leaves free.
#[allow(clippy::too_many_arguments)]
fn compare_corresponding(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, old: u16, new: u16, old_fields: &Fields, fields: &Fields, equations: &[FieldEquation], relations: &[FieldRelation], params: &[Param], scratch: u16, fail: Label) -> u16 {
    let (link, old_value, new_value, old_present, new_present, read_present, reads) = (scratch, scratch + 1, scratch + 3, scratch + 5, scratch + 6, scratch + 7, scratch + 8);
    let mut used = scratch + 8;
    let compare = code.label();
    let done = code.label();
    code.load(Kind::Ref, old);
    code.if_nonnull(compare);
    code.load(Kind::Ref, new);
    code.if_null(done);
    code.goto(fail);
    code.bind(compare);
    code.load(Kind::Ref, new);
    code.if_null(fail);
    for equation in equations {
        let Some((old_steps, ty)) = field_steps(old_fields, &equation.old) else {
            // A path the layout doesn't have was refused when the correspondence was read; never agree on one.
            code.goto(fail);
            continue;
        };
        emit_read_path(code, pool, old, &old_steps, Some("before"), &ty, old_value, old_present, link);
        match &equation.computed {
            None => {
                let Some((new_steps, _)) = field_steps(fields, &equation.new) else {
                    code.goto(fail);
                    continue;
                };
                emit_read_path(code, pool, new, &new_steps, None, &ty, new_value, new_present, link);
            }
            // An expression over the new object's paths (H5's rest): absent where one of them is, else its value.
            Some(c) => {
                let slots: Vec<u16> = (0..c.reads.len() as u16).map(|j| reads + 2 * j).collect();
                used = used.max(reads + 2 * c.reads.len() as u16);
                // A parameter it reads is never absent: no steps, and its flat parameter's local.
                let steps = c.reads.iter().map(|r| if r.param { params.get(r.leaf).map(|_| Vec::new()) } else { field_steps(fields, &r.path).map(|(s, _)| s) }).collect::<Option<Vec<_>>>();
                let (Ok(compiled), Some(steps)) = (c.parse(&slots), steps) else {
                    code.goto(fail);
                    continue;
                };
                let absent = code.label();
                let read = code.label();
                for ((r, steps), slot) in c.reads.iter().zip(&steps).zip(&slots) {
                    if r.param {
                        code.load(kind_of(&r.ty), params[r.leaf].slot);
                        code.store(kind_of(&r.ty), *slot);
                        continue;
                    }
                    emit_read_path(code, pool, new, steps, None, &r.ty, *slot, read_present, link);
                    code.load(Kind::Int, read_present);
                    code.if_zero(Cond::Eq, absent);
                }
                expr::emit_promoted(&compiled, expr::ty_of(&ty).unwrap_or(expr::Ty::Int), code, pool);
                code.store(kind_of(&ty), new_value);
                code.iconst(1);
                code.store(Kind::Int, new_present);
                code.goto(read);
                code.bind(absent);
                zero_of(code, &ty);
                code.store(kind_of(&ty), new_value);
                code.iconst(0);
                code.store(Kind::Int, new_present);
                code.bind(read);
            }
        }
        let next = code.label();
        code.load(Kind::Int, old_present);
        code.load(Kind::Int, new_present);
        code.if_icmp(Cond::Ne, fail);
        code.load(Kind::Int, old_present);
        code.if_zero(Cond::Eq, next);
        compare_values(code, pool, &ty, fail, &|code, side| code.load(kind_of(&ty), if side == 0 { old_value } else { new_value }));
        code.bind(next);
    }
    // Each output relation for a field (H5's rest): its paths read from both objects, failing where one goes
    // through null, then the boolean.
    for relation in relations {
        let slots: Vec<u16> = (0..relation.reads.len() as u16).map(|j| reads + 2 * j).collect();
        used = used.max(reads + 2 * relation.reads.len() as u16);
        let steps = relation.reads.iter().map(|r| field_steps(if r.previous { old_fields } else { fields }, &r.path).map(|(s, _)| s)).collect::<Option<Vec<_>>>();
        let (Ok(compiled), Some(steps)) = (relation.parse(&slots), steps) else {
            // Refused when the correspondence was read; never agree on one.
            code.goto(fail);
            continue;
        };
        for ((r, steps), slot) in relation.reads.iter().zip(&steps).zip(&slots) {
            let (root, prefix) = if r.previous { (old, Some("before")) } else { (new, None) };
            emit_read_path(code, pool, root, steps, prefix, &r.ty, *slot, read_present, link);
            code.load(Kind::Int, read_present);
            code.if_zero(Cond::Eq, fail);
        }
        expr::emit(&compiled, code, pool);
        code.if_zero(Cond::Eq, fail);
    }
    code.bind(done);
    used
}

/// Pushes the zero of the primitive type `ty`.
fn zero_of(code: &mut CodeBuilder, ty: &Type) {
    match kind_of(ty) {
        Kind::Int => code.iconst(0),
        Kind::Long => code.op(0x09),
        Kind::Float => code.op(0x0b),
        Kind::Double => code.op(0x0e),
        Kind::Ref => code.op(0x01),
    }
}

/// Emits the read of the primitive field path `steps` of type `ty` from the object in the local `root` (its classes
/// under `prefix/` when given) into the local `value`, with 1 in the local `present`, or 0 there (and the type's
/// zero in `value`) where the path goes through null; `link` holds each object on the way.
#[allow(clippy::too_many_arguments)]
fn emit_read_path(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, root: u16, steps: &[(String, String, String)], prefix: Option<&str>, ty: &Type, value: u16, present: u16, link: u16) {
    let absent = code.label();
    let read = code.label();
    // A zero first, so that the value's local has its type on every path, as the JVM's verifier wants.
    zero_of(code, ty);
    code.store(kind_of(ty), value);
    code.load(Kind::Ref, root);
    for (k, (owner, name, descriptor)) in steps.iter().enumerate() {
        let (owner, descriptor) = match prefix {
            Some(p) => (format!("{p}/{owner}"), descriptor.strip_prefix('L').map(|c| format!("L{p}/{c}")).unwrap_or_else(|| descriptor.clone())),
            None => (owner.clone(), descriptor.clone()),
        };
        expr::emit_step(code, pool, &owner, name, &descriptor);
        if k + 1 < steps.len() {
            code.store(Kind::Ref, link);
            code.load(Kind::Ref, link);
            code.if_null(absent);
            code.load(Kind::Ref, link);
        }
    }
    code.store(kind_of(ty), value);
    code.iconst(1);
    code.store(Kind::Int, present);
    code.goto(read);
    code.bind(absent);
    code.iconst(0);
    code.store(Kind::Int, present);
    code.bind(read);
}

/// Emits the making of `record` (its class under `prefix/` when given, the previous version's) from its leaves, the
/// flat parameters `leaves` gives in turn, leaving the object on the stack: `new`, the arguments with each inner
/// construction made in its place, and the constructor's call.
fn emit_construct(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, record: &RecordType, prefix: Option<&str>, params: &[Param], leaves: &mut dyn Iterator<Item = Leaf>) {
    let owner = match prefix {
        Some(p) => format!("{p}/{}", record.class),
        None => record.class.clone(),
    };
    let class = pool.class(&owner);
    code.op_u16(0xbb, class); // new
    code.op(0x59); // dup
    let mut nested = record.inner.iter();
    for (i, (_, t)) in record.params.iter().enumerate() {
        if record.is_dependency(i) {
            code.op(0x01); // aconst_null: a dependency, which the target never reaches
        } else if is_leaf(t) {
            match leaves.next().expect("a leaf for each primitive argument") {
                Leaf::Flat(leaf) => code.load(kind_of(t), params[leaf].slot),
                // An expression over the new version's leaves (H5's rest), compiled over their locals; one that
                // divides by zero throws here, and the input is skipped as one a constructor rejects.
                Leaf::Computed(e, at) => {
                    let slots: Vec<u16> = at.iter().map(|i| params[*i].slot).collect();
                    let compiled = e.parse(&slots).expect("checked when the correspondence was read");
                    expr::emit_promoted(&compiled, expr::ty_of(t).unwrap_or(expr::Ty::Int), code, pool);
                }
            }
        } else if let Some(inner) = nested.next() {
            emit_construct(code, pool, inner, prefix, params, leaves);
        }
    }
    let init = pool.method_ref(&owner, "<init>", &record.constructor_in(prefix));
    code.op_u16(0xb7, init); // invokespecial
}

/// Compare observations as Float.equals and Double.equals do. Canonicalization
/// identifies NaNs but keeps the two observable signs of zero.
fn compare_values(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, ty: &Type, fail: Label, push: &dyn Fn(&mut CodeBuilder, u8)) {
    let canonical = match ty {
        Type::Float => Some(pool.method_ref("java/lang/Float", "floatToIntBits", "(F)I")),
        Type::Double => Some(pool.method_ref("java/lang/Double", "doubleToLongBits", "(D)J")),
        _ => None,
    };
    for side in [0, 1] {
        push(code, side);
        if let Some(method) = canonical {
            code.op_u16(0xb8, method); // invokestatic
        }
    }
    match kind_of(ty) {
        Kind::Int | Kind::Float => code.if_icmp(Cond::Ne, fail),
        Kind::Long | Kind::Double => {
            code.op(0x94); // lcmp
            code.if_zero(Cond::Ne, fail);
        }
        Kind::Ref => unreachable!("compared by Objects.equals"),
    }
}

/// The Java rendering of the default primitive comparison in compare_values.
fn same_value(ty: &Type, a: &str, b: &str) -> String {
    let bits = match ty {
        Type::Float => "java.lang.Float.floatToIntBits",
        Type::Double => "java.lang.Double.doubleToLongBits",
        _ => return format!("{a} == {b}"),
    };
    format!("{bits}({a}) == {bits}({b})")
}

/// Emits a loop over the arrays in `x` and `y` (of `element`s, as long as each other) that jumps to `fail` at the
/// first index where they differ: up to `bound` indices when given, else up to the length of `x`.
#[allow(clippy::too_many_arguments)]
fn compare_arrays(code: &mut CodeBuilder, pool: &mut crate::classfile::writer::PoolBuilder, x: u16, y: u16, element: &Type, bound: Option<i32>, index: u16, fail: Label) {
    let loop_ = code.label();
    let done = code.label();
    code.iconst(0);
    code.store(Kind::Int, index);
    code.bind(loop_);
    if let Some(bound) = bound {
        code.load(Kind::Int, index);
        code.iconst(bound);
        code.if_icmp(Cond::Ge, done);
    }
    code.load(Kind::Int, index);
    code.load(Kind::Ref, x);
    code.op(0xbe); // arraylength
    code.if_icmp(Cond::Ge, done);
    compare_values(code, pool, element, fail, &|code, side| {
        code.load(Kind::Ref, if side == 0 { x } else { y });
        code.load(Kind::Int, index);
        code.op(array_load(element));
    });
    code.iinc(index, 1);
    code.goto(loop_);
    code.bind(done);
}

/// The statement as Java source, for readers. A record's components are parameters named `this_component` or
/// `other_component`, and the record is built from them in both versions.
pub fn source(class_internal: &str, method: &str, layout: &Layout, ret: &Type, unchanged_unless: Option<&str>, scope_reads_objects: bool, before: Option<&BeforeMethod>) -> String {
    let class = class_internal.replace('/', ".");
    // A leaf by its path: `q.amount.cents` as `q_amount_cents`, a given implementation's `request.getMethod()` as
    // `request_getMethod`.
    let params: Vec<Param> = layout.params.iter().map(|p| Param { name: p.name.replace('.', "_").replace("()", ""), ty: p.ty.clone(), slot: p.slot }).collect();
    let params = params.as_slice();
    let param_list = params.iter().map(|p| format!("{} {}", p.ty.java_name(), p.name)).collect::<Vec<_>>().join(", ");
    let is_array = |p: &Param| matches!(p.ty, Type::Array(_));
    let argument = |s: &Slot, side: &str| match s {
        Slot::Plain(i) => {
            let p = &params[*i];
            if is_array(p) && side == "before" {
                format!("{}_before", p.name)
            } else {
                p.name.clone()
            }
        }
        Slot::Record { name, .. } | Slot::List { name, .. } => format!("{name}_{side}"),
    };
    let args = layout.args.iter().map(|s| argument(s, "after")).collect::<Vec<_>>().join(", ");
    let pass_through = layout.args.iter().map(|s| argument(s, "before")).collect::<Vec<_>>().join(", ");
    // The previous version's arguments: computed into locals named after its parameters, from the expressions
    // given, with an array parameter's copy where it is passed by name.
    let mut mapping = Vec::new();
    let records = layout.records();
    let args_before = match before.and_then(|b| b.arguments.as_deref().map(|a| (b, a))) {
        Some((b, text)) => {
            for ((name, t, record), given) in b.expected().into_iter().zip(split_arguments(text)) {
                // A record's components are named as the parameters are, `this_component` for `this.component`.
                let given = records.iter().fold(given, |e, slot| match slot {
                    Slot::Record { name, .. } => e.replace(&format!("{name}."), &format!("{name}_")),
                    Slot::Plain(_) | Slot::List { .. } => e,
                });
                let value = match params.iter().find(|p| p.name == given && is_array(p)) {
                    Some(p) => format!("{}_before", p.name),
                    None => given,
                };
                // The previous version's record is its class under before/.
                let (t, value) = match record {
                    Some(r) => (format!("before.{}", r.java_name()), value.replacen("new ", &format!("new before.{}.", r.java_name().rsplit_once('.').map(|(pkg, _)| pkg).unwrap_or_default()), 1).replace("..", ".")),
                    None => (t.java_name(), value),
                };
                mapping.push(format!("{t} {name}_ = {value};"));
            }
            b.names.iter().map(|n| format!("{n}_")).collect::<Vec<_>>().join(", ")
        }
        None => pass_through,
    };
    let (before_class, before_method) = match before {
        Some(b) => (b.owner.replace('/', "."), b.method.as_str()),
        None => (class.clone(), method),
    };
    let is_void = *ret == Type::Void;
    let type_name = |t: &Type| if t.is_primitive() || matches!(t, Type::Array(_)) { t.java_name() } else { "Object".to_string() };
    let zero = |t: &Type| match t {
        Type::Boolean => "false",
        t if t.is_primitive() => "0",
        _ => "null",
    };
    let before_ret = before.map(|b| &b.ret).unwrap_or(ret);
    let relation = before.and_then(|b| b.relation.as_deref());
    let mut s = String::new();
    s.push_str("/** Generated by jvmcontract: asserts that two versions of a method agree. The class file JBMC checks is generated directly; this is the same statement, for readers. */\n");
    s.push_str(&format!("public final class {CLASS} {{\n"));
    s.push_str(&format!("    public static void {METHOD}({param_list}) {{\n"));
    if let Some(scope) = unchanged_unless.filter(|_| !scope_reads_objects) {
        s.push_str(&format!("        if ({scope}) {{ return; }} // the inputs the developer meant to change\n"));
    }
    for p in params.iter().filter(|p| is_array(p)) {
        s.push_str(&format!("        {} {}_before = java.util.Arrays.copyOf({}, {}.length); // the version before writes into its own copy\n", p.ty.java_name(), p.name, p.name, p.name));
    }
    if !records.is_empty() {
        let admission = layout.compares_admission();
        if admission {
            s.push_str("        // The records and objects, from their components, in both versions: an input both versions' constructors reject is outside the statement, and one only one version's reject is a difference.\n");
        } else {
            s.push_str("        // The records and objects, from their components, in both versions; an input a constructor rejects is outside the statement.\n");
        }
        let (mut made_after, mut made_before) = (Vec::new(), Vec::new());
        for slot in &records {
            let Slot::Record { name, record, before: previous, first } = slot else { continue };
            let leaves = &params[*first..*first + record.components.len()];
            match previous {
                Some(previous) => {
                    let old = format!("before.{}", previous.java_name());
                    // A leaf an expression gives (H5's rest) is that expression over the parameters it reads.
                    let old_leaves: Vec<String> = previous.leaves(*first).into_iter().map(|l| match l {
                        Leaf::Flat(i) => params[i].name.clone(),
                        Leaf::Computed(e, at) => {
                            let names: Vec<(bool, String, String)> = e.reads.iter().zip(&at).map(|(r, i)| (r.param, r.path.clone(), params[*i].name.clone())).collect();
                            let named = |param: bool, p: &str| names.iter().find(|(x, q, _)| *x == param && q == p).map(|(_, _, n)| n.clone()).unwrap_or_default();
                            let text = e.text_with(&|p| named(false, p), &|p| named(true, p));
                            match e.ty { Type::Long => format!("(long) ({})", text.trim()), _ => format!("({})", text.trim()) }
                        }
                    }).collect();
                    if admission {
                        s.push_str(&format!("        {old} {name}_before = null; {} {name}_after = null;\n", record.java_name()));
                    } else {
                        s.push_str(&format!("        {old} {name}_before; {} {name}_after;\n", record.java_name()));
                    }
                    let (old_made, new_made) = (construction_source_of(previous, "before.", &mut old_leaves.into_iter()), construction_source(record, "", &mut leaves.iter()));
                    // A choice (step H2): null, or the same object as an earlier parameter that is not null.
                    let chosen = |side: &str, made: String| -> String {
                        let Some(c) = layout.choice(name) else { return made };
                        if let Some(other) = &c.always {
                            return format!("{other}_{side}");
                        }
                        let mut text = made;
                        for (other, flag) in c.same.iter().rev() {
                            text = format!("{} && {other}_{side} != null ? {other}_{side} : {text}", params[*flag].name);
                        }
                        if let Some(flag) = c.null {
                            text = format!("{} ? null : {text}", params[flag].name);
                        }
                        text
                    };
                    if admission {
                        made_after.push(format!("{name}_after = {};", chosen("after", new_made)));
                        made_before.push(format!("{name}_before = {};", chosen("before", old_made)));
                        continue;
                    }
                    s.push_str(&format!("        try {{ {name}_before = {}; {name}_after = {}; }} catch (Throwable t) {{ return; }}\n", chosen("before", old_made), chosen("after", new_made)));
                    if let Some(c) = previous.corresponds.as_ref().filter(|c| !c.same_shape) {
                        s.push_str(&format!("        if (!{}) {{ return; }} // the correspondence's input equations, of the objects as made\n", equations_source(&format!("{name}_before"), &format!("{name}_after"), &c.equations)));
                    }
                }
                None => {
                    s.push_str(&format!("        {} {name}_after; // the previous version takes the components\n", record.java_name()));
                    s.push_str(&format!("        try {{ {name}_after = {}; }} catch (Throwable t) {{ return; }}\n", construction_source(record, "", &mut leaves.iter())));
                }
            }
        }
        if admission {
            s.push_str("        boolean rejectedAfter = false, rejectedBefore = false;\n");
            s.push_str(&format!("        try {{ {} }} catch (Throwable t) {{ rejectedAfter = true; }}\n", made_after.join(" ")));
            s.push_str(&format!("        try {{ {} }} catch (Throwable t) {{ rejectedBefore = true; }}\n", made_before.join(" ")));
            s.push_str("        if (rejectedAfter && rejectedBefore) { return; } // both versions' constructors reject the input\n");
            s.push_str("        if (rejectedAfter || rejectedBefore) { throw new AssertionError(); } // one version's constructors reject what the other's accept\n");
        }
    }
    // Each list as `ListAdapter::java` writes it, over each version's objects; the class file makes it in the same
    // shape, and skips the choices its adapter doesn't admit before anything is made.
    for slot in layout.lists() {
        let (Slot::List { name, element, elements, .. }, Some(adapter)) = (slot, slot.list_adapter()) else { continue };
        s.push_str(&format!("        if (!({})) {{ return; }} // the list's choices its adapter admits, checked first\n", adapter.admitted(name)));
        for (side, class) in [("before", format!("before.{element}")), ("after", element.clone())] {
            let made: Vec<String> = elements.iter().filter_map(|e| if let Slot::Record { name: m, .. } = e { Some(format!("{m}_{side}")) } else { None }).collect();
            if let Ok(java) = adapter.java(name, &format!("{name}_{side}"), &class, &made) {
                for l in java.lines() {
                    s.push_str(&format!("        {l}\n"));
                }
            }
        }
    }
    if let Some(scope) = unchanged_unless.filter(|_| scope_reads_objects) {
        s.push_str("        // The inputs the developer meant to change, read of the new version's objects; an input on which the expression throws is not among them.\n");
        let named: Vec<String> = records.iter().filter_map(|slot| match slot {
            Slot::Record { name, record, .. } if record.given.is_some() => Some(format!("{} {name} = {name}_after;", record.declared().replace('/', "."))),
            _ => None,
        }).collect();
        s.push_str(&format!("        {{ {} try {{ if ({scope}) {{ return; }} }} catch (Throwable t) {{ }} }}\n", named.join(" ")));
    }
    if !mapping.is_empty() {
        s.push_str("        // The previous version's arguments, from the new parameters; an input for which one throws (a record its constructor rejects) is outside the relation.\n");
        s.push_str(&format!("        {}\n", mapping.join(" ")));
    }
    for (side, owner, callee, args) in [("before", format!("before.{before_class}"), before_method, &args_before), ("after", class.clone(), method, &args)] {
        let (var, t) = if side == "before" { ("a", before_ret) } else { ("b", ret) };
        let built_receiver = side == "before" && before.is_some_and(|b| b.receiver.is_some());
        let on_receiver = if side == "before" { layout.before_receiver() || built_receiver } else { layout.receiver.is_some() };
        let owner = if built_receiver { "this_".to_string() } else if on_receiver { format!("this_{side}") } else { owner };
        let type_name = |t: &Type| match (if side == "before" { &layout.result.1 } else { &layout.result.0 }, if side == "before" { &layout.result_fields.1 } else { &layout.result_fields.0 }, t) {
            (Some(record), _, Type::Object(_)) => format!("{}{}", if side == "before" { "before." } else { "" }, record.java_name()),
            (None, Some(fields), Type::Object(_)) => format!("{}{}", if side == "before" { "before." } else { "" }, fields.class.replace('/', ".")),
            _ => type_name(t),
        };
        if !is_void {
            s.push_str(&format!("        {} {var} = {};\n", type_name(t), zero(t)));
        }
        s.push_str(&format!("        int e{var} = 0;\n"));
        // The setup sequence (O3): a call that throws ends the history, its category the version's outcome.
        let mut setup_ends = String::new();
        for (k, step) in layout.setup.iter().enumerate() {
            let call_args = step.args.iter().map(|i| params[*i].name.clone()).collect::<Vec<_>>().join(", ");
            s.push_str(&format!("        {setup_ends}try {{ this_{side}.{}({call_args}); }}", step.method));
            for (i, exception) in layout.exceptions((side == "before").then_some("before")).iter().enumerate() {
                s.push_str(&format!(" catch ({} t) {{ e{var} = {}; }}", exception.replace('/', "."), setup_category(k, i)));
            }
            s.push('\n');
            setup_ends = format!("if (e{var} == 0) ");
        }
        s.push_str(&format!("        {setup_ends}try {{ {}{owner}.{callee}({args}); }}", if is_void { String::new() } else { format!("{var} = ") }));
        for (i, exception) in layout.exceptions((side == "before").then_some("before")).iter().enumerate() {
            s.push_str(&format!(" catch ({} t) {{ e{var} = {}; }}", exception.replace('/', "."), i + 1));
        }
        s.push('\n');
    }
    if let Some(r) = relation {
        // A record result's type, and its components as accessor calls, `previous.c()`.
        let typed = |t: &Type, record: &Option<RecordType>, fields: &Option<Fields>, prefix: &str| match (record, fields, t) {
            (Some(record), _, Type::Object(_)) => format!("{prefix}{}", record.java_name()),
            (None, Some(fields), Type::Object(_)) => format!("{prefix}{}", fields.class.replace('/', ".")),
            _ => type_name(t),
        };
        let r = [(PREVIOUS, &layout.result.1), (RESULT, &layout.result.0)].into_iter().fold(r.to_string(), |text, (name, record)| match record {
            Some(record) => accessor_calls(&text, name, record),
            None => text,
        });
        // The previous version's parameters it reads (H5's rest): a primitive one is the new version's in its
        // place, an object the previous version's, `q_before`.
        let r = previous_reads(&r).into_iter().fold(r.clone(), |text, (old, _)| {
            let position = before.and_then(|b| b.names.iter().position(|n| *n == old));
            let named = match position.and_then(|i| layout.args.get(i)) {
                Some(Slot::Plain(k)) => params[*k].name.clone(),
                Some(Slot::Record { name, .. } | Slot::List { name, .. }) => format!("{name}_before"),
                None => return text,
            };
            replace_word(&text, &format!("{BEFORE}{old}"), &named)
        });
        let read = |record: &Option<RecordType>, fields: &Option<Fields>| record.is_some() || fields.is_some();
        let null_note = match (read(&layout.result.1, &layout.result_fields.1), read(&layout.result.0, &layout.result_fields.0)) {
            _ if layout.result_fields.0.is_some() || layout.result_fields.1.is_some() => match (read(&layout.result.1, &layout.result_fields.1), read(&layout.result.0, &layout.result_fields.0)) {
                (true, true) => " (two null results agree, one alone does not)",
                _ => " (a null result does not)",
            },
            (true, true) => " (two null records agree, one alone does not)",
            (true, false) | (false, true) => " (a null record does not)",
            (false, false) => "",
        };
        s.push_str(&format!("        // The results agree when the stated relation holds: previous is the previous version's, result the new one's{null_note}.\n        {} previous = a; {} result = b;\n", typed(before_ret, &layout.result.1, &layout.result_fields.1, "before."), typed(ret, &layout.result.0, &layout.result_fields.0, "")));
        s.push_str(&format!("        assert ea == eb && (ea != 0 || ({r}))"));
    } else {
        s.push_str("        assert ea == eb");
        if !is_void {
            let equal = match ret {
                Type::Array(_) => "java.util.Arrays.equals(a, b)".to_string(),
                t if t.is_primitive() => same_value(t, "a", "b"),
                Type::Object(_) if layout.result.0.is_some() && layout.result.1.is_some() => {
                    let (Some(record), Some(previous)) = (&layout.result.0, &layout.result.1) else { unreachable!("checked") };
                    let components = record.components.iter().zip(&previous.components).map(|((n, t), (o, _))| same_value(t, &format!("a.{o}"), &format!("b.{n}"))).collect::<Vec<_>>().join(" && ");
                    format!("(a == null ? b == null : b != null && {components})")
                }
                Type::Object(_) if layout.result_equations.is_some() => format!("(a == null ? b == null : b != null && {})", equations_source("a", "b", layout.result_equations.as_deref().unwrap_or_default())),
                Type::Object(_) if layout.result_fields.0.is_some() && layout.result_fields.1.is_some() => {
                    let (Some(fields), Some(old_fields)) = (&layout.result_fields.0, &layout.result_fields.1) else { unreachable!("checked") };
                    format!("(a == null ? b == null : b != null && {})", fields_source("a", "b", old_fields, fields))
                }
                _ => "java.util.Objects.equals(a, b)".to_string(),
            };
            s.push_str(&format!(" && (ea != 0 || {equal})"));
        }
    }
    for p in params.iter().filter(|p| is_array(p)) {
        s.push_str(&format!(" && java.util.Arrays.equals({}, {}_before)", p.name, p.name));
    }
    // Each object made by its constructor, as both versions leave it.
    for slot in &records {
        if let Slot::Record { name, record, before: Some(previous), .. } = slot {
            let compared = match (record.observed(), previous.observed(), &previous.corresponds) {
                (Some(_), Some(_), Some(c)) => {
                    let (old, new) = (format!("{name}_before"), format!("{name}_after"));
                    let mut compared = equations_source(&old, &new, &c.compared_equations());
                    // An output relation for a field in place of the equations about it (H5's rest).
                    for r in &c.relations {
                        compared = format!("{compared} && ({})", r.text(&|previous, path| format!("{}.{path}", if previous { &old } else { &new })).trim());
                    }
                    compared
                }
                (Some(fields), Some(old_fields), None) => fields_source(&format!("{name}_before"), &format!("{name}_after"), old_fields, fields),
                _ => continue,
            };
            // A parameter its choice made null is null in both versions.
            if layout.choice(name).is_some_and(|c| c.null.is_some()) {
                s.push_str(&format!(" && ({name}_after == null || {compared})"));
            } else {
                s.push_str(&format!(" && {compared}"));
            }
        }
    }
    // The identity relations within each version, "holds before iff it holds now"; a field of null reads as null.
    let with_args = before.is_none_or(|b| b.arguments.is_none());
    let in_version = |path: &str, previous: bool| -> String {
        // A list's object (V2), by the name of the record it is made as: `lines.m0_before`.
        for slot in layout.lists() {
            let Slot::List { name, elements, .. } = slot else { continue };
            if let Some((_, Slot::Record { name: made, .. })) = elements.iter().enumerate().find(|(j, _)| element_path(name, *j) == path) {
                return format!("{made}_{}", if previous { "before" } else { "after" });
            }
        }
        let (root, rest) = path.split_once('.').map(|(r, rest)| (r, format!(".{rest}"))).unwrap_or((path, String::new()));
        let root = match (root, previous) {
            ("result", true) => "a".to_string(),
            ("result", false) => "b".to_string(),
            (name, _) => {
                let record = records.iter().any(|slot| matches!(slot, Slot::Record { name: n, .. } if n == name));
                match (record, previous) {
                    (true, true) => format!("{name}_before"),
                    (true, false) => format!("{name}_after"),
                    (false, true) => format!("{name}_before"),
                    (false, false) => name.to_string(),
                }
            }
        };
        format!("{root}{rest}")
    };
    for (x, y) in layout.identity_pairs(ret, before_ret, with_args) {
        match layout.identity_relation(&x, &y) {
            // Under an output relation for it (H5's rest), the relation over whether it holds in each version.
            Some(r) => s.push_str(&format!(" && ({})", r.text(&|previous| format!("({} == {})", in_version(&r.pair.0, previous), in_version(&r.pair.1, previous))).trim())),
            None => s.push_str(&format!(" && (({} == {}) == ({} == {}))", in_version(&x, true), in_version(&y, true), in_version(&x, false), in_version(&y, false))),
        }
    }
    s.push_str(";\n    }\n}\n");
    s
}

/// The Java for making `record` (its classes under `prefix`, `before.` for the previous version's) from the next of
/// `leaves`: `new before.shop.Quote(new before.shop.Money(q_amount_cents), q_quantity)`.
fn construction_source<'a>(record: &RecordType, prefix: &str, leaves: &mut impl Iterator<Item = &'a Param>) -> String {
    construction_source_of(record, prefix, &mut leaves.map(|p| p.name.clone()))
}

/// As [`construction_source`], with each leaf's Java given: a parameter's name, or an expression over them.
fn construction_source_of(record: &RecordType, prefix: &str, leaves: &mut dyn Iterator<Item = String>) -> String {
    let mut nested = record.inner.iter();
    let args: Vec<String> = record
        .params
        .iter()
        .enumerate()
        .map(|(i, (_, t))| match t {
            Type::Object(_) if record.is_dependency(i) => "null".to_string(),
            t if is_inner(record, i, t) => nested.next().map(|r| construction_source_of(r, prefix, leaves)).unwrap_or_default(),
            _ => leaves.next().unwrap_or_default(),
        })
        .collect();
    format!("new {prefix}{}({})", record.java_name(), args.join(", "))
}

/// The Java for two objects satisfying a correspondence's equations, as [`compare_corresponding`] compares them
/// (a path through null reading as absent is left out, for brevity): `(q_before.cents == q_after.amount.cents)`.
fn equations_source(old: &str, new: &str, equations: &[FieldEquation]) -> String {
    let parts: Vec<String> = equations.iter().map(|e| same_value(&e.ty, &format!("{old}.{}", e.old), &e.computed.as_ref().map(|_| format!("({})", e.new_side(new).trim())).unwrap_or_else(|| e.new_side(new)))).collect();
    format!("({})", if parts.is_empty() { "true".to_string() } else { parts.join(" && ") })
}

/// The Java for two objects having the same fields, as [`compare_fields`] compares them.
fn fields_source(old: &str, new: &str, old_fields: &Fields, fields: &Fields) -> String {
    let parts: Vec<String> = fields
        .fields
        .iter()
        .zip(&old_fields.fields)
        .map(|((name, kind), (old_name, old_kind))| {
            let (x, y) = (format!("{old}.{old_name}"), format!("{new}.{name}"));
            match (kind, old_kind) {
                (FieldKind::Value(ty), _) => same_value(ty, &x, &y),
                (FieldKind::Array(_), _) => format!("java.util.Arrays.equals({x}, {y})"),
                (FieldKind::Object(inner), FieldKind::Object(old_inner)) => format!("({x} == null ? {y} == null : {y} != null && {})", fields_source(&x, &y, old_inner, inner)),
                (FieldKind::String, FieldKind::String) => format!("({x} == null ? {y} == null : {x}.equals({y}))"),
                (FieldKind::Object(_) | FieldKind::String | FieldKind::Reference(_), _) => "false".to_string(),
            }
        })
        .collect();
    if parts.is_empty() {
        "true".to_string()
    } else {
        parts.join(" && ")
    }
}

/// `text` with each whole word `word` (not part of a longer name or after a `.`) replaced by `by`.
fn replace_word(text: &str, word: &str, by: &str) -> String {
    let name = |c: char| c.is_alphanumeric() || c == '_' || c == '$';
    let mut out = String::new();
    let mut rest = text;
    while let Some(i) = rest.find(word) {
        let end = i + word.len();
        let whole = !rest[..i].ends_with(|c: char| name(c) || c == '.') && !rest[end..].starts_with(name);
        out.push_str(&rest[..i]);
        out.push_str(if whole { by } else { word });
        rest = &rest[end..];
    }
    out.push_str(rest);
    out
}

/// `text` with each component of `record` read from `name` as an accessor call, `previous.tokens` as
/// `previous.tokens()`, for the statement as Java.
fn accessor_calls(text: &str, name: &str, record: &RecordType) -> String {
    let mut out = String::new();
    let mut rest = text;
    while let Some(i) = rest.find(&format!("{name}.")) {
        let after = i + name.len() + 1;
        let end = after + rest[after..].find(|c: char| !(c.is_alphanumeric() || c == '_' || c == '$')).unwrap_or(rest.len() - after);
        let preceded = rest[..i].chars().next_back().is_some_and(|c| c.is_alphanumeric() || c == '_' || c == '$' || c == '.');
        let component = &rest[after..end];
        out.push_str(&rest[..end]);
        if !preceded && record.components.iter().any(|(c, _)| c == component) && !rest[end..].starts_with('(') {
            out.push_str("()");
        }
        rest = &rest[end..];
    }
    out.push_str(rest);
    out
}

/// An exceptional behaviour clause of a property: the method throws `class` (an internal name, an instance of it
/// counts) exactly when `when`, a boolean expression over the parameters, holds; JML's `signals`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Signal {
    pub class: String,
    pub when: String,
}

impl Signal {
    /// `java.lang.ArithmeticException when divisor == 0`.
    pub fn parse(text: &str) -> Result<Signal, Error> {
        let (class, when) = text.trim().split_once(" when ").ok_or_else(|| Error::new(format!("a throws clause is `<exception class> when <condition>`, found {text:?}")))?;
        let class = class.trim();
        if class.is_empty() || when.trim().is_empty() || class.contains(char::is_whitespace) {
            return Err(Error::new(format!("a throws clause is `<exception class> when <condition>`, found {text:?}")));
        }
        Ok(Signal { class: class.replace('.', "/"), when: when.trim().to_string() })
    }

    pub fn java_name(&self) -> String {
        self.class.replace('/', ".")
    }

    /// `throws java.lang.ArithmeticException when divisor == 0`, the clause as the report prints it.
    pub fn render(&self) -> String {
        format!("throws {} when {}", self.java_name(), self.when)
    }
}

/// The generated property harness.
#[derive(Debug, Clone)]
pub struct PropertyHarness {
    /// The class file bytes of `PropertyHarness`.
    pub bytes: Vec<u8>,
    /// The same class with the call replaced by the assertion's failure: an input the assumption admits violates
    /// it, and a proof of it is a proof that the assumption admits no input in the domain (see `Harness::probe`).
    pub probe: Vec<u8>,
    /// The same statement as Java source, for readers; it is not compiled.
    pub source: String,
    pub assume: Option<Expr>,
    pub assertion: Expr,
    /// The assertion as text: as given, `result` for a boolean method with no assertion given, or `true` for a
    /// method whose property is its throws clauses alone.
    pub assertion_text: String,
    /// The throws clauses, with their conditions parsed; the first whose condition holds is the one expected.
    pub signals: Vec<(Signal, Expr)>,
    pub params: Vec<Param>,
    /// By the slot of each array parameter the assertion reads under `\old`, the slot of the copy the harness
    /// takes before the call.
    pub old: Vec<(u16, u16)>,
}

/// Generates the harness of a property of `class_internal.method(params) -> ret`: on every input where `assume`
/// holds (every input, when `None`), the method returns without throwing and `assertion` holds; where the
/// condition of one of the `signals` holds instead, it throws that clause's exception. The assertion may name the
/// parameters, `result`, and the method itself; when it is `None`, the method must return `boolean` and the
/// property is that it returns `true`, or have throws clauses, and the property is that it returns at all.
/// `max_array_length` bounds the array parameters, and sizes the copies the harness takes for `\old`.
#[allow(clippy::too_many_arguments)] // the parts of a property, as the command line takes them
pub fn generate_property(class_internal: &str, method: &str, params: &[Param], ret: &Type, assume: Option<&str>, assertion: Option<&str>, signals: &[Signal], max_array_length: u32) -> Result<PropertyHarness, Error> {
    let layout = Layout { receiver: None, args: (0..params.len()).map(Slot::Plain).collect(), params: params.to_vec(), result: (None, None), result_fields: (None, None), result_equations: None, choices: Vec::new(), identity_relations: Vec::new(), checked: Vec::new(), setup: Vec::new(), relocated: Default::default() };
    generate_property_over(class_internal, method, &layout, ret, assume, assertion, signals, max_array_length)
}

/// [`generate_property`] for a static method whose arguments are laid out as `layout` (step H2 of
/// `llm-dlc/loops/foundations-heap.md`): an object parameter made by its constructor from the harness's flat
/// parameters, its leaves, and null or the same object as an earlier one where the layout's choices say so; an
/// input a constructor rejects is outside the property, and skipped. The expressions see each argument by its name,
/// an object's fields by their paths (`l.price.cents`, `\old(l.quantity)`), and an object `result`'s, whose fields
/// are `layout.result_fields.0`; an input on which the assumption throws (a path through null) is outside it too.
#[allow(clippy::too_many_arguments)] // the parts of a property, as the command line takes them
pub fn generate_property_over(class_internal: &str, method: &str, layout: &Layout, ret: &Type, assume: Option<&str>, assertion: Option<&str>, signals: &[Signal], max_array_length: u32) -> Result<PropertyHarness, Error> {
    generate_property_framed(class_internal, method, layout, ret, assume, assertion, signals, None, max_array_length)
}

/// [`generate_property_over`] where `exit_frame`, a write set's frame ([`crate::property::Options::writes`]), holds
/// on a declared exceptional exit as well as in the assertion: where a throws clause applies, the method throws its
/// exception and leaves every field the write set does not name as it was.
#[allow(clippy::too_many_arguments)] // the parts of a property, as the command line takes them
pub fn generate_property_framed(class_internal: &str, method: &str, layout: &Layout, ret: &Type, assume: Option<&str>, assertion: Option<&str>, signals: &[Signal], exit_frame: Option<&str>, max_array_length: u32) -> Result<PropertyHarness, Error> {
    let exit_frame = exit_frame.filter(|_| !signals.is_empty());
    crate::phases::timed(crate::phases::Step::Harness, || {
        let mut harness = generate_property_in(class_internal, method, layout, ret, assume, assertion, signals, exit_frame, max_array_length, false)?;
        if assume.is_some() {
            harness.probe = generate_property_in(class_internal, method, layout, ret, assume, assertion, signals, exit_frame, max_array_length, true)?.bytes;
        }
        Ok(harness)
    })
}

#[allow(clippy::too_many_arguments)]
fn generate_property_in(class_internal: &str, method: &str, layout: &Layout, ret: &Type, assume: Option<&str>, assertion: Option<&str>, signals: &[Signal], exit_frame: Option<&str>, max_array_length: u32, probe: bool) -> Result<PropertyHarness, Error> {
    let params = &layout.params;
    let target_types = layout.target_types();
    let descriptor = format!("({}){}", target_types.iter().map(Type::descriptor).collect::<String>(), ret.descriptor());
    let check_descriptor = format!("({})V", params.iter().map(|p| p.ty.descriptor()).collect::<String>());
    let arg_slots: u16 = params.iter().map(|p| p.ty.slots()).sum();
    let is_void = *ret == Type::Void;
    // An instance method (O1 of `llm-dlc/loops/application-core-objects.md`) is called on its receiver, which an
    // expression can't call it without: the callee is a static method's only.
    let callee = if layout.receiver.is_some() { None } else { Callee::of(class_internal, method, &descriptor, &target_types, ret) };
    // Each object argument, made from its leaves before anything else, in a local of its own after the flat
    // parameters (step H2); the receiver's first, when the method has one.
    let records = layout.records();
    let object_slot = |i: usize| arg_slots + i as u16;
    let base = arg_slots + records.len() as u16;

    // The names the expressions see: the receiver as `this`, the arguments (an object by its local), then the
    // result.
    let mut arg_names: Vec<Param> = Vec::new();
    let mut objects: Vec<(String, Fields)> = Vec::new();
    let receiver = match &layout.receiver {
        Some(Slot::Record { name, record, .. }) => {
            if let Some(fields) = &record.fields {
                objects.push((name.clone(), fields.clone()));
            }
            Some(Param { name: name.clone(), ty: Type::Object(record.class.clone()), slot: object_slot(0) })
        }
        _ => None,
    };
    for slot in &layout.args {
        match slot {
            Slot::Plain(i) => arg_names.push(params[*i].clone()),
            Slot::Record { name, record, .. } => {
                let at = records.iter().position(|r| *r == slot).expect("a record");
                arg_names.push(Param { name: name.clone(), ty: Type::Object(record.class.clone()), slot: object_slot(at) });
                if let Some(fields) = &record.fields {
                    objects.push((name.clone(), fields.clone()));
                }
            }
            Slot::List { name, .. } => return Err(Error::new(format!("{name} is a list, which a property's harness doesn't make"))),
        }
    }
    // What the assumption and the throws clauses read: the receiver, then the arguments.
    let visible: Vec<Param> = receiver.iter().cloned().chain(arg_names.iter().cloned()).collect();
    let mut names = visible.clone();
    if !is_void {
        names.push(Param { name: RESULT.into(), ty: ret.clone(), slot: base });
        if let Some(fields) = &layout.result_fields.0 {
            objects.push((RESULT.into(), fields.clone()));
        }
    }
    let assertion_text = match assertion {
        Some(a) => a.to_string(),
        None if *ret == Type::Boolean => RESULT.to_string(),
        None if !signals.is_empty() => "true".to_string(),
        None => return Err(Error::new(format!("the method returns {}, so the property needs an assertion (--assert) over the parameters and `result`", ret.java_name()))),
    };
    // Locals after the parameters (and the objects): result, e, expected, a copy of each array parameter for \old
    // (taken only when the assertion reads it); quantifiers, and the fields read under \old, take theirs after those.
    let ret_kind = kind_of(ret);
    let result = base;
    let e = result + if is_void { 0 } else { ret.slots() };
    let expected = e + 1;
    let copies: Vec<(u16, u16)> = arg_names.iter().filter(|p| matches!(p.ty, Type::Array(_))).enumerate().map(|(i, p)| (p.slot, expected + 1 + i as u16)).collect();
    let first_free = expected + 1 + copies.len() as u16;
    let assume_expr = match assume {
        Some(src) => Some(expr::parse_over_objects(src, &visible, callee.as_ref(), first_free, None, &objects).and_then(|e| if e.ty() == expr::Ty::Boolean { Ok(e) } else { Err(Error::new("the expression must be boolean")) }).map_err(|e| Error::new(format!("in the assumption: {e}")))?),
        None => None,
    };
    let (assertion_expr, after_assertion) = expr::parse_over_objects_from(&assertion_text, &names, callee.as_ref(), first_free, Some(&copies), &objects).map_err(|e| Error::new(format!("in the assertion: {e}")))?;
    if assertion_expr.ty() != expr::Ty::Boolean {
        return Err(Error::new("in the assertion: the expression must be boolean"));
    }
    // The frame on a declared exceptional exit: its own locals for what it reads under \old, after the assertion's.
    let exit_frame_expr = match exit_frame {
        Some(f) => Some(expr::parse_over_objects(f, &visible, callee.as_ref(), after_assertion, Some(&copies), &objects).and_then(|e| if e.ty() == expr::Ty::Boolean { Ok(e) } else { Err(Error::new("the expression must be boolean")) }).map_err(|e| Error::new(format!("in the frame: {e}")))?),
        None => None,
    };
    let old: Vec<(u16, u16)> = copies.iter().copied().filter(|(_, copy)| assertion_expr.mentions(*copy)).collect();
    let mut signal_exprs = Vec::new();
    for signal in signals {
        if signal.class.is_empty() || signal.class.contains(|c: char| c.is_whitespace() || c == ';' || c == '[') {
            return Err(Error::new(format!("in the throws clause: {:?} is not a class name", signal.java_name())));
        }
        let when = expr::parse_over_objects(&signal.when, &visible, callee.as_ref(), first_free, None, &objects).and_then(|e| if e.ty() == expr::Ty::Boolean { Ok(e) } else { Err(Error::new("the expression must be boolean")) }).map_err(|e| Error::new(format!("in the throws clause `{}`: {e}", signal.render())))?;
        signal_exprs.push((signal.clone(), when));
    }

    let mut writer = ClassWriter::new(PROPERTY_CLASS);
    writer.source_file = Some(format!("{PROPERTY_CLASS}.java"));
    writer.default_constructor();
    let mut code = CodeBuilder::new();
    code.max_locals = arg_slots;
    code.max_stack = 16 + 4 * arg_slots;

    // The objects (step H2), from their leaves: null, or the same object as an earlier one that is not null, where
    // a choice says so, and otherwise each its own; an input a constructor rejects is outside the property.
    if !records.is_empty() {
        let (build_start, build_end, built) = (code.label(), code.label(), code.label());
        code.bind(build_start);
        for (i, slot) in records.iter().enumerate() {
            let Slot::Record { name, record, first, .. } = slot else { unreachable!("records() returns records") };
            let local = object_slot(i);
            let done = code.label();
            // A plan's node at two roots (O2): the same object as the earlier one, always, and no other choice.
            let always = layout.choice(name).and_then(|c| c.always.as_ref());
            if let Some(other) = always {
                let at = records.iter().position(|s| matches!(s, Slot::Record { name: n, .. } if n == other)).expect("an earlier object parameter");
                code.load(Kind::Ref, object_slot(at));
                code.store(Kind::Ref, local);
            }
            if let Some(c) = layout.choice(name) {
                if let Some(flag) = c.null {
                    let own = code.label();
                    code.load(Kind::Int, params[flag].slot);
                    code.if_zero(Cond::Eq, own);
                    code.op(0x01); // aconst_null
                    code.store(Kind::Ref, local);
                    code.goto(done);
                    code.bind(own);
                }
                for (other, flag) in &c.same {
                    let next = code.label();
                    let at = records.iter().position(|s| matches!(s, Slot::Record { name: n, .. } if n == other)).expect("a parameter of the group");
                    code.load(Kind::Int, params[*flag].slot);
                    code.if_zero(Cond::Eq, next);
                    code.load(Kind::Ref, object_slot(at));
                    code.if_null(next);
                    code.load(Kind::Ref, object_slot(at));
                    code.store(Kind::Ref, local);
                    code.goto(done);
                    code.bind(next);
                }
            }
            if always.is_none() {
                emit_construct(&mut code, &mut writer.pool, record, None, params, &mut record.leaves(*first).into_iter());
                code.store(Kind::Ref, local);
            }
            code.bind(done);
        }
        // The setup sequence (O3), on the receiver as made: a history whose call throws reaches no state, and is
        // outside the property, as an input a constructor rejects is.
        if !layout.setup.is_empty() {
            let receiver = layout.receiver.as_ref().ok_or_else(|| Error::new("a setup sequence is called on a receiver, and the target is static"))?;
            let at = records.iter().position(|r| *r == receiver).expect("the receiver is a record");
            for step in &layout.setup {
                code.load(Kind::Ref, object_slot(at));
                for i in &step.args {
                    code.load(kind_of(&params[*i].ty), params[*i].slot);
                }
                let setup = writer.pool.method_ref(class_internal, &step.method, &step.descriptor);
                code.op_u16(0xb6, setup); // invokevirtual
            }
        }
        code.bind(build_end);
        code.goto(built);
        let handler = code.label();
        code.bind(handler);
        code.op(0x57); // pop the exception
        code.return_(None);
        for exception in EXCEPTIONS.iter().chain(["java/lang/Throwable"].iter()) {
            let catch_type = writer.pool.class(exception);
            code.handler(build_start, build_end, handler, Some(catch_type));
        }
        code.bind(built);
    }

    // The assumption: return on the inputs the property is not about. Over objects, an input on which it throws
    // (a field path through null) is not among them either.
    if let Some(assume) = &assume_expr {
        let proceed = code.label();
        let (start, end) = (code.label(), code.label());
        code.bind(start);
        expr::emit(assume, &mut code, &mut writer.pool);
        code.bind(end);
        code.if_zero(Cond::Ne, proceed);
        let skip = code.label();
        code.bind(skip);
        if !records.is_empty() {
            // The handler's stack holds the exception; the normal way out has nothing on it.
            let threw = code.label();
            code.return_(None);
            code.bind(threw);
            code.op(0x57); // pop the exception
            for exception in EXCEPTIONS {
                let catch_type = writer.pool.class(exception);
                code.handler(start, end, threw, Some(catch_type));
            }
        }
        code.return_(None);
        code.bind(proceed);
    }

    if !is_void {
        match ret_kind {
            Kind::Int => code.iconst(0),
            Kind::Long => code.op(0x09),
            Kind::Float => code.op(0x0b),
            Kind::Double => code.op(0x0e),
            Kind::Ref => code.op(0x01),
        }
        code.store(ret_kind, result);
    }
    code.iconst(0);
    code.store(Kind::Int, e);
    // Which throws clause applies: the first whose condition holds, numbered from 1; 0 for none.
    code.iconst(0);
    code.store(Kind::Int, expected);
    if !signal_exprs.is_empty() {
        let decided = code.label();
        for (i, (_, when)) in signal_exprs.iter().enumerate() {
            let next = code.label();
            expr::emit(when, &mut code, &mut writer.pool);
            code.if_zero(Cond::Eq, next);
            code.iconst(i as i32 + 1);
            code.store(Kind::Int, expected);
            code.goto(decided);
            code.bind(next);
        }
        code.bind(decided);
    }
    // The copies for \old: as long as the bound on the arrays (a copy of the array's own, symbolic, length costs
    // the solver far more), copied element by element in a loop of that many iterations; exactly as long as the
    // array only when the assertion passes the copy to a call, which would see the padding. The index is the
    // first quantifier slot, which is free until the assertion.
    for (slot, copy) in &old {
        let element = match &params.iter().find(|p| p.slot == *slot).expect("an array parameter").ty {
            Type::Array(element) => (**element).clone(),
            _ => unreachable!(),
        };
        let index = first_free;
        let loop_ = code.label();
        let skip = code.label();
        let done = code.label();
        let bound = i32::try_from(max_array_length).unwrap_or(i32::MAX);
        // A null array has no copy: the copy is null too, where a domain lets the array be null.
        code.op(0x01); // aconst_null
        code.store(Kind::Ref, *copy);
        code.load(Kind::Ref, *slot);
        code.if_null(done);
        if assertion_expr.passes(*copy) {
            code.load(Kind::Ref, *slot);
            code.op(0xbe); // arraylength
        } else {
            code.iconst(bound);
        }
        code.op_u8(0xbc, newarray_code(&element)); // newarray
        code.store(Kind::Ref, *copy);
        code.iconst(0);
        code.store(Kind::Int, index);
        code.bind(loop_);
        code.load(Kind::Int, index);
        code.iconst(bound);
        code.if_icmp(Cond::Ge, done);
        code.load(Kind::Int, index);
        code.load(Kind::Ref, *slot);
        code.op(0xbe); // arraylength
        code.if_icmp(Cond::Ge, skip);
        code.load(Kind::Ref, *copy);
        code.load(Kind::Int, index);
        code.load(Kind::Ref, *slot);
        code.load(Kind::Int, index);
        code.op(array_load(&element));
        code.op(array_store(&element));
        code.bind(skip);
        code.iinc(index, 1);
        code.goto(loop_);
        code.bind(done);
    }
    // The field paths the assertion reads under \old (step H2), each read before the call into its local, with
    // whether it could be: a path through null leaves 0 there, and reading it in the assertion throws.
    for (path, value) in assertion_expr.old_fields().into_iter().chain(exit_frame_expr.iter().flat_map(Expr::old_fields)) {
        // A path that ends at a reference is kept for a comparison by identity (`this.name == \old(this.name)`).
        let kind = match path.ty {
            Type::Long => Kind::Long,
            Type::Object(_) | Type::Array(_) => Kind::Ref,
            _ => Kind::Int,
        };
        match kind {
            Kind::Long => code.op(0x09), // lconst_0
            Kind::Ref => code.op(0x01),  // aconst_null
            _ => code.iconst(0),
        }
        code.store(kind, value);
        code.iconst(0);
        code.store(Kind::Int, value + 2);
        let (start, end, read, threw) = (code.label(), code.label(), code.label(), code.label());
        code.bind(start);
        path.emit(&mut code, &mut writer.pool);
        code.bind(end);
        code.store(kind, value);
        code.iconst(1);
        code.store(Kind::Int, value + 2);
        code.goto(read);
        code.bind(threw);
        code.op(0x57); // pop the exception
        let npe = writer.pool.class("java/lang/NullPointerException");
        code.handler(start, end, threw, Some(npe));
        code.bind(read);
    }
    let try_start = code.label();
    let try_end = code.label();
    let join = code.label();
    // The probe: every input the assumption admits fails it, and the call below is never reached.
    if probe {
        emit_failure(&mut code, &mut writer.pool);
    }
    code.bind(try_start);
    if let Some(this) = &receiver {
        code.load(Kind::Ref, this.slot);
    }
    for p in &arg_names {
        code.load(kind_of(&p.ty), p.slot);
    }
    let target = writer.pool.method_ref(class_internal, method, &descriptor);
    code.op_u16(if receiver.is_some() { 0xb6 } else { 0xb8 }, target); // invokevirtual, invokestatic
    if !is_void {
        code.store(ret_kind, result);
    }
    code.bind(try_end);
    code.goto(join);
    // The declared exceptions are caught first, each as -(its number), so that a declared supertype of a listed
    // exception takes its subclasses.
    for (i, (signal, _)) in signal_exprs.iter().enumerate() {
        let handler = code.label();
        code.bind(handler);
        code.op(0x57); // pop the exception
        code.iconst(-(i as i32 + 1));
        code.store(Kind::Int, e);
        code.goto(join);
        let catch_type = writer.pool.class(&signal.class);
        code.handler(try_start, try_end, handler, Some(catch_type));
    }
    let exceptions = layout.exceptions(None);
    for (i, exception) in exceptions.iter().enumerate() {
        let handler = code.label();
        code.bind(handler);
        code.op(0x57); // pop the exception
        code.iconst(i as i32 + 1);
        code.store(Kind::Int, e);
        code.goto(join);
        let catch_type = writer.pool.class(exception);
        code.handler(try_start, try_end, handler, Some(catch_type));
    }
    code.bind(join);

    // The assertion: e == 0 && (assertion), or e == -expected when a throws clause applies. An exception while
    // evaluating the assertion (an index out of bounds, say) fails it.
    let fail = code.label();
    let ok = code.label();
    if !signal_exprs.is_empty() {
        let normal = code.label();
        code.load(Kind::Int, expected);
        code.if_zero(Cond::Eq, normal);
        code.load(Kind::Int, e);
        code.load(Kind::Int, expected);
        code.op(0x60); // iadd
        match &exit_frame_expr {
            None => code.if_zero(Cond::Eq, ok),
            // The declared exception, and the frame after it: an exception while reading it fails it.
            Some(frame) => {
                code.if_zero(Cond::Ne, fail);
                let (start, end, threw) = (code.label(), code.label(), code.label());
                code.bind(start);
                expr::emit(frame, &mut code, &mut writer.pool);
                code.bind(end);
                code.if_zero(Cond::Ne, ok);
                code.goto(fail);
                code.bind(threw);
                code.op(0x57); // pop the exception
                for exception in EXCEPTIONS {
                    let catch_type = writer.pool.class(exception);
                    code.handler(start, end, threw, Some(catch_type));
                }
            }
        }
        code.goto(fail);
        code.bind(normal);
    }
    code.load(Kind::Int, e);
    code.if_zero(Cond::Ne, fail);
    let assertion_start = code.label();
    let assertion_end = code.label();
    code.bind(assertion_start);
    expr::emit(&assertion_expr, &mut code, &mut writer.pool);
    code.bind(assertion_end);
    code.if_zero(Cond::Ne, ok);
    code.goto(fail);
    let assertion_threw = code.label();
    code.bind(assertion_threw);
    code.op(0x57); // pop the exception
    for exception in EXCEPTIONS {
        let catch_type = writer.pool.class(exception);
        code.handler(assertion_start, assertion_end, assertion_threw, Some(catch_type));
    }
    code.bind(fail);
    let assertion_error = writer.pool.class("java/lang/AssertionError");
    let init = writer.pool.method_ref("java/lang/AssertionError", "<init>", "()V");
    code.op_u16(0xbb, assertion_error); // new
    code.op(0x59); // dup
    code.op_u16(0xb7, init); // invokespecial
    code.op(0xbf); // athrow
    code.bind(ok);
    code.return_(None);
    code.max_locals = code.max_locals.max(first_free + 1);

    writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: METHOD.into(), descriptor: check_descriptor, code: Some(code) });
    let mut source = if records.is_empty() { property_source(class_internal, method, params, ret, assume, &assertion_text, signals, &exceptions) } else { property_source_over(class_internal, method, layout, ret, assume, &assertion_text, signals) };
    if let Some(frame) = exit_frame {
        source = source.replacen("? e == -expected :", &format!("? e == -expected && ({frame}) :"), 1).replacen("the declared exception where its condition holds;", "the declared exception where its condition holds, and the write set's frame after it;", 1);
    }
    Ok(PropertyHarness { bytes: writer.to_bytes(), probe: Vec::new(), source, assume: assume_expr, assertion: assertion_expr, assertion_text, signals: signal_exprs, params: arg_names, old })
}

/// `(Ljava/lang/Object;…)Ljava/util/List;` of `n` elements: `List.of`'s, erased.
fn list_of_descriptor(n: usize) -> String {
    format!("({})L{LIST};", "Ljava/lang/Object;".repeat(n))
}

/// The class [`LISTS_CLASS`]: for each `n` up to `max_length`, `static List of(Object…)` of `n` arguments, which
/// calls `java.util.List.of` on them and returns its list. Written beside a harness that takes a list parameter.
pub fn list_helper(max_length: u32) -> Vec<u8> {
    let mut writer = ClassWriter::new(LISTS_CLASS);
    writer.major = 52;
    writer.source_file = Some(format!("{LISTS_CLASS}.java"));
    writer.default_constructor();
    for n in 0..=max_length as usize {
        let descriptor = list_of_descriptor(n);
        let of = writer.pool.interface_method_ref(LIST, "of", &descriptor);
        let mut code = CodeBuilder::new();
        for i in 0..n {
            code.load(Kind::Ref, i as u16);
        }
        code.op_u16(0xb8, of); // invokestatic, of an interface's method
        code.return_(Some(Kind::Ref));
        code.max_stack = n.max(1) as u16;
        code.max_locals = n as u16;
        writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: "of".into(), descriptor, code: Some(code) });
    }
    writer.to_bytes()
}

/// The `newarray` type code of a primitive element type.
fn newarray_code(element: &Type) -> u8 {
    match element {
        Type::Boolean => 4,
        Type::Char => 5,
        Type::Float => 6,
        Type::Double => 7,
        Type::Byte => 8,
        Type::Short => 9,
        Type::Long => 11,
        _ => 10, // int
    }
}

fn array_load(element: &Type) -> u8 {
    match element {
        Type::Long => 0x2f,                 // laload
        Type::Float => 0x30,                // faload
        Type::Double => 0x31,               // daload
        Type::Byte | Type::Boolean => 0x33, // baload
        Type::Char => 0x34,                 // caload
        Type::Short => 0x35,                // saload
        _ => 0x2e,                          // iaload
    }
}

fn array_store(element: &Type) -> u8 {
    match element {
        Type::Long => 0x50,                 // lastore
        Type::Float => 0x51,                // fastore
        Type::Double => 0x52,               // dastore
        Type::Byte | Type::Boolean => 0x54, // bastore
        Type::Char => 0x55,                 // castore
        Type::Short => 0x56,                // sastore
        _ => 0x4f,                          // iastore
    }
}

/// The property as Java source, for readers.
#[allow(clippy::too_many_arguments)] // the parts of a property, and what its harness catches
pub fn property_source(class_internal: &str, method: &str, params: &[Param], ret: &Type, assume: Option<&str>, assertion: &str, signals: &[Signal], exceptions: &[String]) -> String {
    let class = class_internal.replace('/', ".");
    let param_list = params.iter().map(|p| format!("{} {}", p.ty.java_name(), p.name)).collect::<Vec<_>>().join(", ");
    let args = params.iter().map(|p| p.name.clone()).collect::<Vec<_>>().join(", ");
    let is_void = *ret == Type::Void;
    let type_name = if ret.is_primitive() { ret.java_name() } else { "Object".to_string() };
    let zero = match ret {
        Type::Boolean => "false",
        t if t.is_primitive() => "0",
        _ => "null",
    };
    let qualify = |text: &str| qualify_calls(text, method, &class);
    let mut s = String::new();
    s.push_str("/** Generated by jvmcontract: asserts a property of a method on every input. The class file JBMC checks is generated directly; this is the same statement, for readers. */\n");
    if assertion.contains('\\') || assume.is_some_and(|a| a.contains('\\')) || signals.iter().any(|s| s.when.contains('\\')) {
        s.push_str("/* \\forall, \\exists, \\sum, \\num_of, \\max and \\min are JML's quantifiers; the class file evaluates each as a loop over its range. */\n");
    }
    if assertion.contains("\\old") {
        s.push_str("/* \\old(a) is the array a as it was before the call: the class file copies it first. */\n");
    }
    s.push_str(&format!("public final class {PROPERTY_CLASS} {{\n"));
    s.push_str(&format!("    public static void {METHOD}({param_list}) {{\n"));
    if let Some(assume) = assume {
        s.push_str(&format!("        if (!({})) {{ return; }} // the inputs the property is about\n", qualify(assume)));
    }
    if !is_void {
        s.push_str(&format!("        {type_name} {RESULT} = {zero};\n"));
    }
    s.push_str("        int e = 0;\n");
    if !signals.is_empty() {
        s.push_str("        int expected = 0; // the throws clause that applies: the first whose condition holds\n");
        for (i, signal) in signals.iter().enumerate() {
            s.push_str(&format!("        {}if ({}) {{ expected = {}; }} // {}\n", if i == 0 { "" } else { "else " }, qualify(&signal.when), i + 1, signal.java_name()));
        }
    }
    s.push_str(&format!("        try {{ {}{class}.{method}({args}); }}", if is_void { String::new() } else { format!("{RESULT} = ") }));
    for (i, signal) in signals.iter().enumerate() {
        s.push_str(&format!(" catch ({} t) {{ e = -{}; }}", signal.java_name(), i + 1));
    }
    for (i, exception) in exceptions.iter().enumerate() {
        s.push_str(&format!(" catch ({} t) {{ e = {}; }}", exception.replace('/', "."), i + 1));
    }
    s.push('\n');
    if signals.is_empty() {
        s.push_str(&format!("        assert e == 0 && ({}); // no exception, and the property\n", qualify(assertion)));
    } else {
        s.push_str(&format!("        assert expected != 0 ? e == -expected : e == 0 && ({}); // the declared exception where its condition holds; elsewhere no exception, and the property\n", qualify(assertion)));
    }
    s.push_str("    }\n}\n");
    s
}

/// [`property_source`] for a method whose arguments are laid out as `layout` (step H2): the harness's parameters are
/// the leaves of each object's construction and the choices' flags (`l_price_cents`, `l_null`), and each object is
/// made from them before the property is checked.
pub fn property_source_over(class_internal: &str, method: &str, layout: &Layout, ret: &Type, assume: Option<&str>, assertion: &str, signals: &[Signal]) -> String {
    let flat: Vec<Param> = layout.params.iter().map(|p| Param { name: p.name.replace('.', "_"), ty: p.ty.clone(), slot: p.slot }).collect();
    let param_list = flat.iter().map(|p| format!("{} {}", p.ty.java_name(), p.name)).collect::<Vec<_>>().join(", ");
    let args: Vec<String> = layout
        .args
        .iter()
        .map(|s| match s {
            Slot::Plain(i) => flat[*i].name.clone(),
            Slot::Record { name, .. } | Slot::List { name, .. } => name.clone(),
        })
        .collect();
    let plain: Vec<Param> = args.iter().map(|a| Param { name: a.clone(), ty: Type::Int, slot: 0 }).collect();
    // An instance method's receiver (O1) is the local `self`, a static method's harness having no `this`.
    let on_receiver = layout.receiver.is_some();
    let own = |text: &str| if on_receiver { replace_word(text, "this", "self") } else { text.to_string() };
    let (assume_shown, assertion_shown) = (assume.map(own), own(assertion));
    let signals_shown: Vec<Signal> = signals.iter().map(|g| Signal { when: own(&g.when), ..g.clone() }).collect();
    let mut s = property_source(class_internal, method, &plain, ret, assume_shown.as_deref(), &assertion_shown, &signals_shown, &layout.exceptions(None));
    if on_receiver {
        let class = class_internal.replace('/', ".");
        s = s.replacen(&format!("{class}.{method}("), &format!("self.{method}("), 1);
    }
    let mut objects = String::from("        // The objects, from their leaves; an input a constructor rejects is outside the property.\n");
    for slot in layout.records() {
        let Slot::Record { name, record, first, .. } = slot else { continue };
        let name = &if name == "this" { "self".to_string() } else { name.clone() };
        let mut made = construction_source(record, "", &mut record.leaf_indices(*first).into_iter().map(|i| &flat[i]));
        if let Some(c) = layout.choice(name) {
            if let Some(other) = &c.always {
                made = if other == "this" { "self".to_string() } else { other.clone() };
            }
            for (other, flag) in c.same.iter().rev() {
                made = format!("{} && {other} != null ? {other} : {made}", flat[*flag].name);
            }
            if let Some(flag) = c.null {
                made = format!("{} ? null : {made}", flat[flag].name);
            }
        }
        objects.push_str(&format!("        {} {name};\n        try {{ {name} = {made}; }} catch (Throwable t) {{ return; }}\n", record.java_name()));
    }
    // The setup sequence (O3): a history whose call throws is outside the property.
    for step in &layout.setup {
        let args = step.args.iter().map(|i| flat[*i].name.clone()).collect::<Vec<_>>().join(", ");
        objects.push_str(&format!("        try {{ self.{}({args}); }} catch (Throwable t) {{ return; }} // the setup sequence\n", step.method));
    }
    // The plain rendering's parameter list gives way to the leaves', and the objects are made first.
    let header = format!("    public static void {METHOD}({}) {{\n", plain.iter().map(|p| format!("int {}", p.name)).collect::<Vec<_>>().join(", "));
    s = s.replacen(&header, &format!("    public static void {METHOD}({param_list}) {{\n{objects}"), 1);
    if assume.is_some() {
        s = s.replacen("{ return; } // the inputs the property is about", "{ return; } // the inputs the property is about (one on which it throws is not among them)", 1);
    }
    s.replacen("/* \\old(a) is the array a as it was before the call: the class file copies it first. */", "/* \\old(a) is the array a, and \\old(l.f) the field l.f, as it was before the call: the class file copies it first. */", 1)
}

/// `merge(a, b)` becomes `net.example.Clock.merge(a, b)` in the Java rendering.
fn qualify_calls(text: &str, method: &str, class: &str) -> String {
    let bytes = text.as_bytes();
    let mut out = String::new();
    let mut i = 0;
    while i < text.len() {
        let rest = &text[i..];
        let starts_identifier = i == 0 || !(bytes[i - 1].is_ascii_alphanumeric() || bytes[i - 1] == b'_' || bytes[i - 1] == b'$' || bytes[i - 1] == b'.');
        if starts_identifier && rest.starts_with(method) && rest[method.len()..].trim_start().starts_with('(') {
            out.push_str(class);
            out.push('.');
            out.push_str(method);
            i += method.len();
            continue;
        }
        let c = rest.chars().next().expect("in range");
        out.push(c);
        i += c.len_utf8();
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::classfile::ClassFile;

    /// The usual layout: the parameters as they are.
    fn flat(params: &[Param]) -> Layout {
        Layout { receiver: None, args: (0..params.len()).map(Slot::Plain).collect(), params: params.to_vec(), result: (None, None), result_fields: (None, None), result_equations: None, choices: Vec::new(), identity_relations: Vec::new(), checked: Vec::new(), setup: Vec::new(), relocated: Default::default() }
    }

    /// A plan's node at two roots (O2): the later root is the earlier one's object, with no flag, in both versions and
    /// both harnesses; a parameter with a choice, of another class, or not an object is refused.
    #[test]
    fn a_shared_object_is_the_earlier_roots_object_with_no_flag() {
        let money = RecordType::made("m/Money", vec![("cents".into(), Type::Long)], Vec::new(), Fields { class: "m/Money".into(), fields: vec![("cents".into(), FieldKind::Value(Type::Long))] });
        let fee = RecordType::made("m/Fee", vec![("cents".into(), Type::Long)], Vec::new(), Fields { class: "m/Fee".into(), fields: vec![("cents".into(), FieldKind::Value(Type::Long))] });
        let names = ["a".to_string(), "b".to_string(), "n".to_string(), "f".to_string()];
        let types = [Type::Object("m/Money".into()), Type::Object("m/Money".into()), Type::Int, Type::Object("m/Fee".into())];
        let both = |r: &RecordType| Some((r.clone(), Some(r.clone())));
        let layout_of = || Layout::new(None, &names, &types, &[both(&money), both(&money), None, both(&fee)], (None, None));
        let mut layout = layout_of();
        layout.choose(&[], &[]).unwrap();
        layout.share("a", "b").unwrap();
        assert_eq!(layout.choice("b").and_then(|c| c.always.clone()), Some("a".into()), "the later in slot order is the earlier's");
        assert!(layout.flags().is_empty(), "no flag");
        assert_eq!(layout.made(&|_| false).into_iter().map(|(_, m)| m).collect::<Vec<_>>(), vec![Made::Own, Made::Same("a".into()), Made::Own]);
        assert!(layout.domain(8).contains("× b: the same object as a × n: int"), "{}", layout.domain(8));
        let harness = generate("m/Kernel", "f", &layout, &Type::Void, None, 8, None).unwrap();
        assert!(harness.source.contains("b_after = a_after;") && harness.source.contains("b_before = a_before;"), "{}", harness.source);
        assert!(harness.source.contains("if (rejectedAfter || rejectedBefore) { throw new AssertionError(); }"), "the admission compared: {}", harness.source);
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let code = class.method(METHOD, "(JJIJ)V").expect("check method, no flag").code.as_ref().unwrap();
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        assert!(insns.iter().all(|(_, i)| i.targets().iter().all(|t| pcs.contains(t))), "every target an instruction");
        let property = generate_property_over("m/Kernel", "f", &layout, &Type::Void, None, Some("true"), &[], 8).unwrap();
        assert!(property.source.contains("try { b = a; }"), "{}", property.source);
        assert!(layout_of().share("a", "f").unwrap_err().contains("never one object"));
        assert!(layout_of().share("a", "n").unwrap_err().contains("n is no object parameter"));
        let mut chosen = layout_of();
        chosen.choose(&["a".into()], &[]).unwrap();
        assert!(chosen.share("b", "a").unwrap_err().contains("has a choice of null or of another object as well"));
    }

    /// O2's claim roots: each version's constructors, an inner object's included, then the setup calls on its own
    /// receiver's class, each once, so that the cache's key can cover every method that makes the inputs.
    #[test]
    fn the_construction_roots_are_every_constructor_and_setup_call_of_each_version() {
        let fields = |class: &str, names: &[(&str, Type)]| Fields { class: class.into(), fields: names.iter().map(|(n, t)| (n.to_string(), FieldKind::Value(t.clone()))).collect() };
        let counter = |class: &str| RecordType::made(class, vec![("step".into(), Type::Int)], Vec::new(), fields(class, &[("step", Type::Int)]));
        let inner = RecordType::made("m/Inner", vec![("v".into(), Type::Int)], Vec::new(), fields("m/Inner", &[("v", Type::Int)]));
        let wrap = RecordType::made("m/Wrap", vec![("in".into(), Type::Object("m/Inner".into())), ("k".into(), Type::Int)], vec![inner.clone()], fields("m/Wrap", &[("k", Type::Int)]));
        let names = ["a".to_string(), "b".to_string(), "n".to_string()];
        let types = [Type::Object("m/Wrap".into()), Type::Object("m/Wrap".into()), Type::Int];
        let both = Some((wrap.clone(), Some(wrap.clone())));
        // The previous version's receiver is of the class as it was named then.
        let mut layout = Layout::new(Some((counter("m/Counter"), Some(counter("m/OldCounter")))), &names, &types, &[both.clone(), both, None], (None, None));
        layout.add_setup("add", "(I)V", &[("setup.0.n".into(), Type::Int)]).unwrap();
        layout.add_setup("reset", "()V", &[]).unwrap();
        let text = |roots: &[crate::classfile::MemberRef]| roots.iter().map(|m| format!("{}.{}{}", m.owner, m.name, m.descriptor)).collect::<Vec<_>>();
        let roots = layout.construction_roots(None);
        assert_eq!(text(&roots.after), ["m/Counter.<init>(I)V", "m/Wrap.<init>(Lm/Inner;I)V", "m/Inner.<init>(I)V", "m/Counter.add(I)V", "m/Counter.reset()V"], "each once, in order");
        assert_eq!(text(&roots.before), ["m/OldCounter.<init>(I)V", "m/Wrap.<init>(Lm/Inner;I)V", "m/Inner.<init>(I)V", "m/OldCounter.add(I)V", "m/OldCounter.reset()V"]);
        // A static target's inputs have no setup calls; without records there is nothing to root.
        let plain = Layout::new(None, &["n".to_string()], &[Type::Int], &[None], (None, None));
        assert_eq!(plain.construction_roots(None), ConstructionRoots { before: Vec::new(), after: Vec::new() });
    }

    #[test]
    fn a_choice_of_null_or_the_same_object_is_a_flag_after_the_leaves_and_never_makes_a_non_nullable_parameter_null() {
        let money = RecordType::made("m/Money", vec![("cents".into(), Type::Long)], Vec::new(), Fields { class: "m/Money".into(), fields: vec![("cents".into(), FieldKind::Value(Type::Long))] });
        let names = ["a".to_string(), "b".to_string(), "n".to_string(), "c".to_string()];
        let types = [Type::Object("m/Money".into()), Type::Object("m/Money".into()), Type::Int, Type::Object("m/Money".into())];
        let both = Some((money.clone(), Some(money.clone())));
        let mut layout = Layout::new(None, &names, &types, &[both.clone(), both.clone(), None, both], (None, None));
        let groups = alias_groups(&[("c".into(), "b".into()), ("a".into(), "b".into())], &names);
        assert_eq!(groups, vec![vec!["a".to_string(), "b".into(), "c".into()]], "closed under the chain, in parameter order");
        layout.choose(&["a".into()], &groups).unwrap();
        let flat: Vec<&str> = layout.params.iter().map(|p| p.name.as_str()).collect();
        assert_eq!(flat, vec!["a.cents", "b.cents", "n", "c.cents", "a.null", "b.same.a", "c.same.a", "c.same.b"], "the leaves keep their places");
        assert_eq!(layout.flags(), vec![4, 5, 6, 7]);
        assert_eq!(layout.domain(8), "a: a Money made by its constructor, Money(cents: long), from any arguments it accepts, or null × b: a Money made by its constructor, Money(cents: long), from any arguments it accepts × n: int × c: a Money made by its constructor, Money(cents: long), from any arguments it accepts; a, b and c may be the same object");
        let made = |set: &[usize]| layout.made(&|i| set.contains(&i)).into_iter().map(|(_, m)| m).collect::<Vec<_>>();
        assert_eq!(made(&[]), vec![Made::Own, Made::Own, Made::Own]);
        assert_eq!(made(&[4, 5]), vec![Made::Null, Made::Own, Made::Own], "b may not be null, so a null a is passed over");
        assert_eq!(made(&[5, 7]), vec![Made::Own, Made::Same("a".into()), Made::Same("a".into())], "the same as b is the same as the a it is");
        assert_eq!(made(&[4, 5, 7]), vec![Made::Null, Made::Own, Made::Same("b".into())]);
        assert!(layout.choose(&["n".into()], &[]).unwrap_err().contains("--nullable n: n is a int"));
        let mut other = Layout::new(None, &names[..2], &types[..2], &[Some((money.clone(), None)), Some((money.clone(), Some(money.clone())))], (None, None));
        assert!(other.choose(&["a".into()], &[]).unwrap_err().contains("by --before-arguments"));

        let harness = generate("m/Kernel", "f", &layout, &Type::Void, None, 8, None).unwrap();
        assert!(harness.source.contains("public static void check(long a_cents, long b_cents, int n, long c_cents, boolean a_null, boolean b_same_a, boolean c_same_a, boolean c_same_b)"), "{}", harness.source);
        assert!(harness.source.contains("c_after = c_same_a && a_after != null ? a_after : c_same_b && b_after != null ? b_after : new m.Money(c_cents);"), "{}", harness.source);
        assert!(harness.source.contains("a_before = a_null ? null : new before.m.Money(a_cents);"), "{}", harness.source);
        assert!(harness.source.contains(" && (a_after == null || a_before.cents == a_after.cents)"), "{}", harness.source);
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let code = class.method(METHOD, "(JJIJZZZZ)V").expect("check method with the flags last").code.as_ref().unwrap();
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
    }

    #[test]
    fn a_property_over_objects_makes_them_from_their_leaves_and_reads_their_fields_now_and_before_the_call() {
        let money_fields = Fields { class: "m/Money".into(), fields: vec![("cents".into(), FieldKind::Value(Type::Long))] };
        let money = RecordType::made("m/Money", vec![("cents".into(), Type::Long)], Vec::new(), money_fields.clone());
        let line_fields = Fields { class: "m/Line".into(), fields: vec![("price".into(), FieldKind::Object(Box::new(money_fields))), ("quantity".into(), FieldKind::Value(Type::Int))] };
        let line = RecordType::made("m/Line", vec![("price".into(), Type::Object("m/Money".into())), ("quantity".into(), Type::Int)], vec![money], line_fields.clone());
        let names = ["l".to_string(), "k".to_string(), "n".to_string()];
        let types = [Type::Object("m/Line".into()), Type::Object("m/Line".into()), Type::Int];
        let mut layout = Layout::new(None, &names, &types, &[Some((line.clone(), None)), Some((line, None)), None], (None, None));
        assert!(layout.choose(&["l".into()], &[]).unwrap_err().contains("by --before-arguments"), "a regression check's rule");
        assert!(layout.choose_in(&["n".into()], &[], true).unwrap_err().contains("only an array parameter or an object made by its constructor may be null"));
        layout.choose_in(&["l".into()], &[vec!["l".into(), "k".into()]], true).unwrap();
        layout.result_fields.0 = Some(line_fields);
        let law = "result == k && result.quantity == \\old(l.quantity) + n && l.price != null";
        let harness = generate_property_over("m/Kernel", "f", &layout, &Type::Object("m/Line".into()), Some("l.price.cents > 0"), Some(law), &[], 8).unwrap();
        assert!(harness.source.contains("public static void check(long l_price_cents, int l_quantity, long k_price_cents, int k_quantity, int n, boolean l_null, boolean k_same_l)"), "{}", harness.source);
        assert!(harness.source.contains("try { k = k_same_l && l != null ? l : new m.Line(new m.Money(k_price_cents), k_quantity); } catch (Throwable t) { return; }"), "{}", harness.source);
        assert!(harness.source.contains("try { l = l_null ? null : new m.Line(new m.Money(l_price_cents), l_quantity); }"), "{}", harness.source);
        assert!(harness.source.contains("result = m.Kernel.f(l, k, n);"), "{}", harness.source);
        assert!(harness.source.contains("(one on which it throws is not among them)"), "{}", harness.source);
        let olds = harness.assertion.old_fields();
        assert_eq!(olds.len(), 1);
        assert_eq!((olds[0].0.shown.as_str(), olds[0].0.steps.len()), ("l.quantity", 1));
        assert!(harness.assertion.reads_objects() && harness.assume.as_ref().unwrap().reads_objects());
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let code = class.method(METHOD, "(JIJIIZZ)V").expect("the leaves, n, then the flags").code.as_ref().unwrap();
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        // The plain harness is as it was: no objects, no handlers of theirs.
        let params = params(&["a".to_string()], &[Type::Int]);
        let plain = generate_property("m/Kernel", "g", &params, &Type::Int, Some("a > 0"), Some("result > 0"), &[], 8).unwrap();
        let plain_class = ClassFile::parse(&plain.bytes).unwrap();
        assert_eq!(plain_class.method(METHOD, "(I)V").unwrap().code.as_ref().unwrap().exception_table.len(), 2 * EXCEPTIONS.len(), "the call's and the assertion's");
    }

    #[test]
    fn lays_out_a_record_receiver_argument_and_result_as_their_components() {
        let backoff = RecordType::record("net/example/Backoff", vec![("baseMillis".into(), Type::Long), ("capMillis".into(), Type::Long)]);
        let window = RecordType::record("net/example/Window", vec![("from".into(), Type::Int), ("open".into(), Type::Boolean)]);
        let names = ["attempt".to_string(), "window".to_string()];
        let types = [Type::Int, Type::Object("net/example/Window".into())];
        let layout = Layout::new(Some((backoff.clone(), Some(backoff.clone()))), &names, &types, &[None, Some((window.clone(), Some(window.clone())))], (Some(window.clone()), Some(window.clone())));
        assert_eq!(layout.params.iter().map(|p| (p.name.as_str(), p.slot)).collect::<Vec<_>>(), vec![("this.baseMillis", 0), ("this.capMillis", 2), ("attempt", 4), ("window.from", 5), ("window.open", 6)]);
        assert_eq!(layout.types(), vec![Type::Long, Type::Long, Type::Int, Type::Int, Type::Boolean]);
        assert_eq!(layout.target_types(), vec![Type::Int, Type::Object("net/example/Window".into())]);
        assert_eq!(layout.domain(8), "this: Backoff(baseMillis: long, capMillis: long) × attempt: int × window: Window(from: int, open: boolean)");
        assert_eq!(layout.records().len(), 2);
        assert_eq!(backoff.constructor(), "(JJ)V");
        assert!(backoff.same_shape(&RecordType::record("x/Y", vec![("a".into(), Type::Long), ("b".into(), Type::Long)])), "renamed components are the same value");
        assert!(!backoff.same_shape(&window));

        let harness = generate("net/example/Backoff", "next", &layout, &Type::Object("net/example/Window".into()), Some("attempt < 0 || baseMillis > window.from"), 8, None).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(JJIIZ)V").expect("check method over the components");
        let code = check.code.as_ref().unwrap();
        let insns = code.instructions().unwrap();
        use crate::classfile::Insn;
        assert!(layout.compares_admission());
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::New(_))).count(), 9, "the new version's two records, the previous version's twice (where the new ones were made, and where they were rejected), the AssertionError of each version's rejection alone, and the comparison's");
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::InvokeVirtual(_))).count(), 2, "the method on each version's receiver");
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::InvokeStatic(_))).count(), 0);
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::GetField(_))).count(), 4, "the result's two components in each version");
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(harness.source.contains("public static void check(long this_baseMillis, long this_capMillis, int attempt, int window_from, boolean window_open)"), "{}", harness.source);
        assert!(harness.source.contains("try { this_after = new net.example.Backoff(this_baseMillis, this_capMillis); window_after = new net.example.Window(window_from, window_open); } catch (Throwable t) { rejectedAfter = true; }"), "{}", harness.source);
        assert!(harness.source.contains("try { this_before = new before.net.example.Backoff(this_baseMillis, this_capMillis); window_before = new before.net.example.Window(window_from, window_open); } catch (Throwable t) { rejectedBefore = true; }"), "{}", harness.source);
        assert!(harness.source.contains("try { a = this_before.next(attempt, window_before); }"), "{}", harness.source);
        assert!(harness.source.contains("try { b = this_after.next(attempt, window_after); }"), "{}", harness.source);
        assert!(harness.source.contains("(ea != 0 || (a == null ? b == null : b != null && a.from == b.from && a.open == b.open))"), "{}", harness.source);

        let plain = Layout::plain(&["a".into(), "b".into()], &[Type::Long, Type::Int]);
        assert_eq!(plain.args, vec![Slot::Plain(0), Slot::Plain(1)]);
        assert!(!plain.has_records());
    }

    /// A static method that became the record's method: the receiver has no previous record, the previous version
    /// is called statically with the components, by the expressions given.
    #[test]
    fn calls_a_static_previous_version_with_the_records_components() {
        let batch = RecordType::record("net/example/Batch", vec![("start".into(), Type::Long), ("size".into(), Type::Int)]);
        let names = ["failedIndex".to_string()];
        let layout = Layout::new(Some((batch.clone(), None)), &names, &[Type::Int], &[None], (None, None));
        assert!(!layout.before_receiver());
        assert_eq!(layout.before_descriptor(&[Type::Long, Type::Int, Type::Int], &Type::Long), "(JII)J");
        // With a dependency closure of its own, the previous version's library types are under `before/` too.
        let mut relocated = layout.clone();
        relocated.relocated = ["lib/Tag".to_string()].into();
        let (tag, other) = (Type::Object("lib/Tag".into()), Type::Object("lib/Other".into()));
        assert_eq!(relocated.before_descriptor(&[tag.clone(), other.clone()], &tag), "(Lbefore/lib/Tag;Llib/Other;)Lbefore/lib/Tag;");
        assert_eq!(layout.before_descriptor(&[tag.clone(), other], &tag), "(Llib/Tag;Llib/Other;)Llib/Tag;");
        let previous = BeforeMethod {
            owner: "net/example/BatchCommit".into(),
            method: "offsetToCommit".into(),
            descriptor: "(JII)J".into(),
            params: vec![Type::Long, Type::Int, Type::Int],
            names: vec!["batchStart".into(), "batchSize".into(), "failedIndex".into()],
            arguments: Some("this.start, this.size, failedIndex".into()),
            receiver: None,
            records: Vec::new(),
            ret: Type::Long,
            relation: None,
        };
        let harness = generate("net/example/Batch", "offsetToCommit", &layout, &Type::Long, None, 8, Some(&previous)).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(JII)V").expect("check method over the components");
        let insns = check.code.as_ref().unwrap().instructions().unwrap();
        use crate::classfile::Insn;
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::New(_))).count(), 2, "the record in the new version, and the AssertionError");
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::InvokeVirtual(_))).count(), 1, "the new version on its receiver");
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::InvokeStatic(_))).count(), 1, "the previous version with the components");
        assert!(harness.source.contains("net.example.Batch this_after; // the previous version takes the components"), "{}", harness.source);
        assert!(harness.source.contains("long batchStart_ = this_start; int batchSize_ = this_size; int failedIndex_ = failedIndex;"), "{}", harness.source);
        assert!(harness.source.contains("try { a = before.net.example.BatchCommit.offsetToCommit(batchStart_, batchSize_, failedIndex_); }"), "{}", harness.source);
        assert!(harness.source.contains("try { b = this_after.offsetToCommit(failedIndex); }"), "{}", harness.source);
        // Without the expressions there is no way to pass the record to a previous version that has none.
        let same = BeforeMethod { arguments: None, ..previous };
        assert!(generate("net/example/Batch", "offsetToCommit", &layout, &Type::Long, None, 8, Some(&same)).unwrap_err().to_string().contains("takes the record's components"));
    }

    /// A record's method made static: the previous version's receiver is built by a constructor call among the
    /// expressions, under before/, inside the handler that skips an input a constructor rejects.
    #[test]
    fn builds_the_previous_versions_receiver_from_the_new_parameters() {
        let window = RecordType::record("net/example/Window", vec![("lo".into(), Type::Int), ("hi".into(), Type::Int)]);
        let params = params(&["lo".into(), "hi".into(), "x".into()], &[Type::Int, Type::Int, Type::Int]);
        let layout = flat(&params);
        let previous = BeforeMethod {
            owner: "net/example/Window".into(),
            method: "clamp".into(),
            descriptor: "(I)I".into(),
            params: vec![Type::Int],
            names: vec!["x".into()],
            arguments: Some("new Window(lo, hi), x".into()),
            receiver: Some(window.clone()),
            records: Vec::new(),
            ret: Type::Int,
            relation: None,
        };
        assert_eq!(previous.display("net/example/Windows"), "net.example.Window#clamp(x) on new Window(lo, hi)");
        // What each flat argument of the previous version is computed from, the receiver's components first.
        assert_eq!(previous.argument_sources(), ["lo", "hi", "x"]);
        let nested = BeforeMethod { arguments: Some("new Window(Math.min(lo, hi), hi + 1), x * 2".into()), ..previous.clone() };
        assert_eq!(nested.argument_sources(), ["Math.min(lo, hi)", "hi + 1", "x * 2"]);
        assert!(BeforeMethod { arguments: None, ..previous.clone() }.argument_sources().is_empty());
        assert_eq!(previous.argument_types(), vec![Type::Object("net/example/Window".into()), Type::Int]);
        let harness = generate("net/example/Windows", "clamp", &layout, &Type::Int, None, 8, Some(&previous)).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(III)V").expect("check method over the parameters");
        let insns = check.code.as_ref().unwrap().instructions().unwrap();
        use crate::classfile::Insn;
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::New(_))).count(), 2, "the previous version's record, and the AssertionError");
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::InvokeVirtual(_))).count(), 1, "the previous version on its receiver");
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, Insn::InvokeStatic(_))).count(), 1, "the new version");
        assert!(harness.source.contains("before.net.example.Window this_ = new before.net.example.Window(lo, hi); int x_ = x;"), "{}", harness.source);
        assert!(harness.source.contains("try { a = this_.clamp(x_); }"), "{}", harness.source);
        assert!(harness.source.contains("try { b = net.example.Windows.clamp(lo, hi, x); }"), "{}", harness.source);
        // The receiver must be built, and from as many values as the record has components.
        let flat_args = BeforeMethod { arguments: Some("lo, hi, x".into()), ..previous.clone() };
        assert!(generate("net/example/Windows", "clamp", &layout, &Type::Int, None, 8, Some(&flat_args)).unwrap_err().to_string().contains("build its receiver from the new parameters as the first argument, new Window(lo, hi)"));
        let short = BeforeMethod { arguments: Some("new Window(lo), x".into()), ..previous.clone() };
        assert!(generate("net/example/Windows", "clamp", &layout, &Type::Int, None, 8, Some(&short)).unwrap_err().to_string().contains("Window has 2 components, 1 given"));
        let other = BeforeMethod { arguments: Some("new Range(lo, hi), x".into()), ..previous.clone() };
        assert!(generate("net/example/Windows", "clamp", &layout, &Type::Int, None, 8, Some(&other)).unwrap_err().to_string().contains("build its receiver"));
        let mistyped = BeforeMethod { arguments: Some("new Window(lo, hi), x > 0".into()), ..previous.clone() };
        assert!(generate("net/example/Windows", "clamp", &layout, &Type::Int, None, 8, Some(&mistyped)).unwrap_err().to_string().contains("argument 1 of clamp must be int"));
    }

    #[test]
    fn generates_a_well_formed_property_harness() {
        let params = params(&["now".into(), "last".into(), "message".into()], &[Type::Long, Type::Long, Type::Long]);
        let harness = generate_property("net/example/Clock", "receive", &params, &Type::Long, Some("now >= 0"), Some("result > last && result == receive(now, message, last)"), &[], 8).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        assert_eq!(class.name, PROPERTY_CLASS);
        let check = class.method(METHOD, "(JJJ)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        assert_eq!(code.exception_table.len(), 2 * EXCEPTIONS.len(), "the call's handlers, and the assertion's");
        let insns = code.instructions().unwrap();
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, crate::classfile::Insn::InvokeStatic(_))).count(), 2, "the call under test and the call in the law");
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(harness.source.contains("if (!(now >= 0)) { return; }"), "{}", harness.source);
        assert!(harness.source.contains("assert e == 0 && (result > last && result == net.example.Clock.receive(now, message, last));"), "{}", harness.source);

        let boolean = generate_property("net/example/Laws", "holds", &params, &Type::Boolean, None, None, &[], 8).unwrap();
        assert_eq!(boolean.assertion_text, "result");
        assert!(generate_property("net/example/Clock", "receive", &params, &Type::Long, None, None, &[], 8).is_err(), "a long result needs an assertion");
        assert!(generate_property("net/example/Clock", "receive", &params, &Type::Long, Some("result > 0"), Some("true"), &[], 8).is_err(), "no result in the assumption");
    }

    #[test]
    fn generates_a_property_harness_with_throws_clauses() {
        let params = params(&["dividend".into(), "divisor".into()], &[Type::Int, Type::Int]);
        let signals = vec![Signal::parse("java.lang.ArithmeticException when divisor == 0").unwrap()];
        assert_eq!(signals[0], Signal { class: "java/lang/ArithmeticException".into(), when: "divisor == 0".into() });
        let harness = generate_property("net/example/Arithmetic", "idiv", &params, &Type::Int, None, Some("divisor != -1 || result == -dividend"), &signals, 8).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(II)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        assert_eq!(code.exception_table.len(), 2 * EXCEPTIONS.len() + 1, "the declared exception's handler comes first");
        assert_eq!(code.exception_table[0].catch_type.as_deref(), Some("java/lang/ArithmeticException"));
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(harness.source.contains("if (divisor == 0) { expected = 1; } // java.lang.ArithmeticException"), "{}", harness.source);
        assert!(harness.source.contains("catch (java.lang.ArithmeticException t) { e = -1; }"), "{}", harness.source);
        assert!(harness.source.contains("assert expected != 0 ? e == -expected : e == 0 && (divisor != -1 || result == -dividend);"), "{}", harness.source);
        assert_eq!(harness.signals.len(), 1);

        // A void method's property can be its throws clauses alone.
        let void = generate_property("net/example/Table", "check", &params, &Type::Void, None, None, &signals, 8).unwrap();
        assert_eq!(void.assertion_text, "true");
        assert!(generate_property("net/example/Table", "check", &params, &Type::Void, None, None, &[], 8).is_err(), "a void method with no throws clause has no property");
        let bad = generate_property("net/example/Arithmetic", "idiv", &params, &Type::Int, None, Some("true"), &[Signal::parse("java.lang.ArithmeticException when result == 0").unwrap()], 8);
        assert!(bad.unwrap_err().to_string().contains("in the throws clause"), "no result before the call");
        assert!(Signal::parse("ArithmeticException").is_err());
    }

    #[test]
    fn generates_a_property_harness_with_old() {
        let params = params(&["a".into(), "n".into()], &[Type::Array(Box::new(Type::Byte)), Type::Int]);
        let harness = generate_property("net/example/InPlace", "zeroFrom", &params, &Type::Void, Some("0 <= n && n <= a.length"), Some("\\forall int i; 0 <= i && i < n; a[i] == \\old(a[i])"), &[], 8).unwrap();
        // Slots: a, n, e, expected, the copy of a; then the index of the copying loop, which the quantifier's
        // variable reuses, and the accumulator.
        assert_eq!(harness.old, vec![(0, 4)]);
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "([BI)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        assert_eq!(code.max_locals, 7);
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(code.bytes.windows(3).any(|w| w == [0x10, 8, 0xbc]), "newarray as long as the bound");
        assert!(code.bytes.windows(2).any(|w| w == [0xbc, 8]), "newarray byte");
        assert!(code.bytes.contains(&0x54), "bastore");
        assert!(harness.source.contains("\\old(a) is the array a as it was before the call"), "{}", harness.source);

        let plain = generate_property("net/example/InPlace", "zeroFrom", &params, &Type::Void, None, Some("a.length >= n"), &[], 8).unwrap();
        assert!(plain.old.is_empty(), "no copy unless the assertion reads it");
        assert!(!plain.source.contains("\\old"));
        let err = generate_property("net/example/InPlace", "zeroFrom", &params, &Type::Void, Some("\\old(a.length) > 0"), Some("true"), &[], 8).unwrap_err();
        assert!(err.to_string().contains("in the assumption: \\old is only meaningful in the assertion"), "{err}");
        // A copy passed to a call is exactly as long as the array.
        let one = super::params(&["a".into()], &[Type::Array(Box::new(Type::Int))]);
        let passed = generate_property("net/example/InPlace", "sum", &one, &Type::Int, None, Some("sum(\\old(a)) == result"), &[], 8).unwrap();
        assert_eq!(passed.old, vec![(0, 4)]);
        let class = ClassFile::parse(&passed.bytes).unwrap();
        let code = class.method(METHOD, "([I)V").unwrap().code.as_ref().unwrap();
        assert!(code.bytes.windows(3).any(|w| w == [0xbe, 0xbc, 10]), "newarray int of the array's length");
    }

    #[test]
    fn generates_a_property_harness_over_arrays() {
        let params = params(&["matches".into(), "key".into()], &[Type::Array(Box::new(Type::Int)), Type::Int]);
        let harness = generate_property("net/example/Search", "find", &params, &Type::Int, Some("\\forall int i; 0 < i && i < matches.length; matches[i - 1] < matches[i]"), Some("result == -1 || matches[result] == key"), &[], 8).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "([II)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        // Slots: matches, key, result, e, then the quantifier's variable and accumulator.
        assert!(code.max_locals >= 6, "{}", code.max_locals);
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(harness.source.contains("int[] matches, int key"), "{}", harness.source);
        assert!(harness.source.contains("JML"), "{}", harness.source);
    }

    #[test]
    fn generates_a_well_formed_harness() {
        let params = params(&["priceCents".into(), "seats".into()], &[Type::Long, Type::Int]);
        let harness = generate("net/example/Pricing", "total", &flat(&params), &Type::Long, Some("seats >= 8"), 8, None).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        assert_eq!(class.name, CLASS);
        let check = class.method(METHOD, "(JI)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        assert_eq!(code.exception_table.len(), 2 * EXCEPTIONS.len());
        let insns = code.instructions().unwrap();
        assert!(insns.iter().any(|(_, i)| matches!(i, crate::classfile::Insn::InvokeStatic(_))));
        assert!(insns.iter().any(|(_, i)| matches!(i, crate::classfile::Insn::AThrow)));
        assert!(harness.source.contains("if (seats >= 8) { return; }"), "{}", harness.source);
        // The probe is the same class up to the calls, which it never reaches: it throws first.
        let probe = ClassFile::parse(&harness.probe).unwrap();
        let probe_insns = probe.method(METHOD, "(JI)V").unwrap().code.as_ref().unwrap().instructions().unwrap();
        let first_throw = probe_insns.iter().position(|(_, i)| matches!(i, crate::classfile::Insn::AThrow)).unwrap();
        let first_call = probe_insns.iter().position(|(_, i)| matches!(i, crate::classfile::Insn::InvokeStatic(_))).unwrap();
        assert!(first_throw < first_call, "the probe throws at {first_throw}, before the call at {first_call}");
        assert!(skips_inputs(&flat(&params), Some("seats >= 8"), None) && !skips_inputs(&flat(&params), None, None));
        assert!(harness.source.contains("a = before.net.example.Pricing.total(priceCents, seats);"));
        assert!(harness.source.contains("assert ea == eb && (ea != 0 || a == b);"));
        // Every branch target is an instruction boundary.
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
    }

    /// VF-015: the checked exceptions either version declares are told apart after the listed ones, the previous
    /// version's application classes under `before/`; without any, the harness is as it was.
    #[test]
    fn generates_a_harness_that_catches_the_declared_checked_exceptions() {
        let params = params(&["ch".into()], &[Type::Int]);
        let mut layout = flat(&params);
        assert_eq!(layout.exceptions(Some("before")), EXCEPTIONS.iter().map(|e| e.to_string()).collect::<Vec<_>>());
        layout.checked = vec![Checked { class: "fixtures/BadDigit".into(), application: true }, Checked { class: "java/lang/Exception".into(), application: false }];
        let harness = generate("fixtures/Digits", "toDigit", &layout, &Type::Int, None, 8, None).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let code = class.method(METHOD, "(I)V").unwrap().code.as_ref().unwrap().clone();
        let n = EXCEPTIONS.len();
        assert_eq!(code.exception_table.len(), 2 * (n + 2), "each call's listed handlers, then the declared one and Exception");
        let caught: Vec<String> = code.exception_table.iter().map(|h| h.catch_type.clone().unwrap()).collect();
        assert_eq!(caught[n..n + 2], ["before/fixtures/BadDigit", "java/lang/Exception"], "the previous version's call");
        assert_eq!(caught[2 * n + 2..], ["fixtures/BadDigit", "java/lang/Exception"], "the new version's call");
        assert!(harness.source.contains(&format!(" catch (java.lang.Error t) {{ ea = {n}; }} catch (before.fixtures.BadDigit t) {{ ea = {}; }} catch (java.lang.Exception t) {{ ea = {}; }}", n + 1, n + 2)), "{}", harness.source);
        assert!(harness.source.contains(&format!(" catch (fixtures.BadDigit t) {{ eb = {}; }} catch (java.lang.Exception t) {{ eb = {}; }}", n + 1, n + 2)), "{}", harness.source);
    }

    #[test]
    fn generates_a_harness_against_a_previous_version_with_other_parameters() {
        // The new version takes (tsA, tsB, nodeA, nodeB); the previous one took them interleaved, as a short node id.
        let params = params(&["tsA".into(), "tsB".into(), "nodeA".into(), "nodeB".into()], &[Type::Long, Type::Long, Type::Int, Type::Int]);
        let before = BeforeMethod {
            owner: "net/example/Writes".into(),
            method: "pick".into(),
            descriptor: "(JSJS)I".into(),
            params: vec![Type::Long, Type::Short, Type::Long, Type::Short],
            names: vec!["a".into(), "na".into(), "b".into(), "nb".into()],
            arguments: Some("tsA, nodeA, tsB, nodeB + 1".into()),
            receiver: None,
            records: Vec::new(),
            ret: Type::Int,
            relation: None,
        };
        let harness = generate("net/example/Writers", "winner", &flat(&params), &Type::Int, None, 8, Some(&before)).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(JJII)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        // The handlers around the arguments' computation (one per class JBMC tells apart, and Throwable), and the
        // two versions' handlers.
        assert_eq!(code.exception_table.len(), EXCEPTIONS.len() + 1 + 2 * EXCEPTIONS.len());
        let insns = code.instructions().unwrap();
        let calls: Vec<String> = insns
            .iter()
            .filter_map(|(_, i)| match i {
                crate::classfile::Insn::InvokeStatic(index) => class.pool.member(*index).ok().map(|m| format!("{}.{}{}", m.owner, m.name, m.descriptor)),
                _ => None,
            })
            .collect();
        assert_eq!(calls, vec!["before/net/example/Writes.pick(JSJS)I".to_string(), "net/example/Writers.winner(JJII)I".to_string()]);
        // The short parameters are narrowed as a cast narrows.
        assert_eq!(insns.iter().filter(|(_, i)| matches!(i, crate::classfile::Insn::Convert(_, crate::classfile::Narrow::Short))).count(), 2, "{insns:?}");
        assert_eq!(harness.before_args.as_ref().map(Vec::len), Some(4));
        assert_eq!(before.display("net/example/Writers"), "net.example.Writes#pick(tsA, nodeA, tsB, nodeB + 1)");
        assert!(harness.source.contains("long a_ = tsA; short na_ = nodeA; long b_ = tsB; short nb_ = nodeB + 1;"), "{}", harness.source);
        assert!(harness.source.contains("a = before.net.example.Writes.pick(a_, na_, b_, nb_);"), "{}", harness.source);
        assert!(harness.source.contains("b = net.example.Writers.winner(tsA, tsB, nodeA, nodeB);"), "{}", harness.source);
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        // Without arguments, the parameters must be the previous version's.
        let same = BeforeMethod { arguments: None, ..before.clone() };
        let problem = generate("net/example/Writers", "winner", &flat(&params), &Type::Int, None, 8, Some(&same)).unwrap_err().to_string();
        assert!(problem.contains("takes (long, short, long, short) and the new one (long, long, int, int)"), "{problem}");
        let wrong = BeforeMethod { arguments: Some("tsA, nodeA, tsB".into()), ..before.clone() };
        assert!(generate("net/example/Writers", "winner", &flat(&params), &Type::Int, None, 8, Some(&wrong)).unwrap_err().to_string().contains("takes 4 arguments, 3 given"));
    }

    #[test]
    fn generates_a_harness_relating_results_of_two_types() {
        // The new version returns how long is left; the previous one returned whether it had expired.
        let params = params(&["writtenAt".into(), "ttl".into(), "now".into()], &[Type::Long, Type::Long, Type::Long]);
        let before = BeforeMethod {
            owner: "net/example/Expiry".into(),
            method: "isExpired".into(),
            descriptor: "(JJJ)Z".into(),
            params: vec![Type::Long, Type::Long, Type::Long],
            names: vec!["writtenAt".into(), "ttl".into(), "now".into()],
            arguments: None,
            receiver: None,
            records: Vec::new(),
            ret: Type::Boolean,
            relation: Some("previous == (result <= 0)".into()),
        };
        let harness = generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&before)).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(JJJ)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        // The two versions' handlers, and the one around the relation.
        assert_eq!(code.exception_table.len(), 2 * EXCEPTIONS.len() + 1);
        // Slots: the three longs, a (a boolean, one slot), ea, b (a long, two), eb, the index.
        let relation = harness.relation.as_ref().expect("relation");
        assert_eq!((relation.previous, relation.result), (6, 8));
        assert_eq!(code.max_locals, 12);
        let insns = code.instructions().unwrap();
        let calls: Vec<String> = insns
            .iter()
            .filter_map(|(_, i)| match i {
                crate::classfile::Insn::InvokeStatic(index) => class.pool.member(*index).ok().map(|m| format!("{}.{}{}", m.owner, m.name, m.descriptor)),
                _ => None,
            })
            .collect();
        assert_eq!(calls, vec!["before/net/example/Expiry.isExpired(JJJ)Z".to_string(), "net/example/Expiry.remainingNanos(JJJ)J".to_string()]);
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(harness.source.contains("boolean a = false;"), "{}", harness.source);
        assert!(harness.source.contains("long b = 0;"), "{}", harness.source);
        assert!(harness.source.contains("boolean previous = a; long result = b;"), "{}", harness.source);
        assert!(harness.source.contains("assert ea == eb && (ea != 0 || (previous == (result <= 0)));"), "{}", harness.source);
        // Without a relation, the return types must be the same.
        let unrelated = BeforeMethod { relation: None, ..before.clone() };
        let problem = generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&unrelated)).unwrap_err().to_string();
        assert!(problem.contains("returns boolean and the new one long; say how the results are related with --results-agree-when"), "{problem}");
        // The relation is type-checked, and must be boolean.
        let not_boolean = BeforeMethod { relation: Some("result + 1".into()), ..before.clone() };
        assert!(generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&not_boolean)).unwrap_err().to_string().contains("in the result relation: the expression must be boolean"));
        let mistyped = BeforeMethod { relation: Some("previous == result".into()), ..before.clone() };
        assert!(generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&mistyped)).is_err());
        // The previous version's parameters (H5's rest): a primitive one is the new version's in its place, here
        // by another name, in the bytecode and in the Java.
        let renamed = BeforeMethod { names: vec!["at".into(), "ttl".into(), "now".into()], relation: Some("previous == (result <= 0) && before$at <= now".into()), ..before.clone() };
        let harness = generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&renamed)).unwrap();
        assert!(harness.source.contains("(ea != 0 || (previous == (result <= 0) && writtenAt <= now))"), "{}", harness.source);
        assert!(harness.relation.as_ref().unwrap().previous_objects.is_empty());
        for (relation, gap) in [
            ("before$at.cents == 0", "reads a field of old.at, which is a long, not an object"),
            ("before$then == 0", "reads old.then, which is not a parameter of the previous version (at, ttl, now)"),
        ] {
            let b = BeforeMethod { relation: Some(relation.into()), ..renamed.clone() };
            let problem = generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&b)).unwrap_err().to_string();
            assert!(problem.contains(gap), "{relation}: {problem}");
        }
        // With --before-arguments, the previous version's parameters are expressions, which it does not read.
        let computed = BeforeMethod { arguments: Some("writtenAt, ttl, now".into()), ..renamed.clone() };
        let problem = generate("net/example/Expiry", "remainingNanos", &flat(&params), &Type::Long, None, 8, Some(&computed)).unwrap_err().to_string();
        assert!(problem.contains("the previous version's parameters are read only where it gets the new version's arguments"), "{problem}");
    }

    #[test]
    fn the_previous_versions_parameters_are_found_and_named_as_whole_words() {
        assert_eq!(previous_reads("result == before$q.cents * before$n && before$q.quantity > 0"), vec![("q".to_string(), false), ("n".to_string(), true)]);
        // Read as a whole anywhere is as a whole; part of a longer name, or after a dot, it is not a read.
        assert_eq!(previous_reads("before$q.cents == 0 && before$q != null"), vec![("q".to_string(), true)]);
        assert_eq!(previous_reads("xbefore$q + a.before$q + before$ == 0"), Vec::<(String, bool)>::new());
        assert_eq!(replace_word("before$q.cents + before$qq + xbefore$q + before$q", "before$q", "q_before"), "q_before.cents + before$qq + xbefore$q + q_before");
    }

    #[test]
    fn generates_a_harness_relating_record_results_by_their_components() {
        // The record result gained a component: the relation names the components of both records.
        let old = RecordType::record("fixtures/Bucket", vec![("tokens".into(), Type::Long), ("lastNanos".into(), Type::Long)]);
        let new = RecordType::record("fixtures/Bucket", vec![("tokens".into(), Type::Long), ("lastNanos".into(), Type::Long), ("refills".into(), Type::Int)]);
        let params = params(&["tokens".into(), "earned".into()], &[Type::Long, Type::Long]);
        let layout = Layout { result: (Some(new.clone()), Some(old.clone())), ..flat(&params) };
        let before = BeforeMethod {
            owner: "fixtures/Bucket".into(),
            method: "credited".into(),
            descriptor: "(JJ)Lfixtures/Bucket;".into(),
            params: vec![Type::Long, Type::Long],
            names: vec!["tokens".into(), "earned".into()],
            arguments: None,
            receiver: None,
            records: Vec::new(),
            ret: Type::Object("fixtures/Bucket".into()),
            relation: Some("previous.tokens == result.tokens && previous.lastNanos == result.lastNanos && result.refills >= 0".into()),
        };
        let harness = generate("fixtures/Bucket", "credited", &layout, &Type::Object("fixtures/Bucket".into()), None, 8, Some(&before)).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "(JJ)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        let relation = harness.relation.as_ref().expect("relation");
        // Slots: the two longs, a, ea, b, eb, the index, the previous version's arguments (four slots); the
        // components after: two longs of the previous record, two longs and an int of the new one.
        assert_eq!((relation.previous, relation.result), (4, 6));
        let (previous_slots, result_slots) = (&relation.previous_components.as_ref().unwrap().1, &relation.result_components.as_ref().unwrap().1);
        assert_eq!(previous_slots, &vec![13, 15]);
        assert_eq!(result_slots, &vec![17, 19, 21]);
        assert_eq!(relation.slots_end, 22);
        assert_eq!(code.max_locals, 22);
        let insns = code.instructions().unwrap();
        let reads: Vec<String> = insns
            .iter()
            .filter_map(|(_, i)| match i {
                crate::classfile::Insn::GetField(index) => class.pool.member(*index).ok().map(|m| format!("{}.{}", m.owner, m.name)),
                _ => None,
            })
            .collect();
        assert_eq!(reads, vec!["before/fixtures/Bucket.tokens", "before/fixtures/Bucket.lastNanos", "fixtures/Bucket.tokens", "fixtures/Bucket.lastNanos", "fixtures/Bucket.refills"]);
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        assert!(harness.source.contains("before.fixtures.Bucket previous = a; fixtures.Bucket result = b;"), "{}", harness.source);
        assert!(harness.source.contains("(two null records agree, one alone does not)"), "{}", harness.source);
        assert!(harness.source.contains("assert ea == eb && (ea != 0 || (previous.tokens() == result.tokens() && previous.lastNanos() == result.lastNanos() && result.refills() >= 0));"), "{}", harness.source);
        // A result that became a record is related to the value it was.
        let was_long = BeforeMethod { descriptor: "(JJ)J".into(), ret: Type::Long, relation: Some("previous == result.tokens".into()), ..before.clone() };
        let layout = Layout { result: (Some(new.clone()), None), ..flat(&params) };
        let harness = generate("fixtures/Bucket", "credited", &layout, &Type::Object("fixtures/Bucket".into()), None, 8, Some(&was_long)).unwrap();
        assert!(harness.source.contains("long previous = a; fixtures.Bucket result = b;"), "{}", harness.source);
        assert!(harness.source.contains("(a null record does not)"), "{}", harness.source);
        assert!(harness.source.contains("(ea != 0 || (previous == result.tokens()));"), "{}", harness.source);
        let relation = harness.relation.as_ref().expect("relation");
        assert!(relation.previous_components.is_none());
        assert_eq!(relation.result_components.as_ref().unwrap().1, vec![14, 16, 18], "a is a long now, two slots");
        // A component neither record has is unknown.
        let unknown = BeforeMethod { relation: Some("previous.refills == result.refills".into()), ..before.clone() };
        let problem = generate("fixtures/Bucket", "credited", &Layout { result: (Some(new.clone()), Some(old.clone())), ..flat(&params) }, &Type::Object("fixtures/Bucket".into()), None, 8, Some(&unknown)).unwrap_err().to_string();
        assert!(problem.contains("in the result relation: unknown name \"previous\""), "{problem}");
        // The accessor rewriting leaves other names alone.
        assert_eq!(accessor_calls("previous.tokens + previousTokens.x - result.tokens()", "previous", &old), "previous.tokens() + previousTokens.x - result.tokens()");
    }

    // guards: esc-512155c9e7ec4a70a7743bb2d97e3c15
    #[test]
    fn generates_an_equivalence_harness_over_arrays() {
        // VF-216 ret-array. Reject the comparison before emitting the element loop.
        for (descriptor, name) in [("[Lq/Net;", "q.Net[]"), ("[[I", "int[][]"), ("[Ljava/lang/String;", "java.lang.String[]")] {
            let array = Type::parse(descriptor).unwrap();
            let scalar = Layout::plain(&["x".into()], &[Type::Int]);
            let reason = generate("q/M", "price", &scalar, &array, None, 8, None).unwrap_err().to_string();
            assert!(reason.contains(&format!("returns {name}")) && reason.contains("primitive elements"), "{reason}");
            let input = Layout::plain(&["items".into()], &[array]);
            let reason = generate("q/M", "size", &input, &Type::Int, None, 8, None).unwrap_err().to_string();
            assert!(reason.contains(&format!("parameter items has type {name}")), "{reason}");
        }
        let params = params(&["chars".into(), "out".into()], &[Type::Array(Box::new(Type::Char)), Type::Array(Box::new(Type::Byte))]);
        let harness = generate("net/example/Utf8", "encodeInto", &flat(&params), &Type::Int, None, 6, None).unwrap();
        let class = ClassFile::parse(&harness.bytes).unwrap();
        let check = class.method(METHOD, "([C[B)V").expect("check method");
        let code = check.code.as_ref().unwrap();
        // Slots: chars, out, their copies, a, ea, b, eb, the loop index.
        assert_eq!(code.max_locals, 9);
        let insns = code.instructions().unwrap();
        let pcs: std::collections::HashSet<u32> = insns.iter().map(|(pc, _)| *pc).collect();
        for (_, insn) in &insns {
            for t in insn.targets() {
                assert!(pcs.contains(&t), "target {t} is not an instruction");
            }
        }
        // Each copy is as long as its array (arraylength, newarray) and the loops stop at the bound.
        assert!(code.bytes.windows(3).any(|w| w == [0xbe, 0xbc, 5]), "newarray char of the array's length");
        assert!(code.bytes.windows(3).any(|w| w == [0xbe, 0xbc, 8]), "newarray byte of the array's length");
        assert_eq!(code.bytes.windows(2).filter(|w| *w == [0x10, 6]).count(), 6, "bipush 6 in two copying and two comparing loops, and in the sixth exception handler of each version");
        assert!(code.bytes.contains(&0x55) && code.bytes.contains(&0x54), "castore and bastore");
        assert!(harness.source.contains("byte[] out_before = java.util.Arrays.copyOf(out, out.length);"), "{}", harness.source);
        assert!(harness.source.contains("a = before.net.example.Utf8.encodeInto(chars_before, out_before);"), "{}", harness.source);
        assert!(harness.source.contains("assert ea == eb && (ea != 0 || a == b) && java.util.Arrays.equals(chars, chars_before) && java.util.Arrays.equals(out, out_before);"), "{}", harness.source);

        // An array result is compared element by element; a float result allows two NaNs.
        let one = super::params(&["a".into()], &[Type::Array(Box::new(Type::Int))]);
        let returning = generate("net/example/Copies", "prefix", &flat(&one), &Type::Array(Box::new(Type::Int)), Some("\\exists int i; 0 <= i && i < a.length; a[i] < 0"), 8, None).unwrap();
        assert!(returning.source.contains("(ea != 0 || java.util.Arrays.equals(a, b))"), "{}", returning.source);
        assert!(returning.source.contains("if (\\exists int i; 0 <= i && i < a.length; a[i] < 0) { return; }"), "{}", returning.source);
        let class = ClassFile::parse(&returning.bytes).unwrap();
        assert!(class.method(METHOD, "([I)V").unwrap().code.as_ref().unwrap().bytes.contains(&0xc6), "ifnull on the results");
        let scalar = super::params(&["x".into()], &[Type::Float]);
        let floating = generate("net/example/Maths", "f", &flat(&scalar), &Type::Float, None, 8, None).unwrap();
        assert!(floating.source.contains("(ea != 0 || java.lang.Float.floatToIntBits(a) == java.lang.Float.floatToIntBits(b))"), "{}", floating.source);
        let class = ClassFile::parse(&floating.bytes).unwrap();
        let insns = class.method(METHOD, "(F)V").unwrap().code.as_ref().unwrap().instructions().unwrap();
        let conversions = insns.iter().filter(|(_, op)| matches!(op, crate::classfile::Insn::InvokeStatic(i)
            if class.pool.member(*i).unwrap().name == "floatToIntBits"));
        assert_eq!(conversions.count(), 2);

        // The copy, argument comparison and result comparison must all use
        // the array's actual component type, even for a one-element array.
        for (ty, kind, descriptor) in [
            (Type::Float, crate::classfile::ArrayKind::Float, "([F)V"),
            (Type::Double, crate::classfile::ArrayKind::Double, "([D)V"),
        ] {
            let array = Type::Array(Box::new(ty));
            let args = super::params(&["a".into()], std::slice::from_ref(&array));
            let h = generate("app/P", "copy", &flat(&args), &array, None, 1, None).unwrap();
            let class = ClassFile::parse(&h.bytes).unwrap();
            let insns = class.method(METHOD, descriptor).unwrap().code.as_ref().unwrap().instructions().unwrap();
            assert_eq!(insns.iter().filter(|(_, op)| op == &crate::classfile::Insn::ArrayLoad(kind)).count(), 5);
            assert_eq!(insns.iter().filter(|(_, op)| op == &crate::classfile::Insn::ArrayStore(kind)).count(), 1);
        }
        assert!(generate("net/example/Utf8", "encodeInto", &flat(&params), &Type::Int, Some("chars.length"), 6, None).unwrap_err().to_string().contains("boolean"));
    }
}
