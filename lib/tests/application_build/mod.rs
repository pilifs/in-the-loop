use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::{Arc, Mutex, OnceLock};

/// Both test executables request the same content-addressed class trees. Test outputs live elsewhere.
pub fn build(family: &str, variant: &str) -> PathBuf {
    type Entries = BTreeMap<(String, String), Arc<OnceLock<PathBuf>>>;
    static COMPILER: OnceLock<String> = OnceLock::new();
    static BUILDS: OnceLock<Mutex<Entries>> = OnceLock::new();
    let key = (family.to_owned(), variant.to_owned());
    let entry = BUILDS.get_or_init(Mutex::default).lock().unwrap().entry(key).or_default().clone();
    entry.get_or_init(|| {
        let fixtures = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/application-core");
        let cache = Path::new(env!("CARGO_TARGET_TMPDIR")).join("application-core-classes");
        let helper = fixtures.join("compile.py");
        let compiler = COMPILER.get_or_init(|| {
            let probe = Command::new("python3").arg(&helper).arg("--compiler").output().expect("identify javac");
            assert!(probe.status.success(), "javac identity: {}", String::from_utf8_lossy(&probe.stderr));
            String::from_utf8(probe.stdout).expect("javac identity JSON")
        });
        let output = Command::new("python3").arg(&helper).arg(fixtures.join(family))
            .arg(variant).arg(cache).arg(compiler).output().expect("application-core needs python3 and javac");
        assert!(output.status.success(), "{family}/{variant}: {}", String::from_utf8_lossy(&output.stderr));
        PathBuf::from(String::from_utf8(output.stdout).expect("fixture class path").trim_end())
    }).clone()
}

thread_local! {
    static WORK: tempfile::TempDir = tempfile::tempdir_in(env!("CARGO_TARGET_TMPDIR")).expect("test work directory");
}

/// Each harness thread owns its writable outputs. The compiled cache holds classes only.
pub fn fresh(name: &str) -> PathBuf {
    WORK.with(|dir| {
        let path = dir.path().join(name);
        if path.exists() { std::fs::remove_dir_all(&path).unwrap(); }
        path
    })
}
