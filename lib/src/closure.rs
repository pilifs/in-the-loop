//! Code closure digests (`llm-dlc/loops/foundations-summaries.md`, S1): for a target in a build, a digest of everything
//! its proof reads, kept as parts so that two builds' closures say *which* parts differ.
//!
//! A closure is a map from part ids to the SHA-256 of each part's content:
//!
//! | Part | Content | Why it is read |
//! |---|---|---|
//! | `method pkg/C.m(D)` | access flags, the body's [`shape`](crate::shared) (each instruction with its constant-pool references resolved, the exception table with catch types resolved), the method's and its parameters' annotations, its declared exceptions | every method the target reaches, application classes only |
//! | `class pkg/C` | access flags, superclass chain, every superinterface, the record components, the permitted subclasses, every field with its access, type, `ConstantValue` and annotations, the class's annotations | every application class whose method is reached, whose field is read or written, that is made, cast to or tested, and every application supertype of one |
//! | `dispatch pkg/O.m(D)` | the classes whose method a virtual or interface call of `m(D)` on `O` may run: for each application class that is `O` or a subtype of it, the class that declares the method it resolves to | every `invokevirtual` and `invokeinterface`, on an application owner or a JDK one (an application class can override `Object.equals` or implement `Comparable`) |
//! | `config FILE` | the file's bytes | the application files (`application*.properties`, `application*.yml`, `application*.yaml`, at a resource root or under `config/`), for a closure that touches Spring |
//! | `missing NAME` | nothing | a class or method the closure names that the class path doesn't have: adding it later changes the closure |
//! | `config Class.forName runtime class path` | ordered provider paths and contents, selected multi-release feature and observed class bindings | a reachable call to `Class.forName`, `ClassLoader.loadClass` or reflective member lookup (`Class.getField` / `getDeclaredField` / `getMethod`, `Field.get`) can select a class or member and run its initializer using a computed name |
//! | `config resource lookup runtime class path` | the same ordered deployment and its bytes | a loader can observe resources and their absence without naming a Java method in their provider |
//!
//! Following: from the target, every method a call may run (static and special calls by resolution, virtual and
//! interface calls by every dispatch target, lambda bodies through `LambdaMetafactory`'s handle), and the class
//! initializer of every application class in the closure, since a first use may run it. JDK classes are not
//! followed: the JDK's identity, the tool's models of it and the tool's own binary are their own part of the
//! canonical claim ([`crate::spec::ToolIdentity`]), so a closure only names the JDK methods its bodies call.
//!
//! A closure *touches Spring* when one of its classes, methods, fields or parameters carries an annotation of an
//! `org/springframework/` type, or a body calls or reads a member of an `org/springframework/` class. Configuration
//! reaches code only through Spring's binding (injected values, `Environment` lookups), so a closure that doesn't
//! touch Spring doesn't depend on the application files, and a change to them names only the closures that do.
//!
//! Differences that change no behaviour (a reordered constant pool, a recompile) leave a closure as it was. Some that
//! change none can still change it (an `ldc` that became an `ldc_w` moves every later offset): those are misses,
//! never wrong reuse.

use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use crate::classfile::{BootstrapArg, BootstrapMethod, ClassFile, Insn, MemberRef, Method, MethodDescriptor, MethodHandle, Type};
use crate::classpath::ClassPath;
use crate::digest::sha256_hex;
use crate::Error;

const SPRING: &str = "org/springframework/";

/// JDK classes whose objects hold no reference an application class could be behind, and which no application
/// class extends: a call on one runs no application code except through its arguments.
const JDK_SEALED: &[&str] = &[
    "java/lang/String",
    "java/lang/StringBuilder",
    "java/lang/StringBuffer",
    "java/lang/Integer",
    "java/lang/Long",
    "java/lang/Short",
    "java/lang/Byte",
    "java/lang/Character",
    "java/lang/Boolean",
    "java/lang/Float",
    "java/lang/Double",
    "java/lang/Math",
    "java/lang/StrictMath",
];

/// JDK methods that call no application method even when given an arbitrary reference.
const JDK_INERT: &[(&str, &str, &str)] = &[
    ("java/lang/Object", "<init>", "()V"),
    ("java/lang/Record", "<init>", "()V"),
    ("java/lang/Enum", "<init>", "(Ljava/lang/String;I)V"),
    ("java/lang/Object", "getClass", "()Ljava/lang/Class;"),
    ("java/lang/System", "arraycopy", "(Ljava/lang/Object;ILjava/lang/Object;II)V"),
    ("java/lang/System", "identityHashCode", "(Ljava/lang/Object;)I"),
    ("java/lang/System", "nanoTime", "()J"),
    ("java/lang/System", "currentTimeMillis", "()J"),
    ("java/util/Objects", "requireNonNull", "(Ljava/lang/Object;)Ljava/lang/Object;"),
    ("java/util/Objects", "requireNonNull", "(Ljava/lang/Object;Ljava/lang/String;)Ljava/lang/Object;"),
];

/// Overridable `java/lang/Object` methods a library call may invoke on a reachable object even when no JDK image is
/// attached to the class path.
const OBJECT_CALLBACKS: &[(&str, &str)] = &[
    ("equals", "(Ljava/lang/Object;)Z"),
    ("hashCode", "()I"),
    ("toString", "()Ljava/lang/String;"),
    ("clone", "()Ljava/lang/Object;"),
    ("finalize", "()V"),
];

#[derive(Clone, Copy, PartialEq, Eq)]
enum CallKind {
    Static,
    Special,
    Virtual,
    Interface,
}

fn sealed_type(t: &Type) -> bool {
    match t {
        Type::Object(c) => JDK_SEALED.contains(&c.as_str()),
        Type::Array(e) => sealed_type(e),
        _ => true,
    }
}

/// Whether a call into non-application code is guaranteed not to call back into application code.
fn inert_library_call(cp: &ClassPath, callee: &MemberRef, kind: CallKind, on_self: bool) -> bool {
    let owner = callee.owner.as_str();
    let in_inert = JDK_INERT.contains(&(owner, callee.name.as_str(), callee.descriptor.as_str()));
    if on_self {
        // A superclass constructor or super-call on `this` (e.g. `Throwable.<init>` calling `fillInStackTrace`) can
        // dispatch back into `this`'s overrides unless the method itself is known inert.
        return in_inert;
    }
    if in_inert {
        return true;
    }
    let sealed = JDK_SEALED.contains(&owner);
    if kind == CallKind::Virtual && (sealed || owner.starts_with('[')) && callee.name == "equals" && callee.descriptor == "(Ljava/lang/Object;)Z" {
        return true;
    }
    if owner == "java/lang/String"
        && callee.descriptor.contains("Ljava/lang/String;")
        && (callee.name == "getBytes" || (callee.name == "<init>" && callee.descriptor.starts_with("([B")))
    {
        return false; // charset lookup by name can invoke an application CharsetProvider
    }
    let Ok(descriptor) = MethodDescriptor::parse(&callee.descriptor) else { return false };
    if !descriptor.params.iter().all(sealed_type) {
        return false;
    }
    match kind {
        CallKind::Interface => false,
        CallKind::Virtual => sealed || owner.starts_with('['),
        CallKind::Special if callee.name != "<init>" => false,
        CallKind::Special => {
            sealed || ((owner.starts_with("java/lang/") || owner.starts_with("java/util/")) && cp.is_subtype(owner, "java/lang/Throwable"))
        }
        CallKind::Static => sealed || owner == "java/util/Arrays",
    }
}

/// A target's closure in one build: each part's digest, by part id.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Closure {
    /// The target, `pkg/C.m(D)`.
    pub root: String,
    pub parts: BTreeMap<String, String>,
}

/// What kind of part an id names.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum PartKind {
    Method,
    Class,
    Dispatch,
    Config,
    Missing,
}

impl PartKind {
    pub fn of(id: &str) -> PartKind {
        match id.split_once(' ').map(|(k, _)| k) {
            Some("method") => PartKind::Method,
            Some("class") => PartKind::Class,
            Some("dispatch") => PartKind::Dispatch,
            Some("config") => PartKind::Config,
            _ => PartKind::Missing,
        }
    }
}

/// How a part differs between two closures.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case", tag = "change")]
pub enum PartChange {
    /// In the second closure only.
    Added { part: String },
    /// In the first closure only.
    Removed { part: String },
    Changed { part: String },
}

impl PartChange {
    pub fn part(&self) -> &str {
        match self {
            PartChange::Added { part } | PartChange::Removed { part } | PartChange::Changed { part } => part,
        }
    }
}

impl Closure {
    /// The digest of the whole closure: equal exactly when every part is.
    pub fn digest(&self) -> String {
        let mut text = format!("closure {}\n", self.root);
        for (id, digest) in &self.parts {
            text.push_str(&format!("{id}\t{digest}\n"));
        }
        sha256_hex(text.as_bytes())
    }

    /// The parts that differ from `self` to `other`, in part order. Empty exactly when the digests agree and the roots
    /// are the same.
    pub fn changes(&self, other: &Closure) -> Vec<PartChange> {
        let mut out = Vec::new();
        for (id, digest) in &self.parts {
            match other.parts.get(id) {
                None => out.push(PartChange::Removed { part: id.clone() }),
                Some(d) if d != digest => out.push(PartChange::Changed { part: id.clone() }),
                Some(_) => {}
            }
        }
        for id in other.parts.keys() {
            if !self.parts.contains_key(id) {
                out.push(PartChange::Added { part: id.clone() });
            }
        }
        out.sort();
        out
    }
}

/// The application files a closure that touches Spring depends on, read once per build.
#[derive(Debug, Clone, Default)]
pub struct Configuration {
    /// Each file as the contract names it (`application.yaml`, `config/application-prod.properties`), with its digest.
    files: BTreeMap<String, String>,
}

impl Configuration {
    /// The application files under the resource roots, as [`crate::config::read_files`] finds them, and those at
    /// the root of the class path (`application.properties` in a build's output, say).
    pub fn read(cp: &ClassPath, resource_dirs: &[PathBuf]) -> Result<Configuration, Error> {
        let mut files = BTreeMap::new();
        for dir in resource_dirs {
            for sub in ["", "config"] {
                let folder = if sub.is_empty() { dir.clone() } else { dir.join(sub) };
                let Ok(entries) = std::fs::read_dir(&folder) else { continue };
                for entry in entries.filter_map(|e| e.ok()) {
                    let name = entry.file_name().to_string_lossy().into_owned();
                    if !is_application_file(&name) {
                        continue;
                    }
                    let path = folder.join(&name);
                    let bytes = std::fs::read(&path).map_err(|e| Error::new(format!("cannot read {}: {e}", path.display())))?;
                    let display = if sub.is_empty() { name } else { format!("{sub}/{name}") };
                    files.insert(format!("{}:{display}", dir.display()), sha256_hex(&bytes));
                }
            }
        }
        for sub in ["", "config/"] {
            for ext in ["properties", "yml", "yaml"] {
                let name = format!("{sub}application.{ext}");
                for (entry, bytes) in cp.resources(&name)? {
                    files.insert(format!("{entry}:{name}"), sha256_hex(&bytes));
                }
            }
        }
        Ok(Configuration { files })
    }

    /// No application files: for a build that has none, or a check that reads none.
    pub fn none() -> Configuration {
        Configuration::default()
    }

    /// A configuration of named files with their contents, for tests and for callers that read the files themselves.
    pub fn of(files: &[(&str, &[u8])]) -> Configuration {
        Configuration { files: files.iter().map(|(n, b)| (n.to_string(), sha256_hex(b))).collect() }
    }
}

fn is_application_file(name: &str) -> bool {
    let Some((stem, ext)) = name.rsplit_once('.') else { return false };
    matches!(ext, "yaml" | "yml" | "properties") && (stem == "application" || stem.starts_with("application-"))
}

/// The closure of `root` (`pkg/C`, `m`, its descriptor) in the build `cp` is, with the build's application files.
pub fn closure(cp: &ClassPath, root: &MemberRef, configuration: &Configuration) -> Closure {
    Walk::new(cp).run(root, configuration)
}

/// The closures of several targets in one build, sharing the work of enumerating its classes.
pub fn closures(cp: &ClassPath, roots: &[MemberRef], configuration: &Configuration) -> Vec<Closure> {
    let mut walk = Walk::new(cp);
    roots.iter().map(|r| walk.run(r, configuration)).collect()
}

/// The digest a canonical claim gives one version's code ([`crate::spec::VersionDigests`]): `sha256:` and the digest
/// of each root's closure, by root, in root order. The roots are the method compared and every constructor or factory
/// its inputs are made with, so that a change to how an input is made changes the claim.
pub fn version_digest(cp: &ClassPath, roots: &[MemberRef], configuration: &Configuration) -> String {
    digest_of_version(&closures(cp, roots, configuration))
}

const LOOKUP_INPUT: &str = "config Class.forName runtime class path";
const UNBOUND_LOOKUP: &str = "config unreadable Class.forName runtime class path";
const RESOURCE_LOOKUP: &str = "config resource lookup runtime class path";
const UNBOUND_RESOURCE: &str = "config unreadable resource lookup runtime class path";

pub(crate) fn unbound_lookup(closures: &[Closure]) -> bool {
    closures.iter().any(|c| c.parts.contains_key(UNBOUND_LOOKUP) || c.parts.contains_key(UNBOUND_RESOURCE))
}

pub(crate) fn cache_version_digest(cp: &ClassPath, roots: &[MemberRef], config: &Configuration) -> Result<String, Error> {
    let graph = closures(cp, roots, config);
    if unbound_lookup(&graph) {
        return Err(Error::new("the runtime class path of a class or resource lookup could not be bound"));
    }
    Ok(digest_of_version(&graph))
}

/// [`version_digest`] of closures already computed, one per root in root order.
pub fn digest_of_version(closures: &[Closure]) -> String {
    let mut text = String::from("version\n");
    for c in closures {
        text.push_str(&format!("{}\t{}\n", c.root, c.digest()));
    }
    format!("sha256:{}", sha256_hex(text.as_bytes()))
}

/// `pkg/C.m(D)`, the id a closure gives a method.
pub fn method_id(m: &MemberRef) -> String {
    format!("{}.{}{}", m.owner, m.name, m.descriptor)
}

struct Walk<'a> {
    cp: &'a ClassPath,
    /// Every application class of the build, by name: dispatch targets are looked for among them.
    subtypes: Option<BTreeMap<String, Vec<String>>>,
    lookup: Option<(&'static str, String)>,
}

impl<'a> Walk<'a> {
    fn new(cp: &'a ClassPath) -> Walk<'a> {
        Walk { cp, subtypes: None, lookup: None }
    }

    /// Build the inverse transitive hierarchy once, even for owners which
    /// have no concrete descendants. The root declaration is checked separately.
    fn implementations(&mut self, owner: &str) -> &[String] {
        let cp = self.cp;
        self.subtypes.get_or_insert_with(|| {
            let mut by_type = BTreeMap::<String, Vec<String>>::new();
            if let Ok(classes) = cp.application_classes_shared() {
                for (name, class) in classes.iter() {
                    if class.is_interface() || class.is_abstract() { continue; }
                    for sup in cp.supertypes(name).iter().filter(|s| *s != name) {
                        by_type.entry(sup.clone()).or_default().push(name.clone());
                    }
                }
            }
            by_type
        }).get(owner).map_or(&[], Vec::as_slice)
    }

    fn bind_lookup(&mut self, parts: &mut BTreeMap<String, String>, callee: &MemberRef) {
        let on_loader = callee.owner == "java/lang/ClassLoader" || self.cp.is_subtype(&callee.owner, "java/lang/ClassLoader");
        let resource = (callee.owner == "java/lang/Class" || on_loader)
            && matches!(callee.name.as_str(), "getResource" | "getResources" | "getResourceAsStream" | "resources");
        let dynamic_lookup = (callee.owner == "java/lang/Class"
            && matches!(
                callee.name.as_str(),
                "forName"
                    | "newInstance"
                    | "getField"
                    | "getDeclaredField"
                    | "getFields"
                    | "getDeclaredFields"
                    | "getMethod"
                    | "getDeclaredMethod"
                    | "getMethods"
                    | "getDeclaredMethods"
                    | "getConstructor"
                    | "getDeclaredConstructor"
                    | "getConstructors"
                    | "getDeclaredConstructors"
                    | "getAnnotation"
                    | "getAnnotations"
                    | "getDeclaredAnnotation"
                    | "getDeclaredAnnotations"
            ))
            || (on_loader && callee.name == "loadClass")
            || (callee.owner == "java/lang/reflect/Field"
                && matches!(
                    callee.name.as_str(),
                    "get"
                        | "getBoolean"
                        | "getByte"
                        | "getChar"
                        | "getShort"
                        | "getInt"
                        | "getLong"
                        | "getFloat"
                        | "getDouble"
                        | "set"
                        | "setBoolean"
                        | "setByte"
                        | "setChar"
                        | "setShort"
                        | "setInt"
                        | "setLong"
                        | "setFloat"
                        | "setDouble"
                ))
            || (callee.owner == "java/lang/reflect/Method" && callee.name == "invoke")
            || (callee.owner == "java/lang/reflect/Constructor" && callee.name == "newInstance")
            || (callee.owner == "java/lang/invoke/MethodHandle"
                && matches!(callee.name.as_str(), "invoke" | "invokeExact" | "invokeWithArguments"))
            || (callee.owner == "java/lang/invoke/MethodHandles$Lookup"
                && (callee.name.starts_with("find") || callee.name.starts_with("unreflect")))
            || (callee.owner == "java/util/ServiceLoader" && callee.name.starts_with("load"));
        if !resource && !dynamic_lookup {
            return;
        }
        if callee.owner == "java/lang/Class" && callee.name == "forName"
            && callee.descriptor == "(Ljava/lang/String;ZLjava/lang/ClassLoader;)Ljava/lang/Class;" {
            let image = self.cp.jdk().and_then(|jdk| jdk.bootstrap_lookup_index());
            parts.insert("config bootstrap Class.forName image index".into(), image.unwrap_or("unqualified").into());
        }
        let (key, digest) = self.lookup.get_or_insert_with(|| match self.cp.lookup_digest() {
            Ok(digest) => (LOOKUP_INPUT, digest),
            Err(error) => (UNBOUND_LOOKUP, sha256_hex(error.to_string().as_bytes())),
        });
        let key = if !resource { *key } else if *key == UNBOUND_LOOKUP { UNBOUND_RESOURCE } else { RESOURCE_LOOKUP };
        parts.insert(key.into(), digest.clone());
    }

    fn note_type(
        &mut self,
        ty: &Type,
        external_origin: bool,
        cand_work: &mut VecDeque<String>,
        spring: &mut bool,
        open_external_carrier: &mut bool,
    ) {
        let mut inner = ty;
        while let Type::Array(elem) = inner {
            inner = elem;
        }
        let Type::Object(c) = inner else { return };
        *spring |= c.starts_with(SPRING);
        if self.cp.is_application(c) {
            cand_work.push_back(c.clone());
            for sub in self.implementations(c).to_vec() {
                cand_work.push_back(sub);
            }
        } else if !self.cp.exists(c) {
            if external_origin {
                *open_external_carrier = true;
            }
        } else {
            if c != "java/lang/Object" {
                for sub in self.implementations(c).to_vec() {
                    cand_work.push_back(sub);
                }
            }
            if external_origin && !JDK_SEALED.contains(&c.as_str()) {
                *open_external_carrier = true;
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn follow_direct_call(
        &mut self,
        kind: CallKind,
        callee: &MemberRef,
        on_self: bool,
        parts: &mut BTreeMap<String, String>,
        class_work: &mut VecDeque<String>,
        work: &mut VecDeque<MemberRef>,
        spring: &mut bool,
        non_inert_library_call: &mut bool,
    ) {
        self.bind_lookup(parts, callee);
        *spring |= callee.owner.starts_with(SPRING);
        if self.cp.is_application(&callee.owner) {
            class_work.push_back(callee.owner.clone());
            work.push_back(callee.clone());
            if let Some((declaring, _)) = self.cp.find_method(&callee.owner, &callee.name, &callee.descriptor) {
                if !self.cp.is_application(&declaring.name) {
                    let resolved = MemberRef::new(&declaring.name, &callee.name, &callee.descriptor);
                    self.bind_lookup(parts, &resolved);
                    *spring |= declaring.name.starts_with(SPRING);
                    let super_on_self = kind == CallKind::Special && (on_self || callee.name != "<init>");
                    if !inert_library_call(self.cp, &resolved, kind, super_on_self) {
                        *non_inert_library_call = true;
                    }
                }
            }
        } else if !self.cp.exists(&callee.owner) {
            parts.insert(format!("missing {}", method_id(callee)), sha256_hex(b"missing"));
            *non_inert_library_call = true;
        } else if !inert_library_call(self.cp, callee, kind, on_self) {
            *non_inert_library_call = true;
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn follow_virtual_dispatch(
        &mut self,
        kind: CallKind,
        callee: &MemberRef,
        parts: &mut BTreeMap<String, String>,
        class_work: &mut VecDeque<String>,
        work: &mut VecDeque<MemberRef>,
        spring: &mut bool,
        non_inert_library_call: &mut bool,
    ) {
        self.bind_lookup(parts, callee);
        *spring |= callee.owner.starts_with(SPRING);
        if callee.owner.starts_with('[') {
            return; // an array's Object/Cloneable methods run no application code
        }
        if self.cp.is_application(&callee.owner) {
            class_work.push_back(callee.owner.clone());
        } else if !self.cp.exists(&callee.owner) {
            parts.insert(format!("missing {}", method_id(callee)), sha256_hex(b"missing"));
            *non_inert_library_call = true;
        }

        let mut candidates = Vec::with_capacity(1);
        candidates.push(callee.owner.clone());
        candidates.extend(self.implementations(&callee.owner).iter().cloned());

        let mut targets = BTreeSet::new();
        let mut non_app_callees = Vec::new();
        if !self.cp.is_application(&callee.owner) {
            non_app_callees.push(callee.clone());
        }
        for owner in &candidates {
            match self.cp.find_method(owner, &callee.name, &callee.descriptor) {
                Some((declaring, m)) => {
                    if !m.is_abstract() {
                        if self.cp.is_application(&declaring.name) {
                            targets.insert(declaring.name.clone());
                        } else {
                            non_app_callees.push(MemberRef::new(&declaring.name, &callee.name, &callee.descriptor));
                        }
                    }
                }
                None => {
                    if self.cp.is_application(owner) && !self.cp.loads(owner) {
                        *non_inert_library_call = true;
                    }
                }
            }
        }

        let text = targets.iter().map(|t| format!("{t}\n")).collect::<String>();
        parts.insert(format!("dispatch {}", method_id(callee)), sha256_hex(text.as_bytes()));
        for t in targets {
            class_work.push_back(t.clone());
            work.push_back(MemberRef::new(&t, &callee.name, &callee.descriptor));
        }
        for nac in non_app_callees {
            self.bind_lookup(parts, &nac);
            *spring |= nac.owner.starts_with(SPRING);
            let nac_kind = if kind == CallKind::Interface && nac.owner == callee.owner {
                CallKind::Interface
            } else {
                CallKind::Virtual
            };
            if !inert_library_call(self.cp, &nac, nac_kind, false) {
                *non_inert_library_call = true;
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn follow_handle(
        &mut self,
        handle: &MethodHandle,
        parts: &mut BTreeMap<String, String>,
        class_work: &mut VecDeque<String>,
        cand_work: &mut VecDeque<String>,
        work: &mut VecDeque<MemberRef>,
        spring: &mut bool,
        non_inert_library_call: &mut bool,
        open_external_carrier: &mut bool,
    ) {
        match handle.kind {
            1..=4 => {
                *spring |= handle.member.owner.starts_with(SPRING);
                if self.cp.is_application(&handle.member.owner) {
                    class_work.push_back(handle.member.owner.clone());
                    if let Some(decl) = self.cp.resolve_field(&handle.member.owner, &handle.member.name, &handle.member.descriptor) {
                        if self.cp.is_application(&decl) {
                            class_work.push_back(decl);
                        }
                    }
                }
                if let Ok(ft) = Type::parse(&handle.member.descriptor) {
                    let ext = !self.cp.is_application(&handle.member.owner);
                    self.note_type(&ft, ext, cand_work, spring, open_external_carrier);
                }
            }
            5 => self.follow_virtual_dispatch(CallKind::Virtual, &handle.member, parts, class_work, work, spring, non_inert_library_call),
            6 => self.follow_direct_call(CallKind::Static, &handle.member, false, parts, class_work, work, spring, non_inert_library_call),
            7 | 8 => self.follow_direct_call(CallKind::Special, &handle.member, false, parts, class_work, work, spring, non_inert_library_call),
            9 => self.follow_virtual_dispatch(CallKind::Interface, &handle.member, parts, class_work, work, spring, non_inert_library_call),
            _ => {
                *non_inert_library_call = true;
                *open_external_carrier = true;
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn follow_bootstrap_arg(
        &mut self,
        arg: &BootstrapArg,
        bootstraps: &[BootstrapMethod],
        seen_bootstraps: &mut BTreeSet<u16>,
        parts: &mut BTreeMap<String, String>,
        class_work: &mut VecDeque<String>,
        cand_work: &mut VecDeque<String>,
        work: &mut VecDeque<MemberRef>,
        spring: &mut bool,
        non_inert_library_call: &mut bool,
        open_external_carrier: &mut bool,
    ) {
        match arg {
            BootstrapArg::Class(name) => {
                let element = name.trim_start_matches('[');
                let element = element.strip_prefix('L').and_then(|e| e.strip_suffix(';')).unwrap_or(element);
                *spring |= element.starts_with(SPRING);
                if self.cp.is_application(element) || !self.cp.exists(element) {
                    class_work.push_back(element.to_string());
                }
            }
            BootstrapArg::MethodHandle(handle) => {
                self.follow_handle(handle, parts, class_work, cand_work, work, spring, non_inert_library_call, open_external_carrier);
            }
            BootstrapArg::MethodType(desc) => {
                if let Ok(md) = MethodDescriptor::parse(desc) {
                    for p in &md.params {
                        self.note_type(p, false, cand_work, spring, open_external_carrier);
                    }
                    self.note_type(&md.ret, false, cand_work, spring, open_external_carrier);
                }
            }
            BootstrapArg::Dynamic { bootstrap_method_attr_index, descriptor, .. } => {
                if let Ok(ty) = Type::parse(descriptor) {
                    self.note_type(&ty, false, cand_work, spring, open_external_carrier);
                }
                if seen_bootstraps.insert(*bootstrap_method_attr_index) {
                    if let Some(bsm) = bootstraps.get(*bootstrap_method_attr_index as usize) {
                        self.follow_handle(&bsm.method, parts, class_work, cand_work, work, spring, non_inert_library_call, open_external_carrier);
                        for sub_arg in &bsm.args {
                            self.follow_bootstrap_arg(
                                sub_arg,
                                bootstraps,
                                seen_bootstraps,
                                parts,
                                class_work,
                                cand_work,
                                work,
                                spring,
                                non_inert_library_call,
                                open_external_carrier,
                            );
                        }
                        let owner = bsm.method.member.owner.as_str();
                        if self.cp.is_application(owner) || owner != "java/lang/invoke/ConstantBootstraps" {
                            *non_inert_library_call = true;
                        }
                    } else {
                        *non_inert_library_call = true;
                    }
                }
            }
            _ => {}
        }
    }

    /// Enqueues every concrete application method on `class_name` (including ones inherited from an application
    /// superclass or default interface) that implements or overrides a method of any non-application supertype of
    /// `class_name`. When a non-application supertype's class file cannot be loaded, marks it missing and conservatively
    /// includes all non-private instance methods of `class_name` and its application supertypes.
    fn enqueue_library_callbacks(
        &mut self,
        class_name: &str,
        parts: &mut BTreeMap<String, String>,
        class_work: &mut VecDeque<String>,
        work: &mut VecDeque<MemberRef>,
    ) {
        let sups = self.cp.supertypes(class_name);
        let mut sigs: BTreeSet<(String, String)> = OBJECT_CALLBACKS.iter().map(|(n, d)| ((*n).into(), (*d).into())).collect();
        let mut unknown_external_super = false;
        let mut sorted_sups: Vec<String> = sups.iter().cloned().collect();
        sorted_sups.sort();
        for sup in &sorted_sups {
            if sup == class_name || sup == "java/lang/Object" || self.cp.is_application(sup) {
                continue;
            }
            match self.cp.load(sup) {
                Ok(Some(loaded)) => {
                    for m in &loaded.class.methods {
                        if !m.is_static() && !m.is_private() && m.name != "<init>" && m.name != "<clinit>" {
                            sigs.insert((m.name.clone(), m.descriptor.clone()));
                        }
                    }
                }
                Ok(None) | Err(_) => {
                    parts.insert(format!("missing {sup}"), sha256_hex(b"missing"));
                    unknown_external_super = true;
                }
            }
        }
        for (name, descriptor) in sigs {
            if let Some((declaring, m)) = self.cp.find_method(class_name, &name, &descriptor) {
                if !m.is_abstract() && self.cp.is_application(&declaring.name) {
                    class_work.push_back(declaring.name.clone());
                    work.push_back(MemberRef::new(&declaring.name, &name, &descriptor));
                }
            }
        }
        if unknown_external_super {
            for sup in sorted_sups.into_iter().filter(|s| self.cp.is_application(s)) {
                if let Ok(Some(cf)) = self.cp.application(&sup) {
                    for m in &cf.methods {
                        if !m.is_static() && !m.is_private() && !m.is_abstract() && m.name != "<init>" && m.name != "<clinit>" {
                            class_work.push_back(cf.name.clone());
                            work.push_back(MemberRef::new(&cf.name, &m.name, &m.descriptor));
                        }
                    }
                }
            }
        }
    }

    fn run(&mut self, root: &MemberRef, configuration: &Configuration) -> Closure {
        let cp = self.cp;
        let mut parts: BTreeMap<String, String> = BTreeMap::new();
        let mut spring = false;
        let mut non_inert_library_call = false;
        let mut open_external_carrier = false;
        let mut all_app_classes_queued = false;
        let mut seen_methods: BTreeSet<MemberRef> = BTreeSet::new();
        let mut seen_classes: BTreeSet<String> = BTreeSet::new();
        let mut callback_candidates: BTreeSet<String> = BTreeSet::new();
        let mut callback_checked_classes: BTreeSet<String> = BTreeSet::new();
        let mut work: VecDeque<MemberRef> = VecDeque::from([root.clone()]);
        let mut class_work: VecDeque<String> = VecDeque::new();
        let mut cand_work: VecDeque<String> = VecDeque::new();
        if let Ok(root_desc) = MethodDescriptor::parse(&root.descriptor) {
            for p in &root_desc.params {
                self.note_type(p, true, &mut cand_work, &mut spring, &mut open_external_carrier);
            }
            self.note_type(&root_desc.ret, false, &mut cand_work, &mut spring, &mut open_external_carrier);
        } else {
            open_external_carrier = true;
        }
        loop {
            // Classes first: each brings its supertypes and initializer into the closure, and its fields into callback
            // candidates.
            while let Some(name) = class_work.pop_front() {
                if !seen_classes.insert(name.clone()) {
                    continue;
                }
                cand_work.push_back(name.clone());
                let Ok(Some(class)) = cp.application(&name) else {
                    parts.insert(format!("missing {name}"), sha256_hex(b"missing"));
                    continue;
                };
                let (text, touches) = class_content(cp, &class);
                spring |= touches;
                parts.insert(format!("class {name}"), sha256_hex(text.as_bytes()));
                for sup in class.super_class.iter().chain(class.interfaces.iter()) {
                    if cp.is_application(sup) {
                        class_work.push_back(sup.clone());
                    }
                }
                if class.is_enum() || class.is_sealed() {
                    for sub in self.implementations(&name).to_vec() {
                        cand_work.push_back(sub);
                    }
                }
                for field in &class.fields {
                    if let Ok(ft) = Type::parse(&field.descriptor) {
                        self.note_type(&ft, true, &mut cand_work, &mut spring, &mut open_external_carrier);
                    } else {
                        open_external_carrier = true;
                    }
                }
                if class.method("<clinit>", "()V").is_some() {
                    work.push_back(MemberRef::new(&name, "<clinit>", "()V"));
                }
            }
            while let Some(cand) = cand_work.pop_front() {
                if !callback_candidates.insert(cand.clone()) {
                    continue;
                }
                for sub in self.implementations(&cand).to_vec() {
                    if !callback_candidates.contains(&sub) {
                        cand_work.push_back(sub);
                    }
                }
                if let Ok(Some(cf)) = cp.application(&cand) {
                    for sup in cf.super_class.iter().chain(cf.interfaces.iter()) {
                        if cp.is_application(sup) && !callback_candidates.contains(sup) {
                            cand_work.push_back(sup.clone());
                        }
                    }
                    for field in &cf.fields {
                        if let Ok(ft) = Type::parse(&field.descriptor) {
                            self.note_type(&ft, true, &mut cand_work, &mut spring, &mut open_external_carrier);
                        } else {
                            open_external_carrier = true;
                        }
                    }
                }
            }
            if let Some(reference) = work.pop_front() {
                if !seen_methods.insert(reference.clone()) {
                    continue;
                }
                let Some((class, method)) = cp.find_method(&reference.owner, &reference.name, &reference.descriptor) else {
                    if cp.is_application(&reference.owner) || reference == *root {
                        parts.insert(format!("missing {}", method_id(&reference)), sha256_hex(b"missing"));
                        non_inert_library_call = true;
                    }
                    continue;
                };
                if !cp.is_application(&class.name) {
                    continue; // the JDK and the tool's models are the canonical claim's tools
                }
                class_work.push_back(class.name.clone());
                let declared = MemberRef::new(&class.name, &reference.name, &reference.descriptor);
                if declared != reference {
                    // Resolved through a superclass: the resolution is part of the closure, as the method it found.
                    seen_methods.insert(declared.clone());
                }
                let (text, touches) = method_content(&class, &method);
                spring |= touches;
                parts.insert(format!("method {}", method_id(&declared)), sha256_hex(text.as_bytes()));
                if let Ok(desc) = method.parsed_descriptor() {
                    let bodyless = method.code.is_none();
                    for p in &desc.params {
                        self.note_type(p, false, &mut cand_work, &mut spring, &mut open_external_carrier);
                    }
                    self.note_type(&desc.ret, bodyless, &mut cand_work, &mut spring, &mut open_external_carrier);
                } else {
                    open_external_carrier = true;
                }
                if method.is_native() {
                    non_inert_library_call = true;
                    open_external_carrier = true;
                }
                let Some(code) = &method.code else { continue };
                for handler in &code.exception_table {
                    if let Some(caught) = &handler.catch_type {
                        spring |= caught.starts_with(SPRING);
                        if cp.is_application(caught) || !cp.exists(caught) {
                            class_work.push_back(caught.clone());
                        }
                    }
                }
                let Ok(insns) = code.instructions() else {
                    non_inert_library_call = true;
                    open_external_carrier = true;
                    continue;
                };
                let bootstraps = class.bootstrap_methods().unwrap_or_default();
                let mut seen_bootstraps: BTreeSet<u16> = BTreeSet::new();
                for (_, insn) in insns {
                    match insn {
                        Insn::GetStatic(i) | Insn::PutStatic(i) | Insn::GetField(i) | Insn::PutField(i) => {
                            if let Ok(field) = class.pool.member(i) {
                                spring |= field.owner.starts_with(SPRING);
                                if cp.is_application(&field.owner) {
                                    class_work.push_back(field.owner.clone());
                                    if let Some(decl) = cp.resolve_field(&field.owner, &field.name, &field.descriptor) {
                                        if cp.is_application(&decl) {
                                            class_work.push_back(decl);
                                        }
                                    }
                                }
                                if let Ok(ft) = Type::parse(&field.descriptor) {
                                    self.note_type(&ft, !cp.is_application(&field.owner), &mut cand_work, &mut spring, &mut open_external_carrier);
                                }
                            }
                        }
                        Insn::InvokeStatic(i) | Insn::InvokeSpecial(i) => {
                            let Ok(callee) = class.pool.member(i) else { continue };
                            let kind = if matches!(insn, Insn::InvokeStatic(_)) { CallKind::Static } else { CallKind::Special };
                            let on_self = matches!(insn, Insn::InvokeSpecial(_))
                                && callee.name == "<init>"
                                && method.name == "<init>"
                                && class.super_class.as_deref() == Some(callee.owner.as_str())
                                && cp.is_application(&class.name);
                            self.follow_direct_call(
                                kind,
                                &callee,
                                on_self,
                                &mut parts,
                                &mut class_work,
                                &mut work,
                                &mut spring,
                                &mut non_inert_library_call,
                            );
                        }
                        Insn::InvokeVirtual(i) | Insn::InvokeInterface(i) => {
                            let Ok(callee) = class.pool.member(i) else { continue };
                            let kind = if matches!(insn, Insn::InvokeInterface(_)) { CallKind::Interface } else { CallKind::Virtual };
                            self.follow_virtual_dispatch(
                                kind,
                                &callee,
                                &mut parts,
                                &mut class_work,
                                &mut work,
                                &mut spring,
                                &mut non_inert_library_call,
                            );
                        }
                        Insn::InvokeDynamic(i) => {
                            let Ok((bootstrap_index, _, indy_desc)) = class.pool.invoke_dynamic(i) else {
                                non_inert_library_call = true;
                                continue;
                            };
                            let parsed_indy = MethodDescriptor::parse(indy_desc).ok();
                            if let Some(d) = &parsed_indy {
                                for p in &d.params {
                                    self.note_type(p, false, &mut cand_work, &mut spring, &mut open_external_carrier);
                                }
                                self.note_type(&d.ret, false, &mut cand_work, &mut spring, &mut open_external_carrier);
                            } else {
                                non_inert_library_call = true;
                            }
                            let Some(bootstrap) = bootstraps.get(bootstrap_index as usize) else {
                                non_inert_library_call = true;
                                continue;
                            };
                            for arg in &bootstrap.args {
                                self.follow_bootstrap_arg(
                                    arg,
                                    &bootstraps,
                                    &mut seen_bootstraps,
                                    &mut parts,
                                    &mut class_work,
                                    &mut cand_work,
                                    &mut work,
                                    &mut spring,
                                    &mut non_inert_library_call,
                                    &mut open_external_carrier,
                                );
                            }
                            match bootstrap.method.member.owner.as_str() {
                                "java/lang/invoke/LambdaMetafactory" => {
                                    if !bootstrap.args.iter().any(|a| matches!(a, BootstrapArg::MethodHandle(_))) {
                                        non_inert_library_call = true;
                                    }
                                }
                                "java/lang/invoke/StringConcatFactory" => {
                                    if !parsed_indy.as_ref().is_some_and(|d| d.params.iter().all(sealed_type)) {
                                        non_inert_library_call = true;
                                    }
                                }
                                "java/lang/runtime/ObjectMethods" => {
                                    let handles_sealed = !bootstrap.args.is_empty()
                                        && bootstrap.args.iter().all(|a| match a {
                                            BootstrapArg::MethodHandle(h) if (1..=4).contains(&h.kind) => {
                                                Type::parse(&h.member.descriptor).is_ok_and(|t| sealed_type(&t))
                                            }
                                            BootstrapArg::MethodHandle(h) => {
                                                MethodDescriptor::parse(&h.member.descriptor).is_ok_and(|d| sealed_type(&d.ret))
                                            }
                                            _ => true,
                                        });
                                    if !handles_sealed {
                                        non_inert_library_call = true;
                                    }
                                }
                                owner => {
                                    self.follow_handle(
                                        &bootstrap.method,
                                        &mut parts,
                                        &mut class_work,
                                        &mut cand_work,
                                        &mut work,
                                        &mut spring,
                                        &mut non_inert_library_call,
                                        &mut open_external_carrier,
                                    );
                                    if !(owner == "java/lang/runtime/SwitchBootstraps"
                                        && matches!(bootstrap.method.member.name.as_str(), "typeSwitch" | "enumSwitch")
                                        && parsed_indy.as_ref().is_some_and(|d| d.params.iter().all(sealed_type)))
                                    {
                                        non_inert_library_call = true;
                                    }
                                }
                            }
                        }
                        Insn::New(i) | Insn::ANewArray(i) | Insn::CheckCast(i) | Insn::InstanceOf(i) | Insn::MultiANewArray(i, _) => {
                            if let Ok(name) = class.pool.class_name(i) {
                                let element = name.trim_start_matches('[');
                                let element = element.strip_prefix('L').and_then(|e| e.strip_suffix(';')).unwrap_or(element);
                                spring |= element.starts_with(SPRING);
                                if cp.is_application(element) || !cp.exists(element) {
                                    class_work.push_back(element.to_string());
                                }
                            }
                        }
                        Insn::Ldc(i) => {
                            if let Ok(arg) = class.pool.loadable(i) {
                                self.follow_bootstrap_arg(
                                    &arg,
                                    &bootstraps,
                                    &mut seen_bootstraps,
                                    &mut parts,
                                    &mut class_work,
                                    &mut cand_work,
                                    &mut work,
                                    &mut spring,
                                    &mut non_inert_library_call,
                                    &mut open_external_carrier,
                                );
                            }
                        }
                        _ => {}
                    }
                }
                continue;
            }
            if non_inert_library_call {
                if open_external_carrier && !all_app_classes_queued {
                    all_app_classes_queued = true;
                    match cp.application_classes_shared() {
                        Ok(all) => {
                            for name in all.keys() {
                                if !callback_candidates.contains(name) {
                                    cand_work.push_back(name.clone());
                                }
                            }
                        }
                        Err(error) => {
                            parts.insert(UNBOUND_LOOKUP.into(), sha256_hex(error.to_string().as_bytes()));
                        }
                    }
                    if !cand_work.is_empty() {
                        continue;
                    }
                }
                let pending: Vec<String> = callback_candidates
                    .iter()
                    .filter(|c| !callback_checked_classes.contains(*c))
                    .cloned()
                    .collect();
                if !pending.is_empty() {
                    for c in pending {
                        callback_checked_classes.insert(c.clone());
                        self.enqueue_library_callbacks(&c, &mut parts, &mut class_work, &mut work);
                    }
                    if !class_work.is_empty() || !cand_work.is_empty() || !work.is_empty() {
                        continue;
                    }
                }
            }
            break;
        }
        if spring {
            for (file, digest) in &configuration.files {
                parts.insert(format!("config {file}"), digest.clone());
            }
        }
        Closure { root: method_id(root), parts }
    }
}

fn class_content(cp: &ClassPath, class: &ClassFile) -> (String, bool) {
    let mut text = format!("access {:#06x}\n", class.access);
    let mut spring = false;
    text.push_str(&format!("super {:?}\n", cp.superclasses(&class.name)));
    let mut interfaces = cp.all_interfaces(&class.name);
    interfaces.sort();
    text.push_str(&format!("interfaces {interfaces:?}\n"));
    if let Ok(components) = class.record_components() {
        for c in components {
            text.push_str(&format!("component {} {}\n", c.name, c.descriptor));
        }
    }
    if let Ok(permitted) = class.permitted_subclasses() {
        text.push_str(&format!("permits {permitted:?}\n"));
    }
    if let Ok(annotations) = class.annotations() {
        spring |= annotations.iter().any(|a| a.type_name.starts_with(SPRING));
        text.push_str(&format!("annotations {annotations:?}\n"));
    }
    for field in &class.fields {
        let constant = field.attributes.iter().find(|a| a.name == "ConstantValue").and_then(|a| {
            let index = u16::from_be_bytes([*a.data.first()?, *a.data.get(1)?]);
            class.pool.loadable(index).ok()
        });
        let annotations = field.annotations(&class.pool).unwrap_or_default();
        spring |= annotations.iter().any(|a| a.type_name.starts_with(SPRING)) || field.descriptor.contains("Lorg/springframework/");
        text.push_str(&format!("field {:#06x} {} {} {constant:?} {annotations:?}\n", field.access, field.name, field.descriptor));
    }
    (text, spring)
}

fn method_content(class: &ClassFile, method: &Method) -> (String, bool) {
    let mut text = format!("access {:#06x}\n", method.access);
    let annotations = method.annotations(&class.pool).unwrap_or_default();
    let parameters = method.parameter_annotations(&class.pool).unwrap_or_default();
    let spring = annotations.iter().chain(parameters.iter().flatten()).any(|a| a.type_name.starts_with(SPRING));
    text.push_str(&format!("annotations {annotations:?}\nparameters {parameters:?}\n"));
    text.push_str(&format!("throws {:?}\n", method.declared_exceptions(&class.pool).unwrap_or_default()));
    match &method.code {
        None => text.push_str(if method.is_native() { "native\n" } else { "abstract\n" }),
        Some(_) => match crate::shared::shape(class, method) {
            Some(lines) => {
                for line in lines {
                    text.push_str(&line);
                    text.push('\n');
                }
            }
            // Undecodable code: its bytes, so that any change to it is a change.
            None => text.push_str(&format!("raw {:?}\n", method.code.as_ref().map(|c| sha256_hex(&c.bytes)))),
        },
    }
    (text, spring)
}

/// The class path of one build for closures: its directories or jars, with the JDK and the tool's models.
pub fn build_class_path(entries: &[&Path]) -> Result<ClassPath, Error> {
    let mut cp = ClassPath::new().with_default_jdk();
    for e in entries {
        cp.add(e)?;
    }
    Ok(cp)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::classfile::writer::{ClassWriter, CodeBuilder, MethodWriter};
    use crate::classfile::{flags, Kind};

    fn write_class(dir: &Path, internal: &str, bytes: &[u8]) {
        let file = dir.join(format!("{internal}.class"));
        std::fs::create_dir_all(file.parent().unwrap()).unwrap();
        std::fs::write(file, bytes).unwrap();
    }

    fn write_jar(path: &Path, internal: &str, bytes: &[u8]) {
        use std::io::Write;
        let file = std::fs::File::create(path).unwrap();
        let mut zip = zip_minimal(file, &format!("{internal}.class"), bytes);
        zip.flush().unwrap();
    }

    /// Minimal uncompressed single-entry ZIP archive for in-process unit testing without spawning `jar`.
    fn zip_minimal<W: std::io::Write>(mut out: W, name: &str, data: &[u8]) -> W {
        let crc = crc32(data);
        let nb = name.as_bytes();
        let len = data.len() as u32;
        let nlen = nb.len() as u16;
        // Local file header
        out.write_all(&0x04034b50u32.to_le_bytes()).unwrap();
        out.write_all(&20u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&crc.to_le_bytes()).unwrap();
        out.write_all(&len.to_le_bytes()).unwrap();
        out.write_all(&len.to_le_bytes()).unwrap();
        out.write_all(&nlen.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(nb).unwrap();
        out.write_all(data).unwrap();
        let cd_offset = (30 + nb.len() + data.len()) as u32;
        // Central directory file header
        out.write_all(&0x02014b50u32.to_le_bytes()).unwrap();
        out.write_all(&20u16.to_le_bytes()).unwrap();
        out.write_all(&20u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&crc.to_le_bytes()).unwrap();
        out.write_all(&len.to_le_bytes()).unwrap();
        out.write_all(&len.to_le_bytes()).unwrap();
        out.write_all(&nlen.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u32.to_le_bytes()).unwrap();
        out.write_all(&0u32.to_le_bytes()).unwrap();
        out.write_all(nb).unwrap();
        let cd_size = (46 + nb.len()) as u32;
        // End of central directory
        out.write_all(&0x06054b50u32.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out.write_all(&1u16.to_le_bytes()).unwrap();
        out.write_all(&1u16.to_le_bytes()).unwrap();
        out.write_all(&cd_size.to_le_bytes()).unwrap();
        out.write_all(&cd_offset.to_le_bytes()).unwrap();
        out.write_all(&0u16.to_le_bytes()).unwrap();
        out
    }

    fn crc32(data: &[u8]) -> u32 {
        let mut crc = 0xffff_ffffu32;
        for &b in data {
            crc ^= u32::from(b);
            for _ in 0..8 {
                crc = if crc & 1 != 0 { (crc >> 1) ^ 0xedb8_8320 } else { crc >> 1 };
            }
        }
        !crc
    }

    fn caller_calling_load_class() -> Vec<u8> {
        let mut cw = ClassWriter::new("app/Caller");
        let name_idx = cw.pool.string("app.DynamicTarget");
        let load_idx = cw.pool.method_ref("java/lang/ClassLoader", "loadClass", "(Ljava/lang/String;)Ljava/lang/Class;");
        let mut code = CodeBuilder::new();
        code.load(Kind::Ref, 0);
        code.op_u16(0x13, name_idx); // ldc_w
        code.op_u16(0xb6, load_idx); // invokevirtual
        code.return_(Some(Kind::Ref));
        code.max_stack = 2;
        code.max_locals = 1;
        cw.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "lookup".into(),
            descriptor: "(Ljava/lang/ClassLoader;)Ljava/lang/Class;".into(),
            code: Some(code),
        });
        cw.to_bytes()
    }

    fn target_class(tag: i32) -> Vec<u8> {
        let mut cw = ClassWriter::new("app/DynamicTarget");
        let mut code = CodeBuilder::new();
        code.iconst(tag);
        code.return_(Some(Kind::Int));
        code.max_stack = 1;
        code.max_locals = 0;
        cw.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "id".into(),
            descriptor: "()I".into(),
            code: Some(code),
        });
        cw.to_bytes()
    }

    #[test]
    fn dynamic_loader_and_field_lookup_bind_provider_order_and_target_bytes() {
        let temp = tempfile::tempdir().unwrap();
        let caller_dir = temp.path().join("caller");
        write_class(&caller_dir, "app/Caller", &caller_calling_load_class());
        let jar_a = temp.path().join("a.jar");
        let jar_b = temp.path().join("b.jar");
        write_jar(&jar_a, "app/DynamicTarget", &target_class(1));
        write_jar(&jar_b, "app/DynamicTarget", &target_class(2));

        let root = [MemberRef::new("app/Caller", "lookup", "(Ljava/lang/ClassLoader;)Ljava/lang/Class;")];
        let cfg = Configuration::none();

        let mut cp_ab = ClassPath::new();
        cp_ab.add(&caller_dir).unwrap().add(&jar_a).unwrap().add(&jar_b).unwrap();
        let c_ab = closure(&cp_ab, &root[0], &cfg);
        assert!(c_ab.parts.contains_key(LOOKUP_INPUT));
        let d_ab = cache_version_digest(&cp_ab, &root, &cfg).unwrap();

        // Reordering JARs changes the closure and cache digest.
        let mut cp_ba = ClassPath::new();
        cp_ba.add(&caller_dir).unwrap().add(&jar_b).unwrap().add(&jar_a).unwrap();
        let d_ba = cache_version_digest(&cp_ba, &root, &cfg).unwrap();
        assert_ne!(d_ab, d_ba);

        // Changing a dynamically loaded target class without touching Caller changes the closure and cache digest.
        write_jar(&jar_a, "app/DynamicTarget", &target_class(3));
        let mut cp_ab_changed = ClassPath::new();
        cp_ab_changed.add(&caller_dir).unwrap().add(&jar_a).unwrap().add(&jar_b).unwrap();
        let d_ab_changed = cache_version_digest(&cp_ab_changed, &root, &cfg).unwrap();
        assert_ne!(d_ab, d_ab_changed);
    }

    #[test]
    fn reflective_method_invoke_and_missing_external_supertype_invalidate_closure() {
        let temp = tempfile::tempdir().unwrap();
        let dir_a = temp.path().join("a");
        let dir_b = temp.path().join("b");

        // 1. Reflective Method.invoke binds runtime lookup digest so changing an unreferenced target invalidates.
        let mut invoke_cw = ClassWriter::new("app/ReflectCaller");
        let invoke_ref = invoke_cw.pool.method_ref(
            "java/lang/reflect/Method",
            "invoke",
            "(Ljava/lang/Object;[Ljava/lang/Object;)Ljava/lang/Object;",
        );
        let mut code = CodeBuilder::new();
        code.load(Kind::Ref, 0);
        code.load(Kind::Ref, 1);
        code.load(Kind::Ref, 2);
        code.op_u16(0xb6, invoke_ref); // invokevirtual Method.invoke
        code.return_(Some(Kind::Ref));
        code.max_stack = 3;
        code.max_locals = 3;
        invoke_cw.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "call".into(),
            descriptor: "(Ljava/lang/reflect/Method;Ljava/lang/Object;[Ljava/lang/Object;)Ljava/lang/Object;".into(),
            code: Some(code),
        });
        let caller_bytes = invoke_cw.to_bytes();
        write_class(&dir_a, "app/ReflectCaller", &caller_bytes);
        write_class(&dir_b, "app/ReflectCaller", &caller_bytes);
        write_class(&dir_a, "app/DynamicTarget", &target_class(10));
        write_class(&dir_b, "app/DynamicTarget", &target_class(20));

        let reflect_root = [MemberRef::new(
            "app/ReflectCaller",
            "call",
            "(Ljava/lang/reflect/Method;Ljava/lang/Object;[Ljava/lang/Object;)Ljava/lang/Object;",
        )];
        let cfg = Configuration::none();
        let mut cp_a = ClassPath::new();
        cp_a.add(&dir_a).unwrap();
        let mut cp_b = ClassPath::new();
        cp_b.add(&dir_b).unwrap();
        assert!(closure(&cp_a, &reflect_root[0], &cfg).parts.contains_key(LOOKUP_INPUT));
        assert_ne!(
            cache_version_digest(&cp_a, &reflect_root, &cfg).unwrap(),
            cache_version_digest(&cp_b, &reflect_root, &cfg).unwrap(),
        );

        // 2. An application class implementing an unresolvable external interface (`ext/UnknownSpi`) conservatively
        // includes its non-private instance methods when a non-inert external call occurs.
        let spi_impl = |ret: i32| {
            let mut cw = ClassWriter::new("app/Plugin");
            cw.interfaces.push("ext/UnknownSpi".into());
            let obj_init = cw.pool.method_ref("java/lang/Object", "<init>", "()V");
            let mut init = CodeBuilder::new();
            init.load(Kind::Ref, 0);
            init.op_u16(0xb7, obj_init);
            init.return_(None);
            init.max_stack = 1;
            init.max_locals = 1;
            cw.methods.push(MethodWriter {
                access: flags::PUBLIC,
                name: "<init>".into(),
                descriptor: "()V".into(),
                code: Some(init),
            });
            let mut hook = CodeBuilder::new();
            hook.iconst(ret);
            hook.return_(Some(Kind::Int));
            hook.max_stack = 1;
            hook.max_locals = 1;
            cw.methods.push(MethodWriter {
                access: flags::PUBLIC,
                name: "customCallback".into(),
                descriptor: "()I".into(),
                code: Some(hook),
            });
            cw.to_bytes()
        };
        let mut host_cw = ClassWriter::new("app/Host");
        let plugin_cls = host_cw.pool.class("app/Plugin");
        let plugin_init = host_cw.pool.method_ref("app/Plugin", "<init>", "()V");
        let ext_run = host_cw.pool.method_ref("ext/Runner", "exec", "(Ljava/lang/Object;)I");
        let mut hcode = CodeBuilder::new();
        hcode.op_u16(0xbb, plugin_cls); // new app/Plugin
        hcode.op(0x59); // dup
        hcode.op_u16(0xb7, plugin_init); // invokespecial <init>
        hcode.op_u16(0xb8, ext_run); // invokestatic ext/Runner.exec
        hcode.return_(Some(Kind::Int));
        hcode.max_stack = 2;
        hcode.max_locals = 0;
        host_cw.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "run".into(),
            descriptor: "()I".into(),
            code: Some(hcode),
        });
        let host_bytes = host_cw.to_bytes();
        let spi_dir_a = temp.path().join("spi_a");
        let spi_dir_b = temp.path().join("spi_b");
        write_class(&spi_dir_a, "app/Host", &host_bytes);
        write_class(&spi_dir_b, "app/Host", &host_bytes);
        write_class(&spi_dir_a, "app/Plugin", &spi_impl(1));
        write_class(&spi_dir_b, "app/Plugin", &spi_impl(2));

        let mut cp_spi_a = ClassPath::new();
        cp_spi_a.add(&spi_dir_a).unwrap();
        let mut cp_spi_b = ClassPath::new();
        cp_spi_b.add(&spi_dir_b).unwrap();
        let host_root = MemberRef::new("app/Host", "run", "()I");
        let c_spi_a = closure(&cp_spi_a, &host_root, &cfg);
        let c_spi_b = closure(&cp_spi_b, &host_root, &cfg);
        assert!(c_spi_a.parts.contains_key("missing ext/UnknownSpi"), "{:?}", c_spi_a.parts.keys());
        assert!(c_spi_a.parts.contains_key("method app/Plugin.customCallback()I"), "{:?}", c_spi_a.parts.keys());
        assert_ne!(c_spi_a.digest(), c_spi_b.digest());
    }
}
