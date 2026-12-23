//! Only embedded sources enter the interpreter. No checkout or site imports.
use crate::Result;
use itl_adapters::git;
use itl_local::Store;
use std::{env, ffi::OsString, io::{self, IsTerminal, Write}, path::Path, process::{Command, Output, Stdio}};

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
    let help = args.iter().any(|a| a == "--help" || a == "-h");
    let standalone = help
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
    // Help and the setup checklist have bounded output. Keep reading them even if the
    // caller leaves early, so a failed Python flush cannot replace the command's status.
    if (args[0] == "init" || help) && !io::stdout().is_terminal() { command.stdout(Stdio::piped()); }
    let (output, written) = execute(command.args(args), COMPILED)?;
    // An interpreter that is too old exits before it reads. Its message stands.
    if output.status.success() { written?; }
    if !output.stdout.is_empty() { crate::inference::stdout().write_all(&output.stdout)?; }
    Ok(output.status.code().unwrap_or(2))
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

fn execute(command: &mut Command, compiled: &[u8]) -> Result<(Output, io::Result<()>)> {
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
    let mut stdin = child.stdin.take().unwrap();
    if child.stdout.is_none() {
        let written = stdin.write_all(&input);
        drop(stdin);
        return Ok((child.wait_with_output()?, written));
    }
    // A Python wrapper can print before reading the sources. Drain its output concurrently
    // so neither side has to fit in a pipe buffer.
    std::thread::scope(|scope| {
        let sender = std::thread::Builder::new().spawn_scoped(scope, move || stdin.write_all(&input))?;
        let output = child.wait_with_output()?;
        Ok((output, sender.join().expect("source writer")))
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    const NONE: &[u8] = b"{\"python\":\"\",\"code\":{}}\n";

    fn help(compiled: &[u8]) -> std::process::Output {
        let cwd = env::current_dir().unwrap();
        let mut command = launcher(&cwd, Path::new("")).unwrap();
        command.args(["questions", "--help"]).stdout(Stdio::piped()).stderr(Stdio::piped());
        let (output, written) = execute(&mut command, compiled).unwrap();
        written.unwrap();
        output
    }

    #[test]
    fn catalog_help_works_with_compiled_sources_and_another_or_missing_build_interpreter() {
        if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
        // Cargo can reuse an artifact after a Python upgrade. Check its
        // sources and lengths without requiring the build interpreter here.
        let first = COMPILED.split(|byte| *byte == b'\n').next().unwrap();
        let built: serde_json::Value = serde_json::from_slice(first).unwrap();
        if built["python"] == "" {
            assert_eq!(COMPILED, NONE);
        } else {
            let mut length = first.len() + 1;
            for (name, source) in SOURCES {
                assert_eq!(built["code"][name][0], itl_engine::journal::sha256_hex(source.as_bytes()), "{name}");
                let size = built["code"][name][1].as_u64().unwrap() as usize;
                assert_ne!(size, 0);
                length += size;
            }
            assert_eq!(built["code"].as_object().unwrap().len(), SOURCES.len());
            assert_eq!(length, COMPILED.len());
        }
        // The source digest matches, but attempting to load this other
        // interpreter's empty bytecode instead of compiling would fail.
        let digest = itl_engine::journal::sha256_hex(SOURCES[0].1.as_bytes());
        let mut other = serde_json::to_vec(&serde_json::json!({
            "python": "other", "code": {"itl_inference": [digest, 0]}
        })).unwrap();
        other.push(b'\n');
        let plain = help(NONE);
        assert!(plain.status.success() && !plain.stdout.is_empty(), "{plain:?}");
        for got in [help(COMPILED), help(&other)] {
            assert_eq!(got, plain);
        }
    }
}
