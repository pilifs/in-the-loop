//! Render only the collaboration facts already selected at the report's pins.
use crate::Result;
use serde_json::Value;
use std::io::Write;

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
    let mut known = false;
    for origin in rows(&report["origins"]) {
        let caller = &origin["receipt"]["caller"];
        if !caller["session"].is_string() { continue; }
        known = true;
        write!(out, "Maker      {} {}  ·  {}", name(&caller["client"]), short(&caller["session"]), name(&caller["basis"]))?;
        if caller["call"].is_string() { write!(out, "  ·  call {}", short(&caller["call"]))?; }
        writeln!(out)?;
        if caller["basis"] == "worker-checkpoint" { worker(caller, out)?; }
        for turn in rows(&origin["turns"]) { writeln!(out, "  Turn     {}", short(turn))?; }
    }
    if !known { writeln!(out, "Maker      not on record")?; }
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
        if matches!(gap["scope"].as_str(), Some("git" | "rewrite" | "journal" | "registry" | "shared")) {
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

pub(crate) fn print(report: &Value, out: &mut impl Write) -> Result<()> {
    if report["job"].is_string() { return submissions(report, out); }
    writeln!(out, "{}  ·  collaboration", oid(&report["commit"]))?;
    if report["snapshot"]["rules"].as_u64().unwrap_or(0) >= 3 { object(report, out)?; }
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
