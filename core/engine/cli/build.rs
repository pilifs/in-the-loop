//! Compile the embedded catalog once per build instead of once per command.
//! The launcher takes a module's code only under the interpreter that made
//! it and for the exact embedded source. Anything else compiles at start.
use std::{env, fs, path::Path, process::Command};

// The same files, in the same order, as the sources in src/catalog.rs.
const MODULES: [&str; 6] = [
    "itl_inference", "itl_support", "itl_questions", "itl_workspace", "itl_catalog_render", "itl_catalog",
];

const COMPILER: &str = r#"
import sys
if sys.version_info < (3, 11):
    sys.exit(1)
import hashlib, json, marshal
from os.path import basename
code, blobs = {}, []
for path in sys.argv[2:]:
    name = basename(path)[:-3]
    with open(path, encoding='utf-8', newline='') as file:
        source = file.read()
    blobs.append(marshal.dumps(compile(source, 'embedded/' + name + '.py', 'exec')))
    code[name] = [hashlib.sha256(source.encode()).hexdigest(), len(blobs[-1])]
magic = sys.modules['_frozen_importlib_external'].MAGIC_NUMBER.hex()
# One line that says what follows, then each module's code as marshal wrote it.
with open(sys.argv[1], 'wb') as out:
    out.write(json.dumps({'python': sys.version + ' ' + magic, 'code': code}).encode() + b'\n')
    out.writelines(blobs)
"#;

/// Name the commit behind a release build. A development build does not look:
/// it would have to be made again after every commit.
fn source() -> String {
    if env::var("PROFILE").as_deref() != Ok("release") { return "development build".into(); }
    let git = |args: &[&str]| Command::new("git").arg("--no-optional-locks").args(args)
        .output().ok().filter(|out| out.status.success())
        .map(|out| String::from_utf8_lossy(&out.stdout).trim().to_owned());
    if let Some(moves) = git(&["rev-parse", "--git-path", "logs/HEAD"]) { println!("cargo:rerun-if-changed={moves}"); }
    let Some(commit) = git(&["log", "-1", "--abbrev=12", "--format=%h, %cs"]) else { return "unknown source".into() };
    // Cargo can rebuild changed Rust code without running this script. Refresh
    // the local-changes marker for edits and reversions throughout the engine.
    // Watching the whole directory would also watch Cargo's own target files.
    if let Some(files) = git(&["ls-files", "--", ".."]) {
        for file in files.lines() { println!("cargo:rerun-if-changed={file}"); }
    }
    let clean = git(&["status", "--porcelain", "--", ".."]).is_some_and(|changes| changes.is_empty());
    if clean { commit } else { format!("{commit}, with local changes") }
}

fn main() {
    println!("cargo:rustc-env=ITL_SOURCE={}", source());
    let out = Path::new(&env::var_os("OUT_DIR").unwrap()).join("catalog-code.bin");
    println!("cargo:rerun-if-changed=build.rs");
    let mut command = Command::new("python3");
    command.args(["-I", "-S", "-B", "-c", COMPILER]).arg(&out);
    for name in MODULES {
        let path = format!("../python/{name}.py");
        println!("cargo:rerun-if-changed={path}");
        command.arg(path);
    }
    // A build without Python 3.11 still works. Every command then compiles
    // the sources as it starts, which is also what another interpreter does.
    if !command.status().is_ok_and(|status| status.success()) {
        println!("cargo:warning=no python3 (3.11+) at build time, itl questions will compile its catalog at each start");
        fs::write(&out, "{\"python\":\"\",\"code\":{}}\n").unwrap();
    }
}
