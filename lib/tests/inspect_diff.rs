//! JVM tooling parity on the same compiler output as the independent archive reader.
use std::process::Command;

#[test]
fn compare_inspection_and_deployment_to_existing_python_readers() {
    jvmcontract::tool_tier!();
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    std::fs::write(dir.join("Demo.java"), r#"
package samples;
interface Face<T> { T get(); }
public class Demo implements Face<String> {
    int field;
    public static Demo make() { return new Demo(); }
    public String get() { return "quoted: ' and \""; }
    public static int value(int n) { return n <= 10 ? n*3 : n-2; }
    public static int helper(int n) { return value(n); }
    public static Runnable lambda() { return () -> value(7); }
    public int action(int[] a) {
        try { if (a.length>0) a[0] = value(1); return a[0]; }
        catch (RuntimeException e) { field = 4; throw e; }
    }
}
"#).unwrap();
    assert!(Command::new("javac").args(["-g","-parameters","-d",".","Demo.java"]).current_dir(dir).status().unwrap().success());
    assert!(Command::new("jar").args(["cf","demo.jar","samples"]).current_dir(dir).status().unwrap().success());
    let program = r#"
import sys, hashlib, os, json, pathlib, subprocess
sys.path.insert(0,sys.argv[1])
from targets import jvm_inspect as live, runtime_jar as old, entry_discovery as entry
jar=pathlib.Path("demo.jar")
path=pathlib.Path("samples/Demo.class")
data=path.read_bytes()
assert live._declarations(data,True)==old._declarations(data,True)
for name in ("methods","class_flags","this_class","super_class","interfaces","references","source_file"):
    assert getattr(live,name)(data)==getattr(old,name)(data),name
assert live.classes(jar)==old.classes(jar)
assert live.feature_needed(jar)==old.feature_needed(jar)
assert live.type_references(data,"samples/Demo")==old.type_references(data,"samples/Demo")
record=live.decoded(data)
assert len(record["bootstrapMethods"])==1
assert live.descriptor("(Ljava/lang/String;[I)V")["parameterTypes"]==["java.lang.String","int[]"]
by_name={m["name"]:m for m in record["methods"]}
assert by_name["action"]["exceptionTable"] and by_name["action"]["localVariableTable"]
assert by_name["value"]["profiles"]["local-integral"]
assert not by_name["action"]["profiles"]["local-integral"]
assert by_name["helper"]["profiles"]["static-integral-closure"]
call=next(i for i in by_name["helper"]["instructions"] if i["member"])
site=dict(code_sha256=by_name["helper"]["codeSha256"],pool_sha256=record["poolSha256"])
assert old.member_at_code_index(data,"helper","(I)I",call["pc"],**site)==live.member_at_code_index(data,"helper","(I)I",call["pc"],**site)
query={"class":"samples.Demo","method":"helper","descriptor":"(I)I","pc":call["pc"],"codeSha256":site["code_sha256"]}
rows=live.inspect(classpath=[str(jar),str(jar)],inventory=True,classes=["samples.Demo","java.lang.Object"],memberAtPc=[query,dict(query,pc=call["pc"]+1)])
assert rows["inventory"]["duplicates"]["samples/Demo"]==[0,1] and rows["memberAtPc"]==[call,None]
assert rows["classes"][1]["binding"]["origin"]=="bootstrap"
graph=live.deployment([jar],[jar],17)
assert not graph["methods"] and not graph["classes"]
small=live.deployment([jar],[jar],17,calls_only=True)
for side in ("before","after"):
    assert small[side]["reverse"]==graph[side]["reverse"] and "typeReferences" not in small[side]
    for key,row in small[side]["methods"].items():
        assert row=={k:v for k,v in graph[side]["methods"][key].items() if k!="sites"}
v=graph["before"]
assert v["reverse"]["samples/Demo#value(I)I"]
assert "samples/Demo#make()Lsamples/Demo;" in v["producers"]["samples/Demo"]
assert "array-write" in {kind for s in v["methods"]["samples/Demo#action([I)I"]["sites"] for kind in s["kinds"]}
digest=hashlib.sha256(jar.read_bytes()).hexdigest()
sides=[entry.Index().view([jar],[digest],17) for _ in range(2)]
os.environ["JVMCONTRACT"]="not-installed"
original=entry.fingerprints(sides[0].winners["samples/Demo"][1])
os.environ["JVMCONTRACT"]=sys.argv[2]
assert entry.changes(*sides)==([],set(),[])
assert sides[0].graph and original==entry.fingerprints(sides[0].winners["samples/Demo"][1])
"#;
    let exe = env!("CARGO_BIN_EXE_jvmcontract");
    let output = Command::new("python3").current_dir(dir).arg("-c").arg(program)
        .arg(std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../examples/tools"))
        .arg(exe).env("JVMCONTRACT",exe).output().unwrap();
    assert!(output.status.success(),"{}",String::from_utf8_lossy(&output.stderr));
}
