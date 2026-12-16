"""Verify local Codex receipts and stop a prompt edit at its first unsupported reply."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import bundle, digest, encode, files, turn_protocol as protocol, witness


def arguments(p):
    p.add_argument("receipts", type=Path, nargs="+", help="one or more signed .turn.loop files in review order")
    p.add_argument("--pin", help="require this digest of the ordered original receipts")
    p.add_argument("--at", type=int, help="one-based turn to change")
    p.add_argument("--prompt", nargs=2, type=Path, metavar=("TEXT", "OPENING"),
                   help="compare exact candidate bytes with this turn's prompt using its .prompt.open file")
    p.add_argument("--open", action="append", nargs=4, metavar=("TURN", "ROLE", "TEXT", "OPENING"),
                   help="check original prompt or reply bytes against that role's commitment (repeatable)")
    p.add_argument("--expect", help="require this digest of the complete comparison")
    p.add_argument("--check", action="store_true", help="require a supported reply at every selected turn")
    p.add_argument("--json", action="store_true", help="show all signatures' fingerprints, coverage and decisions")
    p.add_argument("--html", type=Path, help="write a private interactive report without prompt or reply text")


def inspect(raw):
    """A valid start on its own says nothing about dispatch or completion."""
    signer = digest(bundle._hex(json.loads(raw.partition(b"\n")[0])["body"]["witness"]))
    frames = witness._verify(raw, signer, protocol.FRAME)
    started, start = next(frames)
    q = start["request"]
    protocol.validate(q)
    before = protocol.request_id(signer, q)
    if set(start) != {"request", "before"} or start["before"] != before:
        raise ValueError("inconsistent turn request commitment")
    finished, close = next(frames, (None, None))
    if finished is None:
        assessment = dict(status="unconfirmed", reason="No signed completion", thread=None,
                          reply=None, events=0, tools=0, elapsedNs=None)
    else:
        assessment = protocol.assess(q, close["result"])
        if (set(close) != {"result", "assessment"} or encode(close["assessment"]) != encode(assessment)
                or next(frames, None) is not None):
            raise ValueError("turn assessment differs from its signed stream or has trailing records")
    return dict(receiptSha256=digest(raw), signer=signer, started=started, finished=finished,
                request=q, before=before, **assessment)


def read(paths):
    rows, signers, last, owners = [], set(), {}, {}
    for n, path in enumerate(paths, 1):
        row = dict(inspect(path.read_bytes()), number=n)
        q = row["request"]
        if row["signer"] in signers:
            raise ValueError("repeated turn key")
        signers.add(row["signer"])
        # A different session identifier cannot make the same thread independent.
        for thread in (q["resume"], row["thread"]):
            if thread and owners.setdefault(thread, q["session"]) != q["session"]:
                raise ValueError("one thread appears under multiple sessions")
        prev = last.get(q["session"])
        if prev:
            if q["attempt"] <= prev["request"]["attempt"]:
                raise ValueError(f"out-of-order or repeated session attempt at turn {n}")
            if q["attempt"] == prev["request"]["attempt"] + 1:
                if q["parent"] != prev["receiptSha256"]:
                    raise ValueError(f"different parent receipt at turn {n}")
                if prev["status"] == "complete" and prev["thread"] != q["resume"]:
                    raise ValueError(f"resumed thread differs at turn {n}")
        row["gap"] = bool(q["resume"] and (not prev or q["attempt"] > prev["request"]["attempt"] + 1))
        last[q["session"]] = row
        rows.append(row)
    sha = digest(encode([protocol.FRAME, [r["receiptSha256"] for r in rows]]))
    return rows, sha


def block(row, role, text, opening):
    if role not in ("prompt", "reply"):
        raise ValueError("choose prompt or reply")
    proof = bundle.read(Path(opening))
    expected = dict(schema=protocol.OPENING, signer=row["signer"], role=role, nonce=proof["nonce"])
    if proof != expected:
        raise ValueError("opening belongs to another turn or role")
    raw = Path(text).read_bytes()
    nonce = bundle._hex(proof["nonce"])
    if role == "prompt":
        if digest(nonce) != row["request"]["promptKey"]:
            raise ValueError("wrong prompt opening")
        if not raw.decode().strip() or b"\0" in raw:
            raise ValueError("expected nonempty UTF-8 prompt text")
    return protocol.commit(row["signer"], role, proof["nonce"], raw)


def compare(rows, sha, proposal=None, openings=()):
    """Replay independent chains. No observation can satisfy a different request, even on one thread."""
    blocked, decisions = {}, []
    for source in rows:
        n, q = source["number"], source["request"]
        keys = [q["session"]]
        if q["launch"]:
            keys.append(q["launch"]["run"])
        prior = min((blocked[k] for k in keys if k in blocked), default=None)
        row = dict(source, after=None, historicalReply=None, blockedBy=None)
        if prior:
            row.update(outcome="dependent", blockedBy=prior)
        elif row["gap"]:
            row.update(outcome="unknown", reason="Earlier session context outside the supplied chain")
        else:
            proposed = dict(q, prompt=proposal["prompt"]) if proposal and proposal["at"] == n else q
            row["after"] = protocol.request_id(row["signer"], proposed)
            if row["before"] != row["after"]:
                row["outcome"] = "fresh"
            elif row["reply"]:
                row.update(outcome="recorded", historicalReply=row["reply"])
            else:
                row["outcome"] = "unknown"
        if row["outcome"] != "recorded":
            for key in keys:
                blocked[key] = prior or n
        decisions.append(row)
    if proposal and decisions[proposal["at"] - 1]["after"] is None:
        raise ValueError("cannot edit a prompt behind an earlier gap or interruption")
    counts = Counter(r["outcome"] for r in decisions)
    summary = {k: counts[k] for k in ("recorded", "fresh", "dependent", "unknown")}
    summary.update(total=len(rows), complete=sum(r["status"] == "complete" for r in rows),
                   unconfirmed=sum(r["status"] == "unconfirmed" for r in rows),
                   interrupted=sum(r["status"] == "interrupted" for r in rows))
    return dict(schema="factory-turn-review/v1", historySha256=sha, proposal=proposal,
                openings=list(openings), summary=summary, rows=decisions)


def run(args, offline):
    sys.addaudithook(offline)
    rows, sha = read(args.receipts)
    if args.pin is not None and args.pin != sha:
        raise ValueError("turn selection differs from the supplied pin")

    def select(n):
        if not 1 <= n <= len(rows):
            raise ValueError("turn outside the supplied range")
        return rows[n - 1]

    openings = []
    for number, role, text, proof in args.open or ():
        row = select(int(number))
        expected = block(row, role, text, proof)
        actual = row["request"]["prompt"] if role == "prompt" else row["reply"]
        if expected != actual:
            raise ValueError(f"no matching {role} at turn {number}")
        checked = dict(number=row["number"], role=role)
        if checked in openings:
            raise ValueError("repeated turn opening")
        openings.append(checked)
    if (args.at is None) != (args.prompt is None):
        raise ValueError("a prompt comparison requires --at and --prompt")
    proposal = None
    if args.prompt:
        proposal = dict(at=args.at, prompt=block(select(args.at), "prompt", *args.prompt))
    report = compare(rows, sha, proposal, openings)
    pin = digest(encode(report))
    if args.expect is not None and args.expect != pin:
        raise ValueError("turn report differs from the supplied pin")
    if args.html:
        from . import turn_page
        files.put(args.html, turn_page.render(report, pin).encode())
    s = report["summary"]
    if args.json:
        print(encode(report).decode())
    else:
        print(f"Local adapter signatures · {s['complete']}/{s['total']} complete · "
              f"{s['interrupted']} interrupted · {s['unconfirmed']} without a signed close")
        print(f"{s['recorded']} replies retained · {s['fresh']} new requests · {s['dependent']} dependent · "
              f"{s['unknown']} unknown · {len(openings)} original blocks checked")
        for row in report["rows"]:
            q = row["request"]
            why = f"blocked by turn {row['blockedBy']}" if row["blockedBy"] else row["reason"]
            print(f"  {row['number']} · {q['model']} · {q['effort']} · {row['outcome']}"
                  + (f" · {why}" if why else ""))
        print("Signers report local CLI activity only. Provider, full context and omitted attempts remain unverified.")
        print("History SHA-256", sha)
        print("Report SHA-256", pin)
    return int(args.check and s["recorded"] != s["total"])
