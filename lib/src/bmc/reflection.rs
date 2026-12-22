//! A lookup on a class literal reads the loaded application class file. The selected JDK
//! returns a fresh reflective copy. The checker exposes metadata and can read a static
//! reference through an accessible field, initializing its declaring class on that read.
use super::*;
use crate::classfile::{flags, ClassFile, MemberRef};
use std::collections::BTreeSet;

const CLASS: &str = "java/lang/Class";
const METHOD: &str = "java/lang/reflect/Method";
const FIELD: &str = "java/lang/reflect/Field";

#[derive(Debug, PartialEq, Eq)]
pub(super) struct Member {
    owner: String,
    name: String,
    modifiers: u16,
    ty: Type,
    arity: usize,
    receipt: Option<String>,
}

// getDeclaredFields0 and getDeclaredMethods0 also resolve types of the *other* declarations.
// Restrict their entire tables, so an unavailable parameter, return or exception type cannot disappear.
fn bootstrap_type(ty: &Type) -> bool {
    match ty {
        Type::Object(name) => matches!(name.as_str(), "java/lang/String" | "java/lang/Object"),
        Type::Array(element) => bootstrap_type(element),
        _ => true,
    }
}

fn runtime_package(internal: &str) -> &str {
    internal.rsplit_once('/').map_or("", |(pkg, _)| pkg)
}

fn resolvable_field_type(cp: &ClassPath, ty: &Type) -> bool {
    match ty {
        Type::Object(name) => bootstrap_type(ty) || cp.loads(name),
        Type::Array(element) => resolvable_field_type(cp, element),
        _ => true,
    }
}

/// HotSpot `Class.getField0`: public declared fields of `class`, then direct superinterfaces recursively in
/// declaration order, then superclass recursively. Every public field on each visited class must have a resolvable
/// erased type (`getDeclaredFields0(true)`), and reaching a non-`Object` JDK supertype returns `Err(())`.
fn find_public_field(
    cp: &ClassPath,
    class: &str,
    member_name: &str,
    seen_interfaces: &mut BTreeSet<String>,
) -> Result<Option<(String, u16, Type)>, ()> {
    if class == "java/lang/Object" {
        return Ok(None);
    }
    let Some(cf) = cp.application(class).map_err(|_| ())? else {
        return Err(());
    };
    for f in cf.fields.iter().filter(|f| f.access & flags::PUBLIC != 0) {
        let ty = Type::parse(&f.descriptor).map_err(|_| ())?;
        if !resolvable_field_type(cp, &ty) {
            return Err(());
        }
    }
    let mut matches = cf.fields.iter().filter(|f| f.access & flags::PUBLIC != 0 && f.name == member_name);
    if let Some(f) = matches.next() {
        if matches.next().is_some() {
            return Err(());
        }
        let ty = Type::parse(&f.descriptor).map_err(|_| ())?;
        return Ok(Some((class.to_string(), f.access, ty)));
    }
    for iface in &cf.interfaces {
        if seen_interfaces.insert(iface.clone()) {
            if let Some(found) = find_public_field(cp, iface, member_name, seen_interfaces)? {
                return Ok(Some(found));
            }
        }
    }
    if let Some(sup) = &cf.super_class {
        return find_public_field(cp, sup, member_name, seen_interfaces);
    }
    Ok(None)
}

fn plain_declarations(cf: &ClassFile) -> bool {
    cf.is_final() && cf.interfaces.is_empty()
        && matches!(cf.super_class.as_deref(), Some("java/lang/Object" | "java/lang/Record"))
        && cf.fields.iter().all(|f| Type::parse(&f.descriptor).is_ok_and(|t| bootstrap_type(&t)))
        && cf.methods.iter().all(|m| m.attributes.iter().all(|a| a.name != "Exceptions")
            && m.parsed_descriptor().is_ok_and(|d| bootstrap_type(&d.ret) && d.params.iter().all(bootstrap_type)))
}

// One interface's public, abstract declarations, with no superinterface search or bridge selection.
// Every erased member type must resolve, including the methods other than the one requested.
fn plain_interface(cp: &ClassPath, cf: &ClassFile) -> bool {
    let loaded = |ty: &Type| bootstrap_type(ty) || matches!(ty, Type::Object(name)
        if name.starts_with("java/") && cp.load(name).ok().flatten().is_some_and(|v| v.origin == crate::classpath::Origin::Jdk));
    cf.is_interface() && cf.interfaces.is_empty() && cf.super_class.as_deref() == Some("java/lang/Object")
        && cf.fields.is_empty() && cf.methods.iter().all(|m| m.access == (flags::PUBLIC | flags::ABSTRACT)
            && m.attributes.iter().all(|a| a.name != "Exceptions")
            && m.parsed_descriptor().is_ok_and(|d| loaded(&d.ret) && d.params.iter().all(&loaded)))
}

impl Engine<'_> {
    pub(super) fn captured_method(&mut self, path: &mut Path, m: &crate::observed::MethodFact, state: &str) -> Result<usize, String> {
        let descriptor = MethodDescriptor::parse(&m.descriptor).map_err(|e| e.to_string())?;
        let o = self.alloc(path, METHOD);
        path.objects[o].member = Some(Rc::new(Member { owner: m.owner.clone(), name: m.name.clone(), modifiers: m.modifiers,
            ty: descriptor.ret, arity: descriptor.params.len(), receipt: Some(format!("startup-method:{state}:{}:{}{}", m.declaring_sha256, m.name, m.descriptor)) }));
        path.objects[o].unknown = true;
        Ok(o)
    }

    pub(super) fn reflection_method(&mut self, path: &mut Path, o: usize, call: &MemberRef, args: &[Val]) -> Option<Step> {
        let (name, desc) = (call.name.as_str(), call.descriptor.as_str());
        if let Some(member) = path.objects[o].member.clone() {
            let unsupported_use = || unsupported(format!("observed reflective member {}#{}: unsupported {}{} at {}.{}",
                member.owner, member.name, name, desc, path.frames.last().unwrap().class.name, path.frames.last().unwrap().method));
            if !matches!(call.owner.as_str(), METHOD | FIELD | "java/lang/reflect/Executable" | "java/lang/reflect/Member")
                || !self.cp.is_subtype(&path.objects[o].class, &call.owner)
                || self.cp.find_method(&call.owner, name, desc).is_none() { return member.receipt.as_ref().map(|_| unsupported_use()); }
            let value = match (name, desc) {
                ("getName", "()Ljava/lang/String;") => {
                    let text = self.literal(path, Literal::Str(member.name.encode_utf16().collect()), STRING);
                    Val::R(Some(text))
                }
                ("getModifiers", "()I") => Val::I(self.b.constant(i64::from(member.modifiers), 32)),
                ("getParameterCount", "()I") if path.objects[o].class == METHOD => Val::I(self.b.constant(member.arity as i64, 32)),
                ("getDeclaringClass", "()Ljava/lang/Class;") =>
                    Val::R(Some(self.literal(path, Literal::Class(member.owner.clone()), CLASS))),
                ("getGenericReturnType", "()Ljava/lang/reflect/Type;") if path.objects[o].class == METHOD && member.arity == 0 && member.receipt.is_none() =>
                    return self.generic_method_return(path, o, &member.owner, &member.name, &member.ty),
                ("getReturnType", "()Ljava/lang/Class;") if path.objects[o].class == METHOD => {
                    let key = if member.ty.is_reference() { Literal::Class(class_of(&member.ty)) }
                        else { Literal::PrimitiveClass(member.ty.descriptor()) };
                    Val::R(Some(self.literal(path, key, CLASS)))
                }
                ("get", "(Ljava/lang/Object;)Ljava/lang/Object;")
                    if path.objects[o].class == FIELD && member.receipt.is_none() =>
                {
                    if !self.cp.reflection_copies() {
                        return None;
                    }
                    let caller_cls = path.frames.last()?.class.name.clone();
                    if !self.cp.is_application(&caller_cls) {
                        return None;
                    }
                    let [arg] = args else { return None };
                    if member.modifiers & flags::STATIC == 0 || !member.ty.is_reference() {
                        return None;
                    }
                    let declaring_cf = self.cp.application(&member.owner).ok()??;
                    let same_pkg = runtime_package(&caller_cls) == runtime_package(&member.owner);
                    let declaring_public = declaring_cf.access & flags::PUBLIC != 0;
                    let accessible = if member.modifiers & flags::PUBLIC != 0 {
                        declaring_public || same_pkg
                    } else if caller_cls == member.owner
                        || ((member.modifiers & flags::PRIVATE) == 0 && same_pkg)
                        || ((member.modifiers & flags::PROTECTED) != 0
                            && declaring_public
                            && self.cp.is_subtype(&caller_cls, &member.owner))
                    {
                        true
                    } else if (member.modifiers & flags::PRIVATE) != 0 && same_pkg {
                        let caller_cf = self.cp.application(&caller_cls).ok()??;
                        let has_nest = |cf: &ClassFile| {
                            cf.attributes.iter().any(|a| matches!(a.name.as_str(), "NestHost" | "NestMembers"))
                        };
                        if has_nest(&declaring_cf) || has_nest(&caller_cf) {
                            return None;
                        }
                        false
                    } else {
                        false
                    };
                    if !accessible {
                        self.assumed.insert(runtime::CLASS_PATH_ASSUMPTION.to_owned());
                        return Some(self.raise(path, "java/lang/IllegalAccessException"));
                    }
                    let depth = path.frames.last().expect("a frame").stack.len();
                    path.frames.last_mut().expect("a frame").stack.extend([Val::R(Some(o)), arg.clone()]);
                    if let Some(step) = self.initialise(path, &member.owner) {
                        return Some(step);
                    }
                    path.frames.last_mut().expect("a frame").stack.truncate(depth);
                    let field_desc = member.ty.descriptor();
                    if let Err(stop) = self.check_static_field_read(path, &member.owner, &member.name, &field_desc) {
                        return Some(Err(stop));
                    }
                    let val = match self.application_static(path, &member.owner, &member.name, &field_desc)? {
                        Ok(v) => v,
                        Err(stop) => return Some(Err(stop)),
                    };
                    self.assumed.insert(runtime::CLASS_PATH_ASSUMPTION.to_owned());
                    self.push(path, val);
                    self.advance(path);
                    return Some(Ok(None));
                }
                _ => return member.receipt.as_ref().map(|_| unsupported_use()),
            };
            if let Some(id) = &member.receipt {
                let text = format!("{}#{} metadata from the selected declaring class supplied {}{} ({id})", member.owner, member.name, name, desc);
                self.assumption_ids.insert(text.clone(), id.clone());
                self.assumed.insert(text);
            }
            self.push(path, value);
            self.advance(path);
            return Some(Ok(None));
        }
        if (call.owner.as_str(), name, desc) == (CLASS, "getField", "(Ljava/lang/String;)Ljava/lang/reflect/Field;") {
            if !self.cp.reflection_copies() || !self.cp.is_application(&path.frames.last()?.class.name) {
                return None;
            }
            let root = self.class_named(path, o)?;
            if !self.cp.is_application(&root) || !self.cp.loads(&root) {
                return None;
            }
            let text = match args.first()? {
                Val::R(None) => return Some(self.raise(path, "java/lang/NullPointerException")),
                Val::R(Some(t)) => *t,
                _ => return None,
            };
            let member_name = String::from_utf16(&self.constant_units(path, text)?).ok()?;
            let found = find_public_field(self.cp, &root, &member_name, &mut BTreeSet::new()).ok()?;
            self.assumed.insert(runtime::CLASS_PATH_ASSUMPTION.to_owned());
            let Some((declaring, modifiers, ty)) = found else {
                return Some(self.missing_declared_field(path, text));
            };
            let copy = self.alloc(path, FIELD);
            path.objects[copy].member = Some(Rc::new(Member {
                owner: declaring,
                name: member_name,
                modifiers,
                ty,
                arity: 0,
                receipt: None,
            }));
            path.objects[copy].unknown = true;
            self.push(path, Val::R(Some(copy)));
            self.advance(path);
            return Some(Ok(None));
        }
        let method = match (call.owner.as_str(), name, desc) {
            (CLASS, "getMethod", "(Ljava/lang/String;[Ljava/lang/Class;)Ljava/lang/reflect/Method;") => true,
            (CLASS, "getDeclaredField", "(Ljava/lang/String;)Ljava/lang/reflect/Field;") => false,
            _ => return None,
        };
        if !self.cp.reflection_copies() || !self.cp.is_application(&path.frames.last()?.class.name) { return None; }
        let declaring = self.class_named(path, o)?;
        let cf = self.cp.application(&declaring).ok()??;
        let interface = method && plain_interface(self.cp, &cf);
        if !plain_declarations(&cf) && !interface { return None; }
        let Val::R(Some(text)) = args.first()? else { return None };
        let member_name = String::from_utf16(&self.constant_units(path, *text)?).ok()?;
        // On the bound image a non-proxy class and a caller from the same application loader
        // require neither a declared-member permission nor a package check.
        self.assumed.insert(runtime::CLASS_PATH_ASSUMPTION.to_owned());
        let (modifiers, ty) = if method {
            let [_, Val::R(Some(types))] = args else { return None };
            let array = path.objects[*types].as_array()?;
            if self.b.constant_value(&array.length) != Some(0) || member_name.starts_with('<') { return None; }
            let mut candidates = cf.methods.iter().filter(|m| m.name == member_name && m.is_public() && m.descriptor.starts_with("()"));
            let m = candidates.next()?;
            let allowed = flags::PUBLIC | flags::FINAL | flags::STATIC | if interface { flags::ABSTRACT } else { 0 };
            if candidates.next().is_some() || m.access & !allowed != 0 { return None; }
            (m.access, m.parsed_descriptor().ok()?.ret)
        } else {
            let mut matches = cf.fields.iter().filter(|f| f.name == member_name);
            let Some(f) = matches.next() else { return Some(self.missing_declared_field(path, *text)); };
            if matches.next().is_some() { return None; }
            (f.access, Type::parse(&f.descriptor).ok()?)
        };
        let copy = self.alloc(path, if method { METHOD } else { FIELD });
        path.objects[copy].member = Some(Rc::new(Member { owner: declaring, name: member_name, modifiers, ty, arity: 0, receipt: None }));
        path.objects[copy].unknown = true; // other VM fields were never supplied
        self.push(path, Val::R(Some(copy)));
        self.advance(path);
        Some(Ok(None))
    }
}
