//! A saved answer is a private snapshot. Its local receipt authenticates
//! the complete renderer input, including pending or unavailable sources.
//! Recheck the boundaries and current withdrawals without a live fallback.
use super::{cache, git, links, live, sha256_hex, Assertion, Lookup, Oid, Path, Pins, Result, Value, RULES, SCHEMA};
use crate::provenance::collaboration::display;
use itl_local::work::Shared;
use std::io::Write;

const MAX: u64 = 16 << 20;

fn check(root: &Path, report: &Value, pins: Pins, commit: Option<&Oid>) -> Result<()> {
    if let Some(object) = report["git"].as_object() {
        let id = commit.ok_or("unexpected Git object")?.to_string();
        let got = git::resolve(root, &id)?;
        if got.id != id || object["tree"] != git::tree(root, &id)? || object["parents"] != serde_json::json!(got.parents) {
            return Err("commit facts changed".into());
        }
    }
    for (name, tip) in [("writer", pins.record), ("descriptor", pins.descriptor), ("control", pins.control)] {
        if let Some(id) = tip {
            if !git::resolve(root, &id).is_ok_and(|got| got.id == id) {
                return Err(format!("{name} object unavailable").into());
            }
        }
    }
    if let Some(pin) = pins.shared {
        let shared = Shared::find(root)?;
        if shared.id() != pin.id || !shared.read(|_, view| Ok(view.contains(&pin.head, pin.end)?))
            .is_ok_and(|(present, _)| present) {
            return Err("shared boundary unavailable".into());
        }
    }
    let assertions: Vec<Assertion> = serde_json::from_value(report["assertions"].clone())?;
    for (stream, head) in pins.sources {
        let Some(head) = head else { continue };
        let mut active = assertions.iter().filter(|row| row.journal == stream && row.withdrawn_by.is_none()).peekable();
        if active.peek().is_none() && Lookup::unchanged(root, &stream, &head)? { continue; }
        let store = Lookup::registered(root, &stream)?.ok_or("private journal unavailable")?;
        if store.revision(&head.sha256)?.as_ref() != Some(&head) { return Err("journal boundary unavailable".into()); }
        if active.peek().is_some() {
            let current = links::current(&cache::directory(root, false)?, &store, &stream, commit.ok_or("unexpected commit assertion")?)?;
            if active.any(|old| !current.iter().any(|now| now.id == old.id && now.withdrawn_by.is_none())) {
                return Err("assertions withheld after withdrawal".into());
            }
        }
    }
    Ok(())
}

// Both --as-of and --review-since check the same bounded bytes, receipt,
// journal boundaries and withdrawals. Only the latter takes its old ID
// from the report itself, independently of the new command-line target.
fn verified(root: &Path, revision: Option<&str>, path: &str, tools: bool, text: bool,
            job: bool, expected: Option<&str>) -> Result<Option<Value>> {
    let bytes = crate::capture::read_bounded(Path::new(path), MAX)?;
    let mut report: Value = serde_json::from_slice(&bytes)?;
    let subject = if job { "job" } else { "commit" };
    if report["schema"] != SCHEMA || revision.is_some_and(|id| report[subject] != id) || tools && report["tools"] != true {
        return Err("expected a matching itl-provenance/v2 snapshot for this subject".into());
    }
    let commit = if job { None } else {
        Some(Oid::try_from(report["commit"].as_str().ok_or("expected a commit report")?.to_owned())?)
    };
    let seal = report.as_object_mut().and_then(|row| row.remove("digest")).ok_or("missing report digest")?;
    let canonical = serde_json::to_vec(&report)?;
    if seal != sha256_hex(&canonical) { return Err("saved report differs from its digest".into()); }
    if expected.is_some_and(|digest| seal != digest) { return Err("saved report pin mismatch".into()); }
    let pins: Pins = serde_json::from_value(report["snapshot"].clone())?;
    if !((2..=RULES).contains(&pins.rules) || pins.rules == 1 && !text) || pins.repository != cache::repository(root)? { return Err("different repository or rules".into()); }
    // Resolve no source from an unattested snapshot. In particular, only
    // registered stream IDs can select paths under this repository.
    if !cache::attest(root, &canonical, false)? {
        eprintln!("itl: private snapshot receipt unavailable");
        return Ok(None);
    }
    if let Err(why) = check(root, &report, pins, commit.as_ref()) {
        eprintln!("itl: cannot reproduce saved boundary ({why})");
        return Ok(None);
    }
    report["digest"] = seal;
    Ok(Some(report))
}

pub(crate) fn run(args: &[&str]) -> Result<i32> {
    let (mut rev, mut tools, mut json, mut saved) = (None, false, false, None);
    let mut text = false;
    let mut job = None;
    let (mut since, mut pin, mut structured) = (None, None, false);
    let mut args = args.iter().copied();
    while let Some(arg) = args.next() {
        match arg {
            "--job" if job.is_none() => job = Some(args.next().ok_or("missing job ID")?),
            "--json=v2" if !json => json = true,
            "--collaboration" if !text => text = true,
            "--tools" if !tools => tools = true,
            "--as-of" if saved.is_none() => saved = Some(args.next().ok_or("missing saved report")?),
            "--review-since" if since.is_none() => since = Some(args.next().ok_or("missing saved review report")?),
            "--pin" if pin.is_none() => pin = Some(args.next().ok_or("missing report digest")?),
            "--json" if !structured => structured = true,
            word if !word.starts_with('-') && rev.is_none() => rev = Some(word),
            _ => return Err("expected why [REV] --json=v2 [--tools] or why FULL_OID --as-of REPORT".into()),
        }
    }
    if let Some(path) = since {
        if rev.is_none() || job.is_some() || saved.is_some() || tools || text || json {
            return Err("expected why REV --review-since REPORT [--pin DIGEST] [--json]".into());
        }
        let at = super::locate(rev)?;
        let Some(old) = verified(&at.root, None, path, false, true, false, pin)? else { return Ok(3); };
        let current = live(&at, false).map_err(|_| "current target unavailable, reopen its full scope")?;
        let delta = super::collaboration::since::compare(&at.root, &old, &current)?;
        let mut out = crate::inference::stdout();
        if structured { writeln!(out, "{delta}")?; }
        else { display::since(&delta, &mut out)?; }
        return Ok(0);
    }
    if pin.is_some() || structured { return Err("use --pin and --json with --review-since REPORT".into()); }
    if let Some(name) = job {
        if rev.is_some() || tools || name.len() > 255 || !name.as_bytes().first().is_some_and(u8::is_ascii_alphanumeric)
            || !name.bytes().all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b)) {
            return Err("expected why --job ID [--json=v2] [--as-of REPORT]".into());
        }
        if !json && saved.is_none() { text = true; }
    }
    if text && (tools || json) { return Err("choose --collaboration or --json=v2 [--tools]".into()); }
    let at = super::locate(job.is_none().then_some(rev.unwrap_or("HEAD")))?;
    let root = &at.root;
    if let Some(path) = saved {
        let id = job.or(rev).ok_or("replay requires a full commit ID")?;
        let Some(report) = verified(root, Some(id), path, tools, text, job.is_some(), None)? else { return Ok(3); };
        if text { display::print(&report, &mut crate::inference::stdout())?; }
        else { writeln!(crate::inference::stdout(), "{report}")?; }
        return Ok(0);
    }
    let mut report = match job { Some(name) => super::workers::job(&at, name)?, None => live(&at, tools)? };
    if text { display::print(&report, &mut crate::inference::stdout())?; return Ok(0); }
    let canonical = serde_json::to_vec(&report)?;
    report["digest"] = sha256_hex(&canonical).into();
    let text = serde_json::to_vec(&report)?;
    if text.len() as u64 >= MAX { return Err("provenance report exceeds 16 MiB".into()); }
    cache::attest(root, &canonical, true)?;
    let mut out = crate::inference::stdout();
    out.write_all(&text)?;
    writeln!(out)?;
    Ok(0)
}
