//! A guarded append can witness a returned job while the tool is open.
//! Job events alone, including exact retries, cannot create this receipt.
use crate::{events::{self, entries, identity, Event, Events, APP_SCOPE}, Result};
use itl_engine::journal::sha256_hex;
use itl_local::{Attachment, Known, Lookup, APPLICATION, MAX_RECORDS};
use itl_standard::{Fact, Id, Record};
use serde_json::{Map, Value};

const SOURCE: &str = "worker-job";
const INVALID: &str = "invalid worker job receipt";

pub(crate) struct Job {
    pub job: String,
    pub launch: Id,
    pub start: Id,
    pub submission: Id,
    pub resolution: Id,
    pub attempt: Id,
    pub disposition: String,
    pub offset: u64,
}

pub(crate) fn marker(resolution: Id) -> Id { identity(SOURCE, &resolution.to_string()) }

impl Job {
    fn event(&self, count: usize) -> Event {
        Event {
            source: SOURCE.into(), key: self.resolution.to_string(), kind: "WorkerJobObserved".into(),
            version: 1, occurred: None, inputs: vec![self.launch, self.start],
            data: Map::from_iter([
                ("submission".into(), self.submission.to_string().into()),
                ("rows".into(), count.into()),
                ("jobSha256".into(), sha256_hex(self.job.as_bytes()).into()),
            ]),
        }
    }
}

fn digest(value: &Value) -> bool { value.as_str().is_some_and(super::digest) }

fn name(value: &Value) -> Option<&str> {
    value.as_str().filter(|s| s.len() <= 255 && s.as_bytes().first().is_some_and(u8::is_ascii_alphanumeric)
        && s.bytes().all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c)))
}

struct Request {
    event: Event,
    submission: Id,
    launch: Id,
    start: Id,
    attempt: Id,
    prior: Option<Event>,
}

impl Request {
    fn checked(store: &Lookup, event: Event, launch: Id, start: Id, count: usize, before: u64) -> Option<Self> {
        let data = &event.data;
        let attempt = event.key.parse().ok()?;
        if event.version != 1 || data.get("attempt")?.as_str()? != event.key
            || data.get("request")?.as_str()?.trim().is_empty() || count == 0 {
            return None;
        }
        let (source, kind) = match (event.source.as_str(), event.kind.as_str()) {
            ("jobs/direct", "JobSubmitted") if count == 1 => ("job-attempts/direct", "JobSubmissionAttempted"),
            ("jobs/batch", "BatchSubmitted") if digest(data.get("manifest")?) && name(data.get("batch")?).is_some()
                => ("job-attempts/batch", "BatchSubmissionAttempted"),
            _ => return None,
        };
        let tool = store.attachment(start).ok()??;
        if !application(&tool) || tool.offset >= before { return None; }
        let id = identity(source, &event.key);
        let prior = match store.attachment(id).ok()?.filter(|row| row.offset < before) {
            None if event.inputs == [launch, start] => None,
            Some(row) if event.inputs == [id, launch, start] && row.cause == APP_SCOPE
                && row.topic == APPLICATION && row.offset > tool.offset => {
                let prior = entries(store)(id, row.sha256).ok()?.event;
                if prior.version != 1 || prior.kind != kind || prior.source != source || prior.key != event.key
                    || prior.inputs != [launch, start] || prior.data.get("attempt") != data.get("attempt") {
                    return None;
                }
                if event.source == "jobs/batch" && (prior.data.get("batch") != data.get("batch")
                    || prior.data.get("manifest") != data.get("manifest") || prior.data.get("rows")?.as_u64()? != count as u64) {
                    return None;
                }
                Some(prior)
            }
            _ => return None,
        };
        Some(Self { submission: event.id().ok()?, event, launch, start, attempt, prior })
    }

    fn answer(&self, result: &Event) -> bool {
        result.version == 1 && result.source == self.event.source && result.kind == "JobResolved"
            && result.inputs == [self.submission]
    }

    fn resolved(&self, result: &Event, offset: u64) -> Option<Job> {
        if !self.answer(result) { return None; }
        let (request, data) = (&self.event.data, &result.data);
        let returned = data.get("returned")?.as_object()?;
        let (job, work) = (name(returned.get("job")?)?, returned.get("work")?);
        let disposition = data.get("file_action")?.as_str()?;
        if self.event.source == "jobs/direct" {
            // A v1 submission has explicit null work. Reuse pins the file actually returned.
            if result.key != format!("{}/result", self.attempt) || request.get("job")?.as_str()? != job
                || request.get("work")? != work || !(work.is_null() || digest(work))
                || !matches!(disposition, "write" | "reuse" | "resubmit") || !digest(data.get("spec")?) {
                return None;
            }
            if let Some(prior) = &self.prior {
                let operation = if disposition == "resubmit" { "resubmit" } else { "submit" };
                let pin = prior.data.get("requestedSpec")?;
                if prior.data.get("job")?.as_str()? != job || prior.data.get("operation")?.as_str()? != operation
                    || !digest(pin) || disposition != "reuse" && pin != data.get("spec")? { return None; }
            }
        } else {
            // Reuse can return a later resubmission of the same work. A map-only
            // answer lacks a job-file observation and supplies no such evidence.
            let row = data.get("row")?.as_str()?;
            let requested = data.get("requested")?.as_object()?;
            let original = name(requested.get("job")?)?;
            let did = data.get("did")?.as_str()?;
            if row.trim().is_empty() || result.key != format!("{}/{row}", self.attempt)
                || data.get("batch") != request.get("batch") || !digest(work) || requested.get("work")? != work
                || !digest(data.get("spec_sha256")?) || original != job && (disposition, did) != ("reuse", "there")
                || !matches!((disposition, did), ("write", "written" | "superseded") | ("repair", "written")
                    | ("reuse", "there" | "superseded")) { return None; }
        }
        Some(Job { job: job.into(), launch: self.launch, start: self.start, submission: self.submission,
            resolution: result.id().ok()?, attempt: self.attempt, disposition: disposition.into(), offset })
    }
}

pub(in crate::events) fn stage(store: &Lookup, launch: Id, start: Id, events: &Events, rows: &mut Vec<Record>) -> Result<()> {
    let Some((first, rest)) = events.each.split_first() else { return Ok(()) };
    if rest.is_empty() || rows.len() + rest.len() > MAX_RECORDS || !first.inputs.ends_with(&[launch, start]) {
        return Ok(());
    }
    // The exact request and all its answers have to be new here, in producer order.
    let added = rows.iter().filter(|row| matches!(row.fact, Fact::Extension { topic: APPLICATION, cause: APP_SCOPE, .. }));
    if !added.map(|r| r.id).eq(events.each.iter().map(|e| e.id)) { return Ok(()); }
    let submitted = serde_json::from_str(events.text(first))?;
    let Some(request) = Request::checked(store, submitted, launch, start, rest.len(), u64::MAX) else { return Ok(()) };
    if super::started(store, launch, start).is_err() { return Ok(()); }
    let mut markers = vec![];
    for answer in rest {
        let result = serde_json::from_str(events.text(answer))?;
        if !request.answer(&result) { return Ok(()); }
        if let Some(job) = request.resolved(&result, 0) {
            if !store.knows(marker(job.resolution))? { markers.push(job.event(rest.len())); }
        }
    }
    if !markers.is_empty() { events::stage(store, launch, None, &Events::of(markers)?, rows)?; }
    Ok(())
}

fn application(row: &Attachment) -> bool { row.topic == APPLICATION && row.cause == APP_SCOPE }

/// Index a group from Lookup::groups. Keep the two pack readers separate so
/// even a large batch decodes each submission, answer and receipt pack once.
pub(crate) fn group(store: &Lookup, attachments: &[Attachment]) -> Result<Vec<Job>> {
    let Some((first, rest)) = attachments.split_first().filter(|(row, _)| application(row)) else { return Ok(vec![]) };
    let count = rest.iter().take_while(|row| application(row)).count();
    let (answers, receipts) = rest.split_at(count);
    let Some(witness) = receipts.first() else { return Ok(vec![]) };
    let launch = witness.cause;
    if count == 0 || witness.topic != APPLICATION || launch == APP_SCOPE
        || !answers.iter().any(|answer| witness.id == marker(answer.id)) || store.invocation(launch)?.is_none() {
        return Ok(vec![]);
    }
    let (mut app, mut attest) = (entries(store), entries(store));
    let submitted = app(first.id, first.sha256)?.event;
    let start = *submitted.inputs.last().ok_or(INVALID)?;
    let request = Request::checked(store, submitted, launch, start, count, first.offset).ok_or(INVALID)?;
    let mut pending = receipts.iter().peekable();
    let mut jobs = vec![];
    for answer in answers {
        let Some(row) = pending.peek() else { break };
        if row.id != marker(answer.id) { continue; }
        if row.topic != APPLICATION || row.cause != launch { return Err(INVALID.into()); }
        let job = request.resolved(&app(answer.id, answer.sha256)?.event, row.offset).ok_or(INVALID)?;
        if attest(row.id, row.sha256)?.event != job.event(count) { return Err(INVALID.into()); }
        jobs.push(job);
        pending.next();
    }
    if pending.next().is_some() { return Err(INVALID.into()); }
    Ok(jobs)
}

/// Verify just one indexed receipt, without walking other groups or decoding
/// sibling packs. The invocation may have finished since the guarded append.
pub(crate) fn read(store: &Lookup, id: Id) -> Result<Job> {
    let row = store.attachment(id)?.ok_or(INVALID)?;
    if row.topic != APPLICATION || row.cause == APP_SCOPE || store.invocation(row.cause)?.is_none() {
        return Err(INVALID.into());
    }
    let (_, head) = store.position(id)?.ok_or(INVALID)?;
    let mut load = entries(store);
    let receipt = load(id, row.sha256)?.event;
    let start = *receipt.inputs.last().ok_or(INVALID)?;
    let count = receipt.data.get("rows").and_then(Value::as_u64)
        .filter(|&n| n > 0 && n < MAX_RECORDS as u64).ok_or(INVALID)?;
    let submission = receipt.data.get("submission").and_then(Value::as_str).ok_or(INVALID)?.parse()?;
    let resolution = receipt.key.parse()?;
    let mut find = |id| -> Result<_> {
        let actual = store.attachment(id)?.filter(application).ok_or(INVALID)?;
        if store.position(id)?.ok_or(INVALID)?.1 != head { return Err(INVALID.into()); }
        Ok((actual.offset, load(id, actual.sha256)?.event))
    };
    let (before, submitted) = find(submission)?;
    let (at, result) = find(resolution)?;
    if before >= at || at - before > count || row.offset <= before || row.offset - before <= count {
        return Err(INVALID.into());
    }
    let request = Request::checked(store, submitted, row.cause, start, count as usize, before).ok_or(INVALID)?;
    let job = request.resolved(&result, row.offset).ok_or(INVALID)?;
    if receipt != job.event(count as usize) || marker(resolution) != id { return Err(INVALID.into()); }
    Ok(job)
}
