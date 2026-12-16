"""The two December histories as one checked table of runner inputs. No scripts, logs or request contexts."""
import json
from pathlib import Path

from . import digest, encode, engine, files, projection, recheck

NAME = "examples/stall-inputs.jsonl"
PIN = "744276d2803fbd170a018627567c0f0fa686e4f3936a3526e6b0ba433bca76e0"
FIRST = ("0d3841859eb3006ba5cfcc419cef72cd103da09f", "c5fe244789e2abe9ade3f3d42e22a6e6b5616db8791f1a20c2b99ef7b8a52d87")
LAST = ("73efcaffb19e9e7c4bdada73914ec6077f4510e9", "ab848359caa081aa2b141839c4ac8627619205ff726a496146321381c06725d7")
# This field was constant across the assessed budgets, so it takes no
# space per job. Check it when reproducing the table from the two Git trees.
STALL = 600.0
FIELDS = ("status", "estimate", "explicit", "ceiling", "timeout", "ratio", "warning", "wall")
STEP = ("index", "explicit", "timeout", "wall")


def table(first, later):
    """Retain each time observation once. Number occurrences in later ID order."""
    changes = recheck.changes(first["jobs"], later["jobs"])
    start = files.review(later, LAST[1], dict(engine.DEFAULT, multiplier=1.0, allow=["all"]))
    named = {r["id"] for r in start["rows"] if any(s["crossed"] for s in r["steps"])}
    labels = {}
    rows = []
    for i, row in enumerate(later["jobs"], 1):
        key = row["id"]
        before = changes[key] != "added"
        if before and changes[key] not in ("identical", "references"):
            raise ValueError("a timing observation changed between the two examples")
        if key in named:
            labels[projection.alias(i)] = key
        args = [before, row["purpose"]]
        if row.get("gap") != "missing receipt":
            if any("journal" in step for step in row["steps"]):
                raise ValueError("example does not cover a progress journal")
            if row["stall"] != (STALL if row["ceiling"] is not None else None):
                raise ValueError("unexpected stall window in the example")
            args.extend(row[field] for field in FIELDS)
            args.append([[s[k] for k in STEP] for s in row["steps"]])
        rows.append(encode(args))
    if "absent" in changes.values() or first["sourceGaps"] or later["sourceGaps"] or start["summary"]["violations"]:
        raise ValueError("incomplete example histories")
    header = dict(schema="factory-stall-inputs/v1", sources=[FIRST, LAST], names=labels,
                  fields=["presentEarlier", "purpose", *FIELDS, list(STEP)])
    return b"\n".join([encode(header), *rows]) + b"\n"


def raw():
    data = __loader__.get_data(str(Path(__file__).parent / NAME))
    if digest(data) != PIN:
        raise ValueError("stall example differs from the reader's pin")
    return data


def originals():
    from . import capture
    pairs = []
    for rev, pin in (FIRST, LAST):
        history = capture.at(rev)
        if digest(encode(history)) != pin:
            raise ValueError("stall example source history differs from its pin")
        pairs.append((history, pin))
    if table(pairs[0][0], pairs[1][0]) != raw():
        raise ValueError("stall example differs from its original observations")
    return pairs


def unpack():
    """Use one local handle per occurrence. It only supports a comparison within the same row."""
    header, *rows = raw().splitlines()
    earlier, later = [], []
    for i, line in enumerate(rows, 1):
        present, purpose, *values = json.loads(line)
        fact = dict(id=projection.alias(i), purpose=purpose)
        if values:
            steps = values.pop()
            fact.update(zip(FIELDS, values, strict=True))
            fact.update(stall=STALL if fact["ceiling"] is not None else None, steps=[dict(zip(STEP, s, strict=True)) for s in steps],
                        contextSha256=digest(encode([PIN, i])))
        else:
            fact["gap"] = "missing receipt"
        later.append(fact)
        if present:
            earlier.append(fact)

    def pair(jobs, rev):
        history = dict(schema="factory-stall-sample/v1", jobs=jobs, revision=rev, sourceGaps=0)
        return history, digest(encode(history))

    return pair(earlier, FIRST[0]), pair(later, LAST[0]), json.loads(header)["names"]


def identify(group, names):
    """Bind a compact comparison to its original window, never to an invented worker response."""
    sha = dict([FIRST, LAST])[group["revision"]]
    jobs = [dict(job, id=names[job["id"]]) for job in group["jobs"]]
    return dict(group, historySha256=sha, jobs=jobs)
