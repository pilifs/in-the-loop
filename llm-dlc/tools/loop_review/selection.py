"""Select signed decisions and verify their coverage without the full history."""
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
            or totals["crossingPasses"] > totals["crossings"]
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
    table = Index(report)
    if encode(header(package, report, table.root)) != encode(body):
        raise ValueError("signed index differs from full replay")
    return table


def _replay(body, inputs):
    # A keepJobs entry outside this selection cannot affect these independent
    # rows. Retain the complete policy in the signed header and the result.
    facts, inbox = [], {}
    positions = []
    for pair in inputs:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not dict:
            raise ValueError("invalid selected input")
        fact, counts = pair
        key = fact["id"]
        pos = _position(key, body["root"][0])
        if positions and positions[-1] >= pos:
            raise ValueError("unordered or repeated job in selection")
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


def verify(packet, publisher, matches=(), jobs=(), openings=(), *, first=False):
    """Demand the recipient's own query. A different valid subset is insufficient."""
    if set(packet) != {"schema", "index", "inputs", "hidden"} or packet["schema"] != SELECTION:
        raise ValueError("expected signed review selection")
    body = _authenticate(packet["index"], publisher)
    count = body["root"][0]
    mask, positions = _request(count, matches, jobs, first)
    inputs, hidden = packet["inputs"], packet["hidden"]
    if type(hidden) is not list or type(inputs) is not list or len(hidden) + len(inputs) > count:
        raise ValueError("invalid selection size")
    if first and (len(inputs) > 1 or len(hidden) > max(1, (count - 1).bit_length())):
        raise ValueError("expected a single path for the first match")
    for node in hidden:
        _node(node)
    chosen, visible = _replay(body, inputs)
    shown = [[pos, *_record(row)] for pos, row in chosen]
    if first:
        omitted = merkle.verify_first(body["root"], mask, shown, hidden)
    else:
        omitted = merkle.verify(body["root"], shown, hidden)
        required = set(positions)
        if (mask & omitted or not required.issubset(pos for pos, _, _ in shown)
                or any(pos not in required and not labels & mask for pos, labels, _ in shown)):
            raise ValueError("selection differs from requested jobs or omits a required label")
    remaining = {key: n - visible[key] for key, n in body["totals"].items()}
    _coverage(remaining, count - len(shown), omitted)
    records = {fact["id"]: (fact, counts) for fact, counts in inputs}
    opened = {}
    for item in openings:
        key = projection.alias(item["index"])
        if key not in records or key in opened:
            raise ValueError("opening outside selection or repeated")
        _, opened[key] = bundle.check_opening(item, body["manifestSha256"], body["originalSha256"], *records[key])
    result = dict(publisher=publisher, manifestSha256=body["manifestSha256"], reportSha256=body["reportSha256"],
                  historySha256=body["historySha256"], policy=body["policy"], revision=body["revision"],
                  total=count, selected=len(shown), withheld=count - len(shown), sourceGaps=body["sourceGaps"],
                  completeFor=[name for i, name in enumerate(LABELS) if not (1 << i) & omitted],
                  publisherTotals=body["totals"], selectedTotals=visible, withheldViolations=remaining["violations"],
                  fullReportChecked=False, sourceChecked=False,
                  opened=opened, rows=[row for _, row in chosen])
    if first:
        result["firstFor"] = sorted(matches)
    return result


def protect(result):
    """Return an ordinary exception patch. Unseen rows retain the signed counts."""
    policy = result["policy"]
    changed = [r for r in result["rows"] if r["outcome"] in ("intended", "unexpected")]
    if not changed:
        raise ValueError("no changed decision in this selection")
    jobs = sorted(set(policy["keepJobs"]).union(r["id"] for r in changed))
    if jobs == policy["keepJobs"]:
        raise ValueError("selected jobs are already protected")
    rows = result["rows"]
    after = _review(result, [r["evidence"] for r in rows],
                    {r["id"]: bundle.notification(r["delivery"]) for r in rows if "delivery" in r},
                    dict(policy, keepJobs=jobs))
    preview = {k: result["publisherTotals"][k] - result["selectedTotals"][k] + n
               for k, n in edits.counts(after).items()}
    return dict(schema=edits.SCHEMA, historySha256=result["historySha256"],
                parentReportSha256=result["reportSha256"], keep=policy["keep"], keepJobs=jobs, preview=preview)


def arguments(parser):
    parser.add_argument("file", type=Path, help="selection to verify or signed index for --package")
    parser.add_argument("--publisher", required=True, help="independently obtained publisher fingerprint")
    parser.add_argument("--package", type=Path, help="audit this full package and extract a selection")
    parser.add_argument("--out", type=Path, help="new selection file for --package, without private openings")
    parser.add_argument("--first", action="store_true", help="only the earliest job matching any requested label in ID order")
    parser.add_argument("--match", choices=LABELS, action="append", default=[], help="match any of these labels (repeatable)")
    parser.add_argument("--job", action="append", default=[], help="also require this numbered job (repeatable)")
    parser.add_argument("--open", action="append", type=Path, default=[], help="verify a separate private opening")
    parser.add_argument("--protect", type=Path, help="return a diff --patch proposal protecting selected changes")
    parser.add_argument("--json", action="store_true", help="include decisions and all supplied openings")


def run(args):
    if bool(args.package) != bool(args.out):
        raise ValueError("use --package and --out together")
    if args.out and args.protect and args.out.resolve() == args.protect.resolve():
        raise ValueError("the selection and patch need separate files")
    packet = bundle.read(args.file)
    if args.package:
        table = prepare(bundle.read(args.package), packet, args.publisher)
        packet = table.select(packet, args.match, args.job, first=args.first)
    result = verify(packet, args.publisher, args.match, args.job,
                    [bundle.read(path) for path in args.open], first=args.first)
    result["fullReportChecked"] = bool(args.package)
    patch = protect(result) if args.protect else None
    if args.out:
        files.put(args.out, encode(packet) + b"\n")
    if patch:
        files.put(args.protect, encode(patch) + b"\n")
        print("Unsigned exception proposal. Check the preview on the full package with diff --patch.", file=sys.stderr)
    if args.json:
        sys.stdout.buffer.write(encode(result) + b"\n")
    else:
        print(f"Pinned publisher · {result['selected']} of {result['total']} decisions selected · "
              f"{result['withheld']} withheld · {result['sourceGaps']} source gaps · {len(result['opened'])} opened")
        print("Full import replayed." if args.package else "Selected decisions replayed. Hidden labels and totals are publisher claims.")
        if args.first:
            print("First matching job in ID order." if result["selected"] else "No matching label in the signed range.")
        for row in result["rows"]:
            print(row["id"], row["outcome"], row["reason"] or "unchanged")
    if result["publisherTotals"]["violations"]:
        print(f"Baseline violations · {result['selectedTotals']['violations']} selected · "
              f"{result['withheldViolations']} reported outside the selection", file=sys.stderr)
        return 1
    return 0
