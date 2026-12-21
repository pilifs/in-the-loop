//! What the rules promise beyond the writer's ledger: safe repeats, pauses,
//! recorded time and refusal of a history that could not have happened.
use itl_work::{Draft, Entry, Failed, Fault, Filter, Memory, Reason, Request, State};
use serde_json::{json, Value};
use std::{convert::Infallible, rc::Rc};

struct Journal(Draft<Memory>, u64);

type Answer = Result<Value, Fault<Infallible>>;

impl Journal {
    fn new() -> Self { Self(Draft::new(Memory), 0) }

    /// Send one request, and report its first reply.
    fn send(&mut self, id: &str, now: u64, changes: Value) -> Answer {
        let request: Request = serde_json::from_value(json!({"id": id, "changes": changes})).unwrap();
        let decision = self.0.decide(&request, "head", now).map_err(|Failed { fault, .. }| fault)?;
        if let Some(entry) = decision.entry {
            self.0.enter(self.1, &entry).unwrap();
            self.0.keep(self.1, Rc::new(entry));
            self.1 += 1;
        }
        Ok(serde_json::to_value(&decision.replies[0]).unwrap())
    }

    fn state(&self) -> State { self.0.show("e").unwrap().unwrap().consumers[0].state }
}

fn record(id: &str, more: Value) -> Value {
    let mut ask = json!({"id": id, "kind": "K", "item": "i", "consumers": ["c"]});
    ask.as_object_mut().unwrap().extend(more.as_object().unwrap().clone());
    json!({"record": ask})
}

fn claim(seconds: u64) -> Value { json!([{"claim": {"consumer": "c", "seconds": seconds}}]) }

fn settle(claim: &str, outcome: &str) -> Value {
    json!([{"settle": {"consumer": "c", "event": "e", "claim": claim, "outcome": outcome, "detail": {"claim": claim}}}])
}

macro_rules! refused { ($answer:expr, $reason:ident) => {
    assert!(matches!($answer, Err(Fault::Refused(Reason::$reason, _))), "expected {}", stringify!($reason))
} }

#[test]
fn a_repeated_request_acts_once() {
    let mut j = Journal::new();
    j.send("r1", 1000, json!([record("e", json!({}))])).unwrap();
    let first = j.send("r2", 1000, claim(10)).unwrap();
    // The worker never saw the reply. Asking again returns the same work.
    let mut again = j.send("r2", 5000, claim(10)).unwrap();
    assert_eq!(first["work"][0]["event"]["id"], "e");
    assert_eq!(again, first);
    assert_eq!(j.1, 2);
    assert!(matches!(j.send("r2", 5000, claim(11)), Err(Fault::Conflict(_))));
    // Once the time has run out, the old claim says nothing about who holds it now.
    refused!(j.send("r2", 11_000, claim(10)), LeaseLost);
    again = j.send("r3", 11_000, claim(10)).unwrap();
    assert_eq!(again["work"][0]["try"], 2);
    refused!(j.send("r4", 11_000, settle("r2", "done")), LeaseLost);
    assert_eq!(j.send("r5", 11_000, settle("r3", "done")).unwrap(), json!({"changed": true}));
    // The same words under another ID change nothing. Different words are refused.
    assert_eq!(j.send("r6", 11_000, settle("r3", "done")).unwrap(), json!({"changed": false}));
    refused!(j.send("r7", 11_000, settle("r3", "retry")), LeaseLost);
}

#[test]
fn a_clock_set_back_neither_extends_nor_revives_a_claim() {
    let mut j = Journal::new();
    j.send("r1", 1000, json!([record("e", json!({}))])).unwrap();
    j.send("r2", 1000, claim(10)).unwrap();
    j.send("r3", 12_000, json!([record("later", json!({"consumers": []}))])).unwrap();
    refused!(j.send("r2", 2000, claim(10)), LeaseLost);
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
    let ask = |expect: &str| serde_json::from_value::<Request>(json!({"id": "r", "expect": expect, "changes": [{"pause": {}}]})).unwrap();
    assert!(j.0.decide(&ask("head"), "head", 0).is_ok());
    assert!(matches!(j.0.decide(&ask("older"), "head", 0), Err(Failed { change: None, fault: Fault::Refused(Reason::HeadMoved, _) })));
    let put = |expect: u64, value: u64| json!([{"put": {"name": "cursor", "value": value, "expect": expect}}]);
    assert_eq!(j.send("r1", 0, put(0, 7)).unwrap()["generation"], 1);
    assert_eq!(j.send("r2", 0, put(0, 7)).unwrap(), json!({"changed": false, "name": "cursor", "generation": 1}));
    refused!(j.send("r3", 0, put(0, 8)), GenerationMoved);
    assert_eq!(j.send("r4", 0, put(1, 8)).unwrap()["generation"], 2);
    // Whoever repeats the first one is not told of a value that they never read.
    assert_eq!(j.send("r1", 0, put(0, 7)).unwrap(), json!({"changed": true, "name": "cursor", "generation": 1}));
    let (generation, value) = j.0.named("cursor").unwrap();
    assert_eq!((generation, value.unwrap().value()), (2, json!(8)));
}

#[test]
fn delayed_work_waits_and_filters_combine() {
    let mut j = Journal::new();
    let later = json!({"keys": {"run": "a"}, "consumers": ["d", {"name": "c", "after": 1.5}]});
    j.send("r1", 1000, json!([record("e", later), record("f", json!({"kind": "L", "keys": {"run": "a"}}))])).unwrap();
    assert_eq!(j.send("r2", 2499, claim(1)).unwrap()["work"][0]["event"]["id"], "f");
    assert_eq!(j.send("r3", 2500, claim(1)).unwrap()["work"][0]["event"]["id"], "e");
    let list = |filter: Filter| -> Vec<String> { j.0.list(&filter).unwrap().into_iter().map(|l| l.event.id).collect() };
    let run = Filter { keys: [("run".into(), "a".into())].into(), limit: 9, ..Filter::default() };
    assert_eq!(list(run.clone()), ["e", "f"]);
    assert_eq!(list(Filter { limit: 1, ..run.clone() }), ["e"]);
    assert_eq!(list(Filter { after: 1, ..run.clone() }), ["f"]);
    assert_eq!(list(Filter { keys: [("run".into(), "a".into()), ("kind".into(), "L".into())].into(), ..run.clone() }), ["f"]);
    assert_eq!(list(Filter { consumer: Some("d".into()), ..run.clone() }), ["e"]);
    // A state scan starts at the consumer's open events, so even the first key must match.
    let consumer = Filter { consumer: Some("c".into()), ..run.clone() };
    let keys = [("kind".into(), "L".into())].into();
    assert_eq!(list(Filter { keys, state: Some(State::Leased), ..consumer.clone() }), ["f"]);
    let keys = [("kind".into(), "K".into()), ("run".into(), "b".into())].into();
    assert!(list(Filter { keys, ..consumer }).is_empty());
    assert_eq!(list(Filter { consumer: Some("c".into()), state: Some(State::Pending), ..run }), [""; 0]);

    let issue = |id: &str, item: &str| json!({"issue": {"id": id, "kind": "K", "item": item}});
    j.send("r4", 2500, json!([issue("x", "run/1"), issue("y", "run/2"), {"answer": {"command": "x", "state": "started"}}])).unwrap();
    let list = |states: &[&str]| -> Vec<String> {
        let filter = Filter { commands: states.iter().map(|s| s.to_string()).collect(), limit: 9, ..Filter::default() };
        j.0.list(&filter).unwrap().into_iter().map(|l| l.event.id).collect()
    };
    assert_eq!((list(&["started"]), list(&["recorded", "started"])), (vec!["x".to_owned()], vec!["x".to_owned(), "y".to_owned()]));
    j.send("r5", 2500, json!([record("l", json!({"item": "run", "latest": true}))])).unwrap();
    let items = |prefix: &str, after: &str, limit: usize| -> Vec<String> {
        j.0.items(prefix, after, limit).unwrap().into_iter().map(|item| item.item).collect()
    };
    assert_eq!(items("", "", 9), ["run", "run/1", "run/2"]);
    assert_eq!(items("run", "", 2), ["run", "run/1"]);
    assert_eq!(items("run", "prev", 2), ["run", "run/1"]);
    assert_eq!(items("run/", "run/1", 9), ["run/2"]);
    assert_eq!(items("s", "", 9), [""; 0]);
}

#[test]
fn an_impossible_history_is_refused() {
    let entry = |request: &str, at: u64, changes: Value| -> Entry {
        serde_json::from_value(json!({"at": at, "request": request, "asked": "0", "changes": changes})).unwrap()
    };
    let recorded = |event: &str| json!([{"recorded": {"event": {"id": event, "kind": "K", "item": "i", "data": 1}, "consumers": [{"name": "c"}]}}]);
    let leased = json!([{"leased": {"consumer": "c", "events": ["e"], "until": 9}}]);
    let pause = json!({"paused": {"generation": 1}});
    let cases = [
        ("an event twice", entry("r2", 5, recorded("e"))),
        ("a request twice", entry("r1", 5, recorded("f"))),
        ("time backwards", entry("r2", 4, recorded("f"))),
        ("work nobody has", entry("r2", 5, json!([{"leased": {"consumer": "d", "events": ["e"], "until": 9}}]))),
        ("a lease already expired", entry("r2", 9, leased.clone())),
        ("a lease while paused", entry("r2", 5, json!([pause, leased[0]]))),
        ("completion across a pause", entry("r2", 5, json!([
            leased[0], pause, {"activated": {"generation": 2}},
            {"settled": {"consumer": "c", "event": "e", "claim": "r2", "outcome": "done", "due": 0, "detail": null}}
        ]))),
        ("a result without a claim", entry("r2", 5, json!([{"settled": {
            "consumer": "c", "event": "e", "claim": "r1", "outcome": "done", "due": 0, "detail": null}}]))),
        ("a skipped generation", entry("r2", 5, json!([{"paused": {"generation": 2}}]))),
    ];
    for (why, impossible) in cases {
        let mut draft = Draft::new(Memory);
        draft.enter(0, &entry("r1", 5, recorded("e"))).unwrap();
        assert!(matches!(draft.enter(1, &impossible), Err(Fault::Damaged(_))), "accepted {why}");
    }
    let mut draft = Draft::new(Memory);
    draft.enter(0, &entry("r1", 5, recorded("e"))).unwrap();
    draft.enter(1, &entry("r2", 5, leased)).unwrap();
}

#[test]
fn a_malformed_request_is_invalid() {
    let send = |ask: Value| Journal::new().send("r", 0, json!([ask]));
    for ask in [
        json!({"claim": {"consumer": "a\tb", "seconds": 1}}),
        json!({"claim": {"consumer": "c", "seconds": 0}}),
        json!({"claim": {"consumer": "c", "seconds": 1, "event": "e", "group": "g"}}),
        record("e", json!({"keys": {"kind": "K"}})),
        record("", json!({})),
        json!({"settle": {"consumer": "c", "event": "e", "claim": "r", "outcome": "retry", "after": -1}}),
    ] {
        assert!(matches!(send(ask.clone()), Err(Fault::Invalid(_))), "{ask}");
    }
    // A misspelled option is an error, never ignored.
    let misspelled = json!({"id": "r", "changes": [{"claim": {"consumer": "c", "seconds": 1, "limt": 2}}]});
    assert!(serde_json::from_value::<Request>(misspelled).is_err());
    assert!(matches!(send(record("e", json!({}))), Ok(reply) if reply == json!({"changed": true, "event": "e", "seq": 1})));
}
