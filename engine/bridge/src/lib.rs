//! Narrow synchronous ABI for trusted local adapters. Selection indexes are immutable.
//! A capture has a single append cursor and a consuming close.
#![deny(unsafe_op_in_unsafe_fn)]
use itl_engine::{bindings, budget, causal, continuity, cover, exchange, precedence, resources, timeout};
use itl_engine::dependencies::{impact::Output, scope, Error, Graph};
use itl_engine::journal::handoff::{Attempt, Grant, Record};
use itl_engine::resources::{admissions, ledger, occupancy};
use serde::Deserialize;
use std::collections::BTreeMap;
use std::panic::catch_unwind;
use std::sync::{Arc, Mutex};

mod budgets;
mod evidence;
mod feed;
mod inbox;
mod limits;
mod observations;
mod record;
mod replica;
mod series;
mod transfer;

type Emit = extern "C" fn(*const u8, usize);

// Bound individual transfers across the trusted adapter. Domain limits
// (including the smaller graph pair limit) apply independently.
const MAX_TRANSFER: usize = 256 << 20;

/// # Safety
/// For non-null, in-range arguments the caller must supply one live,
/// immutable allocation covering the requested bytes for the whole borrow.
unsafe fn input_bytes<'a>(ptr: *const u8, size: usize) -> Option<&'a [u8]> {
    if ptr.is_null() || size > MAX_TRANSFER {
        return None;
    }
    // SAFETY: The caller guarantees the allocation. The bound above
    // also keeps byte lengths within isize::MAX on supported targets.
    Some(unsafe { std::slice::from_raw_parts(ptr, size) })
}

fn send(emit: Emit, data: &[u8]) -> bool {
    if data.len() > MAX_TRANSFER {
        return false;
    }
    emit(data.as_ptr(), data.len());
    true
}

// The adapter supplies canonical lowercase hex. Decode both halves
// directly and reject anything outside that alphabet, including UTF-8.
fn digest(s: &str) -> Option<[u8; 32]> {
    const HEX: [u8; 256] = {
        let mut table = [0xff; 256];
        let mut i = 0;
        while i < 16 {
            table[b"0123456789abcdef"[i] as usize] = i as u8;
            i += 1;
        }
        table
    };
    let raw: &[u8; 64] = s.as_bytes().try_into().ok()?;
    let mut invalid = 0;
    let result = std::array::from_fn(|i| {
        let high = HEX[raw[2 * i] as usize];
        let low = HEX[raw[2 * i + 1] as usize];
        invalid |= high | low;
        high << 4 | low
    });
    (invalid < 16).then_some(result)
}

enum Prepared {
    Series(series::Cursor),
    Copies(feed::Copies),
    Handoff(Mutex<Option<Attempt>>),
    Log(Mutex<continuity::Log>),
    Watch(Mutex<itl_engine::turns::Watch>),
    Prompts(itl_engine::turns::Forks),
    Exchange(feed::Exchange),
    Capture(observations::Capture),
    Evidence(itl_engine::evidence::Index),
    Disclosure(Mutex<itl_engine::evidence::Disclosure>),
    Inbox(inbox::Review),
    Follower(inbox::Follower),
    Replica(replica::Replica),
    Limits(limits::Limits),
    Replay(limits::Replay),
    Scope(scope::Plan),
    Graph(Arc<Graph>),
    Projection(Mutex<itl_engine::dependencies::impact::Projection>),
    Resources(resources::Index, Option<Box<admissions::Baseline>>),
    Rejected(admissions::Error),
    Ledger(Vec<ledger::Index>),
    Budget(budget::Index),
    Policies(budgets::Review),
    Forks(budget::forks::Forks),
}

#[derive(Deserialize)]
enum Prepare<'a> {
    Series,
    Copies(feed::Cuts),
    Handoff(String, String, Grant, String),
    PromptWatch(#[serde(borrow)] observations::Arrivals<'a>, Vec<observations::Edits>,
                #[serde(default)] Vec<Option<u32>>, #[serde(default)] Vec<(observations::Link, bool)>,
                #[serde(default)] Vec<u32>),
    Log,
    TurnLog,
    Prompts(Vec<observations::Row>),
    Exchange(exchange::Plan, String),
    Capture(Option<String>),
    Evidence(Vec<evidence::Pair>),
    Disclosure(evidence::Packets),
    Inbox(inbox::Selection),
    Follower(inbox::Selection),
    Replica(inbox::Selection),
    Limits(Vec<limits::Row>),
    Replay(Vec<limits::Tape>),
    Forks(budget::Policy, budget::Policy, Vec<budget::forks::Trial>),
    Scope(usize, Vec<u32>, Vec<(u32, Vec<u32>)>),
    Graph(Vec<Vec<u32>>),
    Projection(u64, Vec<Output>, Vec<u32>, Vec<u32>),
    Ledger(u64, Vec<Vec<ledger::Entry>>),
    Admissions(f64, bool, Vec<occupancy::Record>, Vec<Option<admissions::Request>>, Vec<admissions::Charge>),
    Resources(f64, Vec<Option<resources::Observation>>, Vec<resources::Tie>),
    Budget(budget::Policy, budget::Policy, Vec<budget::Observation>),
    Policies(budget::sweep::Terms, Vec<budget::sweep::Row>),
    ObservedPolicies(budget::sweep::Terms, Vec<(budget::sweep::Row, Vec<budgets::Recording>)>),
}

struct Registry {
    next: u64,
    tables: BTreeMap<u64, Arc<Prepared>>,
}

static REGISTRY: Mutex<Registry> = Mutex::new(Registry { next: 0, tables: BTreeMap::new() });

#[no_mangle]
pub extern "C" fn itl_sources_v1() -> *const u8 {
    concat!(env!("ITL_SOURCES"), "\0").as_ptr()
}

/// # Safety
/// Non-null inputs within MAX_TRANSFER must remain readable and immutable until return.
#[no_mangle]
pub unsafe extern "C" fn itl_prepare_v1(input: *const u8, size: usize) -> u64 {
    catch_unwind(|| {
        let bytes = unsafe { input_bytes(input, size) }?;
        let table = match serde_json::from_slice(bytes).ok()? {
            Prepare::Copies(rows) => Prepared::Copies(feed::Copies::new(rows)?),
            Prepare::Series => Prepared::Series(series::Cursor::default()),
            Prepare::Handoff(header, bytes, observed, fresh) => {
                let record = Record::open(&header, bytes.as_bytes()).ok()?;
                let attempt = record.prepare(&observed, &fresh).ok()?;
                Prepared::Handoff(Mutex::new(Some(attempt)))
            }
            Prepare::PromptWatch(rows, edits, keys, links, uncertain) => {
                let mut watch = observations::watch(rows, edits, keys, links)?;
                watch.mark_ambiguous(&uncertain);
                Prepared::Watch(Mutex::new(watch))
            }
            Prepare::Log => Prepared::Log(Mutex::default()),
            Prepare::TurnLog => Prepared::Log(Mutex::new(continuity::Log::new(continuity::Starts::RetryUnbound))),
            Prepare::Prompts(rows) => Prepared::Prompts(observations::prompts(rows)?),
            Prepare::Exchange(plan, key) => Prepared::Exchange(feed::Exchange::new(plan, &key)?),
            Prepare::Capture(resume) => Prepared::Capture(observations::Capture::new(resume)?),
            Prepare::Disclosure(packets) => Prepared::Disclosure(Mutex::new(evidence::disclose(packets)?)),
            Prepare::Evidence(rows) => Prepared::Evidence(evidence::prepare(rows)?),
            Prepare::Inbox(selection) => Prepared::Inbox(inbox::Review::prepare(selection)?),
            Prepare::Follower(selection) => Prepared::Follower(inbox::Follower::new(selection)?),
            Prepare::Replica(selection) => Prepared::Replica(replica::Replica::new(selection)?),
            Prepare::Limits(rows) => Prepared::Limits(limits::prepare(rows)?),
            Prepare::Replay(tapes) => Prepared::Replay(limits::replay(tapes)?),
            Prepare::Forks(base, edit, rows) => {
                Prepared::Forks(budget::forks::Forks::new(base, edit, &rows).ok()?)
            }
            Prepare::Ledger(base, histories) => {
                let accounts = histories.iter().map(|rows| ledger::Index::new(base, rows));
                Prepared::Ledger(accounts.collect::<Result<_, _>>().ok()?)
            }
            Prepare::Admissions(tolerance, slots, records, requests, charges) => {
                match admissions::compile(&records, &requests, &charges, slots, tolerance, 2_000_000) {
                    Ok((index, baseline)) => Prepared::Resources(index, Some(Box::new(baseline))),
                    Err(issue) => Prepared::Rejected(issue),
                }
            }
            Prepare::Resources(tolerance, rows, ties) => {
                Prepared::Resources(resources::Index::new(tolerance, rows, ties).ok()?, None)
            }
            Prepare::Scope(count, fixed, groups) => {
                // The adapter supplies the size of the ordered output inventory.
                if count > 4 * 1024 * 1024 { return None; }
                Prepared::Scope(scope::Plan::new(count, fixed, groups).ok()?)
            }
            Prepare::Graph(rows) => Prepared::Graph(Arc::new(Graph::new(&rows).ok()?)),
            Prepare::Projection(peer, outputs, changes, missing) => {
                let table = REGISTRY.lock().ok()?.tables.get(&peer)?.clone();
                let Prepared::Graph(graph) = table.as_ref() else { return None };
                let view = itl_engine::dependencies::impact::Projection::new(
                    graph.clone(), outputs, &changes, &missing,
                ).ok()?;
                Prepared::Projection(Mutex::new(view))
            }
            Prepare::ObservedPolicies(base, rows) => Prepared::Policies(budgets::Review::observed(base, rows)?),
            Prepare::Policies(base, rows) => Prepared::Policies(budgets::Review::new(base, rows)?),
            Prepare::Budget(base, proposal, rows) => {
                Prepared::Budget(budget::Index::new(base, proposal, &rows).ok()?)
            }
        };
        let mut registry = REGISTRY.lock().ok()?;
        let handle = registry.next.checked_add(1)?;
        registry.next = handle;
        registry.tables.insert(handle, Arc::new(table));
        Some(handle)
    }).ok().flatten().unwrap_or(0)
}

#[no_mangle]
pub extern "C" fn itl_drop_v1(handle: u64) {
    if let Ok(mut registry) = REGISTRY.lock() {
        registry.tables.remove(&handle);
    }
}

#[derive(Deserialize)]
enum Operation<'a> {
    RegisterWriter(String, String),
    WriterRequest,
    WriterGranted(Grant),
    Capture(observations::CaptureOp),
    Violations,
    Decisions(budget::sweep::Proposal),
    Occupancy(Vec<occupancy::Record>),
    Reservations,
    Revisions(#[serde(borrow)] transfer::Pair<'a>),
    CompareCalls(#[serde(borrow)] limits::Comparison<'a>),
    CompareColumns(#[serde(borrow)] Vec<limits::Column<'a>>),
    Evidence(u64, Vec<u64>),
    VerifyEvidence(evidence::Proof),
    FirstEvidence(u64),
    EvidenceSince(u64, u64),
    AdvanceEvidence(u64, u64, evidence::Proof),
    ReviseEvidence(evidence::Revision),
    SelectAfter(evidence::Revision, u64, bool),
    HiddenBounds(Vec<u64>),
    VerifyFirst(u64, evidence::Proof),
    CommonPrefix(u64),
    VerifyBoundary(u64, evidence::Side, evidence::Side),
    Copies(Option<(usize, feed::Cuts)>),
    Exchange(feed::Command),
    Bindings(Vec<bindings::Record>, Vec<bindings::Record>),
    Follow(#[serde(borrow)] inbox::Command<'a>),
    Replicate(replica::Command),
    Failures(inbox::Selection, usize, u64, usize, bool, Option<String>),
    Limits(limits::Query),
    NextCall(String, Vec<String>),
    Resolve(Vec<precedence::Record>, Vec<precedence::Request>),
    Baseline(Vec<precedence::baseline::Observation>, Vec<precedence::baseline::Use>),
    Handoffs(Vec<precedence::handoffs::Source>, Vec<precedence::handoffs::Use>),
    Gates(Vec<precedence::Step>),
    Losses(Vec<precedence::Step>, Vec<[bool; 3]>, Vec<Option<u32>>, Vec<precedence::rollout::Basis>, Vec<Vec<u32>>),
    Cutovers(Vec<precedence::Step>, Vec<[bool; 3]>, usize, Vec<usize>),
    // Outcomes in Same, Changed, Dependent order. Labels and their
    // weights are supplied by the caller, including the earliest marker.
    CausalRanges(u64, u64, Vec<causal::Step>, Vec<[(bool, [u64; 12]); 3]>),
    Causal(u64, u64, Vec<(u32, causal::Cause)>, Vec<causal::Step>, Vec<Option<u64>>),
    Timeout(Vec<(f64, f64, Vec<timeout::Trace>)>),
    Polls(f64, f64, Vec<timeout::Trace>, Vec<f64>),
    Cover(Vec<cover::Group>),
    Regression(Vec<Vec<u32>>, Vec<u32>, Vec<(u32, u32)>),
    Inbox(Box<serde_json::value::RawValue>),
    Continuity(Vec<continuity::Occurrence>),
    TurnContinuity(Vec<continuity::Occurrence>, Option<Vec<u64>>),
    AppendLog(usize, #[serde(borrow)] evidence::Entries<'a>),
    ReadLog(u64, u64, u64),
    AppendPrompts(usize, #[serde(borrow)] observations::Arrivals<'a>, #[serde(default)] Vec<Option<u32>>,
                  #[serde(default)] Vec<u32>),
    ReadPrompts(u64),
    Stream(#[serde(borrow)] observations::Close<'a>),
    TurnSurvey(Vec<observations::Row>),
    TurnTrace(String, Vec<observations::Row>, observations::Targets),
    PromptBaseline,
    PromptChanges(observations::Edits, bool),
    PromptSweep(Vec<observations::Edits>, Vec<(usize, bool)>),
    PromptSurvey,
    PromptOrigins(Vec<observations::Link>, Vec<(observations::Link, bool)>, bool),
    Turns(Vec<observations::Row>),
    Within(Vec<u32>),
    Isolated(Vec<u32>),
    Tradeoffs,
    Graph(Query),
    Project(Vec<u32>, Vec<u32>),
    Causes(Vec<u32>),
    Balance(u64, Option<(usize, usize)>),
    Ranges(u64),
    Review(resources::Resources),
    Sweep(Vec<resources::Resources>),
    Protect(usize, Vec<resources::Resources>),
    Select(Vec<u32>),
    Policies(Vec<budget::sweep::Proposal>),
    Progress(Vec<budget::sweep::Proposal>),
    Window(budget::sweep::window::Grid, u64, Vec<u32>),
    Stalls(Vec<(f64, Vec<budgets::Change>)>),
    Restrict(Vec<u32>, Vec<u32>),
}

#[derive(Deserialize)]
enum Query {
    Order,
    Impact(Vec<Output>, Vec<u32>, Vec<u32>),
    Impacts(u64, Vec<u32>, Vec<Output>, Vec<u32>, Vec<u32>, Vec<budget::sweep::Proposal>),
    Explain(Vec<u32>, Vec<u32>),
    Propagate(Vec<u32>, Vec<u32>),
    Required(Vec<u32>),
    Consumers(Vec<u32>, Vec<Vec<u32>>),
    Sweep(Vec<Vec<u32>>, Vec<Vec<u32>>),
    Routes(Vec<u32>, Vec<Vec<u32>>),
}

fn query(handle: u64, op: Operation<'_>) -> Result<Vec<u8>, Error> {
    // Release the registry before doing any work, including calling back.
    let table = REGISTRY.lock().map_err(|_| Error::TooLarge)?
        .tables.get(&handle).cloned().ok_or(Error::Unknown(0))?;
    let (graph, op) = match (table.as_ref(), op) {
        (Prepared::Handoff(slot), Operation::WriterRequest) => {
            let guard = slot.lock().map_err(|_| Error::Unknown(0))?;
            let attempt = guard.as_ref().ok_or(Error::Unknown(0))?;
            let bytes = attempt.encode();
            let record = std::str::from_utf8(&bytes).map_err(|_| Error::Unknown(0))?;
            return serde_json::to_vec(&(attempt.source(), attempt.previous(), attempt.requested(), record))
                .map_err(|_| Error::TooLarge);
        }
        (Prepared::Handoff(slot), Operation::WriterGranted(grant)) => {
            let attempt = slot.lock().map_err(|_| Error::Unknown(0))?.take().ok_or(Error::Unknown(0))?;
            return Ok(attempt.confirm(&grant).map_err(|_| Error::Unknown(0))?.encode());
        }
        (Prepared::Log(log), Operation::AppendLog(first, rows)) => {
            return evidence::append(log, first, rows).ok_or(Error::Unknown(0));
        }
        (Prepared::Log(log), Operation::ReadLog(count, since, mask)) => {
            let guard = log.lock().map_err(|_| Error::Unknown(0))?;
            return evidence::read(&guard, count, since, mask).ok_or(Error::Unknown(0));
        }
        (Prepared::Watch(watch), Operation::ReadLog(count, since, mask)) => {
            let guard = watch.lock().map_err(|_| Error::Unknown(0))?;
            return evidence::read(guard.log(), count, since, mask).ok_or(Error::Unknown(0));
        }
        (Prepared::Watch(watch), Operation::AppendPrompts(first, rows, keys, uncertain)) => {
            let arrivals = observations::arrivals(rows).ok_or(Error::Unknown(0))?;
            let result = watch.lock().map_err(|_| Error::Unknown(0))?
                .append_with_ambiguities(first, &arrivals, &keys, &uncertain);
            return serde_json::to_vec(&result).map_err(|_| Error::TooLarge);
        }
        (Prepared::Watch(watch), Operation::ReadPrompts(count)) => {
            let guard = watch.lock().map_err(|_| Error::Unknown(0))?;
            if guard.log().index().count() != count { return Err(Error::Unknown(0)); }
            return observations::summaries(&guard).ok_or(Error::TooLarge);
        }
        (Prepared::Prompts(forks), Operation::PromptBaseline) => {
            return observations::baseline(forks).ok_or(Error::TooLarge);
        }
        (Prepared::Prompts(forks), Operation::PromptChanges(edits, audit)) => {
            return observations::changes(forks, edits, audit).ok_or(Error::Unknown(0));
        }
        (Prepared::Prompts(forks), Operation::PromptSweep(choices, links)) if choices.len() <= 4096 => {
            return observations::sweep(forks, choices, links).ok_or(Error::Unknown(0));
        }
        (Prepared::Prompts(forks), Operation::PromptOrigins(sources, references, survey)) => {
            return observations::origins(forks, sources, references, survey).ok_or(Error::Unknown(0));
        }
        (Prepared::Prompts(forks), Operation::PromptSurvey) => {
            let lost = forks.survey().ok_or(Error::TooLarge)?;
            return serde_json::to_vec(&lost).map_err(|_| Error::TooLarge);
        }
        (Prepared::Copies(plan), Operation::Copies(path)) => {
            return plan.advance(path).ok_or(Error::Unknown(0));
        }
        (Prepared::Exchange(feed), Operation::Exchange(command)) => {
            return feed.apply(command).ok_or(Error::Unknown(0));
        }
        (Prepared::Capture(stream), Operation::Capture(op)) => return stream.apply(op).ok_or(Error::Unknown(0)),
        (Prepared::Evidence(index), Operation::CommonPrefix(peer)) => {
            let other = REGISTRY.lock().map_err(|_| Error::TooLarge)?
                .tables.get(&peer).cloned().ok_or(Error::Unknown(0))?;
            let Prepared::Evidence(other) = other.as_ref() else { return Err(Error::Unknown(0)) };
            return serde_json::to_vec(&index.common_prefix(other)).map_err(|_| Error::TooLarge);
        }
        (Prepared::Evidence(index), Operation::EvidenceSince(count, mask)) => {
            let update = index.since(count, mask).map_err(|_| Error::Unknown(0))?;
            return evidence::encode(index.root().map_err(|_| Error::Unknown(0))?, update)
                .ok_or(Error::Unknown(0));
        }
        (Prepared::Disclosure(view), Operation::AdvanceEvidence(cut, mask, proof)) => {
            let mut view = view.lock().map_err(|_| Error::Unknown(0))?;
            if view.root().count != cut { return Err(Error::Unknown(0)); }
            evidence::advance(&mut view, mask, proof).ok_or(Error::Unknown(0))?;
            return Ok(b"true".to_vec());
        }
        (Prepared::Disclosure(view), Operation::ReviseEvidence(proposal)) => {
            let view = view.lock().map_err(|_| Error::Unknown(0))?;
            return evidence::revise(&view, proposal).ok_or(Error::Unknown(0));
        }
        (Prepared::Disclosure(view), Operation::SelectAfter(proposal, mask, first)) => {
            let view = view.lock().map_err(|_| Error::Unknown(0))?;
            return evidence::select_after(&view, proposal, mask, first).ok_or(Error::Unknown(0));
        }
        (Prepared::Disclosure(view), Operation::HiddenBounds(masks)) => {
            let view = view.lock().map_err(|_| Error::Unknown(0))?;
            let bounds: Vec<_> = masks.into_iter().map(|mask| view.bounds(mask)).collect();
            return serde_json::to_vec(&bounds).map_err(|_| Error::TooLarge);
        }
        (Prepared::Disclosure(view), Operation::Evidence(mask, positions)) => {
            let view = view.lock().map_err(|_| Error::Unknown(0))?;
            return evidence::narrow(&view, mask, Some(&positions)).ok_or(Error::Unknown(0));
        }
        (Prepared::Disclosure(view), Operation::FirstEvidence(mask)) => {
            let view = view.lock().map_err(|_| Error::Unknown(0))?;
            return evidence::narrow(&view, mask, None).ok_or(Error::Unknown(0));
        }
        (Prepared::Evidence(index), Operation::Evidence(mask, positions)) => {
            return evidence::select(index, mask, Some(&positions)).ok_or(Error::Unknown(0));
        }
        (Prepared::Evidence(index), Operation::FirstEvidence(mask)) => {
            return evidence::select(index, mask, None).ok_or(Error::Unknown(0));
        }
        (Prepared::Inbox(review), Operation::Inbox(packet)) => {
            return review.check(&packet).ok_or(Error::Unknown(0));
        }
        (Prepared::Replica(driver), Operation::Replicate(command)) => {
            return driver.query(command).ok_or(Error::Unknown(0));
        }
        (Prepared::Follower(cursor), Operation::Follow(command)) => {
            return cursor.query(command).ok_or(Error::Unknown(0));
        }
        (Prepared::Replay(index), Operation::NextCall(program, replies)) => {
            return limits::next(index, program, replies).ok_or(Error::Unknown(0));
        }
        (Prepared::Limits(plan), Operation::Limits(op)) => {
            return limits::query(plan, op).ok_or(Error::Unknown(0));
        }
        (Prepared::Projection(view), Operation::Project(changes, gaps)) => {
            let mut study = view.lock().map_err(|_| Error::TooLarge)?;
            let answer = study.trial(changes, gaps)?;
            return budgets::encode_impact(answer).ok_or(Error::TooLarge);
        }
        (Prepared::Projection(view), Operation::Causes(selected)) => {
            let mut bytes = Vec::new();
            view.lock().map_err(|_| Error::TooLarge)?.consumers(&selected, |i, n| {
                push_pair(&mut bytes, i, n)
            })?;
            return Ok(bytes);
        }
        (Prepared::Scope(plan), Operation::Within(target)) => {
            let groups = plan.within(&target).map_err(|_| Error::TooLarge)?;
            return serde_json::to_vec(&groups).map_err(|_| Error::TooLarge);
        }
        (Prepared::Scope(plan), Operation::Isolated(parts)) => {
            let isolated = plan.isolated(&parts).map_err(|_| Error::TooLarge)?;
            return serde_json::to_vec(&isolated).map_err(|_| Error::TooLarge);
        }
        (Prepared::Scope(plan), Operation::Tradeoffs) => {
            let schedule = plan.tradeoffs().map_err(|_| Error::TooLarge)?;
            return serde_json::to_vec(&schedule).map_err(|_| Error::TooLarge);
        }
        (Prepared::Graph(graph), Operation::Graph(op)) => (graph, op),
        (Prepared::Ledger(accounts), Operation::Balance(limit, edit)) => {
            if edit.is_some_and(|(i, _)| i >= accounts.len()) { return Err(Error::Unknown(0)); }
            let mut prefixes = Vec::with_capacity(accounts.len());
            for (i, account) in accounts.iter().enumerate() {
                let changed = edit.filter(|&(j, _)| i == j).map(|(_, at)| at);
                match account.compare(limit, changed) {
                    Ok(prefix) => prefixes.push(prefix),
                    Err(ledger::Invalid::Unavailable) => return Ok(b"null".to_vec()),
                    Err(_) => return Err(Error::Unknown(0)),
                }
            }
            return serde_json::to_vec(&prefixes).map_err(|_| Error::TooLarge);
        }
        (Prepared::Ledger(accounts), Operation::Ranges(through)) => {
            let ranges = accounts.iter().map(|account| account.ranges(through)).collect::<Vec<_>>();
            return serde_json::to_vec(&ranges).map_err(|_| Error::TooLarge);
        }
        (Prepared::Rejected(issue), Operation::Reservations) => {
            return serde_json::to_vec(&Err::<(), _>(issue)).map_err(|_| Error::TooLarge);
        }
        (Prepared::Resources(_, Some(view)), Operation::Reservations) => {
            return serde_json::to_vec(&Ok::<_, ()>(view)).ok().filter(|bytes| bytes.len() <= 32 << 20)
                .ok_or(Error::TooLarge);
        }
        (Prepared::Resources(index, _), Operation::Review(cap)) => {
            let report = index.review(cap).map_err(|_| Error::TooLarge)?;
            return serde_json::to_vec(&report).map_err(|_| Error::TooLarge);
        }
        (Prepared::Resources(index, _), Operation::Protect(label, caps)) if caps.len() <= 4096 => {
            let result = index.protect(label, &caps).map_err(|_| Error::TooLarge)?;
            return serde_json::to_vec(&result).map_err(|_| Error::TooLarge);
        }
        (Prepared::Resources(index, _), Operation::Sweep(caps)) if caps.len() <= 4096 => {
            let results = index.sweep(&caps).map_err(|_| Error::TooLarge)?;
            return serde_json::to_vec(&results).map_err(|_| Error::TooLarge);
        }
        (Prepared::Forks(index), Operation::Restrict(groups, positions)) => {
            let delta = index.restrict(&groups, &positions).map_err(|_| Error::Unknown(0))?;
            return serde_json::to_vec(&delta).map_err(|_| Error::TooLarge);
        }
        (Prepared::Policies(index), Operation::Violations) => {
            return index.violations().ok_or(Error::TooLarge);
        }
        (Prepared::Policies(index), Operation::Decisions(edit)) => {
            return index.details(&edit).ok_or(Error::TooLarge);
        }
        (Prepared::Policies(index), Operation::Window(grid, protect, targets)) => {
            return index.window(grid, protect, &targets).ok_or(Error::TooLarge);
        }
        (Prepared::Policies(index), Operation::Progress(edits)) if edits.len() <= 4096 => {
            return index.progress(&edits).ok_or(Error::TooLarge);
        }
        (Prepared::Policies(index), Operation::Policies(edits)) if edits.len() <= 4096 => {
            return index.sweep(&edits).ok_or(Error::TooLarge);
        }
        (Prepared::Budget(index), Operation::Select(guards)) => {
            let selected = index.select(&guards).map_err(|_| Error::Unknown(0))?;
            return serde_json::to_vec(&selected).map_err(|_| Error::TooLarge);
        }
        _ => return Err(Error::Unknown(0)),
    };
    // Two hot result shapes use packed, little-endian words. Sparse pairs
    // are bounded even if every input reaches every output.
    let mut bytes = Vec::new();
    let mut pair = |node, output| push_pair(&mut bytes, node, output);
    match op {
        Query::Order => serde_json::to_vec(graph.order()),
        Query::Impact(outputs, changes, missing) => {
            return budgets::details(graph, &outputs, &changes, &missing).ok_or(Error::TooLarge);
        }
        Query::Impacts(peer, binding, outputs, changes, missing, edits) => {
            let other = REGISTRY.lock().map_err(|_| Error::TooLarge)?
                .tables.get(&peer).cloned().ok_or(Error::Unknown(0))?;
            let Prepared::Policies(index) = other.as_ref() else { return Err(Error::Unknown(0)) };
            if edits.len() > 4096 {
                return Err(Error::TooLarge);
            }
            return index.impacts(graph, &binding, &outputs, &changes, &missing, &edits).ok_or(Error::TooLarge);
        }
        Query::Propagate(first, second) => {
            let seeds = first.into_iter().map(|id| (id, 1))
                .chain(second.into_iter().map(|id| (id, 2))).collect::<Vec<_>>();
            return Ok(graph.propagate(&seeds)?.into_iter().flat_map(u16::to_le_bytes).collect());
        }
        Query::Explain(changes, marked) => {
            // Three little-endian IDs. u32::MAX is outside every graph.
            for cause in graph.explain(&changes, &marked)? {
                let row = match cause {
                    Some(c) => [c.source, c.via, c.first.unwrap_or(u32::MAX)],
                    None => [u32::MAX; 3],
                };
                bytes.extend(row.into_iter().flat_map(u32::to_le_bytes));
            }
            return Ok(bytes);
        }
        Query::Required(roots) => serde_json::to_vec(&graph.required(&roots)?),
        Query::Consumers(selected, outputs) => {
            graph.consumers(&outputs, &selected, &mut pair)?;
            return Ok(bytes);
        }
        Query::Sweep(changes, outputs) => {
            graph.sweep(&changes, &outputs, &mut pair)?;
            return Ok(bytes);
        }
        Query::Routes(sources, targets) => serde_json::to_vec(&graph.routes(&sources, &targets)?),
    }.map_err(|_| Error::TooLarge)
}

fn push_pair(bytes: &mut Vec<u8>, node: u32, output: u32) -> Result<(), Error> {
    if bytes.len() >= 32 * 1024 * 1024 {
        return Err(Error::TooLarge);
    }
    bytes.extend_from_slice(&node.to_le_bytes());
    bytes.extend_from_slice(&output.to_le_bytes());
    Ok(())
}

/// # Safety
/// Non-null inputs within MAX_TRANSFER must stay readable and immutable. The callback
/// must copy its argument before returning and may not unwind.
#[no_mangle]
pub unsafe extern "C" fn itl_query_v1(
    handle: u64, input: *const u8, size: usize, emit: Option<Emit>,
) -> bool {
    catch_unwind(|| {
        let Some(emit) = emit else { return false };
        let Some(bytes) = (unsafe { input_bytes(input, size) }) else { return false };
        let result = serde_json::from_slice(bytes).ok().and_then(|op| match op {
            Operation::RegisterWriter(header, initial) => {
                Some(Record::register(&header, &initial).ok()?.encode())
            }
            Operation::Occupancy(records) => {
                let result = resources::occupancy::project(&records, 2_000_000);
                serde_json::to_vec(&result).ok().filter(|bytes| bytes.len() <= 32 << 20)
            }
            Operation::Revisions(pair) => transfer::compare(pair),
            Operation::CompareCalls(pair) => limits::compare(pair),
            Operation::CompareColumns(columns) => limits::columns(columns),
            Operation::VerifyBoundary(pos, left, right) => {
                serde_json::to_vec(&evidence::boundary(pos, left, right)?).ok()
            }
            Operation::VerifyEvidence(proof) => serde_json::to_vec(&evidence::verify(proof, None)?).ok(),
            Operation::VerifyFirst(mask, proof) => serde_json::to_vec(&evidence::verify(proof, Some(mask))?).ok(),
            Operation::Bindings(expected, observed) => serde_json::to_vec(&bindings::check(&expected, &observed)).ok(),
            Operation::Baseline(rows, uses) => {
                serde_json::to_vec(&precedence::baseline::project(&rows, &uses).ok()?).ok()
            }
            Operation::Resolve(records, requests) => {
                serde_json::to_vec(&precedence::resolve(&records, &requests).ok()?).ok()
            }
            Operation::Handoffs(sources, uses) => {
                serde_json::to_vec(&precedence::handoffs::check(&sources, &uses).ok()?).ok()
            }
            Operation::Gates(steps) => {
                use itl_engine::{At, Rule};
                let mut state = precedence::State::default();
                let mut results = Vec::with_capacity(steps.len());
                for (offset, step) in steps.iter().enumerate() {
                    let at = At { run: 0, offset: offset as u64 };
                    results.push(precedence::Gate.transition(&mut state, at, step, &mut Vec::new()));
                }
                serde_json::to_vec(&results).ok()
            }
            Operation::Losses(steps, labels, parents, bases, scenarios) => {
                let summaries = precedence::rollout::losses(&steps, &labels, &parents, &bases, &scenarios)?;
                serde_json::to_vec(&summaries).ok()
            }
            Operation::Cutovers(steps, labels, dated, cuts) => {
                let summaries = precedence::rollout::cutovers(&steps, &labels, dated, &cuts)?;
                serde_json::to_vec(&summaries).ok()
            }
            Operation::CausalRanges(first, last, steps, weights) => {
                use causal::Outcome::*;
                if weights.len() != steps.len() {
                    return None;
                }
                let result = causal::survey(&steps, first, last, |i, outcome| {
                    weights[i][match outcome { Same => 0, Changed => 1, Dependent => 2 }]
                }).ok()?;
                let rows: Vec<_> = result.iter().map(|r| (r.first, r.last, r.earliest, r.totals)).collect();
                serde_json::to_vec(&rows).ok()
            }
            Operation::Causal(start, end, saved, steps, bounds) => {
                let prefix = causal::State::restore(start, saved).ok()?;
                if bounds.len() > 64 {
                    return None;
                }
                let mut results = Vec::with_capacity(bounds.len());
                for bound in bounds {
                    let mut state = prefix.clone();
                    let decisions = causal::Review { bound }.replay(&mut state, end, &steps).ok()?;
                    results.push((decisions, state));
                }
                serde_json::to_vec(&results).ok()
            }
            Operation::Stalls(rows) => budgets::decisions(rows),
            Operation::Polls(ceiling, window, traces, polls) => {
                let result = timeout::Timeline::verify(polls, ceiling, window, &traces).map(|(_, arms)| {
                    arms.into_iter().map(|arm| (arm.stopped, arm.overran)).collect::<Vec<_>>()
                });
                serde_json::to_vec(&result).ok()
            }
            Operation::Timeout(histories) => {
                let results: Vec<_> = histories.into_iter().map(|(ceiling, window, traces)| {
                    timeout::shared(&traces, ceiling, window).map(|arms| {
                        arms.into_iter().map(|arm| (arm.stopped, arm.overran)).collect::<Vec<_>>()
                    })
                }).collect();
                serde_json::to_vec(&results).ok()
            }
            Operation::Regression(groups, required, events) => {
                serde_json::to_vec(&cover::regression(groups, &required, &events)?).ok()
            }
            Operation::Cover(groups) => serde_json::to_vec(&cover::minimum(groups)).ok(),
            Operation::Failures(selection, focus, seed, runs, every, pin) => {
                selection.simulate(focus, seed, runs, every, pin.as_deref())
            }
            Operation::Continuity(rows) => serde_json::to_vec(&continuity::gaps(&rows)).ok(),
            Operation::TurnContinuity(rows, offsets) => {
                let policy = continuity::Starts::RetryUnbound;
                serde_json::to_vec(&policy.gaps(&rows, offsets.as_deref())).ok()
            }
            Operation::Stream(close) => observations::assess(close),
            Operation::TurnSurvey(rows) => observations::survey(rows),
            Operation::TurnTrace(pin, rows, edit) => observations::trace(pin, rows, edit),
            Operation::Turns(rows) => observations::turns(rows),
            _ => query(handle, op).ok(),
        });
        result.is_some_and(|data| send(emit, &data))
    }).unwrap_or(false)
}

/// Borrow a packet or a complete stream without copying it into a second
/// bridge request. The caller must still authenticate each frame.
/// On failure a series operation can emit a UTF-8 diagnostic instead
/// of a result. Always check the return value before using the bytes.
///
/// # Safety
/// Non-null inputs within MAX_TRANSFER must stay readable and immutable. The
/// callback must copy its argument before returning and may not unwind.
#[no_mangle]
pub unsafe extern "C" fn itl_read_v1(
    line: *const u8, len: usize, op: *const u8, size: usize, emit: Option<Emit>,
) -> bool {
    catch_unwind(|| {
        let emit = emit?;
        let line = unsafe { input_bytes(line, len) }?;
        let op = unsafe { input_bytes(op, size) }?;
        #[derive(Deserialize)]
        enum Read<'a> {
            Stream(Option<&'a str>),
            Groups,
            Basis,
            Series(series::Read),
            Witness(u64, Option<&'a str>),
            Delivery(u64, replica::Read),
        }
        let data = match serde_json::from_slice(op).ok()? {
            Read::Stream(resume) => observations::project(line, resume),
            Read::Groups => observations::groups(line),
            Read::Series(command) => match series::read(line, command) {
                Ok(data) => Some(data),
                Err(reason) => {
                    send(emit, reason.as_bytes());
                    None
                }
            },
            Read::Basis => observations::basis(line),
            Read::Witness(next, prior) => record::witness(line, next, prior),
            Read::Delivery(handle, command) => {
                let table = REGISTRY.lock().ok()?.tables.get(&handle)?.clone();
                let Prepared::Replica(driver) = table.as_ref() else { return None };
                driver.read(line, command)
            }
        }?;
        send(emit, &data).then_some(())
    }).ok().flatten().is_some()
}

/// Validate that a pinned fragment is one complete object before embedding
/// it. Skip the possibly large event inventory without allocating a tree.
/// The ordinary reader still decodes the full signed document and checks
/// canonical bytes, schema, signatures and internal commitments.
///
/// # Safety
/// Non-null inputs within MAX_TRANSFER must stay readable and immutable. The callback must
/// copy its argument before returning and may not unwind.
#[no_mangle]
pub unsafe extern "C" fn itl_header_v1(input: *const u8, size: usize, emit: Option<Emit>) -> bool {
    #[derive(Deserialize, serde::Serialize)]
    struct Header<'a> {
        schema: Option<&'a str>,
        revision: Option<&'a str>,
    }

    catch_unwind(|| {
        let emit = emit?;
        let bytes = unsafe { input_bytes(input, size) }?;
        if !bytes.starts_with(b"{") || !bytes.ends_with(b"}") {
            return None;
        }
        let header: Header = serde_json::from_str(std::str::from_utf8(bytes).ok()?).ok()?;
        let result = serde_json::to_vec(&header).ok()?;
        send(emit, &result).then_some(())
    }).ok().flatten().is_some()
}

// This crate enables serde_json's raw_value feature. A raw fragment can
// contain LF even when the serializer and deserializer agree byte for byte.
#[test]
fn multiline_fragments_cannot_obtain_a_snapshot_pin_or_input_receipt() {
    use itl_engine::{journal::{recover, Identity, Journal, Store}, At, Event, Rule};
    use serde_json::value::RawValue;

    #[derive(serde::Serialize, Deserialize)]
    #[serde(transparent)]
    struct Raw(Box<RawValue>);
    impl Default for Raw {
        fn default() -> Self {
            Self(RawValue::from_string("{\"x\":\n1}".into()).unwrap())
        }
    }
    impl PartialEq for Raw {
        fn eq(&self, other: &Self) -> bool { self.0.get() == other.0.get() }
    }

    #[derive(serde::Serialize)]
    struct Ignore;
    impl Rule for Ignore {
        type Input = Raw;
        type State = Raw;
        type Effect = ();
        type Decision = ();

        fn transition(&self, _: &mut Raw, _: At, _: &Raw, _: &mut Vec<()>) {}
    }
    struct Log<'a>(&'a mut Vec<u8>);
    impl Store for Log<'_> {
        fn persist(&mut self, frame: &[u8]) -> std::io::Result<()> {
            self.0.extend_from_slice(frame);
            Ok(())
        }
    }

    let mut bytes = Vec::new();
    let id = Identity { stream: "raw", revision: "test", slots: 1 };
    let writer = Journal::create(Log(&mut bytes), id, Ignore).unwrap();
    let head = writer.head().clone();
    assert!(writer.snapshot(Vec::new()).is_err());
    assert!(writer.commit(0, &[Event { run: 0, input: Raw::default() }]).is_err());
    recover(&bytes[..], id, Ignore, Some(&head)).unwrap();

    // Outcomes are checked by byte comparison on recovery. The same raw
    // fragment on both sides would otherwise look like a valid record.
    #[derive(serde::Serialize)]
    struct Emit(Option<Raw>);
    impl Rule for Emit {
        type Input = u8;
        type State = Option<Raw>;
        type Effect = Raw;
        type Decision = Option<Raw>;

        fn transition(&self, state: &mut Option<Raw>, _: At, n: &u8, effects: &mut Vec<Raw>) -> Option<Raw> {
            match n {
                0 => return Some(Raw::default()),
                1 => effects.push(Raw::default()),
                _ => *state = Some(Raw::default()),
            }
            None
        }
    }
    let mut bytes = Vec::new();
    assert!(Journal::create(Log(&mut bytes), id, Emit(Some(Raw::default()))).is_err());
    assert!(bytes.is_empty());
    for input in 0..3 {
        let mut bytes = Vec::new();
        let writer = Journal::create(Log(&mut bytes), id, Emit(None)).unwrap();
        let head = writer.head().clone();
        assert!(writer.commit(0, &[Event { run: 0, input }]).is_err());
        recover(&bytes[..], id, Emit(None), Some(&head)).unwrap();
    }
}

#[test]
fn adapter_rejects_missing_or_unrepresentable_transfers_before_borrowing() {
    use std::sync::atomic::{AtomicUsize, Ordering};
    static CALLS: AtomicUsize = AtomicUsize::new(0);
    extern "C" fn count(_: *const u8, _: usize) {
        CALLS.fetch_add(1, Ordering::Relaxed);
    }
    let raw = b"{}";
    let valid = raw.as_ptr();
    // SAFETY: Only the valid 2-byte argument meets the non-null and
    // in-range preconditions. Both of those bytes stay live for every call.
    unsafe {
        for (ptr, size) in [(std::ptr::null(), 0), (std::ptr::null(), 2), (valid, MAX_TRANSFER + 1)] {
            assert_eq!(itl_prepare_v1(ptr, size), 0);
            assert!(!itl_query_v1(0, ptr, size, Some(count)));
            assert!(!itl_header_v1(ptr, size, Some(count)));
            assert!(!itl_read_v1(ptr, size, valid, 2, Some(count)));
            assert!(!itl_read_v1(valid, 2, ptr, size, Some(count)));
        }
        assert!(!itl_header_v1(valid, 2, None));
        assert!(!itl_query_v1(0, valid, 2, None));
        assert!(!itl_read_v1(valid, 2, valid, 2, None));
        assert_eq!(CALLS.load(Ordering::Relaxed), 0);
        assert!(itl_header_v1(valid, 2, Some(count)));
        assert_eq!(CALLS.load(Ordering::Relaxed), 1);
    }
}
