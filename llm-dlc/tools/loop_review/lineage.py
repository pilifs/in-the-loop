"""Join explicit job run references to their first launch in the pinned queue journal."""
from collections import Counter, defaultdict
import re

import brief_lifecycle
from viewer_snapshot import watcher_history
from viewer_snapshot.snapshot_inventory import Audit


def _name(value):
    return isinstance(value, str) and brief_lifecycle.RUN.fullmatch(value) is not None


def by_run(git):
    """Return queue context through launch, excluding later amendments and resumed legs.

    The job records a run, not which turn of that run submitted it. Ordinary
    submissions can carry the single- prefix. Early setup names its run directly.
    """
    audit = Audit()
    rows, problems = watcher_history._journal(git, audit)
    if problems:
        return {}  # Missing rows could change either the order or the owner.
    sources = (source for source in audit.inputs.values()
               if source["format"] in ("frozen-event", "journal-event"))
    additions = Counter(row["name"] for row in rows if row["action"] == "add" and _name(row.get("name")))
    history, owners, launches = defaultdict(list), defaultdict(set), {}
    for sequence, (row, source) in enumerate(zip(rows, sources, strict=True), 1):
        action, name, run = row["action"], row.get("name"), row.get("run")
        if action == "preparation" and row.get("state") != "running":
            continue
        if action == "set" and "definitionSha256" not in row:
            continue
        if action not in ("add", "move", "set", "start", "preparation"):
            continue
        event = dict(action=action, sequence=sequence, time=brief_lifecycle._date(row.get("time")),
                     locator=source["locator"], sha256=source["sha256"])
        if action in ("add", "move", "set"):
            if not _name(name):
                continue
            if row.get("position") in ("before", "after", "first", "last"):
                event["position"] = row["position"]
            if _name(row.get("other")):
                event["other"] = row["other"]
            if type(row.get("index")) is int and row["index"] >= 0:
                event["index"] = row["index"]
            digest = row.get("definitionSha256")
            if "definitionSha256" in row:
                if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
                    history[name].append(None)
                    continue
                event["definitionSha256"] = digest
            history[name].append(event)
        elif _name(run):
            event["run"] = run
            if action == "preparation":
                event["state"] = "running"
            events = [*history[name], event] if _name(name) else []
            keys = (run, "single-" + run) if action == "start" else (run,)
            for key in keys:
                owners[key].add((name if _name(name) else None, run))
                launches.setdefault(key, dict(brief=name, events=events))
    return {key: launch for key, launch in launches.items()
            if len(owners[key]) == 1 and (events := launch["events"])
            and additions[launch["brief"]] == 1 and all(e and e["time"] for e in events)
            and events[0]["action"] == "add"}
