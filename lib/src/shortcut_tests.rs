//! Compare plans and exercise replay on class files without invoking a solver.
//! The full verdict tests, controls and JVM drivers live in verification/java-shortcuts.
use std::process::Command;

use crate::classfile::{MemberRef, MethodDescriptor, Type};
use crate::classpath::ClassPath;
use crate::harness::{FieldKind, Fields, Layout, RecordType};
use crate::interp::Value;
use crate::jbmc::Argument;
use crate::{given, shared, summary, witness};

const JAVA: &str = r#"
package tiny;
interface Price { int cents(); }
abstract class Shape {}
class Amount extends Shape {
    final int c;
    Amount(int x) { c = x; }
    public int cents() {
        if (c == -2 || (c == -1 && OFFSET == 1)) throw new IllegalArgumentException();
        return c + OFFSET;
    }
}
class Net extends Amount implements Price { Net(int x) { super(x); } }
class Box { final Price price; Box(int x) { price = new Net(x); } }
class ArrayBox { final Net[] prices; ArrayBox(int x) { prices = new Net[] { new Net(x) }; } }
class Bad extends RuntimeException { public Bad() {} }
class Init { static { Cases.k = INITIAL; } static int square(int x) { return x * x; } }
interface Hook { int seed = Cases.seed(); default int f() { return 1; } }
class Parent implements Hook {}
class Child extends Parent { static int square(int x) { return x * x; } }
class Pure {
    static int square(int x) { if (x < 0) throw new Bad(); return x * x; }
    static double inverse(double x) { return 1.0 / x; }
    static int through(int x) { return inverse((double) x) > 0 ? 1 : 0; }
    static int mixed(int x) { return (int) (x * 1.5); }
    static int deep(int x) { return Child.square(x); }
    static long divide(long x) { return 10L / x; }
    static int rec(int x) { return x == 0 ? 0 : rec(x - 1) * x; }
}
public class Cases {
    public int level;
    public boolean locked;
    public void simple(int v) { level = v; }
    public void reset(int v) { level = v; locked = false; }
    public void conditional(int v) { if (v != 0) level = v; }
    public void other(Cases c, int v) { c.level = v; }
    public static int k;
    public static int seed() { k = INITIAL; return k; }
    public static Price price(int x) { return new Net(x); }
    public static Box boxed(int x) { return new Box(x); }
    public static Shape shape(int x) { return new Net(x); }
    public static void touch(Box b) {}
    public static Object opaque(int x) { return new Net(x); }
    public static Net[] array(int x) { return new Net[] { new Net(x) }; }
    public static int caught(int x) { CATCH }
    public static boolean sign(int x) { return Pure.inverse(SIGNED) > 0; }
    public static int mixed(int x) { return Pure.mixed(x) + OFFSET; }
    public static int through(int x) { return Pure.through(x) + OFFSET; }
    public static int init(int x) { return Init.square(x) + k; }
    public static int deep(int x) { return Pure.deep(x) + k; }
    public static int rec(int x) { return Pure.rec(x) + OFFSET; }
    public static long clean(long x) { return Pure.divide(x) + OFFSET; }
    public static long message(long x) {
        try { return Pure.divide(x); }
        catch (ArithmeticException e) { return e.getMessage() == null ? 0 : OFFSET; }
    }
    public static int same(int x) { return x; }
}
"#;

fn build(dir: &std::path::Path, new: bool) -> ClassPath {
    std::fs::create_dir(dir).unwrap();
    let src = dir.join("Cases.java");
    let java = JAVA.replace("OFFSET", if new { "1" } else { "0" })
        .replace("INITIAL", if new { "2" } else { "1" })
        .replace("CATCH", if new { "return Pure.square(x);" } else { "try { return Pure.square(x); } catch (Bad e) { return 0; }" })
        .replace("SIGNED", if new { "0.0 - x" } else { "-(double)x" });
    std::fs::write(&src, java).unwrap();
    let status = Command::new("javac").args(["-g", "-parameters", "-proc:none", "-J-Xmx192m", "-d"])
        .arg(dir).arg(src).status().expect("javac runs");
    assert!(status.success());
    let mut cp = ClassPath::new();
    cp.add(dir).unwrap();
    cp.with_default_jdk()
}

fn replay(cp: &ClassPath, name: &str, descriptor: &str, fields: Fields, x: i32) -> witness::Replayed {
    let sig = MethodDescriptor::parse(descriptor).unwrap();
    let mut layout = Layout::plain(&["x".to_string()], &sig.params);
    layout.result_fields = (Some(fields.clone()), Some(fields));
    assert!(layout.calls_accessors());
    witness::replay_in(cp, &layout, None, "tiny/Cases", name, descriptor, &sig, &[Argument::Scalar(Value::Int(x))])
}

fn builds() -> Option<(tempfile::TempDir, ClassPath, ClassPath)> {
    if Command::new("javac").arg("-version").output().is_err() {
        eprintln!("javac unavailable");
        return None;
    }
    let dir = tempfile::tempdir().unwrap();
    let before = build(&dir.path().join("before"), false);
    let after = build(&dir.path().join("after"), true);
    Some((dir, before, after))
}

#[test]
fn observer_calls_prevent_the_identical_exit_and_cached_claims() {
    crate::tool_tier!();
    let Some((dir, before, after)) = builds() else { return };
    let root = dir.path();
    let fields = crate::equivalence::fields_of(&after, "tiny/ArrayBox", &mut Vec::new()).unwrap().unwrap_err();
    assert!(fields.contains("the field prices of tiny.ArrayBox has type tiny.Net[]"), "{fields}");
    for (name, descriptor) in [("price", "(I)Ltiny/Price;"), ("boxed", "(I)Ltiny/Box;"),
                               ("shape", "(I)Ltiny/Shape;"), ("opaque", "(I)Ljava/lang/Object;"), ("array", "(I)[Ltiny/Net;")] {
        let method = MemberRef::new("tiny/Cases", name, descriptor);
        assert!(shared::plan(&before, &after, &method, &method, true).identical.is_none(), "{name}");
        let mut options = crate::equivalence::Options::new(&root.join("before"), &root.join("after"), &format!("tiny.Cases#{name}"));
        options.engine = crate::Engine::Native;
        options.cache = Some(root.join("claims"));
        let sig = MethodDescriptor::parse(descriptor).unwrap();
        let names = ["x".to_string()];
        let mut layout = Layout::plain(&names, &sig.params);
        if name == "array" {
            // The same build must also reach an explained refusal before the solver.
            assert!(shared::plan(&before, &before, &method, &method, true).identical.is_none());
            let gap = crate::harness::generate("tiny/Cases", name, &layout, &sig.ret, None, 8, None).unwrap_err();
            assert!(gap.to_string().contains("returns tiny.Net[]"), "{gap}");
        }
        if matches!(name, "price" | "boxed") {
            let Type::Object(class) = &sig.ret else { unreachable!() };
            let fields = crate::equivalence::fields_of(&after, class, &mut Vec::new()).unwrap().unwrap();
            layout.result_fields = (Some(fields.clone()), Some(fields));
        }
        let domain = crate::statement::domain(&layout, 8);
        let observations = crate::statement::regression_observations(&layout, &sig.ret, None);
        let claim = crate::proof_cache::Regression {
            options: &options, before_cp: &before, after_cp: &after, target: method.clone(), before_target: method,
            layout: &layout, previous: None, before_parameters: &names, domain: &domain, observations: &observations,
            assumptions: &[], shared: &[], harness: root, before_classes: root, versions: Default::default(),
            shown: crate::proof_cache::Shown { domain: &domain.text, statement: root, work: root, previous: None, uri: None, line: 1 },
        };
        assert!(claim.claim().unwrap_err().what.contains("outside the cached method closures"), "{name}");
    }
}

#[test]
fn replay_dispatches_returned_and_nested_accessors_and_preserves_failure() {
    crate::tool_tier!();
    let Some((_dir, before, after)) = builds() else { return };
    for (cp, cents) in [(&before, 5), (&after, 6)] {
        let price = given::fields(cp, "tiny/Price").unwrap();
        let shown = format!("Price{{cents()={cents}}}");
        let observe = |x| replay(cp, "price", "(I)Ltiny/Price;", price.clone(), x);
        assert_eq!(observe(5).outcome, shown);
        assert_eq!(observe(0).outcome, format!("Price{{cents()={}}}", cents - 5));
        assert_eq!(observe(-1).could_not_replay(), cents == 6);
        assert!(observe(-2).could_not_replay());
        let fields = Fields { class: "tiny/Box".into(), fields: vec![("price".into(), FieldKind::Object(Box::new(price)))] };
        assert_eq!(replay(cp, "boxed", "(I)Ltiny/Box;", fields.clone(), 5).outcome, format!("Box{{price={shown}}}"));
        let record = RecordType::made("tiny/Box", vec![("x".into(), Type::Int)], vec![], fields);
        let sig = MethodDescriptor::parse("(Ltiny/Box;)V").unwrap();
        let layout = Layout::new(None, &["b".into()], &sig.params, &[Some((record.clone(), Some(record)))], (None, None));
        assert!(layout.calls_accessors());
        let argument = witness::replay_in(cp, &layout, None, "tiny/Cases", "touch", "(Ltiny/Box;)V", &sig, &[Argument::Scalar(Value::Int(5))]);
        assert_eq!(argument.objects_after, [("b".into(), format!("Box{{price={shown}}}"))]);
    }
}

#[test]
fn only_contracted_unconditional_stores_apply_on_another_heap() {
    crate::tool_tier!();
    let Some((_dir, _, after)) = builds() else { return };
    for (name, field, allowed) in [("simple", "this.level", true), ("reset", "this.level", false),
                                   ("conditional", "this.level", false), ("other", "c.level", true)] {
        let sig = summary::EffectSignature::of(&after, &format!("tiny.Cases#{name}")).unwrap();
        let writes = summary::effect_writes(&after, &sig, &[field.into()], Some(&format!("{field} == v"))).unwrap();
        assert_eq!(summary::direct_stores(&after, &sig, &writes), allowed, "{name}");
    }
}

#[test]
fn sharing_checks_transitive_calls_and_keeps_an_uncaught_integer_division() {
    crate::tool_tier!();
    let Some((_dir, before, after)) = builds() else { return };
    let plan = |name, descriptor| {
        let method = MemberRef::new("tiny/Cases", name, descriptor);
        shared::plan(&before, &after, &method, &method, true)
    };
    for (name, descriptor) in [("caught", "(I)I"), ("sign", "(I)Z"), ("through", "(I)I"), ("mixed", "(I)I"),
                               ("init", "(I)I"), ("deep", "(I)I"), ("message", "(J)J"), ("rec", "(I)I")] {
        let p = plan(name, descriptor);
        assert!(p.identical.is_none() && p.callees.is_empty(), "{name} took a shortcut");
    }
    assert!(plan("same", "(I)I").identical.is_some());
    assert_eq!(shared::names(&plan("clean", "(J)J").callees), vec!["Pure.divide"]);
}
