//! Only embedded sources enter the interpreter. No checkout or site imports.
use crate::Result;
use itl_adapters::git;
use itl_local::Store;
use std::{env, ffi::OsString, io::Write, path::Path, process::{Child, Command, Stdio}};

const LAUNCHER: &str = r#"
import sys
if sys.version_info < (3, 11):
    sys.exit("itl questions needs Python 3.11 or newer")
import hashlib, json, types
# Two lines say what follows them: the sources, then the code the build made of them.
raw = sys.stdin.buffer.read()
data = memoryview(raw)
def line(start):
    end = raw.index(b'\n', start)
    return json.loads(raw[start:end]), end + 1
sizes, at = line(0)
sources = []
for name, size in sizes:
    sources.append((name, raw[at:at + size]))
    at += size
built, at = line(at)
# Compiling these sources took most of a short command's time. The build
# did it once. Take that code only under the interpreter that made it.
magic = getattr(sys.modules.get('_frozen_importlib_external'), 'MAGIC_NUMBER', b'')
ready = {}
if magic and built['python'] == sys.version + ' ' + magic.hex():
    import marshal
    for name, (made, size) in built['code'].items():
        ready[name] = made, data[at:at + size]
        at += size
modules = {}
for name, source in sources:
    module = sys.modules[name] = types.ModuleType(name)
    module.__file__ = 'embedded/' + name + '.py'
    pin = modules[module.__file__] = hashlib.sha256(source).hexdigest()
    made, code = ready.get(name, (None, None))
    code = marshal.loads(code) if made == pin else compile(source.decode(), module.__file__, 'exec')
    exec(code, vars(module))
sys.exit(sys.modules['itl_catalog'].main(sys.argv[1], sys.argv[2], modules, sys.argv[4:], binary=sys.argv[3]))
"#;

// Written by build.rs from the sources below: a line naming the one interpreter
// build that can load the code, and each module's source digest and code size,
// then the code itself.
const COMPILED: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/catalog-code.bin"));

static SOURCES: [(&str, &str); 6] = [
    ("itl_inference", include_str!("../../python/itl_inference.py")),
    ("itl_support", include_str!("../../python/itl_support.py")),
    ("itl_questions", include_str!("../../python/itl_questions.py")),
    ("itl_workspace", include_str!("../../python/itl_workspace.py")),
    ("itl_catalog_render", include_str!("../../python/itl_catalog_render.py")),
    ("itl_catalog", include_str!("../../python/itl_catalog.py")),
];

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
    let mut command = launcher(&root, &state)?;
    let (mut child, written) = start(command.args(args), COMPILED)?;
    let status = child.wait()?;
    // An interpreter that is too old exits before it reads. Its message stands.
    if status.success() { written?; }
    Ok(status.code().unwrap_or(2))
}

fn launcher(root: &Path, state: &Path) -> Result<Command> {
    let path = env::var_os("PATH").unwrap_or_default();
    let path = env::join_paths(env::split_paths(&path).filter(|p| p.is_absolute()))?;
    let mut command = Command::new("python3");
    command.env("PATH", if path.is_empty() { "/usr/bin:/bin".into() } else { path })
        .args(["-I", "-S", "-B", "-c", LAUNCHER])
        // A journal query can call this binary's verified inference reader.
        // Never search the checkout or PATH for a second copy of itl.
        .arg(root).arg(state).arg(env::current_exe()?).stdin(Stdio::piped());
    Ok(command)
}

fn start(command: &mut Command, compiled: &[u8]) -> Result<(Child, std::io::Result<()>)> {
    let mut child = command.spawn()
        .map_err(|e| format!("cannot start Python 3.11+ for project questions ({e})"))?;
    // Only the above constants cross this pipe. Questions and evidence are data.
    // As bytes: a start pays for no escaping here and no parsing there.
    let mut input = serde_json::to_vec(&SOURCES.map(|(name, source)| (name, source.len())))?;
    input.push(b'\n');
    for (_, source) in SOURCES {
        input.extend_from_slice(source.as_bytes());
    }
    input.extend_from_slice(compiled);
    let written = child.stdin.take().unwrap().write_all(&input);
    Ok((child, written))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    const NONE: &[u8] = b"{\"python\":\"\",\"code\":{}}\n";

    fn help(compiled: &[u8]) -> (Vec<u8>, u128) {
        let cwd = env::current_dir().unwrap();
        let mut command = launcher(&cwd, Path::new("")).unwrap();
        let begin = Instant::now();
        let (child, written) = start(command.args(["questions", "--help"]).stdout(Stdio::piped()), compiled).unwrap();
        written.unwrap();
        let output = child.wait_with_output().unwrap();
        assert!(output.status.success());
        (output.stdout, begin.elapsed().as_millis())
    }

    // The cost this guards is a start that silently compiles every module
    // again. No timing is asserted: the two conditions decide which path runs.
    #[test]
    fn the_build_compiled_each_embedded_module_for_this_interpreter() {
        if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
        let first = COMPILED.split(|byte| *byte == b'\n').next().unwrap();
        let built: serde_json::Value = serde_json::from_slice(first).unwrap();
        let python = Command::new("python3").args(["-I", "-S", "-B", "-c",
            "import sys; print(sys.version + ' ' + sys.modules['_frozen_importlib_external'].MAGIC_NUMBER.hex(), end='')"])
            .output().unwrap();
        assert_eq!(built["python"], String::from_utf8(python.stdout).unwrap());
        for (name, source) in SOURCES {
            assert_eq!(built["code"][name][0], itl_engine::journal::sha256_hex(source.as_bytes()), "{name}");
        }
        assert_eq!(built["code"].as_object().unwrap().len(), SOURCES.len());
        let (fast, fast_ms) = help(COMPILED);
        let (slow, slow_ms) = help(NONE);
        assert_eq!(fast, slow);
        assert!(!fast.is_empty());
        println!("questions --help: {fast_ms} ms with the build's code, {slow_ms} ms compiling at start");
    }
}
