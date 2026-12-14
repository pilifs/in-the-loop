//! Only recorder bytecode is shared. Its complete identity comes from the
//! embedded bundle. Every JVM runs against private, freshly checked copies.
use super::{receipt, table, CLASS, SOURCE};
use crate::{digest::sha256_hex, zip::ZipArchive, Error};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::{fs, process::Command};

const BUNDLE: &[u8] = include_bytes!("../../models/observer.zip");
const FLAGS: &[&str] = &["-proc:none", "-Xlint:none", "-nowarn", "-encoding", "UTF-8", "-g:none", "--release", "17"];
const SOURCES: &[(&str, &str)] = &[
    (CLASS, SOURCE), ("StartupTrace", receipt::TRACER), ("LiveTableTrace", table::SOURCE),
    ("PropertyLoadTrace", include_str!("PropertyLoadTrace.java")),
];
type Files = BTreeMap<String, String>;

fn sources(traced: bool) -> &'static [(&'static str, &'static str)] {
    if traced { SOURCES } else { &SOURCES[..1] }
}

fn location(home: &Path, traced: bool) -> Option<PathBuf> {
    let base = std::env::var_os("XDG_CACHE_HOME").map(PathBuf::from)
        .or_else(|| Some(PathBuf::from(std::env::var_os("HOME")?).join(".cache")))?;
    if !base.is_absolute() { return None; }
    let release = fs::read(home.join("release")).ok()?;
    let key = serde_json::to_vec(&("observer/v2", sha256_hex(&release), traced, sha256_hex(BUNDLE))).ok()?;
    Some(base.join("in-the-loop/observed").join(sha256_hex(&key)))
}

fn restore(folder: &Path, dir: &Path, expected: &Files) -> Option<()> {
    let files: Files = serde_json::from_slice(&fs::read(folder.join("index.json")).ok()?).ok()?;
    if &files != expected { return None; }
    let mut checked = Vec::new();
    for (name, digest) in expected {
        let data = fs::read(folder.join(name)).ok()?;
        if sha256_hex(&data) != *digest { return None; }
        checked.push((name, data));
    }
    for (name, data) in checked { fs::write(dir.join(name), data).ok()?; }
    Some(())
}

fn publish(folder: &Path, dir: &Path, files: &Files) -> std::io::Result<()> {
    let root = folder.parent().unwrap();
    fs::create_dir_all(root)?;
    let tmp = tempfile::tempdir_in(root)?;
    for name in files.keys() { fs::copy(dir.join(name), tmp.path().join(name))?; }
    fs::write(tmp.path().join("index.json"), serde_json::to_vec(files)?)?;
    // A corrupt nonempty directory cannot be overwritten by rename. Move
    // the old entry as a unit. A simultaneous publisher carries identical
    // bytes, and a losing writer never touches another writer's staging tree.
    if fs::rename(tmp.path(), folder).is_err() {
        let stale = tempfile::tempdir_in(root)?;
        fs::rename(folder, stale.path().join("old"))?;
        fs::rename(tmp.path(), folder)?;
    }
    Ok(())
}

fn compiler(home: &Path, dir: &Path) -> Command {
    let mut command = Command::new(home.join("bin/javac"));
    for key in ["JDK_JAVAC_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH"] {
        command.env_remove(key);
    }
    command.args(FLAGS).arg("-classpath").arg(dir).arg("-d").arg(dir);
    command
}

fn compile(home: &Path, dir: &Path, traced: bool) -> Result<(), Error> {
    let mut command = compiler(home, dir);
    for &(name, contents) in sources(traced) {
        let source = dir.join(format!("{name}.java"));
        fs::write(&source, contents)?;
        command.arg(source);
    }
    let compiled = command.output().map_err(|e| Error::new(format!("{}: {e}", home.join("bin/javac").display())))?;
    if !compiled.status.success() {
        return Err(Error::new(format!("--observed-initializer: javac did not compile the observer: {}", String::from_utf8_lossy(&compiled.stderr).trim())));
    }
    Ok(())
}

fn embedded(traced: bool) -> Result<Option<(ZipArchive, Files)>, Error> {
    let bundle = ZipArchive::from_bytes(BUNDLE.to_vec())?;
    let hashes: Files = serde_json::from_slice(&bundle.read("sources.json")?.unwrap_or_default())
        .map_err(|e| Error::new(format!("observer source inventory: {e}")))?;
    let all: Files = serde_json::from_slice(&bundle.read("classes.json")?.unwrap_or_default())
        .map_err(|e| Error::new(format!("observer class inventory: {e}")))?;
    let mut files = Files::new();
    for &(name, text) in sources(traced) {
        if hashes.get(name) != Some(&sha256_hex(text.as_bytes())) { return Ok(None); }
        for path in bundle.names().filter(|p| p.ends_with(".class") && !p.contains(['/', '\\'])
            && p.trim_end_matches(".class").split('$').next() == Some(name)) {
            let Some(hash) = all.get(path) else { return Ok(None) };
            files.insert(path.to_string(), hash.clone());
        }
        if !files.contains_key(&format!("{name}.class")) { return Ok(None); }
    }
    Ok(Some((bundle, files)))
}

pub(super) fn prepare(home: &Path, dir: &Path, traced: bool) -> Result<&'static str, Error> {
    let Some((bundle, files)) = embedded(traced)? else {
        // Development checkout with newer Java sources. Never publish
        // locally compiled classes under the shipped artifact's identity.
        return compile(home, dir, traced).map(|_| "compiled");
    };
    let folder = location(home, traced);
    if folder.as_ref().is_some_and(|path| restore(path, dir, &files).is_some()) { return Ok("cache"); }
    for (name, digest) in &files {
        let data = bundle.read(name)?.expect("listed class");
        if sha256_hex(&data) != *digest { return Err(Error::new("observer class digest mismatch")); }
        fs::write(dir.join(name), data)?;
    }
    if let Some(folder) = folder { let _ = publish(&folder, dir, &files); }
    Ok("embedded")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn helper_restoration_checks_every_class_and_never_caches_an_observation() {
        let work = tempfile::tempdir().unwrap();
        let saved = work.path().join("saved");
        let made = work.path().join("made");
        let restored = work.path().join("restored");
        fs::create_dir(&made).unwrap();
        fs::create_dir(&restored).unwrap();
        fs::write(made.join("Main.class"), b"first").unwrap();
        fs::write(made.join("Main$Nested.class"), b"nested").unwrap();
        fs::write(made.join("run.log"), b"private observation").unwrap();
        let files = Files::from([("Main.class".into(), sha256_hex(b"first")),
                                 ("Main$Nested.class".into(), sha256_hex(b"nested"))]);
        publish(&saved, &made, &files).unwrap();
        restore(&saved, &restored, &files).unwrap();
        assert!(!saved.join("run.log").exists());
        assert_eq!(fs::read(restored.join("Main$Nested.class")).unwrap(), b"nested");
        fs::write(saved.join("Main$Nested.class"), b"broken").unwrap();
        assert!(restore(&saved, &restored, &files).is_none());
        let mut wrong = files.clone();
        wrong.insert("Main$Nested.class".into(), sha256_hex(b"broken"));
        fs::write(saved.join("index.json"), serde_json::to_vec(&wrong).unwrap()).unwrap();
        assert!(restore(&saved, &restored, &files).is_none());
        publish(&saved, &made, &files).unwrap();
        restore(&saved, &restored, &files).unwrap();
        assert_eq!(fs::read(restored.join("Main$Nested.class")).unwrap(), b"nested");
    }

    #[test]
    fn shipped_recorder_and_tracers_match_the_sources() {
        crate::tool_tier!();
        use crate::classfile::{flags, ClassFile};
        let home = crate::classpath::binding_java_home().unwrap();
        let tmp = tempfile::tempdir().unwrap();
        let compiler = compiler(&home, tmp.path());
        for key in ["JDK_JAVAC_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH"] {
            assert!(compiler.get_envs().any(|(k, value)| k == key && value.is_none()));
        }
        compile(&home, tmp.path(), true).unwrap();
        let (bundle, files) = embedded(true).unwrap().expect("rebuild models/observer.zip from sources");
        let version = Command::new(home.join("bin/javac")).arg("-version").output().unwrap();
        assert!(version.status.success());
        let same_compiler = version.stdout.trim_ascii() == bundle.read("compiler.txt").unwrap().unwrap();
        let compiled: std::collections::BTreeSet<_> = fs::read_dir(tmp.path()).unwrap().flatten()
            .filter_map(|e| e.file_name().into_string().ok().filter(|s| s.ends_with(".class"))).collect();
        assert_eq!(files.keys().cloned().collect::<std::collections::BTreeSet<_>>(), compiled);
        for (name, hash) in files {
            let made = fs::read(tmp.path().join(&name)).unwrap();
            let shipped = bundle.read(&name).unwrap().unwrap();
            assert_eq!(sha256_hex(&shipped), hash);
            assert_eq!(&shipped[6..8], &[0, 61]);
            if same_compiler {
                assert_eq!(sha256_hex(&made), hash, "{name} differs from its recorded compiler output");
            } else {
                // javac releases lower switches, synthetic fields and lambdas
                // differently even for the same --release. The bundle already
                // checked the exact source hashes and list of nested classes.
                let declarations = |b: &[u8]| {
                    let cf = ClassFile::parse(b).unwrap();
                    let fields = cf.fields.iter().filter(|f| f.access & flags::SYNTHETIC == 0)
                        .map(|f| (f.name.clone(), f.descriptor.clone(), f.access));
                    let methods = cf.methods.iter().filter(|m| !m.is_synthetic())
                        .map(|m| (m.name.clone(), m.descriptor.clone(), m.access));
                    (cf.name, cf.super_class, cf.interfaces, fields.chain(methods).collect::<std::collections::BTreeSet<_>>())
                };
                assert_eq!(declarations(&made), declarations(&shipped), "{name}");
            }
        }
        let (_, plain) = embedded(false).unwrap().unwrap();
        assert!(plain.keys().all(|name| name.starts_with(CLASS)));
    }
}
