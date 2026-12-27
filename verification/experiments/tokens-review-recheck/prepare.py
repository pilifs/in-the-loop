"""Write two disposable projects for a review. Run with a new directory name."""

import argparse
import hashlib
import json
from pathlib import Path


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def sources(jobs, parts, index):
    """Each tuple gives the earlier and later readings followed by input IDs."""
    for name, (old, new, *needs) in parts.items():
        capacity = (old, new)[index]
        facts = {"unavailable": "measurement pending"} if capacity is None else {"capacity": capacity}
        yield name, "part", facts, needs
    for name, (old, new, *needs) in jobs.items():
        minimum, state = (old, new)[index]
        yield name, "job", {"job": name, "minimum": minimum, "state": state}, needs


def build(root, title, jobs, parts, *, omitted, reserve):
    project = root / ".itl/projects/board"
    roster = sorted(jobs)
    question = put(project / "questions/state.json", encode({
        "schema": "itl-frequency/v1", "operation": "frequency", "input": "default",
        "title": "Which jobs on the board are marked ready?",
        "question": {"kind": "job", "by": ["job"], "where": {}, "measure": "state"},
        "expected": ["ready"], "context": ["minimum"], "roster": roster,
        "examples": [roster[0]],
        "assumptions": "Read posted states. Check the capacity rule separately."
    }))
    base = put(root / "base.json", encode({
        "title": title, "roster": roster, "question": question,
        "rule": "Ready iff every transitive input can supply minimum plus reserve. "
                "Require all inputs to establish a reading. Unavailable means unknown."
    }))
    inventories = {}
    parent = base
    for index, rev in enumerate(("before", "after")):
        files = {}
        rows = [encode({"schema": "itl-inference/v1"})]
        for name, kind, facts, needs in sources(jobs, parts, index):
            source = f"{name}.json"
            files[source] = put(root / rev / source, encode(dict(facts, needs=needs)))
            # Keep the raw source intact even where the inventory is incomplete.
            if name in omitted:
                continue
            gaps = {"capacity": facts["unavailable"]} if "unavailable" in facts else {}
            rows.append(encode({
                "id": name, "source": source, "kind": kind, "facts": {} if gaps else facts,
                "mode": "gap" if gaps else "external", "gaps": gaps,
                "links": [["from", dep, "needs"] for dep in needs if dep not in omitted]
            }))
        inventories[rev] = put(project / f"fixtures/{rev}.jsonl", b"".join(rows))
        manifest = dict(parent=parent, files=files, inventory=inventories[rev], reserve=0)
        parent = put(root / f"{rev}.json", encode(manifest))

    # The alternative branches from the base and reuses the second tree.
    put(root / "alternative.json", encode(dict(manifest, parent=base, reserve=reserve)))
    put(root / ".itl/project.toml", (
        'schema = "itl-project/v1"\n[projects.board]\n'
        f'title = "{title}"\nfixture = "after.jsonl"\nsha256 = "{inventories["after"]}"\n'
        '[projects.board.inputs.early]\n'
        f'fixture = "before.jsonl"\nsha256 = "{inventories["before"]}"\n'
    ).encode())


def main(root):
    root.mkdir(mode=0o700)
    ready, hold = "ready", "hold"
    build(root / "one", "Print orders", {
        "ash": ((10, ready), (10, ready), "p5"),
        "birch": ((8, ready), (8, ready), "p6"),
        "cedar": ((9, ready), (9, ready), "p8"),
        "elm": ((10, ready), (13, hold), "p9"),
        "fir": ((10, ready), (10, ready), "p4"),
        "pine": ((7, ready), (7, ready), "p2"),
    }, {
        "p1": (12, 9), "p2": (None, None), "p3": (13, 11, "p1"),
        "p4": (14, 14), "p5": (16, 16, "p3"), "p6": (9, 9),
        "p7": (9, 8), "p8": (11, 11, "p7"), "p9": (12, 12),
        "p10": (5, 6)
    }, omitted={"fir", "p7"}, reserve=2)
    build(root / "two", "Stage bookings", {
        "bass": ((15, hold), (12, ready), "s4"),
        "drum": ((6, ready), (6, ready), "s5"),
        "flute": ((11, ready), (11, ready), "s1"),
        "harp": ((5, hold), (5, hold), "s9"),
        "lute": ((16, ready), (16, ready), "s8"),
        "reed": ((8, ready), (8, ready), "s10"),
    }, {
        "s1": (None, None), "s2": (4, 7), "s3": (18, 15),
        "s4": (13, 13), "s5": (7, 7), "s6": (19, 17, "s3"),
        "s7": (14, 11), "s8": (20, 20, "s6"), "s9": (6, 6, "s2"),
        "s10": (9, 9)
    }, omitted={"drum", "s2"}, reserve=3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    main(parser.parse_args().directory)
