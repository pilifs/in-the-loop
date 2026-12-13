//! Deployment inventory and method localization. The normalized hashes keep the
//! historical entry_discovery wire. Handler and dynamic-linkage differences can
//! require class-level review even when those hashes coincide.
use crate::class_inspect::{opcode,path,pool_index,reference,type_refs};
use crate::classfile::{ClassFile, Constant, ConstantPool, Insn, Method};
use crate::digest::sha256_hex;
use crate::Error;
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::{BTreeMap,BTreeSet};
use std::fmt::Write;
use std::path::PathBuf;

pub const SCHEMA: &str = "jvmcontract-deploy-diff/v1";

fn literal(codes: impl Iterator<Item=u32> + Clone, binary: bool) -> String {
    let single = codes.clone().any(|n|n == 39);
    let quote = if single && !codes.clone().any(|n|n == 34) { '"' } else { '\'' };
    let mut s = if binary { String::from("b") } else { String::new() };
    s.push(quote);
    for n in codes {
        match char::from_u32(n) {
            Some(c) if c == quote || c=='\\' => { s.push('\\'); s.push(c); }
            Some('\n') => s.push_str("\\n"),
            Some('\r') => s.push_str("\\r"),
            Some('\t') => s.push_str("\\t"),
            Some(c) if c==' ' || c.is_ascii_graphic() || (!binary && !c.is_control() && !c.is_whitespace()
                && !matches!(n,0xad|0x200b..=0x200f|0x202a..=0x202e|0x2060..=0x206f|0xe000..=0xf8ff|0xfeff)) => s.push(c),
            _ if n < 256 => write!(&mut s,"\\x{n:02x}").unwrap(),
            _ if n < 65536 => write!(&mut s,"\\u{n:04x}").unwrap(),
            _ => write!(&mut s,"\\U{n:08x}").unwrap(),
        }
    }
    s.push(quote);
    s
}

fn bytes(b: &[u8]) -> String { literal(b.iter().copied().map(u32::from),true) }

fn resolve(pool: &ConstantPool, index: u16, depth: u8) -> Result<String, Error> {
    use Constant::*;
    if depth > 5 { return Err(Error::new("invalid nested constant")); }
    let nested = |n| resolve(pool,n,depth+1);
    let c = pool.get(index)?;
    let arg = match c {
        Unused => return Err(Error::new("reference to unused pool entry")),
        Utf8(s,None) => literal(s.chars().map(u32::from),false),
        Utf8(_,Some(units)) => {
            let u = std::char::decode_utf16(units.iter().copied()).map(|c|c.map_or_else(|e|u32::from(e.unpaired_surrogate()),u32::from)).collect::<Vec<_>>();
            literal(u.into_iter(),false)
        }
        Integer(n) => bytes(&n.to_be_bytes()),
        Float(n) => bytes(&n.to_bits().to_be_bytes()),
        Long(n) => bytes(&n.to_be_bytes()),
        Double(n) => bytes(&n.to_bits().to_be_bytes()),
        Class{name_index:i} | String{string_index:i} | MethodType{descriptor_index:i}
            | Module{name_index:i} | Package{name_index:i} => nested(*i)?,
        NameAndType{name_index:a,descriptor_index:b} | FieldRef{class_index:a,name_and_type_index:b}
            | MethodRef{class_index:a,name_and_type_index:b} | InterfaceMethodRef{class_index:a,name_and_type_index:b}
            => format!("({}, {})",nested(*a)?,nested(*b)?),
        MethodHandle{reference_kind:k,reference_index:i} => format!("({k}, {})",nested(*i)?),
        Dynamic{bootstrap_method_attr_index:k,name_and_type_index:i}
            | InvokeDynamic{bootstrap_method_attr_index:k,name_and_type_index:i} => format!("({k}, {})",nested(*i)?),
    };
    Ok(format!("({}, {arg})",c.tag()))
}

#[derive(Serialize)]
#[serde(rename_all="camelCase")]
struct Body {
    access: u16,
    body_digest: String,
    instructions: usize,
    class_review: bool,
    calls: BTreeSet<String>,
    #[serde(skip_serializing_if="Option::is_none")]
    sites: Option<Vec<Value>>,
}

fn body(cf: &ClassFile, m: &Method, cache: &mut BTreeMap<u16,String>, detailed: bool) -> Result<Body,Error> {
    let mut text = format!("({}, [",m.access);
    let mut calls = BTreeSet::new();
    let mut sites = Vec::new();
    if (m.is_abstract() || m.is_native()) == m.code.is_some() { return Err(Error::new("method body does not match access flags")); }
    let mut uncertain = false;
    let mut count = 0;
    if let Some(c) = &m.code {
        if c.bytes.is_empty() { return Err(Error::new("empty method body")); }
        let insns = c.instructions()?;
        let guarded: Vec<_> = insns.iter().take(if detailed { insns.len() } else { 0 }).filter_map(|(pc,insn)| match insn {
            Insn::If(_,t) | Insn::IfICmp(_,t) | Insn::IfACmp(_,t) | Insn::IfNull(t) | Insn::IfNonNull(t)
                => Some(((*pc).min(*t),(*pc).max(*t))),
            _ => None,
        }).collect();
        count = insns.len();
        uncertain = !c.exception_table.is_empty();
        for (n,(pc, insn)) in insns.iter().enumerate() {
            let start = *pc as usize;
            let op = c.bytes[start];
            let end = insns.get(n+1).map_or(c.bytes.len(), |v| v.0 as usize);
            let raw = &c.bytes[start+1..end];
            if n != 0 { text.push_str(", "); }
            write!(&mut text,"({op}, ").unwrap();
            if let Some((i,w)) = pool_index(op,raw) {
                uncertain |= matches!(cf.pool.get(i)?.tag(),17|18);
                if let std::collections::btree_map::Entry::Vacant(e) = cache.entry(i) {
                    e.insert(resolve(&cf.pool,i,0)?);
                }
                write!(&mut text,"({}, {})",cache[&i],bytes(&raw[w..])).unwrap();
            } else { text.push_str(&bytes(raw)); }
            text.push(')');
            if !detailed {
                if insn.invoke_index().is_some() {
                    let m=reference(&cf.pool,insn)?.unwrap();
                    calls.insert(format!("{}#{}{}",m.owner,m.name,m.descriptor));
                }
                continue;
            }
            let r = reference(&cf.pool,insn)?;
            let mut kinds = Vec::new();
            if let Some(member) = &r {
                if insn.invoke_index().is_some() {
                    calls.insert(format!("{}#{}{}",member.owner,member.name,member.descriptor));
                    kinds.push("call");
                    if guarded.iter().any(|(lo,hi)| lo < pc && pc < hi) { kinds.push("guarded-call"); }
                    if member.owner.starts_with("java/sql/") || member.owner.starts_with("javax/sql/") { kinds.push("jdbc"); }
                    if member.owner.starts_with("org/apache/kafka/") { kinds.push("kafka"); }
                    if c.exception_table.iter().any(|h| (h.start_pc as u32..h.end_pc as u32).contains(pc)) { kinds.push("protected-call"); }
                }
            }
            match insn {
                Insn::AThrow => kinds.push("throw"),
                Insn::ArrayStore(_) => kinds.push("array-write"),
                Insn::PutStatic(_) | Insn::PutField(_) => kinds.push("field-write"),
                Insn::GetStatic(_) | Insn::GetField(_) => kinds.push("field-read"),
                Insn::InvokeDynamic(_) => kinds.push("dynamic"),
                Insn::If(..) | Insn::IfICmp(..) | Insn::IfACmp(..) | Insn::IfNull(_) | Insn::IfNonNull(_)
                | Insn::LookupSwitch{..} | Insn::TableSwitch{..} => kinds.push("guard"),
                _ => {}
            }
            if !kinds.is_empty() {
                sites.push(json!({"pc":pc,"op":opcode(op)?,"line":c.line_at(*pc),"kinds":kinds,
                    "targets":insn.targets(),"member":r.as_ref().map(crate::class_inspect::member)}));
            }
        }
    }
    text.push_str("])");
    Ok(Body{access:m.access,body_digest:sha256_hex(text.as_bytes()), instructions:count,class_review:uncertain,calls,sites:detailed.then_some(sites)})
}

#[derive(Default, Serialize)]
#[serde(rename_all="camelCase")]
struct View {
    physical: BTreeMap<String, Vec<(usize,String,String)>>,
    effective: BTreeMap<String,(usize,String,String)>,
    methods: BTreeMap<String,Body>,
    access: BTreeMap<String,u16>,
    interfaces: BTreeMap<String,Vec<String>>,
    reverse: BTreeMap<String,BTreeSet<String>>,
    routes: BTreeMap<String,BTreeSet<String>>,
    producers: BTreeMap<String,Vec<String>>,
    #[serde(skip_serializing_if="BTreeMap::is_empty")]
    type_references: BTreeMap<String,BTreeMap<String,BTreeSet<String>>>,
}

impl View {
    fn record(&mut self, class: &ClassFile, detailed: bool) -> Result<(), Error> {
        let owner = &class.name;
        self.access.insert(owner.clone(),class.access);
        self.interfaces.insert(owner.clone(),class.interfaces.clone());
        if detailed { self.type_references.insert(owner.clone(),type_refs(class)?); }
        let mut cache = BTreeMap::new();
        for m in &class.methods {
            let key = format!("{owner}#{}{}",m.name,m.descriptor);
            let item = body(class,m,&mut cache,detailed)?;
            for call in &item.calls { self.reverse.entry(call.clone()).or_default().insert(key.clone()); }
            if m.is_constructor() && !class.is_abstract() {
                self.producers.entry(owner.clone()).or_default().push(key.clone());
            } else if m.is_static() {
                if let crate::classfile::Type::Object(output) = m.parsed_descriptor()?.ret {
                    self.producers.entry(output).or_default().push(key.clone());
                }
            }
            if self.methods.insert(key,item).is_some() { return Err(Error::new("duplicate method declaration")); }
        }
        Ok(())
    }

    fn finish(&mut self) {
        for (key,body) in &self.methods {
            let (owner,desc) = key.split_once('#').unwrap();
            if body.access & 1 == 0 { continue; }
            for iface in &self.interfaces[owner] {
                let via = format!("{iface}#{desc}");
                if self.access.get(iface).is_some_and(|a| a & 1 != 0)
                    && self.methods.get(&via).is_some_and(|b| b.access & 1 != 0) {
                    self.routes.entry(key.clone()).or_default().insert(via.clone());
                    if body.access & 0x40 != 0 && body.calls.len()==1 {
                        self.routes.entry(body.calls.first().unwrap().clone()).or_default().insert(via);
                    }
                }
            }
        }
    }
}

fn inventory(entries: &[PathBuf], release: Option<u32>, detailed:bool) -> Result<View, Error> {
    let cp = path(entries,release)?;
    let mut view = View::default();
    for (index,file) in entries.iter().enumerate() {
        let mut physical = |name:&str, bytes:&[u8]| {
            let logical = name.strip_prefix("META-INF/versions/").and_then(|s|s.split_once('/'))
                .filter(|(v,_)| v.parse::<u32>().is_ok_and(|n| n>=9)).map_or(name, |(_,tail)|tail);
            if let Some(owner) = logical.strip_suffix(".class").filter(|s| !s.starts_with("META-INF/") && *s != "module-info") {
                view.physical.entry(owner.to_owned()).or_default().push((index,name.to_owned(),sha256_hex(bytes)));
            }
        };
        if file.is_file() {
            let archive = crate::zip::ZipArchive::open(file)?;
            if archive.duplicate_names { return Err(Error::new("duplicate member on deployment classpath")); }
            for entry in archive.names().filter(|n|n.ends_with(".class")) {
                physical(entry,&archive.read(entry)?.unwrap());
            }
        } else {
            let one = path(std::slice::from_ref(file),release)?;
            for n in one.application_class_names()? {
                if let Some(bytes) = one.application_bytes(&n)? { physical(&format!("{n}.class"), &bytes); }
            }
        }
    }
    for name in cp.application_class_names()?.into_iter().collect::<BTreeSet<_>>() {
        if name == "module-info" || name.ends_with("/module-info") { continue; }
        if !crate::class_bindings::safe_name(&name) { return Err(Error::new("invalid deployment class name")); }
        let b = cp.bind(&name).map_err(|e| Error::new(e.reason))?;
        let bytes = cp.bound_bytes(&b)?;
        let cf = ClassFile::parse(&bytes)?;
        if cf.name != name { return Err(Error::new(format!("wrong declared class in {}",b.selected.entry))); }
        view.effective.insert(name,(b.index,b.selected.entry,b.selected.sha256));
        view.record(&cf,detailed)?;
    }
    view.finish();
    Ok(view)
}

fn union<'a,T>(a: &'a BTreeMap<String,T>, b: &'a BTreeMap<String,T>) -> BTreeSet<&'a String> {
    a.keys().chain(b.keys()).collect()
}

pub fn compare(before: &[PathBuf], after: &[PathBuf], release: Option<u32>, summary: bool) -> Result<Value,Error> {
    compare_with(before, after, release, summary, false)
}

pub fn compare_with(before: &[PathBuf], after: &[PathBuf], release: Option<u32>, summary: bool, calls_only: bool) -> Result<Value,Error> {
    if before.is_empty() || after.is_empty() { return Err(Error::new("give both deployment classpaths")); }
    let a = inventory(before,release,!(summary || calls_only))?;
    let b = inventory(after,release,!(summary || calls_only))?;
    let mut classes = Vec::new();
    let mut methods = Vec::new();
    for key in union(&a.physical,&b.physical) {
        let effective = a.effective.get(key);
        let new = b.effective.get(key);
        let changed = effective.map(|v| &v.2) != new.map(|v| &v.2);
        if effective != new || a.physical.get(key) != b.physical.get(key) {
            classes.push(json!({"class":key,"effectiveBytesChanged":changed,"before":effective,"after":new,
                "oldPhysical":a.physical.get(key),"newPhysical":b.physical.get(key)}));
        }
    }
    for key in union(&a.methods,&b.methods) {
        let (old,new)=(a.methods.get(key),b.methods.get(key));
        let change = match (old,new) {
            (None,_) => "added",
            (_,None) => "removed",
            (Some(x),Some(y)) if x.body_digest != y.body_digest => "changed",
            _ => continue,
        };
        methods.push(json!({"method":key,"change":change,"before":old.map(|m|&m.body_digest),
            "after":new.map(|m|&m.body_digest),"classReview":old.iter().chain(new.iter()).any(|m|m.class_review)}));
    }
    let mut result = json!({"schema":SCHEMA,"release":release,"detail":if summary {"summary"} else if calls_only {"calls"} else {"full"},"classes":classes,"methods":methods,
        "scope":"declaration and symbolic call-site inventory only. Dynamic calls and exception handlers can require class-level review.",
        "counts":{"beforeClasses":a.effective.len(),"afterClasses":b.effective.len(),
            "beforeMethods":a.methods.len(),"afterMethods":b.methods.len()}});
    if !summary {
        result["before"] = serde_json::to_value(a).map_err(|e|Error::new(e.to_string()))?;
        result["after"] = serde_json::to_value(b).map_err(|e|Error::new(e.to_string()))?;
    }
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::classfile::{writer::{ClassWriter,MethodWriter,CodeBuilder},Kind,flags};

    fn sample(extra: bool, value: i32) -> String {
        let mut w = ClassWriter::new("Fixture");
        if extra { w.pool.class("Unused"); }
        let mut code = CodeBuilder::new();
        code.max_stack = 1;
        code.iconst(value);
        code.op_u16(0xb8,w.pool.method_ref("Math","read","(I)I"));
        code.return_(Some(Kind::Int));
        w.methods.push(MethodWriter{access:flags::STATIC,name:"method".into(),descriptor:"()I".into(),code:Some(code)});
        let cf = ClassFile::parse(&w.to_bytes()).unwrap();
        body(&cf,&cf.methods[0],&mut BTreeMap::new(),true).unwrap().body_digest
    }

    #[test]
    fn unused_pool_entries_do_not_move_a_method_fingerprint() {
        assert_eq!(sample(true,2),sample(false,2));
        assert_ne!(sample(true,3),sample(true,2));
    }
}

