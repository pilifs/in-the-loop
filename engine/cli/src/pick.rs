//! A decision is durable before a caller can use the selected handle.
//! The writer lock spans observation and commit, never a child process.
use crate::Result;
use itl_engine::selection::{Decision, Order};
use itl_local::{fresh, Store};
use itl_standard::{workflow::{Pick, Workflow}, Id};
use std::{env, io::Write};

pub fn order(arg: &str) -> Result<Order> {
    match arg {
        "earliest" => Ok(Order::Earliest),
        "listed" => Ok(Order::Listed),
        _ => Err("expected earliest or listed".into()),
    }
}

pub fn run(args: &[&str]) -> Result<i32> {
    let usage = "expected itl pick ID... [--order earliest|listed] [--id ID] [--json]";
    let (mut id, mut rule, mut json) = (None, None, false);
    let mut candidates = Vec::<Id>::new();
    let mut it = args.iter();
    while let Some(&word) = it.next() {
        match word {
            "--json" if !json => json = true,
            "--id" if id.is_none() => id = Some(it.next().ok_or(usage)?.parse()?),
            "--order" if rule.is_none() => rule = Some(order(it.next().ok_or(usage)?)?),
            _ if !word.starts_with('-') => candidates.push(word.parse()?),
            _ => return Err(usage.into()),
        }
    }
    if candidates.is_empty() || candidates.len() >= 4096 { return Err(usage.into()); }
    let id = id.map(Ok).unwrap_or_else(fresh)?;
    let rule = rule.unwrap_or(Order::Earliest);
    let cwd = env::current_dir()?;
    let (store, archive) = Store::writer_with_history(cwd.ancestors().find(|p| p.join(".git").exists()).ok_or("no Git worktree")?)?;
    let history = Workflow::read(&archive.ok_or("no recorded history")?)?;
    let pick = if store.view().record(id).is_some() {
        // A caller can reconcile an uncertain acknowledgement after more
        // results arrived. It must keep the original candidate list and rule.
        let prior = history.steps.iter().find(|s| s.invocation == id)
            .and_then(|s| s.pick.as_ref()).ok_or("ID already used by another observation")?;
        if prior.order != rule || !prior.candidates.iter().map(|c| c.invocation).eq(candidates) {
            return Err("a retry must keep the same candidate list and order rule".into());
        }
        drop(store);
        prior.clone()
    } else {
        let pick = history.pick(id, rule, &candidates)?;
        let ids = candidates.iter().map(|_| fresh()).collect::<Result<Vec<_>>>()?;
        store.append(pick.records(&ids)?)?;
        pick
    };
    // The pick is recorded by now, and its exit code says whether it selected, whoever still reads.
    crate::inference::to_reader(|out| report(out, id, &pick, json))?;
    Ok(i32::from(pick.winner().is_none()))
}

fn report(out: &mut dyn Write, id: Id, pick: &Pick, json: bool) -> Result<()> {
    if json {
        writeln!(out, "{}", serde_json::json!({"pick":pick, "winner":pick.winner()}))?;
    } else {
        eprintln!("itl: pick {id}  {:?}  before {}", pick.order, pick.before);
        if pick.candidates.iter().any(|c| c.gap) {
            eprintln!("itl: incomplete candidate evidence, review support with itl impact");
        }
        match pick.decision {
            Decision::Winner(i) => eprintln!("itl: selected {}", pick.candidates[i].invocation),
            Decision::Tie(_) => eprintln!("itl: multiple successes in the first committed group"),
            _ => eprintln!("itl: no selected completion"),
        }
        if pick.winner().is_some() { writeln!(out, "{id}")?; }
    }
    Ok(())
}
