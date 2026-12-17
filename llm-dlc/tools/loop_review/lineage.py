"""Join explicit job run references to their first launch in the pinned queue journal."""
from collections import Counter, defaultdict
import re

import brief_lifecycle
from viewer_snapshot import watcher_history


def _name(value):
    return isinstance(value, str) and brief_lifecycle.RUN.fullmatch(value) is not None


def by_run(git):
    """Return queue context through launch, excluding later amendments and resumed legs.

    Jobs without a turn keep this run-level context. A later submissionTurn
    belongs to the individual job and cannot be inferred from these events.
    Early setup can name its run without the ordinary single- prefix.
    """
    records = watcher_history.journal(git, allow_absent=True)
    additions = Counter()
    history, owners, launches = defaultdict(list), defaultdict(set), {}
    for record in records:
        row = record.row
        action, name, run = row["action"], row.get("name"), row.get("run")
        if action == "preparation" and row.get("state") != "running":
            continue
        if action == "set" and "definitionSha256" not in row:
            continue
        if action not in ("add", "move", "set", "start", "preparation"):
            continue
        event = dict(action=action, sequence=record.sequence, time=brief_lifecycle._date(row.get("time")),
                     locator=record.locator, sha256=record.sha256)
        if action in ("add", "move", "set"):
            if not _name(name):
                continue
            if action == "add":
                additions[name] += 1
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
