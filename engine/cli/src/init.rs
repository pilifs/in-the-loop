//! Set up one Git project. Add the missing files, then list what only the people
//! and agents working there can do. Each run looks again, so a repeat is the check.
use crate::{capture, catalog, report, sessions::Details, Result};
use itl_adapters::git;
use itl_local::Store;
use itl_standard::{Invocation, Oid, Outcome};
use std::{collections::HashMap, env, ffi::OsString, fs, io::{ErrorKind, Write}, os::unix::fs::MetadataExt, path::Path};

const GUIDE: &str = ".itl/README.md";
const SETTINGS: &str = ".itl/project.toml";
// The same for every repository. How to split one is its owner's choice.
const FILES: [(&str, &str); 2] = [(GUIDE, include_str!("init/guide.md")), (SETTINGS, "\
# One project by default, even in a monorepo. Add [projects.NAME] tables only if you want to split it.
schema = \"itl-project/v1\"
")];
/// Where agents look first. The project's own introduction is the fallback.
const INSTRUCTIONS: [&str; 5] = ["AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", "GEMINI.md", "README.md"];
const HELP: &str = "usage: itl init [--history]

Set up this Git project. Adds a short guide and settings under .itl/ if they are missing,
then lists what is left to do. Existing files must be regular, unshared files.
It changes no other file. Run it again to check.

  --history  also add shared questions about recorded runs and picks";

pub fn run(args: &[OsString]) -> Result<i32> {
    let history = match &args[1..] {
        [] => false,
        [flag] if flag == "--history" => true,
        [flag] if flag == "--help" || flag == "-h" => { println!("{HELP}"); return Ok(0); }
        _ => return Err("expected itl init [--history]".into()),
    };
    let root = git::root(&env::current_dir()?)?;
    add(&root)?;
    if history {
        let status = catalog::run(args)?;
        if status != 0 { return Ok(status); }
    }
    report::print(Store::read(&root)?, false, |store, _, out| remaining(&root, store, out))?;
    Ok(0)
}

fn add(root: &Path) -> Result<()> {
    let folder = root.join(".itl");
    match fs::create_dir(&folder) {
        Err(e) if e.kind() != ErrorKind::AlreadyExists => return Err(e.into()),
        _ => {}
    }
    // Following a link could write outside the project.
    if !folder.symlink_metadata()?.is_dir() { return Err(".itl is not a folder".into()); }
    // The catalog requires unshared regular files. Check both destinations
    // before adding a missing sibling. Creation still has to be exclusive.
    let mut missing = Vec::new();
    for (name, text) in FILES {
        match root.join(name).symlink_metadata() {
            Ok(m) if m.is_file() && m.nlink() == 1 => println!("Kept {name}"),
            Ok(_) => return Err(format!("expected an unshared regular file at {name}").into()),
            Err(e) if e.kind() == ErrorKind::NotFound => missing.push((name, text)),
            Err(e) => return Err(format!("cannot check {name} ({e})").into()),
        }
    }
    for (name, text) in missing {
        fs::File::create_new(root.join(name)).and_then(|mut file| file.write_all(text.as_bytes()))
            .map_err(|e| format!("cannot create {name} ({e})"))?;
        println!("Added {name}");
    }
    Ok(())
}

fn remaining(root: &Path, store: &Store, out: &mut Vec<u8>) -> Result<()> {
    let mut steps = Vec::new();
    let path = env::var_os("PATH").unwrap_or_default();
    if !env::split_paths(&path).any(|dir| dir.join("itl").metadata().is_ok_and(|m| m.is_file() && m.mode() & 0o111 != 0)) {
        steps.push(format!("Put itl on your PATH, so the commands below work. It is at {}", env::current_exe()?.display()));
    }

    let mentions = |text: Vec<u8>| text.windows(GUIDE.len()).any(|part| part == GUIDE.as_bytes());
    // Match the committed-file size limit. Do not read or suggest editing
    // instructions through a symlink, including a linked .claude directory.
    let mut present: Vec<_> = INSTRUCTIONS.into_iter().filter(|name| {
        if name.starts_with(".claude/") && !root.join(".claude").symlink_metadata().is_ok_and(|m| m.is_dir()) {
            return false;
        }
        root.join(name).symlink_metadata().is_ok_and(|m| m.is_file() && m.len() <= capture::LIMIT)
    }).collect();
    let pointer = present.iter().find(|name| capture::read_file(&root.join(name)).is_ok_and(mentions)).copied();
    if pointer.is_none() {
        if present.len() > 1 { present.retain(|name| *name != "README.md"); }
        let place = if !present.is_empty() {
            present.join(" or ")
        } else if root.join("README.md").symlink_metadata().is_err_and(|e| e.kind() == ErrorKind::NotFound) {
            "a new README.md".into()
        } else {
            "a regular instruction file up to 1 MiB (such as AGENTS.md or CLAUDE.md)".into()
        };
        steps.push(format!("Point others to the guide. Add a line like this to {place}:\n     \
                            Use itl to record checks worth finding again. See {GUIDE}."));
    }

    let head = git::resolve(root, "HEAD").ok();
    let committed = |name: &str| head.as_ref().and_then(|head| git::file(root, &head.id, name, capture::LIMIT).ok());
    // Each lookup starts Git. Try the worktree's pointer first, then the
    // other files in case the pointer moved since the last commit.
    let instructions = pointer.into_iter().chain(INSTRUCTIONS.into_iter().filter(|name| Some(*name) != pointer));
    let needs_commit = FILES.iter().any(|(name, _)| committed(name).is_none())
        || !instructions.filter_map(committed).any(mentions);

    // Only Git keeps a branch checked out. After setup the distinction
    // matters only in a checkout that might use jj.
    let has_jj = root.join(".jj").is_dir();
    let branch = if needs_commit || has_jj { git::branch(root)? } else { None };
    let jj = branch.is_none() && has_jj;
    if needs_commit {
        let line = pointer.map_or("that line".into(), |name| format!("the line in {name}"));
        let tool = match branch {
            Some(branch) => format!("Git, on branch {branch}"),
            None if jj => "jj".into(),
            None => "Git, with no branch checked out".into(),
        };
        steps.push(format!("Commit only the setup changes to {GUIDE} and {SETTINGS}, plus {line}. This checkout uses {tool}."));
    }

    // Existing links still count after HEAD moves. For a new link to HEAD,
    // suggest only a check started there, after the setup commit.
    let details = Details::display(store, out)?;
    let view = store.view();
    let name = |row: &Invocation| details.label(row.id).map_or_else(|| row.id.to_string(), |text| format!("{text:?}"));
    let passed = || view.invocations().rev().filter(|row| row.outcome == Some(Outcome::Exit(0)));
    let sessions: HashMap<_, _> = view.claims().filter(|c| c.withdrawn_by.is_none())
        .map(|c| (c.session, &c.commit)).collect();
    let links: HashMap<_, _> = details.links.values().filter(|l| l.withdrawn_by.is_none())
        .map(|l| (l.invocation, &l.commit)).collect();
    let linked = if links.is_empty() && sessions.is_empty() { None } else {
        passed().find_map(|row| links.get(&row.id).or_else(|| sessions.get(&row.session)).map(|commit| (row, commit)))
    };
    if linked.is_none() {
        let target = head.filter(|_| !needs_commit).map(|head| Oid::try_from(head.id)).transpose()?;
        let latest = target.and_then(|id| passed().find(|row| row.base.as_ref() == Some(&id) && details.complete_for(row.id)));
        if latest.is_none() {
            steps.push("Record a quick check, one that passes in seconds:\n     itl run --label \"NAME\" -- COMMAND".into());
        }
        let (check, id) = latest.map_or(("the check".into(), "INVOCATION".into()), |row| (name(row), row.id.to_string()));
        let note = if jj { ", where HEAD is jj's @-" } else { "" };
        steps.push(format!("Link {check} to the commit it supports{note}:\n     itl link --invocation {id} HEAD"));
    }

    if let (true, Some((row, commit))) = (steps.is_empty(), linked) {
        writeln!(out, "Ready. {} passed and is linked to commit {}.", name(row), &commit.to_string()[..12])?;
        return Ok(());
    }
    writeln!(out, "\nLeft to do:")?;
    for (number, step) in steps.iter().enumerate() { writeln!(out, "  {}. {step}", number + 1)?; }
    writeln!(out, "Skip what the user doesn't want. Run itl init again to see what is left.")?;
    Ok(())
}
