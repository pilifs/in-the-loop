//! Pure views of local observations. No provider lookup and no effect runner.
use crate::Result;
use itl_local::Store;
use itl_standard::{Client, Id, Invocation, View};

pub fn issues(view: &View) {
    for (offset, id, issue) in view.issues() {
        if *issue == itl_standard::Decision::Opaque {
            if let Some(itl_standard::Fact::Extension { topic, .. }) = view.record(*id).map(|r| &r.fact) {
                match *topic {
                    itl_local::DETAIL | itl_local::APPLICATION => continue,
                    _ => println!("extension at {offset}  {id}  see itl impact for declared inputs"),
                }
            }
        } else {
            println!("incomplete evidence at {offset}  {id}  {issue:?}");
        }
    }
}

pub fn invocation(view: &View, row: &Invocation) {
    let agent = view.session(row.session).unwrap();
    let status = row.outcome.map(|x| format!("{x:?}")).unwrap_or_else(|| "completion unknown".into());
    println!("session {}  invocation {}  {:?}  agent {}  {}{}",
        row.session, row.id, agent.client, agent.id, status, if row.gap { "  capture gap" } else { "" });
    let base = row.base.as_ref().map(ToString::to_string).unwrap_or_else(|| "unknown".into());
    let file = row.instructions.map(itl_engine::digest_hex).unwrap_or_else(|| "unknown".into());
    println!("  started {} ms since epoch  base {base}  instructions {file}", row.at_ms);
}

pub fn replay(store: &Store) -> Result<()> {
    let details = crate::sessions::Details::read(store)?;
    let view = store.view();
    println!("{} verified events", store.count());
    for row in view.invocations() { invocation(view, row); }
    for claim in view.claims() {
        println!("{}  session {}  {:?} assertion {}{}", claim.commit, claim.session,
            claim.source, claim.id, claim.withdrawn_by.map(|id| format!("  withdrawn by {id}")).unwrap_or_default());
    }
    for (id, link) in details.links {
        let state = if link.withdrawn { "withdrawn" } else { "active" };
        println!("{}  invocation {}  {state} Operator assertion {id}", link.commit, link.invocation);
    }
    issues(view);
    crate::events::read(store, false)
}

fn difference<T: Eq>(a: Option<T>, b: Option<T>) -> &'static str {
    match (a, b) {
        (Some(x), Some(y)) => if x == y { "same" } else { "changed" },
        _ => "unknown",
    }
}

pub fn compare(view: &View, ids: &[&str]) -> Result<()> {
    let find = |id: Id| view.invocations().find(|row| row.id == id).ok_or("unknown invocation");
    let (a, b) = match ids {
        [] => {
            let mut rev = view.invocations().rev();
            let b = rev.next().ok_or("record two invocations with itl run first")?;
            (rev.next().ok_or("record a second invocation with itl run first")?, b)
        }
        [left, right] => (find(left.parse()?)?, find(right.parse()?)?),
        _ => return Err("expected itl compare [FROM_INVOCATION TO_INVOCATION]".into()),
    };
    invocation(view, a);
    invocation(view, b);
    let client = |row: &Invocation| view.session(row.session).map(|agent| agent.client)
        .filter(|kind| *kind != Client::Other);
    println!("instruction file {}  starting commit {}  client {}  outcome {}",
        difference(a.instructions, b.instructions), difference(a.base.as_ref(), b.base.as_ref()),
        difference(client(a), client(b)), difference(a.outcome, b.outcome));
    println!("A fingerprint measures the selected bytes. Whether the agent read or followed them is unknown.");
    issues(view);
    Ok(())
}
