//! Render only the collaboration facts already selected at the report's pins.
use crate::Result;
use serde_json::Value;
use std::{collections::BTreeMap, io::Write};

fn rows(value: &Value) -> &[Value] { value.as_array().map(Vec::as_slice).unwrap_or_default() }

// Pair seats, phases and fixed vocabulary. Never print arbitrary event text.
fn name(value: &Value) -> &str {
    value.as_str().filter(|s| !s.is_empty() && s.len() <= 80
        && s.bytes().all(|b| b.is_ascii_alphanumeric() || b"_-.".contains(&b))).unwrap_or("unknown")
}

fn oid(value: &Value) -> &str {
    value.as_str().filter(|s| matches!(s.len(), 40 | 64) && s.bytes().all(|b| b.is_ascii_hexdigit())).unwrap_or("unknown")
}

fn short(value: &Value) -> &str {
    let id = value.as_str().unwrap_or_default();
    let id = id.strip_prefix("landing-record/").unwrap_or(id);
    if id.len() >= 12 && id.bytes().all(|b| b.is_ascii_hexdigit()) { &id[..12] } else { "unknown" }
}

fn status(value: &Value) -> &str {
    match value.as_str() {
        Some(s @ ("reviewed" | "in reviewed range" | "not on record" | "unverified")) => s,
        _ => "unavailable",
    }
}

fn makers(report: &Value, out: &mut impl Write) -> Result<()> {
    // A source gap names a journal. It need not apply to every receipt in it.
    let show_journals = rows(&report["gaps"]).iter().any(|g| g["scope"] == "origin" && g["reason"] == "source-unverified");
    let mut known = false;
    for origin in rows(&report["origins"]) {
        let caller = &origin["receipt"]["caller"];
        if !caller["session"].is_string() { continue; }
        known = true;
        write!(out, "Maker      {} session {}  ·  ", name(&caller["client"]), short(&caller["session"]))?;
        if show_journals && caller["journal"].is_string() {
            write!(out, "receipt cites journal {}  ·  ", short(&caller["journal"]))?;
        }
        match caller["basis"].as_str() {
            Some("observed-call") => writeln!(out, "observed committing call {}", short(&caller["call"]))?,
            Some("worker-checkpoint") => {
                writeln!(out, "worker checkpoint  ·  committing call {}", short(&caller["call"]))?;
                worker(caller, out)?;
            }
            Some("managed-attempt") => writeln!(out, "managed attempt  ·  committing call unknown")?,
            _ => {
                let limit = match caller["gap"].as_str() {
                    Some("call-unconfirmed") => "unconfirmed",
                    Some("call-unavailable") => "unavailable",
                    _ => "unknown",
                };
                writeln!(out, "session only  ·  committing call {limit}")?;
            }
        }
        for turn in rows(&origin["turns"]) { writeln!(out, "  Turn     {}", short(turn))?; }
        match caller["gap"].as_str() {
            Some("launch-incomplete") => writeln!(out, "  Gap      Incomplete recording of this launch.")?,
            Some("turn-unavailable") => writeln!(out, "  Gap      Turn unavailable.")?,
            _ => {}
        }
    }
    if !known { writeln!(out, "Maker      not on record")?; }
    for origin in rows(&report["origins"]) {
        let caller = &origin["receipt"]["caller"];
        if caller["basis"] != "unavailable" { continue; }
        let reason = match caller["gap"].as_str() {
            Some("excluded") => "caller recording excluded",
            Some("service") => "service caller",
            Some("managed") => "managed run, caller unconfirmed",
            Some("session-unconfirmed") => "caller session unconfirmed",
            Some("invalid-observation") => "invalid caller observation",
            _ => "caller unavailable",
        };
        writeln!(out, "  Writer receipt {}  ·  {reason}", short(&origin["record"]))?;
    }
    for gap in rows(&report["gaps"]) {
        match (gap["scope"].as_str(), gap["reason"].as_str()) {
            (Some("writer"), Some("record-restarted")) =>
                writeln!(out, "Writer     Continuous history starts at the last restart.")?,
            (Some("writer"), Some("no-writer-record")) => writeln!(out, "Writer     No writer record found.")?,
            (Some("writer"), Some("writer-record-unavailable")) => writeln!(out, "Writer     Could not read the writer record.")?,
            (Some("writer"), Some("no-origin-receipt")) => writeln!(out, "Writer     No origin receipt for this commit.")?,
            (Some("writer"), Some("previous-boundary-unknown")) =>
                writeln!(out, "Writer     Previous boundary for recorded turns unknown.")?,
            (Some("writer"), Some("unavailable")) if gap["id"] == "descriptor" =>
                writeln!(out, "Writer     Could not read the writer descriptor.")?,
            (Some("writer"), _) => writeln!(out, "  Writer gap  {}", name(&gap["reason"]))?,
            (Some("origin"), Some("source-unverified")) =>
                writeln!(out, "  Gap      Could not verify a receipt against journal {}.", short(&gap["id"]))?,
            (Some("origin"), Some("worker-link-not-on-record")) =>
                writeln!(out, "  Gap      Worker call could not be verified.")?,
            _ => {}
        }
    }
    Ok(())
}

// A link is local to its journal. Expand colliding abbreviations without
// combining rows, even when the same command was linked again.
fn link_refs<'a>(report: &'a Value) -> impl Fn(&'a Value) -> &'a str {
    fn checked(value: &Value) -> &str {
        value.as_str().filter(|s| matches!(s.len(), 32 | 64) && s.bytes().all(|b| b.is_ascii_hexdigit())).unwrap_or("unknown")
    }
    let mut prefixes = BTreeMap::new();
    let fields = ["journal", "id", "session", "invocation", "withdrawn_by"];
    let ids = rows(&report["assertions"]).iter().flat_map(|link| fields.map(|key| &link[key]));
    let missing = rows(&report["gaps"]).iter()
        .filter(|g| matches!(g["scope"].as_str(), Some("assertions" | "journal"))).map(|g| &g["id"]);
    for id in ids.chain(missing).map(checked) {
        let Some(prefix) = id.get(..12) else { continue };
        let unique = prefixes.entry(prefix).or_insert(Some(id));
        if *unique != Some(id) { *unique = None; }
    }
    move |value| {
        let id = checked(value);
        let Some(prefix) = id.get(..12) else { return id };
        if prefixes.get(prefix).is_some_and(Option::is_some) { prefix } else { id }
    }
}

fn links(report: &Value, out: &mut impl Write) -> Result<()> {
    let links = rows(&report["assertions"]);
    let incomplete = rows(&report["gaps"]).iter().any(|gap|
        matches!(gap["scope"].as_str(), Some("assertions" | "journal" | "registry")));
    write!(out, "Contribution links  ")?;
    if incomplete { write!(out, "lookup incomplete  ·  ")?; }
    if links.is_empty() {
        writeln!(out, "none found in available records")?;
    } else {
        let withdrawn = links.iter().filter(|a| !a["withdrawn_by"].is_null()).count();
        writeln!(out, "{} active  ·  {withdrawn} withdrawn", links.len() - withdrawn)?;
    }
    let id = link_refs(report);
    for gap in rows(&report["gaps"]) {
        match gap["scope"].as_str() {
            Some("assertions") => writeln!(out, "  Could not check journal {} for links.", id(&gap["id"]))?,
            Some("journal") => writeln!(out, "  Journal {} unavailable. Its links could not be checked.", id(&gap["id"]))?,
            Some("registry") => writeln!(out, "  Could not discover all journals in this repository.")?,
            _ => {}
        }
    }
    if links.is_empty() { return Ok(()); }
    for group in links.chunk_by(|a, b| a["journal"] == b["journal"]) {
        writeln!(out, "  Journal  {}", id(&group[0]["journal"]))?;
        for link in group {
            let withdrawal = &link["withdrawn_by"];
            let state = if withdrawal.is_null() { "active" } else { "withdrawn" };
            write!(out, "    Position {}  ·  link {}  ·  {state:<9}  ", link["offset"].as_u64().unwrap_or_default(), id(&link["id"]))?;
            if link["invocation"].is_null() {
                write!(out, "whole session {}", id(&link["session"]))?;
            } else {
                write!(out, "command {} in session {}", id(&link["invocation"]), id(&link["session"]))?;
            }
            if !withdrawal.is_null() { write!(out, "  ·  withdrawal {}", id(withdrawal))?; }
            writeln!(out)?;
        }
    }
    writeln!(out, "  Contribution links do not identify the committing call.")?;
    Ok(())
}

fn object(report: &Value, out: &mut impl Write) -> Result<()> {
    let git = &report["git"];
    if git.is_object() {
        writeln!(out, "Tree       {}", oid(&git["tree"]))?;
        for parent in rows(&git["parents"]) { writeln!(out, "Parent     {}", oid(parent))?; }
        for entry in rows(&git["observations"]) {
            writeln!(out, "Git commit  {}  ·  journal {}  ·  record {}",
                short(&entry["operation"]), short(&entry["journal"]), short(&entry["record"]))?;
        }
    } else { writeln!(out, "Git object unavailable")?; }
    let coverage = &report["coverage"];
    writeln!(out, "Snapshot   {} read  ·  {} capture", name(&coverage["freshness"]), name(&coverage["capture"]))?;
    makers(report, out)?;
    if rows(&report["predecessors"]).is_empty() { writeln!(out, "Predecessor  not on record")?; }
    for row in rows(&report["predecessors"]) {
        let (action, record) = match row["basis"].as_str() {
            Some("post-rewrite") => (name(&row["action"]), short(&row["record"])),
            Some("jj-evolog") => ("jj rewrite", short(&row["operation"])),
            Some("writer-line") => ("line replacement", short(&row["record"])),
            _ => continue,
        };
        writeln!(out, "Predecessor  {}  ·  {action}  ·  record {record}", oid(&row["commit"]))?;
    }
    for gap in rows(&report["gaps"]) {
        if matches!(gap["scope"].as_str(), Some("git" | "rewrite" | "shared")) {
            writeln!(out, "  Gap      {}  ·  {}", name(&gap["scope"]), name(&gap["reason"]))?;
        }
    }
    Ok(())
}

fn reviews(report: &Value, out: &mut impl Write) -> Result<()> {
    writeln!(out, "Review status  {}", status(&report["coverage"]["review"]))?;
    let mut history = Vec::new();
    for (key, label) in [("reviews", ""), ("review_history", "other line, excluded from coverage"),
                         ("review_activity", "review activity")] {
        history.extend(rows(&report[key]).iter().map(|r| (r, label)));
    }
    history.sort_by_key(|(r, _)| r["seq"].as_u64());
    for (r, label) in history {
        let scope = match (label, r["relation"].as_str()) {
            (_, Some("unverified")) => "unverified range, excluded from coverage",
            ("", Some("later")) => "later range",
            ("", Some("head")) => "this head",
            ("", Some("in-range")) => "includes this commit",
            ("", Some("earlier")) => "earlier head",
            ("", Some("incoming")) => "incoming change",
            ("", Some("resolution")) => "merge resolution",
            _ => label,
        };
        writeln!(out, "  #{}  {}  ·  {} / {}  ·  {}  ·  {}  ·  event {}",
            r["seq"].as_u64().unwrap_or_default(), name(&r["reviewer"]), name(&r["round"]), name(&r["phase"]),
            name(&r["state"]), scope, short(&r["event"]))?;
        writeln!(out, "    {}..{}", oid(&r["base"]), oid(&r["head"]))?;
    }
    if !rows(&report["reviews"]).is_empty() {
        writeln!(out, "  A completed review records the range. The pair journal gives no approval verdict.")?;
    }
    for gap in rows(&report["gaps"]) {
        if gap["scope"] == "review" && gap["reason"] != "not-on-record" {
            writeln!(out, "  Review gap  {}", name(&gap["reason"]))?;
        }
    }
    Ok(())
}

fn changes(report: &Value, out: &mut impl Write) -> Result<()> {
    for delta in rows(&report["changes"]) {
        let commits = rows(&delta["commits"]).len();
        writeln!(out, "After review  {}..{}  ·  {commits} commit{}",
            oid(&delta["after"]), oid(&delta["head"]), if commits == 1 { "" } else { "s" })?;
        let later = rows(&delta["later_reviews"]);
        if !later.is_empty() {
            writeln!(out, "  Later review events  {}", later.iter().map(short).collect::<Vec<_>>().join(", "))?;
        }
        let uncovered = rows(&delta["uncovered"]);
        if !rows(&delta["unverified"]).is_empty() {
            writeln!(out, "  Coverage unverified for part of this range")?;
        } else if !uncovered.is_empty() {
            writeln!(out, "  Uncovered  {}", uncovered.iter().map(short).collect::<Vec<_>>().join(", "))?;
        } else if commits > 0 && !later.is_empty() {
            writeln!(out, "  The added work is covered by later review.")?;
        } else if commits > 0 {
            writeln!(out, "  Coverage was already on record.")?;
        }
    }
    for change in rows(&report["followups"]) {
        let reviewers = rows(&change["reviewers"]).iter().map(name).collect::<Vec<_>>();
        let review = if reviewers.is_empty() { "review not on record".into() } else { format!("reviewed by {}", reviewers.join(", ")) };
        writeln!(out, "Follow-up  {} after {}  ·  {review}", short(&change["commit"]), short(&change["after"]))?;
    }
    for change in rows(&report["corrections"]) {
        writeln!(out, "Correction  {} → {}  ·  {} recorded a decision on the later change",
            short(&change["earlier"]), short(&change["commit"]), name(&change["seat"]))?;
    }
    for merge in rows(&report["merges"]) {
        let kind = match merge["kind"].as_str() {
            Some("writer-generated") => "writer-generated merge",
            Some("recorded-resolution") => "recorded merge resolution",
            _ => "merge, resolution method unknown",
        };
        writeln!(out, "Merge      {}  ·  {kind}  ·  review status {}", short(&merge["commit"]), status(&merge["review"]))?;
    }
    Ok(())
}

fn worker(caller: &Value, out: &mut impl Write) -> Result<()> {
    writeln!(out, "  Worker   {}  ·  attempt {}  ·  checkpoint {}", short(&caller["launch"]),
        short(&caller["attempt"]), short(&caller["checkpoint"]))?;
    writeln!(out, "  Tool     {} → {}  ·  {}", short(&caller["call"]), short(&caller["finish"]), name(&caller["status"]))?;
    Ok(())
}

fn submissions(report: &Value, out: &mut impl Write) -> Result<()> {
    writeln!(out, "{}  ·  worker submissions", report["job"].as_str().unwrap_or_default())?;
    if rows(&report["submissions"]).is_empty() { writeln!(out, "Submitter  not on record")?; }
    for row in rows(&report["submissions"]) {
        let caller = &row["caller"];
        writeln!(out, "Submitter  {} {}  ·  turn {}  ·  {}  ·  submission {}", name(&caller["client"]),
            short(&caller["session"]), short(&caller["turn"]), name(&row["action"]), short(&row["submission"]))?;
        worker(caller, out)?;
    }
    for gap in rows(&report["gaps"]) { writeln!(out, "  Gap      {}", name(&gap["reason"]))?; }
    Ok(())
}

pub(crate) fn since(delta: &Value, out: &mut impl Write) -> Result<()> {
    for (key, label) in [("before", "Saved"), ("current", "Current")] {
        let side = &delta[key];
        let reviews = rows(&side["reviews"]);
        writeln!(out, "{label:<8} {}  ·  {}  ·  {} review reports",
            oid(&side["commit"]), status(&side["review"]), reviews.len())?;
        for r in reviews.iter().rev().take(2) {
            writeln!(out, "  {}  ·  {}/{}/{}  ·  event {}  ·  {}..{}", name(&r["reviewer"]),
                name(&r["team"]), name(&r["round"]), name(&r["phase"]), short(&r["event"]),
                oid(&r["base"]), oid(&r["head"]))?;
        }
    }
    match delta["relation"].as_str() {
        Some("same") => writeln!(out, "Same commit. No new commits.")?,
        Some("descendant") => writeln!(out, "{} added commits  ·  {} joined through other parents",
            rows(&delta["added"]).len(), rows(&delta["joined"]).len())?,
        _ => writeln!(out, "Reopen the full current change. No verified path from the saved commit (rewrite, sibling or unavailable history).")?,
    }
    writeln!(out, "Newly visible  {} completed reviews  ·  {} activity events  ·  {} advice decisions",
        rows(&delta["new_review_events"]).len(), rows(&delta["new_activity_events"]).len(),
        rows(&delta["new_advice_events"]).len())?;
    for (key, label) in [("unverified","Verify coverage"), ("uncovered","Review missing"),
                         ("newly_uncovered","Newly uncovered"), ("newly_covered","Newly covered")] {
        if delta[key].is_null() { continue; }
        let ids = rows(&delta[key]);
        write!(out, "{label} ({})", ids.len())?;
        for commit in ids.iter().take(4) { write!(out, "  {}", oid(commit))?; }
        writeln!(out)?;
    }
    let now = &delta["current"];
    let merges = rows(&now["scope"]).iter().filter(|row| row["merge"].is_string()).collect::<Vec<_>>();
    for row in merges.iter().take(3) {
        let events = rows(&row["events"]).iter().take(2).map(short).collect::<Vec<_>>();
        writeln!(out, "Merge  {}  ·  {}  ·  {}  {}", oid(&row["commit"]), name(&row["merge"]),
            name(&row["state"]), events.join(", "))?;
    }
    let gaps = rows(&now["gaps"]);
    writeln!(out, "{} merges  ·  {} current evidence gaps", merges.len(), gaps.len())?;
    for gap in gaps.iter().take(3) { writeln!(out, "  {}  ·  {}", name(&gap["scope"]), name(&gap["reason"]))?; }
    writeln!(out, "Use --json for all IDs and ranges. Review records establish neither approval nor writer inclusion.")?;
    Ok(())
}

pub(crate) fn print(report: &Value, out: &mut impl Write) -> Result<()> {
    if report["job"].is_string() { return submissions(report, out); }
    writeln!(out, "{}  ·  collaboration", oid(&report["commit"]))?;
    if report["snapshot"]["rules"].as_u64().unwrap_or(0) >= 3 {
        object(report, out)?;
        links(report, out)?;
    }
    reviews(report, out)?;
    changes(report, out)?;
    for contribution in rows(&report["contributions"]) {
        let kind = match contribution["kind"].as_str() {
            Some("accepted-fix") => "accepted fix",
            Some("reviewer-change") => "reviewer change",
            Some("worker-change") => "worker change",
            _ => "change",
        };
        writeln!(out, "Prepared   {}  ·  {}  ·  {kind}  ·  record {}", short(&contribution["commit"]),
            name(&contribution["seat"]), short(&contribution["record"]))?;
    }
    let advice = rows(&report["advice"]);
    if !advice.is_empty() {
        writeln!(out, "Advice     Decisions record intent. Inclusion requires separate evidence.")?;
        let fields = ["sender", "recipient", "decision", "revision", "scope", "advice_revision", "decision_revision"];
        for group in advice.chunk_by(|a, b| fields.iter().all(|&k| a[k] == b[k])) {
            let row = &group[0];
            let scope = match (&row["advice_revision"], &row["decision_revision"]) {
                (a, d) if a.is_string() && d.is_string() && a != d => format!("advice on {}  ·  decision on {}", short(a), short(d)),
                _ if row["scope"] == "revision" => format!("revision {}", short(&row["revision"])),
                _ => "assignment".into(),
            };
            let ids = group.iter().map(|r| short(&r["advice"])).collect::<Vec<_>>().join(", ");
            writeln!(out, "  {} → {}  ·  {}  ·  {scope}  ·  {ids}", name(&row["sender"]), name(&row["recipient"]), name(&row["decision"]))?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn text(report: &Value) -> String {
        let mut out = vec![];
        print(report, &mut out).unwrap();
        String::from_utf8(out).unwrap()
    }

    // guards: esc-5cae719fd4a44022860bd8224b5ee53c
    #[test]
    fn a_missing_maker_keeps_the_reason_on_its_receipt() {
        for (gap, reason) in [
            ("unavailable", "caller unavailable"),
            ("excluded", "caller recording excluded"),
            ("service", "service caller"),
            ("managed", "managed run, caller unconfirmed"),
            ("session-unconfirmed", "caller session unconfirmed"),
            ("invalid-observation", "invalid caller observation"),
        ] {
            let report = json!({"snapshot":{"rules":3}, "origins":[{"record":"a".repeat(40),
                "receipt":{"caller":{"basis":"unavailable","gap":gap}}}]});
            let shown = text(&report);
            assert!(shown.contains("Maker      not on record"));
            assert!(shown.contains(&format!("Writer receipt aaaaaaaaaaaa  ·  {reason}")), "{gap}: {shown}");
        }
    }

    // guards: esc-11171aed74c64b30bce648eb74e966ed
    #[test]
    fn a_gap_names_the_source_that_could_not_be_checked() {
        let (known, missing) = (format!("{:064x}", 1), format!("{:064x}", 2));
        let report = json!({"snapshot":{"rules":3}, "assertions":[
            {"journal":known,"offset":1,"id":"a".repeat(32),"session":"b".repeat(32)}
        ], "gaps":[{"scope":"journal","id":missing,"reason":"unavailable"},
            {"scope":"registry","reason":"discovery-incomplete"},
            {"scope":"writer","id":"descriptor","reason":"unavailable"}]});
        let shown = text(&report);
        assert!(shown.contains("lookup incomplete") && shown.contains("1 active"));
        assert!(shown.contains(&format!("Journal {missing} unavailable")), "{shown}");
        assert!(shown.contains(&format!("Journal  {known}")));
        assert!(shown.contains("Could not discover all journals"));
        assert!(shown.contains("Could not read the writer descriptor."));
    }

    #[test]
    fn links_keep_journal_and_assertion_identity_when_prefixes_collide() {
        let journal = |n: u64| format!("{n:064x}");
        let id = |n: u64| format!("{n:032x}");
        let link = |stream, offset, key, withdrawal: Option<String>| json!({
            "journal":journal(stream),"offset":offset,"id":id(key),"invocation":id(3),
            "session":id(4),"withdrawn_by":withdrawal,"label":"private-label"
        });
        let report = json!({"snapshot":{"rules":3}, "assertions":[
            link(1, 6, 1, Some(id(5))), link(1, 9, 2, None), link(2, 6, 1, None)
        ], "gaps":[{"scope":"assertions","id":journal(3),"reason":"unverified-suffix"}]});
        let shown = text(&report);
        assert!(shown.contains("lookup incomplete") && shown.contains("2 active  ·  1 withdrawn"), "{shown}");
        assert!(shown.contains(&format!("Could not check journal {}", journal(3))));
        for n in [1, 2] { assert!(shown.contains(&format!("Journal  {}", journal(n)))); }
        assert_eq!(shown.matches(&format!("Position 6  ·  link {}", id(1))).count(), 2);
        assert!(shown.contains(&format!("link {}  ·  active", id(2))));
        assert!(shown.contains(&format!("withdrawal {}", id(5))));
        assert!(!shown.contains("private-"));
    }

    #[test]
    fn an_observed_session_leaves_the_call_open_even_with_a_recorded_review_call() {
        let report = json!({"snapshot":{"rules":3}, "coverage":{"review":"reviewed",
            "freshness":"incomplete","capture":"partial"},
            "origins":[{"receipt":{"caller":{"basis":"observed-session","session":"a".repeat(32),
                "client":"codex","gap":"call-unconfirmed","journal":"b".repeat(64)}}}],
            "reviews":[{"seq":1,"reviewer":"Checker","round":"r","phase":"one","state":"reviewed",
                "base":"1".repeat(40),"head":"2".repeat(40),"event":"3".repeat(32),"relation":"head","call":"c".repeat(32)}],
            "calls":[{"state":"recorded","id":"c".repeat(32)}],"assertions":[],
            "gaps":[{"scope":"origin","reason":"source-unverified","id":"b".repeat(64)},
                {"scope":"journal","reason":"unavailable","id":"d".repeat(64)}]});
        let shown = text(&report);
        assert!(shown.contains("session only  ·  committing call unconfirmed") && !shown.contains("cccccccccccc"));
        assert!(shown.contains("Could not verify a receipt against journal bbbbbbbbbbbb."));
        assert!(shown.contains("lookup incomplete") && shown.contains("Review status  reviewed"));
    }

    #[test]
    fn a_current_read_can_have_a_restart_and_a_receipt_without_a_caller() {
        let mut report = json!({"commit":"a".repeat(40),"snapshot":{"rules":3},
            "coverage":{"freshness":"current","capture":"partial","review":"not on record"},
            "origins":[{"record":"b".repeat(40),"receipt":{"caller":{"basis":"unavailable","gap":"unavailable"}}}],
            "assertions":[], "gaps":[{"scope":"writer","reason":"record-restarted"},
                {"scope":"origin","reason":"incomplete-caller","id":"b".repeat(40)}]});
        let shown = text(&report);
        assert!(shown.contains("current read  ·  partial capture") && shown.contains("Maker      not on record"));
        assert!(shown.contains("Writer receipt bbbbbbbbbbbb  ·  caller unavailable"));
        assert!(shown.contains("Continuous history starts at the last restart."));
        assert!(!shown.contains("lookup incomplete"));

        // The earlier rules only rendered review evidence, even with writer facts in the snapshot.
        report["snapshot"]["rules"] = 2.into();
        assert_eq!(text(&report), format!("{}  ·  collaboration\nReview status  not on record\n", "a".repeat(40)));
    }
}
