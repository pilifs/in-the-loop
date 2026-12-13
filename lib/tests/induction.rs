//! No solver. Check the path-level translation against the frozen independent generator.
use std::process::Command;

#[test]
fn induction_emission_matches_the_original_smt_and_rejects_initializer_effects() {
    jvmcontract::tool_tier!();
    let temp=tempfile::tempdir().unwrap();
    let dir=temp.path();
    std::fs::write(dir.join("ArrayOps.java"), r#"
public class ArrayOps {
    public static int first(int[] a, int v) { return find(a,v,0,a.length); }
    private static int find(int[] a,int v,int from,int to) {
        for (int i=from; i<to; i++) if (a[i]==v) return i;
        return -1;
    }
    public static int wide(long[] a, long v) { return seek(a,v,0,a.length); }
    private static int seek(long[] a,long v,int from,int to) {
        for (int i=from; i<to; i++) if (a[i]==v) return i;
        return -1;
    }
    public static void fill(int[] a,int from,int to,int v) {
        for (int i=from; i<to; i++) a[i]=v;
    }
}
class Unqualified {
    static int initialized = 42;
    static void fill(int[] a,int from,int to,int v) { for (int i=from;i<to;i++) a[i]=v; }
}
"#).unwrap();
    assert!(Command::new("javac").args(["-d",".","ArrayOps.java"]).current_dir(dir).status().unwrap().success());
    let program=r#"
import json,sys,subprocess,shutil
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import jvm_array_induction as old
def reference(obj,domain):
    # Read the independent generator's SMT before any solver process is launched.
    from unittest.mock import patch
    class Done(Exception): pass
    with patch.object(old.shutil,"which",return_value="/unused"),patch.object(old.subprocess,"run",side_effect=Done):
        try: old.solve(obj,domain,Path("."),1)
        except Done: return Path("obligations.smt2").read_bytes()
methods,_=old.methods(shutil.which("javap"),Path("ArrayOps.class"))
for name,desc,rule in [("first","([II)I","first-index"),("wide","([JJ)I","first-index"),("fill","([IIII)V","range-fill")]:
    obj=old.Induction(methods,rule)
    expected=reference(obj,obj.generate(name,desc))
    command=[sys.argv[2],"induce","ArrayOps#"+name+desc,"--rule",rule,"--classes",".","--work",name,"--emit-only","--json"]
    result=json.loads(subprocess.check_output(command))
    assert result["status"]=="generated" and result["solver"] is None
    assert (Path(name)/"obligations.smt2").read_bytes()==expected,name
command[2]="Unqualified#fill([IIII)V"
blocked=subprocess.run(command,capture_output=True)
assert blocked.returncode and b"unqualified initializer" in blocked.stderr
"#;
    let out=Command::new("python3").arg("-c").arg(program).current_dir(dir)
        .arg(std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("python"))
        .arg(env!("CARGO_BIN_EXE_jvmcontract")).output().unwrap();
    assert!(out.status.success(),"{}",String::from_utf8_lossy(&out.stderr));
}
