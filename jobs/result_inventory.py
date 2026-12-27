"""Private, offline result indexes for a frozen landing-relay prefix. Never open a live journal."""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys

from factory.base.refs import BASE, CONTROL, JOURNAL, LINE, PREFIX, encoded, full_sha, key
from factory.landing import commit_writer, landing_record, landing_relay
import git_objects
from jobs import records

layout = records.layout
MIB = 1 << 20
MAX_JOBS = 6000
MAX_RECEIPT = 4 * MIB
MAX_INPUT = 128 * MIB
MAX_RETAINED = 32 * MIB
PAGE = 512
MAX_ENTRY = 64 << 10
MAX_NAMES = 32768
MAX_OUTPUT = 16 * MIB
MAX_LIST = 32 * MIB
MAX_PREFIX = 4 * MIB
RENDERER = key([sha256(Path(path).read_bytes()).hexdigest()
                for path in (__file__, records.__file__, layout.__file__)])


@dataclass(frozen=True)
class Pin:
    """An independent witness to one allowed, dedicated Work answer. Never infer clearance."""
    repository: str
    prefix_sha256: str
    record: str
    clearance: str


class Incomplete(ValueError):
    pass


class Discrepancy(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Incomplete(reason)


def _one(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate JSON key")
        result[name] = value
    return result


def _bad_number(_):
    raise ValueError("non-finite number")


def _json(raw):
    return json.loads(raw, object_pairs_hook=_one, parse_constant=_bad_number)


def _prefix(raw, pin):
    require(len(raw) <= MAX_PREFIX and sha256(raw).hexdigest() == pin.prefix_sha256, "wrong or oversized ITL prefix")
    question = _json(raw)
    page, cursor = question["answers"]
    events = page["events"]
    require(page["after"] is None and type(question["seq"]) is int
            and 0 < len(events) == question["seq"] <= landing_relay.BATCH
            and cursor["name"] == landing_relay.CURSOR and cursor["value"] == full_sha(pin.record)
            and type(cursor["generation"]) is int and 0 < cursor["generation"] <= len(events)
            and len(question["head"]) == 64 and full_sha(question["head"]),
            "incomplete ITL prefix or cursor")
    return question["head"], events


def _match(events, rows):
    """Compare every relay fact, including the recorder and the scope of earlier inputs."""
    require(len(events) == len(rows), "landing record and ITL prefix have different lengths")
    seen = set()
    for seq, (row, (oid, doc)) in enumerate(zip(events, rows), 1):
        kind = doc["kind"]
        data = {k: v for k, v in doc["data"].items() if k in landing_record.KINDS[kind] and k != "process"}
        item = "landing/" + data["submission"] if "submission" in data else "landing-record"
        event = row["event"]
        require(type(row["seq"]) is int and row["seq"] == seq and row["recorded"]["by"] == landing_relay.RECORDER
                and event["id"] == "landing-record/" + oid and event["kind"] == kind
                and event["item"] == item and event["actor"] == doc["actor"]
                and event.get("occurred") == doc.get("occurred") and type(event["version"]) is int
                and event["version"] == doc["version"]
                and encoded(event["data"]) == encoded(data) and set(doc["inputs"]) <= seen
                and event["inputs"] == ["landing-record/" + earlier for earlier in doc["inputs"]],
                "out-of-order, foreign or inconsistent landing event")
        seen.add(oid)


def _chain(writer, name, target):
    tip = full_sha(writer.ref(name))
    ids = writer.call("rev-list", "--first-parent", f"--max-count={landing_relay.BATCH}", tip, "--")
    require(full_sha(target) in ids.decode().split(), "selection outside the bounded writer history")


def _descriptors(writer, pin, names):
    """Bound the writer side before decoding. Read no requested candidate trees."""
    ids = sorted(set(map(full_sha, names)))
    raw = writer.call("cat-file", "--batch-check=%(objecttype) %(objectsize)",
                      data="".join(name + "\n" for name in ids).encode())
    sizes = raw.splitlines()
    require(len(sizes) == len(ids) and all(row.startswith(b"commit ") for row in sizes)
            and sum(int(row.split()[1]) for row in sizes) <= MAX_PREFIX, "missing or oversized writer history")
    result = {}
    for oid, header, message in git_objects.commit_objects(writer.command, ids, len(ids)):
        doc = _json(message)
        require(doc["schema"] == commit_writer.FORMAT and doc["repository"] == pin.repository
                and doc["line"] == "develop", "wrong repository or writer scope")
        result[oid] = doc, [v[7:] for v in header.splitlines() if v.startswith("parent ")]
    return result


def _select(writer, raw, pin):
    head, events = _prefix(raw, pin)
    _chain(writer, landing_record.CHAIN, pin.record)

    def git(*args, **options):
        result = writer.command(*args, **options)
        result.check_returncode()
        return result

    rows = landing_relay.suffix(git, pin.record, None, False)
    _match(events, rows)
    require(rows[-1][1]["kind"] == "CommitLanded", "prefix must end at an admitted change")
    start = rows[0][1]
    prior = start["data"]["landing"]
    require("lost" not in start["data"] and start["journal"] == prior and prior == writer.ref(BASE),
            "missing beginning of landing history")
    tip = writer.ref(JOURNAL)
    names = [tip, prior]
    for _, record in rows:
        data = record["data"]
        if record["kind"] == "CommitLanded":
            names.append(data["landing"])
        if record["kind"] == "LandingRequested" and "request" in data:
            names.append(data["request"])
    descriptors = _descriptors(writer, pin, names)
    require(descriptors[tip][0]["after"] == writer.ref(LINE), "writer tip disagrees with journal")
    base, parents = descriptors[prior]
    line = full_sha(start["data"]["line"])
    require(base["kind"] == "WriterInitialized" and base["after"] == line and parents == [line],
            "wrong writer baseline")
    requests = {}
    for oid, record in rows[1:]:
        kind, data = record["kind"], record["data"]
        if kind == "LandingRequested":
            requests[oid] = data
        if kind == "CommitLanded":
            landing = full_sha(data["landing"])
            admitted, parents = descriptors[landing]
            request_id, = record["inputs"]
            request = requests[request_id]
            proposed, _ = descriptors[request["request"]]
            require(proposed["kind"] == "SubmissionRecorded" and all(
                    proposed[k] == admitted[k] for k in ("attempt", "submission", "before", "candidate", "tree", "parents")),
                    "mismatched submission")
            require(admitted["kind"] == kind and admitted["state"] == "accepted"
                    and parents == [prior] and admitted["previous"] == prior
                    and admitted["before"] == request["before"] == line
                    and admitted["after"] == admitted["candidate"] == request["candidate"] == data["line"]
                    and all(admitted[k] == request[k] == data[k] for k in ("submission", "attempt"))
                    and writer.ref(PREFIX + "checked/" + full_sha(data["line"])) == landing,
                    "unmatched request or private candidate")
            line, prior = data["line"], landing
        else:
            require(kind in ("CommitPrepared", "LandingRequested", "LandingRefused", "LandingGivenUp",
                             "LandingRestarted"), "unsupported landing transition")
        require(record["journal"] == prior, "journal discontinuity")
    _chain(writer, JOURNAL, prior)
    tree, *parents = writer.call("show", "--no-patch", "--no-show-signature", "--format=%T %P", line).decode().split()
    require(admitted["tree"] == tree and admitted["parents"] == parents and parents[0] == admitted["before"],
            "landing does not describe this tree")
    return dict(repository=pin.repository, workHead=head, prefix=pin.prefix_sha256, record=pin.record,
                landing=prior, commit=line, tree=tree, renderer=RENDERER)


def _entries(stream):
    """Cap the whole scan and each unfinished path without holding a copy of the listing."""
    total, tail = 0, b""
    while block := stream.read(min(64 << 10, MAX_LIST - total + 1)):
        total += len(block)
        require(total <= MAX_LIST, "tree listing exceeds limit")
        rows = (tail + block).split(b"\0")
        tail = rows.pop()
        require(len(tail) <= MAX_ENTRY, "oversized tree entry")
        for row in rows:
            require(len(row) <= MAX_ENTRY, "oversized tree entry")
            meta, path = row.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            yield path.decode(), mode, kind, full_sha(oid)
    require(not tail, "incomplete tree listing")


def _listing(root, tree):
    """Read only directory metadata. No size or content lookups for kept outputs."""
    args = [*git_objects.git_command(root), "ls-tree", "-r", "-t", "-z", "--full-tree", tree, "--",
            layout.RESULTS, layout.JOBS]
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        try:
            yield from _entries(process.stdout)
            require(process.wait(timeout=10) == 0, "incomplete tree listing")
        finally:
            if process.poll() is None:
                process.kill()


def _paths(root, tree):
    folder, jobs, found, nested, notes = False, {}, {}, [], []
    for path, mode, kind, oid in _listing(root, tree):
        if path == layout.RESULTS:
            require(kind == "tree", "results is not a directory")
            folder = True
        if kind == "tree":
            continue
        if job := layout.job_id_of(path):
            require(mode in ("100644", "100755") and kind == "blob", "non-regular specification")
            if job in jobs:
                if jobs[job][1] != oid:
                    raise Discrepancy("duplicate-identity")
                notes.append("duplicate-spec-identical")
                path = min([path, jobs[job][0]], key=lambda p: p.count("/"))
            jobs[job] = path, oid
        inside = layout.result_id_of(path)
        if inside and path.endswith("/index.json"):
            nested.append(path)
        require(len(jobs) + len(nested) <= MAX_NAMES, "too many specification or nested index names")
        if not inside or inside[1] != "result.json":
            continue
        require(mode in ("100644", "100755") and kind == "blob", "non-regular receipt")
        job = inside[0]
        if job in found:
            old, previous = found[job]
            if oid != previous:
                raise Discrepancy("duplicate-identity")
            notes.append("duplicate-receipt-identical")
            path = min([path, old], key=lambda p: p.count("/"))
        found[job] = path, oid
        require(len(found) <= MAX_JOBS, "too many receipts")
    if found.keys() - jobs:
        raise Discrepancy("receipt-without-spec")
    for job, (path, _) in found.items():
        if path.count("/") != jobs[job][0].count("/") + 1:
            notes.append("mixed-layout")
    return folder, jobs.keys(), found, nested, notes


def _receipt(raw, job):
    try:
        doc = _json(raw)
        if doc["id"] != job:
            raise Discrepancy("receipt-id-mismatch")
        if (doc["schema"] not in ("verification-result/v1", "itl-job-result/v2")
                or doc["status"] not in ("passed", "failed", "timeout", "out-of-memory", "error", "cancelled")
                or not isinstance(doc["summary"], str) or not isinstance(doc["sourceCommit"], str)
                or not isinstance(doc["finishedAt"], (str, type(None)))
                or not all(isinstance(doc[k], list) for k in ("steps", "outputs", "attention"))
                or not all(isinstance(x, str) for x in doc["attention"])
                or not all(isinstance(doc.get(k), (dict, type(None))) for k in ("usage", "runner", "estimate"))
                or not isinstance(doc["job"]["spec"], dict)):
            raise ValueError
        if doc["job"]["spec"].get("id") != job:
            raise Discrepancy("receipt-id-mismatch")
        # These collections can be much larger than the entire index.
        del doc["steps"], doc["outputs"]
        entry = records.index_entry(doc, "")
        if (not all(isinstance(entry[k], (str, type(None))) for k in ("host", "title"))
                or not isinstance(entry["capabilities"], list)
                or not all(isinstance(c, str) for c in entry["capabilities"])
                or not isinstance(entry["links"], dict)
                or any(k in entry and not isinstance(entry[k], str) for k in ("purpose", "case"))
                or type(entry["peakMemoryBytes"]) not in (int, type(None))
                or type(entry["wallSeconds"]) not in (int, float, type(None))):
            raise ValueError
        return doc
    except Discrepancy:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise Discrepancy("malformed-receipt") from None


def _census(writer, found):
    """Check size and total work before reading any receipt bodies."""
    order = sorted(found)
    pages, total = [], 0
    for start in range(0, len(order), PAGE):
        jobs = order[start:start + PAGE]
        names = "".join(found[j][1] + "\n" for j in jobs).encode()
        sizes = writer.call("cat-file", "--batch-check", data=names).splitlines()
        require(len(sizes) == len(jobs), "incomplete receipt census")
        todo = []
        for job, row in zip(jobs, sizes, strict=True):
            fields = row.decode().split()
            oid = found[job][1]
            require(len(fields) == 3 and fields[:2] == [oid, "blob"], "missing receipt blob")
            size = int(fields[2])
            total += size
            require(0 < size <= MAX_RECEIPT and total <= MAX_INPUT, "receipt budget exceeded")
            todo.append((oid, size))
        pages.append((jobs, todo))
    return pages, total


def _weight(value):
    """Charge repeated references too. Only acyclic JSON values enter the row builder."""
    size = sys.getsizeof(value)
    if isinstance(value, dict):
        size += sum(sys.getsizeof(k) + _weight(v) for k, v in value.items())
    elif isinstance(value, list):
        size += sum(map(_weight, value))
    return size


def _verified(root, found, pages):
    for jobs, todo in pages:
        with closing(git_objects.blobs(root, todo)) as blobs:
            for job, (_, size), (oid, _, raw) in zip(jobs, todo, blobs, strict=True):
                path, expected = found[job]
                require(oid == expected and len(raw) == size and git_objects.git_blob_id(raw, len(oid)) == oid,
                        "receipt differs from its tree")
                yield job, path, _receipt(raw, job)


class _Receipts:
    """The canonical builder visits each ID once in sorted order. Decode just that receipt."""
    def __init__(self, found, rows):
        self.found, self.rows = found, rows
        self.retained = 0

    def __iter__(self):
        return iter(self.found)

    def __getitem__(self, job):
        identity, path, doc = next(self.rows, (None, None, None))
        require(identity == job, "incomplete or out-of-order receipt stream")
        entry = records.index_entry(doc, path[len(layout.RESULTS) + 1:])
        self.retained += _weight(entry)
        require(self.retained <= MAX_RETAINED, "retained row budget exceeded")
        return path, doc


def _render(documents):
    encoder = json.JSONEncoder(indent=2, ensure_ascii=False, allow_nan=False)
    files, total = {}, 0
    for path, document in documents.items():
        out = io.BytesIO()
        total += 1  # final newline
        require(total <= MAX_OUTPUT, "index budget exceeded")
        for part in encoder.iterencode(document):
            chunk = part.encode()
            total += len(chunk)
            require(total <= MAX_OUTPUT, "index budget exceeded")
            out.write(chunk)
        out.write(b"\n")
        files[path] = out.getvalue()
    return files, total


def _build(writer, scope):
    folder, jobs, found, nested, notes = _paths(writer.root, scope["tree"])
    pages, total = _census(writer, found)
    with closing(_verified(writer.root, found, pages)) as rows:
        receipts = _Receipts(found, rows)
        documents = records.index_documents(receipts) if folder else {}
        # The last Git process can fail after yielding its final blob.
        require(next(rows, None) is None, "unconsumed receipt page")
    files, size = _render(documents)
    scope = dict(scope, indexDigests={p: sha256(raw).hexdigest() for p, raw in files.items()})
    return dict(state="complete" if folder else "absent", scope=scope, documents=files,
                receipts=len(found), receiptBytes=total, indexBytes=size, jobsWithoutResult=len(jobs - found.keys()),
                receiptPages=len(pages), retainedBytes=receipts.retained, notes=notes, nestedIndexes=sorted(nested))


def project(root, raw, pin):
    """Use only a separately pinned Work answer and the local, isolated repository it describes."""
    try:
        require(isinstance(pin, Pin), "missing independent selection")
        if pin.clearance == "held":
            return dict(state="held", reason="selection withheld")
        require(pin.clearance == "clear" and isinstance(raw, bytes), "unverified selection")
        with git_objects.offline():
            writer = commit_writer.Authority(root)
            if writer.ref(CONTROL):
                return dict(state="held", reason="writer barrier needs separate verification")
            scope = _select(writer, raw, pin)
            result = _build(writer, scope)
            require(not writer.ref(CONTROL), "writer control changed")
            return result
    except Discrepancy as exc:
        return dict(state="discrepancy", reason=str(exc))
    except Incomplete as exc:
        return dict(state="incomplete", reason=str(exc))
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, OSError, RuntimeError,
            subprocess.SubprocessError, RecursionError):
        return dict(state="incomplete", reason="invalid or unavailable landing, tree or receipt")


def compare(view, saved):
    """Compare supplied index bytes separately. Never open a nested output to resolve a disagreement."""
    wanted = view["documents"]
    nested = set(view["nestedIndexes"])
    given = saved.keys() - nested
    return dict(missing=sorted(wanted.keys() - given), obsolete=sorted(given - wanted.keys()),
                changed=sorted(p for p in given & wanted.keys() if saved[p] != wanted[p]),
                nested=sorted(nested))
