//! Exact application-loader `ClassLoader.loadClass(String)`, `Class.getField(String)`, `Field.get(null)`
//! static reference reads, and dynamic-lookup proof-cache invalidation.
use serde_json::Value;
use std::path::{Path, PathBuf};
use std::process::Command;

fn temurin_21() -> Option<PathBuf> {
    let default_version = Command::new("java").arg("-version").output().ok()?;
    if String::from_utf8_lossy(&default_version.stderr).contains("Temurin-21.0.13+9") {
        let javac = Command::new("sh")
            .args(["-c", "command -v javac"])
            .output()
            .ok()
            .and_then(|o| String::from_utf8(o.stdout).ok())?;
        return PathBuf::from(javac.trim()).canonicalize().ok()?.parent()?.parent().map(Path::to_path_buf);
    }
    std::env::var_os("HOME")
        .map(PathBuf::from)
        .map(|h| h.join(".sdkman/candidates/java/21.0.13.0+9-tem"))
        .filter(|p| p.join("bin/java").is_file() && p.join("bin/javac").is_file() && p.join("bin/jar").is_file())
}

#[test]
fn cold_factory_lookup_static_reads_controls_and_cache_invalidation_match_the_jvm() {
    jvmcontract::tool_tier!();
    let Some(jdk) = temurin_21() else {
        return;
    };
    let java = jdk.join("bin/java");
    let javac = jdk.join("bin/javac");
    let jar_bin = jdk.join("bin/jar");
    let env_path = format!("{}:{}", jdk.join("bin").display(), std::env::var("PATH").unwrap_or_default());

    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    let src = dir.join("src");
    let classes = dir.join("classes");
    std::fs::create_dir_all(src.join("factory")).unwrap();
    std::fs::create_dir_all(src.join("other")).unwrap();
    std::fs::create_dir_all(&classes).unwrap();

    std::fs::write(
        src.join("factory/ColdSuite.java"),
        r#"
package factory;

import java.lang.reflect.Field;

interface Hasher {
    int hash(int x);
}

final class InitLog {
    static int steps;
}

final class SafeHasher implements Hasher {
    public static final Hasher INSTANCE = new SafeHasher();
    static {
        InitLog.steps += 10;
    }

    @Override
    public int hash(int x) {
        return (x ^ 0x5a5a) + 17;
    }
}

final class BrokenSelfCheckHasher implements Hasher {
    public static final Hasher INSTANCE = new BrokenSelfCheckHasher();

    @Override
    public int hash(int x) {
        return (x ^ 0x5a5a) + 18;
    }
}

interface SharedFieldIface {
    Object SHARED = "from-iface";
    Object PRECEDENCE = "iface-loses-to-base";
}

class PackageBase implements SharedFieldIface {
    public static final Object FROM_BASE = "from-base";
    public static final Object PRECEDENCE = "base-wins";
    public static final Object HIDDEN = "base-hidden";
    static final Object PACKAGE_ONLY = "not-public";
}

final class BrokenInit {
    public static final Object INSTANCE = make();

    private static Object make() {
        throw new IllegalStateException("clinit-boom");
    }
}

public class ColdSuite {
    public static class PublicSub extends PackageBase {
        private static final Object SHARED = "private-does-not-hide";
        public static final Object HIDDEN = "sub-hides-base";
    }

    static <T> T loadInstance(String binaryName) throws ReflectiveOperationException {
        ClassLoader loader = ColdSuite.class.getClassLoader();
        Class<?> cls = loader.loadClass(binaryName);
        Field field = cls.getField("INSTANCE");
        @SuppressWarnings("unchecked")
        T instance = (T) field.get(null);
        return instance;
    }

    public static boolean coldInitializationAndAliases() throws ReflectiveOperationException {
        if (InitLog.steps != 0) return false;
        ClassLoader loader = ColdSuite.class.getClassLoader();
        Class<?> cls = loader.loadClass("factory.SafeHasher");
        if (InitLog.steps != 0 || cls != SafeHasher.class) return false;
        Field f = cls.getField("INSTANCE");
        if (InitLog.steps != 0 || f.getDeclaringClass() != SafeHasher.class) return false;
        Object first = f.get(null);
        if (InitLog.steps != 10 || first == null) return false;
        Object second = cls.getField("INSTANCE").get(null);
        if (InitLog.steps != 10 || first != second || first != SafeHasher.INSTANCE) return false;
        return ((Hasher) first).hash(9) == ((9 ^ 0x5a5a) + 17);
    }

    public static boolean hierarchyAndMissingMembers() throws ReflectiveOperationException {
        ClassLoader loader = ColdSuite.class.getClassLoader();
        Class<?> sub = loader.loadClass("factory.ColdSuite$PublicSub");
        if (!"from-iface".equals(sub.getField("SHARED").get(null))) return false;
        if (!"from-base".equals(sub.getField("FROM_BASE").get(null))) return false;
        if (!"base-wins".equals(sub.getField("PRECEDENCE").get(null))) return false;
        if (!"sub-hides-base".equals(sub.getField("HIDDEN").get(null))) return false;

        try {
            loader.loadClass(null);
            return false;
        } catch (NullPointerException expected) {
            // expected
        }
        try {
            sub.getField(null);
            return false;
        } catch (NullPointerException expected) {
            // expected
        }
        try {
            loader.loadClass("factory.DoesNotExist");
            return false;
        } catch (ClassNotFoundException expected) {
            // expected
        }
        try {
            loader.loadClass("[Ljava.lang.String;");
            return false;
        } catch (ClassNotFoundException expected) {
            // expected
        }
        try {
            sub.getField("PACKAGE_ONLY");
            return false;
        } catch (NoSuchFieldException expected) {
            // expected
        }
        try {
            sub.getField("ABSENT_FIELD");
            return false;
        } catch (NoSuchFieldException expected) {
            // expected
        }
        return true;
    }

    public static boolean failingInitializerPropagates() throws ReflectiveOperationException {
        Class<?> cls = ColdSuite.class.getClassLoader().loadClass("factory.BrokenInit");
        Field f = cls.getField("INSTANCE");
        try {
            f.get(null);
            return false;
        } catch (ExceptionInInitializerError first) {
            if (!(first.getCause() instanceof IllegalStateException)) return false;
        }
        try {
            f.get(null);
            return false;
        } catch (NoClassDefFoundError second) {
            return true;
        }
    }

    public static boolean reversedSelfCheck(boolean useBroken) throws ReflectiveOperationException {
        Hasher reference = loadInstance("factory.SafeHasher");
        Hasher candidate = loadInstance(useBroken ? "factory.BrokenSelfCheckHasher" : "factory.SafeHasher");
        if (reference.hash(123) != candidate.hash(123)) {
            throw new AssertionError();
        }
        return true;
    }

    public static boolean wrongLoaderRefused(ClassLoader external) throws ReflectiveOperationException {
        return external.loadClass("factory.SafeHasher") != null;
    }
}
"#,
    )
    .unwrap();

    std::fs::write(
        src.join("other/CrossPackageCaller.java"),
        r#"
package other;

import java.lang.reflect.Field;

public final class CrossPackageCaller {
    public static boolean inaccessibleDeclaringClassThrows() throws ReflectiveOperationException {
        ClassLoader loader = CrossPackageCaller.class.getClassLoader();
        Class<?> pkgPrivate = loader.loadClass("factory.SafeHasher");
        Field direct = pkgPrivate.getField("INSTANCE");
        try {
            direct.get(null);
            return false;
        } catch (IllegalAccessException expected) {
            // SafeHasher is package-private in `factory`, so `other` cannot read its public field.
        }
        Class<?> publicSub = loader.loadClass("factory.ColdSuite$PublicSub");
        Field inheritedFromPkgBase = publicSub.getField("FROM_BASE");
        try {
            inheritedFromPkgBase.get(null);
            return false;
        } catch (IllegalAccessException expected) {
            // Even when looked up via public PublicSub, declaring class PackageBase is package-private!
        }
        return "sub-hides-base".equals(publicSub.getField("HIDDEN").get(null));
    }

    public static boolean selectProviderTag() throws ReflectiveOperationException {
        Class<?> cls = CrossPackageCaller.class.getClassLoader().loadClass("provider.Selected");
        String value = (String) cls.getField("INSTANCE").get(null);
        return "first-provider".equals(value);
    }

    public static boolean optionalProviderAbsent() {
        try {
            CrossPackageCaller.class.getClassLoader().loadClass("provider.OptionalPlugin");
            return false;
        } catch (ClassNotFoundException expected) {
            return true;
        }
    }

    public static boolean noLinkageFailure() {
        try {
            CrossPackageCaller.class.getClassLoader().loadClass("provider.Selected");
            return true;
        } catch (ClassNotFoundException absent) {
            return true;
        } catch (LinkageError broken) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 0) {
            if (noLinkageFailure()) throw new AssertionError("expected broken provider");
            return;
        }
        if (!factory.ColdSuite.coldInitializationAndAliases()
            || !factory.ColdSuite.hierarchyAndMissingMembers()
            || !factory.ColdSuite.failingInitializerPropagates()
            || !factory.ColdSuite.reversedSelfCheck(false)
            || !inaccessibleDeclaringClassThrows()) {
            throw new AssertionError("JVM control failed");
        }
        try {
            factory.ColdSuite.reversedSelfCheck(true);
            throw new AssertionError("expected AssertionError on reversed self-check");
        } catch (AssertionError expected) {
            if (expected.getMessage() != null) throw expected;
        }
    }
}
"#,
    )
    .unwrap();

    assert!(Command::new(&javac)
        .args(["-parameters", "-g", "-d"])
        .arg(&classes)
        .arg(src.join("factory/ColdSuite.java"))
        .arg(src.join("other/CrossPackageCaller.java"))
        .status()
        .unwrap()
        .success());

    assert!(Command::new(&java)
        .args(["-XX:-UsePerfData", "-cp"])
        .arg(&classes)
        .arg("other.CrossPackageCaller")
        .status()
        .unwrap()
        .success());

    let prove = |target: &str, cp: Option<&str>, extra: &[&str]| -> Value {
        let mut cmd = Command::new(env!("CARGO_BIN_EXE_jvmcontract"));
        cmd.current_dir(dir)
            .env("JAVA_HOME", &jdk)
            .env("PATH", &env_path)
            .args(["prove", target, "--classes"])
            .arg(&classes)
            .args(["--engine", "native", "--gaps", "strict", "--unwind", "24", "--max-array-length", "32", "--json"]);
        if let Some(cp_arg) = cp {
            cmd.args(["--classpath", cp_arg]);
        }
        cmd.args(extra);
        let out = cmd.output().unwrap();
        let rows: Value = serde_json::from_slice(&out.stdout)
            .unwrap_or_else(|e| panic!("bad json for {target}: {e}\nstdout={}\nstderr={}", String::from_utf8_lossy(&out.stdout), String::from_utf8_lossy(&out.stderr)));
        rows[0].clone()
    };

    for method in [
        "factory.ColdSuite#coldInitializationAndAliases",
        "factory.ColdSuite#hierarchyAndMissingMembers",
        "factory.ColdSuite#failingInitializerPropagates",
        "other.CrossPackageCaller#inaccessibleDeclaringClassThrows",
    ] {
        let row = prove(method, None, &["--assert", "result"]);
        assert_eq!(row["verdict"], "verified", "{method} failed: {row}");
    }

    let ok_check = prove("factory.ColdSuite#reversedSelfCheck(boolean)", None, &["--assume", "!useBroken", "--assert", "result"]);
    assert_eq!(ok_check["verdict"], "verified", "{ok_check}");
    let broken_check = prove("factory.ColdSuite#reversedSelfCheck(boolean)", None, &["--assume", "useBroken", "--assert", "result"]);
    assert_eq!(broken_check["verdict"], "violation", "{broken_check}");
    assert!(broken_check["counterexample"]["outcome"].as_str().unwrap_or_default().contains("AssertionError"), "{broken_check}");

    let wrong_loader = prove("factory.ColdSuite#wrongLoaderRefused", None, &["--assert", "result"]);
    assert_eq!(wrong_loader["verdict"], "unverifiable", "{wrong_loader}");

    // Build two provider JARs defining `provider.Selected` with different `public static final String INSTANCE` values.
    let make_provider_jar = |jar_name: &str, value: &str| -> PathBuf {
        let pdir = dir.join(format!("build-{jar_name}"));
        let _ = std::fs::remove_dir_all(&pdir);
        std::fs::create_dir_all(pdir.join("provider")).unwrap();
        std::fs::write(
            pdir.join("provider/Selected.java"),
            format!(
                "package provider;\npublic final class Selected {{\n    public static final String INSTANCE = new String(\"{value}\");\n}}\n"
            ),
        )
        .unwrap();
        assert!(Command::new(&javac)
            .args(["-g", "-d"])
            .arg(&pdir)
            .arg(pdir.join("provider/Selected.java"))
            .status()
            .unwrap()
            .success());
        let jar_path = dir.join(jar_name);
        assert!(Command::new(&jar_bin)
            .args(["cf"])
            .arg(&jar_path)
            .arg("-C")
            .arg(&pdir)
            .arg("provider/Selected.class")
            .status()
            .unwrap()
            .success());
        jar_path
    };

    let first_jar = make_provider_jar("first.jar", "first-provider");
    let second_jar = make_provider_jar("second.jar", "shadow-provider");
    let cp_first_second = std::env::join_paths([&first_jar, &second_jar]).unwrap().into_string().unwrap();
    let cp_second_first = std::env::join_paths([&second_jar, &first_jar]).unwrap().into_string().unwrap();

    let order_ok = prove("other.CrossPackageCaller#selectProviderTag", Some(&cp_first_second), &["--assert", "result"]);
    assert_eq!(order_ok["verdict"], "verified", "{order_ok}");
    let order_shadowed = prove("other.CrossPackageCaller#selectProviderTag", Some(&cp_second_first), &["--assert", "result"]);
    assert_eq!(order_shadowed["verdict"], "violation", "{order_shadowed}");

    // A malformed first entry and a class filed under another name both fail linkage on the JVM.
    let broken = dir.join("broken");
    std::fs::create_dir_all(broken.join("provider")).unwrap();
    for bytes in [vec![0], std::fs::read(classes.join("factory/InitLog.class")).unwrap()] {
        std::fs::write(broken.join("provider/Selected.class"), bytes).unwrap();
        let cp = std::env::join_paths([&classes, &broken, &first_jar]).unwrap();
        assert!(Command::new(&java).arg("-cp").arg(cp).args(["other.CrossPackageCaller", "broken"])
            .status().unwrap().success());
        let path = std::env::join_paths([&broken, &first_jar]).unwrap();
        let row = prove("other.CrossPackageCaller#noLinkageFailure", path.to_str(), &["--assert", "result"]);
        assert_eq!(row["verdict"], "unverifiable", "{row}");
    }

    // End-to-end proof-cache reuse and invalidation in-process (sharing ToolIdentity across calls).
    let cache_dir = dir.join("proof-cache");
    let prove_cached = |tag: &str, cp_jars: Vec<PathBuf>| -> jvmcontract::property::Outcome {
        let mut opts = jvmcontract::property::Options::new(std::slice::from_ref(&classes), "other.CrossPackageCaller#optionalProviderAbsent");
        opts.classpath = cp_jars;
        opts.assert = Some("result".into());
        opts.engine = jvmcontract::Engine::Native;
        opts.gaps = jvmcontract::bmc::gaps::GapMode::Strict;
        opts.unwind = 24;
        opts.max_array_length = 32;
        opts.jbmc = "/nonexistent".into();
        opts.cache = Some(cache_dir.clone());
        opts.work = Some(dir.join(format!("work-{tag}")));
        jvmcontract::property::run(&opts).unwrap()
    };

    let run1 = prove_cached("r1", vec![first_jar.clone(), second_jar.clone()]);
    assert_eq!(run1.verdict, jvmcontract::Verdict::Verified, "{}", run1.output);
    assert!(run1.reuse.is_none(), "{:?}", run1.reuse);

    let run2 = prove_cached("r2", vec![first_jar.clone(), second_jar.clone()]);
    assert_eq!(run2.verdict, jvmcontract::Verdict::Verified, "{}", run2.output);
    assert!(matches!(run2.reuse, Some(jvmcontract::spec::cache::Reuse::Exact { .. })), "{:?}", run2.reuse);

    // Reordering the two JARs invalidates proof reuse even when the outcome stays verified.
    let reordered_cache = prove_cached("reordered", vec![second_jar.clone(), first_jar.clone()]);
    assert_eq!(reordered_cache.verdict, jvmcontract::Verdict::Verified, "{}", reordered_cache.output);
    assert!(reordered_cache.reuse.is_none(), "reordered JARs must invalidate reuse: {:?}", reordered_cache.reuse);

    // Adding `provider.OptionalPlugin` dynamically to `second.jar` without touching `CrossPackageCaller` invalidates reuse and refutes the claim.
    let opt_dir = dir.join("build-opt");
    std::fs::create_dir_all(opt_dir.join("provider")).unwrap();
    std::fs::write(opt_dir.join("provider/OptionalPlugin.java"), "package provider;\npublic final class OptionalPlugin {}\n").unwrap();
    assert!(Command::new(&javac).args(["-g", "-d"]).arg(&opt_dir).arg(opt_dir.join("provider/OptionalPlugin.java")).status().unwrap().success());
    assert!(Command::new(&jar_bin).args(["uf"]).arg(&second_jar).arg("-C").arg(&opt_dir).arg("provider/OptionalPlugin.class").status().unwrap().success());

    let mutated = prove_cached("mutated", vec![second_jar, first_jar]);
    assert_eq!(mutated.verdict, jvmcontract::Verdict::Violation, "{}", mutated.output);
    assert!(mutated.reuse.is_none(), "changed dynamic target must invalidate reuse: {:?}", mutated.reuse);
}
