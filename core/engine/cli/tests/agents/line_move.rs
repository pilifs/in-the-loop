//! Synthetic private writer refs. The only evidence disclosed by a
//! replacement is the predecessor ID and its writer record.
use super::*;

pub(super) fn run(m: Machine) {
    let repo = m.repository("rewrite");
    let base = m.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned();
    let make = |parents: &[&str], body: &str| {
        let mut args = vec!["-c","user.name=A","-c","user.email=a@example.invalid","commit-tree","HEAD^{tree}","-m",body];
        for p in parents { args.extend(["-p", p]); }
        m.git(&repo, &args).trim().to_owned()
    };
    let (old, new) = (make(&[&base], "original"), make(&[&base], "rebuilt"));
    let before = make(&[&old], "previous tip");
    let after = make(&[&new], "current tip");
    let descriptor = |kind: &str, previous: Option<&str>, from: Option<&str>, to: &str| json!({
        "schema":"itl-commit-writer/v1", "repository":"fixture", "line":"develop", "kind":kind,
        "previous":previous, "before":from, "after":to
    });
    let start = make(&[&base], &descriptor("WriterInitialized", None, None, &base).to_string());
    let prior = make(&[&start], &descriptor("CommitLanded", Some(&start), Some(&base), &before).to_string());
    let mut barrier = json!({"schema":"itl-commit-writer/v1","kind":"WriterBarrier","version":1,"generation":1,
                             "mode":"paused","repository":"fixture","journal":prior,"tip":before});
    let paused = make(&[], &barrier.to_string());
    barrier["schema"] = json!("itl-guarded-writer-barrier/v1");
    barrier["generation"] = json!(2);
    let pin = |key: &str, oid: &str| { m.git(&repo, &["update-ref", &format!("refs/itl/writer/v1/{key}"), oid]); };
    pin("base", &start);

    let install = |to: &str, excluded: &str, owner: &str| {
        let mut doc = descriptor("LineReplaced", Some(&prior), Some(&before), to);
        doc["repository"] = json!(owner);
        doc["mapping"] = json!({(old.clone()):new,(before.clone()):to});
        doc["first"] = json!(old);
        doc["base"] = json!(base);
        doc["outgoing"] = json!(2);
        doc["hold"] = json!("synthetic-private-label");
        doc["inventory"] = json!("f".repeat(64));
        let record = make(&[&prior], &doc.to_string());
        let mut active = barrier.clone();
        active["tip"] = json!(to);
        active["journal"] = json!(record);
        active["excluded"] = json!([excluded]);
        active["replacements"] = json!([record]);
        let step = make(&[&paused], &active.to_string());
        active["mode"] = json!("active");
        active["generation"] = json!(3);
        let control = make(&[&step], &active.to_string());
        pin("control", &control);
        pin("journal", &record);
        pin("line", to);
        pin(&format!("retained/{record}"), &before);
        (control, record)
    };
    let why = |rev: &str| m.json(&repo, &["why", rev, "--json=v2"]);
    let (control, record) = install(&after, &old, "fixture");
    for (previous, current) in [(&old,&new), (&before,&after)] {
        let report = why(current);
        assert_eq!(report["snapshot"]["control"], control);
        assert_eq!(report["predecessors"], json!([{"basis":"writer-line","commit":previous,"record":record}]));
        assert!(!report.to_string().contains("synthetic-private-label"));
        assert_eq!(report["origins"], json!([]));
    }
    assert_eq!(why(&old)["predecessors"], json!([]));
    let refused = || {
        let answer = why(&new);
        assert_eq!(answer["predecessors"], json!([]));
        assert!(answer["gaps"].as_array().unwrap().iter().any(|g| g["reason"] == "writer-mapping-unavailable"));
    };
    pin(&format!("retained/{record}"), &old);
    refused();
    install(&after, &before, "fixture");
    refused();
    install(&after, &old, "another");
    refused();
    // Both histories have the same size but the new tip gained a parent.
    install(&make(&[&new,&base], "different merge"), &old, "fixture");
    refused();
}
