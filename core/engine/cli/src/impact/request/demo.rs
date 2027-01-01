//! A synthetic review, including two returns, with no project or child process.
use super::{save_request, Id, Experiment, Result, Review, Workflow};
use itl_engine::{journal::{self, simulation::Memory, Journal}, sha256, Event};
use itl_local::Store;
use itl_standard::{workflow, Agent, Archive, Client, Fact, Outcome, Record, Source};
use std::{
    collections::BTreeMap, fs::{DirBuilder, File}, io::Write,
    os::unix::fs::{DirBuilderExt, OpenOptionsExt}, path::{Path, PathBuf},
};

const MEASURE: Id = Id(1);
const EDIT: Id = Id(2);
const DRAFT: Id = Id(3);
const AUDIT: Id = Id(4);
const CHART: Id = Id(5);
const TOTALS: Id = Id(6);
const CITATIONS: Id = Id(7);
const AGREE: Id = Id(8);
const AXES: Id = Id(9);
const REASONING: Id = Id(10);
const STREAM: &str = "history";
const AUDIT_TEXT: &str = "Two trials cited.";

type Recording = Journal<Archive, Memory>;

fn append(log: Recording, rows: Vec<Record>) -> Result<Recording> {
    let offset = log.head().next;
    let events = rows.into_iter().map(|input| Event { run: 0, input }).collect::<Vec<_>>();
    Ok(log.commit(offset, &events)?.0)
}

enum Context {
    Independent,
    Continue,
    Uses(Id),
    Experiment([u8; 32]),
}

#[derive(Default)]
struct Example {
    next: u128,
    files: BTreeMap<Id, [u8; 32]>,
}

impl Example {
    fn id(&mut self) -> Id {
        self.next += 1;
        Id(100 + self.next)
    }

    fn step(&mut self, log: Recording, id: Id, context: Context, read: &[Id], file: Option<&str>) -> Result<Recording> {
        let session = self.id();
        let agent = Agent { id: Id(100), client: Client::Other };
        let mut start = vec![
            Record::new(session, Source::Harness, Fact::Session { agent }),
            Record::new(id, Source::Harness, Fact::Started {
                session, at_ms: log.head().next, base: None, instructions: None,
            }),
        ];
        match context {
            Context::Independent => {}
            Context::Continue => start.extend(workflow::continuation([self.id(), self.id()], id, EDIT)),
            Context::Uses(input) => start.push(workflow::consumes(self.id(), id, input, None)),
            Context::Experiment(pin) => start.push(workflow::request(self.id(), id, pin)),
        }
        for input in read {
            start.push(workflow::consumes(self.id(), id, *input, Some(self.files[input])));
        }
        let mut finish = vec![Record::new(self.id(), Source::Harness, Fact::Finished {
            invocation: id, outcome: Outcome::Exit(0),
        })];
        if let Some(text) = file {
            let digest = sha256(text.as_bytes());
            self.files.insert(id, digest);
            finish.push(workflow::output(self.id(), id, digest));
        }
        append(append(log, start)?, finish)
    }

    fn parent(&mut self) -> Result<Recording> {
        use Context::*;
        let log = Journal::create(Memory::default(), Archive::identity(STREAM), Archive)?;
        let log = self.step(log, MEASURE, Independent, &[], Some("trial,seconds\n1,12\n2,16\n"))?;
        let log = self.step(log, EDIT, Independent, &[MEASURE], None)?;
        let log = self.step(log, DRAFT, Continue, &[MEASURE], Some("Mean time was 14 seconds [1,2]."))?;
        let log = self.step(log, AUDIT, Continue, &[DRAFT], Some(AUDIT_TEXT))?;
        let log = self.step(log, CHART, Continue, &[MEASURE], Some("seconds | 12 | 16"))?;
        let log = self.step(log, TOTALS, Independent, &[DRAFT], None)?;
        let log = self.step(log, CITATIONS, Independent, &[AUDIT], None)?;
        let log = self.step(log, AGREE, Independent, &[DRAFT, AUDIT], None)?;
        let log = self.step(log, AXES, Independent, &[CHART], None)?;
        self.step(log, REASONING, Uses(DRAFT), &[], None)
    }
}

pub(crate) fn generate_demo(dir: &Path) -> Result<()> {
    let path = std::path::absolute(dir)?;
    let mut checked = PathBuf::new();
    for part in path.parent().ok_or("choose a new demo directory")?.components() {
        checked.push(part);
        if !checked.symlink_metadata()?.is_dir() { return Err("choose a directory without symlinks".into()); }
    }
    DirBuilder::new().mode(0o700).create(&path)?;
    let mut story = Example::default();
    let log = story.parent()?;
    let parent = journal::history(log.bytes(), Archive::identity(STREAM), Archive, log.head())?;
    let workflow = Workflow::read(&parent)?;
    let request = path.join("request.json");
    let preserve = vec![MEASURE, TOTALS, CITATIONS, AGREE, AXES, REASONING];
    let (pin, _) = save_request(&workflow, vec![EDIT], preserve, vec![], &request)?;
    let Experiment::Fresh(mut spec) = Experiment::read(&request, &pin)? else { return Err("expected fresh demo".into()); };
    let attempts: BTreeMap<_, _> = spec.attempts.iter().copied().collect();
    let digest = sha256(&serde_json::to_vec(&spec)?);
    let draft = attempts[&DRAFT];
    let log = story.step(log, draft, Context::Experiment(digest), &[MEASURE], Some("Average 14 s [1,2]."))?;
    let middle = log.head().sha256.clone();
    let log = story.step(log, attempts[&AUDIT], Context::Experiment(digest), &[draft], Some(AUDIT_TEXT))?;
    let archive = path.join(STREAM);
    Store::save_simulation(&archive, &log)?;
    let history = Store::offline_history(archive)?;

    let labels = path.join("labels.json");
    let names = BTreeMap::from([
        (MEASURE, "Original measurements"), (EDIT, "Shorten the shared review instructions"),
        (DRAFT, "Draft report"), (AUDIT, "Citation audit"), (CHART, "Chart"),
        (TOTALS, "Check the average"), (CITATIONS, "Check citations"),
        (AGREE, "Compare report and audit"), (AXES, "Check the chart scale"),
        (REASONING, "Defend the original reasoning"),
    ]);
    let mut file = File::options().write(true).create_new(true).mode(0o600).open(&labels)?;
    file.write_all(&serde_json::to_vec_pretty(&names)?)?;
    file.sync_all()?;

    let first = &workflow.revision;
    let pages = [("review.html", first, 2), ("draft.html", &middle, 1), ("audit.html", &history.head().sha256, 0)];
    for (index, (name, head, budget)) in pages.into_iter().enumerate() {
        let Review { starts, interim: Some(review), proposal: Some(plan) } =
            spec.review(&history, head, &pin, Some(budget))? else { return Err("demo request conflict".into()); };
        plan.save(&spec, &starts, &review, head, &pin, &path.join(name), Some(&labels), Some(index))?;
    }
    // Everything is saved by now. The lines below only say where.
    crate::inference::to_reader(|out| Ok(told(out, &path, first, &pin)?))
}

fn told(out: &mut dyn Write, path: &Path, first: &str, pin: &str) -> std::io::Result<()> {
    writeln!(out, "Synthetic history · no commands ran\nOpen {}", path.join("review.html").display())?;
    writeln!(out, "Choose which checks to protect, then follow the draft and citation audit.")?;
    writeln!(out, "From the demo folder, compare the last attempts with itl inference --offline history")?;
    writeln!(out, "In a project, itl questions list shows available questions and their definitions.")?;
    writeln!(out, "To check a proposal saved on the first page, run this from the demo folder with your downloaded file")?;
    writeln!(out, "itl impact --offline history --at {first} --request request.json {pin} --budget 2 --choice experiment-choice.json")
}
