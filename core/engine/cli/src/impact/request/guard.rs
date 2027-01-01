//! Common boundary for pinned local experiments. Reservations are scoped
//! to the full journal, including IDs the workflow projection omits.
use super::{supply, Archive, Deserialize, Display, History, Id, Path, PathBuf, Request, Result,
            Serialize, Workflow, BTreeMap, BTreeSet, sha256_hex, sha256};
use itl_standard::{workflow::Step, Fact, Outcome};

#[derive(Serialize, Deserialize)]
#[serde(untagged)]
pub(crate) enum Experiment {
    Fresh(Request),
    Supply(supply::Request),
}

impl Experiment {
    pub fn read(path: &Path, pin: &str) -> Result<Self> {
        Self::decode(&crate::capture::read_file(path)?, pin)
    }

    pub(crate) fn from_stdin(pin: &str) -> Result<Self> {
        use std::io::Read;
        let mut bytes = Vec::new();
        std::io::stdin().take(crate::capture::LIMIT + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 > crate::capture::LIMIT { return Err("request exceeds 1 MiB".into()); }
        Self::decode(&bytes, pin)
    }

    fn decode(bytes: &[u8], pin: &str) -> Result<Self> {
        if sha256_hex(bytes) != pin { return Err("experiment request differs from the expected SHA-256".into()); }
        let spec: Self = serde_json::from_slice(bytes).map_err(|_| "invalid experiment request")?;
        let valid = match &spec {
            Self::Fresh(r) => r.valid_schema(),
            Self::Supply(r) => r.valid(),
        };
        if !valid || serde_json::to_vec(&spec)? != bytes {
            return Err("expected a canonical fresh or supply request".into());
        }
        Ok(spec)
    }

    pub fn guard(
        self, history: &History<Archive>, current: &Workflow, attempt: Id,
        instructions: Option<[u8; 32]>, deps: &[(Id, Option<PathBuf>)], output: Option<&Path>,
    ) -> Result<[u8; 32]> {
        let bytes = serde_json::to_vec(&self)?;
        let pin = sha256_hex(&bytes);
        let mut uses = vec![];
        let mut inputs = vec![];
        for (id, path) in deps {
            if path.is_some() { inputs.push(*id); } else { uses.push(*id); }
        }
        let expected_output = match self {
            Self::Fresh(mut spec) => {
                let parent = Workflow::at(history, &spec.parent)?;
                let starts = spec.progress(history, &parent, current, &pin)?;
                if let Some(row) = starts.iter().find(|s| s.state == "conflict") {
                    return Err(format!("attempt {} conflicts with this request", row.launch.attempt).into());
                }
                let row = starts.iter().find(|s| s.launch.attempt == attempt).ok_or("--once ID is outside the request")?;
                if let Some(id) = row.blocked_by.first() {
                    return Err(format!("blocked by failed prerequisite {id}").into());
                }
                if let Some(id) = row.waiting_for.first() {
                    return Err(format!("need a completed attempt {id} for this request").into());
                }
                let required = &row.launch.required;
                let original = parent.steps.iter().find(|s| s.invocation == row.launch.turn).unwrap();
                if original.instructions != instructions { return Err("instruction observation differs from the original turn".into()); }
                declarations(&required.uses, &required.inputs, &uses, &inputs)?;
                row.launch.output
            }
            Self::Supply(spec) => {
                let parent = Workflow::at(history, &spec.parent)?;
                let starts = spec.progress(history, &parent, current, &pin)?;
                if let Some(row) = starts.iter().find(|s| s.state == "conflict") {
                    return Err(format!("attempt {} conflicts with this request", row.launch.attempt).into());
                }
                let row = starts.iter().find(|s| s.launch.attempt == attempt).ok_or("--once ID is outside the request")?;
                let l = row.launch;
                if !l.instructions_match(instructions) { return Err("instruction observation differs from the request".into()); }
                declarations(&l.uses, &l.inputs, &uses, &inputs)?;
                true
            }
        };
        match (expected_output, output) {
            (true, Some(path)) => match path.symlink_metadata() {
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                _ => return Err("choose a new --output path for the experiment".into()),
            },
            (false, None) => {}
            _ => return Err("supply --output exactly when the request requires a file".into()),
        }
        Ok(sha256(&bytes))
    }

    pub(in crate::impact) fn status(
        self, out: &mut dyn std::io::Write, history: &History<Archive>, head: &str, pin: &str, display: Display,
    ) -> Result<()> {
        match self {
            Self::Fresh(r) => r.status(out, history, head, pin, display),
            Self::Supply(r) => r.status(out, history, head, pin, display.json),
        }
    }
}

// The recorder accepts any flag order. Multiplicity and role both matter.
pub(super) fn declarations(uses: &[Id], inputs: &[Id], context: &[Id], files: &[Id]) -> Result<()> {
    for (flag, expected, actual) in [("--uses", uses, context), ("--input", inputs, files)] {
        let mut wanted = expected.to_vec();
        let mut got = actual.to_vec();
        wanted.sort_unstable();
        got.sort_unstable();
        if wanted != got { return Err(format!("{flag} declarations differ from the request").into()); }
    }
    Ok(())
}

pub(super) struct Reservations<'a> {
    used: BTreeSet<Id>,
    new_session: BTreeSet<Id>,
    later: BTreeMap<Id, &'a Step>,
}

impl<'a> Reservations<'a> {
    pub fn read(
        history: &History<Archive>, parent: &Workflow, current: &'a Workflow, ids: &BTreeSet<Id>,
    ) -> Result<Self> {
        if parent.steps.len() > current.steps.len() { return Err("status head precedes the requested parent".into()); }
        let later: BTreeMap<_, _> = current.steps[parent.steps.len()..].iter()
            .filter(|s| ids.contains(&s.invocation)).map(|s| (s.invocation, s)).collect();
        let mut requested_sessions: BTreeSet<_> = later.values().filter_map(|s| s.session).collect();
        let mut used = BTreeSet::new();
        let mut new_session = BTreeSet::new();
        let mut found = false;
        for (rows, group) in history.groups() {
            let mut opened = BTreeSet::new();
            for event in rows {
                let id = event.input.id;
                if ids.contains(&id) { used.insert(id); }
                match event.input.fact {
                    Fact::Session { .. } if requested_sessions.remove(&id) => { opened.insert(id); }
                    Fact::Started { session, .. } if opened.remove(&session) => { new_session.insert(id); }
                    _ => {}
                }
            }
            found |= group.head().sha256 == parent.revision;
            if group.head().sha256 == current.revision { break; }
        }
        if !found { return Err("status head precedes the requested parent".into()); }
        if parent.steps.iter().zip(&current.steps).any(|(a,b)| a.outcome.is_some() && a != b) {
            return Err("a parent outcome changed, review the new history".into());
        }
        Ok(Self { used, new_session, later })
    }

    pub fn get(&self, id: Id, pin: &str, uses: &[Id], inputs: &[Id], output: bool) -> Result<Option<&'a Step>> {
        if !self.used.contains(&id) { return Ok(None); }
        let s = self.later.get(&id).filter(|s|
            self.new_session.contains(&id) && s.request.as_deref() == Some(pin) && s.conversation.is_none())
            .ok_or("reservation differs from request")?;
        declarations(uses, inputs, &s.context, &s.inputs)?;
        // A successful guarded launch must record the promised file or
        // explicitly report that capture failed.
        if s.output.is_some() && !output || output && s.outcome == Some(Outcome::Exit(0)) && s.output.is_none() && !s.gap {
            return Err("output declaration differs from request".into());
        }
        Ok(Some(s))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use itl_engine::{journal::{self, simulation::Memory, Journal}, Event};
    use itl_standard::{workflow, Agent, Client, Outcome, Record, Source};

    #[test]
    fn the_request_marker_alone_cannot_establish_a_fresh_session_or_input_roles() {
        let session = |i| Record::new(Id(i), Source::Harness, Fact::Session {
            agent: Agent { id: Id(100), client: Client::Other },
        });
        let start = |i, s| Record::new(Id(i), Source::Harness, Fact::Started {
            session: Id(s), at_ms: 0, base: None, instructions: None,
        });
        let mark = |i| workflow::request(Id(i+1), Id(i), [1; 32]);
        let uses = |i| workflow::consumes(Id(i+2), Id(i), Id(2), None);
        let mut log = Journal::create(Memory::default(), Archive::identity("guard"), Archive).unwrap();
        let mut heads = vec![];
        let [edge, marker] = workflow::continuation([Id(14), Id(15)], Id(12), Id(2));
        for group in [
            vec![session(1), start(2, 1)],
            vec![Record::new(Id(3), Source::Harness, Fact::Finished { invocation: Id(2), outcome: Outcome::Exit(0) })],
            vec![session(4), start(5, 4), mark(5), uses(5)],
            vec![Record::new(Id(16), Source::Harness, Fact::Finished { invocation: Id(5), outcome: Outcome::Exit(0) })],
            vec![start(8, 4), mark(8), uses(8)],
            vec![session(11), start(12, 11), mark(12), edge, marker],
        ] {
            let rows = group.into_iter().map(|input| Event { run: 0, input }).collect::<Vec<_>>();
            let offset = log.head().next;
            log = log.commit(offset, &rows).unwrap().0;
            heads.push(log.head().sha256.clone());
        }
        let history = journal::history(log.bytes(), Archive::identity("guard"), Archive, log.head()).unwrap();
        let parent = Workflow::at(&history, &heads[1]).unwrap();
        let current = Workflow::read(&history).unwrap();
        let ids = BTreeSet::from([Id(5), Id(8), Id(12)]);
        let booked = Reservations::read(&history, &parent, &current, &ids).unwrap();
        let pin = "01".repeat(32);
        assert!(booked.get(Id(5), &pin, &[Id(2)], &[], false).unwrap().is_some());
        assert!(booked.get(Id(5), &pin, &[], &[Id(2)], false).is_err());
        assert!(booked.get(Id(5), &pin, &[Id(2), Id(2)], &[], false).is_err());
        assert!(booked.get(Id(5), &pin, &[Id(2)], &[], true).is_err());
        assert!(booked.get(Id(8), &pin, &[Id(2)], &[], false).is_err());
        assert!(booked.get(Id(12), &pin, &[Id(2)], &[], false).is_err());
    }
}
