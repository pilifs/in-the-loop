//! The host sees the verified command identities. The offline declaration
//! deliberately drops them. Commit to the exact one-turn export here, then
//! compare its actual journal events on every explanation.
use super::{active, command, digest, fact, identity, opening, started, wrapper, Event, Id, Lookup, Result, APP_SCOPE, INVALID, PROOF};
use crate::events::{stage, stream, Events};
use itl_engine::journal::{sha256_hex, Head};
use itl_local::Known;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{collections::{BTreeMap, BTreeSet}, io::{self, Read}};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Notice {
    client: String,
    attempt: Id,
    checkpoint: String,
    stream: String,
    tools: Vec<Tool>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Tool { call: String, running: String, start: Id, finish: Id }

#[derive(Deserialize, Serialize)]
struct Pair {
    host: Tool,
    call: Id,
    finish: Id,
    expected: String,
}

#[derive(Deserialize, Serialize)]
struct Proof {
    client: String,
    attempt: Id,
    checkpoint: String,
    sha256: String,
    worker_turn: Id,
    pairs: Vec<Pair>,
}

fn fingerprint(root: &Event, open: &Event, end: &Event, turn: &Event) -> Result<String> {
    Ok(sha256_hex(&serde_json::to_vec(&[root, open, end, turn])?))
}

fn matching_end(store: &Lookup, tool: &Tool, start: &super::Start, result: &Event) -> Result<u64> {
    let (offset, host) = fact(store, tool.finish, APP_SCOPE, "ToolFinished")?;
    let source = format!("agent-client/{}", start.client);
    if tool.call != start.call || offset <= start.offset || host.inputs != [start.binding, tool.start]
        || !command(&host, start.attempt, &source) || host.data.get("status") != result.data.get("status")
        || host.data.get("exit") != result.data.get("exit") { return Err(INVALID.into()); }
    Ok(offset)
}

impl Notice {
    fn verify(self, store: &Lookup, launch: Id, parsed: &[Event]) -> Result<Event> {
        let [root, calls @ .., turn] = parsed else { return Err(INVALID.into()); };
        if self.tools.is_empty() || self.tools.len() > 256 || calls.len() != self.tools.len() * 2
            || root.data.get("operation").and_then(Value::as_str) != Some("prompt")
            || root.data.get("outcome").and_then(Value::as_str) == Some("unknown")
            || turn.kind != "WorkerTurnRecorded" || turn.inputs != [root.id()?] {
            return Err(INVALID.into());
        }
        let mut endings = BTreeMap::new();
        for row in calls.iter().filter(|e| e.kind == "ToolFinished") {
            let [_, start] = row.inputs[..] else { return Err(INVALID.into()); };
            if endings.insert(start, row).is_some() { return Err(INVALID.into()); }
        }
        let mut inputs = vec![launch];
        let mut seen = BTreeSet::from([self.checkpoint.clone()]);
        let mut pairs = vec![];
        let mut last = 0;
        for (host, open) in self.tools.into_iter().zip(calls.iter().filter(|e| e.kind == "ToolStarted")) {
            let call = open.id()?;
            let result = endings.remove(&call).ok_or(INVALID)?;
            let start = started(store, launch, host.start)?;
            if start.attempt != self.attempt || start.client != self.client || start.turn != turn.key
                || start.offset <= last || !digest(&host.running) || !seen.insert(host.running.clone())
                || !seen.insert(host.call.clone()) { return Err(INVALID.into()); }
            last = start.offset;
            matching_end(store, &host, &start, result)?;
            inputs.extend([host.start, host.finish]);
            pairs.push(Pair { host, call, finish: result.id()?, expected: fingerprint(root, open, result, turn)? });
        }
        if !endings.is_empty() || pairs.len() * 2 != calls.len() { return Err(INVALID.into()); }
        let proof = Proof { client: self.client, attempt:self.attempt, checkpoint:self.checkpoint,
            sha256:sha256_hex(self.stream.as_bytes()), worker_turn:turn.id()?, pairs };
        let Value::Object(data) = serde_json::to_value(proof)? else { unreachable!() };
        Ok(Event { source:PROOF.into(), key:launch.to_string(), kind:"WorkerCheckpointObserved".into(),
                   version:1, occurred:None, inputs, data })
    }
}

pub(in crate::events) fn checkpoint() -> Result<()> {
    let (root, launch, session, head) = wrapper()?;
    let mut input = vec![];
    io::stdin().take(stream::MAX_BYTES as u64 + 1).read_to_end(&mut input)?;
    if input.len() > stream::MAX_BYTES { return Err(INVALID.into()); }
    let notice: Notice = serde_json::from_slice(&input).map_err(|_| INVALID)?;
    let header: Value = serde_json::from_str(notice.stream.lines().next().ok_or(INVALID)?).map_err(|_| INVALID)?;
    if header["checkpoint"] != notice.checkpoint || header["turns"] != 1 { return Err(INVALID.into()); }
    let parsed = stream::worker_events(&notice.client, launch, notice.stream.as_bytes())?;
    let store = Lookup::writer(&root)?;
    active(&store, launch, session, &head)?;
    let receipt = notice.verify(&store, launch, &parsed)?;
    let mut rows = Vec::new();
    // Invocation cause distinguishes the host acknowledgement from events append.
    stage(&store, launch, None, &Events::of(vec![receipt])?, &mut rows)?;
    store.append_with_head(rows)?;
    Ok(())
}

/// Recheck both pairs and their exact positions under the selected pin.
/// The import may be much later than the original command.
pub(crate) fn resolve(store: &Lookup, journal: &str, tip: &Head, launch: Id, start_id: Id, action: u64) -> Result<Value> {
    let step = store.invocation(launch)?.ok_or(INVALID)?;
    let proof_id = identity(PROOF, &launch.to_string());
    let (sealed, event) = fact(store, proof_id, launch, "WorkerCheckpointObserved")?;
    let proof: Proof = serde_json::from_value(Value::Object(event.data))?;
    let start = opening(store, launch, start_id)?;
    let pair = proof.pairs.iter().find(|p| p.host.start == start_id).ok_or(INVALID)?;
    let root_id = identity(&format!("{}-stream", start.client), &launch.to_string());
    let (declared, root) = fact(store, root_id, APP_SCOPE, "TurnImported")?;
    let (offset, open) = fact(store, pair.call, APP_SCOPE, "ToolStarted")?;
    let (end, result) = fact(store, pair.finish, APP_SCOPE, "ToolFinished")?;
    let (recorded, turn) = fact(store, proof.worker_turn, APP_SCOPE, "WorkerTurnRecorded")?;
    let finished = matching_end(store, &pair.host, &start, &result)?;
    let (_, head) = store.position(proof.worker_turn)?.ok_or(INVALID)?;
    if step.gap || step.outcome == Some(itl_standard::Outcome::LaunchFailed) || proof.client != start.client || proof.attempt != start.attempt
        || start.offset >= action || action > finished || finished >= sealed || sealed >= tip.next
        || declared >= offset || offset >= end || end >= recorded || head.next > tip.next
        || store.position(root_id)?.ok_or(INVALID)?.1 != head
        || root.inputs != [launch] || open.inputs != [root_id] || result.inputs != [root_id, pair.call]
        || turn.inputs != [root_id] || turn.key != start.turn || root.data.get("sha256") != Some(&json!(proof.sha256))
        || pair.expected != fingerprint(&root, &open, &result, &turn)? { return Err(INVALID.into()); }
    Ok(json!({"version":1,"basis":"worker-checkpoint","client":start.client,"journal":journal,
        "session":step.session,"launch":launch,"attempt":start.attempt,"head":head.sha256,"offset":offset,
        "turn":root_id,"call":pair.call,"finish":pair.finish,"finish_offset":end,"status":result.data.get("status"),
        "exit":result.data.get("exit"),"checkpoint":proof.checkpoint,"running":pair.host.running,
        "worker_turn":proof.worker_turn,"host_start":start_id,"host_finish":pair.host.finish,"receipt":proof_id}))
}
