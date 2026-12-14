"""Read only the historical records lane. This fixture can never supply an anchored seed."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import tempfile

from viewer_export import wire

FIXTURE = "988962cec84ee1e6f257e61adf52b981de3b2f64"
BASE = "raw/in-the-loop/"


def read(git, source):
    raw = git.read_many([BASE + "manifest.json"])[BASE + "manifest.json"]
    spec = json.loads(raw)
    if (spec["schema"]["version"] != 1 or spec["stream"] != wire.STREAM
            or spec["kind"] != "snapshot" or spec["source"]["sha"] != source):
        raise ValueError("legacy fixture must be a v1 snapshot from the same pin")
    with tempfile.TemporaryDirectory() as tmp:
        files = git.read_many(git.list_paths(BASE + "schema"))
        for name, data in files.items():
            if not re.fullmatch(BASE + r"schema/[\w.-]+\.json", name):
                raise ValueError("unexpected legacy schema path")
            (Path(tmp) / Path(name).name).write_bytes(data)
        validator = wire.SchemaValidator(Path(tmp))
    elements = defaultdict(list)
    expected = 1
    for seg in spec["segments"]:
        if seg["lane"] != "records":
            continue
        kind = seg["type"]
        if (kind not in wire.RECORD_TYPES or seg["from"] != expected
                or seg["path"] != wire.segment_relpath("records", kind, seg["from"], seg["to"])):
            raise ValueError("unexpected v1 record range")
        path = BASE + seg["path"]
        data = git.read_many([path])[path]
        if (wire.sha256_hex(data) != seg["sha256"] or len(data) != seg["bytes"]
                or not data.endswith(b"\n") or len(data.splitlines()) != seg["count"]):
            raise ValueError(f"legacy segment mismatch at {path}")
        for line in data.splitlines():
            row = json.loads(line)
            if (row["type"] != kind or row["seq"] != expected or row["stream"] != wire.STREAM
                    or row["v"] != 1 or row["source"]["sha"] != source):
                raise ValueError("legacy envelope or pin mismatch")
            validator.validate_element(kind, row["data"])
            elements[kind].append((row["key"], row["data"]))
            expected += 1
        if expected != seg["to"] + 1:
            raise ValueError("legacy segment length mismatch")
    if spec["highWater"]["records"] != expected - 1:
        raise ValueError("missing v1 records")
    for kind in wire.RECORD_TYPES:
        if len(elements[kind]) != spec["elements"][kind]["count"]:
            raise ValueError(f"missing legacy {kind} rows")
    # Preserve every occurrence for reconciliation. Old brief and landing keys collide.
    rows = [dict(type=t, key=k, data=validator.strip_dev_only(t, data))
            for t, items in elements.items() for k, data in items]
    return rows, dict(manifestSha256=wire.sha256_hex(raw), revision=git.sha,
                      schemaDigests={k: wire.sha256_hex(b) for k, b in files.items()})


def discrepancy(rows, report):
    jobs = report["details"]["jobs"]
    old = {}
    landings, slots, drafts = [], [], []
    placeholders = {}
    links, briefs = {}, defaultdict(list)
    for item in rows:
        key, data = item["key"], item["data"]
        if item["type"] == "job":
            if key in old or key != data["id"]:
                raise wire.CollisionError("ambiguous legacy job")
            old[key] = data["status"]
        elif item["type"] == "case" and data.get("brief"):
            links[key] = data["brief"]
        elif item["type"] == "brief":
            briefs[key].append(data["path"])
        elif item["type"] == "landing":
            landings.append((key, data.get("outcome")))
        elif item["type"] == "site-copy":
            slots.append(key)
            if data.get("draft"):
                drafts.append(key)
            if data["format"] != "json":
                count = len(re.findall(r"\[[^\]\n]{2,}\](?!\()", data["text"]))
                if count:
                    placeholders[key] = count
    flat = jobs["flatMatches"]
    recovered = {k: v for k, v in flat.items() if k in old and old[k] is None}
    remaining = {k: jobs["unknown"].get(k, "requires receipt reconciliation")
                 for k, v in old.items() if v is None and k not in recovered}
    return dict(jobs=len(old), nulls=sum(v is None for v in old.values()),
                recovered=dict(Counter(recovered.values())), remaining=remaining,
                conflicts=sorted(flat.keys() - recovered.keys()), unknownReasons=Counter(remaining.values()),
                landings=dict(rows=len(landings), keys=len(dict(landings)),
                              landed=sum(v == "landed" for _, v in landings),
                              landedAfterOverwrite=list(dict(landings).values()).count("landed"),
                              missing="full continuation evidence"),
                briefs=dict(referenced=len(links), matched=sum(v in briefs[k] for k, v in links.items()),
                            missing=sorted(k for k, v in links.items() if v not in briefs[k]),
                            ambiguous=sorted(k for k, paths in briefs.items() if len(paths) > 1)),
                siteCopy=dict(slots=len(slots), drafts=drafts, placeholders=placeholders))
