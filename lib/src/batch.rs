//! Independent native checks over one deployment. Only application class
//! lookup and the explicitly requested initializer snapshot are shared.
//! A fresh proof, solver, deadline and work directory belong to each item.

use crate::classfile::writer::{ClassWriter, CodeBuilder, MethodWriter};
use crate::classfile::{flags, Kind, Type};
use crate::classpath::ClassPath;
use crate::harness::expr::{self, Param};
use crate::interp::Value as Java;
use crate::{observed, proof_wire, property, Error};
use serde::Deserialize;
use serde_json::{json, Value};
use std::path::Path;
use std::time::Instant;

const LIMIT: usize = 32_700;
const CALLS: &str = "verificationselectors/Calls";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Claim {
    id: String,
    target: String,
    assume: Option<String>,
    assert: String,
}

#[derive(Debug, Deserialize, Clone, Copy)]
#[serde(deny_unknown_fields)]
pub struct Interval {
    lo: i32,
    hi: i32,
}

/// Closed intervals, including the upper endpoint. Use a wider cursor so a
/// final interval ending at Integer.MAX_VALUE cannot wrap around.
fn cover(lo: i32, hi: i32, cells: &[Interval]) -> Result<(), Error> {
    if lo > hi || cells.is_empty() || cells.len() > LIMIT {
        return Err(Error::new("empty, reversed or oversized partition"));
    }
    let mut next = i64::from(lo);
    for cell in cells {
        if i64::from(cell.lo) != next || cell.hi < cell.lo || cell.hi > hi {
            return Err(Error::new(format!("gap, overlap or reversed partition at {next}")));
        }
        next = i64::from(cell.hi) + 1;
    }
    if next != i64::from(hi) + 1 { return Err(Error::new(format!("uncovered value {next}"))); }
    Ok(())
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "lowercase", deny_unknown_fields)]
pub enum Plan {
    Selectors { lo: i32, hi: i32, #[serde(default)] emit_only: bool },
    Intervals { lo: i32, hi: i32, cells: Vec<Interval> },
    Claims { items: Vec<Claim> },
}

impl Plan {
    pub fn read(path: &Path) -> Result<Self, Error> {
        let mut value: Value = if path == Path::new("-") {
            serde_json::from_reader(std::io::stdin().lock())
        } else {
            serde_json::from_reader(std::fs::File::open(path)?)
        }.map_err(|e| Error::new(e.to_string()))?;
        if value.as_object_mut().and_then(|o| o.remove("schema")) != Some(json!("jvmcontract-batch/v1")) {
            return Err(Error::new("expected jvmcontract-batch/v1"));
        }
        serde_json::from_value(value).map_err(|e| Error::new(e.to_string()))
    }

    pub fn range(text: &str, split: bool) -> Result<Self, Error> {
        let invalid = || Error::new("use LO:HI for selectors or LO:HI:SIZE to split a closed signed int interval");
        let numbers = text.split(':').map(str::parse::<i32>).collect::<Result<Vec<_>, _>>().map_err(|_| invalid())?;
        match *numbers.as_slice() {
            [lo, hi] if !split && lo <= hi => Ok(Self::Selectors { lo, hi, emit_only: false }),
            [lo, hi, size] if split && size > 0 && lo <= hi => {
                let count = (i64::from(hi) - i64::from(lo)) / i64::from(size) + 1;
                if count > LIMIT as i64 { return Err(invalid()); }
                let cells = (0..count).map(|i| {
                    let begin = i64::from(lo) + i * i64::from(size);
                    Interval { lo: begin as i32, hi: (begin + i64::from(size) - 1).min(i64::from(hi)) as i32 }
                }).collect();
                Ok(Self::Intervals { lo, hi, cells })
            }
            _ => Err(invalid()),
        }
    }
}

pub(crate) struct Prepared<'a> {
    pub classes: ClassPath,
    pub runtime: ClassPath,
    pub observed: &'a observed::Observations,
}

fn load(options: &property::Options) -> Result<ClassPath, Error> {
    let mut cp = ClassPath::new();
    for entry in options.classes.iter().chain(&options.classpath) { cp.add(entry)?; }
    Ok(cp)
}

fn parameter(cp: &ClassPath, target: &str) -> Result<(String, String, String, bool, String), Error> {
    let (owner, name) = crate::verifier::parse_target(target).ok_or_else(|| Error::new("missing batch target"))?;
    let class = cp.application(&owner)?.ok_or_else(|| Error::new("missing batch class"))?;
    let m = crate::verifier::select_method(&class, target).map_err(Error::new)?;
    if !m.is_static() || !m.is_public() || class.access & flags::PUBLIC == 0
        || m.parsed_descriptor()?.params != [Type::Int] {
        return Err(Error::new("partition requires a public static method with one int parameter"));
    }
    let names = m.parameter_names(&class.pool);
    Ok((owner, name, names[0].clone(), class.is_interface(), m.descriptor.clone()))
}

fn selector_name(i: i32) -> String {
    if i < 0 { format!("m{}", i.unsigned_abs()) } else { format!("p{i}") }
}

fn emit(w: &mut ClassWriter, value: i32, call: Option<(u16, &str)>, admitted: bool) {
    let mut code = CodeBuilder::new();
    let descriptor = if let Some((call, desc)) = call {
        if i16::try_from(value).is_ok() { code.iconst(value); }
        else { code.ldc(w.pool.integer(value)); }
        code.op_u16(0xb8, call);
        desc
    } else {
        code.iconst(i32::from(admitted));
        "()I"
    };
    code.return_(Some(Kind::Int));
    w.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: selector_name(value),
                                 descriptor: descriptor.into(), code: Some(code) });
}

fn specialize(options: &mut property::Options, root: &Path, lo: i32, hi: i32, emit_only: bool) -> Result<(Vec<Claim>, Value), Error> {
    if lo > hi || i64::from(hi) - i64::from(lo) >= LIMIT as i64 { return Err(Error::new("invalid selector count")); }
    let cp = load(options)?;
    if cp.exists(CALLS) || cp.exists("verificationselectors/Admission") {
        return Err(Error::new("specialization would shadow an application class"));
    }
    // select_method understands Java parameter lists. A JVM descriptor also
    // specifies the return type, which must agree with the selected member.
    let target = options.target.trim();
    let descriptor_at = target.find('(').filter(|_| !target.ends_with(')'));
    let by_parameter = descriptor_at.map(|at| format!("{}(int)", &target[..at]));
    let (owner, name, param, interface, target_desc) = parameter(&cp, by_parameter.as_deref().unwrap_or(target))?;
    if descriptor_at.is_some_and(|at| target[at..] != target_desc) {
        return Err(Error::new(format!("selector target {target} does not match descriptor {target_desc}")));
    }
    let (call_desc, required_post) = match target_desc.as_str() {
        "(I)I" => ("()I", "result == 1"),
        "(I)Z" => ("()Z", "result"),
        _ => return Err(Error::new("constant selectors need an (I)I or (I)Z target")),
    };
    let guard = options.assume.as_deref().unwrap_or("true");
    let predicate = expr::parse(guard, &[Param { name: param.clone(), ty: Type::Int, slot: 0 }])?;
    let mut calls = ClassWriter::new(CALLS);
    let mut admission = ClassWriter::new("verificationselectors/Admission");
    for writer in [&mut calls, &mut admission] { writer.major = 52; writer.default_constructor(); }
    let digest = crate::digest::sha256_hex(format!("{param}\n{guard}").as_bytes());
    admission.source_file = Some(format!("guard-{digest}"));
    let reference = if interface { calls.pool.interface_method_ref(&owner, &name, &target_desc) }
        else { calls.pool.method_ref(&owner, &name, &target_desc) };
    let mut items = Vec::new();
    let mut admitted = Vec::new();
    let post = options.assert.clone().ok_or_else(|| Error::new("selector needs an assertion over result"))?;
    // The caller supplies the postcondition on the constant call's result.
    // Reject expressions involving the original input or another invocation.
    if post != required_post {
        return Err(Error::new(format!("selector specialization for {target_desc} requires {required_post}")));
    }
    for i in lo..=hi {
        let yes = match expr::eval(&predicate, &[Java::Int(i)])? {
            Java::Int(0) => false,
            Java::Int(1) => true,
            _ => return Err(Error::new("selector admission did not evaluate to a Boolean")),
        };
        emit(&mut calls, i, Some((reference, call_desc)), yes);
        emit(&mut admission, i, None, yes);
        if yes {
            admitted.push(i);
            if !emit_only {
                items.push(Claim { id: i.to_string(), target: format!("verificationselectors.Calls#{}()", selector_name(i)),
                                   assume: None, assert: post.clone() });
            }
        }
    }
    if admitted.is_empty() { return Err(Error::new("empty selector domain")); }
    let classes = root.join("specialization");
    let package = classes.join("verificationselectors");
    std::fs::create_dir(&classes)?;
    std::fs::create_dir(&package)?;
    let (a, c) = (admission.to_bytes(), calls.to_bytes());
    std::fs::write(package.join("Admission.class"), &a)?;
    std::fs::write(package.join("Calls.class"), &c)?;
    options.classes.insert(0, classes);
    Ok((items, json!({"lo":lo,"hi":hi,"entry":options.target,"descriptor":target_desc,"interface":interface,
        "parameter":param,"guard":guard,"admitted":admitted,"callsSha256":crate::digest::sha256_hex(&c),
        "admissionSha256":crate::digest::sha256_hex(&a),"emitOnly":emit_only})))
}

fn claims(options: &mut property::Options, root: &Path, plan: Plan) -> Result<(Vec<Claim>, Value), Error> {
    match plan {
        Plan::Selectors { lo, hi, emit_only } => specialize(options, root, lo, hi, emit_only),
        Plan::Intervals { lo, hi, cells } => {
            cover(lo, hi, &cells)?;
            let (_, _, param, ..) = parameter(&load(options)?, &options.target)?;
            let original = options.assume.as_deref().unwrap_or("true");
            let post = options.assert.clone().ok_or_else(|| Error::new("intervals require an assertion"))?;
            let items = cells.iter().map(|c| {
                let bound = if c.hi == i32::MAX { format!("<= {}", c.hi) } else { format!("< {}", c.hi + 1) };
                let prefix = if original.contains("||") || original.contains('?') { format!("({original})") } else { original.to_owned() };
                Claim { id: format!("{}:{}", c.lo, c.hi), target: options.target.clone(),
                        assume: Some(format!("{prefix} && {param} >= {} && {param} {bound}", c.lo)),
                        assert: post.clone() }
            }).collect();
            Ok((items, json!({"lo":lo,"hi":hi,"entry":options.target,"parameter":param,"guard":original})))
        }
        Plan::Claims { items } => {
            if items.is_empty() || items.len() > LIMIT { return Err(Error::new("invalid batch length")); }
            let mut seen = std::collections::BTreeSet::new();
            if items.iter().any(|c| c.id.is_empty() || !seen.insert(&c.id)) {
                return Err(Error::new("claims require distinct nonempty IDs"));
            }
            if !options.target.is_empty() || options.assert.is_some() || options.assume.is_some() {
                return Err(Error::new("a claims request supplies its own targets and predicates"));
            }
            Ok((items, Value::Null))
        }
    }
}

/// Each worker owns its parser caches. Archive contents and image indexes
/// share immutable storage across workers. Results are returned in input order.
pub fn run(mut options: property::Options, plan: Plan, workers: usize) -> Result<(Value, i32), Error> {
    if !(1..=64).contains(&workers) || options.engine != crate::Engine::Native
        || options.gaps != crate::bmc::gaps::GapMode::Strict || options.confirm || options.cache.is_some()
        || options.report.is_some() || options.previous.is_some() || options.lemmas.is_some()
        || options.contracts.is_some() || options.plan.is_some() || !options.throws.is_empty()
        || !options.nullable.is_empty() || !options.may_alias.is_empty() || options.writes.is_some()
        || options.decreases.is_some() || options.search_startup_witness || !options.stand_ins.is_empty()
        || options.observed_runtime != Default::default() {
        return Err(Error::new("batch requires ordinary strict native claims, no report or proof cache, and 1..64 workers"));
    }
    let root = options.work.clone().ok_or_else(|| Error::new("set --work to a fresh batch directory"))?;
    std::fs::create_dir_all(&root)?;
    let (items, partition) = claims(&mut options, &root, plan)?;
    let entries: Vec<_> = options.classes.iter().chain(&options.classpath).cloned().collect();
    if std::env::var_os("JVMCONTRACT_TRANSCRIPTS").is_some() && workers > 1 {
        return Err(Error::new("transcript recording requires a single worker"));
    }
    let binding = load(&options)?.lookup_digest()?;
    let observed = observed::observe(&options.observed_initializers, &entries, &root)?;
    let count = workers.min(items.len());
    let mut results = Vec::new();
    let next = &std::sync::atomic::AtomicUsize::new(0);
    std::thread::scope(|scope| -> Result<(), Error> {
        let mut handles = Vec::new();
        for _ in 0..count {
            let (items, base, observed, root) = (&items, &options, &observed, &root);
            handles.push(scope.spawn(move || -> Result<Vec<_>, Error> {
                let cp = Prepared { classes: load(base)?, runtime: load(base)?.with_default_jdk(), observed };
                let mut rows = Vec::new();
                loop {
                    let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    let Some(claim) = items.get(i) else { break };
                    let mut o = base.clone();
                    o.target = claim.target.clone();
                    o.assume = claim.assume.clone();
                    o.assert = Some(claim.assert.clone());
                    let dir = root.join(format!("item-{i}"));
                    std::fs::create_dir(&dir)?;
                    o.work = Some(dir);
                    let started = Instant::now();
                    let result = property::run_prepared(&o, &cp)?;
                    let elapsed = started.elapsed().as_secs_f64();
                    let exit = result.verdict.exit_code();
                    rows.push((i, exit, json!({"id":claim.id, "seconds":elapsed, "exit":exit,
                        "outcome":proof_wire::versioned(&result)})));
                }
                Ok(rows)
            }));
        }
        for h in handles {
            results.extend(h.join().map_err(|_| Error::new("batch worker stopped"))??);
        }
        Ok(())
    })?;
    if results.len() != items.len() || binding != load(&options)?.lookup_digest()? {
        return Err(Error::new("incomplete batch or deployment changed during run"));
    }
    results.sort_by_key(|r| r.0);
    let code = results.iter().map(|r| r.1).max().unwrap_or(0);
    let rows: Vec<_> = results.into_iter().map(|r| r.2).collect();
    Ok((json!({"schema":"jvmcontract-batch-result/v1", "deployment":binding,"partition":partition,
              "workers":count,"items":rows}), code))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn partition_checks_both_edges_and_every_join_without_wrapping() {
        let c = |lo, hi| Interval { lo, hi };
        assert!(cover(i32::MIN, i32::MAX, &[c(i32::MIN, -1), c(0, i32::MAX)]).is_ok());
        for bad in [vec![], vec![c(1,4)], vec![c(0,3)], vec![c(0,2),c(2,4)],
                    vec![c(0,1),c(3,4)], vec![c(0,1),c(2,1),c(2,4)], vec![c(0,5)]] {
            assert!(cover(0, 4, &bad).is_err());
        }
        assert!(Plan::range("-2147483648:2147483647:1", true).is_err());
        assert!(Plan::range("0:2:0", true).is_err());
    }

    #[test]
    fn selector_workers_preserve_signed_order_fresh_solvers_and_a_false_control() {
        let dir = tempfile::tempdir().unwrap();
        let classes = dir.path().join("input");
        std::fs::create_dir(&classes).unwrap();
        let mut writer = ClassWriter::new("Case");
        let mut code = CodeBuilder::new();
        code.max_locals = 1;
        code.load(Kind::Int, 0);
        code.return_(Some(Kind::Int));
        writer.methods.push(MethodWriter { access: flags::PUBLIC | flags::STATIC, name: "value".into(),
                                          descriptor: "(I)I".into(), code: Some(code) });
        std::fs::write(classes.join("Case.class"), writer.to_bytes()).unwrap();
        let mut options = property::Options::new(&[classes], "Case#value(int)");
        options.work = Some(dir.path().join("work"));
        options.engine = crate::Engine::Native;
        options.gaps = crate::bmc::gaps::GapMode::Strict;
        options.assert = Some("result == 1".into());
        let (data, exit) = run(options, Plan::range("-1:1", false).unwrap(), 2).unwrap();
        assert_eq!(exit, 1);
        assert_eq!(data["partition"]["admitted"], json!([-1,0,1]));
        let rows = data["items"].as_array().unwrap();
        assert_eq!(rows.len(), 3);
        for (row, (id, verdict)) in rows.iter().zip([("-1","violation"),("0","violation"),("1","verified")]) {
            assert_eq!(row["id"], id);
            assert_eq!(row["outcome"]["verdict"], verdict, "{row}");
            assert_eq!(row["outcome"]["wire_version"], proof_wire::VERSION);
        }
    }

    #[test]
    fn boolean_predicate_specialization_supports_interfaces_sparse_guards_and_negative_selectors() {
        let dir = tempfile::tempdir().unwrap();
        let classes = dir.path().join("input");
        std::fs::create_dir(&classes).unwrap();
        let mut iface = ClassWriter::new("Law");
        iface.major = 52;
        iface.access = flags::PUBLIC | flags::INTERFACE | flags::ABSTRACT;
        let mut code = CodeBuilder::new();
        code.max_locals = 1;
        let nope = code.label();
        code.load(Kind::Int, 0);
        code.iconst(1);
        code.if_icmp(crate::classfile::Cond::Eq, nope);
        code.iconst(1);
        code.return_(Some(Kind::Int));
        code.bind(nope);
        code.iconst(0);
        code.return_(Some(Kind::Int));
        iface.methods.push(MethodWriter {
            access: flags::PUBLIC | flags::STATIC,
            name: "holds".into(),
            descriptor: "(I)Z".into(),
            code: Some(code),
        });
        std::fs::write(classes.join("Law.class"), iface.to_bytes()).unwrap();

        // Wrong postcondition (`result == 1`) must be rejected for `(I)Z`.
        let mut bad = property::Options::new(std::slice::from_ref(&classes), "Law#holds(int)");
        bad.work = Some(dir.path().join("bad-work"));
        bad.engine = crate::Engine::Native;
        bad.gaps = crate::bmc::gaps::GapMode::Strict;
        bad.assume = Some("arg0 == 1 || arg0 == 5".into());
        bad.assert = Some("result == 1".into());
        assert!(run(bad, Plan::range("0:6", false).unwrap(), 1).is_err());

        // Sparse guard with negative selector: `arg0 == -2 || arg0 == 1 || arg0 == 5`.
        let mut options = property::Options::new(&[classes], "Law#holds(int)");
        let work = dir.path().join("work");
        options.work = Some(work.clone());
        options.engine = crate::Engine::Native;
        options.gaps = crate::bmc::gaps::GapMode::Strict;
        options.assume = Some("arg0 == -2 || arg0 == 1 || arg0 == 5".into());
        options.assert = Some("result".into());
        for suffix in ["(I)I", "(int)bad"] {
            let mut wrong = options.clone();
            wrong.target = format!("Law#holds{suffix}");
            let err = run(wrong, Plan::range("-3:6", false).unwrap(), 1).unwrap_err();
            assert!(err.to_string().contains("does not match descriptor (I)Z"), "{err}");
        }
        options.target = "Law#holds(I)Z".into();
        let (data, exit) = run(options, Plan::range("-3:6", false).unwrap(), 2).unwrap();
        assert_eq!(exit, 1);
        assert_eq!(data["partition"]["descriptor"], "(I)Z");
        assert_eq!(data["partition"]["interface"], true);
        assert_eq!(data["partition"]["admitted"], json!([-2, 1, 5]));

        let calls_bytes = std::fs::read(work.join("specialization/verificationselectors/Calls.class")).unwrap();
        let calls_cf = crate::classfile::ClassFile::parse(&calls_bytes).unwrap();
        assert!(calls_cf.method("m2", "()Z").is_some());
        assert!(calls_cf.method("p1", "()Z").is_some());
        assert!(calls_cf.method("p5", "()Z").is_some());
        let admission_bytes = std::fs::read(work.join("specialization/verificationselectors/Admission.class")).unwrap();
        let admission_cf = crate::classfile::ClassFile::parse(&admission_bytes).unwrap();
        assert!(admission_cf.method("m2", "()I").is_some());
        assert!(admission_cf.method("p1", "()I").is_some());

        let rows = data["items"].as_array().unwrap();
        assert_eq!(rows.len(), 3);
        for (row, (id, verdict)) in rows.iter().zip([("-2", "verified"), ("1", "violation"), ("5", "verified")]) {
            assert_eq!(row["id"], id);
            assert_eq!(row["outcome"]["assert"], "result");
            assert_eq!(row["outcome"]["verdict"], verdict, "{row}");
        }
    }
}
