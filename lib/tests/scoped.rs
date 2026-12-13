//! End-to-end checks for explicit proof boundaries and access to a non-public declaration.
use std::process::Command;
use serde_json::Value;

#[test]
fn scoped_claims_stay_out_of_whole_method_evidence() {
    jvmcontract::tool_tier!();
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    std::fs::write(dir.join("Context.java"), r#"
package local;
class Context {
    static int read(int n) { return 1; }
    protected static int guarded(int n) { return n < 0 ? read(n) : 0; }
    static int output(int n) {
        java.io.PrintWriter w = new java.io.PrintWriter(System.out);
        w.println(n);
        return n;
    }
}
"#).unwrap();
    assert!(Command::new("javac").current_dir(dir).args(["-parameters","-g","-d",".","Context.java"]).status().unwrap().success());
    let run = |method: &str, options: &[&str]| {
        let output = Command::new(env!("CARGO_BIN_EXE_jvmcontract")).current_dir(dir)
            .args(["prove","--engine","native","--gaps","strict","--json","--classes",".","--allow-non-public",method])
            .args(options).output().unwrap();
        let row: Value = serde_json::from_slice(&output.stdout).unwrap_or_else(|_| panic!("{}", String::from_utf8_lossy(&output.stderr)));
        assert_eq!(row["schema"], "jvmcontract-scoped-proof/v1");
        assert_eq!(row["wholeMethodProof"], false);
        assert!(row.get("wire_version").is_none());
        assert_eq!(row["outcome"]["stated"]["kind"], "scoped-property", "{row}");
        assert!(row["outcome"]["stated"]["assumptions"].as_array().unwrap().iter().any(|a| a["text"] == row["scope"]["statement"]));
        row
    };
    let cut = run("local.Context#guarded", &["--stop-at","local.Context#read","--assert","result == 0"]);
    assert_eq!(cut["outcome"]["verdict"], "verified", "{cut}");
    assert!(cut["scope"]["symbolicVisits"]["local/Context#read(I)I"].as_u64().unwrap() >= 1);
    let guard = run("local.Context#guarded", &["--stop-at","local.Context#read","--require-unreached","--assume","n >= 0","--assert","result == 0"]);
    assert_eq!(guard["outcome"]["verdict"], "verified", "{guard}");
    let abstracted = run("local.Context#guarded", &["--abstract-call","local.Context#read","--assert","n < 0 || result == 0"]);
    assert_eq!(abstracted["outcome"]["verdict"], "verified", "{abstracted}");
    let sink = run("local.Context#output", &["--assume-system-out-sink","--assert","result == n"]);
    assert_eq!(sink["outcome"]["verdict"], "verified", "{sink}");
    let negative = run("local.Context#guarded", &["--stop-at","local.Context#read","--assert","false"]);
    assert_eq!(negative["outcome"]["verdict"], "violation", "{negative}");
    assert_eq!(negative["outcome"]["replay"]["by"], "jvm");
    assert_eq!(negative["outcome"]["replay"]["reproduced"], true);
}
