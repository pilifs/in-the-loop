//! Compare the installed CLI against the historical standard-library reader and a real class loader fixture.
use std::process::Command;
use serde_json::Value;

#[test]
fn archive_entry_digests_and_metadata_agree_with_python() {
    jvmcontract::tool_tier!();
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let program = r#"
import sys,zipfile,json,os
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import archives
for i in (0,1):
    with zipfile.ZipFile(str(i)+'.jar','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\r\nID: '+str(i)+'\r\n\r\n')
        z.writestr('META-INF/services/Example','provider'+str(i))
        z.writestr('directory/',b'')
        z.writestr('é😀"\\name\n',b'abc'*40000)
        z.writestr('stored',b'hello',zipfile.ZIP_STORED)
path=Path("0.jar")
record=archives._python_identity(path,True)
assert archives._native(path,True)==record
assert archives.members(path)==record["members"]
print(json.dumps(record))
"#;
    let exe = env!("CARGO_BIN_EXE_jvmcontract");
    let python = Command::new("python3").arg("-c").arg(program)
        .arg(std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../jobs"))
        .current_dir(root).env("JVMCONTRACT",exe).output().unwrap();
    assert!(python.status.success(), "{}", String::from_utf8_lossy(&python.stderr));
    let expected: Value = serde_json::from_slice(&python.stdout).unwrap();
    for jobs in [1,4] {
        let mut actual = jvmcontract::archive_id::identity(&root.join("0.jar"),true,jobs).unwrap();
        actual.as_object_mut().unwrap().remove("schema");
        assert_eq!(actual, expected);
    }
    std::fs::write(root.join("request.json"),r#"{"sides":{"example":{"classpath":["0.jar","1.jar"],
        "resources":["META-INF/MANIFEST.MF","META-INF/services/Example"],"memberDiff":[0,1]}}}"#).unwrap();
    let out = Command::new(exe).current_dir(root).args(["class-bindings","--request","request.json","--ignore-manifest"]).output().unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let answer: Value = serde_json::from_slice(&out.stdout).unwrap();
    let side = &answer["sides"]["example"];
    assert_eq!(side["memberDiff"]["changed"],serde_json::json!(["META-INF/services/Example"]));
    assert_eq!(side["resources"]["META-INF/services/Example"][0]["text"],"provider0");
    assert_eq!(side["resources"]["META-INF/services/Example"][1]["text"],"provider1");
    assert_eq!(side["resources"]["META-INF/MANIFEST.MF"][1]["sections"][0][1]["value"],"1");
}

#[test]
fn jar_relocation_and_gap_inventory_keep_overloads() {
    jvmcontract::tool_tier!();
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    std::fs::write(dir.join("A.java"),
        "package p; public class A { static int v(){return 2;} public static int v(int x){return v()+x;} }").unwrap();
    assert!(Command::new("javac").args(["-d",".","A.java"]).current_dir(dir).status().unwrap().success());
    assert!(Command::new("jar").args(["cf","a.jar","p"]).current_dir(dir).status().unwrap().success());
    let names = jvmcontract::relocate::directory(&dir.join("a.jar"),&dir.join("out"),"before").unwrap();
    assert!(names.contains("p/A"));
    let class = jvmcontract::classfile::ClassFile::parse(&std::fs::read(dir.join("out/before/p/A.class")).unwrap()).unwrap();
    assert_eq!(class.name,"before/p/A");
    let out = Command::new(env!("CARGO_BIN_EXE_jvmcontract")).current_dir(dir)
        .args(["gaps","--classes","a.jar","--all-methods","--json"]).output().unwrap();
    assert!(out.status.success(), "{}",String::from_utf8_lossy(&out.stderr));
    let json = String::from_utf8(out.stdout).unwrap();
    assert!(json.contains("p.A#v()I") && json.contains("p.A#v(I)I"),"{json}");
}
