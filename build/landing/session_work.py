"""Compare supplied session work at two workload pins. No source or filesystem access."""
import re


CLIENTS = {"claude-code", "codex", "agy", "opencode", "pi", "unknown"}
STORES = ("archive", "private", "legacy", "replacement")
STAGES = ("sourceReads", "sourceBytes", "normalizedBytes", "scans", "scannedBytes",
          "commitWaitMs", "gzipPasses", "gzipBytes", "transferredBytes", "peakScratchBytes", "queueLagMs")
COSTS = ("payloadBytes", "metadataBytes", "objects", "classA", "classB", "retries", "temporaryBytes")
MAX_FILES = 100_000  # Per side, including repeated links.


def _require(ok):
    if not ok:
        raise ValueError("invalid-work")


def _fields(data, allowed):
    _require(type(data) is dict and data.keys() <= set(allowed))
    return data


def _count(number, maximum=(1 << 53) - 1):
    _require(type(number) is int and 0 <= number <= maximum)
    return number


def _metric(value):
    if value is None:
        return {"basis": "unknown", "value": None}
    if type(value) is dict:
        _require(value.keys() == {"modelled"})
        return {"basis": "modelled", "value": _count(value["modelled"])}
    return {"basis": "observed", "value": _count(value)}


def _blocks(files, seen):
    if files is None or type(files) is dict:
        return _metric(files)
    _require(type(files) is list)
    local = set()
    for entry in files:
        _require(type(entry) is dict and entry.keys() == {"device", "inode", "blocks"})
        identity = tuple(_count(entry[k], (1 << 64) - 1) for k in ("device", "inode"))
        blocks = _count(entry["blocks"])
        _require(seen.setdefault(identity, blocks) == blocks)
        local.add(identity)
    return _metric(sum(seen[key] for key in local))


def _side(side, clients):
    _fields(side, ("inputs", "clients", "stores"))
    pin = side.get("inputs")
    _require(pin is None or type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin))
    stages = _fields(side.get("clients", {}), clients)
    stores = _fields(side.get("stores", {}), STORES)
    usage, seen, measured = {}, {}, set()
    remaining = MAX_FILES
    for client in sorted(clients):
        row = _fields(stages.get(client, {}), (*STAGES, "files"))
        files = row.get("files")
        if type(files) is list:
            remaining -= len(files)
            _require(remaining >= 0)
        metrics = {k: _metric(row.get(k)) for k in STAGES}
        metrics["physicalBlocks"] = _blocks(files, seen)
        if any(metric["value"] is not None for metric in metrics.values()):
            measured.add(client)
        usage[client] = metrics

    # A block estimate has no identities to compare with another client's files.
    blocks = [row["physicalBlocks"] for row in usage.values()]
    if len(blocks) == 1:
        total = blocks[0]
    else:
        complete = blocks and all(b["basis"] == "observed" for b in blocks)
        total = _metric(sum(seen.values()) if complete else None)
    costs = {}
    for name in STORES:
        row = _fields(stores.get(name, {}), COSTS)
        costs[name] = {k: _metric(row.get(k)) for k in COSTS}
    return {"clients": usage, "stores": costs, "physicalBlocks": total}, pin, measured


def measure(work, clients, issue):
    """Return only allowlisted counters. A missing side never estimates a saving."""
    try:
        _require(clients <= CLIENTS)
        _fields(work, ("baseline", "candidate"))
        baseline, first, left = _side(work.get("baseline", {}), clients)
        candidate, second, right = _side(work.get("candidate", {}), clients)
    except ValueError:
        issue("invalid-work")
        return {"comparison": "unknown"}
    state = "unknown"
    if first and second:
        if first != second or (left and right and left != right):
            state = "incomparable"
        elif left and left == right == clients:
            state = "comparable"
    return {"comparison": state, "baseline": baseline, "candidate": candidate}
