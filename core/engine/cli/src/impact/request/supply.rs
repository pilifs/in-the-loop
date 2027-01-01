//! The caller checks a whole allocation (including its branch and goals).
//! This journal checks only the concrete launches selected by that caller.
//! No labels, paths, command lines or executable instructions are accepted.
use super::{analyze, guard::Reservations, local_graph, Archive, BTreeSet, Deserialize, Edit, History, Id,
            LocalGraph, Outcome, Result, Serialize, TrialWindow, Workflow};

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Request {
    allocation: String,
    attempts: Vec<Launch>,
    pub(super) parent: String,
    schema: String,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Launch {
    pub attempt: Id,
    pub inputs: Vec<Id>,
    #[serde(skip_serializing_if = "Option::is_none")]
    instructions: Option<String>,
    output: Id,
    pub uses: Vec<Id>,
}

fn digest(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
}

impl Launch {
    pub fn instructions_match(&self, observed: Option<[u8; 32]>) -> bool {
        self.instructions == observed.map(|pin| pin.iter().map(|b| format!("{b:02x}")).collect())
    }
}

#[derive(Serialize)]
pub(super) struct Progress<'a> {
    // The instruction digest stays in the private request.
    #[serde(skip)]
    pub launch: &'a Launch,
    attempt: Id,
    output: Id,
    inputs: &'a [Id],
    uses: &'a [Id],
    instructions: bool,
    pub state: &'static str,
    outcome: Option<Outcome>,
    gap: bool,
    observed: bool,
}

impl Request {
    pub(super) fn valid(&self) -> bool {
        let mut ids = BTreeSet::new();
        self.schema == "itl-supply-request/v1" && digest(&self.allocation) && digest(&self.parent)
            && !self.attempts.is_empty() && self.attempts.iter().all(|l|
                ids.insert(l.attempt) && l.instructions.as_deref().is_none_or(digest)
                && l.inputs.len() + l.uses.len() + 4 <= itl_local::MAX_RECORDS
                && [&l.inputs, &l.uses].iter().all(|ids| ids.windows(2).all(|p| p[0] < p[1])))
    }

    pub(super) fn progress(
        &self, history: &History<Archive>, parent: &Workflow, current: &Workflow, pin: &str,
    ) -> Result<Vec<Progress<'_>>> {
        let ids = self.attempts.iter().map(|l| l.attempt).collect();
        let booked = Reservations::read(history, parent, current, &ids)?;
        let LocalGraph { graph, receipts, files, .. } = local_graph(parent)?;
        let (_, mut index) = graph.compile()?;
        let baseline = analyze(&mut index, &Edit::default())?;
        let mut starts = Vec::with_capacity(self.attempts.len());
        for l in &self.attempts {
            // Only complete parent observations are eligible. A completion
            // beyond that boundary cannot silently enable an earlier plan.
            let required = l.inputs.iter().chain([&l.output]).map(|k| (k, &files))
                .chain(l.uses.iter().map(|k| (k, &receipts)));
            for (id, nodes) in required {
                if nodes.get(id).is_none_or(|n| baseline.incomplete.binary_search(n).is_ok()) {
                    return Err(format!("missing or incomplete parent observation {id}").into());
                }
            }
            let (state, step) = match booked.get(l.attempt, pin, &l.uses, &l.inputs, true) {
                Ok(None) => ("unrecorded", None),
                Ok(Some(s)) if l.instructions_match(s.instructions) => {
                    let state = match s.outcome {
                        None => "pending",
                        _ if s.gap => "incomplete",
                        Some(Outcome::Exit(0)) => "complete",
                        _ => "failed",
                    };
                    (state, Some(s))
                }
                _ => ("conflict", None),
            };
            starts.push(Progress { launch: l, attempt: l.attempt, output: l.output, inputs: &l.inputs,
                uses: &l.uses, instructions: l.instructions.is_some(), state, outcome: step.and_then(|s| s.outcome),
                gap: step.is_some_and(|s| s.gap), observed: step.is_some_and(|s| s.output.is_some()) });
        }
        Ok(starts)
    }

    pub(super) fn status(&self, out: &mut dyn std::io::Write, history: &History<Archive>, head: &str, pin: &str, json: bool) -> Result<()> {
        let window = TrialWindow::read(history, &self.parent, head)?;
        let starts = self.progress(history, window.parent(), window.later(), pin)?;
        if json {
            writeln!(out, "{}", serde_json::json!({"schema":"itl-supply-status/v1", "request":pin,
                "parent":self.parent, "revision":head, "allocation":self.allocation, "starts":starts}))?;
        } else {
            writeln!(out, "Allocation {} · observed at {head}", self.allocation)?;
            for s in starts {
                writeln!(out, "{} · attempt {} · target file from {}", s.state, s.attempt, s.output)?;
                for id in s.uses { writeln!(out, "  --uses {id}")?; }
                for id in s.inputs { writeln!(out, "  --input {id} FILE")?; }
                if s.instructions { writeln!(out, "  --instructions FILE")?; }
                writeln!(out, "  --output NEW_FILE")?;
            }
            writeln!(out, "Never repeat a recorded attempt. A conflict blocks this request.")?;
            writeln!(out, "Complete means a file was observed. Check support with the original allocation in Python.")?;
        }
        Ok(())
    }
}
