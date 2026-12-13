//! Explicit prefix and abstract-call scopes. The selector is a symbolic
//! reference in the caller's bytecode. It is matched before dynamic dispatch.
use super::*;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Debug, Clone, Default)]
pub struct Scope {
    cuts: BTreeSet<String>,
    abstracts: BTreeSet<String>,
    sink: bool,
    require_unreached: bool,
    // Visits are diagnostic only. An abstract path is not a concrete JVM witness.
    visits: std::sync::Arc<std::sync::Mutex<BTreeMap<String, usize>>>,
}

impl Scope {
    pub fn new(cuts: &[String], abstracts: &[String], sink: bool) -> Result<Self, Error> {
        let parse = |input: &[String]| -> Result<BTreeSet<String>, Error> {
            let mut result = BTreeSet::new();
            for selector in input {
                let Some((owner, name)) = selector.split_once('#') else {
                    return Err(Error::new("a boundary is Class#method"));
                };
                if owner.split(['.', '/']).chain([name]).any(|part| part.is_empty()
                    || !part.chars().all(|c| c.is_alphanumeric() || matches!(c, '_' | '$'))) {
                    return Err(Error::new(format!("invalid boundary {selector}: use Class#method without a descriptor")));
                }
                if !result.insert(format!("{}#{name}", owner.replace('.', "/"))) {
                    return Err(Error::new(format!("duplicate boundary {selector}")));
                }
            }
            Ok(result)
        };
        let (cuts, abstracts) = (parse(cuts)?, parse(abstracts)?);
        if !cuts.is_disjoint(&abstracts) { return Err(Error::new("cannot cut and abstract the same call")); }
        Ok(Self { cuts, abstracts, sink, ..Self::default() })
    }

    pub fn require_unreached(mut self, enabled: bool) -> Result<Self, Error> {
        if enabled && self.cuts.is_empty() { return Err(Error::new("--require-unreached needs --stop-at")); }
        self.require_unreached = enabled;
        Ok(self)
    }

    pub fn active(&self) -> bool { self.sink || !self.cuts.is_empty() || !self.abstracts.is_empty() }

    pub fn description(&self) -> String {
        let mut notes = Vec::new();
        for name in &self.cuts {
            notes.push(format!("--stop-at {} ends the checked prefix before the named invocation. The postcondition applies only to paths returning without this cut", name.replace('/', ".")));
        }
        if self.require_unreached { notes.push("--require-unreached requires that no path reach any cut".into()); }
        for name in &self.abstracts {
            notes.push(format!("--abstract-call {} assumes normal return with an arbitrary primitive value or void, no visible initialization or side effects", name.replace('/', ".")));
        }
        if self.sink {
            notes.push("--assume-system-out-sink assumes a fixed non-null System.out and unobservable, successful plain writes with no effects on application state".into());
        }
        notes.join(". ")
    }

    pub fn record(&self) -> serde_json::Value {
        serde_json::json!({"stopAt":self.cuts,"requireUnreached":self.require_unreached,"abstractCall":self.abstracts,"systemOutSink":self.sink,
            "dispatch":"declared invocation owner and name, all descriptors",
            "statement":self.description(),"symbolicVisits":*self.visits.lock().unwrap(),
            "visitsAreWitnesses":false})
    }

    fn visit(&self, key: String) {
        *self.visits.lock().unwrap().entry(key).or_default() += 1;
    }
}

const OUTPUT: &str = "java/lang/System";
const STREAM: &str = "java/io/PrintStream";
const WRITER: &str = "java/io/PrintWriter";
const SINK: &str = "<jvmcontract:output-sink>";

impl Engine<'_> {
    pub(super) fn output_stream(&mut self, path: &mut Path, member: &crate::classfile::MemberRef) -> bool {
        if !self.scope.sink || (member.owner.as_str(),member.name.as_str(),member.descriptor.as_str())
            != (OUTPUT,"out","Ljava/io/PrintStream;") { return false; }
        let key = (OUTPUT.to_owned(), "out".to_owned());
        let value = if let Some(value) = path.statics.get(&key) { value.clone() } else {
            let o = self.alloc(path, STREAM);
            path.objects[o].fields.insert(SINK.into(), Val::R(None));
            path.statics.insert(key, Val::R(Some(o)));
            Val::R(Some(o))
        };
        self.push(path, value);
        self.advance(path);
        true
    }

    fn scoped_write(&mut self, path: &mut Path, member: &crate::classfile::MemberRef, receiver_at: usize, o: usize) -> Option<Step> {
        if !self.scope.sink { return None; }
        let (owner, name, desc) = (member.owner.as_str(), member.name.as_str(), member.descriptor.as_str());
        let class = path.objects[o].class.as_str();
        if class == WRITER && owner == WRITER && name == "<init>" && matches!(desc, "(Ljava/io/OutputStream;)V" | "(Ljava/io/OutputStream;Z)V") {
            let Val::R(Some(stream)) = path.frames.last()?.stack.get(receiver_at + 1)? else { return None; };
            if path.objects[*stream].class != STREAM || !path.objects[*stream].fields.contains_key(SINK) { return None; }
            path.objects[o].fields.insert(SINK.into(), Val::R(None));
        } else if path.objects[o].fields.contains_key(SINK) {
            // Object and char[] overloads, formatting, error observations and
            // close can execute user code, throw or change observable state.
            if owner != class || !matches!((name, desc),
                ("print" | "println", "(I)V" | "(J)V" | "(F)V" | "(D)V" | "(C)V" | "(Z)V" | "(Ljava/lang/String;)V")
                | ("println" | "flush", "()V") | ("write", "(I)V")) {
                return Some(unsupported(format!("the output premise does not cover {owner}.{name}{desc}")));
            }
        } else { return None; }
        self.scope.visit(format!("{owner}#{name}{desc}"));
        path.frames.last_mut().unwrap().stack.truncate(receiver_at);
        self.advance(path);
        Some(Ok(None))
    }

    pub(super) fn boundary(&mut self, path: &mut Path, caller: &str, member: &crate::classfile::MemberRef,
                           receiver_at: Option<usize>) -> Option<Step> {
        if !self.scope.active() { return None; }
        // Never change the generated assertion or the initial invocation.
        if caller == crate::harness::PROPERTY_CLASS || caller == crate::harness::expr::CLAIM_CLASS { return None; }
        if let Some(slot) = receiver_at {
            if let Val::R(Some(o)) = path.frames.last()?.stack[slot] {
                if let Some(step) = self.scoped_write(path, member, slot, o) { return Some(step); }
            }
        }
        let key = format!("{}#{}", member.owner, member.name);
        let is_cut = self.scope.cuts.contains(&key);
        if !is_cut && !self.scope.abstracts.contains(&key) { return None; }
        if let Some(slot) = receiver_at {
            match path.frames.last()?.stack.get(slot)? {
                Val::R(None) => return Some(self.throw_class_only(path, "java/lang/NullPointerException")),
                Val::R(Some(_)) => {}
                _ => return Some(unsupported("boundary call has an unbound receiver")),
            }
        }
        if is_cut {
            self.scope.visit(format!("{key}{}", member.descriptor));
            if self.scope.require_unreached {
                return Some(unsupported(format!("cannot exclude a path to {key}{}", member.descriptor)));
            }
            return Some(Ok(Some(End::Returned)));
        }
        let desc = match MethodDescriptor::parse(&member.descriptor) {
            Ok(desc) => desc,
            Err(e) => return Some(unsupported(e.to_string())),
        };
        let value = match desc.ret {
            Type::Void => None,
            Type::Object(_) | Type::Array(_) => return Some(unsupported("abstract calls require primitive or void return type")),
            ref ty => {
                let bits = self.b.fresh(cell_width(ty));
                if ty.slots() == 2 { Some(Val::J(bits)) } else { Some(Val::I(self.b.extend_cell(ty, &bits))) }
            }
        };
        let stack = &mut path.frames.last_mut()?.stack;
        let Some(begin) = stack.len().checked_sub(desc.params.len() + usize::from(receiver_at.is_some())) else {
            return Some(unsupported("incomplete abstract call frame"));
        };
        stack.truncate(begin);
        if let Some(v) = value { stack.push(v); }
        self.scope.visit(format!("{key}{}", member.descriptor));
        self.advance(path);
        Some(Ok(None))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use super::super::tests::{harness, run};

    fn scoped(cp: &ClassPath, scope: &Scope) -> Outcome {
        check(cp, "Check", "check", &Options { scope: scope.clone(), ..Default::default() }).unwrap()
    }

    #[test]
    fn cuts_end_only_paths_that_reach_the_declared_boundary() {
        let key = ["foreign.Library#read".into()];
        let scope = Scope::new(&key, &[], false).unwrap();
        assert!(Scope::new(&key, &key, false).is_err());
        assert!(Scope::new(&["foreign.Library#read()I".into()], &[], false).is_err());
        for (before, verdict) in [(true, Verdict::Violation), (false, Verdict::Verified)] {
            let cp = harness("(I)V", |c, w, fail| {
                if before { c.load(Kind::Int, 0); c.if_zero(Cond::Eq, fail); }
                c.op_u16(0xb8, w.pool.method_ref("foreign/Library", "read", "()I"));
                c.if_zero(Cond::Eq, fail);
            });
            if !before {
                let strict = scope.clone().require_unreached(true).unwrap();
                assert_eq!(scoped(&cp, &strict).verdict, Verdict::Unverifiable);
            }
            let outcome = scoped(&cp, &scope);
            assert_eq!(outcome.verdict, verdict, "{:?}", outcome.problem);
        }
        assert!(scope.record()["symbolicVisits"]["foreign/Library#read()I"].as_u64().unwrap() >= 1);
    }

    #[test]
    fn cut_on_null_receiver_throws_npe_without_visiting_cut() {
        let key = ["foreign.Box#read".into()];
        let cp = harness("(I)V", |c, w, fail| {
            let box_cls = w.pool.class("foreign/Box");
            let init = w.pool.method_ref("foreign/Box", "<init>", "()V");
            let read = w.pool.method_ref("foreign/Box", "read", "()I");
            let npe = w.pool.class("java/lang/NullPointerException");
            let (start, end, caught, call) = (c.label(), c.label(), c.label(), c.label());
            // When arg0 == 0, receiver is null; otherwise a freshly allocated foreign/Box.
            c.op(0x01); c.store(Kind::Ref, 1);
            c.load(Kind::Int, 0); c.if_zero(Cond::Eq, call);
            c.op_u16(0xbb, box_cls); c.op(0x59); c.op_u16(0xb7, init); c.store(Kind::Ref, 1);
            c.bind(call);
            c.bind(start);
            c.load(Kind::Ref, 1);
            c.op_u16(0xb6, read);
            c.op(0x57);
            c.bind(end);
            c.return_(None);
            c.bind(caught);
            c.op(0x57);
            c.goto(fail);
            c.handler(start, end, caught, Some(npe));
        });
        // Add an empty foreign/Box class with a default constructor so allocation succeeds.
        let mut box_w = crate::classfile::writer::ClassWriter::new("foreign/Box");
        box_w.default_constructor();
        let dir = tempfile::tempdir().unwrap();
        std::fs::create_dir_all(dir.path().join("foreign")).unwrap();
        std::fs::write(dir.path().join("foreign/Box.class"), box_w.to_bytes()).unwrap();
        let mut cp = cp;
        cp.add(dir.path()).unwrap();

        let scope = Scope::new(&key, &[], false).unwrap();
        let outcome = scoped(&cp, &scope);
        assert_eq!(outcome.verdict, Verdict::Violation, "{:?}", outcome.problem);

        // When receiver is unconditionally null, --require-unreached must still raise NPE (no visit).
        let null_only = harness("()V", |c, w, fail| {
            let read = w.pool.method_ref("foreign/Box", "read", "()I");
            let npe = w.pool.class("java/lang/NullPointerException");
            let (start, end, caught) = (c.label(), c.label(), c.label());
            c.bind(start);
            c.op(0x01);
            c.op_u16(0xb6, read);
            c.op(0x57);
            c.bind(end);
            c.goto(fail);
            c.bind(caught);
            c.op(0x57);
            c.handler(start, end, caught, Some(npe));
        });
        let strict = Scope::new(&key, &[], false).unwrap().require_unreached(true).unwrap();
        let outcome = scoped(&null_only, &strict);
        assert_eq!(outcome.verdict, Verdict::Verified, "{:?}", outcome.problem);
        assert!(strict.record()["symbolicVisits"].as_object().unwrap().is_empty());
    }

    #[test]
    fn abstract_call_chooses_a_fresh_result_each_time_and_refuses_objects() {
        let scope = Scope::new(&[], &["Other#get".into()], false).unwrap();
        let cp = harness("()V", |c, w, fail| {
            for _ in 0..2 { c.op_u16(0xb8, w.pool.method_ref("Other", "get", "()Z")); }
            c.if_icmp(Cond::Ne, fail);
        });
        assert_eq!(scoped(&cp, &scope).verdict, Verdict::Violation);
        let cp = harness("()V", |c, w, fail| {
            c.op_u16(0xb8, w.pool.method_ref("Other", "get", "()Ljava/lang/Object;"));
            c.if_null(fail);
        });
        assert_eq!(scoped(&cp, &scope).verdict, Verdict::Unverifiable);
    }

    #[test]
    fn output_sink_rejects_observation_and_preserves_assertions() {
        let scope = Scope::new(&[], &[], true).unwrap();
        for (observe, fail_always, verdict) in [(false,false,Verdict::Verified), (false,true,Verdict::Violation), (true,false,Verdict::Unverifiable)] {
            let cp = harness("()V", |c,w,fail| {
                c.op_u16(0xb2, w.pool.field_ref(OUTPUT, "out", "Ljava/io/PrintStream;"));
                if observe {
                    c.op_u16(0xb6,w.pool.method_ref(STREAM,"checkError","()Z"));
                    c.if_zero(Cond::Ne, fail);
                } else {
                    c.iconst(1);
                    c.op_u16(0xb6,w.pool.method_ref(STREAM,"println","(I)V"));
                    if fail_always { c.goto(fail); }
                }
            });
            let result = scoped(&cp, &scope);
            assert_eq!(result.verdict, verdict, "{:?}", result.problem);
            assert_ne!(run(&cp).verdict, Verdict::Verified);
        }
    }
}
