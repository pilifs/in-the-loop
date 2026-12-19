//! Only embedded sources enter the interpreter. No checkout or site imports.
use crate::Result;
use itl_adapters::git;
use itl_local::Store;
use std::{env, ffi::OsString, io::Write, process::{Command, Stdio}};

const LAUNCHER: &str = r#"
import sys
if sys.version_info < (3, 11):
    sys.exit("itl questions needs Python 3.11 or newer")
import hashlib, json, types
modules = {}
for name, source in json.load(sys.stdin):
    module = sys.modules[name] = types.ModuleType(name)
    module.__file__ = 'embedded/' + name + '.py'
    modules[module.__file__] = hashlib.sha256(source.encode()).hexdigest()
    exec(compile(source, module.__file__, 'exec'), vars(module))
sys.exit(sys.modules['itl_catalog'].main(sys.argv[1], sys.argv[2], modules, sys.argv[4:], binary=sys.argv[3]))
"#;

pub(crate) fn run(args: &[OsString]) -> Result<i32> {
    // A received answer and a separately supplied inventory travel without Git.
    let has = |flag: &str| args.iter().any(|a| {
        a.as_encoded_bytes().strip_prefix(flag.as_bytes())
            .is_some_and(|rest| rest.is_empty() || rest.starts_with(b"="))
    });
    let standalone = args.iter().any(|a| a == "--help" || a == "-h")
        || (args[0] == "questions" && match args.get(1).and_then(|a| a.to_str()) {
            Some("challenge" | "fields") => has("--file") && !has("--draft"),
            Some("verify" | "recovery" | "impact" | "where") => has("--file"),
            Some("compare") => has("--left-file") && has("--right-file"),
            _ => false,
        });
    let (root, state) = if standalone {
        (env::current_dir()?, Default::default())
    } else {
        let root = git::root(&env::current_dir()?)?.canonicalize()?;
        // Inert discovery works without configured private storage.
        let state = Store::location(&root).unwrap_or_default();
        (root, state)
    };
    let path = env::var_os("PATH").unwrap_or_default();
    let path = env::join_paths(env::split_paths(&path).filter(|p| p.is_absolute()))?;
    let mut child = Command::new("python3")
        .env("PATH", if path.is_empty() { "/usr/bin:/bin".into() } else { path })
        .args(["-I", "-S", "-B", "-c", LAUNCHER])
        // A journal query can call this binary's verified inference reader.
        // Never search the checkout or PATH for a second copy of itl.
        .arg(root).arg(state).arg(env::current_exe()?).args(args).stdin(Stdio::piped())
        .spawn().map_err(|e| format!("cannot start Python 3.11+ for project questions ({e})"))?;
    let sources = [
        ("itl_inference", include_str!("../../python/itl_inference.py")),
        ("itl_support", include_str!("../../python/itl_support.py")),
        ("itl_questions", include_str!("../../python/itl_questions.py")),
        ("itl_workspace", include_str!("../../python/itl_workspace.py")),
        ("itl_catalog_render", include_str!("../../python/itl_catalog_render.py")),
        ("itl_catalog", include_str!("../../python/itl_catalog.py")),
    ];
    // Only the above constants cross this pipe. Questions and evidence are data.
    let written = child.stdin.take().unwrap().write_all(&serde_json::to_vec(&sources)?);
    let status = child.wait()?;
    if status.success() { written?; }
    Ok(status.code().unwrap_or(2))
}
