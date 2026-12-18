"""Offline inference investigations. Histories and reviewer returns are data."""
from __future__ import annotations

import argparse
from hashlib import sha256
import os
import json
from pathlib import Path
import subprocess

HEADER = b'{"schema":"itl-inference/v1"}\n'
# These are recorded dependencies for refresh. Other relations are context
# for a reviewer, never an inference that a model received something.
DEPENDENCIES = {"from", "included", "uses", "span"}
RELATIONS = DEPENDENCIES | {"available", "selected", "cites", "retry", "previous", "references"}
MODES = {"derived", "external", "opaque", "gap"}
CAPTURE = {"complete", "partial", "reference", "prepared", "unavailable"}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def name(value):
    return isinstance(value, str) and bool(value)


def _object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=_object)


class Ledger:
    """Append in observation order. Names identify occurrences, even for identical bytes."""

    def __init__(self):
        self._hash = sha256(HEADER)
        self._lines = []
        self._slots = {}
        self._ids = []
        self._children = {}

    def __len__(self):
        return len(self._lines)

    @property
    def revision(self):
        return self._hash.hexdigest()

    def __getitem__(self, key):
        # Never give out a reference to a recorded mutable object.
        return json.loads(self._lines[self._slots[key]])

    def rows(self, start=0):
        for i in range(start, len(self)):
            yield json.loads(self._lines[i])

    def add(self, id, kind, source, *, facts=None, gaps=None, links=(), mode="external"):
        """An ordered link is [relation, earlier id, evidence] with optional byte span."""
        require(all(map(name, (id, kind, source))) and id not in self._slots, "invalid or duplicate observation")
        facts = {} if facts is None else facts
        gaps = {} if gaps is None else gaps
        require(isinstance(facts, dict) and isinstance(gaps, dict)
                and all(map(name, facts)) and all(map(name, gaps)) and all(map(name, gaps.values()))
                and not gaps.keys() & facts.keys(), "expected separate fields and gaps")
        require(mode in MODES and (mode != "gap" or gaps), "invalid observation boundary")
        capture = facts.get("capture")
        require(("capture" not in facts or capture in CAPTURE) and
                (kind != "attempt" or capture in CAPTURE), "specify the request capture boundary")
        links = list(links)
        for link in links:
            require(isinstance(link, (list, tuple)) and len(link) in (3, 4), "invalid link")
            relation, parent, basis = link[:3]
            require(relation in RELATIONS and name(parent) and parent in self._slots and name(basis),
                    "links need a known relation, earlier observation and evidence")
            require(relation != "included" or capture in ("complete", "partial", "reference"),
                    "cannot claim inclusion without request evidence")
            require((relation == "span") == (len(link) == 4), "expected span coordinates")
            if relation == "span":
                coords = link[3]
                require(isinstance(coords, (list, tuple)) and len(coords) == 3 and
                        all(type(n) is int and n >= 0 for n in coords), "invalid span")
                start, offset, size = coords
                before = self[parent]["facts"].get("text")
                after = facts.get("text")
                require(name(before) and name(after) and size > 0, "span requires visible text")
                part = before.encode()[start:start+size]
                require(len(part) == size and part == after.encode()[offset:offset+size], "span mismatch")
        raw = encode(dict(id=id, kind=kind, source=source, mode=mode, facts=facts, gaps=gaps, links=links)) + b"\n"
        for link in links:
            self._children.setdefault(link[1], []).append(len(self))
        self._slots[id] = len(self)
        self._ids.append(id)
        self._lines.append(raw)
        self._hash.update(raw)
        return id

    def write(self, stream):
        stream.write(HEADER)
        stream.writelines(self._lines)

    def export(self):
        return HEADER + b"".join(self._lines)

    @classmethod
    def read(cls, stream, *, expected):
        result = cls()
        require(stream.readline() == HEADER, "unknown inventory")
        for raw in stream:
            result.add(**decode(raw))
            require(raw == result._lines[-1], "expected canonical observation")
        require(result.revision == expected, "history pin mismatch")
        return result

    @classmethod
    def local(cls, directory=None, *, binary="itl", at=None):
        """Project a private journal. No command, prompt or transcript is read."""
        args = [binary, "inference", "--json"]
        if directory is not None:
            args.extend(["--offline", directory])
        if at is not None:
            args.extend(["--at", at])
        data = decode(subprocess.check_output(args))
        require(data["schema"] == "itl-inference-local/v1" and (at is None or data["revision"] == at),
                "unexpected local journal")
        result = cls()
        source = "itl/" + data["revision"]
        result.add("journal", "scope", source, facts={"opaque": data["opaque"]})
        for step in data["records"]:
            key = step.pop("id")
            pick = step.get("pick")
            # A pending candidate was visible as a start only. Its later
            # completion cannot be evidence for the original selection.
            if pick:
                links = [("references", x, "candidate start only") for x in step["context"]]
                result.add(key, "choice", source, facts=step, links=links)
                continue
            links = [("uses", x, "declared context") for x in step["context"]]
            links += [("uses", x, "declared file") for x in step["files"]]
            gaps = dict(request="wrapper only", model="provider unobserved")
            if step["outcome"] is None:
                gaps["result"] = "completion not recorded"
            result.add(key, "attempt", source, facts=dict(step, capture="unavailable"),
                       gaps=gaps, links=links, mode="gap" if step["gap"] else "external")
        return result

    def trace(self, id):
        """Direct representations, dependency DAG and later references, without path explosion."""
        row = self[id]
        links = row["links"]
        roots = [x[1] for x in links if x[0] == "included"]
        if row["facts"].get("capture") in (None, "unavailable", "prepared"):
            roots = None
        pending = [id]
        seen = set()
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            seen.add(key)
            pending.extend(x[1] for x in self[key]["links"] if x[0] in DEPENDENCIES)
        order = sorted(seen, key=self._slots.get)
        later = [self._ids[pos] for pos in dict.fromkeys(self._children.get(id, ()))]
        return dict(revision=self.revision, observation=id, included=roots,
                    path=[self[k] for k in order], later=later)

    def compare(self, left, right):
        a, b = self[left], self[right]
        fields = a["facts"].keys() | b["facts"].keys() | a["gaps"].keys() | b["gaps"].keys()
        changes, unknown = {}, {}
        for key in sorted(fields):
            pair = [x["facts"].get(key) for x in (a, b)]
            if None in pair:
                unknown[key] = [x["gaps"].get(key, "unrecorded") if v is None else v
                                for x, v in zip((a, b), pair)]
            elif encode(pair[0]) != encode(pair[1]):
                changes[key] = pair
        return dict(revision=self.revision, left=left, right=right, changes=changes, unknown=unknown,
                    links=[a["links"], b["links"]], sources=[a["source"], b["source"]])

    def search(self, kind, field, op, value):
        return Search(self, kind, field, op, value)

    def pairs(self, *, kind, by, arm, left, right, measure, where=None):
        """Compare only unique, complete pairs. Preserve unmatched and ambiguous evidence."""
        where = {} if where is None else where
        require(isinstance(by, (tuple, list)) and by and all(map(name, by)) and len(set(by)) == len(by)
                and all(map(name, (kind, arm, measure))) and arm not in by and isinstance(where, dict)
                and all(map(name, where)) and all(v is not None for v in where.values())
                and left is not None and right is not None and encode(left) != encode(right),
                "expected case keys, distinct conditions and a measure")
        question = decode(encode(dict(kind=kind, by=by, arm=arm, left=left, right=right,
                                      measure=measure, where=where)))
        answer = dict(schema="itl-pairs/v1", revision=self.revision, through=len(self),
                      question=question, changed=[], same=[], unresolved=[], excluded=[], unknown={})
        sides = {encode(left): 0, encode(right): 1}
        filters = {k: encode(v) for k, v in where.items()}
        groups = {}
        for row in self.rows():
            if row["kind"] != kind:
                continue
            key, facts = row["id"], row["facts"]
            side = sides.get(encode(facts.get(arm)))
            if ((side is None and facts.get(arm) is not None)
                    or any(facts.get(k) is not None and encode(facts[k]) != v for k,v in filters.items())):
                answer["excluded"].append(key)
                continue
            missing = {k: row["gaps"].get(k, "unavailable") for k in [*where, arm, *by]
                       if facts.get(k) is None}
            if missing:
                answer["unknown"][key] = missing
                continue
            case = {k: facts[k] for k in by}
            pair = groups.setdefault(encode(case), dict(case=case, left=[], right=[]))
            record = dict(id=key, value=facts.get(measure))
            if record["value"] is None:
                record["gap"] = row["gaps"].get(measure, "unavailable")
            pair[("left", "right")[side]].append(record)
        for pair in groups.values():
            a, b = pair["left"], pair["right"]
            if len(a) != 1 or len(b) != 1 or "gap" in a[0] or "gap" in b[0]:
                status = "unresolved"
            else:
                status = "same" if encode(a[0]["value"]) == encode(b[0]["value"]) else "changed"
            answer[status].append(pair)
        return answer

    def native(self, binary="itl"):
        return Native(self, binary)

    def history(self, targets, *, binary="itl"):
        """Expose the dependency projection to itl.History for graph comparisons."""
        from itl import History, Node, Claim
        nodes = [Node(r["id"], list(dict.fromkeys(x[1] for x in r["links"] if x[0] in DEPENDENCIES)),
                      basis=r["source"], kind="representation",
                      gap="missing observation" if r["mode"] == "gap" else None) for r in self.rows()]
        return History(nodes, [Claim(k, [k]) for k in targets], revision=self.revision, binary=binary)

    def review(self, question, *, reviewer, cites, interpretation, challenge, experiment):
        """Version an assessment separately. No inference of endorsement or adoption."""
        require(all(map(name, (reviewer, interpretation, challenge, experiment))), "incomplete assessment")
        citations = []
        for key, field in cites:
            require(key in self._slots and self[key]["facts"].get(field) is not None, "unavailable citation")
            citations.append([key, field])
        require(citations, "cite a recorded field")
        answer = self.pairs(**question) if "by" in question else self.search(**question).answer()
        return encode(dict(schema="itl-assessment/v1", answer=answer, reviewer=reviewer,
                           cites=citations, paths=[self.trace(k) for k in dict.fromkeys(k for k, _ in citations)],
                           interpretation=interpretation, challenge=challenge, experiment=experiment))

    def verify(self, raw, *, expected):
        require(pin(raw) == expected, "assessment pin mismatch")
        data = decode(raw)
        rebuilt = self.review(data["answer"]["question"], **{k: data[k] for k in
                              ("reviewer", "cites", "interpretation", "challenge", "experiment")})
        require(rebuilt == raw, "assessment differs from replay")
        return data

    def advice(self, raw, *, expected):
        data = self.verify(raw, expected=expected)
        return self.add("advice/" + expected, "advice", data["reviewer"],
                        facts=dict(assessment=expected, text=data["interpretation"]),
                        links=[("cites", k, field) for k, field in data["cites"]])


class Search:
    """One field over one named population. Append visits the suffix only."""
    def __init__(self, ledger, kind, field, op, value):
        require(name(kind) and name(field) and op in ("eq", "ge", "contains") and value is not None,
                "invalid search")
        require(op != "ge" or type(value) in (int, float), "expected numeric threshold")
        require(op != "contains" or name(value), "expected nonempty text")
        self._question = encode(dict(kind=kind, field=field, op=op, value=value))
        self._ledger = ledger
        self._seen = 0
        self._matches, self._others, self._unknown = [], [], {}

    def update(self):
        q = decode(self._question)
        field, test, target = q["field"], q["op"], q["value"]
        start = self._seen
        for r in self._ledger.rows(start):
            if r["kind"] != q["kind"]:
                continue
            key = r["id"]
            value = r["facts"].get(field)
            if value is None:
                self._unknown[key] = r["gaps"].get(field, "unavailable")
                continue
            if test == "ge":
                if type(value) not in (int, float):
                    self._unknown[key] = "expected a number"
                    continue
                hit = value >= target
            elif test == "contains":
                if not isinstance(value, str):
                    self._unknown[key] = "expected text"
                    continue
                hit = target in value
            else:
                hit = type(value) == type(target) and (value == target if type(value) in (str, int, bool)
                                                        else encode(value) == encode(target))
            (self._matches if hit else self._others).append(key)
        self._seen = len(self._ledger)
        return self._seen - start

    def answer(self):
        self.update()
        return dict(schema="itl-selection/v1", revision=self._ledger.revision, through=self._seen,
                    question=decode(self._question), matches=self._matches.copy(),
                    excluded=self._others.copy(), unknown=self._unknown.copy())


class Native:
    """Keep one dense native index across questions and successive appends."""
    def __init__(self, ledger, binary):
        self.ledger, self.binary = ledger, binary

    def __enter__(self):
        self.worker = subprocess.Popen([self.binary, "inference", "--stdio"],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.through = 0
        return self

    def __exit__(self, *_):
        with self.worker:
            self.worker.stdin.close()

    def _send(self, packet):
        self.worker.stdin.write(encode(packet) + b"\n")
        self.worker.stdin.flush()
        line = self.worker.stdout.readline()
        require(line, "native lineage index closed")
        return decode(line)

    def plan(self, edits, *, hold=()):
        ledger = self.ledger
        edits, hold = list(edits), list(hold)
        require(edits and len(set(edits + hold)) == len(edits + hold), "expected disjoint unique inputs")
        while self.through < len(ledger):
            batch = []
            for row in ledger.rows(self.through):
                parents = [ledger._slots[x[1]] for x in row["links"] if x[0] in DEPENDENCIES]
                batch.append([row["mode"], parents])
                if len(batch) == 4096:
                    break
            require(self._send(dict(append=batch)) == dict(head=self.through + len(batch)), "wrong native head")
            self.through += len(batch)
        response = self._send(dict(plan=dict(head=self.through, edits=[ledger._slots[k] for k in edits],
                                             hold=[ledger._slots[k] for k in hold])))
        return dict(revision=ledger.revision, edits=edits, hold=hold,
                    refresh=[ledger._ids[i] for i in response["refresh"]],
                    stops={ledger._ids[i]: mode for i, mode in response["stops"]},
                    held=[ledger._ids[i] for i in response["held"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, help="canonical inventory or a new path with --local")
    parser.add_argument("--pin", help="expected inventory SHA-256")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--local", action="store_true", help="read the verified local journal")
    group.add_argument("--trace", metavar="ID")
    group.add_argument("--compare", nargs=2, metavar=("FROM", "TO"))
    group.add_argument("--pairs", metavar="JSON", help="match two conditions on explicit case fields")
    group.add_argument("--search", nargs=4, metavar=("KIND", "FIELD", "OP", "JSON"))
    group.add_argument("--edit", nargs="+", metavar="ID")
    group.add_argument("--verify", nargs=2, metavar=("ASSESSMENT", "SHA256"))
    group.add_argument("--show", metavar="ID")
    parser.add_argument("--hold", nargs="+", default=[])
    parser.add_argument("--offline", type=Path, help="journal snapshot for --local")
    parser.add_argument("--at", help="journal revision for --local")
    parser.add_argument("--binary", default="itl")
    args = parser.parse_args()
    if args.hold and not args.edit or (args.offline or args.at) and not args.local:
        parser.error("--hold needs --edit, --at and --offline need --local")
    if args.local:
        ledger = Ledger.local(args.offline, at=args.at, binary=args.binary)
        with open(args.history, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            ledger.write(stream)
        print(ledger.revision)
        return
    if not args.pin:
        parser.error("supply --pin from the inventory producer")
    with args.history.open("rb") as stream:
        ledger = Ledger.read(stream, expected=args.pin)
    if args.trace:
        result = ledger.trace(args.trace)
    elif args.compare:
        result = ledger.compare(*args.compare)
    elif args.pairs is not None:
        result = ledger.pairs(**decode(args.pairs))
    elif args.search:
        kind, field, op, raw = args.search
        result = ledger.search(kind, field, op, decode(raw)).answer()
    elif args.edit:
        with ledger.native(args.binary) as index:
            result = index.plan(args.edit, hold=args.hold)
    elif args.verify:
        path, expected = args.verify
        result = ledger.verify(Path(path).read_bytes(), expected=expected)
    else:
        result = ledger[args.show]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError, RecursionError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"inference review failed: {exc}") from None
