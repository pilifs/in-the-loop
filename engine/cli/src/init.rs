//! Set up one Git project. Add the missing files, then list what only the people
//! and agents working there can do. Each run looks again, so a repeat is the check.
use crate::{agents, capture, catalog, report, sessions::Details, Result};
use itl_adapters::git;
use itl_local::Store;
use itl_standard::{Invocation, Oid, Outcome};
use std::{collections::{BTreeSet, HashMap}, env, ffi::OsString, fs, io::{ErrorKind, Write}, os::unix::fs::MetadataExt, path::Path};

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
then lists what is left to do. It changes no other file. Run it again to check.
The readiness check covers setup. A link records a contribution without certifying test coverage.

  --history  also add shared questions about recorded runs and picks";

pub fn run(args: &[OsString]) -> Result<i32> {
    let history = match &args[1..] {
        [] => false,
        [flag] if flag == "--history" => true,
        [flag] if flag == "--help" || flag == "-h" => {
            writeln!(crate::inference::stdout(), "{HELP}")?;
            return Ok(0);
        }
        _ => return Err("expected itl init [--history]".into()),
    };
    let root = git::root(&env::current_dir()?)?;
    crate::inference::to_reader(|out| add(&root, out))?;
    if history {
        let status = catalog::run(args)?;
        if status != 0 { return Ok(status); }
    }
    report::print(Store::read(&root)?, false, |store, _, out| {
        remaining(&root, store, out)?;
        if agents::offer(&root) {
            writeln!(out, "Optional: itl can record the agents that work here. Ask the user, then see itl agents.")?;
        }
        Ok(())
    })?;
    Ok(0)
}

fn add(root: &Path, out: &mut dyn Write) -> Result<()> {
    let folder = root.join(".itl");
    match fs::create_dir(&folder) {
        Err(e) if e.kind() != ErrorKind::AlreadyExists => return Err(e.into()),
        _ => {}
    }
    // Following a link could write outside the project.
    if !folder.symlink_metadata()?.is_dir() { return Err(".itl is not a folder".into()); }
    // itl reads its settings only from an ordinary file. Look at both before adding either.
    let mut missing = Vec::new();
    for (name, text) in FILES {
        match root.join(name).symlink_metadata() {
            Ok(file) if file.is_file() && file.nlink() == 1 => writeln!(out, "Kept {name}")?,
            Ok(_) => return Err(format!("{name} must be an ordinary file, not a folder or a link").into()),
            Err(e) if e.kind() == ErrorKind::NotFound => missing.push((name, text)),
            Err(e) => return Err(format!("cannot check {name} ({e})").into()),
        }
    }
    for (name, text) in missing {
        fs::File::create_new(root.join(name)).and_then(|mut file| file.write_all(text.as_bytes()))
            .map_err(|e| format!("cannot create {name} ({e})"))?;
        writeln!(out, "Added {name}")?;
    }
    Ok(())
}

fn run_description(row: &Invocation, details: &Details) -> String {
    let label = details.label(row.id).map(|s| format!("  ·  label {s:?}")).unwrap_or_default();
    let base = row.base.as_ref().map_or_else(|| "unknown".into(), |id| id.to_string()[..12].to_owned());
    format!("exit 0  ·  starting HEAD {base}{label}")
}

fn targets(commits: &BTreeSet<&Oid>, head: &str) -> String {
    let noun = if commits.len() == 1 { "commit" } else { "commits" };
    let ids = commits.iter().take(3).map(|id| id.to_string()[..12].to_owned()).collect::<Vec<_>>();
    let mut list = format!("{noun} {}", ids.join(", "));
    if commits.len() > 3 { list += &format!(" and {} more", commits.len() - 3); }
    if !commits.iter().any(|id| id.to_string() == head) { list += " (different from HEAD)"; }
    else if commits.len() > 1 { list += " (including HEAD)"; }
    list
}

fn guide_check(file: &str) -> String {
    // The instructions may point to a file with shell or Git pattern characters.
    // Anchor the literal path at the repository root even when init ran below it.
    let path = file.replace('\'', "'\\''");
    format!("Check the committed guide reference. Use the instructions file you edited.\n     \
             Exit 0 here means only that the file at HEAD mentions {GUIDE}.\n     \
             itl run --label \"committed guide reference\" -- git grep -Fq {GUIDE} HEAD -- ':(top,literal){path}'")
}

fn remaining(root: &Path, store: &Store, out: &mut Vec<u8>) -> Result<()> {
    let mut steps = Vec::new();
    if agents::on_path("itl", None).is_none() {
        steps.push(format!("Put itl on your PATH, so the commands below work. It is at {}", env::current_exe()?.display()));
    }

    // One of these is often a link to another file. Name that file, if it belongs to the project.
    let project = root.canonicalize()?;
    let mut present: Vec<String> = Vec::new();
    for name in INSTRUCTIONS {
        let Ok(file) = root.join(name).canonicalize() else { continue };
        let Some(name) = file.strip_prefix(&project).ok().and_then(Path::to_str) else { continue };
        // The checklist can become an agent's editing instructions. Keep each
        // suggestion on one line and out of shared files and repository metadata.
        if matches!(name, GUIDE | SETTINGS) || name.contains(char::is_control)
            || name.split('/').any(|part| matches!(part, ".git" | ".jj"))
            || !file.symlink_metadata().is_ok_and(|m| m.is_file() && m.nlink() == 1)
        { continue; }
        if !present.iter().any(|seen| seen == name) { present.push(name.into()); }
    }
    let mentions = |text: Vec<u8>| text.windows(GUIDE.len()).any(|part| part == GUIDE.as_bytes());
    let pointer = present.iter().find(|name| capture::read_file(&root.join(name)).is_ok_and(mentions)).cloned();
    let new_readme = present.is_empty() && root.join("README.md").symlink_metadata().is_err_and(|e| e.kind() == ErrorKind::NotFound);
    if pointer.is_none() {
        if present.len() > 1 { present.retain(|name| name != "README.md"); }
        let action = if !present.is_empty() {
            format!("Add a line like this to {}", present.join(" or "))
        } else if new_readme {
            "Add a line like this to a new README.md".into()
        } else {
            "First ask the user where to add a line like this".into()
        };
        steps.push(format!("Point others to the guide. {action}:\n     \
                            Use itl to record checks worth finding again. See {GUIDE}."));
    }

    // A checkout can be set up for both. Only Git keeps a branch checked out.
    let branch = git::branch(root)?;
    let jj = branch.is_none() && root.join(".jj").is_dir();
    let head = git::resolve(root, "HEAD").ok();
    let committed = |name: &str| head.as_ref().and_then(|head| git::file(root, &head.id, name, capture::LIMIT).ok());
    // The committed line can be in a file that the checkout no longer has.
    let untried = INSTRUCTIONS.into_iter().filter(|name| !present.iter().any(|seen| seen == name));
    let saved_pointer = if FILES.iter().all(|(name, _)| committed(name).is_some()) {
        present.iter().map(String::as_str).chain(untried).find(|name| committed(name).is_some_and(mentions))
    } else { None };
    let unsaved = saved_pointer.is_none();
    if unsaved {
        let line = pointer.as_ref().map_or("the line that points to the guide".into(), |name| format!("the line in {name}"));
        let tool = match branch {
            Some(branch) => format!("Git, on branch {branch}"),
            None if jj => "jj".into(),
            None => "Git, with no branch checked out".into(),
        };
        steps.push("Run the project's required checks before committing. Say what they cover, even if unrelated to setup.".into());
        steps.push(format!("Commit only {GUIDE}, {SETTINGS} and {line}. This checkout uses {tool}."));
    }

    let details = Details::display(store, out)?;
    let view = store.view();
    let passed = || view.invocations().rev().filter(|row| row.outcome == Some(Outcome::Exit(0)));
    let mut sessions = HashMap::<_, BTreeSet<_>>::new();
    for claim in view.claims().filter(|c| c.withdrawn_by.is_none()) {
        sessions.entry(claim.session).or_default().insert(&claim.commit);
    }
    let mut links = HashMap::<_, BTreeSet<_>>::new();
    for link in details.links.values().filter(|l| l.withdrawn_by.is_none()) {
        links.entry(link.invocation).or_default().insert(&link.commit);
    }
    let linked = passed().find(|row| links.contains_key(&row.id) || sessions.contains_key(&row.session));
    if linked.is_none() {
        // Many projects check first and then commit, so a check can start one commit earlier.
        // Older checks say nothing about HEAD, and link refuses one with missing details.
        let near = |base: &Oid| head.as_ref().is_some_and(|h| {
            let id = base.to_string();
            h.id == id || !unsaved && h.parents.contains(&id)
        });
        let check = passed().find(|row| details.complete_for(row.id) && row.base.as_ref().is_some_and(near));
        if let (Some(row), Some(head)) = (check, &head) {
            steps.push(format!("Inspect this candidate. HEAD is now {}. A pre-commit check can count.\n     {}\n     itl show {}",
                               &head.id[..12], run_description(row, &details), row.id));
        }
        let file = saved_pointer.or(pointer.as_deref()).or_else(|| present.first().map(String::as_str))
            .unwrap_or(if new_readme { "README.md" } else { "FILE" });
        let example = guide_check(file);
        steps.push(if check.is_some() { format!("If it didn't check this change, try this instead.\n     {example}") } else { example });
        let note = if jj { " Type HEAD as shown, it is jj's @-." } else { "" };
        steps.push(format!("Which changed files did this run exercise?\n     \
                            Link only a run that supported this commit. Use its invocation ID.{note}\n     \
                            itl link --invocation INVOCATION HEAD"));
    }

    if let (true, Some(row), Some(head)) = (steps.is_empty(), linked, &head) {
        writeln!(out, "Ready. Setup files and guide reference are committed at HEAD {}.", &head.id[..12])?;
        writeln!(out, "Run {}  ·  {}", row.id, run_description(row, &details))?;
        if let Some(commits) = links.get(&row.id) {
            writeln!(out, "This run links directly to {}.", targets(commits, &head.id))?;
        } else if details.complete_for(row.id) {
            writeln!(out, "No direct link for this run.")?;
        } else {
            writeln!(out, "Direct links for this run are unknown.")?;
        }
        if let Some(commits) = sessions.get(&row.session) {
            writeln!(out, "The whole session {} links to {}.", row.session, targets(commits, &head.id))?;
        }
    } else {
        writeln!(out, "\nLeft to do:")?;
        for (number, step) in steps.iter().enumerate() { writeln!(out, "  {}. {step}", number + 1)?; }
        writeln!(out, "Ask the user if you aren't sure they want a step. Run itl init again to see what is left.")?;
    }
    writeln!(out, "Report what the command checked. Its label, exit 0 and a link don't prove it tested the commit.")?;
    writeln!(out, "Even with the same HEAD, a run can include unfinished edits.")?;
    Ok(())
}
