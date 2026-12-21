//! An explicit successor keeps the original question. Its predecessor's
//! attempts and head are enough to reconstruct and verify the original bytes.
use super::{save, sha256_hex, Archive, BTreeMap, BTreeSet, Deserialize, History, Id, Outcome,
            Path, Request, Result, Serialize, Workflow, SCHEMA};

const SUCCESSOR: &str = "itl-fresh-request/v2";

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Predecessor {
    at: String,
    attempts: Vec<(Id, Id)>,
    request: String,
}

impl Request {
    pub(super) fn valid_schema(&self) -> bool {
        self.schema == if self.predecessor.is_some() { SUCCESSOR } else { SCHEMA }
    }

    // No authority to repeat a start follows from an absent file. Require a
    // confirmed failure, and carry only successful independent observations.
    fn replacement(
        &mut self, history: &History<Archive>, head: &str, pin: &str,
    ) -> Result<Self> {
        if self.predecessor.is_some() || sha256_hex(&serde_json::to_vec(self)?) != pin {
            return Err("expected the pinned original v1 experiment".into());
        }
        let review = self.review(history, head, pin, None)?;
        let checked = review.interim.ok_or("conflicting attempt in predecessor")?;
        let mut replace = BTreeSet::new();
        let mut failed = false;
        for s in review.starts {
            match (s.state, s.outcome) {
                ("blocked", _) => {}
                ("recorded", Some(Outcome::Exit(0))) if !s.gap && checked.independent.contains(&s.launch.turn) => continue,
                ("recorded", Some(Outcome::Exit(n))) if n != 0 && !s.gap && s.launch.output => failed = true,
                ("recorded", Some(Outcome::LaunchFailed)) if !s.gap => failed = true,
                _ => return Err(format!("reconcile outstanding or uncertain attempt {} before preparing a successor",
                                        s.launch.attempt).into()),
            }
            replace.insert(s.launch.turn);
        }
        if !failed { return Err("no confirmed failed prerequisite to replace".into()); }
        let mut next = self.clone();
        next.schema = SUCCESSOR.into();
        next.predecessor = Some(Predecessor {
            at: head.into(), attempts: self.attempts.clone(), request: pin.into(),
        });
        // Pin to the original request and turn, not to a retry count or to
        // unrelated later events. Re-preparation cannot mint a second launch.
        let spent: BTreeSet<_> = self.attempts.iter().map(|&(_, id)| id).collect();
        for (turn, id) in &mut next.attempts {
            if replace.contains(turn) {
                let key = serde_json::to_vec(&("itl-fresh-replacement/v1", pin, *turn))?;
                *id = sha256_hex(&key)[..32].parse()?;
                if spent.contains(id) { return Err("replacement attempt ID collision".into()); }
            }
        }
        Ok(next)
    }

    /// Called at status, launch under writer exclusion, and final review.
    /// The carry set is derived rather than trusted from the new request.
    pub(super) fn check_reuse(
        &self, history: &History<Archive>, current: &Workflow,
    ) -> Result<BTreeMap<Id, String>> {
        let Some(prior) = &self.predecessor else { return Ok(BTreeMap::new()) };
        let mut old = Self {
            schema: SCHEMA.into(), attempts: prior.attempts.clone(), predecessor: None,
            ..self.clone()
        };
        let rebuilt = old.replacement(history, &prior.at, &prior.request)?;
        if rebuilt.attempts != self.attempts { return Err("successor differs from checked predecessor".into()); }
        let mut origins = BTreeMap::new();
        let mut replacements = BTreeSet::new();
        for ((_, id), (_, before)) in self.attempts.iter().zip(&prior.attempts) {
            if id == before { origins.insert(*id, prior.request.clone()); }
            else { replacements.insert(*id); }
        }
        for (events, batch) in history.groups() {
            if events.iter().any(|e| replacements.contains(&e.input.id)) {
                return Err("replacement attempt already occupied at predecessor head".into());
            }
            if batch.head().sha256 == prior.at { return Ok(origins); }
            if batch.head().sha256 == current.revision { break; }
        }
        Err("successor requires the predecessor head or a later revision".into())
    }

    pub(in crate::impact) fn successor(
        mut self, out: &mut dyn std::io::Write, history: &History<Archive>, head: &str, pin: &str, file: &Path, json: bool,
    ) -> Result<()> {
        let mut next = self.replacement(history, head, pin)?;
        let expected = sha256_hex(&serde_json::to_vec(&next)?);
        let review = next.review(history, head, &expected, None)?;
        if review.interim.is_none() { return Err("reused observations conflict with replacement inputs".into()); }
        let digest = save(&next, file)?;
        if json {
            writeln!(out, "{}", serde_json::json!({"request":digest, "predecessor":pin, "revision":head,
                                             "parent":self.parent, "starts":review.starts}))?;
        } else {
            writeln!(out, "Successor of {pin} at {head} · no commands ran\nRequest SHA-256  {digest}")?;
            for row in review.starts {
                if row.state == "recorded" { writeln!(out, "Reused verified attempt {}", row.launch.attempt)?; }
                else { row.launch.print(out)?; }
            }
        }
        Ok(())
    }
}
