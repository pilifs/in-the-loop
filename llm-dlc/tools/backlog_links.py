"""Connect records by their evidence bindings. Hints and holds affect planning only."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import hashlib
import os
from pathlib import Path
import posixpath
import re

from backlog_projects import ERRORS, JOB_ID, _local, _read, layout
import review_candidates

ROSTER = "verification/experiments/jvmcontract-18/deployments.json"
RETRY = {
    "6bef0dff1140dc6d": ("lib/src/bmc/strings.rs", "Retry strict confinement with the StringBuilder model."),
    "98f4a389c1ccd7ff": ("lib/src/given.rs", "Test interface accessors and separate dependency closures on the source slices."),
    "46b0bb5f1f51a112": ("lib/src/given.rs", "Test the nullable response and fixed integer accessor model."),
    "51d7f1127b4df870": ("lib/src/pairing.rs", "Test nullable String pairing across the two deployments."),
}
VF = {"341": "VF-119", "649": "VF-118", "653": "VF-118"}


def _digest(path, cache=None):
    key = str(path)
    if cache is not None and key in cache:
        return cache[key]
    value = hashlib.sha256(path.read_bytes()).hexdigest()
    if cache is not None:
        cache[key] = value
    return value


def _assembly_records(projects: Path):
    if not projects.is_dir():
        return []
    found = []
    for current, dirs, files in os.walk(projects):
        dirs[:] = sorted(d for d in dirs if d != "runs")
        here = Path(current)
        if here.parent.name == "assembly":
            for name in sorted(files):
                if name.endswith(".json"):
                    found.append(here / name)
    return sorted(found)


def _released(hold, release):
    """Filenames are digests. Only a later release of this same stop can clear a hold."""
    if not all(hold.get(k) and hold[k] == release.get(k) for k in ("case", "generation", "stage", "blocker")):
        return False
    try:
        since = datetime.fromisoformat(hold["held"]["since"])
        at = datetime.fromisoformat(release["operation"])
        return since.tzinfo is not None and at.tzinfo is not None and at > since
    except (KeyError, TypeError, ValueError):
        return False


def holds(root):
    """Batch holds apply to exact folders. Keep a separate record of operator stops, even without reviews."""
    result = [{"folder": posixpath.normpath(folder), "scope": "assessment", "source": review_candidates.HOLDS}
              for folder in review_candidates.held_batches(root)]
    stops = defaultdict(list)
    held = []
    releases = defaultdict(list)
    for path in _assembly_records(root / "verification/projects"):
        doc = _read(path)
        if doc.get("action") == "dead-letter" and doc.get("held"):
            held.append((path, doc))
        elif doc.get("action") == "released":
            releases[path.parent].append(doc)
    for path, doc in held:
        if not any(_released(doc, event) for event in releases[path.parent]):
            stops[posixpath.normpath(doc["case"])].append(path.relative_to(root).as_posix())
    for path in sorted((root / "verification/vf-061").glob("*/dead-letter-entry.json")):
        stops[posixpath.normpath(_read(path)["project"])].append(path.relative_to(root).as_posix())
    for folder, sources in sorted(stops.items()):
        comparison = _read(_local(root, Path(folder) / "comparison.json"))
        result.append({"folder": folder, "scope": "comparison", "source": sources[0],
                       "evidence": sources, "url": comparison["url"], "kind": comparison["kind"],
                       "revisions": {"parent": comparison["before"], "fix": comparison["after"]}})
    return result


def _check_gate(root, row, spec, record):
    """A matching PR name or positive control on its own cannot answer a caller claim."""
    formal = row["formal"]
    if not (row["revisions"] == spec["revisions"] and row["entry"] == spec["entry"]
            and formal["assume"] == spec["assume"] and formal["assert"] == "result"
            and row["setup"]["jdk"]["path"] == spec["jdk"]):
        raise ValueError("caller registration differs")
    result = {}
    same_bytes = True
    # The gate producer checks both controls at the first registered JVM input.
    params = dict.fromkeys(re.findall(r"\b[a-zA-Z_]\w*\b", spec["assume"]))
    point = " && ".join(f"{name} == {arg}" for name, arg in zip(params, spec["inputs"][0], strict=True))
    for side in ("parent", "fix"):
        deploy = spec["sides"][side]
        attempt = _read(_local(root, Path(row["source"]).parent / row["sides"][side]["receipt"]))
        args = attempt["argv"]
        options = {"--assume": spec["assume"], "--assert": "result", "--gaps": "strict",
                   "--engine": "native", "--unwind": str(spec["unwind"]), "--max-array-length": str(spec["array"])}
        if (args[1:3] != ["prove", spec["entry"]] or attempt["callerClassSha256"] != spec["caller"]
                or any(args.count(k) != 1 or args.index(k) + 1 >= len(args) or args[args.index(k) + 1] != value
                       for k, value in options.items())):
            raise ValueError(f"{side} caller or guard differs")
        if [x["sha256"] for x in attempt["classpath"]] != [x["sha256"] for x in deploy["jars"]]:
            same_bytes = False
        measured = record["sides"][side]
        claim = measured["claim"]
        expected = [{"args": args, "value": v} for args, v in zip(spec["inputs"], deploy["expected"], strict=True)]
        if (measured["jvm"] != deploy["expected"] or attempt["jvmReadbacks"] != expected
                or claim["assume"] != formal["assume"] or claim["assertion"] != "result"):
            raise ValueError(f"{side} JVM control or assertion differs")
        verdict = "open"
        if type(measured["qualified"]) is not bool or type(measured["controlsPassed"]) is not bool:
            raise ValueError(f"{side} invalid qualification flags")
        if measured["qualified"]:
            positive, negative = measured["positive"], measured["negative"]
            readback = deploy["expected"][0]
            replay = negative.get("jvmReplay") or {}
            if (not measured["controlsPassed"] or type(readback) is not bool
                    or positive["assume"] != point or negative["assume"] != point
                    or positive["assertion"] != ("result" if readback else "!result")
                    or negative["assertion"] != "false" or replay.get("args") != spec["inputs"][0]
                    or replay.get("result") is not readback):
                raise ValueError(f"{side} positive or negative control differs")
            for check in ("positive", "negative", "claim"):
                item = measured[check]
                proof = item["verdict"] == "verified" and item["complete"] is True and item["vacuity"] == "non-vacuous"
                replay = item.get("jvmReplay")
                witness = (item["verdict"] == "violation"
                           and isinstance(replay, dict) and replay.get("reproduced") is True)
                if ("firstBlocker" in item or not (proof or witness)
                        or (check == "positive" and not proof) or (check == "negative" and not witness)):
                    raise ValueError(f"{side} {check} not qualified")
            verdict = "established" if claim["verdict"] == "verified" else "refuted"
        result[side] = {"status": verdict, "firstBlocker": claim.get("firstBlocker"),
                        "witness": claim.get("jvmReplay"), "assumptions": claim.get("assumptions")}
    return {"case": record["case"], "job": record["job"], "sides": result, "sameArchiveBytes": same_bytes,
            "registration": ROSTER, "bounds": {"unwind": spec["unwind"], "maxArrayLength": spec["array"]}}


def strict_gates(root, projects, issues, digests=None):
    """Join the last gate measurements, including two different callers of one JSON PR."""
    path = root / ROSTER
    if not path.is_file():
        return
    roster = _read(path)
    roster_digest = _digest(path, digests)
    experiment = root / "verification/experiments/jvmcontract-20"
    for file in sorted([*experiment.glob("dispatch/*.json"), *experiment.glob("tables/*.json")]):
        rel = str(file.relative_to(root))
        try:
            measurement = _read(file)
            spec = roster[measurement["case"]]
            if not spec["source"].startswith("verification/projects/"):
                continue  # independently registered transfer driver
            row, = [r for r in projects if r["entry"] == spec["entry"]
                    and str(Path(r["source"]).parent / "public/caller") == spec["source"]]
            job = measurement["job"]
            folder = layout.find_result(root, job) if isinstance(job, str) and JOB_ID.fullmatch(job) else None
            if not folder:
                raise ValueError("missing gate collector result")
            result = _read(_local(root, folder / "result.json"))
            if not (measurement["deploymentSha256"] == roster_digest and result["status"] == "passed"
                    and result["id"] == job and any(x["path"] == rel and x["sha256"] == _digest(file, digests)
                                                   for x in result["outputs"])):
                raise ValueError("unbound gate measurement")
            gate = _check_gate(root, row, spec, measurement)
            row["laterGate"] = {**gate, "source": rel}
            row["evidence"].extend([ROSTER, rel])
            if all(v["status"] != "open" for v in gate["sides"].values()):
                if gate["sameArchiveBytes"]:
                    row.update(disposition="decided", reason="A later strict gate qualified both sides on matching archives.")
                else:
                    row.update(disposition="reconcile", reason="The gate qualified its own deployment. Compare archive members before transfer.")
            elif measurement["case"] == "jackson-1698" and (root / "lib/src/bmc/reference_handles.rs").is_file():
                row["retry"] = {"source": "lib/src/bmc/reference_handles.rs",
                                "reason": "Retest the updated atomic reference array support at BufferRecycler construction."}
        except (*ERRORS, IndexError) as exc:
            issues.append(f"{rel}: {exc}")


def _owners(root, targets, projects):
    # Names in this handoff are shorthand. Match the full repository and PR, never a number alone.
    aliases = {"Commons Pool #452": "apache/commons-pool/pull/452",
               "JUnit #6261": "junit-team/junit-framework/pull/6261",
               "RxJava #8405": "reactivex/rxjava/pull/8405",
               "Jackson Core #1818": "fasterxml/jackson-core/pull/1818",
               "Jackson #1825": "fasterxml/jackson-core/pull/1825",
               "Resilience4j #2506": "resilience4j/resilience4j/pull/2506",
               "Netty #17610": "netty/netty/pull/17610", "Lucene #16989": "apache/lucene/pull/16989"}
    file = "llm-dlc/loops/proof-backlog-sweep-2-roster.json"
    if not (root / file).is_file():
        return
    for owner in _read(root / file)["otherOwners"]:
        if owner["disposition"] not in ("deferred", "owned elsewhere"):
            continue
        urls = {"https://github.com/" + aliases[k] for k in owner["items"] if k in aliases}
        for row in targets + projects:
            matched_url = (row.get("url") or "").lower() in urls
            if row.get("example") in owner["items"] or matched_url:
                row["priorOwner"] = {k: owner[k] for k in ("owner", "condition", "evidence")}
                row["evidence"].append(file)
                if row["open"] and matched_url:
                    row.update(disposition="protected", reason=owner["condition"])
                elif row.get("example") == "288" and row["disposition"] == "reconcile":
                    row.update(disposition="capability", reason=owner["condition"])


def _sweeps(root, projects, digests=None):
    """Historical ownership and residuals, including previously unpublished reviews."""
    for file in sorted((root / "llm-dlc/loops").glob("proof-backlog-sweep-*-roster.json")):
        for item in _read(file)["roster"]:
            if item["type"] != "PR" or not item.get("review"):
                continue
            review = item["review"]
            raw_path = _local(root, review["path"])
            path = raw_path.with_suffix(".json") if raw_path.suffix == ".md" else raw_path
            if not path.is_file():
                continue
            digest_match = None
            if review.get("sha256"):
                digest_match = raw_path.is_file() and _digest(raw_path, digests) == review["sha256"]
            for row in projects:
                if (row["url"].lower() != item["url"].lower() or row["revisions"] != item["revisions"]
                        or not row["open"] or row["source"] == str(path.relative_to(root))):
                    continue
                row["sweep"] = {"source": str(file.relative_to(root)), "review": str(path.relative_to(root)),
                                "matchesRecordedDigest": digest_match,
                                "assessment": item["assessment"], "grade": item["grade"],
                                "nextOwner": item["nextOwner"], "resumeWhen": item["resumeWhen"]}
                row["evidence"].extend([row["sweep"]["source"], row["sweep"]["review"]])
                if not row["general"]:
                    row.update(disposition="reconcile",
                               reason="Check the later sweep before restarting. " + item["resumeWhen"])


def _planning(root, targets, projects):
    # These are leads with provenance. They cannot supply a result.
    for row in targets:
        if finding := VF.get(row["example"]):
            row["findings"] = sorted(set(row["findings"]) | {finding})
        if row["formal"] != "open" or row["disposition"] == "control":
            continue
        hint = RETRY.get(row["registration"]["key"])
        if (row["example"], row["claim"]) == ("341", "eof-separate"):
            hint = ("lib/src/bmc/decode.rs", "Check symbolic UTF-8 byte slices and the remaining second-read cases.")
        if hint and (root / hint[0]).is_file():
            row["retry"] = {"source": hint[0], "reason": hint[1]}
        if row["example"] == "286":
            row.update(disposition="clarify", reason="Review the frozen property and its unresolved scope with the example owner.")
    for row in projects:
        if (row["claim"] == "negative-length-on-empty" and row["url"].endswith("/jackson-core/pull/1772")
                and row["open"] and (root / "lib/src/bmc/bulk.rs").is_file()):
            row["retry"] = {"source": "lib/src/bmc/bulk.rs", "reason": "Check range validation on the negative-length write."}
        if row["claim"] == "all-padding" and row["url"].endswith("/commons-cli/pull/443"):
            row.update(disposition="clarify", findings=["VF-092", "VF-093"],
                       reason="The column formula failed at paddings 6–8. Keep the corrected prediction separate.")
    for row in targets + projects:
        if row.get("retry") and row["disposition"] in ("capability", "reconcile"):
            row.update(disposition="replay", reason=row["retry"]["reason"])
            row["evidence"].append(row["retry"]["source"])


def reconcile(root, targets, projects, observations, issues):
    digests = {}
    _sweeps(root, projects, digests)
    strict_gates(root, projects, issues, digests)
    _planning(root, targets, projects)
    _owners(root, targets, projects)
    view = review_candidates.joined(root)
    issues.extend(view["problems"])
    findings = defaultdict(list)
    for f in view["candidates"]:
        for source in [f["review"], *f["earlierReviews"]]:
            findings[source, f.get("claim")].append({k: f[k] for k in ("id", "state", "entry", "current", "stale")})
    for row in projects:
        row["candidates"] = findings[row["source"], row["claim"]]
        row["maintainerQuestions"] = findings[row["source"], None]
    protected = holds(root)
    by_pins = defaultdict(list)
    for row in projects:
        by_pins[row["url"].lower(), row["revisions"]["parent"], row["revisions"]["fix"]].append(row["source"])
    for row in observations:
        key = row["url"].lower(), row["revisions"]["parent"], row["revisions"]["fix"]
        row["relatedReviews"] = sorted(set(by_pins[key]))
    for row in projects + observations:
        folder = Path(row["source"]).parent.as_posix()
        for hold in protected:
            if (hold["scope"] == "assessment" and folder == posixpath.normpath(hold["folder"])
                    or hold["scope"] == "comparison" and hold["url"].lower() == row["url"].lower()
                    and hold["revisions"] == row["revisions"]):
                row.setdefault("protections", []).append(hold)
                row.setdefault("beforeHold", row["disposition"])
                row.update(disposition="protected", reason="Preserve the held " + hold["scope"] + ". Verify ownership before any new work.")
    return protected
