//! Native SAT assurance, anchored to the request and execution retained by
//! the caller. A replay of a solver is insufficient evidence for UNSAT. Each
//! query needs an LRAT proof checked against the original prefix and units.
use crate::{digest::sha256_hex as digest, zip::ZipArchive, Error};
use serde::Serialize;
use serde_json::{json,Value};
use std::collections::{BTreeMap,BTreeSet};
use std::path::{Path,PathBuf};
use std::io::{Read,Write,Seek};
use std::fs;
use std::process::{Command,Stdio};

const CADICAL: &str = "0fabbda6d757d7076ca003c8e9ffadd4ef893c3cacaabcf5986c415e0de74ec4";
const CAKE: &str = "c14ff49853e890436d6a2fbf66a85b9492dad1dcd2d76254f16a89f2236c8a54";
pub const SCHEMA: &str = "jvmcontract-lrat/v1";

#[derive(Debug,Clone,PartialEq,Serialize)]
#[serde(rename_all="camelCase")]
pub struct Pass {
    pub schema: &'static str,
    pub calls: String,
    pub clauses: u64,
    pub ending: String,
    pub native_log: PathBuf,
    pub native_log_sha256: String,
    pub transcript: PathBuf,
    pub transcript_sha256: String,
}

impl Pass {
    pub(super) fn capture(out: &super::Outcome, log:&Path) -> Result<Option<Self>,Error> {
        let Some(path) = &out.transcript else { return Ok(None); };
        let Some(calls) = &out.call_boundary else { return Ok(None); };
        if calls.len() as u64 != out.solves { return Err(Error::new("incomplete native answer sequence")); }
        Ok(Some(Pass {schema:"jvmcontract-native-pass/v1",calls:calls.clone(),clauses:out.clauses,
            ending:format!("{:?}",out.verdict).to_lowercase(),
            native_log:fs::canonicalize(log)?,native_log_sha256:digest(&fs::read(log)?),
            transcript:fs::canonicalize(path)?,transcript_sha256:crate::digest::sha256_reader(fs::File::open(path)?)?}))
    }
}

fn require(condition: bool, text: impl Into<String>) -> Result<(), Error> {
    if condition { Ok(()) } else { Err(Error::new(text)) }
}

fn string<'a>(row: &'a Value, key:&str) -> Result<&'a str, Error> {
    row[key].as_str().ok_or_else(|| Error::new(format!("expected string {key}")))
}

fn parse(bytes: &[u8]) -> Result<Value, Error> {
    serde_json::from_slice(bytes).map_err(|e|Error::new(format!("invalid evidence JSON: {e}")))
}

// Historical identities use sorted keys, ASCII-escaped code units and compact separators.
pub(crate) fn identity(row: &Value) -> String {
    use std::fmt::Write;
    fn encode(row:&Value, s:&mut String) {
        match row {
            Value::Object(map) => {
                s.push('{');
                for (i,(k,v)) in map.iter().enumerate() {
                    if i!=0 { s.push(','); }
                    encode(&Value::String(k.clone()),s);
                    s.push(':');
                    encode(v,s);
                }
                s.push('}');
            }
            Value::Array(items) => {
                s.push('[');
                for (i,v) in items.iter().enumerate() {
                    if i!=0 { s.push(','); }
                    encode(v,s);
                }
                s.push(']');
            }
            Value::Number(n) if n.is_f64() => {
                let rendered = format!("{:?}",n.as_f64().unwrap());
                if let Some((first, exponent)) = rendered.split_once('e') {
                    write!(s,"{first}e{:+03}",exponent.parse::<i32>().unwrap()).unwrap();
                } else { s.push_str(&rendered); }
            }
            _ => for u in row.to_string().encode_utf16() {
                if u < 127 { s.push(u as u8 as char); }
                else { write!(s,"\\u{u:04x}").unwrap(); }
            },
        }
    }
    let mut s = String::new();
    encode(row,&mut s);
    digest(s.as_bytes())
}

struct Query {
    prefix: usize,
    units: Vec<i32>,
    status: String,
}

fn dimacs(clauses: &[Vec<i32>], units:&[i32]) -> Vec<u8> {
    let largest = clauses.iter().flatten().chain(units).map(|x|x.unsigned_abs()).max().unwrap_or(0);
    let mut bytes = format!("p cnf {largest} {}\n",clauses.len()+units.len()).into_bytes();
    for row in clauses {
        for lit in row { write!(&mut bytes,"{lit} ").unwrap(); }
        bytes.extend(b"0\n");
    }
    for unit in units { writeln!(&mut bytes,"{unit} 0").unwrap(); }
    bytes
}

fn events(raw: &[u8], pass:&Value, mut consume: impl FnMut(Value,&[u8])->Result<(),Error>) -> Result<(),Error> {
    let id = string(pass,"id")?;
    require(digest(raw)==pass["transcriptSha256"],format!("{id}: transcript digest"))?;
    let text = std::str::from_utf8(raw).map_err(|_|Error::new("invalid transcript encoding"))?;
    let mut header = false;
    let mut pending = None;
    let mut clauses = Vec::new();
    let mut queries = Vec::new();
    let mut models = BTreeMap::new();
    let mut footer = false;
    for (n,line) in text.lines().enumerate() {
        require(!footer,"data after native transcript footer")?;
        if let Some(rest) = line.strip_prefix("c end: ") {
            let mut words = rest.split_whitespace();
            let count = words.next().and_then(|s|s.parse::<usize>().ok());
            require(words.next()==Some("clauses,"),"bad transcript footer")?;
            let calls = words.next().and_then(|s|s.parse::<usize>().ok());
            require(words.next()==Some("calls;"),"bad transcript footer")?;
            let end = words.next().unwrap_or("").trim_end_matches(':').to_lowercase();
            require(count==Some(clauses.len()) && calls==Some(queries.len())
                && pass["clauses"].as_u64()==Some(clauses.len() as u64) && pass["ending"]==end,
                format!("{id}: transcript footer differs from native pass"))?;
            footer=true;
        } else if line=="p inccnf" && !header { header=true; }
        else if let Some(answer) = line.strip_prefix("c answer ") {
            let units = pending.take().ok_or_else(|| Error::new("answer without a solve"))?;
            let status = answer.split_whitespace().next().unwrap_or("").to_owned();
            require(matches!(status.as_str(),"sat"|"unsat"),"solver returned unknown or interrupted")?;
            queries.push(Query{prefix:clauses.len(),units,status});
        } else if let Some(rest)=line.strip_prefix("c model ") {
            let (index,bits)=rest.split_once(' ').ok_or_else(|| Error::new("missing SAT assignment"))?;
            let index=index.parse::<usize>().map_err(|_|Error::new("invalid model number"))?;
            require(bits.bytes().all(|b| matches!(b,b'0'|b'1')) && models.insert(index,bits.as_bytes()).is_none(),
                "malformed or repeated SAT model")?;
        } else if !line.starts_with('c') && !line.is_empty() {
            require(header && pending.is_none(),"interleaved or headerless formula")?;
            let solve=line.starts_with("a ");
            let literals=super::transcript::parse_lits(line.split_whitespace().skip(usize::from(solve)),n+1).map_err(Error::new)?;
            if solve { pending=Some(literals); } else { clauses.push(literals); }
        }
    }
    require(header && footer && pending.is_none(),"incomplete transcript")?;
    require(matches!(string(pass,"ending")?,"verified"|"violation"),"native pass ended without a verdict")?;
    let mut calls=0;
    for (index,decision) in string(pass,"calls")?.bytes().enumerate() {
        let attempt = index+1;
        let key = format!("{id}/{attempt}");
        let status = match decision { b'S'=>"sat",b'U'=>"unsat",b'F'=>"constant-false",_=>return Err(Error::new("unknown solver call")) };
        let mut row = json!({"key":key,"attempt":attempt,"status":status});
        if decision==b'F' { consume(row,&[])?; continue; }
        let q=queries.get(calls).ok_or_else(|| Error::new(format!("{key}: missing recorded call")))?;
        calls+=1;
        require(q.status==status,format!("{key}: call boundary differs"))?;
        let active=&clauses[..q.prefix];
        if decision==b'S' {
            let model=models.remove(&calls).ok_or_else(||Error::new(format!("{key}: missing original SAT assignment")))?;
            let holds=|lit:&i32| model.get(lit.unsigned_abs() as usize - 1).is_some_and(|&b| (b==b'1')==(*lit>0));
            require(q.units.iter().all(holds) && active.iter().all(|clause|clause.iter().any(holds)),
                format!("{key}: original SAT assignment violates prefix or assumption units"))?;
            row["modelSha256"]=json!(digest(model));
        }
        let formula=dimacs(active,&q.units);
        row["call"]=json!(calls);
        row["clausePrefix"]=json!(q.prefix);
        row["assumptionUnits"]=json!(q.units);
        row["formulaSha256"]=json!(digest(&formula));
        consume(row,&formula)?;
    }
    require(calls==queries.len() && models.is_empty(),format!("{id}: unmatched model or call"))
}

// Write the bundle once, publishing no partial or overwritten archive. Refuse
// a bundle beyond the writer's 32-bit directory limits instead of wrapping.
struct Pack {
    file: tempfile::NamedTempFile,
    directory: Vec<u8>,
    count: u16,
}

impl Pack {
    fn new(target: &Path) -> Result<Self,Error> {
        let parent = target.parent().filter(|p| !p.as_os_str().is_empty()).unwrap_or(Path::new("."));
        Ok(Self{file:tempfile::NamedTempFile::new_in(parent)?,directory:vec![],count:0})
    }

    fn add(&mut self, name:&str, raw:&[u8]) -> Result<(),Error> {
        let err = || Error::new("evidence exceeds writer limits");
        let len = u16::try_from(name.len()).map_err(|_|err())?;
        let at = u32::try_from(self.file.stream_position()?).map_err(|_|err())?;
        let mut crc = flate2::Crc::new();
        crc.update(raw);
        let mut encoder=flate2::write::DeflateEncoder::new(Vec::new(),flate2::Compression::fast());
        encoder.write_all(raw)?;
        let data = encoder.finish()?;
        let mut header = vec![20,0,0,0,8,0,0,0,33,0];
        header.extend(crc.sum().to_le_bytes());
        for n in [data.len(),raw.len()] {
            header.extend(u32::try_from(n).map_err(|_|err())?.to_le_bytes());
        }
        header.extend(len.to_le_bytes());
        header.extend(0u16.to_le_bytes());
        self.file.write_all(b"PK\x03\x04")?;
        self.file.write_all(&header)?;
        self.file.write_all(name.as_bytes())?;
        self.file.write_all(&data)?;
        self.directory.extend(b"PK\x01\x02\x14\x00");
        self.directory.extend(&header);
        self.directory.extend([0;10]);
        self.directory.extend(at.to_le_bytes());
        self.directory.extend(name.as_bytes());
        self.count=self.count.checked_add(1).ok_or_else(err)?;
        Ok(())
    }

    fn seal(mut self,target:&Path) -> Result<(),Error> {
        let at=self.file.stream_position()?;
        require(at+(self.directory.len() as u64) < u32::MAX as u64,"ZIP64 evidence writing is unsupported")?;
        self.file.write_all(&self.directory)?;
        self.file.write_all(b"PK\x05\x06\0\0\0\0")?;
        for _ in 0..2 { self.file.write_all(&self.count.to_le_bytes())?; }
        self.file.write_all(&(self.directory.len() as u32).to_le_bytes())?;
        self.file.write_all(&(at as u32).to_le_bytes())?;
        self.file.write_all(&[0,0])?;
        self.file.persist_noclobber(target).map_err(|e| Error::new(e.to_string()))?;
        Ok(())
    }
}

fn tool(key: &str, name: &str, expected: &str) -> Result<PathBuf,Error> {
    let path = std::env::var_os(key).map(PathBuf::from).or_else(|| std::env::var_os("HOME")
        .map(|h|PathBuf::from(h).join(".cache/in-the-loop/trusted-kernel/src").join(name)))
        .ok_or_else(||Error::new(format!("set {key}")))?;
    require(crate::digest::sha256_reader(fs::File::open(&path)?)?==expected,format!("{key} differs from its pinned digest"))?;
    Ok(fs::canonicalize(path)?)
}

fn external(program:&Path, formula:&[u8], payload: Option<&[u8]>) -> Result<Vec<u8>, Error> {
    let temp = tempfile::tempdir()?;
    let (cnf,proof) = (temp.path().join("query.cnf"),temp.path().join("query.lrat"));
    fs::write(&cnf,formula)?;
    let mut command=Command::new(program);
    let (status,line) = match payload {
        Some(bytes) => { fs::write(&proof,bytes)?; (0,"s VERIFIED UNSAT") }
        None => { command.args(["--lrat","--no-binary"]); (20,"s UNSATISFIABLE") }
    };
    let mut stdout = tempfile::tempfile()?;
    let mut child=command.current_dir(temp.path()).arg(cnf).arg(&proof).stdin(Stdio::null())
        .stdout(stdout.try_clone()?).stderr(Stdio::null()).spawn()?;
    require(crate::deadline::wait_child(&mut child,std::time::Duration::from_secs(120))?,"LRAT tool timed out")?;
    stdout.rewind()?;
    let mut answer=String::new();
    stdout.read_to_string(&mut answer)?;
    require(child.wait()?.code()==Some(status) && answer.lines().any(|s|s==line),
        format!("{} did not establish {line}",program.display()))?;
    Ok(if payload.is_some() { vec![] } else { fs::read(proof)? })
}

fn passes<'a>(request:&Value,boundary:&'a Value) -> Result<&'a [Value],Error> {
    let ordinary=&boundary["ordinary"];
    require(boundary["schema"]=="native-sat-boundary/v1" && boundary["requestSha256"]==identity(request)
        && request["schema"]=="native-sat-request/v1" && !string(request,"run")?.is_empty()
        && request["run"]==ordinary["execution"],"boundary belongs to another request or execution")?;
    require(matches!(string(ordinary,"status")?,"established"|"refuted") &&
            ordinary["conclusion"]["vacuous"]!=true,"no eligible non-vacuous ordinary verdict")?;
    if ordinary["status"]=="refuted" {
        require(ordinary["jvmReplay"].as_array().is_some_and(|list|list.iter().any(|r|r["by"]=="jvm" && r["reproduced"]==true)),
            "ordinary refutation lacks a reproduced original JVM witness")?;
    }
    let passes=boundary["passes"].as_array().filter(|p|!p.is_empty()).ok_or_else(||Error::new("no native passes"))?;
    let mut seen=BTreeSet::new();
    for pass in passes {
        let id=string(pass,"id")?;
        require(!id.is_empty() && !id.contains(['/', '\\','\0']) && id.is_ascii() && seen.insert(id),"invalid or duplicate pass id")?;
    }
    Ok(passes)
}

pub fn certify(request:&Value,boundary:&Value,streams:&[PathBuf],target:&Path) -> Result<Value, Error> {
    let runs=passes(request,boundary)?;
    require(streams.len()==runs.len(),"native pass count differs from capture")?;
    let mut pack=Pack::new(target)?;
    let mut rows=Vec::new();
    let mut generator=None;
    for (pass,source) in runs.iter().zip(streams) {
        let raw=fs::read(source)?;
        pack.add(&format!("traces/{}.icnf",string(pass,"id")?),&raw)?;
        events(&raw,pass,|mut event,formula| {
            if event["status"]=="unsat" {
                if generator.is_none() { generator=Some(tool("KERNEL_CADICAL","cadical-1.9.5/build/cadical",CADICAL)?); }
                let proof=external(generator.as_ref().unwrap(),formula,None)?;
                pack.add(&format!("proofs/{}.lrat",string(&event,"key")?),&proof)?;
                event["proofSha256"]=json!(digest(&proof));
            }
            rows.push(event);
            Ok(())
        })?;
    }
    let manifest=json!({"schema":"native-sat-evidence/v1","requestSha256":identity(request),
        "boundarySha256":identity(boundary),"generatorSha256":generator.map(|_|CADICAL),"events":rows});
    pack.add("manifest.json",manifest.to_string().as_bytes())?;
    pack.seal(target)?;
    Ok(json!({"schema":SCHEMA,"status":"generated","events":rows.len(),"boundarySha256":identity(boundary)}))
}

pub fn verify(request:&Value,boundary:&Value,target:&Path) -> Result<Value,Error> {
    let runs=passes(request,boundary)?;
    let pack=ZipArchive::open(target)?;
    require(!pack.duplicate_names,"duplicate file in the evidence bundle")?;
    let read=|name:&str| -> Result<Vec<u8>, Error> {
        require(pack.contains(name),format!("missing {name}"))?;
        // Validate the wire container independently of the request-level hashes.
        pack.member_digest(name)?;
        pack.read(name)?.ok_or_else(||Error::new(format!("missing {name}")))
    };
    let manifest=parse(&read("manifest.json")?)?;
    require(manifest["schema"]=="native-sat-evidence/v1" && manifest["requestSha256"]==identity(request)
        && manifest["boundarySha256"]==identity(boundary),"bundle belongs to another request or execution")?;
    let mut rows=manifest["events"].as_array().ok_or_else(|| Error::new("missing event list"))?.iter();
    let mut required=BTreeSet::from(["manifest.json".to_owned()]);
    let mut counts=BTreeMap::<String,usize>::new();
    let mut results=Vec::new();
    let mut checker=None;
    for pass in runs {
        let id=string(pass,"id")?;
        let name=format!("traces/{id}.icnf");
        let raw=read(&name)?;
        required.insert(name);
        let mut seen=BTreeMap::<String,usize>::new();
        events(&raw,pass,|expected,formula| {
            let key=string(&expected,"key")?;
            let status=string(&expected,"status")?;
            let mut row=rows.next().ok_or_else(||Error::new(format!("{key}: missing event")))?.clone();
            if status=="unsat" {
                let name=format!("proofs/{key}.lrat");
                let proof=read(&name)?;
                required.insert(name);
                let sha=row.as_object_mut().and_then(|r|r.remove("proofSha256"));
                require(sha==Some(json!(digest(&proof))),format!("{key}: proof digest"))?;
                if checker.is_none() { checker=Some(tool("KERNEL_CAKE","cake_lpr-033aad53/cake_lpr",CAKE)?); }
                external(checker.as_ref().unwrap(),formula,Some(&proof))?;
            }
            require(row==expected,format!("{key}: event differs from the native call"))?;
            *seen.entry(status.to_owned()).or_default()+=1;
            *counts.entry(status.to_owned()).or_default()+=1;
            Ok(())
        })?;
        results.push(json!({"id":id,"solverFree":!seen.contains_key("sat")&&!seen.contains_key("unsat"),
            "attempts":string(pass,"calls")?.len(),"answers":seen}));
    }
    require(rows.next().is_none() && pack.names().eq(required.iter().map(String::as_str)),"unmatched event or bundle member")?;
    require(manifest["generatorSha256"]==json!(checker.as_ref().map(|_|CADICAL)),"generator identity differs")?;
    Ok(json!({"schema":SCHEMA,"status":"checked","ordinary":boundary["ordinary"]["status"],
        "requestSha256":identity(request),"boundarySha256":identity(boundary),"checkerSha256":checker.as_ref().map(|_|CAKE),
        "unsatCoverage":if checker.is_some() {"all UNSAT answers certified"} else {"no UNSAT calls"},
        "satModelsChecked":counts.get("sat").copied().unwrap_or(0),"answers":counts,"passes":results}))
}

pub fn run(request:&Path,boundary:&Path,bundle:&Path, streams:Option<&[PathBuf]>) -> Result<Value,Error> {
    let req=parse(&fs::read(request)?)?;
    let retained=parse(&fs::read(boundary)?)?;
    match streams {
        Some(paths)=>certify(&req,&retained,paths,bundle),
        None=>verify(&req,&retained,bundle),
    }
}

