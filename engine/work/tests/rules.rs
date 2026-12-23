//! What the rules promise beyond the writer's ledger: safe repeats, pauses,
//! recorded time and refusal of a history that could not have happened.
use itl_work::{Draft, Entry, Failed, Fault, Filter, Memory, Reason, Request, Shown, State};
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
fn grouped_claims_use_the_first_due_event_and_renew_each_match_once() {
    for group in ["kind", "item", "run"] {
        let mut j = Journal::new();
        let event = |id, kind, item, run, after| record(id, json!({
            "kind": kind, "item": item, "keys": {"run": run}, "consumers": [{"name": "c", "after": after}],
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
        // Renewing for zero seconds expires the work immediately. A duplicate
        // must not attempt to renew the now expired lease a second time.
        let renew = json!([{"renew": {"consumer": "c", "events": ["last", "first", "last"], "claim": "r2", "seconds": 0}}]);
        assert_eq!(j.send("r3", 1, renew).unwrap()["events"], json!(["last", "first"]));
        assert_eq!(j.send("r4", 1, claim(1)).unwrap()["work"][0]["event"]["id"], "first");
    }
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
fn delayed_work_waits_and_items_are_listed_by_name() {
    let mut j = Journal::new();
    let later = json!({"consumers": ["d", {"name": "c", "after": 1.5}]});
    j.send("r1", 1000, json!([record("e", later), record("f", json!({}))])).unwrap();
    assert_eq!(j.send("r2", 2499, claim(1)).unwrap()["work"][0]["event"]["id"], "f");
    assert_eq!(j.send("r3", 2500, claim(1)).unwrap()["work"][0]["event"]["id"], "e");

    let issue = |id: &str, item: &str| json!({"issue": {"id": id, "kind": "K", "item": item}});
    j.send("r4", 2500, json!([issue("x", "run/1"), issue("y", "run/2"), record("l", json!({"item": "run", "latest": true}))])).unwrap();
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
fn every_filter_finds_what_a_full_scan_would() {
    let mut j = Journal::new();
    let consumers: [&[&str]; 3] = [&["c"], &["c", "d"], &["d"]];
    for n in 0..16 {
        let (kind, item, run) = (["K", "L"][n % 2], ["i", "j", "k"][n % 3], ["a", "b"][n / 2 % 2]);
        let consumers = if n % 5 == 4 { &[] } else { consumers[n % 3] };
        let event = json!({"id": n.to_string(), "kind": kind, "item": item, "keys": {"run": run}, "consumers": consumers});
        j.send(&format!("record {n}"), 0, json!([if n % 4 < 2 { json!({"issue": event}) } else { json!({"record": event}) }])).unwrap();
    }
    // Leave the oldest work of each consumer in one of the possible states.
    for (n, outcome) in ["done", "blocked", "waiting", "retry", "done", "blocked"].into_iter().enumerate() {
        let (id, consumer) = (format!("claim {n}"), ["c", "d"][n % 2]);
        let taken = j.send(&id, 0, json!([{"claim": {"consumer": consumer, "seconds": 9}}])).unwrap();
        let event = &taken["work"][0]["event"]["id"];
        j.send(&format!("settle {n}"), 0, json!([{"settle": {"consumer": consumer, "event": event, "claim": id, "outcome": outcome, "after": 9}}])).unwrap();
    }
    j.send("claim", 0, claim(9)).unwrap();
    j.send("answer", 0, json!([{"answer": {"command": "4", "state": "started"}}, {"answer": {"command": "5", "state": "completed"}}])).unwrap();

    let all = j.0.list(&Filter { limit: usize::MAX, ..Filter::default() }).unwrap();
    let scan = |filter: &Filter| -> Vec<Shown> {
        let Filter { consumer, state, commands, keys, after, limit } = filter;
        let mut found: Vec<_> = all.iter().filter(|e| e.seq > *after)
            .filter(|e| commands.is_empty() || e.command.as_ref().is_some_and(|c| commands.contains(&c.state)))
            .filter(|e| keys.iter().all(|(name, value)| value == match name.as_str() {
                "kind" => &e.event.kind, "item" => &e.event.item, name => &e.event.keys[name]
            })).cloned().collect();
        if let Some(consumer) = consumer {
            for e in &mut found { e.consumers.retain(|c| c.consumer == *consumer && state.is_none_or(|state| c.state == state)); }
            found.retain(|e| !e.consumers.is_empty());
        }
        found.truncate(*limit);
        found
    };
    let states = [State::Pending, State::Leased, State::Retry, State::Blocked, State::Waiting, State::Done];
    let mut matched = [0; 6];
    let sides = ["c", "d", "nobody"].map(|name| states.map(|state| (Some(name), Some(state))).into_iter().chain([(Some(name), None)]));
    for (consumer, state) in sides.into_iter().flatten().chain([(None, None)]) {
        for keys in [&[][..], &[("run", "a")], &[("kind", "K")], &[("kind", "L"), ("run", "b")], &[("item", "i"), ("run", "a")], &[("run", "none")]] {
            for commands in [&[][..], &["recorded"], &["started", "completed"]] {
                for (after, limit) in [(0, usize::MAX), (3, 2)] {
                    let filter = Filter {
                        consumer: consumer.map(str::to_owned), state, after, limit, commands: commands.iter().map(|s| s.to_string()).collect(),
                        keys: keys.iter().map(|(name, value)| (name.to_string(), value.to_string())).collect(),
                    };
                    let expected = scan(&filter);
                    if let Some(state) = state { matched[state as usize] += expected.len(); }
                    assert_eq!(j.0.list(&filter).unwrap(), expected, "{filter:?}");
                }
            }
        }
    }
    assert!(!matched.contains(&0), "a state never matched: {matched:?}");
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
