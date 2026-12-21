"""Project three-release windows from pinned distro-info-data tables, offline."""
import csv
from datetime import date
from hashlib import sha256
from pathlib import Path
import sys

PINS = {
    "ubuntu": "4d885d8ebe21b26874eb20b54e484f4a0842f5537233952a151ba5300b560358",
    "debian": "f52f5cc3f8047accbe03d28865436d7b1a2b2dec017f51c3ee5ad2017295e0ec",
}
CUTOFF = date(2025, 12, 31)


def project(directory):
    from itl_inference import Ledger, require
    h = Ledger()
    for name, digest in PINS.items():
        filename = name + ".csv"
        raw = (directory / filename).read_bytes()
        require(sha256(raw).hexdigest() == digest, "different release archive " + filename)
        releases = []
        previous = None
        for line, row in enumerate(csv.DictReader(raw.decode().splitlines()), 2):
            if not row["release"]:
                continue
            start = date.fromisoformat(row["release"])
            if start > CUTOFF:
                continue
            require(previous is None or start > previous, "release order changed")
            previous = start
            key = name + "/" + row["series"]
            ref = f"{filename}#L{line}"
            if row["eol"]:
                days = (date.fromisoformat(row["eol"]) - start).days
                require(days > 0, "invalid interval at " + ref)
                h.add(key, "evidence", ref, mode="derived", facts={"value": "long" if days >= 365 else "short"})
            else:
                h.add(key, "evidence", ref, mode="gap", gaps={"value": "base end date unavailable"})
            releases.append(key)
            if len(releases) >= 3:
                ids = releases[-3:]
                h.add("through/" + key, "case", ref, mode="derived",
                      facts=dict(distribution=name, groups={"spans": ids}),
                      links=[("uses", item, role) for item, role in zip(ids, ("oldest", "middle", "newest"), strict=True)])
    return h


if __name__ == "__main__":
    modules, directory, path = map(Path, sys.argv[1:])
    sys.path.insert(0, str(modules.resolve()))
    history = project(directory)
    with path.open("xb") as output:
        history.write(output)
    print(history.revision)
