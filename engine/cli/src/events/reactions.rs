//! Discover application reactions without knowing the installed handlers.
//! This is the same v1 request/outcome contract as Events.reaction in Python.
use super::{identity, visit, Event, Export};
use crate::Result;
use itl_local::{Store, APPLICATION};
use itl_standard::Id;
use serde::Serialize;
use std::{collections::HashMap, io::{self, Write}};

#[derive(Serialize)]
enum Status { Completed, Failed, Unknown, Invalid }

#[derive(Serialize)]
struct Reaction {
    trigger: Id,
    kind: String,
    handler: String,
    request: Id,
    status: Status,
    outcome: Option<Id>,
}

impl Reaction {
    fn render(&self, out: &mut impl Write, indent: &str, suffix: &str) -> io::Result<()> {
        let state = match self.status {
            Status::Completed => "completed",
            Status::Failed => "failed",
            Status::Unknown => "outcome unknown",
            Status::Invalid => "invalid outcome record",
        };
        let detail = self.outcome.unwrap_or(self.request);
        writeln!(out, "{indent}reaction {:?} on {:?}  {state}  → itl events inspect {detail}{suffix}",
                 self.handler, self.kind)
    }
}

#[derive(Default)]
pub struct Reactions {
    triggers: HashMap<Id, String>,
    expected: HashMap<Id, usize>,
    items: Vec<Reaction>,
}

impl Reactions {
    // Each input must already exist. Keep only reachable IDs and kinds,
    // irrespective of how many paths connect a session to a shared result.
    pub(super) fn observe(&mut self, store: &Store, row: Export, direct: bool) {
        let e = row.event;
        if !direct && !e.inputs.iter().any(|i| self.triggers.contains_key(i)) { return; }
        if let Some(index) = self.expected.remove(&row.id) {
            let item = &mut self.items[index];
            if e.version == 1 && e.inputs == [item.request] && e.key == item.request.to_string()
                && e.source.strip_prefix("reaction/") == Some(item.handler.as_str()) {
                match e.kind.as_str() {
                    "Completed" => { item.status = Status::Completed; item.outcome = Some(row.id); }
                    "Failed" => { item.status = Status::Failed; item.outcome = Some(row.id); }
                    _ => {}
                }
            }
        }
        if e.version == 1 && e.kind == "Requested" {
            self.request(store, row.id, &e);
        }
        self.triggers.insert(row.id, e.kind);
    }

    fn request(&mut self, store: &Store, id: Id, e: &Event) {
        let [trigger] = e.inputs.as_slice() else { return };
        let Some(kind) = self.triggers.get(trigger) else { return };
        let Some(name) = e.source.strip_prefix("reaction/") else { return };
        if name.trim().is_empty() || e.key != trigger.to_string()
            || e.data.get("handler").and_then(|v| v.as_str()) != Some(name) { return; }
        // An occupied slot is invalid until its contents, including the
        // exact input, have been checked. A malformed result might even
        // precede the request or be outside the reachable set.
        let result = identity(&e.source, &id.to_string());
        let status = if store.view().record(result).is_some() {
            self.expected.insert(result, self.items.len());
            Status::Invalid
        } else {
            Status::Unknown
        };
        self.items.push(Reaction {
            trigger: *trigger, kind: kind.clone(), handler: name.to_owned(),
            request: id, status, outcome: None,
        });
    }

    pub fn preview(&self, out: &mut impl Write, invocation: Option<Id>, suffix: &str) -> io::Result<()> {
        if self.items.is_empty() { return Ok(()); }
        let scope = if invocation.is_some() { "invocation" } else { "session" };
        writeln!(out, "  Reactions downstream of this {scope}  ·  {}", self.items.len())?;
        for item in self.items.iter().take(3) {
            item.render(out, "    ", suffix)?;
        }
        if self.items.len() > 3 {
            if let Some(id) = invocation {
                writeln!(out, "    See all reactions  → itl events reactions --from {id}{suffix}")?;
            } else {
                writeln!(out, "    All worktree reactions  → itl events reactions{suffix}")?;
            }
        }
        Ok(())
    }
}

pub(super) fn read(store: &Store, focus: Option<Id>, json: bool, suffix: &str, out: &mut Vec<u8>) -> Result<()> {
    if focus.is_some_and(|id| store.view().record(id).is_none()) {
        return Err("unknown event or observation".into());
    }
    let mut reactions = Reactions::default();
    visit(store, store.attachments(APPLICATION), |row| {
        let direct = focus.is_none_or(|id| row.id == id || row.event.inputs.contains(&id));
        reactions.observe(store, row, direct);
        Ok(())
    })?;
    if json {
        serde_json::to_writer(&mut *out, &reactions.items)?;
        writeln!(out)?;
    } else if reactions.items.is_empty() {
        writeln!(out, "No recorded reaction requests in this selection")?;
    } else {
        for item in reactions.items {
            item.render(out, "", suffix)?;
            writeln!(out, "  trigger  → itl events inspect {}{suffix}", item.trigger)?;
            if item.outcome.is_some() {
                writeln!(out, "  request  → itl events inspect {}{suffix}", item.request)?;
            }
        }
    }
    Ok(())
}
