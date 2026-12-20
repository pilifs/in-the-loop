//! Optional facts about explicitly declared dependencies. V1 readers keep
//! these commitments as opaque extensions. This projection additionally
//! requires the declaration and its observation in one committed group.
use crate::{Archive, Decision, Fact, Id, Index, Outcome, Record, Source};
use itl_engine::{journal::History, selection::Arrival, sha256, Owner};
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet, HashMap};

mod fresh;
pub use fresh::{FreshInputs, FreshStart};
mod pick;
pub use pick::{Pick, Visible};

const CONTEXT: u32 = 0x49544c01;
const BYTES: u32 = 0x49544c02;
const OUTPUT: u32 = 0x49544c03;
const CONTINUATION: u32 = 0x49544c07;
const REQUEST: u32 = 0x49544c08;

fn key(parent: Id, pin: Option<[u8; 32]>) -> [u8; 32] {
    // 16 bytes of domain, the 16 of the ID, and the 32 of a pin when there is one.
    let mut data = [0; 64];
    data[..16].copy_from_slice(b"itl-consumes/v1\0");
    data[16..32].copy_from_slice(&parent.0.to_be_bytes());
    match pin {
        Some(bytes) => { data[32..].copy_from_slice(&bytes); sha256(&data) }
        None => sha256(&data[..32]),
    }
}

/// The keys an edge names a completed step by, for every completion no edge has asked about yet.
/// They are two digests a step, so a journal whose steps declare no inputs computes none.
fn publish(prior: &mut HashMap<(u32, [u8; 32]), Id>, completed: &mut Vec<(Id, Option<[u8; 32]>)>) {
    for (id, output) in completed.drain(..) {
        prior.insert((CONTEXT, key(id, None)), id);
        if let Some(pin) = output {
            prior.insert((BYTES, key(id, Some(pin))), id);
        }
    }
}

fn extension(id: Id, topic: u32, cause: Id, sha256: [u8; 32]) -> Record {
    Record::new(id, Source::Extension, Fact::Extension { topic, cause, sha256 })
}

/// The producer's completion must already be committed. With a digest,
/// the observer declares that only the selected bytes cross this edge.
pub fn consumes(id: Id, invocation: Id, parent: Id, bytes: Option<[u8; 32]>) -> Record {
    extension(id, if bytes.is_some() { BYTES } else { CONTEXT }, invocation, key(parent, bytes))
}

/// Keep the ordinary dependency visible to older readers. The second
/// record marks one use as the replaceable conversation predecessor.
pub fn continuation(ids: [Id; 2], invocation: Id, previous: Id) -> [Record; 2] {
    [consumes(ids[0], invocation, previous, None),
     extension(ids[1], CONTINUATION, invocation, marker(ids[0], previous))]
}

fn marker(edge: Id, previous: Id) -> [u8; 32] {
    let mut data = b"itl-conversation/v1\0".to_vec();
    data.extend_from_slice(&edge.0.to_be_bytes());
    data.extend_from_slice(&previous.0.to_be_bytes());
    sha256(&data)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct Conversation {
    pub previous: Id,
    /// A second, independent dependency on the very same result.
    pub also_used: bool,
}

/// Bind the observed bytes in the same frame as a successful completion.
pub fn output(id: Id, invocation: Id, bytes: [u8; 32]) -> Record {
    extension(id, OUTPUT, invocation, bytes)
}

/// Bind a separately retained experiment request to this start. The
/// commitment alone neither authorizes execution nor attests to success.
pub fn request(id: Id, invocation: Id, digest: [u8; 32]) -> Record {
    extension(id, REQUEST, invocation, digest)
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Step {
    /// Handle of the start or pick. Only invocations have a session.
    pub invocation: Id,
    pub session: Option<Id>,
    /// Prelaunch observation. Keep instruction hashes out of workflow exports.
    #[serde(skip)]
    pub instructions: Option<[u8; 32]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub request: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pick: Option<Pick>,
    #[serde(skip)]
    finished: Option<u64>,
    /// For picks, every candidate in declared order, including pending starts.
    pub context: Vec<Id>,
    /// When present, previous is also included in context.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub conversation: Option<Conversation>,
    pub inputs: Vec<Id>,
    pub output: Option<[u8; 32]>,
    pub outcome: Option<Outcome>,
    pub gap: bool,
}

impl Step {
    pub fn can_continue(&self) -> bool {
        matches!(self.outcome, Some(Outcome::Exit(_) | Outcome::Signal(_)))
    }

    pub fn context_role(&self, parent: Id) -> &'static str {
        if self.pick.is_some() { return "candidate"; }
        match self.conversation.filter(|c| c.previous == parent) {
            Some(c) if c.also_used => "conversation+uses",
            Some(_) => "conversation",
            None => "context",
        }
    }
}

#[derive(Debug, Serialize)]
pub struct Workflow {
    pub revision: String,
    pub steps: Vec<Step>,
    pub opaque: usize,
    /// Completions seen after at least one pick had observed the start.
    /// The sealed pick retains its original eligibility and order.
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub arrivals: BTreeMap<Id, Arrival>,
}

impl Workflow {
    pub fn has_picks(&self) -> bool { self.steps.iter().any(|s| s.pick.is_some()) }

    pub fn read(history: &History<Archive>) -> Result<Self, &'static str> {
        Self::at(history, &history.head().sha256)
    }

    /// Reconstruct a committed prefix. A late completion must never be
    /// visible in a projection of the prefix that predates it.
    pub fn at(history: &History<Archive>, revision: &str) -> Result<Self, &'static str> {
        Ok(Self::at_with_view(history, revision)?.0)
    }

    /// The same prefix with the standard view of it, which the projection replays to tell a first
    /// delivery from a repeated one. A caller that needs both reads the history once.
    pub fn at_with_view(history: &History<Archive>, revision: &str) -> Result<(Self, Owner<Index>), &'static str> {
        let count = boundary(history, revision)?;
        Self::through(history, count, revision)
    }

    fn through(history: &History<Archive>, count: usize, revision: &str)
        -> Result<(Self, Owner<Index>), &'static str>
    {
        Ok(Replay::default().advance(history, count)?.finish(revision))
    }
}

/// A projection between two committed groups: what one group hands to the next. A reader of two
/// prefixes of one history copies the earlier workflow on the way to the later, and replays once.
struct Replay<'a> {
    index: Owner<Index>,
    steps: Vec<Step>,
    // Looked up for every declared input and never listed, so neither needs an order.
    ids: HashMap<Id, usize>,
    prior: HashMap<(u32, [u8; 32]), Id>,
    // Completions in the order they were committed, with the output each had then.
    completed: Vec<(Id, Option<[u8; 32]>)>,
    opaque: usize,
    before: &'a str,
    groups: usize,
}

impl Default for Replay<'_> {
    fn default() -> Self {
        Self { index: Owner::new(Index, 1), steps: Vec::new(), ids: HashMap::new(), prior: HashMap::new(),
               completed: Vec::new(), opaque: 0, before: "", groups: 0 }
    }
}

impl<'a> Replay<'a> {
    fn arrivals(&self) -> BTreeMap<Id, Arrival> {
        let mut arrivals = BTreeMap::new();
        for pick in self.steps.iter().filter_map(|s| s.pick.as_ref()) {
            for c in pick.candidates.iter().filter(|c| c.outcome.is_none()) {
                let s = &self.steps[self.ids[&c.invocation]];
                if let Some(at) = s.finished {
                    arrivals.insert(c.invocation, Arrival { at, eligible: s.outcome == Some(Outcome::Exit(0)) });
                }
            }
        }
        arrivals
    }

    /// The workflow of the groups replayed so far, for a reader that goes on to a later prefix.
    fn snapshot(&self, revision: &str) -> Workflow {
        Workflow { revision: revision.to_owned(), steps: self.steps.clone(), opaque: self.opaque,
                   arrivals: self.arrivals() }
    }

    fn finish(self, revision: &str) -> (Workflow, Owner<Index>) {
        let arrivals = self.arrivals();
        (Workflow { revision: revision.to_owned(), steps: self.steps, opaque: self.opaque, arrivals }, self.index)
    }

    /// Replay the committed groups from where this stands to the first `count` of the history.
    fn advance(self, history: &'a History<Archive>, count: usize) -> Result<Self, &'static str> {
        let Self { mut index, mut steps, mut ids, mut prior, mut completed, mut opaque, mut before, groups } = self;
        let mut finished = Vec::new();
        let mut decisions = Vec::new();
        for (group, (events, commit)) in history.groups().enumerate().take(count).skip(groups) {
            let parent = before;
            before = &commit.head().sha256;
            decisions.clear();
            index.replay(index.next_offset(), events, |_, decision, _| decisions.push(decision))
                .map_err(|_| "invalid observation stream")?;
            if events.iter().any(|e| matches!(e.input.fact,
                Fact::Extension { topic: pick::ENTRY | pick::FIRST | pick::LISTED, .. }))
            {
                if decisions.iter().all(|d| *d == Decision::Duplicate) { continue; }
                if !decisions.iter().all(|d| *d == Decision::Opaque) {
                    return Err("expected one complete pick per group");
                }
                let rows = events.iter().map(|e| &e.input).collect::<Vec<_>>();
                let step = pick::replay(&rows, parent, &steps, &ids)?;
                let id = step.invocation;
                completed.push((id, step.output));
                ids.insert(id, steps.len());
                steps.push(step);
                continue;
            }
            // This group's starts are the steps from here on, and its completions carry its number.
            let first = steps.len();
            let group = group as u64;
            let started = |ids: &HashMap<Id, usize>, id| ids.get(&id).copied().filter(|&at| at >= first);
            finished.clear();
            let mut context_edge = None;
            for (event, &decision) in events.iter().zip(&decisions) {
                let preceding = context_edge.take();
                let row = &event.input;
                match decision {
                    Decision::Duplicate => continue,
                    Decision::Applied | Decision::Opaque => {}
                    _ => return Err("conflicting or unsupported observation"),
                }
                match row.fact {
                    Fact::Started { session, instructions, .. } => {
                        ids.insert(row.id, steps.len());
                        steps.push(Step { invocation: row.id, session: Some(session), instructions, request: None,
                                          pick: None, finished: None,
                                          context: vec![], conversation: None, inputs: vec![],
                                          output: None, outcome: None, gap: false });
                    }
                    Fact::Finished { invocation, outcome } => {
                        let at = ids[&invocation];
                        let step = &mut steps[at];
                        if step.finished != Some(group) { finished.push(at); }
                        step.outcome = Some(outcome);
                        step.finished = Some(group);
                    }
                    Fact::Gap { invocation } => steps[ids[&invocation]].gap = true,
                    Fact::Extension { topic: REQUEST, cause, sha256 } => {
                        let at = started(&ids, cause).ok_or("experiment request must accompany a start")?;
                        let step = &mut steps[at];
                        if step.request.is_some() { return Err("expected one request per start"); }
                        step.request = Some(sha256.iter().map(|b| format!("{b:02x}")).collect());
                    }
                    Fact::Extension { topic: OUTPUT, cause, sha256 } => {
                        let step = ids.get(&cause).map(|&at| &mut steps[at]).filter(|s| s.finished == Some(group))
                            .ok_or("output must accompany a completion")?;
                        if step.outcome != Some(Outcome::Exit(0)) || step.output.replace(sha256).is_some() {
                            return Err("expected one output from a successful invocation");
                        }
                    }
                    Fact::Extension { topic: topic @ (CONTEXT | BYTES), cause, sha256 } => {
                        let at = started(&ids, cause).ok_or("inputs must accompany a start")?;
                        let step = &mut steps[at];
                        publish(&mut prior, &mut completed);
                        match prior.get(&(topic, sha256)) {
                            Some(&parent) if topic == BYTES => step.inputs.push(parent),
                            Some(&parent) => {
                                step.context.push(parent);
                                context_edge = Some((row.id, cause, parent));
                            }
                            None => step.gap = true,
                        }
                    }
                    Fact::Extension { topic: CONTINUATION, cause, sha256 } => {
                        let at = started(&ids, cause).ok_or("a conversation must accompany a start")?;
                        let (_, _, previous) = preceding.filter(|&(edge, start, id)|
                            start == cause && marker(edge, id) == sha256 && steps[ids[&id]].can_continue())
                            .ok_or("expected a matching edge to a completed earlier turn")?;
                        let step = &mut steps[at];
                        if step.conversation.is_some() {
                            return Err("expected one conversation marker after its context dependency");
                        }
                        step.conversation = Some(Conversation { previous, also_used: false });
                    }
                    Fact::Extension { .. } => opaque += 1,
                    _ => {}
                }
            }
            for step in &mut steps[first..] {
                if let Some(c) = &mut step.conversation {
                    // Preserve one graph edge with both roles, irrespective
                    // of the order of independent declarations.
                    let mut found = false;
                    step.context.retain(|&k| {
                        if k != c.previous { return true; }
                        if found { c.also_used = true; return false; }
                        found = true;
                        true
                    });
                }
            }
            completed.extend(finished.iter().map(|&at| (steps[at].invocation, steps[at].output)));
        }
        Ok(Self { index, steps, ids, prior, completed, opaque, before, groups: groups.max(count) })
    }
}

fn boundary(history: &History<Archive>, revision: &str) -> Result<usize, &'static str> {
    if revision == history.head().sha256 {
        return Ok(history.groups().len());
    }
    history.groups().position(|(_, group)| group.head().sha256 == revision)
        .map(|index| index + 1).ok_or("revision is not a committed head of this journal")
}

/// One later observation and its new prerequisites. Earlier invocations
/// keep exactly the outcomes and gaps visible at the parent boundary.
#[derive(Debug, Serialize)]
pub struct Trial {
    pub parent: Workflow,
    pub revision: String,
    pub alternative: Id,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub additional: Vec<Id>,
    pub evidence: Vec<Step>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub arrivals: BTreeMap<Id, Arrival>,
    pub excluded_starts: usize,
    pub updated: Vec<Id>,
    pub extra_opaque: usize,
}

impl Trial {
    pub fn read(
        history: &History<Archive>, parent: &str, revision: &str, alternative: Id,
    ) -> Result<Self, &'static str> {
        Self::read_many(history, parent, revision, &[alternative])
    }

    /// Keep the union of prerequisite closures in original start order,
    /// counting a shared observation only once. Every root must be new.
    pub fn read_many(
        history: &History<Archive>, parent: &str, revision: &str, alternatives: &[Id],
    ) -> Result<Self, &'static str> {
        TrialWindow::read(history, parent, revision)?.select(alternatives)
    }
}

/// A checked pair of prefixes. Inspect available attempts before selecting
/// their evidence, without projecting either prefix a second time.
pub struct TrialWindow {
    parent: Workflow,
    later: Workflow,
}

impl TrialWindow {
    pub fn read(history: &History<Archive>, parent: &str, revision: &str) -> Result<Self, &'static str> {
        let start = boundary(history, parent)?;
        let end = boundary(history, revision)?;
        if start > end { return Err("status head precedes the parent"); }
        let replay = Replay::default().advance(history, start)?;
        let earlier = replay.snapshot(parent);
        Ok(Self { parent: earlier, later: replay.advance(history, end)?.finish(revision).0 })
    }

    pub fn parent(&self) -> &Workflow { &self.parent }
    pub fn later(&self) -> &Workflow { &self.later }
    pub fn into_parent(self) -> Workflow { self.parent }

    pub fn select(self, alternatives: &[Id]) -> Result<Trial, &'static str> {
        let Self { parent, later } = self;
        if parent.revision == later.revision { return Err("expected an earlier parent head"); }
        let (&alternative, additional) = alternatives.split_first().ok_or("select at least one alternative")?;
        let mut wanted: BTreeSet<_> = alternatives.iter().copied().collect();
        if wanted.len() != alternatives.len() { return Err("repeated alternative"); }
        // Invocation order is start order. Completions and gaps may have
        // changed old rows. Never graft one of those changes onto the parent.
        let n = parent.steps.len();
        let mut updated = Vec::new();
        for (a, b) in parent.steps.iter().zip(&later.steps) {
            if a != b {
                if a.outcome.is_some() {
                    return Err("later gap in a previously completed invocation, review the new history");
                }
                updated.push(a.invocation);
            }
        }
        let mut evidence = Vec::new();
        let earlier: BTreeMap<_, _> = parent.steps.iter().map(|s| (s.invocation, s)).collect();
        let starts = later.steps[n..].iter().filter(|s| s.pick.is_none()).count();
        // A prerequisite was recorded before its consumer started. A single
        // backward pass visits the whole selected suffix, in dependency order.
        for step in later.steps.into_iter().skip(n).rev() {
            if wanted.remove(&step.invocation) {
                if let Some(pick) = &step.pick {
                    // A still-pending parent candidate contributes only
                    // its start. Do not require (or import) a later finish.
                    // Another dependency can still require that receipt.
                    for c in &pick.candidates {
                        if c.outcome.is_none() && earlier.get(&c.invocation)
                            .is_some_and(|s| s.outcome.is_none() && s.gap == c.gap) { continue; }
                        wanted.insert(c.invocation);
                    }
                } else {
                    wanted.extend(step.context.iter().chain(&step.inputs).copied());
                }
                evidence.push(step);
            }
        }
        if alternatives.iter().any(|k| wanted.contains(k)) {
            return Err("alternative must start after the parent head");
        }
        if updated.iter().any(|id| wanted.contains(id)) {
            return Err("alternative relies on a later update to an earlier invocation");
        }
        evidence.reverse();
        let arrivals = evidence.iter().filter_map(|s| s.pick.as_ref())
            .flat_map(|p| p.candidates.iter()).filter(|c| c.outcome.is_none() && !earlier.contains_key(&c.invocation))
            .filter_map(|c| later.arrivals.get(&c.invocation).map(|&a| (c.invocation, a))).collect();
        Ok(Trial {
            excluded_starts: starts - evidence.iter().filter(|s| s.pick.is_none()).count(), extra_opaque: later.opaque - parent.opaque,
            parent, revision: later.revision, alternative, additional: additional.to_vec(), evidence, arrivals, updated,
        })
    }
}
