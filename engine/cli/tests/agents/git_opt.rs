use super::*;

// The shell running Cargo can have umask 0000. Give each synthetic
// hook target the ordinary permissions required for recording.
pub(super) fn prepare(repo: &Path) {
    fs::create_dir_all(repo.join(".git/hooks")).unwrap();
    for (name, mode) in [(".git", 0o755), (".git/hooks", 0o755), (".git/config", 0o644)] {
        fs::set_permissions(repo.join(name), fs::Permissions::from_mode(mode)).unwrap();
    }
}

pub(super) fn run(m: Machine) {
    fs::set_permissions(m.path(""), fs::Permissions::from_mode(0o700)).unwrap();
    let repo = m.repository("project");
    prepare(&repo);
    let linked = m.path("linked");
    m.git(&repo, &["worktree", "add", "-q", "--detach", linked.to_str().unwrap()]);
    let hooks = repo.join(".git/hooks");
    let [transaction, commit, rewrite] = ["reference-transaction", "post-commit", "post-rewrite"].map(|name| hooks.join(name));
    let on = ["agents", "git", "on"];
    let status = || m.read(&repo, &["agents", "git"]);
    assert!(status().contains("Git commits  Off"));
    m.read(&repo, &["agents", "on"]);
    assert!(!transaction.exists() && !commit.exists() && !rewrite.exists());

    for (name, mode) in [(".git", 0o777), (".git/hooks", 0o777), (".git/config", 0o666)] {
        fs::set_permissions(repo.join(name), fs::Permissions::from_mode(mode)).unwrap();
        assert!(!m.itl(&repo, &on).status.success());
        assert!(!commit.exists() && !rewrite.exists() && !transaction.exists());
        prepare(&repo);
    }
    // A configured path can come from outside the repository.
    let custom = m.command(&repo, "itl").env("GIT_CONFIG_COUNT", "1").env("GIT_CONFIG_KEY_0", "core.hooksPath")
        .env("GIT_CONFIG_VALUE_0", "somewhere").args(on).output().unwrap();
    assert!(!custom.status.success() && String::from_utf8_lossy(&custom.stderr).contains("core.hooksPath"));
    fs::create_dir_all(&hooks).unwrap();
    fs::write(&rewrite, "#!/bin/sh\ntouch never\n").unwrap();
    fs::set_permissions(&rewrite, fs::Permissions::from_mode(0o700)).unwrap();
    assert!(!m.itl(&repo, &on).status.success());
    assert!(!transaction.exists() && !commit.exists() && !repo.join("never").exists());
    assert_eq!(fs::read_to_string(&rewrite).unwrap(), "#!/bin/sh\ntouch never\n");
    fs::rename(&rewrite, hooks.join("pre-commit")).unwrap();

    m.read(&linked, &on);
    assert_eq!(m.read(&repo, &on), status());
    assert!(m.read(&repo, &["agents"]).contains("Git commits  On"));
    let missing = m.path("bin/saved");
    fs::rename(m.path("bin/itl"), &missing).unwrap();
    let run = m.command(&repo, transaction.to_str().unwrap()).arg("committed").output().unwrap();
    assert!(run.status.success() && run.stdout.is_empty() && run.stderr.is_empty());
    fs::rename(missing, m.path("bin/itl")).unwrap();

    fs::write(&commit, "replaced").unwrap();
    assert!(status().contains("Unavailable"));
    assert!(!m.itl(&repo, &on).status.success());
    m.read(&repo, &["agents", "git", "off"]);
    assert!(!transaction.exists() && !rewrite.exists());
    assert_eq!(fs::read_to_string(&commit).unwrap(), "replaced");
    assert!(m.read(&repo, &["agents"]).starts_with("On in this repository"));
    fs::remove_file(&commit).unwrap();
    m.read(&repo, &on);
    m.read(&linked, &["agents", "off"]);
    assert!(status().contains("Git commits  Off"));
    assert!(!transaction.exists() && !commit.exists() && !rewrite.exists());
    assert!(hooks.join("pre-commit").exists() && !repo.join("never").exists());
}
