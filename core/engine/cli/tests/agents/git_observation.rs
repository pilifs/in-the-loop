//! The same tree occurs before and after the amend. Only the observed
//! command has a maker, and only the original head has a review.
use super::*;
use collaboration::{Pair, WORKER, REVIEWER};

pub(super) fn run(m: Machine) {
    fs::set_permissions(m.path(""), fs::Permissions::from_mode(0o700)).unwrap();
    let p = Pair::new(&m);
    let repo = &p.repo;
    git_opt::prepare(repo);
    let head = || m.git(repo, &["rev-parse", "HEAD"]).trim().to_owned();
    let before = p.why(&p.base);
    assert_eq!(before["git"]["parents"], json!([]));
    assert_eq!(before["git"]["observations"], json!([]));
    assert_eq!(before["coverage"]["maker"], "not on record");
    assert_eq!(before["coverage"]["predecessor"], "not on record");
    assert!(p.text(&p.base).contains("Maker      not on record"));
    m.script("codex", &client(""));
    m.read(repo, &["agents", "on"]);
    m.read(repo, &["agents", "git", "on"]);
    for name in ["SessionStart", "UserPromptSubmit", "PreToolUse"] {
        let data = json!({"session_id":WORKER, "hook_event_name":name, "tool_name":"Bash",
            "source":"startup", "turn_id":"private-turn", "tool_use_id":"private-call"});
        m.call(&mut m.command(repo, "sh"), "itl hook codex", data, json!({}));
    }
    let identity = ["-c","user.name=A","-c","user.email=a@example.invalid"];
    let made = m.command(repo, "codex").env("CODEX_SESSION_ID",WORKER).env("CODEX_TOOL_CALL_ID","private-call")
        .args(["run","git"]).args(identity).args(["commit","-q","--allow-empty","-m","private-message"]).output().unwrap();
    good(made);
    let old = head();
    p.status(REVIEWER,"reviewed","one",&p.base,&old);
    let answer = m.json(repo, &["why",&old,"--json=v2","--tools"]);
    assert!(!answer.to_string().contains("private-") && !answer.to_string().contains("a@example.invalid"));
    assert_eq!(answer["coverage"]["review"], "reviewed");
    assert_eq!(answer["coverage"]["maker"], "recorded");
    let origin = &answer["origins"][0];
    assert_eq!(origin["source"], "git");
    assert_eq!(origin["extent"], "committing-call");
    assert_eq!(origin["receipt"]["caller"]["basis"], "observed-call");
    assert_eq!(origin["tools"][0]["id"], origin["receipt"]["caller"]["call"]);
    assert_eq!(origin["turns"], json!([origin["receipt"]["caller"]["turn"]]));
    assert_eq!(origin["record"], answer["git"]["observations"][0]["record"]);
    let saved = m.path("saved.json");
    fs::write(&saved, answer.to_string()).unwrap();
    let git = |args: &[&str]| good(m.command(repo, "git").args(identity).args(args).output().unwrap());
    git(&["commit","--amend","-q","--allow-empty","-m","amended"]);
    let new = head();
    let result = p.why(&new);
    assert_eq!(result["git"]["tree"],answer["git"]["tree"]);
    assert_eq!(result["coverage"]["review"],"not on record");
    assert_eq!(result["origins"],json!([]));
    assert_eq!(result["git"]["observations"].as_array().unwrap().len(),1);
    assert_eq!(result["predecessors"][0]["commit"],old);
    assert_eq!(result["predecessors"][0]["action"],"amend");
    assert_eq!(result["predecessors"][0]["basis"],"post-rewrite");
    assert!(p.text(&new).contains(&format!("Predecessor  {old}  ·  amend")));
    let branch = p.commit(&[&p.base],"other");
    git(&["branch","other",&branch]);
    git(&["reset","--hard","-q",&branch]);
    // An application can spell the same source, kind and key. It cannot
    // introduce an observer attachment under the Git cause.
    let fake = json!([{"source":"git/observer","kind":"GitRewriteObserved","version":1,
        "key":format!("amend/{old}/{branch}"),"inputs":[],"data":{"action":"amend","before":old,"commit":branch}}]);
    good(m.command(repo,"sh").args(["-c",&format!("echo '{fake}' | itl events append")]).output().unwrap());
    let no = p.why(&branch);
    assert_eq!(no["git"]["observations"], json!([]));
    assert_eq!(no["predecessors"], json!([]));
    git(&["reset","--hard","-q",&new]);
    git(&["rebase","--onto",&branch,&p.base]);
    let rebased = head();
    let amend_edges = result["predecessors"].clone();
    let result = p.why(&rebased);
    assert_eq!(result["predecessors"][0]["action"],"rebase");
    assert_eq!(result["predecessors"][0]["commit"],new);
    assert_eq!(result["origins"],json!([]));
    assert_eq!(result["coverage"]["review"],"not on record");
    m.read(repo, &["agents","git","off"]);
    assert_eq!(m.json(repo, &["why",&old,"--as-of",saved.to_str().unwrap()]),answer);
    assert_eq!(p.why(&rebased),result);
    assert_eq!(m.json(repo,&["why",&new,"--origins","--json"])["origins"],json!([]));
    let clone = m.path("other");
    git(&["clone","-q","--local",".",clone.to_str().unwrap()]);
    let ordinary = m.json(&clone,&["why","--json=v2"]);
    assert_eq!(ordinary["commit"],rebased);
    assert_eq!(ordinary["git"]["parents"],json!([branch]));
    for field in ["maker","review","predecessor"] { assert_eq!(ordinary["coverage"][field],"not on record"); }
    assert!(ordinary["predecessors"].as_array().unwrap().is_empty());

    // Remove only the unreachable intermediate object in this fixture.
    // Its recorded predecessor still explains the next step of the chain.
    fs::remove_file(repo.join(".git/objects").join(&new[..2]).join(&new[2..])).unwrap();
    let pruned = p.why(&new);
    assert!(pruned["git"].is_null());
    assert_eq!(pruned["predecessors"], amend_edges);
    assert_eq!(pruned["coverage"]["predecessor"],"recorded");
    assert_eq!(pruned["origins"],json!([]));
    assert!(p.text(&new).contains(&format!("Predecessor  {old}  ·  amend")));
    fs::write(&saved, pruned.to_string()).unwrap();
    assert_eq!(m.json(repo, &["why",&new,"--as-of",saved.to_str().unwrap()]),pruned);
}
