"""Project the public technique index at two cutoffs. Read only pinned Git metadata."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
PINS = {
    "earlier": ("110cf961f52f85f38d814e4151010cb40f786d08", "495adf07db5c3bda8b3e7911115d4923354fd332500887e87ec6d9e34ba260d6"),
    "later": ("37dde1ffd907c1a531ad502c0e7a8abfe98b897a", "711464a029a7dbba6596e0e36cd46bf71ab38e1f25174c63a3e90ad3fc39113d"),
}


def metadata(commit, expected):
    names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit, "--", "examples"], cwd=ROOT)
    paths = ["examples/tags.json"] + [p for p in names.decode().splitlines()
                                     if re.fullmatch(r"examples/\d{3}-[^/]+/example\.json", p)]
    query = "".join(f"{commit}:{path}\n" for path in paths).encode()
    stream = BytesIO(subprocess.check_output(["git", "cat-file", "--batch"], input=query, cwd=ROOT))
    rows = {}
    for path in paths:
        _, kind, size = stream.readline().split()
        rows[path] = stream.read(int(size))
        if kind != b"blob" or stream.read(1) != b"\n":
            raise ValueError("expected a Git blob for " + path)
    pins = {p: sha256(raw).hexdigest() for p, raw in rows.items()}
    if sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest() != expected:
        raise ValueError("different example paths or bytes at " + commit)
    return rows


def project(ledger, commit, expected):
    rows = metadata(commit, expected)
    glossary = json.loads(rows.pop("examples/tags.json"))
    terms = glossary["technique"]
    other = glossary["domain"].keys() | glossary["defect"].keys()
    if not other.isdisjoint(terms):
        raise ValueError("ambiguous facet")
    h = ledger()
    for name, description in terms.items():
        key = "technique/" + name
        h.add(key, "term", commit + ":examples/tags.json#/" + key, facts=dict(description=description))
    for path, raw in rows.items():
        row = json.loads(raw)
        key = row["id"]
        if not path.startswith("examples/" + key + "-") or set(row["tags"]) - other - terms.keys():
            raise ValueError("unknown example or tag at " + path)
        used = [t for t in row["tags"] if t in terms]
        h.add(key, "listing", commit + ":" + path + "#/tags", mode="derived",
              facts=dict(tagged=bool(used), techniques=used),
              links=[("uses", "technique/" + t, "catalog definition") for t in used])
    return h


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from itl_inference import Ledger
    for slot, identity in PINS.items():
        h = project(Ledger, *identity)
        with (Path(sys.argv[2]) / (slot + ".jsonl")).open("xb") as stream:
            h.write(stream)
        print(slot, len(h), h.revision)
