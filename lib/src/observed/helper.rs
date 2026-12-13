//! Cache only the static recorder. Captures, target classes, logs and JVM
//! state are always private to the invocation.
use super::{receipt, table, CLASS, SOURCE};
use crate::{digest::sha256_hex, Error};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::{fs, process::Command};

const FLAGS: &[&str] = &["-proc:none", "-Xlint:none", "-nowarn", "-encoding", "UTF-8"];
type Files = BTreeMap<String, String>;

fn location(home: &Path, sources: &[(&str, &str)]) -> Option<PathBuf> {
    // Injected compiler flags may affect compilation outside our source key.
    if ["JDK_JAVAC_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH"]
        .iter().any(|v| std::env::var_os(v).is_some()) { return None; }
    let base = std::env::var_os("XDG_CACHE_HOME").map(PathBuf::from)
        .or_else(|| Some(PathBuf::from(std::env::var_os("HOME")?).join(".cache")))?;
    if !base.is_absolute() { return None; }
    let release = fs::read(home.join("release")).ok()?;
    let compiler = fs::read(home.join("bin/javac")).ok()?;
    let key = serde_json::to_vec(&("observer/v1", home.canonicalize().ok()?, sha256_hex(&release),
                                  sha256_hex(&compiler), FLAGS, sources)).ok()?;
    Some(base.join("in-the-loop/observed").join(sha256_hex(&key)))
}

fn restore(folder: &Path, dir: &Path, sources: &[(&str, &str)]) -> Option<()> {
    let files: Files = serde_json::from_slice(&fs::read(folder.join("index.json")).ok()?).ok()?;
    if !sources.iter().all(|(n, _)| files.contains_key(&format!("{n}.class"))) { return None; }
    let mut checked = Vec::new();
    for (name, digest) in files {
        let stem = name.strip_suffix(".class")?.split('$').next()?;
        if !sources.iter().any(|(n, _)| *n == stem) || name.contains(['/', '\\']) { return None; }
        let data = fs::read(folder.join(&name)).ok()?;
        if sha256_hex(&data) != digest { return None; }
        checked.push((name, data));
    }
    for (name, data) in checked { fs::write(dir.join(name), data).ok()?; }
    Some(())
}

fn publish(folder: &Path, dir: &Path) -> std::io::Result<()> {
    let root = folder.parent().unwrap();
    fs::create_dir_all(root)?;
    let tmp = tempfile::tempdir_in(root)?;
    let mut files = Files::new();
    for entry in fs::read_dir(dir)? {
        let file = entry?.path();
        if file.extension().is_some_and(|e| e == "class") {
            let name = file.file_name().unwrap().to_string_lossy().into_owned();
            let data = fs::read(&file)?;
            fs::write(tmp.path().join(&name), &data)?;
            files.insert(name, sha256_hex(&data));
        }
    }
    fs::write(tmp.path().join("index.json"), serde_json::to_vec(&files)?)?;
    fs::rename(tmp.path(), folder)
}

pub(super) fn prepare(home: &Path, dir: &Path, traced: bool) -> Result<(), Error> {
    let mut sources = vec![(CLASS, SOURCE)];
    if traced {
        sources.extend([("StartupTrace", receipt::TRACER), ("LiveTableTrace", table::SOURCE),
                        ("PropertyLoadTrace", include_str!("PropertyLoadTrace.java"))]);
    }
    let folder = location(home, &sources);
    if folder.as_ref().is_some_and(|path| restore(path, dir, &sources).is_some()) { return Ok(()); }
    let javac = home.join("bin/javac");
    let mut compile = Command::new(&javac);
    compile.args(FLAGS).arg("-d").arg(dir);
    for (name, contents) in sources {
        let source = dir.join(format!("{name}.java"));
        fs::write(&source, contents)?;
        compile.arg(source);
    }
    let compiled = compile.output().map_err(|e| Error::new(format!("{}: {e}", javac.display())))?;
    if !compiled.status.success() {
        return Err(Error::new(format!("--observed-initializer: javac did not compile the observer: {}", String::from_utf8_lossy(&compiled.stderr).trim())));
    }
    // An unwritable cache or another process winning the rename is harmless.
    if let Some(folder) = folder { let _ = publish(&folder, dir); }
    Ok(())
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
        publish(&saved, &made).unwrap();
        restore(&saved, &restored, &[("Main", "source")]).unwrap();
        assert!(!restored.join("run.log").exists());
        assert_eq!(fs::read(restored.join("Main$Nested.class")).unwrap(), b"nested");
        fs::write(saved.join("Main$Nested.class"), b"broken").unwrap();
        assert!(restore(&saved, &restored, &[("Main", "source")]).is_none());
        assert!(restore(&saved, &restored, &[("Another", "source")]).is_none());
    }
}
