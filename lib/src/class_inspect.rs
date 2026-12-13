//! Structured class and method inspection over exact bytes. Physical inventory
//! and classpath resolution are deliberately separate questions.
use crate::classfile::{ClassFile, ConstantPool, Constant, Insn, Method, MethodDescriptor, MemberRef, Type};
use crate::classpath::ClassPath;
use crate::digest::sha256_hex;
use crate::Error;
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::path::PathBuf;

pub const SCHEMA: &str = "jvmcontract-class-inspect/v1";

#[derive(Default, Deserialize)]
#[serde(default, rename_all = "camelCase", deny_unknown_fields)]
pub struct Query {
    pub schema: Option<String>,
    pub classpath: Vec<PathBuf>,
    pub release: Option<u32>,
    pub classes: Vec<String>,
    pub files: Vec<PathBuf>,
    pub class_bytes: Vec<String>,
    pub code: Vec<String>,
    pub descriptors: Vec<String>,
    pub inventory: bool,
    pub all: bool,
    pub member_at_pc: Vec<Location>,
    pub compact: bool,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Location {
    pub class: String,
    pub method: String,
    pub descriptor: String,
    pub pc: u32,
    pub code_sha256: Option<String>,
    pub pool_sha256: Option<String>,
}

pub(crate) fn hex(bytes: &[u8]) -> String {
    const D: &[u8] = b"0123456789abcdef";
    let mut out = String::with_capacity(2 * bytes.len());
    for &b in bytes { out.push(D[(b >> 4) as usize] as char); out.push(D[(b & 15) as usize] as char); }
    out
}

fn unhex(text: &str) -> Result<Vec<u8>, Error> {
    if !text.is_ascii() || text.len() % 2 != 0 { return Err(Error::new("invalid hex class bytes")); }
    (0..text.len()).step_by(2).map(|i| u8::from_str_radix(&text[i..i+2],16)
        .map_err(|_| Error::new("invalid hex class bytes"))).collect()
}

fn descriptor(s: &str) -> Result<Value, Error> {
    if s.starts_with('(') {
        let d = MethodDescriptor::parse(s)?;
        Ok(json!({"descriptor":s,"parameters":d.params.iter().map(Type::descriptor).collect::<Vec<_>>(),
            "parameterTypes":d.params.iter().map(Type::java_name).collect::<Vec<_>>(),
            "slots":d.argument_slots(),"returns":d.ret.descriptor(),"returnType":d.ret.java_name()}))
    } else {
        let ty = Type::parse(s)?;
        Ok(json!({"descriptor":s,"type":ty.java_name(),"slots":ty.slots()}))
    }
}

pub(crate) fn member(m: &MemberRef) -> Value {
    json!({"owner":m.owner, "name":m.name, "descriptor":m.descriptor,"interface":m.interface})
}

pub(crate) fn reference(pool: &ConstantPool, insn: &Insn) -> Result<Option<MemberRef>, Error> {
    let (index, allowed): (u16,&[u8]) = match insn {
        Insn::GetStatic(i) | Insn::GetField(i) | Insn::PutStatic(i) | Insn::PutField(i) => (*i, &[9]),
        Insn::InvokeVirtual(i) => (*i, &[10]),
        Insn::InvokeSpecial(i) | Insn::InvokeStatic(i) => (*i, &[10,11]),
        Insn::InvokeInterface(i) => (*i, &[11]),
        _ => return Ok(None),
    };
    if !allowed.contains(&pool.get(index)?.tag()) { return Err(Error::new("wrong constant kind for field or invoke instruction")); }
    Ok(Some(pool.member(index)?))
}

fn pool_item(pool: &ConstantPool, index: u16) -> Result<Value, Error> {
    use Constant::*;
    let item = pool.get(index)?;
    let value = match item {
        Unused => return Ok(Value::Null),
        Utf8(text, None) => json!(text),
        Utf8(_, Some(units)) => json!({"units":units}),
        Integer(n) => json!(hex(&n.to_be_bytes())),
        Long(n) => json!(hex(&n.to_be_bytes())),
        Float(n) => json!(hex(&n.to_bits().to_be_bytes())),
        Double(n) => json!(hex(&n.to_bits().to_be_bytes())),
        Class { name_index:i } | Module { name_index:i } | Package { name_index:i }
            | MethodType { descriptor_index:i } | String { string_index:i } => json!(i),
        FieldRef { class_index:a, name_and_type_index:b } | MethodRef { class_index:a, name_and_type_index:b }
            | InterfaceMethodRef { class_index:a, name_and_type_index:b }
            | NameAndType { name_index:a, descriptor_index:b }
            | Dynamic { bootstrap_method_attr_index:a, name_and_type_index:b }
            | InvokeDynamic { bootstrap_method_attr_index:a, name_and_type_index:b } => json!([a,b]),
        MethodHandle { reference_kind:a, reference_index:b } => json!(hex(&[*a,(*b>>8) as u8,*b as u8])),
    };
    Ok(json!({"index":index,"tag":item.tag(),"value":value}))
}

pub(crate) fn opcode(byte: u8) -> Result<&'static str, Error> {
    MNEMONICS.get(byte as usize).copied().ok_or_else(|| Error::new("unknown opcode"))
}

pub(crate) fn pool_index(op: u8, args: &[u8]) -> Option<(u16, usize)> {
    match op {
        0x12 => Some((args[0] as u16, 1)),
        0x13 | 0x14 | 0xb2..=0xbb | 0xbd | 0xc0 | 0xc1 | 0xc5 => Some((u16::from_be_bytes([args[0],args[1]]), 2)),
        _ => None,
    }
}

fn type_names(descriptor: &str, out: &mut BTreeMap<String,BTreeSet<String>>, reason: &str) {
    let mut s = descriptor;
    while let Some((_, after)) = s.split_once('L') {
        let Some((ty, next)) = after.split_once(';') else { break };
        out.entry(ty.to_string()).or_default().insert(reason.to_owned());
        s = next;
    }
}

pub(crate) fn type_refs(cf: &ClassFile) -> Result<BTreeMap<String,BTreeSet<String>>, Error> {
    let mut out = BTreeMap::<String,BTreeSet<String>>::new();
    for c in cf.pool.entries() {
        match c {
            Constant::Class { name_index } => {
                let n = cf.pool.utf8(*name_index)?;
                if n.starts_with('[') { type_names(n,&mut out,"class constant"); }
                else { out.entry(n.to_owned()).or_default().insert("class constant".to_owned()); }
            }
            Constant::NameAndType { descriptor_index, .. } => type_names(cf.pool.utf8(*descriptor_index)?, &mut out,"member reference descriptor"),
            Constant::MethodType { descriptor_index } => type_names(cf.pool.utf8(*descriptor_index)?, &mut out,"method type descriptor"),
            _ => {}
        }
    }
    for m in &cf.methods { type_names(&m.descriptor, &mut out, "method declaration"); }
    for f in &cf.fields { type_names(&f.descriptor, &mut out, "field declaration"); }
    Ok(out)
}

fn instructions(cf: &ClassFile, m: &Method) -> Result<Vec<Value>, Error> {
    let Some(code) = &m.code else { return Ok(Vec::new()); };
    let mut rows = Vec::new();
    let insns = code.instructions()?;
    for (i, (pc, insn)) in insns.iter().enumerate() {
        let next = insns.get(i+1).map_or(code.bytes.len(), |(n,_)| *n as usize);
        let op = code.bytes[*pc as usize];
        let args = &code.bytes[*pc as usize + 1..next];
        let targets = insn.targets();
        let mut row = json!({"pc":pc,"nextPc":next,"op":opcode(op)?,"opcode":op,
            "args":args,"line":code.line_at(*pc),"branchTargets":targets,
            "branchTarget":targets.first(),"member":reference(&cf.pool,insn)?.as_ref().map(member)});
        if let Some((index,_)) = pool_index(op,args) {
            row["poolIndex"] = json!(index);
            row["poolTag"] = json!(cf.pool.get(index)?.tag());
        }
        match insn {
            Insn::IConst(n) => row["constant"] = json!(n),
            Insn::LConst(n) => row["constant"] = json!(n),
            Insn::Ldc(i) => match cf.pool.get(*i)? {
                Constant::Integer(n) => row["constant"] = json!(n),
                Constant::Long(n) => row["constant"] = json!(n),
                Constant::String{string_index} => row["stringUnits"] = json!(cf.pool.utf16(*string_index)?),
                _ => {}
            },
            Insn::Load(_,slot) | Insn::Store(_,slot) => row["slot"] = json!(slot),
            Insn::IInc(slot,inc) => { row["slot"] = json!(slot); row["increment"] = json!(inc); }
            Insn::InvokeDynamic(i) => {
                let (bootstrap, name, desc) = cf.pool.invoke_dynamic(*i)?;
                row["dynamic"] = json!({"bootstrap":bootstrap,"name":name,"descriptor":desc});
            }
            Insn::TableSwitch{low,high,..} => { row["low"] = json!(low); row["high"] = json!(high); }
            Insn::LookupSwitch{pairs,..} => row["pairs"] = json!(pairs),
            _ => {}
        }
        rows.push(row);
    }
    Ok(rows)
}

// These are deliberately small syntactic admission checks. No profile
// certifies termination, successful resolution or the absence of exceptions.
fn profile(cf: &ClassFile, method: &Method, strings: bool, calls: bool, active: &mut BTreeSet<String>, memo: &mut BTreeMap<String,bool>) -> bool {
    let Ok(d) = method.parsed_descriptor() else { return false; };
    let allowed = |ty: &Type| matches!(ty,Type::Int|Type::Long|Type::Char|Type::Boolean|Type::Short|Type::Byte)
        || strings && matches!(ty,Type::Object(c) if c == "java/lang/String");
    if !method.is_static() || method.access & 0x20 != 0 || !allowed(&d.ret) || !d.params.iter().all(allowed) { return false; }
    let Some(code) = &method.code else { return false; };
    let Ok(insns) = code.instructions() else { return false; };
    let key = format!("{}{}", method.name, method.descriptor);
    if let Some(answer) = memo.get(&key) { return *answer; }
    if active.len() >= 64 || !active.insert(key.clone()) { return false; }
    let ok = code.exception_table.is_empty() && insns.iter().all(|(pc,i)| {
        let op = code.bytes[*pc as usize];
        match op {
            0x00 | 0x02..=0x0a | 0x10..=0x11 | 0x15..=0x16 | 0x1a..=0x21 | 0x36..=0x37 | 0x3b..=0x42
            | 0x57..=0x61 | 0x64..=0x65 | 0x68..=0x69 | 0x6c..=0x6d | 0x70..=0x71 | 0x74..=0x75
            | 0x78..=0x85 | 0x88 | 0x91..=0x94 | 0x99..=0xa4 | 0xa7 | 0xaa..=0xad | 0xc8 => true,
            0x12..=0x14 => matches!(i, Insn::Ldc(k) if match cf.pool.get(*k) {
                Ok(Constant::Integer(_) | Constant::Long(_)) => true,
                Ok(Constant::String{..}) => strings, _ => false,
            }),
            0x01 | 0x19 | 0x2a..=0x2d | 0x3a | 0x4b..=0x4e | 0xa5..=0xa6 | 0xb0 | 0xc6..=0xc7 => strings,
            0xb6 if strings => reference(&cf.pool,i).ok().flatten().is_some_and(|m| m.owner=="java/lang/String" &&
                matches!((m.name.as_str(),m.descriptor.as_str()),("length","()I")|("charAt","(I)C")|("isEmpty","()Z")|("equals","(Ljava/lang/Object;)Z"))),
            0xb8 if calls => reference(&cf.pool,i).ok().flatten().is_some_and(|m| m.owner == cf.name &&
                cf.method(&m.name,&m.descriptor).is_some_and(|target| profile(cf,target,strings,true,active,memo))),
            _ => false,
        }
    });
    active.remove(&key);
    memo.insert(key,ok);
    ok
}

fn details(bytes: &[u8], compact: bool) -> Result<Value, Error> {
    let cf = ClassFile::parse(bytes)?;
    let mut methods = Vec::new();
    for m in &cf.methods {
        let mut row = json!({"name":m.name,"descriptor":m.descriptor,"access":m.access,"signature":descriptor(&m.descriptor)?,
            "parameterNames":m.parameter_names(&cf.pool),"methodParameters":m.reflective_parameter_names(&cf.pool),
            "bridge":m.is_bridge(),"synthetic":m.is_synthetic(),"static":m.is_static(),"public":m.is_public(),
            "line":m.first_line(),"instructions":instructions(&cf,m)?,
            "exceptionTable":[],"lineNumberTable":[],"localVariableTable":[]});
        if let Some(code) = &m.code {
            row["codeSha256"] = json!(sha256_hex(&code.bytes));
            row["maxStack"] = json!(code.max_stack);
            row["maxLocals"] = json!(code.max_locals);
            if !compact { row["bytecode"] = json!(hex(&code.bytes)); }
            row["lineNumberTable"] = json!(code.line_numbers);
            row["localVariableTable"] = json!(code.local_variables.iter().map(|v| json!({
                "startPc":v.start_pc,"length":v.length,"name":v.name,"descriptor":v.descriptor,"index":v.index})).collect::<Vec<_>>());
            row["exceptionTable"] = json!(code.exception_table.iter().map(|h|json!({
                "startPc":h.start_pc,"endPc":h.end_pc,"handlerPc":h.handler_pc,"catchType":h.catch_type})).collect::<Vec<_>>());
        }
        if !compact {
            let test = |strings,calls| profile(&cf,m,strings,calls,&mut BTreeSet::new(),&mut BTreeMap::new());
            row["profiles"] = json!({"local-integral":test(false,false),"closed-scalar-string":test(true,true),
                "static-integral-closure":test(false,true)});
        }
        methods.push(row);
    }
    let fields = cf.fields.iter().map(|f|json!({"name":f.name,"descriptor":f.descriptor,"access":f.access})).collect::<Vec<_>>();
    let mut refs = Vec::new();
    let mut pool = Vec::new();
    for (index,c) in cf.pool.entries().iter().enumerate().filter(|(_,c)| c.tag()!=0) {
        if !compact { pool.push(pool_item(&cf.pool,index as u16)?); }
        if matches!(c.tag(),9..=11) {
            let mut r = member(&cf.pool.member(index as u16)?);
            r["index"] = json!(index);
            r["tag"] = json!(c.tag());
            refs.push(r);
        }
    }
    let mut result = json!({"class":cf.name,"sha256":sha256_hex(bytes),"major":cf.major,"minor":cf.minor,
        "featureNeeded":cf.major.saturating_sub(44),"access":cf.access,"super":cf.super_class,"interfaces":cf.interfaces,
        "sourceFile":cf.source_file(),"methods":methods,"fields":fields,"references":refs,"typeReferences":type_refs(&cf)?,
        "poolSha256":sha256_hex(&bytes[10..cf.pool.end]),"poolEnd":cf.pool.end,
        "attributesOffset":bytes.len()-2-cf.attributes.iter().map(|a|6+a.data.len()).sum::<usize>()});
    if !compact {
        result["constantPool"] = json!(pool);
        result["bootstrapMethods"] = json!(cf.bootstrap_methods()?);
    }
    Ok(result)
}

pub(crate) fn path(entries: &[PathBuf], release: Option<u32>) -> Result<ClassPath, Error> {
    let mut cp = ClassPath::new();
    for path in entries { cp.add(path)?; }
    let cp = cp.with_default_jdk();
    Ok(if release.is_some() { cp.bound_to(release) } else { cp })
}

fn inventory(q: &Query, cp: &ClassPath) -> Result<Value, Error> {
    let mut jars = Vec::new();
    let mut owners: BTreeMap<String,Vec<usize>> = BTreeMap::new();
    for (index,p) in q.classpath.iter().enumerate() {
        let mut physical = BTreeMap::new();
        let mut maximum = None;
        let mut add = |name:&str, bytes:&[u8]| {
            if !name.starts_with("META-INF/versions/") && bytes.starts_with(&[0xca,0xfe,0xba,0xbe]) && bytes.len() >= 8 {
                let feature = u16::from_be_bytes([bytes[6],bytes[7]]).saturating_sub(44);
                maximum = Some(maximum.map_or(feature, |n:u16| n.max(feature)));
            }
            physical.insert(name.to_owned(), sha256_hex(bytes));
        };
        if p.is_file() {
            let zip = crate::zip::ZipArchive::open(p)?;
            if zip.duplicate_names { return Err(Error::new(format!("duplicate entry in {}",p.display()))); }
            for name in zip.names().filter(|n| n.ends_with(".class")) {
                add(name.strip_suffix(".class").unwrap(), &zip.read(name)?.unwrap());
            }
        } else {
            let mut one = ClassPath::new();
            one.add(p)?;
            for n in one.application_class_names()? {
                if let Some(b) = one.application_bytes(&n)? { add(&n,&b); }
            }
        }
        let mut info = json!({"path":p,"featureNeeded":maximum,"physical":physical});
        if let Some((manifest, entries)) = cp.logical_entries(index) {
            for key in entries.keys().filter_map(|n| n.strip_suffix(".class")) {
                owners.entry(key.to_owned()).or_default().push(index);
            }
            info["manifest"] = json!(manifest);
            info["effective"] = json!(entries);
        } else {
            for key in physical.keys() { owners.entry(key.clone()).or_default().push(index); }
        }
        jars.push(info);
    }
    owners.retain(|n,v| v.len()>1 && !n.ends_with("module-info"));
    Ok(json!({"entries":jars,"duplicates":owners}))
}

pub fn answer(q: &Query) -> Result<Value, Error> {
    if q.schema.as_deref().is_some_and(|s| s != SCHEMA) { return Err(Error::new("unsupported inspect schema")); }
    let cp = path(&q.classpath,q.release)?;
    let mut result = json!({"schema":SCHEMA,"boundRelease":cp.bound_release()});
    if !q.code.is_empty() {
        let mut chunks = Vec::new();
        for encoded in &q.code {
            let raw = unhex(encoded)?;
            let mut items = Vec::new();
            for (pc,_) in crate::classfile::bytecode::decode(&raw)? {
                items.push((pc,raw[pc as usize]));
            }
            chunks.push(items);
        }
        result["boundaries"] = json!(chunks);
    }
    if q.inventory { result["inventory"] = inventory(q,&cp)?; }
    let mut rows = Vec::new();
    for f in &q.files { rows.push(details(&std::fs::read(f)?,q.compact)?); }
    for data in &q.class_bytes { rows.push(details(&unhex(data)?,q.compact)?); }
    let mut names = q.classes.clone();
    if q.all { names.extend(cp.application_class_names()?.into_iter().collect::<BTreeSet<_>>()); }
    for requested in names {
        let name = requested.replace('.',"/");
        if !crate::class_bindings::safe_name(&name) { return Err(Error::new("invalid class name")); }
        let (bytes,binding) = match cp.bind(&name) {
            Ok(b) => (cp.bound_bytes(&b)?, json!(b)),
            Err(r) => {
                if let Some(bytes) = cp.bootstrap_bytes(&name)?.filter(|_| !cp.is_application(&name)) {
                    (bytes,json!({"origin":"bootstrap","javaHome":crate::classpath::binding_java_home()}))
                } else { rows.push(json!({"class":name,"refused":r})); continue; }
            }
        };
        let mut row = details(&bytes,q.compact)?;
        if row["class"] != name { return Err(Error::new("class name does not match selected entry")); }
        row["binding"] = binding;
        rows.push(row);
    }
    result["memberAtPc"] = json!(q.member_at_pc.iter().map(|loc| {
        let name = loc.class.replace('.',"/");
        let row = rows.iter().find(|r| r["class"] == name)?;
        if loc.pool_sha256.as_ref().is_some_and(|v| row["poolSha256"] != *v) { return None; }
        let m = row["methods"].as_array()?.iter().find(|m| m["name"] == loc.method && m["descriptor"] == loc.descriptor)?;
        if loc.code_sha256.as_ref().is_some_and(|v| m["codeSha256"] != *v) { return None; }
        let insn = m["instructions"].as_array()?.iter().find(|i| i["pc"] == loc.pc && i["member"].is_object())?;
        Some(insn.clone())
    }).collect::<Vec<_>>());
    result["descriptors"] = Value::Array(q.descriptors.iter().map(|s| descriptor(s)).collect::<Result<Vec<_>,_>>()?);
    result["classes"] = Value::Array(rows);
    Ok(result)
}
const MNEMONICS: [&str; 202] = [
    "nop", "aconst_null", "iconst_m1", "iconst_0", "iconst_1", "iconst_2", "iconst_3", "iconst_4",
    "iconst_5", "lconst_0", "lconst_1", "fconst_0", "fconst_1", "fconst_2", "dconst_0", "dconst_1",
    "bipush", "sipush", "ldc", "ldc_w", "ldc2_w", "iload", "lload", "fload",
    "dload", "aload", "iload_0", "iload_1", "iload_2", "iload_3", "lload_0", "lload_1",
    "lload_2", "lload_3", "fload_0", "fload_1", "fload_2", "fload_3", "dload_0", "dload_1",
    "dload_2", "dload_3", "aload_0", "aload_1", "aload_2", "aload_3", "iaload", "laload",
    "faload", "daload", "aaload", "baload", "caload", "saload", "istore", "lstore",
    "fstore", "dstore", "astore", "istore_0", "istore_1", "istore_2", "istore_3", "lstore_0",
    "lstore_1", "lstore_2", "lstore_3", "fstore_0", "fstore_1", "fstore_2", "fstore_3", "dstore_0",
    "dstore_1", "dstore_2", "dstore_3", "astore_0", "astore_1", "astore_2", "astore_3", "iastore",
    "lastore", "fastore", "dastore", "aastore", "bastore", "castore", "sastore", "pop",
    "pop2", "dup", "dup_x1", "dup_x2", "dup2", "dup2_x1", "dup2_x2", "swap",
    "iadd", "ladd", "fadd", "dadd", "isub", "lsub", "fsub", "dsub",
    "imul", "lmul", "fmul", "dmul", "idiv", "ldiv", "fdiv", "ddiv",
    "irem", "lrem", "frem", "drem", "ineg", "lneg", "fneg", "dneg",
    "ishl", "lshl", "ishr", "lshr", "iushr", "lushr", "iand", "land",
    "ior", "lor", "ixor", "lxor", "iinc", "i2l", "i2f", "i2d",
    "l2i", "l2f", "l2d", "f2i", "f2l", "f2d", "d2i", "d2l",
    "d2f", "i2b", "i2c", "i2s", "lcmp", "fcmpl", "fcmpg", "dcmpl",
    "dcmpg", "ifeq", "ifne", "iflt", "ifge", "ifgt", "ifle", "if_icmpeq",
    "if_icmpne", "if_icmplt", "if_icmpge", "if_icmpgt", "if_icmple", "if_acmpeq", "if_acmpne", "goto",
    "jsr", "ret", "tableswitch", "lookupswitch", "ireturn", "lreturn", "freturn", "dreturn",
    "areturn", "return", "getstatic", "putstatic", "getfield", "putfield", "invokevirtual", "invokespecial",
    "invokestatic", "invokeinterface", "invokedynamic", "new", "newarray", "anewarray", "arraylength", "athrow",
    "checkcast", "instanceof", "monitorenter", "monitorexit", "wide", "multianewarray", "ifnull", "ifnonnull",
    "goto_w", "jsr_w",
];

