"""Compare one explicitly pinned session-log export. No checkout, provider, database or service discovery."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import stat

from factory.landing.session_inventory import (BINDINGS, CAPTURES, DIGEST, EVENTS, IDENTITY, capture, inventory,
                                label, natural, require)
from factory.landing.session_stores import check_store
from factory.landing.session_work import STORES, measure

SCHEMA = "session-parity/v1"
LIMIT = 64 << 20
INVALID = (TypeError, AttributeError, KeyError, ValueError, RecursionError, OverflowError)


def _unique(items):
    row = dict(items)
    require(len(row) == len(items))
    return row


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _document(path, pin):
    require(DIGEST.fullmatch(pin))
    with _regular(path) as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT and sha256(data).hexdigest() == pin)
    return json.loads(data, object_pairs_hook=_unique)


def _regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return path.open("rb")


class Bundle:
    """Fixed local names and singly linked regular files. Never dereference an object key."""

    def __init__(self, root, pin):
        require(root.is_absolute() and root == root.resolve())
        self.root = root
        index = _document(root / "index.json", pin)
        require(index.keys() == {"schema", "boundary", "files"} and index["schema"] == SCHEMA)
        self.files, b = index["files"], index["boundary"]
        require(b.keys() == {"base", "revision", "policies", "cutoff", "workspaces"})
        require(all(re.fullmatch("[0-9a-f]{40}", b[k]) for k in ("base", "revision")))
        require(b["policies"].keys() == {"normalizer", "scanner", "disclosure"} and
                all(label(v) for v in b["policies"].values()))
        require(natural(b["cutoff"]) and b["cutoff"] and natural(b["workspaces"]) and 0 < b["workspaces"] <= 10000)
        self.boundary, self.cutoff = fingerprint(b), b["cutoff"]
        self.sources = (*CAPTURES, *EVENTS, *(f"workspace-{n}" for n in range(b["workspaces"])))
        require(self.files.keys() <= {*self.sources, *STORES, *("plan-" + s for s in STORES), "candidate", "work"})

    def read(self, area, file):
        require(area in (*STORES, "ordinary", "restricted") and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", file))
        folder = self.root / area
        require(stat.S_ISDIR(folder.lstat().st_mode))
        return _regular(folder / file)

    def load(self, name):
        if name not in self.files:
            raise FileNotFoundError
        doc = _document(self.root / (name + ".json"), self.files[name])
        require(doc.keys() == {"boundary", "name", "data"} and doc["name"] == name and doc["boundary"] == self.boundary)
        return doc["data"]


def _batches(doc, cutoff):
    require(doc.keys() == {"through", "last", "batches"} and natural(doc["through"]) and doc["through"] == cutoff)
    require(isinstance(doc["batches"], list) and natural(doc["last"]) and doc["last"] == len(doc["batches"]) > 0)
    for number, batch in enumerate(doc["batches"], 1):
        require(batch.keys() == {"number", "rows"} and natural(batch["number"]) and batch["number"] == number)
        require(isinstance(batch["rows"], list))
        yield from batch["rows"]


def _compare(expected, observed, kind, differences):
    for _ in expected.keys() - observed.keys():
        differences["missing-" + kind] += 1
    for _ in observed.keys() - expected.keys():
        differences["extra-" + kind] += 1
    for key in expected.keys() & observed.keys():
        if expected[key] != observed[key]:
            differences["changed-" + kind] += 1


def compare_candidate(doc, cutoff, records, links, decisions, differences):
    got, names, bindings = {}, {}, []
    for row in _batches(doc, cutoff):
        if "binding" in row:
            require(row.keys() == {"binding", "occurrence", "source"} and row["source"] in BINDINGS)
            require(label(row["binding"]) and label(row["occurrence"]))
            bindings.append((row["source"], row["binding"], row["occurrence"]))
        elif "disposition" in row:
            require(row.keys() == {"session", "sha256", "disposition", "successor"})
            pair = row["session"], row["sha256"]
            if pair in names:
                differences["duplicate-decision"] += 1
            names[pair] = row
        else:
            require(row.keys() == IDENTITY | {"state"})
            key = capture(row)["occurrence"]
            if key in got:
                differences["duplicate-occurrence"] += 1
            got[key] = row
    _compare(records, got, "occurrence", differences)
    _compare(decisions, names, "decision", differences)
    expected, observed = Counter(links), Counter(bindings)
    for key, delta in (("missing-binding", expected - observed), ("extra-binding", observed - expected)):
        if delta:
            differences[key] += delta.total()
    return dict(occurrences=len(got), bindings=len(bindings), decisions=len(names))


def audit(root, pin, *, baseline=False):
    """Public result includes counts and fixed reasons only. Even a match is no authorization."""
    gaps, differences = Counter(), Counter()
    result = dict(schema=SCHEMA, mode="baseline" if baseline else "compare", gaps=gaps,
                  differences=differences, sources={}, stores={})
    try:
        bundle = Bundle(root, pin)
        sources = {}
        for source in bundle.sources:
            # Aggregate workspaces. Never print an identifier from a projection.
            category = "workspaces" if source.startswith("workspace-") else source
            counts = result["sources"].setdefault(category, dict(expected=0, loaded=0, rows=0))
            counts["expected"] += 1
            try:
                rows = list(_batches(bundle.load(source), bundle.cutoff))
            except FileNotFoundError:
                gaps[category + ".missing"] += 1
            except OSError:
                gaps[category + ".unreadable"] += 1
            except INVALID:
                gaps[category + ".invalid"] += 1
            else:
                sources[source] = rows
                counts["loaded"] += 1
                counts["rows"] += len(rows)

        records, links, decisions, allowed, counts = inventory(sources, bundle.read, gaps, differences)
        result["expected"] = counts
        result["expectedStores"] = {name: len(wanted) for name, wanted in allowed.items()}
        if not baseline:
            try:
                candidate = bundle.load("candidate")
                result["candidate"] = compare_candidate(candidate, bundle.cutoff, records, links, decisions, differences)
            except FileNotFoundError:
                gaps["missing-candidate"] += 1
            except (OSError, *INVALID):
                gaps["unverified-candidate"] += 1
            for store in STORES:
                def issue(reason):
                    counter = gaps if reason.startswith(("unverified", "incomplete")) else differences
                    counter[store + "." + reason] += 1
                try:
                    result["stores"][store] = check_store(
                        store, bundle.cutoff, allowed[store], bundle.load("plan-" + store), bundle.load(store),
                        lambda key: bundle.read(store, key), issue)
                except FileNotFoundError:
                    gaps[store + ".missing-input"] += 1
                except (OSError, *INVALID):
                    gaps[store + ".invalid-input"] += 1
            work = bundle.load("work") if "work" in bundle.files else {}
            result["work"] = measure(work, set(counts["clients"]), lambda key: gaps.update([key]))
    except (OSError, *INVALID):
        gaps["invalid-input"] += 1
    result["status"] = ("incomplete" if gaps else "differs" if differences else
                        "baseline" if baseline else "agrees")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("baseline", "compare"), help="independent sources only, or include the receiving inventories")
    parser.add_argument("bundle", type=Path, help="absolute directory of frozen local projections")
    parser.add_argument("--pin", required=True, help="independently recorded SHA-256 of index.json")
    args = parser.parse_args(argv)
    report = audit(args.bundle, args.pin, baseline=args.mode == "baseline")
    print(json.dumps(report, sort_keys=True))
    return {"differs": 1, "incomplete": 2}.get(report["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
