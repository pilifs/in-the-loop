"""Select signed decisions and verify their coverage without the full history."""
from copy import deepcopy
from pathlib import Path
import re
import sys

import inbox_policy
from . import bundle, delivery, digest, edits, encode, engine, files, merkle, projection, rules

INDEX = "factory-review-index/v1"
SELECTION = "factory-review-selection/v1"
LABELS = ("intended", "unexpected", "unknown", "violation", "open", "crossing", "passed-crossing",
          "inbox-change", "inbox-open")
FIELDS = ("intended", "unexpected", "unknown", "violations", "open", "crossings", "crossingPasses",
          "inboxChanges", "inboxOpen")


def _record(row):
    notice = row.get("delivery", {})
    crossing = any(s["crossed"] for s in row["steps"])
    flags = [row["outcome"] == word for word in LABELS[:3]]
    flags.extend((row["violations"], row["open"], crossing, crossing and row["evidence"]["status"] == "passed",
                  notice.get("changed"), notice.get("open")))
    return [sum(1 << i for i, value in enumerate(flags) if value), digest(encode(row))]


def _code():
    return dict(engine=files.source_digest(engine), rules=files.source_digest(rules.time_v1),
                inbox=files.source_digest(inbox_policy), delivery=files.source_digest(delivery))


def _totals(report):
    return dict(edits.counts(report), inboxOpen=report["inbox"]["open"])


def header(package, report, root):
    body, history = package["body"], package["history"]
    return dict(schema=INDEX, publisher=body["publisher"], manifestSha256=digest(encode(body)),
                reportSha256=body["review"]["reportSha256"], historySha256=report["historySha256"],
                originalSha256=history["originalSha256"], sourceGaps=history["sourceGaps"],
                revision=report["revision"], policy=report["policy"], code=_code(), root=root,
                totals=_totals(report))


def _node(pair):
    if (type(pair) is not list or len(pair) != 2 or type(pair[0]) is not int
            or not 0 <= pair[0] < 1 << len(LABELS)):
        raise ValueError("invalid index labels")
    bundle.unhex(pair[1])


def _position(job, count):
    if not isinstance(job, str) or not re.fullmatch(r"job-[0-9]{6}", job) or not 1 <= int(job[4:]) <= count:
        raise ValueError("expected a numbered job in the signed range")
    return int(job[4:]) - 1


def _authenticate(index, publisher):
    if set(index) != {"body", "signature"} or not publisher:
        raise ValueError("a signed index and publisher fingerprint are required")
    body = index["body"]
    bundle.verify_publisher(body, index["signature"], publisher)
    if (set(body) != {"schema", "publisher", "manifestSha256", "reportSha256", "historySha256", "originalSha256",
                      "sourceGaps", "revision", "policy", "code", "root", "totals"}
            or body["schema"] != INDEX or body["code"] != _code()
            or type(body["sourceGaps"]) is not int or body["sourceGaps"] < 0):
        raise ValueError("unsupported signed index or reader")
    bundle.unhex(body["revision"], 40)
    for key in ("manifestSha256", "reportSha256", "historySha256", "originalSha256"):
        bundle.unhex(body[key])
    if type(body["root"]) is not list or len(body["root"]) != 2:
        raise ValueError("invalid evidence root")
    count, root = body["root"]
    projection.alias(count)
    _node(root)
    _coverage(body["totals"], count, root[0])
    policy = body["policy"]
    for job in policy["keepJobs"]:
        _position(job, count)
    engine.check_policy(policy, set(policy["keepJobs"]))
    return body


def _coverage(totals, count, labels):
    if (type(totals) is not dict or set(totals) != {*FIELDS, "preserved"}
            or any(type(n) is not int or not 0 <= n <= count for n in totals.values())
            or sum(totals[k] for k in edits.COUNTS[:4]) != count
            or totals["violations"] > totals["unknown"]
            or not totals["crossingPasses"] <= totals["crossings"] <= totals["open"]
            or totals["open"] > totals["intended"] + totals["unexpected"]
            or totals["inboxOpen"] + totals["inboxChanges"] > count
            or sum(1 << i for i, key in enumerate(FIELDS) if totals[key]) != labels):
        raise ValueError("publisher counts disagree with signed coverage")


def _request(count, matches, jobs, first):
    if first and (jobs or not matches):
        raise ValueError("--first needs --match and cannot include named jobs")
    if not (matches or jobs) or len(set(matches)) != len(matches) or len(set(jobs)) != len(jobs):
        raise ValueError("choose at least one label or numbered job without duplicates")
    return sum(1 << LABELS.index(name) for name in matches), sorted(_position(job, count) for job in jobs)


class Index:
    """Prepare after a full package replay. Keep bodies outside the native index."""

    def __init__(self, report):
        self.rows = report["rows"]
        self.tree = merkle.Index([_record(row) for row in self.rows])
        self.root = self.tree.select(0, [])[0]

    def select(self, index, matches, jobs, *, first=False):
        mask, positions = _request(len(self.rows), matches, jobs, first)
        root, chosen, hidden = self.tree.first(mask) if first else self.tree.select(mask, positions)
        if root != self.root or encode(root) != encode(index["body"]["root"]):
            raise ValueError("selection belongs to a different index")
        inputs = []
        for pos in chosen:
            row = self.rows[pos]
            counts = bundle.notification(row["delivery"]) if "delivery" in row else None
            inputs.append([row["evidence"], counts])
        return dict(schema=SELECTION, index=index, inputs=inputs, hidden=hidden)


def prepare(package, index, publisher):
    """Audit the whole index against the original numbered import."""
    body = _authenticate(index, publisher)
    report, _ = bundle.inspect(package, publisher=publisher)
    return _audit(package, report, body)


def check_parent(package, report, index, publisher):
    """Check a script's parent against both signatures and the complete index."""
    body = _authenticate(index, publisher)
    bundle.authenticate(package, publisher)
    if digest(encode(report)) != package["body"]["review"]["reportSha256"]:
        raise ValueError("selection needs the signed parent report")
    _audit(package, report, body)


def _audit(package, report, body):
    table = Index(report)
    if encode(header(package, report, table.root)) != encode(body):
        raise ValueError("signed index differs from full replay")
    return table


def _replay(body, inputs):
    # A keepJobs entry outside this selection cannot affect these independent
    # rows. Retain the complete policy in the signed header and the result.
    facts, inbox = [], {}
    positions = []
    for pos in sorted(inputs):
        fact, counts = inputs[pos]
        key = fact["id"]
        positions.append(pos)
        projected = projection.project(fact, pos + 1, fact["commitment"])
        if encode(projected) != encode(fact):
            raise ValueError("unexpected fields in selected job")
        facts.append(fact)
        if counts is not None:
            if encode(bundle.notification(counts)) != encode(counts):
                raise ValueError("unexpected fields in selected notification")
            inbox[key] = counts
    if not facts:
        return [], dict.fromkeys(body["totals"], 0)
    report = _review(body, facts, inbox, body["policy"])
    return list(zip(positions, report["rows"], strict=True)), _totals(report)


def _review(body, facts, inbox, policy):
    keep = sorted({f["id"] for f in facts}.intersection(policy["keepJobs"]))
    history = dict(revision=body["revision"], sourceGaps=body["sourceGaps"], jobs=facts, inbox=inbox)
    return files.review(history, body["historySha256"], dict(policy, keepJobs=keep))


def _index(packet):
    if not isinstance(packet, dict) or set(packet) != {"schema", "index", "inputs", "hidden"} or packet["schema"] != SELECTION:
        raise ValueError("expected signed review selection")
    return packet["index"]


def _paths(packet, body):
    inputs, hidden = packet["inputs"], packet["hidden"]
    count = body["root"][0]
    if type(hidden) is not list or type(inputs) is not list or len(hidden) + len(inputs) > count:
        raise ValueError("invalid selection size")
    for node in hidden:
        _node(node)
    positions = []
    for pair in inputs:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not dict:
            raise ValueError("invalid selected input")
        pos = _position(pair[0]["id"], count)
        if positions and positions[-1] >= pos:
            raise ValueError("unordered or repeated job in selection")
        positions.append(pos)
    return positions, hidden


def _additions(index, patches):
    """Require independent byte pins. Check the entire preview on the replayed rows below."""
    groups = []
    for raw, pin in patches:
        if type(raw) is not bytes or type(pin) is not str:
            raise ValueError("expected proposal bytes and a supplied pin")
        doc = edits.decode(raw, pin)
        if doc.get("schema") != edits.INDEXED or encode(doc["index"]) != encode(index):
            raise ValueError("expected an indexed proposal against this signed parent")
        groups.append((sorted(edits.additions(doc, index["body"]["policy"])), raw, pin))
    if not groups:
        raise ValueError("supply at least one pinned exception proposal")
    return groups


def _missing(gap):
    start, end = projection.alias(gap.start + 1), projection.alias(gap.start + gap.length)
    return ValueError(f"selection omits a required label or one of the requested jobs in {start} through {end}")


class Disclosure:
    """Replay the union once. Every packet must independently reproduce the signed root."""

    def __init__(self, packet, publisher, others=()):
        self.index = deepcopy(_index(packet))
        body = self.body = _authenticate(self.index, publisher)
        count = body["root"][0]
        paths = []
        self.inputs = {}

        def add(item):
            positions, hidden = _paths(item, body)
            paths.append((positions, deepcopy(hidden)))
            for pos, pair in zip(positions, item["inputs"], strict=True):
                if pos in self.inputs and encode(self.inputs[pos]) != encode(pair):
                    raise ValueError("different inputs for the same selected job")
                self.inputs[pos] = deepcopy(pair)

        add(packet)
        for other in others:
            if encode(_index(other)) != encode(self.index):
                raise ValueError("selections need the same signed index")
            add(other)
        self.chosen, self.visible = _replay(body, self.inputs)
        self._changes = {row["id"]: (pos, row) for pos, row in self.chosen
                         if row["outcome"] in ("intended", "unexpected")}
        records = {pos: [pos, *_record(row)] for pos, row in self.chosen}
        self.tree = merkle.Disclosure(body["root"], [([records[pos] for pos in ids], hidden) for ids, hidden in paths])
        self.remaining = {key: n - self.visible[key] for key, n in body["totals"].items()}
        # A bit in three disjoint hidden spans means at least three occurrences.
        # Recheck after joining, when the peer may know strictly tighter bounds.
        masks = [1 << i for i in range(len(FIELDS))]
        self.omitted = 0
        for key, bit, (low, high) in zip(FIELDS, masks, self.tree.bounds(masks), strict=True):
            if not low <= self.remaining[key] <= high:
                raise ValueError(f"publisher total for {key} outside hidden evidence bounds")
            if low:
                self.omitted |= bit
        _coverage(self.remaining, count - len(self.chosen), self.omitted)

    def _replay_changes(self, jobs):
        if len(set(jobs)) != len(jobs) or any(key not in self._changes for key in jobs):
            raise ValueError("each exception needs a distinct disclosed change")
        changes = [self._changes[key] for key in sorted(jobs)]
        keep, after = _protected(self.body, [row for _, row in changes])
        replacements = {}
        for (pos, before), row in zip(changes, after["rows"], strict=True):
            if before["id"] != row["id"]:
                raise ValueError("replacement changed job order")
            replacements[row["id"]] = [pos, *_record(row)]
        return keep, replacements, after["rows"]

    def _proposal(self, jobs, root, counts):
        preview = dict(zip(FIELDS, counts, strict=True))
        preview["preserved"] = root[0] - sum(counts[:3])
        _coverage(preview, root[0], root[1][0])
        return dict(schema=edits.INDEXED, index=deepcopy(self.index), keepJobs=jobs, preview=dict(preview, root=root))

    def protect(self, jobs=None):
        """Keep the original decision at each requested, disclosed change."""
        keep, edits_by_job, _ = self._replay_changes(self._changes if jobs is None else jobs)
        root, counts = self.tree.revise(list(edits_by_job.values()), [self.body["totals"][k] for k in FIELDS])
        return self._proposal(keep, root, counts)

    def after(self, patches, matches=(), *, first=False):
        """Return a minimal original packet and the projection under pinned (bytes, SHA-256) patches."""
        mask = _request(self.body["root"][0], matches, (), first)[0] if matches or first else 0
        groups = _additions(self.index, patches)
        # Each job depends only on its own exception. Replay overlaps once,
        # then check each contributor's exact root and totals in isolation.
        keep, changes, revised = self._replay_changes({key for group, _, _ in groups for key in group})
        totals = [self.body["totals"][k] for k in FIELDS]
        inherited = self.body["policy"]["keepJobs"]
        for group, raw, _ in groups:
            root, counts = self.tree.revise([changes[key] for key in group], totals)
            proposal = self._proposal(sorted(inherited + group), root, counts)
            if encode(proposal) + b"\n" != raw:
                raise ValueError("exception proposal differs from selected replay")
        try:
            root, counts, hits, positions, hidden = self.tree.select_after(
                list(changes.values()), totals, mask, first=first)
        except merkle.Withheld as gap:
            raise _missing(gap) from None
        packet = self._packet(positions, hidden)
        combined = self._proposal(keep, root, counts)
        outcome = dict(patches=[pin for _, _, pin in groups], patchSha256=digest(encode(combined) + b"\n"),
                       keepJobs=keep, preview=combined["preview"], first=first, labels=sorted(matches),
                       matches=[projection.alias(pos + 1) for pos in hits],
                       rows=deepcopy(revised))
        return packet, outcome

    def _packet(self, positions, hidden):
        return deepcopy(dict(schema=SELECTION, index=self.index, inputs=[self.inputs[pos] for pos in positions],
                             hidden=hidden))

    def select(self, matches, jobs, *, first=False):
        mask, positions = _request(self.body["root"][0], matches, jobs, first)
        try:
            root, chosen, hidden = self.tree.select(mask, positions, first=first)
        except merkle.Withheld as gap:
            raise _missing(gap) from None
        if root != self.body["root"]:
            raise ValueError("selection belongs to a different index")
        return self._packet(chosen, hidden)


def verify(packet, publisher, matches=(), jobs=(), openings=(), *, first=False, proposal=False, after=()):
    """Demand the recipient's own query. A different valid subset is insufficient."""
    if after and jobs:
        raise ValueError("--after accepts label queries only")
    if first and not after:
        count = _index(packet)["body"]["root"][0]
        projection.alias(count)
        if (type(packet["inputs"]) is not list or type(packet["hidden"]) is not list
                or len(packet["inputs"]) > 1 or len(packet["hidden"]) > max(1, (count - 1).bit_length())):
            raise ValueError("expected a single path for the first match")
    view = Disclosure(packet, publisher)
    body, chosen, visible = view.body, view.chosen, view.visible
    count = body["root"][0]
    if after:
        requested, outcome = view.after(after, matches, first=first)
    else:
        requested = view.select(matches, jobs, first=first)
    # Re-selection can only remove positions from a valid packet.
    if len(requested["inputs"]) != len(chosen):
        raise ValueError("selection differs from requested jobs or omits a required label")
    records = {fact["id"]: (fact, counts) for fact, counts in packet["inputs"]}
    opened = {}
    for item in openings:
        key = projection.alias(item["index"])
        if key not in records or key in opened:
            raise ValueError("opening outside selection or repeated")
        _, opened[key] = bundle.check_opening(item, body["manifestSha256"], body["originalSha256"], *records[key])
    result = dict(publisher=publisher, manifestSha256=body["manifestSha256"], reportSha256=body["reportSha256"],
                  historySha256=body["historySha256"], policy=body["policy"], revision=body["revision"],
                  total=count, selected=len(chosen), withheld=count - len(chosen), sourceGaps=body["sourceGaps"],
                  completeFor=[name for i, name in enumerate(LABELS) if not (1 << i) & view.omitted],
                  publisherTotals=body["totals"], selectedTotals=visible, withheldViolations=view.remaining["violations"],
                  fullReportChecked=False, sourceChecked=False,
                  opened=opened, rows=[row for _, row in chosen])
    if after:
        result["after"] = outcome
    elif first:
        result["firstFor"] = sorted(matches)
    if proposal:
        result["proposal"] = view.protect()
    return result


def _protected(result, rows):
    policy = result["policy"]
    changed = [r["id"] for r in rows if r["outcome"] in ("intended", "unexpected")]
    if not changed:
        raise ValueError("no changed decision in this selection")
    jobs = sorted(set(policy["keepJobs"]).union(changed))
    if jobs == policy["keepJobs"]:
        raise ValueError("selected jobs are already protected")
    after = _review(result, [r["evidence"] for r in rows],
                    {r["id"]: bundle.notification(r["delivery"]) for r in rows if "delivery" in r},
                    dict(policy, keepJobs=jobs))
    return jobs, after


def protect(result):
    """Legacy count-only proposal from an already exported v1 JSON answer."""
    policy = result["policy"]
    jobs, after = _protected(result, result["rows"])
    preview = {k: result["publisherTotals"][k] - result["selectedTotals"][k] + n
               for k, n in edits.counts(after).items()}
    return dict(schema=edits.SCHEMA, historySha256=result["historySha256"],
                parentReportSha256=result["reportSha256"], keep=policy["keep"], keepJobs=jobs, preview=preview)


def arguments(parser):
    parser.add_argument("file", type=Path, help="selection to verify or signed index for --package")
    parser.add_argument("--publisher", required=True, help="independently obtained publisher fingerprint")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--package", type=Path, help="audit this full package and extract a selection")
    source.add_argument("--combine", type=Path, action="append", help="include another selection from this index (repeatable)")
    parser.add_argument("--out", type=Path, help="extract the requested subset to a new file without private openings")
    parser.add_argument("--first", action="store_true", help="only the earliest job matching any requested label in ID order")
    parser.add_argument("--match", choices=LABELS, action="append", default=[], help="match any of these labels (repeatable)")
    parser.add_argument("--job", action="append", default=[], help="also require this numbered job (repeatable)")
    parser.add_argument("--open", action="append", type=Path, default=[], help="verify a separate private opening")
    parser.add_argument("--after", nargs=2, action="append", metavar=("PATCH", "SHA256"),
                        help="verify and combine indexed proposals before matching labels (repeatable)")
    parser.add_argument("--protect", type=Path, help="return a diff --patch proposal protecting selected changes")
    parser.add_argument("--expect-patch", metavar="SHA256", help="reproduce the exact exception file from this selection")
    parser.add_argument("--json", action="store_true", help="include decisions and all supplied openings")


def run(args):
    if args.package and not args.out:
        raise ValueError("--package requires --out")
    if args.out and args.protect and args.out.resolve() == args.protect.resolve():
        raise ValueError("the selection and patch need separate files")
    if args.after and args.job:
        raise ValueError("--after accepts label queries only")
    patches = [(Path(path).read_bytes(), pin) for path, pin in args.after or ()]
    packet = bundle.read(args.file)
    if args.package:
        table = prepare(bundle.read(args.package), packet, args.publisher)
        if patches:
            # Every new match lies among the edits. Other matches must
            # already carry the label under the signed parent.
            jobs = {key for group, _, _ in _additions(packet, patches) for key in group}
            packet = table.select(packet, args.match, jobs)
        else:
            packet = table.select(packet, args.match, args.job, first=args.first)
    if args.combine or (args.out and (patches or not args.package)):
        view = Disclosure(packet, args.publisher, (bundle.read(path) for path in args.combine or []))
        if patches:
            packet, _ = view.after(patches, args.match, first=args.first)
        else:
            packet = view.select(args.match, args.job, first=args.first)
    result = verify(packet, args.publisher, args.match, args.job,
                    [bundle.read(path) for path in args.open], first=args.first, after=patches,
                    proposal=args.protect is not None or args.expect_patch is not None)
    result["fullReportChecked"] = bool(args.package)
    patch = result.pop("proposal", None)
    if patch:
        raw = encode(patch) + b"\n"
        if args.expect_patch is not None and args.expect_patch != digest(raw):
            raise ValueError("exception proposal differs from supplied pin")
    if args.out:
        files.put(args.out, encode(packet) + b"\n")
    if patch:
        if args.protect:
            files.put(args.protect, raw)
        print("Unsigned exception proposal · SHA-256", digest(raw), file=sys.stderr)
        print("Check all decisions with diff --publisher PIN --patch FILE --expect-patch SHA256.", file=sys.stderr)
    if args.json:
        sys.stdout.buffer.write(encode(result) + b"\n")
    else:
        print(f"Pinned publisher · {result['selected']} of {result['total']} decisions selected · "
              f"{result['withheld']} withheld · {result['sourceGaps']} source gaps · {len(result['opened'])} opened")
        print("Full import replayed." if args.package else "Selected decisions replayed. Hidden labels and totals are publisher claims.")
        if patches:
            outcome = result["after"]
            print("Combined exception proposal · SHA-256", outcome["patchSha256"])
            if args.match:
                print("First match after exceptions" if args.first else "Matches after exceptions",
                      ", ".join(outcome["matches"]) or "none")
            for row in outcome["rows"]:
                print(row["id"], "after exceptions", row["outcome"], row["reason"] or "unchanged")
            print("Original decisions")
        elif args.first:
            print("First matching job in ID order." if result["selected"] else "No matching label in the signed range.")
        for row in result["rows"]:
            print(row["id"], row["outcome"], row["reason"] or "unchanged")
    if result["publisherTotals"]["violations"]:
        print(f"Baseline violations · {result['selectedTotals']['violations']} selected · "
              f"{result['withheldViolations']} reported outside the selection", file=sys.stderr)
        return 1
    return 0
