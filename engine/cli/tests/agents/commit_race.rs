use super::*;

pub(super) fn run(m: Machine) {
    fs::set_permissions(m.path(""), fs::Permissions::from_mode(0o700)).unwrap();
    let repo = m.repository("race");
    git_opt::prepare(&repo);
    let base = m.git(&repo, &["rev-parse", "HEAD"]);
    m.read(&repo, &["agents", "git", "on"]);

    // Move the ref after Git has given the transaction to the observer but
    // before it sees the post-commit notification. Leave the hooks intact.
    symlink(env!("CARGO_BIN_EXE_itl"), m.path("bin/real-itl")).unwrap();
    m.script("itl", r#"#!/bin/sh
if test "$3" = post-commit; then
    git rev-parse HEAD > "$HOME/made"
    git update-ref HEAD "$(git rev-parse HEAD^)" "$(cat "$HOME/made")"
fi
exec "$HOME/bin/real-itl" "$@"
"#);
    m.git(&repo, &["-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit", "-q", "--allow-empty", "-m", "racing"]);
    let made = fs::read_to_string(m.path("made")).unwrap();
    assert_ne!(made, base);
    assert_eq!(m.git(&repo, &["rev-parse", "HEAD"]), base);
    let observations = |rev: &str| m.json(&repo, &["why", rev.trim(), "--json=v2"])["git"]["observations"].clone();
    assert_eq!(observations(&made).as_array().unwrap().len(), 1);
    assert_eq!(observations(&base), json!([]));
}
