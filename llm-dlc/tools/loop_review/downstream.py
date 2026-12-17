"""Which job decisions still have their original upstream handover evidence?"""
from collections import Counter, defaultdict
from datetime import datetime
import json

from . import digest, encode, files


def read_with_gaps(paths, history):
    jobs, sha = files.load(paths[0])
    if jobs["revision"] != history["revision"]:
        raise ValueError("use the same Git revision for both histories")
    saved = json.loads(files.content(paths[1]))
    # Reproduction checks the full report commitment. Reuse it rather
    # than encoding the entire time history again for the launch join.
    report = files.reproduce(saved, jobs, sha)
    if report["summary"]["violations"]:
        raise ValueError("the worker baseline has violations")
    return _join(history, report, saved["reportSha256"]), jobs["sourceGaps"]


def read(paths, history):
    return read_with_gaps(paths, history)[0]


def join(history, report):
    """Validate launch references once. A run name alone cannot identify a resumed leg."""
    return _join(history, report, digest(encode(report)))


def _join(history, report, pin):
    hashes = history["eventSha256"]
    starts = {r["sequence"]: r for r in history["starts"]}
    runs = Counter(r["run"] for r in starts.values())
    groups = defaultdict(list)
    gaps = dict(unlinked=0, repeated=0, preparation=0)
    for row in report["rows"]:
        fact = row["evidence"]
        launch = fact.get("lineage")
        if not launch:
            gaps["unlinked"] += 1
            continue
        prior = 0
        events = launch["events"]
        if len(events) < 2 or events[0]["action"] != "add":
            raise ValueError("job lineage needs an admission before the launch")
        for n, event in enumerate(events):
            pos = event["sequence"]
            if type(pos) is not int or not prior < pos <= len(hashes) or hashes[pos - 1] != event["sha256"]:
                raise ValueError(f"job {row['id']} points to a different queue journal")
            if n < len(events) - 1 and (pos in starts or n and event["action"] not in ("set", "move")):
                raise ValueError(f"job {row['id']} has an inconsistent admission path")
            prior = pos
        last = events[-1]
        if last["action"] == "preparation":
            gaps["preparation"] += 1
            continue
        start = starts.get(prior)
        if (not start or last["action"] != "start"
                or launch["brief"] != start["brief"] or fact["run"] not in (start["run"], "single-" + start["run"])
                or any(last[k] != start[k] for k in ("run", "locator", "time", "sha256"))):
            raise ValueError(f"job {row['id']} has inconsistent launch evidence")
        if runs[start["run"]] != 1:
            gaps["repeated"] += 1
            continue
        when = datetime.fromisoformat(start["time"])
        if any(fact.get(k) and datetime.fromisoformat(fact[k]) < when
               for k in ("writtenAt", "announcedAt", "admittedAt", "startedAt", "finishedAt")):
            raise ValueError(f"job {row['id']} predates its recorded launch")
        groups[str(prior)].append(dict(id=row["id"], outcome=row["outcome"], status=fact.get("status"),
                                       reason=row["reason"], open=row["open"], before=row["before"],
                                       after=row["after"], ratio=fact.get("ratio"), wall=fact.get("wall")))
    return dict(schema="factory-session-jobs/v1", total=len(report["rows"]), **gaps, groups=dict(groups),
                historySha256=report["historySha256"], reportSha256=pin, policy=report["policy"],
                unexpected=report["summary"]["unexpected"])


MEASURES = ("available", "blocked", "unassessed", "assessed", "lost", "openPasses")


def measures(items, result):
    """A launch contributes these same observations to a single fork and a range."""
    outcome = {"preserved": "available", "unknown": "unassessed"}.get(result, "blocked")
    changed = sum(i["outcome"] in ("intended", "unexpected") for i in items)
    counts = Counter(linked=len(items), changed=changed)
    counts[outcome] = len(items)
    if outcome == "blocked":
        counts["lost"] = changed
        counts["openPasses"] = sum(i["status"] == "passed" for i in items)
    if outcome == "available":
        counts["assessed"] = sum(i["outcome"] != "unknown" for i in items)
    return outcome, counts


def assess(links, report):
    """A changed or unsupported start cannot supply a worker request on this branch."""
    groups, counts = {}, Counter()
    for row in report["rows"]:
        key = str(row["sequence"])
        if not (items := links["groups"].get(key)):
            continue
        outcome, contribution = measures(items, row["outcome"])
        groups[key] = dict(outcome=outcome, items=items)
        counts.update(contribution)
    later = sum(len(v) for k, v in links["groups"].items() if k not in groups)
    if counts["linked"] + later + sum(links[k] for k in ("unlinked", "repeated", "preparation")) != links["total"]:
        raise ValueError("job comparison lost an input")
    totals = {k: counts[k] for k in ("linked", "changed", *MEASURES)}
    return dict(links, **totals, groups=groups, later=later)


def describe(jobs):
    print(f"Jobs · {jobs['linked']}/{jobs['total']:,} linked to unique starts · {jobs['blocked']} blocked "
          f"({jobs['openPasses']} historical passes) · {jobs['unassessed']} without comparable handovers")
    print(f"Other jobs · {jobs['unlinked']:,} unlinked · {jobs['repeated']} ambiguous legs · "
          f"{jobs['preparation']} preparation · {jobs['later']} beyond this range")
    print(f"{jobs['assessed']} time decisions on unchanged handovers · linked time changes {jobs['changed']} · "
          f"{jobs['lost']} blocked by a handover change")
    for seq, group in jobs["groups"].items():
        if group["outcome"] == "blocked":
            for item in group["items"]:
                if item["outcome"] in ("intended", "unexpected"):
                    print(f"First blocked time change · start {seq} · {item['id']}")
                    return
