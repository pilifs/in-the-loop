"""Reviewed intake and controller history. Never consult a running queue."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re

import durable_brief
import queue_settings
import queue_state
from factory_events import Events, Group, digest, fields, identity, key

SETTINGS = ("kind client model effort session handover handoverCompactAt "
            "setup setupClient setupEffort earlySetup generate generateClient generateKind "
            "generateEffort generateSession generateCompactAt review reviewClient reviewEffort "
            "reviewSession reviewCycles reviewHandover reviewCompactAt proofMode memory cycles holdAfter")


def plan(settings, origins):
    # Never copy inline instructions, attachment guidance, or a host session binding.
    safe = fields(settings, SETTINGS)
    for name in ("session", "reviewSession", "generateSession"):
        if name in safe and safe[name] not in ("previous", "new"):
            safe[name] = "fixed"
    if any(not isinstance(v, str) or not isinstance(origins.get(k), str) for k, v in safe.items()):
        raise ValueError("invalid execution setting or origin")
    return dict(settings=safe, origins={k: origins[k] for k in safe})


def reviewed(record, doc):
    meta = durable_brief.queue_metadata(doc)
    if (meta["recordKind"] != "runnable" or record["action"] not in ("add", "set")
            or record["name"] != meta["queueName"] or record["revision"] != meta["revision"]
            or record["definitionSha256"] != meta["definitionSha256"]):
        raise ValueError("decision needs its exact reviewed definition")
    settings, origins = queue_settings.resolved({"defaults": {}}, {
        "name": meta["queueName"], "settingsBy": "durable", "durableBrief": meta})
    return dict(brief=meta["briefId"], **fields(record, "name revision definitionSha256 action mode"),
                **plan(settings, origins))


def confirmed(group, data, receipt, *inputs, at=None):
    from commit_writer import full_sha
    if (receipt.get("admitted") is not True or receipt["name"] != data["name"]
            or receipt["definitionSha256"] != data["definitionSha256"]):
        raise ValueError("missing completed admission for the reviewed definition")
    # The decision timestamp predates confirmation. The receipt supplies no completion time.
    return group.add("intake", data["definitionSha256"], "BriefAdmitted",
                     dict(data, commit=full_sha(receipt["commit"])), *inputs, at=at)


def journal(tree, paths):
    if paths is None:
        paths = tree.list_paths(queue_state.JOURNAL_DIR)
    prefix = queue_state.JOURNAL_DIR + "/"
    names = {p: queue_state.JOURNAL_NAME.fullmatch(p[len(prefix):]) for p in paths if p.startswith(prefix)}
    paths = sorted(p for p in names if names[p])
    for index in range(0, len(paths), 128):
        page = paths[index:index+128]
        files = tree.read_many(page)
        for path in page:
            raw = files[path]
            pin = digest(raw)
            if pin[:12] != names[path][4]:
                raise ValueError("queue journal bytes differ from the recorded filename")
            yield path, pin, json.loads(raw)


def observe(group, tree, name, *, receipt=None, paths=None, inputs=()):
    """A pinned decision, its exact starts, and only a separately attested confirmation."""
    if not re.fullmatch("[a-z0-9][a-z0-9-]*", name):
        raise ValueError("invalid queue name")
    copy = f"briefs/accepted/{name}.md"
    if receipt is not None:
        # Amendments of pre-existing durable entries keep their original copy path.
        copy = receipt["copy"]
        if (not isinstance(copy, str) or not copy.endswith(".md") or Path(copy).is_absolute()
                or any(part in ("", ".", "..") for part in copy.split("/"))
                or any(c in copy for c in "\\\r\n\0") or receipt.get("commit") != tree.sha):
            raise ValueError("receipt does not select this committed brief")
    if not tree.regular_paths([copy]):
        raise ValueError("no accepted durable brief at this revision")
    raw = tree.read_many([copy])[copy]
    doc = durable_brief.parse(raw.decode())
    pin = doc["definitionSha256"]
    decisions, launches = [], []
    for path, sha, row in journal(tree, paths):
        if row.get("name") != name:
            continue
        if row.get("action") in ("add", "set") and row.get("definitionSha256") == pin:
            decisions.append((path, sha, row))
        if receipt is None and row.get("action") == "start" and (row.get("ranWith") or {}).get("definitionSha256") == pin:
            launches.append((path, sha, row))
    if len(decisions) != 1:
        raise ValueError("expected one matching committed queue decision")
    path, sha, row = decisions[0]
    data = reviewed(row, doc)
    if row.get("copy", copy) != copy:
        raise ValueError("queue decision selects another file")
    decision = group.add("queue-journal", path, "BriefDecisionRecorded",
                         dict(data, journalSha256=sha, copy=copy, predecessor=doc["header"]["predecessor"]),
                         at=row["time"])
    if receipt is not None:
        return confirmed(group, data, receipt, decision, *inputs)
    starts = []
    for source, sha, row in launches:
        ran = row["ranWith"]
        if (source <= path or ran["entry"] != name or ran["briefId"] != data["brief"]
                or ran["briefRevision"] != data["revision"] or ran["phase"] not in queue_settings.PHASE_KEYS):
            raise ValueError("start does not match the reviewed definition")
        start = dict(run=row["run"], phase=ran["phase"], definitionSha256=pin, journalSha256=sha,
                     **plan(ran["settings"], ran["from"]))
        starts.append(group.add("queue-journal", source, "BriefPhaseStarted", start, decision, at=row["time"]))
    return group.add("brief-history", key(copy, tree.sha), "BriefHistoryObserved",
                     dict(copy=copy, commit=tree.sha, documentSha256=digest(raw)), decision, *starts)


def local_tree(root, revision):
    from loop_review.pinned import LocalTree
    if not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("expected a full local commit ID")
    tree = LocalTree(root, revision)
    if tree.sha != revision:
        raise ValueError("expected a commit, not an indirect reference")
    return tree


def record(root, receipt, paths):
    """Called once, after durable confirmation. Use just the reserved journal files."""
    cli = Path(os.environ["ITL_EVENT_CLI"])
    if not cli.is_absolute():
        raise ValueError("ITL_EVENT_CLI must be an absolute path")
    group = Group(Events(root, cli))
    observe(group, local_tree(root, receipt["commit"]), receipt["name"], receipt=receipt, paths=paths,
            inputs=[os.environ.get("ITL_EVENT_INVOCATION"), os.environ.get("ITL_EVENT_INPUT")])
    group.flush()


def restore(group, root, name, receipt):
    # The receipt cannot reconstruct a caller. Keep any previously recorded inputs,
    # while still checking both the decision and all the receipt fields on reimport.
    tree = local_tree(root, receipt["commit"])
    admitted = identity("intake", receipt["definitionSha256"])
    prior = group.history.lookup([admitted]).get(admitted)
    observe(group, tree, name, receipt=receipt, inputs=prior["inputs"] if prior else ())


def briefs(rows):
    """One view per decision. A later scan can add a launch to a known decision."""
    reports, merges = {}, {}
    for row in rows:
        if row["version"] != 1:
            continue
        source, kind, data, ident = row["source"], row["kind"], row["data"], row["id"]
        if kind == "MergeObserved" and source.startswith("discovery/") and data.get("repository") == source.removeprefix("discovery/"):
            merges[ident] = dict(event=ident, **fields(data, "repository number"))
        elif (source, kind) == ("queue-journal", "BriefDecisionRecorded"):
            reports[ident] = dict(**data, decision=ident, journal=row["key"], time=row["occurred"],
                                  admission=None, starts=[], history=[])
        elif (source, kind) == ("intake", "BriefAdmitted"):
            admission = dict(commit=data["commit"], event=ident, inputs=row["inputs"],
                             discoveries=[merges[i] for i in row["inputs"] if i in merges])
            report = reports.get(row["inputs"][0]) if row["inputs"] else None
            if report:
                if report["definitionSha256"] != data["definitionSha256"]:
                    raise ValueError("admission references a different decision")
                report["admission"] = admission
            else:
                # The first demo carried the completed admission alone.
                reports[ident] = dict(**data, decision=None, admission=admission, starts=[], history=[])
        elif source in ("queue-journal", "brief-history") and row["inputs"]:
            report = reports.get(row["inputs"][0])
            if report and source == "queue-journal" and kind == "BriefPhaseStarted":
                report["starts"].append(dict(**data, event=ident, journal=row["key"], time=row["occurred"]))
            if report and source == "brief-history" and kind == "BriefHistoryObserved":
                report["history"].append(dict(**data, event=ident, starts=row["inputs"][1:]))
    return list(reports.values())


def describe(reports):
    for report in reports:
        print(report["name"], "revision", report["revision"], report["definitionSha256"])
        if report["decision"]:
            print("  decision", report["action"], report["time"], report["decision"])
        if admission := report["admission"]:
            print("  admitted at", admission["commit"], admission["event"])
            for merge in admission["discoveries"]:
                print("  declared merge input", merge["repository"], "PR", merge["number"], merge["event"])
        else:
            print("  no recorded confirmation receipt")
        settings = report["settings"]
        for field in ("client", "model", "effort", "session", "proofMode", "setup", "review"):
            print(" ", field, json.dumps(settings[field]), "from", json.dumps(report["origins"][field]))
        for start in report["starts"]:
            print("  started", start["phase"], start["run"], start["time"], start["event"])
        for cut in report["history"]:
            print("  observed at", cut["commit"], cut["event"])
