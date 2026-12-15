#!/usr/bin/env python3
"""Read the proof backlog in this checkout. See llm-dlc/proof-backlog.md for the counting rules."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import backlog_campaigns
import backlog_links
import backlog_observations
import backlog_projects
import backlog_targets
import review_candidates

ROOT = Path(__file__).resolve().parents[2]
COLLECTIONS = ("targets", "projects", "observations", "casebook")
ACTIONS = ("decided", "conditional", "replay", "capability", "strengthen", "setup",
           "clarify", "control", "protected", "reconcile")


def summarize(groups):
    summary = {}
    for key, rows in groups.items():
        summary[key] = dict(rows=len(rows), historicalOpen=sum(r["open"] for r in rows),
                            dispositions=Counter(r["disposition"] for r in rows))
    targets = groups["targets"]
    summary["targets"].update(examples=len({r["example"] for r in targets}),
                              routes=Counter(r["routeClass"] for r in targets),
                              ordinary=Counter(r["route"] for r in targets if r["routeClass"] == "ordinary"),
                              openDispositions=Counter(r["disposition"] for r in targets if r["open"]))
    projects = groups["projects"]
    finite = "finite original JVM"
    summary["projects"].update(
        general=sum(r["general"] for r in projects),
        withIntentControl=sum(r["matchedIntentControl"] for r in projects),
        checkedSetup=Counter(r["setupLevel"] for r in projects if r.get("setupLevel")),
        candidates=Counter(r["candidate"] for r in projects if r["candidate"] and r["disposition"] == "strengthen"),
        namedControl=sum(bool(r.get("namedControlMatched")) for r in projects),
        openSide=sum(any(s.get("kind") == "open" for s in r["sides"].values()) for r in projects),
        finiteSide=sum(any(s.get("kind") == finite for s in r["sides"].values()) for r in projects),
        finiteBoth=sum(len(r["sides"]) == 2 and all(s.get("kind") == finite for s in r["sides"].values())
                       for r in projects),
        matchedBoth=sum(backlog_projects.matched(r) for r in projects))
    obs = groups["observations"]
    summary["observations"].update(examples=len({r["example"] for r in obs}),
                                   questions=Counter(r["kind"] for r in obs),
                                   alsoReviewed=sorted({r["example"] for r in obs if r["relatedReviews"]}))
    summary["casebook"]["native"] = Counter(r["profiles"]["native"]["disposition"] for r in groups["casebook"])
    return summary


def inventory(root=ROOT):
    root = root.resolve()
    issues, pending, reported = [], [], []
    cache = {}
    campaigns = backlog_campaigns.campaigns(root, issues, cache=cache)
    targets, catalogue = backlog_targets.collect(root, issues, campaigns, cache=cache)
    projects = backlog_projects.collect(root, issues, pending, reported)
    observations = backlog_observations.collect(root, issues)
    protected = backlog_links.reconcile(root, targets, projects, observations, issues)
    groups = dict(targets=targets, projects=projects, observations=observations,
                  casebook=backlog_observations.casebook(root, issues))
    seen = set()
    for key, rows in groups.items():
        for row in rows:
            row["collection"] = key
            if row["id"] in seen:
                issues.append("duplicate identity " + row["id"])
            seen.add(row["id"])
            row["evidence"] = sorted(set(row["evidence"]))
            for ref in row["evidence"]:
                path = Path(ref)
                if path.is_absolute() or ".." in path.parts or not (root / ref).is_file():
                    issues.append(f"{row['id']}: missing evidence file {ref}")
    summary = summarize(groups)
    summary["targets"]["catalogued"] = len(catalogue)
    summary["projects"].update(reported=len(reported), pending=len(pending))
    return {"schema": "proof-backlog/v1", "summary": summary,
            "rows": [r for rows in groups.values() for r in rows],
            "pendingReviews": pending, "cataloguedTargets": catalogue,
            "protections": protected, "issues": sorted(issues)}


def label(row):
    if row.get("example"):
        return row["example"]
    if row.get("url"):
        return row["url"].removeprefix("https://github.com/").replace("/pull/", " #") + (
            " / " + row["assessment"] if row.get("assessment") else "")
    return row["task"] + " / " + str(row.get("measurement") or row["unit"])


def _terms(value):
    if isinstance(value, str):
        if value:
            yield value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield str(value)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _terms(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _terms(item)


def select(rows, args):
    needle = args.search.casefold() if args.search else None
    for row in rows:
        if args.collection and row["collection"] != args.collection:
            continue
        if args.open and not row["open"]:
            continue
        if args.example and row.get("example") != args.example:
            continue
        if args.claim and row["claim"] != args.claim:
            continue
        if args.disposition and row["disposition"] != args.disposition:
            continue
        if args.candidate and (row.get("candidate") != args.candidate or row["disposition"] != "strengthen"):
            continue
        if needle is not None:
            fields = (label(row), row["id"], row["statement"], row.get("url"), row.get("entry"),
                      row.get("blocker"), row["reason"], row.get("gapIds"), row.get("findings"),
                      row.get("priorOwner"), row.get("unit"), row.get("candidates"), row.get("maintainerQuestions"), row.get("retry"))
            if needle not in " ".join(_terms(fields)).casefold():
                continue
        yield row


def _counts(counts):
    return ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) or "none"


def overview(doc):
    s = doc["summary"]
    t, p, o, b = (s[k] for k in COLLECTIONS)
    lines = ["# Proof backlog", "",
             "Each collection counts its own registrations. A disposition suggests the next action.",
             "Historical open flags remain visible after a later decision.", "",
             "| Collection | Rows | Historically open | " + " | ".join(ACTIONS) + " |",
             "|" + "---|" * (3 + len(ACTIONS))]
    for key, count in s.items():
        cells = [key, count["rows"], count["historicalOpen"], *(count["dispositions"].get(a, 0) for a in ACTIONS)]
        lines.append("| " + " | ".join(map(str, cells)) + " |")
    lines.extend(["", "## Numbered proof tasks", "",
                  f"{t['examples']} targets with claims and {t['catalogued']} catalogue entries.",
                  f"The route reports {_counts(t['routes'])}. Ordinary answers include {_counts(t['ordinary'])}.",
                  f"The explicitly open tasks now break down into {_counts(t['openDispositions'])}.",
                  "", "## Project reviews", "",
                  f"{p['reported']} reported reviews and {p['pending']} pending. {p['openSide']} rows have an open side.",
                  f"{p['finiteSide']} rows have finite JVM evidence, {p['finiteBoth']} on both sides and {p['matchedBoth']} matched on both.",
                  f"{p['general']} general questions exceed their histories. {p['withIntentControl']} have matching intent and control.",
                  f"Single-review setup records checked by level include {_counts(p['checkedSetup'])}.",
                  f"Requiring the named control leaves {p['namedControl']} matches across reviews and {_counts(p['candidates'])} on the shortlist.",
                  "", "## Observations and benchmarks", "",
                  f"{o['examples']} examples have {_counts(o['questions'])} questions.",
                  "Examples also reviewed on the same pins include " + (", ".join(o["alsoReviewed"]) or "none") + ".",
                  f"The historical native profile records {_counts(b['native'])}.",
                  "", "## Planning limits", "",
                  f"{len(doc['protections'])} recorded protections. Confirm live ownership and artifact availability separately.",
                  "Use `--open`, `--disposition replay` or `--candidate tests-run` to list claims. Add `--json` for the evidence."])
    return "\n".join(lines)


def listing(rows):
    lines = [f"# Selected obligations ({len(rows)})", ""]
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["disposition"]].append(row)
    for action, group in sorted(grouped.items()):
        lines.extend([f"## {action} ({len(group)})", ""])
        for row in group:
            title = f"{label(row)} · {row['claim']}"
            lines.extend([f"- [{title}]({row['source']}) — {row['statement']}",
                          f"  {row['reason']}"])
            if row.get("priorOwner") and action != "protected":
                lines.append("  Earlier handoff — " + row["priorOwner"]["condition"])
            if row.get("retry") and action == "protected":
                lines.append("  Separate reassessment lead only. " + row["retry"]["reason"])
        lines.append("")
    return "\n".join(lines)


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="full records, with unfiltered summary and diagnostics")
    parser.add_argument("--list", action="store_true", help="list every row instead of the summary")
    parser.add_argument("--collection", choices=COLLECTIONS)
    parser.add_argument("--open", action="store_true", help="historically explicit open flags, including later decisions")
    parser.add_argument("--disposition", choices=ACTIONS)
    parser.add_argument("--candidate", choices=("tests-run", "builds"), help="checked project setup level")
    parser.add_argument("--example", type=lambda v: v.zfill(3))
    parser.add_argument("--claim", help="exact task, property or question ID")
    parser.add_argument("--search", help="case-insensitive substring of identity, statement, blocker or finding")
    args = parser.parse_args(argv)
    try:
        doc = inventory(root)
    except (OSError, ValueError, KeyError, TypeError, review_candidates.Problem) as problem:
        parser.error(str(problem))
    doc["rows"] = list(select(doc["rows"], args))
    try:
        if args.json:
            json.dump(doc, sys.stdout, sort_keys=True, ensure_ascii=True, indent=2)
            print()
        else:
            print(listing(doc["rows"]) if any(v for k, v in vars(args).items() if k != "json") else overview(doc))
            for issue in doc["issues"]:
                print(f"Incomplete inventory — {issue}", file=sys.stderr)
    except BrokenPipeError:
        return 0
    return int(bool(doc["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
