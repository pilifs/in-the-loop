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
import binascii, hashlib, json, marshal
from os.path import basename
code = {}
for path in sys.argv[2:]:
    name = basename(path)[:-3]
    with open(path, encoding='utf-8', newline='') as file:
        source = file.read()
    compiled = compile(source, 'embedded/' + name + '.py', 'exec')
    code[name] = [hashlib.sha256(source.encode()).hexdigest(),
                  binascii.b2a_base64(marshal.dumps(compiled), newline=False).decode()]
magic = sys.modules['_frozen_importlib_external'].MAGIC_NUMBER.hex()
with open(sys.argv[1], 'w', encoding='utf-8') as out:
    json.dump({'python': sys.version + ' ' + magic, 'code': code}, out)
"#;

fn main() {
    let out = Path::new(&env::var_os("OUT_DIR").unwrap()).join("catalog-code.json");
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
        fs::write(&out, r#"{"python":"","code":{}}"#).unwrap();
    }
}
