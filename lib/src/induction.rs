//! Induction over JVM array loops with a 32-bit cursor and independent array
//! cells. Every control-flow edge is followed, or a VC rules it out. There is
//! no fixed array length bound, and signed Java arithmetic is retained.
use crate::classfile::{ArithOp, ArrayKind, ClassFile, Cond, Insn, Kind, Method};
use crate::classpath::ClassPath;
use crate::digest::sha256_hex;
use crate::Error;
use serde_json::{json,Value};
use std::collections::{BTreeMap,BTreeSet};
use std::fmt::Write;
use std::path::Path;
use std::process::{Command,Stdio};

pub const SCHEMA:&str = "jvmcontract-array-induction/v1";
const ZERO:&str = "#x00000000";
const ONE:&str = "#x00000001";
const NEG_ONE:&str = "#xffffffff";
const BV:&str = "(_ BitVec 32)";

fn require(ok:bool,reason:impl Into<String>) -> Result<(),Error> {
    if ok {Ok(())} else {Err(Error::new(reason))}
}

fn both(args:&[String])->String {
    match args { []=>"true".into(), [one]=>one.clone(), _=>format!("(and {})",args.join(" ")) }
}

fn between(lo:&str,x:&str,hi:&str)->String {
    format!("(and (bvsle {lo} {x}) (bvslt {x} {hi}))")
}

fn word(n:i32)->String { format!("#x{:08x}",n as u32) }

#[derive(Clone)]
struct State {
    locals:BTreeMap<u16,String>,
    stack:Vec<String>,
    heap:String,
    path:Vec<String>,
}

impl State {
    fn new(values:&[(u16,&str)],path:Vec<String>)->Self {
        Self{locals:values.iter().map(|(k,v)|(*k,v.to_string())).collect(),stack:vec![],heap:"initial".into(),path}
    }
    fn local(&self,slot:u16)->Result<&str,Error> {
        self.locals.get(&slot).map(String::as_str).ok_or_else(||Error::new(format!("unbound local {slot}")))
    }
    fn pop(&mut self)->Result<String,Error> {
        self.stack.pop().ok_or_else(||Error::new("operand stack underflow"))
    }
}

#[derive(PartialEq,Eq)]
enum Exit { Head, Value, Void }

struct Body<'a> {
    class:&'a ClassFile,
    method:&'a Method,
    code:Vec<(u32,Insn)>,
}

impl<'a> Body<'a> {
    fn new(class:&'a ClassFile,name:&str,desc:&str)->Result<Self,Error> {
        let method=class.method(name,desc).ok_or_else(||Error::new(format!("method {name}{desc} is absent")))?;
        let code=method.code.as_ref().ok_or_else(||Error::new("method has no bytecode"))?;
        require(method.is_static() && method.access & 0x20 == 0 && code.exception_table.is_empty(),
            "need an unsynchronized static method without exception handlers")?;
        Ok(Self{class,method,code:code.instructions()?})
    }
    fn op(&self,pc:u32)->Result<&'static str,Error>{
        crate::class_inspect::opcode(self.method.code.as_ref().unwrap().bytes[pc as usize])
    }
}

struct Proof {
    first:bool,
    bits:u32,
    slot:u16,
    domain:Vec<String>,
    vcs:Vec<(String,String,String)>,
    steps:usize,
}

impl Proof {
    fn vc(&mut self,name:impl Into<String>,state:&State,conclusion:String) {
        self.vcs.push((name.into(),both(&state.path),conclusion));
    }

    fn invariant(&self,state:&State)->Result<String,Error>{
        let i=state.local(self.slot)?;
        let a=&state.heap;
        if self.first {
            Ok(format!("(and (bvsle {ZERO} {i}) (bvsle {i} length) (= {a} initial) (=> {} (distinct (select {a} k) target)))",between(ZERO,"k",i)))
        } else {
            Ok(format!("(and (bvsle from {i}) (bvsle {i} to) (=> {} (= (select {a} k) (ite {} value (select initial k)))))",
                between(ZERO,"k","length"),between("from","k",i)))
        }
    }

    fn walk(&mut self,body:&Body<'_>,entry:State,start:u32,stop:Option<u32>,helper:bool)
        ->Result<Vec<(Exit,State)>,Error>{
        let mut todo=vec![(start,entry,BTreeSet::new())];
        let mut exits=vec![];
        while let Some((mut pc,mut state,mut seen))=todo.pop(){
            loop {
                if Some(pc)==stop { exits.push((Exit::Head,state)); break; }
                self.steps+=1;
                require(self.steps<=16384 && seen.insert(pc),format!("cycle or traversal limit at {pc}"))?;
                let at=body.code.binary_search_by_key(&pc,|i|i.0).map_err(|_|Error::new(format!("invalid branch to {pc}")))?;
                let next=body.code.get(at+1).map_or(u32::MAX,|i|i.0);
                let insn=&body.code[at].1;
                match insn {
                    Insn::Load(Kind::Int|Kind::Long|Kind::Ref,i)=>state.stack.push(state.local(*i)?.to_owned()),
                    Insn::Store(Kind::Int|Kind::Long|Kind::Ref,i)=>{ let v=state.pop()?; state.locals.insert(*i,v); }
                    Insn::IConst(n)=>state.stack.push(word(*n)),
                    Insn::Arith(op @ (ArithOp::Add|ArithOp::Sub),Kind::Int)=>{
                        let r=state.pop()?;
                        let l=state.pop()?;
                        let op=if *op==ArithOp::Add {"bvadd"} else {"bvsub"};
                        state.stack.push(format!("({op} {l} {r})"));
                    }
                    Insn::IInc(i,n)=>{
                        let term=format!("(bvadd {} {})",state.local(*i)?,word(*n as i32));
                        state.locals.insert(*i,term);
                    }
                    Insn::Cmp(c) if c.kind==Kind::Long && self.bits==64=>{
                        let r=state.pop()?;
                        let l=state.pop()?;
                        state.stack.push(format!("(ite (= {l} {r}) {ZERO} (ite (bvslt {l} {r}) {NEG_ONE} {ONE}))"));
                    }
                    Insn::ArrayLength=>{
                        require(state.pop()?=="@array","unbound array length")?;
                        state.stack.push("length".into());
                    }
                    Insn::ArrayLoad(ArrayKind::Int|ArrayKind::Long) | Insn::ArrayStore(ArrayKind::Int)=>{
                        require(matches!(insn,Insn::ArrayLoad(ArrayKind::Long))==(self.bits==64),"array cell width differs")?;
                        let write=matches!(insn,Insn::ArrayStore(_));
                        let value=if write {Some(state.pop()?)} else {None};
                        let index=state.pop()?;
                        require(state.pop()?=="@array","unbound array reference")?;
                        self.vc(format!("safe array access at {pc}"),&state,between(ZERO,&index,"length"));
                        if let Some(v)=value { state.heap=format!("(store {} {index} {v})",state.heap); }
                        else {state.stack.push(format!("(select {} {index})",state.heap));}
                    }
                    Insn::If(cond,target)|Insn::IfICmp(cond,target)=>{
                        let r=if matches!(insn,Insn::If(..)) {ZERO.to_string()} else {state.pop()?};
                        let l=state.pop()?;
                        let op=match cond {Cond::Eq=>"=",Cond::Ne=>"distinct",Cond::Lt=>"bvslt",Cond::Le=>"bvsle",Cond::Gt=>"bvsgt",Cond::Ge=>"bvsge"};
                        let guard=format!("({op} {l} {r})");
                        let mut no=state.clone();
                        no.path.push(format!("(not {guard})"));
                        todo.push((next,no,seen.clone()));
                        state.path.push(guard);
                        pc=*target;
                        continue;
                    }
                    Insn::Goto(target)=>{pc=*target;continue;}
                    Insn::Return(k @ (None | Some(Kind::Int)))=>{
                        require(state.stack.len()==usize::from(k.is_some()),"unexpected return stack")?;
                        exits.push((if k.is_some(){Exit::Value}else{Exit::Void},state));
                        break;
                    }
                    Insn::InvokeStatic(i) if !helper=>{
                        let m=body.class.pool.member(*i)?;
                        require(m.owner==body.class.name && m.descriptor=="(III)V" && state.stack.len()>=3,
                            "unsupported range-check helper")?;
                        let called=Body::new(body.class,&m.name,&m.descriptor)?;
                        require(!called.code.iter().any(|(_,i)|matches!(i,Insn::InvokeStatic(_))),"nested range-check helper")?;
                        let args=state.stack.split_off(state.stack.len()-3);
                        let mut inner=State::new(&[],state.path.clone());
                        inner.heap=state.heap.clone();
                        inner.locals=args.into_iter().enumerate().map(|(i,v)|(i as u16,v)).collect();
                        for (kind,end) in self.walk(&called,inner,0,None,true)?.into_iter().rev(){
                            require(kind==Exit::Void,"helper did not return void")?;
                            let resumed=State{path:end.path,heap:end.heap,..state.clone()};
                            todo.push((next,resumed,seen.clone()));
                        }
                        break;
                    }
                    _=>{
                        // A rejecting branch may allocate an exception, but it
                        // must be impossible under the stated precondition.
                        self.vc(format!("unreachable {} at {pc} in {}#{}{}",body.op(pc)?,body.class.name,body.method.name,body.method.descriptor),&state,"false".into());
                        break;
                    }
                }
                pc=next;
            }
        }
        Ok(exits)
    }

    fn generate<'a>(&mut self,entry:Body<'a>)->Result<Body<'a>,Error>{
        let desc=entry.method.descriptor.as_str();
        self.domain=vec![format!("(bvsle {ZERO} length)")];
        let (body,initial)=if self.first {
            let wide=desc=="([JJ)I";
            require(wide || desc=="([II)I","first-index requires an int or long array and matching target")?;
            let expected=if wide {Kind::Long} else {Kind::Int};
            let ops:Vec<_>=entry.code.iter().map(|(_,i)|i.clone()).collect();
            let [Insn::Load(Kind::Ref,0),Insn::Load(kind,1),Insn::IConst(0),Insn::Load(Kind::Ref,0),
                Insn::ArrayLength,Insn::InvokeStatic(index),Insn::Return(Some(Kind::Int))]=ops.as_slice()
                else{return Err(Error::new("entry must forward the array and target with [0,length) bounds"));};
            let m=entry.class.pool.member(*index)?;
            require(*kind==expected && m.owner==entry.class.name && m.descriptor==if wide{"([JJII)I"}else{"([IIII)I"},
                "search helper or forwarded argument type differs")?;
            self.bits=if wide{64}else{32};
            let start=if wide{3}else{2};
            (Body::new(entry.class,&m.name,&m.descriptor)?,State::new(&[(0,"@array"),(1,"target"),(start,ZERO),(start+1,"length")],self.domain.clone()))
        }else{
            require(desc=="([IIII)V","range-fill requires ([IIII)V")?;
            self.domain.extend([format!("(bvsle {ZERO} from)"),"(bvsle from to)".into(),"(bvsle to length)".into()]);
            (entry,State::new(&[(0,"@array"),(1,"from"),(2,"to"),(3,"value")],self.domain.clone()))
        };
        let back=body.code.iter().filter_map(|(pc,ins)|match ins {Insn::Goto(t) if t<=pc=>Some(*t),_=>None}).collect::<Vec<_>>();
        let updates=body.code.iter().filter_map(|(_,ins)|match ins {Insn::IInc(i,_)=>Some(*i),_=>None}).collect::<Vec<_>>();
        require(back.len()==1 && updates.len()==1,"expected one back edge and one integral cursor")?;
        let head=back[0];
        self.slot=updates[0];
        require(!initial.locals.contains_key(&self.slot) && !(self.bits==64 && self.slot==2),"cursor aliases an input")?;
        let pos=body.code.iter().position(|(pc,i)|*pc==head && *i==Insn::Load(Kind::Int,self.slot))
            .ok_or_else(||Error::new("the head does not load the selected cursor"))?;
        let begin=body.code.get(pos+1).ok_or_else(||Error::new("incomplete loop"))?.0;
        let base=self.walk(&body,initial,0,Some(head),false)?;
        require(!base.is_empty(),"no path reaches the loop")?;
        for (kind,mut st) in base {
            require(kind==Exit::Head && st.stack.is_empty() && st.heap=="initial","unexpected entry effect or path")?;
            self.vc("entry establishes invariant",&st,self.invariant(&st)?);
            st.locals.insert(self.slot,"cursor".into());
            st.heap="heap".into();
            st.path.push(self.invariant(&st)?);
            let saved=st.locals.clone();
            st.stack.push("cursor".into());
            let exits=self.walk(&body,st,begin,Some(head),false)?;
            require(exits.iter().any(|(k,_)|*k==Exit::Head) && exits.iter().any(|(k,_)|*k!=Exit::Head),"loop lacks a return or back edge")?;
            for (kind,end) in exits {
                match kind {
                    Exit::Head=>{
                        let mut locals=end.locals.clone();
                        locals.insert(self.slot,"cursor".into());
                        require(end.stack.is_empty() && locals==saved,"untracked locals or stack across the back edge")?;
                        self.vc("iteration preserves invariant",&end,self.invariant(&end)?);
                        let upper=if self.first {"length"}else{"to"};
                        let after=format!("(bvsub {upper} {})",end.local(self.slot)?);
                        let before=format!("(bvsub {upper} cursor)");
                        self.vc("nonnegative strictly decreasing Java-int variant",&end,
                            format!("(and (bvsle {ZERO} {after}) (bvslt {after} {before}) (bvsle {ZERO} {before}))"));
                    }
                    Exit::Value if self.first=>{
                        let v=&end.stack[0];
                        let absent=format!("(and (= {v} {NEG_ONE}) (=> {} (distinct (select initial k) target)))",between(ZERO,"k","length"));
                        let first=format!("(and {} (= (select initial {v}) target) (=> {} (distinct (select initial k) target)))",
                            between(ZERO,v,"length"),between(ZERO,"k",v));
                        self.vc("return the earliest match or minus one",&end,format!("(or {absent} {first})"));
                        self.vc("preserve the input heap",&end,format!("(= {} initial)",end.heap));
                    }
                    Exit::Void if !self.first=>{
                        self.vc("return with exactly the range written",&end,format!(
                            "(=> {} (= (select {} k) (ite {} value (select initial k))))",between(ZERO,"k","length"),end.heap,between("from","k","to")));
                    }
                    _=>return Err(Error::new("unexpected return type")),
                }
            }
        }
        Ok(body)
    }

    fn caller(&mut self,body:&Body<'_>,target:(&str,&str,&str))->Result<Value,Error>{
        require(!self.first && body.method.descriptor=="([I[IIIII)I","expected a range caller over two int arrays")?;
        let mut calls=body.code.iter().enumerate().filter_map(|(i,(pc,ins))| match ins {
            Insn::InvokeStatic(index)=>Some((i,*pc,*index)), _=>None
        });
        let (at,pc,idx)=calls.next().ok_or_else(||Error::new("caller does not call the helper"))?;
        let m=body.class.pool.member(idx)?;
        require(calls.next().is_none() && (m.owner.as_str(),m.name.as_str(),m.descriptor.as_str())==target,"mismatched helper")?;
        let [(_,Insn::Load(Kind::Ref,1)),(_,Insn::Load(Kind::Int,5)),(read,Insn::ArrayLoad(ArrayKind::Int)),(_,Insn::Return(Some(Kind::Int)))]
            =&body.code[at+1..] else {return Err(Error::new("expected a read of the observed index of the second root"));};
        let mut admitted=self.domain.clone();
        admitted.extend([format!("(bvsle {ZERO} otherLength)"),between(ZERO,"k","otherLength"),"(=> aliases (= length otherLength))".into()]);
        let entry=State::new(&[(0,"@array"),(1,"@other"),(2,"from"),(3,"to"),(4,"value"),(5,"k")],admitted);
        let paths=self.walk(body,entry.clone(),0,Some(pc),false)?;
        require(!paths.is_empty(),"no path reaches the helper")?;
        for (kind,mut st) in paths {
            require(kind==Exit::Head && st.stack.len()==4 && st.stack[0]=="@array" && st.heap=="initial" && st.locals==entry.locals,
                "unexpected caller stack, heap or locals")?;
            let (lo,hi,v)=(&st.stack[1],&st.stack[2],&st.stack[3]);
            let pre=format!("(and (bvsle {ZERO} {lo}) (bvsle {lo} {hi}) (bvsle {hi} length))");
            self.vc("caller establishes the helper precondition",&st,pre.clone());
            st.path.push(pre);
            st.path.push(format!("(=> {} (= (select heap k) (ite {} {v} (select initial k))))",
                between(ZERO,"k","length"),between(lo,"k",hi)));
            let observed="(ite aliases (select heap k) (select otherInitial k))";
            let old="(ite aliases (select initial k) (select otherInitial k))";
            let wanted=format!("(ite (and aliases {}) value {old})",between("from","k","to"));
            self.vc("caller read follows from the proved frame",&st,format!("(= {observed} {wanted})"));
        }
        Ok(json!({"invocationPc":pc,"observationPc":read}))
    }

    fn script(&self)->(String,Vec<Value>){
        let cell=format!("(_ BitVec {})",self.bits);
        let mut smt=String::from("(set-logic QF_ABV)\n");
        for name in ["length","cursor","target","k","from","to","value"] {
            let sort=if matches!(name,"target"|"value"){&cell}else{BV};
            writeln!(smt,"(declare-const {name} {sort})").unwrap();
        }
        for name in ["initial","heap","otherInitial"] {
            writeln!(smt,"(declare-const {name} (Array {BV} {cell}))").unwrap();
        }
        writeln!(smt,"(declare-const otherLength {BV})\n(declare-const aliases Bool)").unwrap();
        let mut rows=vec![];
        let mut add=|label:&str,condition:String,answer:&str|{
            writeln!(smt,"; VC {}\n(push 1)\n(assert {condition})\n(check-sat)\n(pop 1)",rows.len()).unwrap();
            rows.push(json!({"name":label,"expected":answer}));
        };
        add("nonempty input domain",both(&self.domain),"sat");
        let mut maximal=self.domain.clone();
        maximal.push("(= length #x7fffffff)".into());
        add("maximal signed length admitted",both(&maximal),"sat");
        if self.bits==64 {
            let mut terms=self.domain.clone();
            terms.push(format!("(bvslt {ZERO} length)"));
            terms.push(format!("(distinct (select initial {ZERO}) target)"));
            terms.push(format!("(= ((_ extract 31 0) (select initial {ZERO})) ((_ extract 31 0) target))"));
            add("distinct elements can have identical low 32 bits",both(&terms),"sat");
        }
        for (name,path,conclusion) in &self.vcs {
            add(name,format!("(and {path} (not {conclusion}))"),"unsat");
        }
        (smt,rows)
    }
}

fn signature(text:&str)->Result<(String,&str,&str),Error>{
    let (owner,target)=text.split_once('#').ok_or_else(||Error::new("expected Class#method(descriptor)"))?;
    let (name,desc)=target.split_at(target.find('(').ok_or_else(||Error::new("missing JVM descriptor"))?);
    let owner=owner.replace('.',"/");
    require(crate::class_bindings::safe_name(&owner) && !name.is_empty(),"invalid entry")?;
    Ok((owner,name,desc))
}

fn platform_initializer(cf:&ClassFile)->Result<bool,Error>{
    if cf.name!="java/util/Arrays" || cf.super_class.as_deref()!=Some("java/lang/Object") || !cf.interfaces.is_empty() {return Ok(false);}
    let init=Body::new(cf,"<clinit>","()V")?;
    let [(_,Insn::Ldc(i)),(_,Insn::InvokeVirtual(invoke)),(_,Insn::If(Cond::Ne,else_pc)),
        (_,Insn::IConst(1)),(_,Insn::Goto(end)),(zero,Insn::IConst(0)),(store,Insn::PutStatic(index)),(_,Insn::Return(None))]
        =init.code.as_slice() else {return Ok(false);};
    let call=cf.pool.member(*invoke)?;
    let field=cf.pool.member(*index)?;
    Ok(cf.pool.class_name(*i)?==cf.name && else_pc==zero && end==store
        && (call.owner.as_str(),call.name.as_str(),call.descriptor.as_str())==("java/lang/Class","desiredAssertionStatus","()Z")
        && field.owner==cf.name && field.name=="$assertionsDisabled" && field.descriptor=="Z"
        && cf.field(&field.name).is_some_and(|f|f.is_static() && f.is_final() && f.descriptor=="Z"))
}

fn qualified(cp:&ClassPath,name:&str,records:&mut BTreeMap<String,Value>)->Result<ClassFile,Error>{
    let mut pending=vec![name.to_owned()];
    let mut checked=BTreeSet::new();
    let mut selected=None;
    while let Some(n)=pending.pop(){
        if !checked.insert(n.clone()) || n=="java/lang/Object" { continue; }
        require(crate::class_bindings::safe_name(&n),"invalid owner in initializer chain")?;
        let (bytes,origin)=if n.starts_with("java/") {
            let image=cp.bootstrap_bytes(&n)?.ok_or_else(||Error::new(format!("no JDK class {n}")))?;
            (image,json!("bootstrap"))
        } else {
            let binding=cp.bind(&n).map_err(|e|Error::new(e.reason))?;
            require(binding.shadowed.is_empty(),format!("ambiguous class {n}"))?;
            (cp.bound_bytes(&binding)?,json!(binding))
        };
        let cf=ClassFile::parse(&bytes)?;
        require(cf.name==n,"class name mismatch")?;
        let has_init=cf.method("<clinit>","()V").is_some();
        require(!has_init || platform_initializer(&cf)?,format!("unqualified initializer on {n}"))?;
        records.insert(n.clone(),json!({"sha256":sha256_hex(&bytes),"origin":origin,
            "initializer":if has_init {"assertion switch only"}else{"absent"}}));
        pending.extend(cf.interfaces.iter().cloned());
        pending.extend(cf.super_class.iter().cloned());
        if n==name {selected=Some(cf);}
    }
    selected.ok_or_else(||Error::new("no array entry class"))
}

pub fn induce(cp:&ClassPath,entry:&str,rule:&str,caller:Option<&str>,work:&Path,seconds:u64,emit_only:bool)->Result<Value,Error>{
    require(matches!(rule,"first-index"|"range-fill") && seconds>0,"expected first-index or range-fill and positive timeout")?;
    let (owner,name,desc)=signature(entry)?;
    let mut records=BTreeMap::new();
    let class=qualified(cp,&owner,&mut records)?;
    let mut proof=Proof{first:rule=="first-index",bits:32,slot:0,domain:vec![],vcs:vec![],steps:0};
    let body=proof.generate(Body::new(&class,name,desc)?)?;
    let mut checked=Value::Null;
    if let Some(text)=caller {
        let (host,m,d)=signature(text)?;
        let caller=qualified(cp,&host,&mut records)?;
        require(caller.super_class.as_deref()==Some("java/lang/Object") && caller.interfaces.is_empty() &&
            class.access & crate::classfile::flags::PUBLIC != 0 && class.method(name,desc).is_some_and(Method::is_public),
            "unqualified caller or inaccessible callee")?;
        checked=proof.caller(&Body::new(&caller,m,d)?,(&owner,name,desc))?;
    }
    let (script,mut rows)=proof.script();
    std::fs::create_dir_all(work)?;
    let file=work.join("obligations.smt2");
    std::fs::write(&file,&script)?;
    let mut solver=Value::Null;
    let mut status="generated";
    if !emit_only {
        let binary=crate::congruence::solver().ok_or_else(|| Error::new("Z3 is unavailable"))?;
        let output=tempfile::NamedTempFile::new()?;
        let mut child=Command::new(&binary).args(["-smt2"]).arg(&file).stdin(Stdio::null())
            .stdout(output.reopen()?).stderr(Stdio::null()).spawn()?;
        require(crate::deadline::wait_child(&mut child,std::time::Duration::from_secs(seconds))?,"Z3 deadline reached")?;
        require(child.wait()?.success(),"Z3 rejected the generated formula")?;
        let answers=std::fs::read_to_string(output.path())?;
        require(answers.split_whitespace().count()==rows.len(),"incomplete Z3 answers")?;
        for (r,a) in rows.iter_mut().zip(answers.split_whitespace()){
            require(matches!(a,"sat"|"unsat"|"unknown"),"malformed solver response")?;
            r["obtained"]=json!(a);
        }
        solver=json!({"version":crate::congruence::version(&binary),"sha256":crate::digest::sha256_reader(std::fs::File::open(binary)?)?});
        status=if rows.iter().all(|r|r["obtained"]==r["expected"]) {"established"} else {"unresolved"};
    }
    let trace=body.code.iter().map(|(pc,ins)|Ok(json!({"pc":pc,"op":body.op(*pc)?,"instruction":format!("{ins:?}")})))
        .collect::<Result<Vec<_>,Error>>()?;
    Ok(json!({"schema":SCHEMA,"entry":entry,"rule":rule,"domain":proof.domain,"heapCellBits":proof.bits,"indexBits":32,
        "entryCaller":caller,"caller":checked,"classes":records,"bytecode":trace,"obligations":rows,
        "certificateSha256":sha256_hex(script.as_bytes()),"solver":solver,"status":status,
        "premise":"non-null allocated arrays, signed Java lengths, selected classes already linked and initialized"}))
}

