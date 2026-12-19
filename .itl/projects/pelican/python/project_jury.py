"""Project only the public condition marks. No panel decisions, actions or original scores."""
import csv
from itertools import islice
from pathlib import Path
import sys

PIN = "deb72083687e0d64885eca3386314b7c59c16e4bc2a3dba312c408237e31c469"
SOURCE = Path("loops/pelican-swarm-benchmark/jury-study/votes.csv")


def project(raw, *, reread=True, limit=None):
    from itl_inference import pin, require
    from itl_support import Projection
    require(pin(raw) == PIN, "jury evidence changed")
    p = Projection()
    # The duplicate is a second reading of the same text. The column
    # called repeat refers to another rewrite and must stay out.
    columns = [f"{model}.{arm}" for model in ("Haiku", "Luna")
               for arm in (("real", "duplicate") if reread else ("real",))]
    rows = csv.DictReader(raw.decode("ascii").splitlines())
    for line, row in enumerate(islice(rows, limit), 2):
        key = f"pitch-{line-1:03}"
        ref = f"votes.csv#L{line}"
        ids = []
        for column in columns:
            item = key + "/" + column
            ids.append(item)
            mark = row[column][1]
            origin = column.split(".")[0]
            if mark == "?":
                p.evidence(item, ref + "/" + column, gap="condition unknown", origin=origin)
            else:
                require(mark in ("N", "X", "Y"), f"unknown code at {item}")
                p.evidence(item, ref + "/" + column, mark, origin=origin)
        p.case(key, ref, {"condition": ids})
    return p.ledger


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Supply the votes.csv path and a private directory containing the exported modules.")
    source, directory = map(Path, sys.argv[1:])
    sys.path.insert(0, str(directory))
    raw = source.read_bytes()
    for name, reread in (("jury-first", False), ("jury", True)):
        h = project(raw, reread=reread)
        path = directory / (name + ".jsonl")
        with path.open("xb") as stream:
            h.write(stream)
        print(path, h.revision)
