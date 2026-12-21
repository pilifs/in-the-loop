//! The same random requests through the writer's SQLite ledger and these rules.
//! Set LEDGER_CASES to compare more of them.
use itl_work::{Draft, Entry, Failed, Fault, Filter, Memory, Reply, Request, Rows, State};
use serde_json::{json, Value};
use std::{convert::Infallible, path::Path, process::{Command, Stdio}, rc::Rc};

type Step = (u64, Request, Option<Vec<Value>>);

/// Compare the fields the ledger answered. The rules say more in some replies.
fn agrees(expected: &Value, reply: &Reply) -> bool {
    let mut actual = serde_json::to_value(reply).unwrap();
    if let Some(work) = actual.get_mut("work").and_then(Value::as_array_mut) {
        for item in work {
            let previous = item["previous"].take();
            // A first try has nothing to report. The ledger says so with an empty object.
            *item = json!([item["event"]["id"], item["try"], if previous.is_null() { json!({}) } else { previous }]);
        }
    }
    expected.is_null() || expected.as_object().unwrap().iter().all(|(key, value)| &actual[key] == value)
}

fn play<S: Rows<Error = Infallible>>(draft: &mut Draft<S>, steps: &[Step], history: &mut Vec<String>) {
    for (now, request, expected) in steps {
        let decided = draft.decide(request, "", *now);
        let why = || format!("{}\nledger {expected:?}\nrules {decided:?}", serde_json::to_string(request).unwrap());
        assert_eq!(decided.is_ok(), expected.is_some(), "{}", why());
        assert!(!matches!(&decided, Err(Failed { fault: Fault::Damaged(_) | Fault::Invalid(_), .. })), "{}", why());
        let (Ok(decision), Some(expected)) = (&decided, expected) else { continue };
        assert_eq!(expected.len(), decision.replies.len(), "{}", why());
        assert!(expected.iter().zip(&decision.replies).all(|(e, r)| agrees(e, r)), "{}", why());
        if let Some(entry) = &decision.entry {
            draft.enter(history.len() as u64, entry).unwrap();
            draft.keep(history.len() as u64, Rc::new(entry.clone()));
            history.push(serde_json::to_string(entry).unwrap());
        }
    }
}

/// The present in the shape the oracle reports it.
fn state<S: Rows<Error = Infallible>>(draft: &Draft<S>, expected: &Value) -> Value {
    let list = |filter: Filter| -> Vec<String> {
        draft.list(&filter).unwrap().into_iter().map(|listed| listed.event.id).collect()
    };
    let events: Vec<_> = list(Filter { limit: usize::MAX, ..Filter::default() }).into_iter().map(|id| {
        let shown = draft.show(&id).unwrap().unwrap();
        let consumers: Vec<_> = shown.consumers.iter().map(|row| {
            let due = matches!(row.state, State::Pending | State::Retry).then(|| row.due.unwrap_or(0));
            json!([row.consumer, row.state, row.tries, row.detail, due, row.until])
        }).collect();
        let mut body = json!({"consumers": consumers});
        if let Some(command) = shown.command { body["command"] = json!([command.state, command.generation, command.answer]); }
        json!([id, body])
    }).collect();
    let items: serde_json::Map<_, _> = expected["items"].as_object().unwrap().keys().map(|item| {
        let now = draft.item(item).unwrap();
        (item.clone(), json!([now.generation, now.command.map(|c| c.event.id), now.latest.map(|e| e.event.id)]))
    }).collect();
    let progress: serde_json::Map<_, _> = draft.consumers().unwrap().into_iter().map(|consumer| {
        let p = draft.progress(&consumer).unwrap();
        (consumer, json!([p.outstanding, p.observed_through, p.next_outstanding, p.settled_through]))
    }).collect();
    let keys: Vec<_> = expected["keys"].as_array().unwrap().iter().map(|row| {
        let (key, value) = (row[0].as_str().unwrap().to_owned(), row[1].as_str().unwrap().to_owned());
        json!([key, value, list(Filter { keys: [(key.clone(), value.clone())].into(), limit: usize::MAX, ..Filter::default() })])
    }).collect();
    json!({"events": events, "items": items, "progress": progress, "keys": keys})
}

#[test]
fn random_requests_get_the_ledgers_answers() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    let cases = std::env::var("LEDGER_CASES").unwrap_or_else(|_| "60".into());
    let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("ledger_oracle.py");
    let oracle = Command::new("python3").arg(script).arg(&cases).stderr(Stdio::inherit()).output().unwrap();
    assert!(oracle.status.success());
    let lines = String::from_utf8(oracle.stdout).unwrap();
    assert_eq!(lines.lines().count().to_string(), cases);
    for (seed, line) in lines.lines().enumerate() {
        let (steps, expected): (Vec<Step>, Value) = serde_json::from_str(line).unwrap();
        let mut history = Vec::new();
        // The second half reads through to rows it did not make itself.
        let (first, second) = steps.split_at(steps.len() / 2);
        let mut base = Draft::new(Memory);
        play(&mut base, first, &mut history);
        let mut draft = Draft::new(&base);
        play(&mut draft, second, &mut history);
        assert_eq!(state(&draft, &expected), expected, "seed {seed}");

        let mut again = Draft::new(Memory);
        for (at, text) in history.iter().enumerate() {
            let entry: Entry = serde_json::from_str(text).unwrap();
            assert_eq!(&serde_json::to_string(&entry).unwrap(), text);
            again.enter(at as u64, &entry).unwrap();
            again.keep(at as u64, Rc::new(entry));
        }
        assert_eq!(state(&again, &expected), expected, "replayed seed {seed}");
    }
}
