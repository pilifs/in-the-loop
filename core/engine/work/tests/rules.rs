//! What the rules promise beyond the writer's ledger: events that hold only
//! declared facts, safe repeats, pauses, recorded time and refusal of a history
//! that could not have happened.
use itl_work::{FORMAT, Draft, Entry, Failed, Fault, Filter, Input, Memory, Names, Plain, Question, Reason, Request, Shown, State};
use serde_json::{json, Value};
use std::{convert::Infallible, rc::Rc};

struct Journal(Draft<Memory>, u64);

type Answer = Result<Value, Fault<Infallible>>;

impl Journal {
    /// Two kinds of events from outside, which can name a run.
    fn new() -> Self {
        let mut journal = Self(Draft::new(Memory), 0);
        let kind = |kind: &str| declare(kind, 1, "input", json!({"optional": {"run": "name"}, "keys": {"run": "run"}}));
        journal.send("kinds", 0, json!([kind("K"), kind("L")])).unwrap();
        journal
    }

    /// Send one request, and report its first reply.
    fn send(&mut self, id: &str, now: u64, changes: Value) -> Answer { self.all(id, now, changes).map(|replies| replies[0].clone()) }

    /// Send one request, and report every reply.
    fn all(&mut self, id: &str, now: u64, changes: Value) -> Answer {
        let request: Request = serde_json::from_value(json!({"id": id, "by": SOMEBODY(), "changes": changes})).unwrap();
        // Another program that gets the text decides about the same thing.
        let other: Request = serde_json::from_str(&request.text()).unwrap();
        assert_eq!((format!("{other:?}"), other.digest()), (format!("{request:?}"), request.digest()));
        let decision = self.0.decide(&request, "head", now).map_err(|Failed { fault, .. }| fault)?;
        if let Some(entry) = decision.entry {
            self.0.enter(self.1, &entry).unwrap();
            self.0.keep(self.1, Rc::new(entry));
            self.1 += 1;
        }
        Ok(serde_json::to_value(&decision.replies).unwrap())
    }

    fn state(&self) -> State { self.0.show("e").unwrap().unwrap().consumers[0].state }
}

#[allow(non_snake_case)]
fn SOMEBODY() -> Value { json!({"kind": "unknown"}) }

fn merged(mut ask: Value, more: Value) -> Value {
    ask.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
    ask
}

fn declare(kind: &str, version: u32, role: &str, more: Value) -> Value {
    json!({"declare": merged(json!({"kind": kind, "version": version, "role": role}), more)})
}

fn event(id: &str, more: Value) -> Value {
    merged(json!({"id": id, "kind": "K", "version": 1, "item": "i", "actor": SOMEBODY(), "inputs": [], "consumers": ["c"]}), more)
}

fn record(id: &str, more: Value) -> Value { json!({"record": event(id, more)}) }

fn claim(seconds: u64) -> Value { json!([{"claim": {"consumer": "c", "seconds": seconds}}]) }

fn settle(claim: &str, outcome: &str) -> Value {
    json!([{"settle": {"consumer": "c", "event": "e", "claim": claim, "outcome": outcome}}])
}

macro_rules! refused { ($answer:expr, $reason:ident) => {
    assert!(matches!($answer, Err(Fault::Refused(Reason::$reason, _))), "expected {}", stringify!($reason))
} }

/// Another version of itl may write the same types in another form.
#[test]
fn a_declaration_in_another_form_is_the_same() {
    let mut draft = Draft::new(Memory);
    let old = entry("choices", 0, json!([{"declared": {"kind": "Status", "version": 1, "role": "input", "facts": {"status": ["y", "n"]}}}]));
    draft.enter(0, &old).unwrap();
    draft.keep(0, Rc::new(old));
    let mut j = Journal(draft, 1);
    let choices = |words| json!([declare("Status", 1, "input", json!({"facts": {"status": words}}))]);
    assert_eq!(j.send("same", 1, choices(json!(["n", "y"]))).unwrap()["changed"], false);
    assert!(matches!(j.send("other", 1, choices(json!(["n", "x"]))), Err(Fault::Conflict(_))));
}

#[test]
fn a_repeated_request_acts_once() {
    let mut j = Journal::new();
    j.send("r1", 1000, json!([record("e", json!({}))])).unwrap();
    let first = j.send("r2", 1000, claim(10)).unwrap();
    // The worker never saw the reply. Asking again returns the same work.
    let mut again = j.send("r2", 5000, claim(10)).unwrap();
    assert_eq!(first["work"][0]["event"]["id"], "e");
    assert_eq!(again, first);
    assert_eq!(j.1, 3);
    assert!(matches!(j.send("r2", 5000, claim(11)), Err(Fault::Conflict(_))));
    // Once the time has run out, the old claim holds nothing. It was still recorded.
    assert_eq!(j.send("r2", 11_000, claim(10)).unwrap(), json!({"changed": true, "claim": "r2", "until": 0, "work": []}));
    again = j.send("r3", 11_000, claim(10)).unwrap();
    assert_eq!(again["work"][0]["try"], 2);
    refused!(j.send("r4", 11_000, settle("r2", "done")), LeaseLost);
    assert_eq!(j.send("r5", 11_000, settle("r3", "done")).unwrap(), json!({"changed": true}));
    // The same words under another ID change nothing. Different words are refused.
    assert_eq!(j.send("r6", 11_000, settle("r3", "done")).unwrap(), json!({"changed": false}));
    refused!(j.send("r7", 11_000, settle("r3", "retry")), LeaseLost);
}

#[test]
fn sharing_a_sync_preserves_work_heads_and_replayed_claims() -> std::io::Result<()> {
    use itl_engine::{journal::{history, simulation, Journal as Writer}, Event};
    use itl_work::{Entries, Json, Rows};

    // The first empty claim reserves no ID. A recorded one keeps its head
    // on retry, even when the work has passed to somebody else.
    let mut live = Journal::new();
    assert_eq!(live.send("first", 0, claim(10)).unwrap()["changed"], false);
    live.send("add", 1000, json!([record("e", json!({}))])).unwrap();
    let taken = live.send("first", 1000, claim(10)).unwrap();
    assert_eq!(taken["until"], 11_000);
    assert_eq!(live.send("first", 10_999, claim(10)).unwrap(), taken);
    assert_eq!(live.send("next", 11_000, claim(10)).unwrap()["work"][0]["try"], 2);
    assert_eq!(live.1, 4);

    let id = Entries::identity("grouped-work");
    let new = || Writer::create(simulation::Memory::default(), id, Entries);
    let mut serial = new()?;
    let mut heads = Vec::new();
    let mut events = Vec::new();
    for at in 0..live.1 {
        let input = Json::of(live.0.entry(at).unwrap().as_ref());
        events.push([Event { run: 0, input }]);
        serial = serial.commit(at, events.last().unwrap())?.0;
        heads.push(serial.head().clone());
    }
    let groups: Vec<_> = events.iter().map(|e| e.as_slice()).collect();
    let (shared, receipts) = new()?.commit_groups(0, &groups, |_, _| Ok(()))?;
    assert_eq!(shared.bytes(), serial.bytes());
    assert!(receipts.iter().map(|r| r.head()).eq(&heads));

    let saved = history(shared.bytes(), id, Entries, serial.head())?;
    let mut replay = Draft::new(Memory);
    for (group, receipt) in saved.groups() {
        let [event] = group else { panic!("expected one entry per work request") };
        let at = receipt.head().next - 1;
        let entry = serde_json::from_str(event.input.text())?;
        replay.enter(at, &entry).unwrap();
        replay.keep(at, Rc::new(entry));
    }
    assert_eq!(replay.changed(), live.0.changed());
    let retry = serde_json::from_value(json!({"id": "first", "by": SOMEBODY(), "changes": claim(10)})).unwrap();
    let answer = replay.decide(&retry, &shared.head().sha256, 11_000).unwrap();
    assert!(answer.entry.is_none());
    assert_eq!(receipts[answer.repeated.unwrap() as usize].head(), &heads[2]);
    assert_eq!(serde_json::to_value(&answer.replies).unwrap()[0]["work"], json!([]));
    Ok(())
}

#[test]
fn a_repeat_is_never_refused_even_if_nothing_is_left_of_its_work() {
    let mut j = Journal::new();
    j.send("r1", 0, json!([record("e", json!({})), record("late", json!({}))])).unwrap();
    j.send("k", 0, claim(600)).unwrap();
    let renew = json!({"renew": {"consumer": "c", "claim": "k", "seconds": 600}});
    let why = record("why", json!({"consumers": [], "inputs": ["e"]}));
    let note = json!({"settle": {"consumer": "c", "event": "e", "claim": "k", "outcome": "blocked", "note": "why"}});
    // A worker that keeps its claim, says why it failed and settles, all at once.
    let steps = json!([renew, why, note]);
    let first = j.all("steps", 1, steps.clone()).unwrap();
    assert_eq!(first[0]["events"], json!(["e"]));
    let again = j.all("steps", 2, steps).unwrap();
    assert_eq!(again, json!([{"changed": true, "events": [], "until": 0}, first[1], first[2]]));
    // Or claims and finishes in one step, or loses a claim that came with an event.
    let take = json!({"claim": {"consumer": "c", "seconds": 5, "event": "late"}});
    let both = json!([take, {"settle": {"consumer": "c", "event": "late", "claim": "once", "outcome": "retry"}}]);
    let first = j.all("once", 3, both.clone()).unwrap();
    assert_eq!(j.all("once", 4, both).unwrap(), json!([{"changed": true, "claim": "once", "until": 0, "work": []}, first[1]]));
    let with = json!([record("new", json!({"consumers": []})), take]);
    let first = j.all("with", 5, with.clone()).unwrap();
    assert_eq!(j.all("with", 9000, with).unwrap(), json!([first[0], {"changed": true, "claim": "with", "until": 0, "work": []}]));
    // A new request about a claim that holds nothing is refused, since it has nothing to record.
    refused!(j.send("other", 9000, json!([renew])), LeaseLost);
}

#[test]
fn grouped_claims_use_the_first_due_event_and_renew_each_match_once() {
    for group in ["kind", "item", "run"] {
        let mut j = Journal::new();
        let event = |id, kind, item, run, after| record(id, json!({
            "kind": kind, "item": item, "data": {"run": run}, "consumers": [{"name": "c", "after": after}],
        }));
        j.send("r1", 0, json!([
            event("later", "K", "i", "x", 10),
            event("first", "K", "i", "x", 0),
            event("kind", "K", "j", "y", 0),
            event("item", "L", "i", "y", 0),
            event("run", "L", "j", "x", 0),
            event("last", "K", "i", "x", 0),
        ])).unwrap();
        let ask = json!([{"claim": {"consumer": "c", "seconds": 5, "group": group}}]);
        let taken = j.send("r2", 0, ask).unwrap();
        let ids: Vec<_> = taken["work"].as_array().unwrap().iter().map(|w| &w["event"]["id"]).collect();
        assert_eq!(ids, ["first", group, "last"]);
        let renew = |events: Value| json!([{"renew": {"consumer": "c", "events": events, "claim": "r2", "seconds": 9}}]);
        let some = renew(json!(["last", "first", "last"]));
        assert_eq!(j.send("r3", 1, some.clone()).unwrap(), json!({"changed": true, "events": ["last", "first"], "until": 9001}));
        // Without a list, all that the claim still holds. A group can be larger than any list.
        assert_eq!(j.send("r4", 6000, renew(json!([]))).unwrap()["events"], json!(["first", "last"]));
        // Whoever repeats a renewal learns what the claim holds now, not what it held then.
        let settle = json!([{"settle": {"consumer": "c", "event": "first", "claim": "r2", "outcome": "done"}}]);
        j.send("r5", 6000, settle).unwrap();
        assert_eq!(j.send("r3", 6000, some.clone()).unwrap()["events"], json!(["last"]));
        assert_eq!(j.send("r3", 15_000, some).unwrap(), json!({"changed": true, "events": [], "until": 0}));
    }
}

#[test]
fn a_whole_claim_can_be_renewed_in_the_request_that_took_it() {
    let mut j = Journal::new();
    j.send("r1", 0, json!([record("a", json!({})), record("b", json!({}))])).unwrap();
    let changes = json!([
        {"claim": {"consumer": "c", "seconds": 2}},
        {"claim": {"consumer": "c", "seconds": 2}},
        {"renew": {"consumer": "c", "claim": "r2", "seconds": 9}},
    ]);
    j.send("r2", 0, changes.clone()).unwrap();
    assert_eq!(j.send("r2", 5000, changes).unwrap()["until"], 9000);
    assert_eq!(j.send("r3", 5000, claim(1)).unwrap()["work"], json!([]));
    assert_eq!(j.send("r4", 9000, claim(1)).unwrap()["work"][0]["event"]["id"], "a");
}

#[test]
fn a_clock_set_back_neither_extends_nor_revives_a_claim() {
    let mut j = Journal::new();
    j.send("r1", 1000, json!([record("e", json!({}))])).unwrap();
    j.send("r2", 1000, claim(10)).unwrap();
    j.send("r3", 12_000, json!([record("other", json!({"consumers": []}))])).unwrap();
    assert_eq!(j.send("r2", 2000, claim(10)).unwrap()["work"], json!([]));
    refused!(j.send("r4", 2000, settle("r2", "done")), LeaseLost);
    assert_eq!(j.send("r5", 2000, claim(10)).unwrap()["until"], 22_000);
    // One wrong time in the far future does not stop later claims from running out.
    let future = 4_000_000_000_000;
    j.send("r6", future, json!([record("f", json!({}))])).unwrap();
    assert_eq!(j.send("r7", 30_000, claim(10)).unwrap()["until"], 40_000);
    assert_eq!(j.send("r8", 40_000, claim(10)).unwrap()["work"][0]["try"], 4);
}

#[test]
fn work_claimed_before_a_pause_cannot_finish_after_it() {
    let mut j = Journal::new();
    j.send("r1", 0, json!([record("e", json!({}))])).unwrap();
    j.send("r2", 0, claim(100)).unwrap();
    assert_eq!(j.send("r3", 0, json!([{"pause": {}}])).unwrap(), json!({"changed": true, "paused": true, "generation": 1}));
    assert_eq!(j.send("r4", 0, json!([{"pause": {}}])).unwrap()["changed"], false);
    refused!(j.send("r5", 0, claim(1)), Paused);
    refused!(j.send("r6", 0, settle("r2", "done")), Paused);
    j.send("r7", 0, json!([{"activate": {}}])).unwrap();
    refused!(j.send("r8", 0, settle("r2", "done")), Paused);
    j.send("r9", 0, settle("r2", "retry")).unwrap();
    j.send("r10", 0, claim(1)).unwrap();
    j.send("r11", 0, settle("r10", "done")).unwrap();
    assert_eq!(j.state(), State::Done);
}

#[test]
fn a_request_can_depend_on_what_its_caller_read() {
    let mut j = Journal::new();
    let ask = |expect: &str| serde_json::from_value::<Request>(
        json!({"id": "r", "by": SOMEBODY(), "expect": expect, "changes": [{"pause": {}}]})).unwrap();
    assert!(j.0.decide(&ask("head"), "head", 0).is_ok());
    assert!(matches!(j.0.decide(&ask("older"), "head", 0), Err(Failed { change: None, fault: Fault::Refused(Reason::HeadMoved, _) })));
    let put = |expect: u64, value: u64| json!([{"put": {"name": "cursor", "value": value, "expect": expect}}]);
    assert_eq!(j.send("r1", 0, put(0, 7)).unwrap()["generation"], 1);
    assert_eq!(j.send("r2", 0, put(0, 7)).unwrap(), json!({"changed": false, "name": "cursor", "generation": 1}));
    refused!(j.send("r3", 0, put(0, 8)), GenerationMoved);
    assert_eq!(j.send("r4", 0, put(1, 8)).unwrap()["generation"], 2);
    // Whoever repeats a step reads again first. What they expect or check then is not what makes it the same step.
    let step = |expect: &str, checks: &[u64]| {
        let mut changes: Vec<_> = checks.iter().map(|generation| json!({"check": {"name": "cursor", "generation": generation}})).collect();
        changes.extend([record("step", json!({})), json!({"claim": {"consumer": "c", "seconds": 9}})]);
        serde_json::from_value::<Request>(json!({"id": "step", "by": SOMEBODY(), "expect": expect, "changes": changes})).unwrap()
    };
    let first = j.0.decide(&step("head", &[2]), "head", 0).unwrap();
    let entry = first.entry.unwrap();
    // A check leaves nothing behind.
    assert_eq!(entry.changes.len(), 2);
    j.0.enter(j.1, &entry).unwrap();
    j.0.keep(j.1, Rc::new(entry));
    j.1 += 1;
    for (expect, checks) in [("later", vec![9]), ("later", vec![]), ("head", vec![1, 2, 3])] {
        let again = j.0.decide(&step(expect, &checks), "head", 0).unwrap();
        let replies = serde_json::to_value(&again.replies).unwrap();
        assert!(again.repeated.is_some() && replies[checks.len()]["event"] == "step" && replies[checks.len() + 1]["work"][0]["event"]["id"] == "step", "{replies}");
        assert!(replies.as_array().unwrap()[..checks.len()].iter().all(|reply| *reply == json!({"changed": false})));
    }
    // Whoever repeats the first one is not told of a value that they never read.
    assert_eq!(j.send("r1", 0, put(0, 7)).unwrap(), json!({"changed": true, "name": "cursor", "generation": 1}));
    assert_eq!(j.0.named("cursor").unwrap(), (2, Plain::Number(8)));
    for (n, value) in [json!(null), json!(true), json!("a/b"), json!(-3)].into_iter().enumerate() {
        j.send(&format!("p{n}"), 0, json!([{"put": {"name": "v", "value": value, "expect": n}}])).unwrap();
        assert_eq!(serde_json::to_value(j.0.named("v").unwrap().1).unwrap(), value);
    }
    for value in [json!("two words"), json!(1.5), json!([]), json!({"any": "text"})] {
        assert!(matches!(j.send("p", 0, json!([{"put": {"name": "v", "value": value, "expect": 4}}])), Err(Fault::Invalid(_))), "{value}");
    }
}

#[test]
fn a_check_holds_until_the_one_thing_it_names_moves() {
    let mut journal = Journal::new();
    let run = json!({"data": {"run": "r"}});
    journal.send("a", 0, json!([record("e", run.clone()), {"issue": event("c", json!({"consumers": []}))}, {"put": {"name": "n", "value": 1, "expect": 0}}])).unwrap();
    let checks = [
        json!({"item": "i", "generation": 1}), json!({"name": "n", "generation": 1}), json!({"command": "c", "state": ["recorded", "asked"]}),
        json!({"event": "e", "consumer": "c", "state": ["pending"]}), json!({"event": "e", "consumer": "c", "state": ["pending", "retry"], "try": 0}),
        json!({"keys": {"run": "r", "kind": "K"}, "after": 1}), json!({"item": "never", "generation": 0}), json!({"keys": {"run": "never"}, "after": 0}),
    ];
    let all: Vec<_> = checks.iter().map(|check| json!({"check": check})).collect();
    let entries = journal.1;
    assert_eq!(journal.send("checked", 0, json!(all)).unwrap(), json!({"changed": false}));
    assert_eq!(journal.1, entries, "a check alone records nothing");
    // Work for others does not stop a decision. What it rests on does.
    for (id, change) in [("o1", record("other", json!({"item": "j", "data": {"run": "s"}}))), ("o2", json!({"put": {"name": "m", "value": 1, "expect": 0}})),
                         ("o3", json!({"claim": {"consumer": "c", "seconds": 9, "event": "other"}}))] {
        journal.send(id, 0, json!([change])).unwrap();
        journal.send(&format!("after {id}").replace(' ', "-"), 0, json!([all.clone(), vec![record(id, json!({"item": "k", "consumers": []}))]].concat())).unwrap();
    }
    let moves = [
        json!({"issue": event("d", json!({"consumers": []}))}), json!({"put": {"name": "n", "value": 1, "expect": 1}}),
        json!({"answer": {"command": "c", "state": "completed"}}), json!({"claim": {"consumer": "c", "seconds": 9, "event": "e"}}),
        json!({"claim": {"consumer": "c", "seconds": 9, "event": "e"}}), record("new", run),
    ];
    for (i, moved) in moves.iter().enumerate() {
        // Seen within one request, which then changes nothing at all.
        let entries = journal.1;
        let answer = journal.send(&format!("m{i}"), 0, json!([moved, {"check": checks[i]}]));
        match i {
            0 | 1 => refused!(answer, GenerationMoved),
            5 => refused!(answer, NewerEvent),
            _ => refused!(answer, StateMoved),
        }
        assert_eq!(journal.1, entries);
    }
    // The state alone cannot tell that somebody tried in between.
    journal.send("k", 0, json!([{"claim": {"consumer": "c", "seconds": 9, "event": "e"}}])).unwrap();
    journal.send("s", 0, settle("k", "retry")).unwrap();
    refused!(journal.send("x", 0, json!([{"check": checks[4]}])), StateMoved);
    journal.send("y", 0, json!([{"check": {"event": "e", "consumer": "c", "state": ["retry"], "try": 1}}])).unwrap();
    // The names in a refusal must be usable as they were supplied.
    journal.send("upper", 0, json!([record("EventA", json!({"consumers":["WorkerB"]}))])).unwrap();
    let wrong = json!([{"check":{"event":"EventA","consumer":"WorkerB","state":["done"]}}]);
    assert!(matches!(journal.send("wrong", 0, wrong), Err(Fault::Refused(Reason::StateMoved, why))
        if why.contains("EventA is pending for WorkerB")));
    // Done once, a request is not checked again.
    let last = json!([{"check": checks[1]}, record("z", json!({}))]);
    journal.send("last", 0, last.clone()).unwrap();
    journal.send("moved", 0, json!([moves[1]])).unwrap();
    assert_eq!(journal.send("last", 0, last).unwrap(), json!({"changed": false}));
    // What no event can ever match would hold for ever, and look like an answer in a list.
    let typed = json!({"optional": {"commit": "git", "n": "number", "state": ["on", "off"], "of": "event"},
        "keys": {"commit": "commit", "n": "n", "state": "state", "of": "of"}});
    journal.send("typed", 0, json!([declare("Typed", 1, "input", typed)])).unwrap();
    let whole = "0a".repeat(20);
    for keys in [json!({"commit": whole}), json!({"n": "-5"}), json!({"state": "on"}), json!({"of": "x"}), json!({"kind": "Typed", "commit": whole}), json!({"input": "x", "actor": "y"})] {
        assert!(journal.send("fine", 0, json!([{"check": {"keys": keys, "after": 0}}])).is_ok(), "{keys}");
    }
    let list = |journal: &Journal, keys: &Value, after: u64| journal.0.list(&Filter { keys: serde_json::from_value(keys.clone()).unwrap(), after, ..Filter::default() });
    for keys in [json!({"rum": "r"}), json!({"kind": "k", "run": "r"}), json!({"kind": "Typed", "run": "r"}), json!({"kind": "K", "commit": whole})] {
        refused!(journal.send("typo", 0, json!([{"check": {"keys": keys, "after": 0}}])), Undeclared);
        refused!(list(&journal, &keys, 0), Undeclared);
    }
    for keys in [json!({"commit": "0a0a0a0a"}), json!({"n": "05"}), json!({"n": "five"}), json!({"state": "in"}), json!({"of": ""}), json!({"item": "two words"}), json!({"two words": "x"})] {
        let answers = [journal.send("typo", 0, json!([{"check": {"keys": keys, "after": 0}}])).unwrap_err(), list(&journal, &keys, 0).unwrap_err()];
        assert!(answers.iter().all(|answer| matches!(answer, Fault::Invalid(why) if !why.contains("two words"))), "{keys}: {answers:?}");
    }
    // Paths can be indexed even when they are not names. The list and
    // the check must accept the same spelling the event was recorded with.
    let file = declare("File", 1, "input", json!({"facts":{"where":"path"}, "keys":{"file":"where"}}));
    journal.send("paths", 0, json!([file])).unwrap();
    for (i, path) in ["source/été.rs".to_owned(), format!("{}file", "a/".repeat(530))].iter().enumerate() {
        let id = format!("file-{i}");
        let keys = json!({"file":path});
        let before = journal.0.count().unwrap();
        journal.send(&id, 0, json!([record(&id, json!({"kind":"File", "data":{"where":path}}))])).unwrap();
        assert_eq!(list(&journal, &keys, before).unwrap()[0].event.id, id);
        refused!(journal.send("unseen", 0, json!([{"check":{"keys":keys, "after":before}}])), NewerEvent);
    }
    let last = journal.0.count().unwrap();
    assert!(list(&journal, &json!({}), last).unwrap().is_empty());
    refused!(list(&journal, &json!({}), last + 1), Unknown);
    refused!(journal.send("time", 0, json!([{"check": {"keys": {"item": "i"}, "after": 1_766_460_800_000u64}}])), Unknown);
    for (check, reason) in [(json!({"command": "e", "state": ["recorded"]}), "c"), (json!({"event": "e", "consumer": "d", "state": ["done"]}), "d")] {
        assert!(matches!(journal.send("none", 0, json!([{"check": check}])), Err(Fault::Refused(Reason::Unknown, _))), "{reason}");
    }
}

/// Work whose lease ran out belongs to nobody, and nothing says "it was so already" when it was not.
#[test]
fn work_can_be_covered_or_made_due_unless_somebody_holds_it() {
    let change = |name: &str, more: Value| json!([{name: merged(json!({"consumer": "c", "event": "e"}), more)}]);
    let start = |consumers: Value| {
        let mut j = Journal::new();
        j.send("r", 0, json!([record("e", json!({"consumers": consumers}))])).unwrap();
        j
    };
    for (name, after) in [("cover", State::Done), ("retry", State::Pending)] {
        let mut j = start(json!(["c"]));
        j.send("k", 0, claim(10)).unwrap();
        assert_eq!((j.send("held", 9_999, change(name, json!({}))).unwrap(), j.state()), (json!({"changed": false}), State::Leased));
        assert_eq!((j.send("lost", 10_000, change(name, json!({}))).unwrap(), j.state()), (json!({"changed": true}), after));
        assert_eq!(j.send("again", 10_000, change(name, json!({}))).unwrap(), json!({"changed": false}));
        refused!(j.send("late", 10_000, settle("k", "retry")), LeaseLost);
    }
    // Work that was put off can be made due.
    let mut j = start(json!([{"name": "c", "after": 3600}]));
    assert_eq!(j.send("early", 0, claim(1)).unwrap()["work"], json!([]));
    assert_eq!(j.send("now", 0, change("retry", json!({}))).unwrap(), json!({"changed": true}));
    assert_eq!(j.send("due", 0, claim(1)).unwrap()["work"][0]["event"]["id"], "e");
    // An option that would do nothing is an error.
    let later = |outcome: &str| merged(settle("due", outcome)[0]["settle"].clone(), json!({"after": 5}));
    assert!(matches!(j.send("s", 0, json!([{"settle": later("waiting")}])), Err(Fault::Invalid(_))));
    j.send("s", 0, json!([{"settle": later("retry")}])).unwrap();
    for group in ["rnu", "actor", "input"] {
        refused!(j.send("g", 9_999, json!([{"claim": {"consumer": "c", "seconds": 1, "group": group}}])), Undeclared);
    }
}

#[test]
fn delayed_work_waits_and_items_are_listed_by_name() {
    let mut j = Journal::new();
    let later = json!({"consumers": ["d", {"name": "c", "after": 1.5}]});
    j.send("r1", 1000, json!([record("e", later), record("f", json!({}))])).unwrap();
    assert_eq!(j.send("r2", 2499, claim(1)).unwrap()["work"][0]["event"]["id"], "f");
    assert_eq!(j.send("r3", 2500, claim(1)).unwrap()["work"][0]["event"]["id"], "e");

    let issue = |id: &str, item: &str| json!({"issue": event(id, json!({"item": item}))});
    let kind = declare("Shown", 1, "input", json!({"latest": true}));
    j.send("r4", 2500, json!([issue("x", "run/1"), issue("y", "run/2"), kind, record("l", json!({"kind": "Shown", "item": "run"}))])).unwrap();
    let items = |prefix: &str, after: &str, limit: usize| -> Vec<String> {
        j.0.items(&Names { prefix: prefix.into(), after: after.into(), limit, data: true }).unwrap().into_iter().map(|item| item.item).collect()
    };
    assert_eq!(items("", "", 9), ["run", "run/1", "run/2"]);
    assert_eq!(items("run", "", 2), ["run", "run/1"]);
    assert_eq!(items("run", "prev", 2), ["run", "run/1"]);
    assert_eq!(items("run/", "run/1", 9), ["run/2"]);
    assert_eq!(items("s", "", 9), [""; 0]);
}

#[test]
fn every_filter_finds_what_a_full_scan_would() {
    let mut j = Journal::new();
    let consumers: [&[&str]; 3] = [&["c"], &["c", "d"], &["d"]];
    for n in 0..16 {
        let (kind, item, run) = (["K", "L"][n % 2], ["i", "j", "k"][n % 3], ["a", "b"][n / 2 % 2]);
        let consumers = if n % 5 == 4 { &[] } else { consumers[n % 3] };
        // Each but the first is based on the one before.
        let inputs = if n > 0 { json!([(n - 1).to_string()]) } else { json!([]) };
        let actor = json!({"kind": "agent", "client": "codex", "id": if n / 4 % 2 == 0 { "s" } else { "t" }, "known": "session"});
        let more = json!({"kind": kind, "item": item, "data": {"run": run}, "consumers": consumers, "inputs": inputs, "actor": actor});
        let event = event(&n.to_string(), more);
        j.send(&format!("record-{n}"), 0, json!([if n % 4 < 2 { json!({"issue": event}) } else { json!({"record": event}) }])).unwrap();
    }
    // Leave the oldest work of each consumer in one of the possible states.
    for (n, outcome) in ["done", "blocked", "waiting", "retry", "done", "blocked"].into_iter().enumerate() {
        let (id, consumer) = (format!("claim-{n}"), ["c", "d"][n % 2]);
        let taken = j.send(&id, 0, json!([{"claim": {"consumer": consumer, "seconds": 9}}])).unwrap();
        let event = &taken["work"][0]["event"]["id"];
        j.send(&format!("settle-{n}"), 0, json!([{"settle": {"consumer": consumer, "event": event, "claim": id, "outcome": outcome, "after": if outcome == "retry" { 9 } else { 0 }}}])).unwrap();
    }
    j.send("claim", 0, claim(9)).unwrap();
    j.send("answer", 0, json!([{"answer": {"command": "4", "state": "started"}}, {"answer": {"command": "5", "state": "completed"}}])).unwrap();

    let all = j.0.list(&Filter { limit: usize::MAX, ..Filter::default() }).unwrap();
    let scan = |filter: &Filter| -> Vec<Shown> {
        let Filter { consumer, open, state, command_state, keys, newest, data, after, limit } = filter;
        assert!(data);
        let order: Vec<&Shown> = if *newest { all.iter().rev().filter(|e| *after == 0 || e.seq < *after).collect() } else { all.iter().filter(|e| e.seq > *after).collect() };
        let mut found: Vec<_> = order.into_iter()
            .filter(|e| command_state.is_empty() || e.command.as_ref().is_some_and(|c| command_state.contains(&c.state)))
            .filter(|e| keys.iter().all(|(name, value)| value.as_str() == match name.as_str() {
                "kind" => e.event.kind.clone(), "item" => e.event.item.clone(),
                "input" => match e.event.inputs.first() { Some(Input::Here(id)) => id.clone(), _ => String::new() },
                "actor" => e.event.actor.id.clone().unwrap_or_default(),
                name => e.event.data.value()[name].as_str().unwrap().to_owned(),
            }.as_str())).cloned().collect();
        if let Some(consumer) = consumer {
            for e in &mut found {
                e.consumers.retain(|c| c.consumer == *consumer && (state.is_empty() || state.contains(&c.state)) && !(*open && c.state == State::Done));
            }
            found.retain(|e| !e.consumers.is_empty());
        }
        found.truncate(*limit);
        found
    };
    // What a consumer has to do with it: one state, two of them, anything open or anything at all.
    let wanted: Vec<(&[State], bool)> = vec![
        (&[State::Pending], false), (&[State::Leased], false), (&[State::Retry], false), (&[State::Blocked], false), (&[State::Waiting], false),
        (&[State::Done], false), (&[State::Blocked, State::Retry], false), (&[State::Done, State::Waiting], false), (&[], true), (&[State::Done], true), (&[], false),
    ];
    let mut matched = vec![0; wanted.len()];
    let sides = ["c", "d", "nobody"].into_iter().flat_map(|name| wanted.iter().enumerate().map(move |(n, wanted)| (Some(name), n, *wanted)));
    for (consumer, n, (state, open)) in sides.chain([(None, 10, (&[][..], false))]) {
        for keys in [&[][..], &[("run", "a")], &[("kind", "K")], &[("kind", "L"), ("run", "b")], &[("item", "i"), ("run", "a")], &[("run", "none")], &[("input", "6")], &[("actor", "s"), ("kind", "K")]] {
            for commands in [&[][..], &["recorded"], &["started", "completed"]] {
                for (newest, after, limit) in [(false, 0, usize::MAX), (false, 3, 2), (true, 0, usize::MAX), (true, 12, 2)] {
                    let filter = Filter {
                        consumer: consumer.map(str::to_owned), open, state: state.to_vec(), newest, after, limit,
                        command_state: commands.iter().map(|s| s.to_string()).collect(),
                        keys: keys.iter().map(|(name, value)| (name.to_string(), value.to_string())).collect(), ..Filter::default()
                    };
                    let expected = scan(&filter);
                    matched[n] += expected.len();
                    assert_eq!(j.0.list(&filter).unwrap(), expected, "{filter:?}");
                }
            }
        }
    }
    // Only done and open at once is a contradiction.
    assert_eq!(matched.iter().enumerate().filter(|(_, n)| **n == 0).map(|(n, _)| n).collect::<Vec<_>>(), [9]);
}

#[test]
fn questions_asked_together_are_about_one_moment() {
    let mut j = Journal::new();
    let ids = |told: &Value| told["events"].as_array().unwrap().iter().map(|e| e["event"]["id"].as_str().unwrap().to_owned()).collect::<Vec<_>>();
    j.send("a", 0, json!([record("e", json!({"data": {"run": "r"}})), {"issue": event("x", json!({"consumers": []}))}, {"put": {"name": "n", "value": 1, "expect": 0}}])).unwrap();
    let questions: Vec<Question> = serde_json::from_value(json!([
        {"show": "e"}, {"show": "none"}, {"item": "i"}, {"value": "n"}, {"value": "none"}, {"list": {"newest": true, "limit": 1, "data": false}},
        {"list": {"consumer": "c", "open": true, "keys": {"run": "r"}}}, {"items": {"prefix": "i", "data": false}}, {"status": {}},
    ])).unwrap();
    let told: Vec<_> = questions.iter().map(|question| serde_json::to_value(j.0.tell(question).unwrap()).unwrap()).collect();
    assert_eq!((&told[0]["event"]["data"], &told[1], &told[2]["command"]["event"]["id"]), (&json!({"run": "r"}), &Value::Null, &json!("x")));
    assert_eq!(told[3..5], [json!({"name": "n", "generation": 1, "value": 1}), json!({"name": "none", "generation": 0, "value": null})]);
    // A page that is full may have more behind it, and "after" goes on in the same order.
    assert_eq!((ids(&told[5]), &told[5]["after"], told[5]["events"][0]["event"].get("data")), (vec!["x".to_owned()], &json!(2), None));
    assert_eq!((ids(&told[6]), &told[6]["after"], &told[6]["events"][0]["consumers"][0]["state"]), (vec!["e".to_owned()], &Value::Null, &json!("pending")));
    assert_eq!((&told[7]["items"][0]["item"], told[7]["items"][0]["command"]["event"].get("data"), &told[8]["events"]), (&json!("i"), None, &json!(2)));
    for wrong in [json!({"list": {"open": true}}), json!({"list": {"state": ["done"]}})] {
        assert!(matches!(j.0.tell(&serde_json::from_value(wrong).unwrap()), Err(Fault::Invalid(why)) if why.contains("consumer")));
    }
    for wrong in [json!({"list": {"key": {}}}), json!({"list": {"state": ["open"]}}), json!({"status": {"a": 1}}), json!({"show": 1}), json!({"all": {}})] {
        assert!(serde_json::from_value::<Question>(wrong.clone()).is_err(), "{wrong}");
    }
}

/// An entry as the journal keeps it.
fn entry(request: &str, at: u64, changes: Value) -> Entry {
    serde_json::from_value(json!({"at": at, "request": request, "asked": "0", "by": SOMEBODY(), "changes": changes})).unwrap()
}

fn kept(id: &str, more: Value) -> Value {
    merged(json!({"id": id, "kind": "K", "version": 1, "item": "i", "actor": SOMEBODY(), "inputs": [], "data": {}}), more)
}

#[test]
fn an_impossible_history_is_refused() {
    let recorded = |event: &str| json!([{"recorded": {"event": kept(event, json!({})), "consumers": [{"name": "c"}]}}]);
    let based = |more: Value| json!([{"recorded": {"event": kept("f", more), "consumers": []}}]);
    let declared = |role: &str, facts: Value| json!({"declared": {"kind": "K", "version": 1, "role": role, "facts": facts}});
    let leased = json!([{"leased": {"consumer": "c", "events": ["e"], "until": 9}}]);
    let pause = json!({"paused": {"generation": 1}});
    let settled = |claim: &str, note: Value| json!({"settled": {
        "consumer": "c", "event": "e", "claim": claim, "outcome": "done", "due": 0, "note": note}});
    let cases = [
        ("an event twice", entry("r2", 5, recorded("e"))),
        ("a request twice", entry("r1", 5, recorded("f"))),
        ("time backwards", entry("r2", 4, recorded("f"))),
        ("an undeclared kind", entry("r2", 5, based(json!({"version": 2})))),
        ("a cause nobody recorded", entry("r2", 5, based(json!({"inputs": ["g"]})))),
        ("a decision without a cause", entry("r2", 5, json!([
            {"declared": {"kind": "D", "version": 1, "role": "decision", "facts": {}}}, based(json!({"kind": "D"}))[0]]))),
        ("a changed declaration", entry("r2", 5, json!([declared("input", json!({"n": "number"}))]))),
        ("work nobody has", entry("r2", 5, json!([{"leased": {"consumer": "d", "events": ["e"], "until": 9}}]))),
        ("a lease already expired", entry("r2", 9, leased.clone())),
        ("a lease while paused", entry("r2", 5, json!([pause, leased[0]]))),
        ("completion across a pause", entry("r2", 5, json!([
            leased[0], pause, {"activated": {"generation": 2}}, settled("r2", json!(null))]))),
        ("a result without a claim", entry("r2", 5, json!([settled("r1", json!(null))]))),
        ("a note that is no event", entry("r2", 5, json!([leased[0], settled("r2", json!("g"))]))),
        ("a skipped generation", entry("r2", 5, json!([{"paused": {"generation": 2}}]))),
    ];
    let start = || {
        let mut draft = Draft::new(Memory);
        draft.enter(0, &entry("r1", 5, json!([declared("input", json!({})), recorded("e")[0]]))).unwrap();
        draft
    };
    for (why, impossible) in cases {
        assert!(matches!(start().enter(1, &impossible), Err(Fault::Damaged(_))), "accepted {why}");
    }
    let mut draft = start();
    draft.enter(1, &entry("r2", 5, json!([leased[0], settled("r2", json!("e"))]))).unwrap();
}

#[test]
fn a_kind_decides_what_its_events_may_hold() {
    let mut j = Journal::new();
    let (oid, digest) = ("0a".repeat(20), "0a".repeat(32));
    let types = json!({
        "name": "name", "path": "path", "git": "git", "digest": "digest", "time": "time", "number": "number", "flag": "flag",
        "event": "event", "choice": ["yes", "not-yet"], "list": {"list": "number"}, "map": {"map": ["path", "digest"]},
        "object": {"facts": {"a": "name"}, "optional": {"b": {"list": {"facts": {"c": "flag"}}}}}, "text": {"elsewhere": "why-it-failed"},
    });
    j.send("r1", 0, json!([record("e", json!({})), declare("All", 1, "input", json!({"optional": types}))])).unwrap();
    let there = json!({"in": "another", "id": "x"});
    let cases = json!({
        // A sentence in Japanese has no spaces, so a name takes only ASCII. A file can have any name but one with spaces.
        "name": [["run/a", "~{x}"], ["", "two words", "a\tb", "é", "パスワードは秘密です", "a\u{200b}b", 1, null, "x".repeat(1025)]],
        "path": [["a/b-c.md", "é/ü.md", "x".repeat(255)], ["", "/a", "a/../b", "./a", "a//b", "a\n", "a b.md", "a\u{a0}b", "x".repeat(256), 1]],
        "git": [[oid, digest], ["0a", "0A".repeat(20), "zz".repeat(20), 1]],
        "digest": [[digest], [oid, 1]],
        "time": [["2026-12-23T03:33:20.125Z", "2024-02-29T00:00:00.000Z"], [
            "2026-12-23T03:33:20Z", "2026-12-23T03:33:20.125+00:00", "2026-02-29T00:00:00.000Z", "2026-13-01T00:00:00.000Z",
            "2026-12-23T24:00:00.000Z", "2026-12-00T00:00:00.000Z", 1766460800]],
        "number": [[0, -3, i64::MAX], [1.0, 1.5, "1", u64::MAX]],
        "flag": [[true, false], [0, "perhaps"]],
        "event": [["e", there], ["two words", 1, {"in": "another"}, {"in": "another", "id": "x", "text": "y"}, ["another", "x"], []]],
        "choice": [["yes", "not-yet"], ["no", "", 1]],
        "list": [[[], [1, 2]], [["1"], 1, {}]],
        "map": [[{}, {"a/b": digest}], [{"/a": digest}, {"a": "b"}, []]],
        "object": [[{"a": "x"}, {"a": "x", "b": [{"c": true}]}], [{}, {"a": "x", "d": 1}, {"a": "x", "b": [{}]}, "a"]],
        "text": [[{"in": "ledger", "id": "x"}, {"in": "nowhere"}], ["the text itself", {"id": "x"}, {"in": "two words"}, {"in": "x", "text": "y"}]],
    });
    for (name, values) in cases.as_object().unwrap() {
        for (n, value) in values[1].as_array().unwrap().iter().enumerate() {
            let ask = json!([record("no", json!({})), record("bad", json!({"kind": "All", "data": {name: value}}))]);
            let before = j.1;
            let answer = j.send(&format!("bad/{name}/{n}"), 0, ask);
            // The message names the fact and never repeats what it held.
            assert!(matches!(&answer, Err(Fault::Invalid(why)) if why.contains(&format!("data.{name}"))
                && value.as_str().is_none_or(|text| text.len() < 3 || !why.contains(text))), "{name} {value}: {answer:?}");
            assert!(j.1 == before && j.0.show("no").unwrap().is_none(), "a refused request records nothing");
        }
        for (n, value) in values[0].as_array().unwrap().iter().enumerate() {
            let id = format!("good/{name}/{n}");
            j.send(&id, 0, json!([record(&id, json!({"kind": "All", "data": {name: value}}))])).unwrap();
            assert_eq!(j.0.show(&id).unwrap().unwrap().event.data.value(), json!({name: value}));
        }
    }
    let send = |j: &mut Journal, more: Value| j.send("x", 0, json!([record("x", more)]));
    let why = |answer: Answer| match answer { Err(Fault::Invalid(why)) => why, other => panic!("{other:?}") };
    assert!(why(send(&mut j, json!({"data": {"prompt": "secret words"}}))).ends_with("data.prompt is not declared"));
    assert!(why(send(&mut j, json!({"data": {"secret words": 1}}))).ends_with("a fact in data is not declared"));
    refused!(send(&mut j, json!({"kind": "All", "data": {"event": "missing"}})), Unknown);
    refused!(send(&mut j, json!({"kind": "Nobody"})), Undeclared);
    refused!(send(&mut j, json!({"version": 2})), Undeclared);
}
#[test]
fn a_declared_version_never_changes() {
    let mut j = Journal::new();
    let kind = |version: u32, more: Value| json!([declare("N", version, "outcome", more)]);
    let first = json!({"facts": {"n": "number", "run": "name"}, "keys": {"run": "run"}, "says": "One thing"});
    assert_eq!(j.send("r1", 0, kind(1, first.clone())).unwrap(), json!({"changed": true, "kind": "N", "version": 1}));
    assert_eq!(j.send("r2", 0, kind(1, first.clone())).unwrap()["changed"], false);
    // What means the same is the same, however somebody wrote it. It is kept in one form.
    let form = |words: Value, more: Value| json!([declare("Form", 1, "input", merged(json!({"facts": {"a": words, "b": {"list": more}}}), json!({})))]);
    let one = j.send("f1", 0, form(json!(["b", "a"]), json!({"optional": {"x": ["z", "y"]}, "facts": {}}))).unwrap();
    assert_eq!(one["changed"], true);
    for (words, more) in [(json!(["a", "b"]), json!({"optional": {"x": ["y", "z"]}})), (json!(["b", "a"]), json!({"facts": {}, "optional": {"x": ["z", "y"]}}))] {
        assert_eq!(j.send("f2", 0, form(words, more)).unwrap()["changed"], false);
    }
    let kept = j.0.kinds().unwrap().into_iter().find(|kind| kind.kind == "Form").unwrap();
    assert_eq!(serde_json::to_value(&kept.facts).unwrap(), json!({"a": ["a", "b"], "b": {"list": {"optional": {"x": ["y", "z"]}}}}));
    // Only its sentence for people may get better.
    assert_eq!(j.send("r3", 0, kind(1, merged(first.clone(), json!({"says": "One better thing"})))).unwrap()["changed"], true);
    for more in [json!({"facts": {"run": "name"}}), json!({"optional": {"m": "name"}}), json!({"keys": {}}), json!({"latest": true})] {
        assert!(matches!(j.send("r4", 0, kind(1, merged(first.clone(), more.clone()))), Err(Fault::Conflict(_))), "{more}");
    }
    // Older code keeps on using the older version. Neither the order nor a gap matters.
    j.send("r5", 0, kind(7, json!({}))).unwrap();
    j.send("r6", 0, kind(3, json!({"facts": {"m": "flag"}}))).unwrap();
    let use_of = |id: &str, version: u32, data: Value| json!([record("e", json!({})),
        record(id, json!({"kind": "N", "version": version, "data": data, "inputs": ["e"]}))]);
    j.send("r7", 0, use_of("a", 1, json!({"n": 1, "run": "x"}))).unwrap();
    j.send("r8", 0, use_of("b", 3, json!({"m": true}))).unwrap();
    assert!(matches!(j.send("r9", 0, use_of("c", 3, json!({"n": 1, "run": "x"}))), Err(Fault::Invalid(_))));
    let kinds = j.0.kinds().unwrap();
    assert_eq!(kinds.iter().map(|k| (k.kind.as_str(), k.version)).collect::<Vec<_>>(), [("Form", 1), ("K", 1), ("L", 1), ("N", 1), ("N", 3), ("N", 7)]);
    assert_eq!(kinds[3].says.as_deref(), Some("One better thing"));

    let bad = [
        json!({"version": 0}), json!({"facts": {"two words": "name"}}), json!({"facts": {"a": "text"}}), json!({"facts": {"a": "redacted"}}),
        json!({"facts": {"a": {"map": ["number", "name"]}}}), json!({"facts": {"a": []}}), json!({"facts": {"a": ["x", "x"]}}),
        json!({"facts": {"a": ["two words"]}}), json!({"facts": {"a": "name"}, "optional": {"a": "name"}}), json!({"keys": {"a": "b"}}),
        json!({"facts": {"a": "flag"}, "keys": {"a": "a"}}), json!({"facts": {"item": "name"}, "keys": {"item": "item"}}), json!({"says": ""}),
        json!({"facts": {"a": {"list": {"list": {"list": {"list": {"list": {"list": {"list": {"list": "name"}}}}}}}}}}),
    ];
    for more in bad { assert!(matches!(j.send("bad", 0, kind(9, more.clone())), Err(Fault::Invalid(_))), "{more}"); }
}

#[test]
fn an_event_stays_what_it_was_first() {
    let mut j = Journal::new();
    let some = json!({"kind": "agent", "client": "codex", "id": "s1", "known": "session"});
    let first = json!({"inputs": ["b", {"in": "z", "id": "a"}, "a"], "occurred": "2026-12-23T03:33:20.125Z", "actor": some, "data": {"run": "x"}});
    j.send("r1", 0, json!([record("a", json!({})), record("b", json!({}))])).unwrap();
    j.send("r2", 0, json!([record("e", first.clone())])).unwrap();
    // Somebody else finishes the step later, and lists the same causes in another order.
    let again = merged(first.clone(), json!({
        "inputs": ["a", "b", "a", {"in": "z", "id": "a"}], "occurred": "2026-12-23T04:00:00.000Z", "actor": {"kind": "person", "known": "terminal"}}));
    assert_eq!(j.send("r3", 0, json!([record("e", again.clone())])).unwrap()["changed"], false);
    assert_eq!(j.send("r2", 0, json!([record("e", again)])).unwrap()["changed"], true);
    let kept = j.0.show("e").unwrap().unwrap().event;
    assert_eq!((kept.occurred.as_deref(), &kept.actor.id), (Some("2026-12-23T03:33:20.125Z"), &Some("s1".to_owned())));
    assert_eq!(serde_json::to_value(&kept.inputs).unwrap(), json!(["a", "b", {"in": "z", "id": "a"}]));
    for (part, more) in [("inputs", json!({"inputs": ["a"]})), ("item", json!({"item": "j"})), ("generation", json!({"generation": 1})),
        ("kind and data", json!({"kind": "L", "data": {}}))] {
        let answer = j.send("r4", 0, json!([record("e", merged(first.clone(), more))]));
        assert!(matches!(&answer, Err(Fault::Conflict(why)) if why.ends_with(&format!("another {part}"))), "{answer:?}");
    }
    let find = |j: &Journal, name: &str, value: &str| -> Vec<String> {
        let filter = Filter { keys: [(name.to_owned(), value.to_owned())].into(), limit: 9, ..Filter::default() };
        j.0.list(&filter).unwrap().into_iter().map(|e| e.event.id).collect()
    };
    assert_eq!((find(&j, "input", "a"), find(&j, "run", "x")), (vec!["e".into()], vec!["e".into()]));
    // An event of another journal is found by its ID too, as an input and as a fact.
    j.send("k", 0, json!([declare("Seen", 1, "input", json!({"facts": {"of": "event"}, "keys": {"of": "of"}}))])).unwrap();
    j.send("s", 0, json!([record("s", json!({"kind": "Seen", "inputs": [{"in": "z", "id": "far"}], "data": {"of": {"in": "z", "id": "away"}}}))])).unwrap();
    assert_eq!((find(&j, "input", "far"), find(&j, "of", "away")), (vec!["s".into()], vec!["s".into()]));

    // A decision names what it is based on, and that has to be there.
    let decide = |more: Value| json!([record("d", merged(json!({"kind": "D"}), more))]);
    j.send("r5", 0, json!([declare("D", 1, "decision", json!({}))])).unwrap();
    assert!(matches!(j.send("r6", 0, decide(json!({}))), Err(Fault::Invalid(_))));
    refused!(j.send("r6", 0, decide(json!({"inputs": ["missing"]}))), Unknown);
    refused!(j.send("r6", 0, decide(json!({"inputs": ["d"]}))), Unknown);
    j.send("r6", 0, decide(json!({"inputs": [{"in": "a-session", "id": "x"}]}))).unwrap();
}

#[test]
fn notes_and_answers_are_events() {
    let mut j = Journal::new();
    let command = json!({"issue": event("e", json!({}))});
    j.send("r1", 0, json!([command, record("failed", json!({"consumers": []}))])).unwrap();
    j.send("r2", 0, claim(9)).unwrap();
    let settle = |claim: &str, outcome: &str, note: Value| json!([{"settle": {
        "consumer": "c", "event": "e", "claim": claim, "outcome": outcome, "note": note}}]);
    refused!(j.send("r3", 0, settle("r2", "retry", json!("missing"))), Unknown);
    j.send("r3", 0, settle("r2", "retry", json!("failed"))).unwrap();
    // The same words again change nothing, and a different note is refused.
    assert_eq!(j.send("r4", 0, settle("r2", "retry", json!("failed"))).unwrap()["changed"], false);
    refused!(j.send("r4", 0, settle("r2", "retry", json!(null))), LeaseLost);
    let next = j.send("r5", 0, claim(9)).unwrap();
    assert_eq!((&next["work"][0]["try"], &next["work"][0]["previous"]["id"]), (&json!(2), &json!("failed")));
    let retry = |note: Value| json!([{"retry": {"consumer": "c", "event": "e", "leased": true, "note": note}}]);
    j.send("r6", 0, retry(json!(null))).unwrap();
    assert_eq!(j.0.show("e").unwrap().unwrap().consumers[0].note.as_deref(), Some("failed"));

    let answer = |state: &str, answer: Value| json!([{"answer": {"command": "e", "state": state, "answer": answer}}]);
    refused!(j.send("a1", 0, answer("completed", json!("missing"))), Unknown);
    j.send("a1", 0, answer("started", json!(null))).unwrap();
    j.send("a2", 0, answer("completed", json!("failed"))).unwrap();
    assert_eq!(j.send("a3", 0, answer("completed", json!("failed"))).unwrap()["changed"], false);
    assert!(matches!(j.send("a3", 0, answer("completed", json!("e"))), Err(Fault::Conflict(_))));
    let shown = j.0.show("e").unwrap().unwrap();
    assert_eq!(shown.command.unwrap().answer.as_deref(), Some("failed"));
    assert_eq!((shown.recorded.request.as_str(), shown.recorded.at), ("r1", 0));
}

#[test]
fn everyone_who_asks_or_acts_is_named_or_said_to_be_unknown() {
    let ask = |by: Value| -> Result<_, String> {
        let request: Request = serde_json::from_value(json!({"id": "r", "by": by, "code": "v1", "changes": [{"pause": {}}]})).map_err(|e| e.to_string())?;
        request.check().map(|()| request)
    };
    for by in [
        json!({"kind": "agent", "client": "claude", "id": "s", "known": "session"}), json!({"kind": "agent", "id": "s", "known": "stated"}),
        json!({"kind": "service", "id": "maintenance", "known": "process"}), json!({"kind": "person", "known": "terminal"}), SOMEBODY(),
    ] {
        let decision = Journal::new().0.decide(&ask(by.clone()).unwrap(), "head", 0).unwrap().entry.unwrap();
        assert_eq!((serde_json::to_value(decision.by).unwrap(), decision.code.as_deref()), (by, Some("v1")));
    }
    for by in [
        json!(null), json!("me"), json!({}), json!({"kind": "agent"}), json!({"kind": "agent", "id": "s", "known": "session"}),
        json!({"kind": "person", "id": "a-name", "known": "terminal"}), json!({"kind": "service", "id": "two words", "known": "process"}),
        json!({"kind": "unknown", "known": "stated"}), json!({"kind": "service", "id": "s", "known": "guessed"}),
        json!({"kind": "service", "id": "s", "known": "process", "more": 1}), json!({"kind": "team", "id": "s", "known": "process"}),
    ] { assert!(ask(by.clone()).is_err(), "{by}"); }
    let silent = |body: Value| serde_json::from_value::<Request>(body).unwrap_err().to_string();
    let nobody: Request = serde_json::from_value(json!({"id": "r", "changes": [{"pause": {}}]})).unwrap();
    assert_eq!(nobody.check(), Err("say who asks".into()));
    let mut event = event("e", json!({}));
    event.as_object_mut().unwrap().remove("actor");
    assert!(silent(json!({"id": "r", "by": SOMEBODY(), "changes": [{"record": event}]})).contains("missing field `actor`"));
    // Each is listed once, also if one ID starts with another. A person has none.
    let mut j = Journal::new();
    let acts = |id: &str, more: Value| record(id, json!({"actor": merged(json!({"kind": "agent", "client": "claude", "known": "session"}), more)}));
    let person = record("e4", json!({"actor": {"kind": "person", "known": "terminal"}}));
    j.send("r", 0, json!([acts("e1", json!({"id": "s-1"})), acts("e2", json!({"id": "s"})), acts("e3", json!({"id": "s-1"})), person])).unwrap();
    assert_eq!(j.0.actors().unwrap(), ["s", "s-1"]);
    // Where a command is recorded is for itl to find out, and nobody else to say.
    assert!(silent(json!({"id": "r", "by": SOMEBODY(), "call": {"in": "j", "id": "e"}, "changes": []})).contains("call"));
}

/// What a later version may add without keeping this one from reading on.
#[test]
fn an_older_itl_reads_past_what_it_does_not_know() {
    let mut later = serde_json::to_value(entry("r1", 5, json!([
        {"declared": {"kind": "N", "version": 1, "role": "input", "facts": {"a": {"later": "type"}}, "keys": {"a": "a"}, "later": 1}},
        {"recorded": {"event": kept("e", json!({"kind": "N", "data": {"a": "x"}, "later": {"any": "thing"}})), "consumers": [], "later": 1}},
    ]))).unwrap();
    later["later"] = json!(1);
    later["by"] = json!({"kind": "team", "id": "t", "known": "signature", "later": 1});
    later["changes"][0]["declared"]["role"] = json!("remark");
    later["changes"][1]["recorded"]["event"]["inputs"] = json!([{"in": "j", "id": "x", "later": 1}]);
    let mut draft = Draft::new(Memory);
    let later: Entry = serde_json::from_value(later).unwrap();
    // New words are kept, so an answer repeats what was said.
    assert_eq!(serde_json::to_value(&later.by).unwrap(), json!({"kind": "team", "id": "t", "known": "signature"}));
    draft.enter(0, &later).unwrap();
    draft.keep(0, Rc::new(later));
    let found = draft.list(&Filter { keys: [("a".into(), "x".into())].into(), limit: 9, ..Filter::default() }).unwrap();
    assert_eq!(found[0].event.data.value(), json!({"a": "x"}));
    // It cannot check a new event of this kind, so it does not record one.
    refused!(Journal(draft, 1).send("r2", 5, json!([record("f", json!({"kind": "N", "data": {"a": "y"}}))])), Undeclared);
    // A declaration of its own has only what this version knows.
    let own = Journal::new().send("r", 0, json!([declare("M", 1, "remark", json!({}))]));
    assert!(matches!(&own, Err(Fault::Invalid(why)) if why.contains("roles")), "{own:?}");
    // An entry can say that an older version would get it wrong.
    let needs = |format: u32| serde_json::from_value::<Entry>(merged(serde_json::to_value(entry("n", 0, json!([]))).unwrap(), json!({"needs": format})));
    assert_eq!(needs(FORMAT).unwrap().needs, Some(FORMAT));
    assert!(needs(FORMAT + 1).unwrap_err().to_string().contains(&format!("needs format {}", FORMAT + 1)));
    // A new sort of change could mean anything.
    assert!(serde_json::from_value::<Entry>(json!({"at": 1, "request": "r", "asked": "0", "by": SOMEBODY(), "changes": [{"later": {}}]})).is_err());
}

#[test]
fn a_malformed_request_is_invalid() {
    let send = |ask: Value| Journal::new().send("r", 0, json!([ask]));
    for ask in [
        json!({"claim": {"consumer": "a\tb", "seconds": 1}}),
        json!({"claim": {"consumer": "c", "seconds": 0}}),
        json!({"claim": {"consumer": "c", "seconds": 1, "event": "e", "group": "g"}}),
        json!({"renew": {"consumer": "c", "claim": "r", "seconds": 0}}),
        record("", json!({})),
        record("two words", json!({})),
        record("e", json!({"occurred": "today"})),
        json!({"settle": {"consumer": "c", "event": "e", "claim": "r", "outcome": "retry", "after": -1}}),
    ] {
        assert!(matches!(send(ask.clone()), Err(Fault::Invalid(_))), "{ask}");
    }
    // A misspelled option is an error, never ignored. Neither is anything beside an input.
    for ask in [json!({"claim": {"consumer": "c", "seconds": 1, "limt": 2}}), record("e", json!({"inputs": [{"in": "j", "id": "x", "text": "y"}]})), record("e", json!({"text": "y"}))] {
        assert!(serde_json::from_value::<Request>(json!({"id": "r", "by": SOMEBODY(), "changes": [ask]})).is_err(), "{ask}");
    }
    assert!(matches!(send(record("e", json!({}))), Ok(reply) if reply == json!({"changed": true, "event": "e", "seq": 1})));
}
