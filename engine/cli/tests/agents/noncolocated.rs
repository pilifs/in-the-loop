//! The fixture never runs a real jj. Its saved workspace list and rewrite
//! record are independent of Git's HEAD and the contents of the child.
use super::*;

fn checkout(root: &Path) {
    fs::create_dir_all(root.join(".jj/working_copy")).unwrap();
    fs::write(root.join(".jj/working_copy/checkout"), "saved").unwrap();
}

fn owner(m: &Machine, root: &Path, target: &str, id: &str) {
    checkout(root);
    let repo = root.join(".jj/repo");
    fs::create_dir_all(repo.join("store")).unwrap();
    fs::write(repo.join("store/git_target"), target).unwrap();
    fs::write(repo.join("config-id"), id).unwrap();
    let config = m.path(".config/jj/repos").join(id);
    fs::create_dir_all(&config).unwrap();
    fs::write(config.join("metadata.binpb"), "registered").unwrap();
}

fn fake_jj(m: &Machine) {
    m.script("jj", r#"#!/bin/sh
set -eu
case "$PWD" in "${HOME%/}/project"|"${HOME%/}/internal") ;; *) exit 1;; esac
[ "$JJ_CONFIG" = "" ]
[ "$1 $2 $3 $4 $5 $6" = "--no-pager --quiet --color never --ignore-working-copy --at-operation=@" ]
shift 6
case "$1" in
workspace) [ "$2 $3" = "list -T" ]; cat "$HOME/list";;
evolog) [ "$2" = "-r" ]; [ "$4 $5 $6 $7" = "-n 1 --no-graph -T" ]
    if [ "$3" = "$(cat "$HOME/revision")" ]; then cat "$HOME/evolution"
    else printf '%s %s ' "$3" "$(cat "$HOME/op")"; fi;;
*) exit 2;;
esac
"#);
}

pub(super) fn run(m: Machine) {
    use collaboration::{Pair, REVIEWER, WORKER};
    let p = Pair::new(&m);
    let child = m.path("side checkout");
    let linked = m.path("linked");
    m.git(&p.repo, &["worktree", "add", "-q", "--detach", linked.to_str().unwrap()]);
    m.script("codex", &client(""));
    m.read(&p.repo, &["agents", "on"]);
    for name in ["SessionStart", "UserPromptSubmit", "PreToolUse"] {
        let data = json!({"session_id":WORKER,"hook_event_name":name,"tool_name":"Bash",
                          "source":"startup","turn_id":"first","tool_use_id":"made"});
        m.call(&mut m.command(&p.repo, "sh"), "itl hook codex", data, json!({}));
    }
    let origin = good(m.command(&p.repo, "codex").env("CODEX_SESSION_ID", WORKER).env("CODEX_TOOL_CALL_ID", "made")
        .args(["run", "itl", "events", "origin"]).output().unwrap());
    let caller: Value = serde_json::from_str(&origin).unwrap();
    assert_eq!(caller["basis"], "observed-call");
    let old = p.commit(&[&p.base], "old");
    let (new, _) = writer(&m, &p.repo)(1, WORKER, &caller, &p.base);
    p.status(REVIEWER, "reviewed", "old", &p.base, &old);
    p.status(WORKER, "handoff", "new", &p.base, &new);
    owner(&m, &p.repo, "../../../.git", &"a".repeat(32));
    for at in [&child, &linked] {
        checkout(at);
        fs::write(at.join(".jj/repo"), "../../project/.jj/repo\n").unwrap();
    }
    fake_jj(&m);
    let list = |root: &Path, parents: &str| format!("{}\0{parents}\0", root.display());
    let saved = list(&child, &new) + &list(&linked, &new);
    let operation = "b".repeat(128);
    fs::write(m.path("op"), &operation).unwrap();
    fs::write(m.path("list"), &saved).unwrap();
    fs::write(m.path("revision"), &new).unwrap();
    fs::write(m.path("evolution"), format!("{new} {operation} {old}")).unwrap();
    fs::create_dir(child.join("src")).unwrap();
    let dirty = child.join("src/work");
    fs::write(&dirty, "not committed").unwrap();
    let why = |at: &Path| m.json(at, &["why", "--json=v2"]);
    let answer = why(&child.join("src"));
    assert_eq!(answer["commit"], new);
    assert_eq!(answer["origins"][0]["turns"], json!([caller["turn"]]));
    assert_eq!(answer["predecessors"], json!([{"commit":old, "basis":"jj-evolog", "operation":operation}]));
    assert_eq!(answer["coverage"]["review"], "not on record");
    let review = p.status(REVIEWER, "reviewed", "new", &p.base, &new);
    let recorded = why(&child);
    assert_eq!(recorded["reviews"][0]["event"], review);
    assert_eq!(recorded, p.why(&new));
    assert_eq!(recorded, m.json(&child, &["why", "jj:@-", "--json=v2"]));
    assert_eq!(recorded, m.json(&child, &["why", &new, "--json=v2"]));
    assert_eq!(m.json(&child, &["why", "--origins", "--json"])["commit"], new);
    assert_eq!(why(&linked)["commit"], p.base);
    assert_eq!(m.json(&linked, &["why", "jj:@-", "--json=v2"])["commit"], new);
    assert_eq!(fs::read_to_string(&dirty).unwrap(), "not committed");
    assert_eq!(m.git(&p.repo, &["rev-parse", "HEAD"]).trim(), p.base);

    // A response for any other object cannot explain this one.
    fs::write(m.path("evolution"), format!("{} {operation} {old}", p.base)).unwrap();
    assert_eq!(why(&child)["predecessors"], json!([]));
    let refused = || assert!(!m.itl(&child, &["why", "--json=v2"]).status.success());
    for bad in [list(&linked, &new), saved.repeat(2), list(&child, &format!("{} {new}", p.base)),
                list(&child, &"0".repeat(40)), list(&child, &"f".repeat(40))] {
        fs::write(m.path("list"), bad).unwrap();
        refused();
    }
    fs::write(m.path("list"), &saved).unwrap();
    let repo = p.repo.join(".jj/repo");
    fs::write(repo.join("config.toml"), "[aliases]").unwrap();
    refused();
    fs::remove_file(repo.join("config.toml")).unwrap();
    fs::write(repo.join("config-id"), "c".repeat(32)).unwrap();
    refused();
    fs::write(repo.join("config-id"), "a".repeat(32)).unwrap();
    let unrelated = m.repository("different");
    fs::write(repo.join("store/git_target"), unrelated.join(".git").to_str().unwrap()).unwrap();
    refused();
    fs::write(repo.join("store/git_target"), "../../../.git").unwrap();
    fs::remove_file(child.join(".jj/repo")).unwrap();
    symlink(&repo, child.join(".jj/repo")).unwrap();
    refused();

    let internal = m.path("internal");
    owner(&m, &internal, "git", &"d".repeat(32));
    let git = internal.join(".jj/repo/store/git");
    m.git(&internal, &["init", "-q", "--bare", git.to_str().unwrap()]);
    let tree = m.git(&git, &["mktree"]);
    let id = m.git(&git, &["-c","user.name=A","-c","user.email=a@example.invalid","commit-tree",tree.trim(),"-m","initial"]);
    fs::write(m.path("list"), list(&internal, id.trim())).unwrap();
    let facts = why(&internal);
    assert_eq!(facts["commit"], id.trim());
    assert_eq!(facts["git"]["tree"], tree.trim());
    assert_eq!(facts["git"]["parents"], json!([]));
    assert_eq!(facts["snapshot"]["sources"], json!({}));
    let saved = m.path("pinned-bare");
    fs::write(&saved, facts.to_string()).unwrap();
    assert_eq!(m.json(&internal, &["why", id.trim(), "--as-of", saved.to_str().unwrap()]),facts);
}

// A new repository can have no config-id yet. Its registered workspace
// can be a valid place to ask about a commit without having a unique @-.
pub(super) fn explicit(m: Machine) {
    let repo = m.repository("project");
    let child = m.path("side");
    let linked = m.path("linked");
    m.git(&repo, &["worktree", "add", "-q", "--detach", linked.to_str().unwrap()]);
    checkout(&repo);
    let local = repo.join(".jj/repo");
    fs::create_dir_all(local.join("store")).unwrap();
    fs::write(local.join("store/git_target"), "../../../.git").unwrap();
    for at in [&child, &linked] {
        checkout(at);
        fs::write(at.join(".jj/repo"), "../../project/.jj/repo").unwrap();
    }
    fake_jj(&m);
    let old = m.git(&repo, &["rev-parse", "HEAD"]).trim().to_owned();
    let new = m.git(&repo, &["-c","user.name=A","-c","user.email=a@example.invalid",
        "commit-tree","HEAD^{tree}","-m","rewritten"]).trim().to_owned();
    let operation = "a".repeat(128);
    fs::write(m.path("revision"), &new).unwrap();
    fs::write(m.path("evolution"), format!("{new} {operation} {old}")).unwrap();
    let list = |parents: &str| fs::write(m.path("list"), format!(
        "{}\0{parents}\0{}\0{parents}\0", child.display(), linked.display())).unwrap();
    list(&new);
    let answer = m.json(&child, &["why", "--json=v2"]);
    assert_eq!(answer["commit"], new);
    assert_eq!(answer["predecessors"], json!([{"commit":old, "basis":"jj-evolog", "operation":operation}]));
    let saved = m.path("answer");
    fs::write(&saved, answer.to_string()).unwrap();
    for parents in [format!("{old} {new}"), "0".repeat(40), String::new(), "f".repeat(40)] {
        list(&parents);
        for rev in ["HEAD", "jj:@-"] {
            assert!(!m.itl(&child, &["why", rev, "--json=v2"]).status.success());
        }
        assert_eq!(m.json(&child, &["why", &new, "--json=v2"]), answer);
        assert_eq!(m.json(&child, &["why", &new, "--as-of", saved.to_str().unwrap()]), answer);
        assert_eq!(m.json(&linked, &["why", &new, "--json=v2"])["predecessors"], answer["predecessors"]);
    }
    assert!(!m.itl(&child, &["why", &"f".repeat(64), "--json=v2"]).status.success());
    list(&format!("{old} malformed"));
    assert!(!m.itl(&child, &["why", &new, "--json=v2"]).status.success());
    list(&new);
    assert!(!local.join("config-id").exists());
    fs::write(local.join("config.toml"), "[aliases]").unwrap();
    assert!(!m.itl(&child, &["why", &new, "--json=v2"]).status.success());
}
