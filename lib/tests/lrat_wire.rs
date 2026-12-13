//! Small certificates with actual SAT assignments. No external solver runs here.
use std::process::Command;

#[test]
fn rust_and_python_check_each_others_native_event_bundles() {
    jvmcontract::tool_tier!();
    let temp = tempfile::tempdir().unwrap();
    let program = r#"
import sys,os,json,subprocess,zipfile
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import jvmcontract_lrat as lrat
root=Path.cwd()
exe=sys.argv[2]
request={"schema":"native-sat-request/v1","run":"same","unicode":"é😀","budget":1e-7}
ordinary={"status":"established","execution":"same"}
trace=root/"stream.icnf"
trace.write_bytes(b"p inccnf\n1 2 0\na -1 0\nc answer sat\nc model 1 01\n2 0\na 1 0\nc answer sat\nc model 2 11\nc end: 2 clauses, 2 calls; Verified\n")
log=root/"bmc.log"
log.write_bytes(b"not a textual solver summary\n")
p=dict(schema="jvmcontract-native-pass/v1",calls="SFS",clauses=2,ending="verified",transcript=str(trace),
    nativeLog=str(log),nativeLogSha256=lrat.digest(log.read_bytes()),transcriptSha256=lrat.digest(trace.read_bytes()))
runs=[dict(checker="native",purpose="proof",ended="verified",formula={"clauses":2},nativePass=p)]
boundary,streams=lrat.capture(request,ordinary,root,root,runs)
lrat.save(root/"request.json",request)
answer=lrat.complete(root,request,boundary,streams,checker=exe)
assert answer["satModelsChecked"]==2
assert lrat.verify(request,boundary,root/"evidence.zip")["answers"]==answer["answers"]
(root/"evidence.zip").rename("native.zip")
lrat.issue(request,boundary,streams,root/"evidence.zip")
assert lrat._native(exe,"verify-lrat",root)["passes"]==answer["passes"]
with zipfile.ZipFile("evidence.zip","a") as pack:
    pack.writestr("extra",b"x")
try: lrat._native(exe,"verify-lrat",root)
except ValueError: pass
else: raise AssertionError("unexpected member admitted")
log.write_bytes(b"changed")
try: lrat.capture(request,ordinary,root,root,runs)
except ValueError: pass
else: raise AssertionError("recorded log digest ignored")
"#;
    let output=Command::new("python3").arg("-c").arg(program).current_dir(temp.path())
        .arg(std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("python"))
        .arg(env!("CARGO_BIN_EXE_jvmcontract")).output().unwrap();
    assert!(output.status.success(),"{}",String::from_utf8_lossy(&output.stderr));
}
