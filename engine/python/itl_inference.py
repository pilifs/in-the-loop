"""Offline inference investigations. Histories and reviewer returns are data."""
from __future__ import annotations

import argparse
from array import array
from bisect import bisect_left
from collections import OrderedDict, deque
from collections.abc import Mapping
from contextlib import contextmanager
from hashlib import sha256
from heapq import heappop, heappush
from io import BytesIO
from itertools import islice
import os
import json
from pathlib import Path
import warnings

HEADER = b'{"schema":"itl-inference/v1"}\n'
# These are recorded dependencies for refresh. Other relations are context
# for a reviewer, never an inference that a model received something.
DEPENDENCIES = {"from", "included", "uses", "span"}
RELATIONS = DEPENDENCIES | {"available", "selected", "cites", "retry", "previous", "references"}
MODES = {"derived", "external", "opaque", "gap"}
_STOP_BITS = {"gap": 1, "opaque": 2}
CAPTURE = {"complete", "partial", "reference", "prepared", "unavailable"}


# One encoder for every canonical encoding: json.dumps would make one for each call.
_CANONICAL = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False).encode


def encode(value):
    return _CANONICAL(value).encode()


def same_value(a, b):
    """Use canonical JSON equality. Python alone conflates 0 and false even in arrays."""
    return a == b and (isinstance(a, str) or encode(a) == encode(b))


def pin(raw):
    return sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def name(value):
    return isinstance(value, str) and bool(value)


def case_id(*parts):
    """Address one string key directly, or a tuple by its canonical JSON array."""
    if len(parts) == 1:
        require(name(parts[0]) and parts[0].strip(), "expected string case IDs")
        return parts[0]
    require(parts and None not in parts, "expected non-null case fields")
    return encode(parts).decode("ascii")


def _excluded(facts, filters):
    """An observed mismatch excludes even when another filter is unknown."""
    return any(facts.get(k) is not None and encode(facts[k]) != v for k, v in filters.items())


def _object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=_object)


_SCAN = json.JSONDecoder().raw_decode


def _row(raw):
    """Decode one row a ledger holds. It is canonical: ASCII, starting at its value.

    json.loads would first work out the encoding and step over white space, at more than
    the cost of the scan for a short row.
    """
    return _SCAN(str(raw, "ascii"))[0]


class _Spool:
    """Private canonical rows. Historical windows share bytes, never a file cursor."""
    def __init__(self, file, offsets=None):
        self._file = file
        self._writable = offsets is None
        self._offsets = array("Q", [0]) if offsets is None else offsets

    def __len__(self):
        return len(self._offsets) - 1

    def __getitem__(self, index):
        if index < 0:
            index += len(self)
        if not 0 <= index < len(self):
            raise IndexError(index)
        start = self._offsets[index]
        size = self._offsets[index+1] - start
        fd = self._file.fileno()
        chunk = os.pread(fd, size, start)
        if len(chunk) == size:
            return chunk
        raw = bytearray()
        while chunk:
            raw.extend(chunk)
            if len(raw) == size:
                return bytes(raw)
            chunk = os.pread(fd, size - len(raw), start + len(raw))
        raise OSError("short inventory read")

    def append(self, raw):
        require(self._writable, "read-only historical inventory")
        start = self._offsets[-1]
        fd = self._file.fileno()
        done = 0
        while done < len(raw):
            n = os.pwrite(fd, memoryview(raw)[done:] if done else raw, start + done)
            if not n:
                raise OSError("short inventory write")
            done += n
        self._offsets.append(start + len(raw))

    def prefix(self, through):
        return _Spool(self._file, self._offsets[:through+1])


class Ledger:
    """Append in observation order. Names identify occurrences, even for identical bytes."""

    def __init__(self):
        self._hash = sha256(HEADER)
        self._lines = []
        self._slots = {}
        self._ids = []
        self._children = {}
        self._kinds = {}
        self._first_stop = None

    def __len__(self):
        return len(self._lines)

    @property
    def revision(self):
        return self._hash.hexdigest()

    def __getitem__(self, key):
        # Never give out a reference to a recorded mutable object.
        return _row(self._lines[self._slots[key]])

    def rows(self, start=0):
        for i in range(start, len(self)):
            yield _row(self._lines[i])

    def __contains__(self, key):
        """Test for an already recorded ID without decoding its contents."""
        return key in self._slots

    def ids(self, kind):
        """Observation IDs of one kind in ledger order, without decoding the rows."""
        return (self._ids[i] for i in self._kinds.get(kind, ()))

    def _of_kind(self, kind, start):
        # Only decode records which could participate. Start is a global inventory cut.
        slots = self._kinds.get(kind, ())
        for i in range(bisect_left(slots, start), len(slots)):
            yield _row(self._lines[slots[i]])

    def add(self, id, kind, source, *, facts=None, gaps=None, links=(), mode="external"):
        """An ordered link is [relation, earlier id, evidence] with optional byte span."""
        return self._append(None, id, kind, source, facts=facts, gaps=gaps, links=links, mode=mode)

    def _append(self, original, /, id, kind, source, *, facts=None, gaps=None, links=(), mode="external"):
        require(name(id) and name(kind) and name(source) and id not in self._slots,
                "invalid or duplicate observation")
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
        raw = encode({"id": id, "kind": kind, "source": source, "mode": mode,
                      "facts": facts, "gaps": gaps, "links": links}) + b"\n"
        # Compare at import without rereading each newly spooled row.
        if original is not None:
            require(original == raw, "expected canonical observation")
        # A failed disk write must leave every index at the previous revision.
        slot = len(self._lines)
        self._lines.append(raw)
        # An inventory without a boundary needs no extra walk in a roster scan.
        if self._first_stop is None and mode in _STOP_BITS:
            self._first_stop = slot
        for link in links:
            # Keep one forward reference per row and reuse both the parent's
            # original ID and this slot. The row retains every labeled occurrence.
            parent = self._ids[self._slots[link[1]]]
            children = self._children.get(parent)
            if children is None:
                self._children[parent] = [slot]
            elif children[-1] != slot:
                children.append(slot)
        if kind not in self._kinds:
            self._kinds[kind] = array("Q")
        self._kinds[kind].append(slot)
        self._slots[id] = slot
        self._ids.append(id)
        self._hash.update(raw)
        return id

    def write(self, stream):
        stream.write(HEADER)
        stream.writelines(self._lines)

    def export(self):
        return HEADER + b"".join(self._lines)

    def excerpt(self, ids):
        """Copy exactly the named rows, marking omitted parents without reading their bodies."""
        require(isinstance(ids, (list, tuple)) and ids and all(name(k) and k in self._slots for k in ids),
                "expected known observation IDs")
        chosen = set(ids)
        require(len(chosen) == len(ids), "duplicate excerpt ID")
        source = "excerpt/" + self.revision
        result = Ledger()
        for key in sorted(chosen, key=self._slots.__getitem__):
            row = self[key]
            for relation, parent, *_ in row["links"]:
                if parent not in chosen and parent not in result._slots:
                    result.add(parent, "omitted", source, mode="gap",
                               gaps={"record": "outside the selected observations"})
                require(relation != "span" or parent in chosen,
                        "a checked span requires its source in the selection")
            result.add(**row)
        return result

    def _read(self, stream, expected):
        require(stream.readline() == HEADER, "unknown inventory")
        for raw in stream:
            try:
                # Decode as if the row were canonical. Were it not (a repeated key, another
                # encoding, white space), the canonical comparison in _append would refuse it.
                self._append(raw, **_row(raw))
            except (ValueError, TypeError):
                # Nothing was recorded. Decode as any JSON, to report the row's first defect.
                self._append(raw, **decode(raw))
        require(self.revision == expected, "history pin mismatch")
        return self

    @classmethod
    def read(cls, stream, *, expected):
        return cls()._read(stream, expected)

    @classmethod
    @contextmanager
    def spool(cls, stream, *, expected, directory=None):
        """Verify as for read(), retaining the rows in a private file for this scope."""
        from tempfile import TemporaryFile  # only a spooled read loads it
        with TemporaryFile(dir=directory, buffering=0) as file:
            result = cls()
            result._lines = _Spool(file)
            yield result._read(stream, expected)

    @classmethod
    def local(cls, directory=None, *, binary="itl", at=None, for_questions=False, cwd=None):
        """Project a private journal. Opt in to case IDs and the alternate selection rule."""
        args = [binary, "inference", "--json"]
        if for_questions:
            args.append("--questions")
        if directory is not None:
            args.extend(["--offline", directory])
        if at is not None:
            args.extend(["--at", at])
        import subprocess  # only a read of the local journal starts a process
        data = decode(subprocess.check_output(args, cwd=cwd))
        schema = "itl-inference-questions/v1" if for_questions else "itl-inference-local/v1"
        require(data["schema"] == schema and (at is None or data["revision"] == at),
                "unexpected local journal")
        result = cls()
        source = "itl/" + data["revision"]
        scope = {"opaque": data["opaque"]}
        if for_questions:
            scope["first"] = data["first"]
        result.add("journal", "scope", source, facts=scope)
        for step in data["records"]:
            key = step.pop("id")
            if for_questions:
                step["record"] = key
            pick = step.get("pick")
            # A pending candidate was visible as a start only. Its later
            # completion cannot be evidence for the original selection.
            if pick:
                links = [("references", x, "candidate start only") for x in step["context"]]
                gaps = {}
                if for_questions:
                    # Resolve both positions against the original ordered list.
                    winners = []
                    for rule in (pick, step["alternative"]):
                        decision = rule["decision"]
                        if isinstance(decision, dict) and "winner" in decision:
                            rule["winner"] = pick["candidates"][decision["winner"]]["invocation"]
                            winners.append(rule["winner"])
                        else:
                            reason = "tie" if isinstance(decision, dict) else decision
                            gaps["winner_changed"] = f'{rule["order"]} has no unique winner ({reason})'
                    if len(winners) == 2:
                        step["winner_changed"] = winners[0] != winners[1]
                    step["order"] = pick["order"]
                result.add(key, "choice", source, facts=step, links=links, gaps=gaps)
                continue
            links = []
            conversation = step.get("conversation")
            for parent in step["context"]:
                if conversation and conversation["previous"] == parent:
                    links.append(("uses", parent, "conversation predecessor"))
                    if not conversation["also_used"]:
                        continue
                links.append(("uses", parent, "declared context"))
            links += [("uses", x, "declared file") for x in step["files"]]
            gaps = dict(request="wrapper only", model="provider unobserved")
            if step["outcome"] is None:
                gaps["result"] = "completion not recorded"
                if for_questions:
                    del step["outcome"]
                    gaps["outcome"] = gaps["result"]
            result.add(key, "attempt", source, facts=dict(step, capture="unavailable"),
                       gaps=gaps, links=links, mode="gap" if step["gap"] else "external")
        return result

    def _parents(self, row):
        return tuple(self._slots[x[1]] for x in row["links"] if x[0] in DEPENDENCIES)

    def _trace(self, id, parents):
        row = self[id]
        links = row["links"]
        roots = [x[1] for x in links if x[0] == "included"]
        if row["facts"].get("capture") in (None, "unavailable", "prepared"):
            roots = None
        pending = [self._slots[id]]
        seen = set(pending)
        while pending:
            for slot in parents(pending.pop()):
                if slot not in seen:
                    seen.add(slot)
                    pending.append(slot)
        later = [self._ids[pos] for pos in self._children.get(id, ())]
        return dict(revision=self.revision, observation=id, included=roots, later=later), sorted(seen)

    def references(self, id):
        """All direct links to one ID, including context, in row and occurrence order."""
        require(id in self._slots, f"unknown observation {id}")
        references = []
        for index in self._children.get(id, ()):
            row = self[self._ids[index]]
            matches = [dict(position=i, link=link) for i, link in enumerate(row["links"]) if link[1] == id]
            references.append(dict(id=row["id"], source=row["source"], matches=matches))
        return dict(observation=id, source=self[id]["source"], references=references,
                    occurrences=sum(len(r["matches"]) for r in references))

    def _omissions(self, items):
        require(not isinstance(items, str), "expected a collection of withheld IDs")
        hidden = set(items)
        require(all(name(k) and k in self for k in hidden), "unknown withheld ID")
        return hidden

    def _visible_targets(self, targets, hidden):
        require(not isinstance(targets, str), "expected a collection of target IDs")
        roots = list(dict.fromkeys(targets))
        require(all(name(k) and k in self and k not in hidden for k in roots), "expected visible targets")
        return roots

    def _upstream(self, targets, hidden):
        # Multi-source BFS. Each ancestor keeps just its first shortest step
        # toward a target, even through a long series of overlapping joins.
        roots = self._visible_targets(targets, hidden)
        nodes = dict.fromkeys(roots)
        pending = deque(roots)
        stops = {}
        while pending:
            key = pending.popleft()
            row = self[key]
            nodes[key] = dict(source=row["source"], kind=row["kind"], mode=row["mode"], toward=nodes[key])
            if row["mode"] in _STOP_BITS:
                stops[key] = row["mode"]
                continue
            for pos, link in enumerate(row["links"]):
                parent = link[1]
                if link[0] in DEPENDENCIES and parent not in nodes and parent not in hidden:
                    nodes[parent] = dict(id=key, position=pos, link=link)
                    pending.append(parent)
        return dict(revision=self.revision, targets=roots, stops=stops, nodes=nodes)

    def compare_upstream(self, other, targets, *, later_targets=None, without=(), later_without=()):
        """Compare the recorded inputs of two target sets by exact observation ID."""
        def membership(keys, ledger, hidden):
            return {k: "withheld" if k in hidden else "elsewhere" if k in ledger else "absent" for k in keys}

        first, second = self._omissions(without), other._omissions(later_without)
        before = self._upstream(targets, first)
        after = other._upstream(before["targets"] if later_targets is None else later_targets, second)
        a, b = before["nodes"], after["nodes"]
        entered = membership((k for k in b if k not in a), self, first)
        left = membership((k for k in a if k not in b), other, second)
        changed, citations = {}, []
        same_view = first == second
        for key in a:
            if key not in b:
                continue
            # Compare canonical bytes first. Never retain either ledger's
            # decoded facts across the walk, including for a disk-backed pair.
            x, y = self._lines[self._slots[key]], other._lines[other._slots[key]]
            if same_view:
                if x == y:
                    continue
                if a[key]["source"] != b[key]["source"] and _same_content(x, y):
                    citations.append(key)
                    continue
            edits = _observation_changes(_row(x), _row(y), first, second)
            if edits:
                changed[key] = edits
            elif a[key]["source"] != b[key]["source"]:
                citations.append(key)
        result = dict(before=before, after=after, entered=entered, left=left,
                      changed=changed, citation_only=citations)
        if before["targets"] != after["targets"]:
            result["target_changes"], _ = _target_changes(before["targets"], after["targets"])
        return result

    def _stop_cases(self, groups, hidden, masks):
        """Summarize visible stops once per reached record, including unchanged paths."""
        cases = {kind: [] for kind in _STOP_BITS}
        if self._first_stop is None:
            return cases

        def combine(keys):
            mask = 0
            for key in keys:
                mask |= masks[key]
            return mask

        for case, roots in groups.items():
            # Postorder on the earlier-input DAG. A boundary ends its own
            # branch. Repeated links and multiple roots contribute once.
            pending = [(k, None) for k in roots if k not in masks]
            while pending:
                key, parents = pending.pop()
                if key in masks:
                    continue
                if parents is not None:
                    masks[key] = combine(parents)
                    continue
                row = self[key]
                if row["mode"] in _STOP_BITS:
                    masks[key] = _STOP_BITS[row["mode"]]
                    continue
                parents = [p for rel, p, *_ in row["links"] if rel in DEPENDENCIES and p not in hidden]
                pending.append((key, parents))
                pending.extend((k, None) for k in parents if k not in masks)
            mask = combine(roots)
            for kind, bit in _STOP_BITS.items():
                if mask & bit:
                    cases[kind].append(case)
        return cases

    def scan_upstream(self, other, cases, *, later_cases=None, without=(), later_without=()):
        """Find nearest changes and cases reaching recorded stops on either side."""
        first, second = self._omissions(without), other._omissions(later_without)
        same_view = first == second

        def starts(h, groups, hidden):
            require(isinstance(groups, Mapping) and all(map(name, groups)), "expected cases mapped to target IDs")
            return {k: h._visible_targets(v, hidden) for k, v in groups.items()}

        a = starts(self, cases, first)
        b = starts(other, a if later_cases is None else later_cases, second)
        identical = same_view and self.revision == other.revision
        # For each settled ID remember a (distance, witness), or None.
        # A changed row wins over everything behind it. Otherwise the two
        # visible link lists agree, so one descent suffices on both sides.
        nearest, cited = {}, set()

        def closest(keys):
            best = None
            for key in keys:
                hit = nearest[key]
                if hit is not None and (best is None or hit[0] < best[0]):
                    best = hit
            return best

        def settle(start):
            # Iterative postorder. A link always names an earlier observation.
            pending = [(start, None)]
            while pending:
                key, parents = pending.pop()
                if key in nearest:
                    continue
                if parents is not None:
                    hit = closest(parents)
                    nearest[key] = (hit[0] + 1, hit[1]) if hit else None
                    if not hit and not cited.isdisjoint(parents):
                        cited.add(key)
                    continue
                x, y = self._lines[self._slots[key]], other._lines[other._slots[key]]
                row = _row(x)
                if same_view and (x == y or _same_content(x, y)):
                    if x != y:
                        cited.add(key)
                else:
                    later = _row(y)
                    if _observation_changes(row, later, first, second):
                        nearest[key] = (0, key)
                        continue
                    if row["source"] != later["source"]:
                        cited.add(key)
                parents = [] if row["mode"] in _STOP_BITS else [
                    link[1] for link in row["links"] if link[0] in DEPENDENCIES and link[1] not in first]
                pending.append((key, parents))
                pending.extend((k, None) for k in reversed(parents) if k not in nearest)

        result = dict(changed={}, different_targets=[], no_targets=[], citation_only=[], unchanged=[],
                      added=[k for k in b if k not in a], removed=[k for k in a if k not in b])
        for case, roots in a.items():
            if case not in b:
                continue
            difference = None
            if roots != b[case]:
                result["different_targets"].append(case)
                difference, roots = _target_changes(roots, b[case])
                result.setdefault("target_changes", {})[case] = difference
                # Keep the roster report small. A full trace of one case
                # returns the added and removed IDs in their original order.
                for field in ("added", "removed"):
                    difference[field] = len(difference[field])
                if not roots:
                    continue
            elif not roots:
                result["no_targets"].append(case)
                continue

            # Different target lists can still share a changed input.
            # Only start at IDs visible in both lists, in the left order.
            hit = None
            if not identical:
                for key in roots:
                    if key not in nearest:
                        settle(key)
                hit = closest(roots)
            if hit:
                change = dict(record=hit[1], distance=hit[0])
                if difference is not None:
                    difference["changed"] = change
                else:
                    result["changed"][case] = change
            elif difference is not None:
                difference["citation_only"] = not cited.isdisjoint(roots)
            else:
                result["unchanged" if cited.isdisjoint(roots) else "citation_only"].append(case)
        # The change witness stops at a difference and considers shared starts
        # only. For boundaries we need every visible start on each side.
        masks = {}
        result["stops"] = dict(before=self._stop_cases(a, first, masks),
                               after=other._stop_cases(b, second, masks if identical else {}))
        return result

    def source_paths(self, source, targets, *, via=None, exclude_labels=()):
        """Shortest dependency paths, sharing prefixes. Use route_path for one witness."""
        targets, labels = self._route_scope(source, targets, via, exclude_labels)
        return self._paths(source, targets, via, labels)

    def _downstream(self, source, targets):
        """Only reachable targets and immediate referrers from an indexed set of readings."""
        return self._paths(source, targets, None, {}, sparse=True)

    def _children_from(self, source, best):
        # The caller settles each parent before resuming this walk. A contextual
        # link can bring its child into view but cannot extend a path by itself.
        pending, seen = [], set()
        key = source
        while True:
            if key in best:
                for slot in self._children.get(key, ()):
                    if slot not in seen:
                        heappush(pending, slot)
                        seen.add(slot)
            if not pending:
                return
            pos = heappop(pending)
            key = self._ids[pos]
            yield pos

    def _paths(self, source, targets, via, labels, *, sparse=False):
        # For equal lengths keep the first eligible dependency looking back
        # from the target. Earlier observations are already final.
        start = self._slots[source]
        best = {source: [(0, None), None]}
        if sparse:
            direct = set(self._children.get(source, ()))
            matches = [source] if source in targets else []
            slots = self._children_from(source, best) if targets else ()
        else:
            end = max((self._slots[k] for k in targets), default=start)
            slots = range(start + 1, end + 1)
        for i in slots:
            row = _row(self._lines[i])
            key = row["id"]
            if sparse and i in direct and key in targets:
                matches.append(key)
            if row["mode"] in ("opaque", "gap"):
                continue
            pair = [None, None]
            for position, link in enumerate(row["links"]):
                relation, parent, label = link[:3]
                if relation not in DEPENDENCIES or parent not in best or label in labels:
                    continue
                for side, prior in enumerate(best[parent]):
                    if prior is None:
                        continue
                    column = 1 if key == via else side
                    distance = prior[0] + 1
                    if pair[column] is None or distance < pair[column][0]:
                        pair[column] = distance, (position, link)
            if any(pair):
                best[key] = pair
                if sparse and i not in direct and key in targets:
                    matches.append(key)

        if sparse:
            targets = matches

        # Prune even the unused side of a join. Each selected hop is
        # materialized just once, including on long chains of targets.
        edges = {}
        for target in targets:
            for side in (0, 1):
                key = target
                while key != source and key in best and best[key][side]:
                    pair = edges.setdefault(key, [None, None])
                    if pair[side] is not None:
                        break
                    pair[side] = best[key][side][1]
                    parent = pair[side][1][1]
                    if key == via:
                        side = 0
                    key = parent
        return self._route_report(source, targets, via, labels, edges)

    def _route_scope(self, source, targets, via, exclude_labels):
        require(name(source) and source in self, f"unknown route source {source}")
        require(via is None or (name(via) and via in self and via != source),
                "expected a known handoff distinct from the source")
        require(not isinstance(targets, str), "expected a collection of target IDs")
        targets = list(dict.fromkeys(targets))
        require(all(name(k) and k in self for k in targets), "unknown target")
        require(not isinstance(exclude_labels, str), "expected a sequence of labels")
        labels = dict.fromkeys(exclude_labels)
        require(all(map(name, labels)), "expected nonempty link labels")
        return targets, labels

    def _route_report(self, source, targets, via, labels, edges, *, native=False):
        nodes, states, counts = {}, {}, {}
        for key in dict.fromkeys([source, *targets, *edges]):
            row = self[key]
            node = nodes[key] = dict(source=row["source"], mode=row["mode"])
            if "capture" in row["facts"]:
                node["capture"] = row["facts"]["capture"]
            if row["gaps"]:
                node["gaps"] = row["gaps"]
            if key in edges:
                if native:
                    # The index counts dependencies. Restore original positions,
                    # including interleaved context and repeated parents.
                    links = [(j, link) for j, link in enumerate(row["links"]) if link[0] in DEPENDENCIES]
                for column, hop in zip(("bypass", "through"), edges[key]):
                    if hop is None:
                        continue
                    if native:
                        parent, pos = hop
                        hop = links[pos]
                        require(hop[1][1] == self._ids[parent], "native path differs from inventory")
                    node[column] = dict(position=hop[0], link=hop[1])
        for target in targets:
            node = nodes[target]
            if target == source:
                state = "source"
            elif node["mode"] in ("opaque", "gap"):
                state = "blocked"
            elif via is None:
                state = "reached" if "bypass" in node else "unreached"
            elif "through" in node:
                state = "both" if "bypass" in node else "through_only"
            else:
                state = "bypass_only" if "bypass" in node else "neither"
            states[target] = state
            counts[state] = counts.get(state, 0) + 1
        return dict(source=source, via=via, exclude_labels=list(labels), targets=states, counts=counts, nodes=nodes)

    def trace(self, id):
        """Direct representations, dependency DAG and later references, without path explosion."""
        info, slots = self._trace(id, lambda i: self._parents(self[self._ids[i]]))
        later = info.pop("later")
        return dict(**info, path=[self[self._ids[i]] for i in slots], later=later)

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

    def watch_overlap(self, *, kind, by, left, right, where=None):
        """Compare two field searches on the same observations within each case."""
        return Overlap(self, kind=kind, by=by, left=left, right=right, where=where)

    def watch_requirements(self, **question):
        return Requirements(self, **question)

    def requirements(self, **question):
        return self.watch_requirements(**question).answer()

    def watch_repeats(self, **question):
        return Repeats(self, **question)

    def repeats(self, **question):
        return self.watch_repeats(**question).answer()

    def readings(self, *, kind, by, measure, where=None, context=(), matches=None, same_as=None, prepare=None):
        """Group by one string field, several typed fields, or by="observation" for record IDs.

        same_as tests another field on this row. matches follows one direct
        link occurrence instead. prepare can qualify fields on fresh rows.
        """
        scan = _Readings(self, {}, kind=kind, by=by, measure=measure, where=where)
        return scan.collect(context, matches, same_as, prepare)

    def value_counts(self, kind, field, *, where=None, prepare=None):
        """Count observations by exact value. Keep only one ID per distinct value."""
        where = {} if where is None else where
        require(name(kind) and name(field) and isinstance(where, dict) and all(map(name, where))
                and None not in where.values(), "expected kind, field and exact filters")
        filters = {key: encode(value) for key, value in where.items()}
        unseen = {field, *filters}
        buckets = {}
        records = excluded = unknown = gaps = 0
        first_gap = None
        for row in self._of_kind(kind, 0):
            records += 1
            if prepare:
                row = prepare(row)
            if unseen:
                unseen.difference_update(row["facts"], row["gaps"])
            facts = row["facts"]
            if filters:
                if _excluded(facts, filters):
                    excluded += 1
                    continue
                if any(facts.get(k) is None for k in filters):
                    unknown += 1
                    continue
            value = facts.get(field)
            if value is None:
                gaps += 1
                if first_gap is None:
                    first_gap = dict(id=row["id"], reason=row["gaps"].get(field, "unavailable"))
                continue
            key = encode(value)
            if key not in buckets:
                buckets[key] = dict(value=value, count=0, first=row["id"])
            buckets[key]["count"] += 1
        require(records and not unseen, f"unknown kind or field · check questions fields for {kind} {sorted(unseen)}")
        return dict(revision=self.revision, kind=kind, field=field, where=decode(encode(where)),
                    records=records, excluded=excluded, unknown=unknown, selected=records-excluded-unknown,
                    gaps=gaps, first_gap=first_gap, values=list(buckets.values()))

    def pattern_readings(self, *, kind, by, arm, arms, measure, where=None, prepare=None, also=None,
                         arm_context=None):
        """Group occurrences, optionally reading a second measure and extra fields per named arm."""
        require(name(arm), "expected a condition field")
        scan = _Slots(self, dict(arm=arm, arms=arms), kind=kind, by=by, measure=measure, where=where)
        if also is not None:
            require(name(also) and also != measure, "expected a distinct second measure")
        if arm_context is not None:
            require(isinstance(arm_context, dict) and arm_context.keys() <= set(arms)
                    and all(isinstance(fields, (tuple, list)) and fields and all(map(name, fields))
                            and len(set(fields)) == len(fields) for fields in arm_context.values()),
                    "expected distinct context fields for each named arm")
        return scan.collect(prepare, also, arm_context)

    def watch_pairs(self, **question):
        return Matched(self, **question)

    def pairs(self, *, kind, by, arm, left, right, measure, where=None):
        """One snapshot. A one-shot query can transfer its lists directly to the caller."""
        return self.watch_pairs(kind=kind, by=by, arm=arm, left=left, right=right,
                                measure=measure, where=where)._materialize()

    def watch_patterns(self, **question):
        return Patterns(self, **question)

    def patterns(self, **question):
        return self.watch_patterns(**question)._materialize()

    def native(self, binary="itl"):
        return Native(self, binary)

    def history(self, targets, *, binary="itl"):
        """Expose the dependency projection to itl.History for graph comparisons."""
        from itl import History, Node, Claim
        nodes = [Node(r["id"], list(dict.fromkeys(x[1] for x in r["links"] if x[0] in DEPENDENCIES)),
                      basis=r["source"], kind="representation",
                      gap="missing observation" if r["mode"] == "gap" else None) for r in self.rows()]
        return History(nodes, [Claim(k, [k]) for k in targets], revision=self.revision, binary=binary)

    def _answer(self, question):
        if "groups" in question:
            return self.requirements(**question)
        if "arms" in question:
            return self.patterns(**question)
        if "by" in question and "left" in question and "arm" not in question:
            return self.watch_overlap(**question).answer()
        if "by" in question:
            return self.pairs(**question) if "arm" in question else self.repeats(**question)
        return self.search(**question).answer()

    def review(self, question, *, reviewer, cites, interpretation, challenge, experiment, revision=None):
        """Version an assessment separately. No inference of endorsement or adoption."""
        data = self._assessment(question, reviewer=reviewer, cites=cites, interpretation=interpretation,
                                challenge=challenge, experiment=experiment, revision=revision)
        output = BytesIO()
        self._write_assessment(data, output.write)
        return output.getvalue()

    def review_pin(self, **draft):
        """Pin the full v1 assessment without retaining its expanded paths."""
        return self._assessment_pin(self._assessment(**draft))

    def _assessment_pin(self, data):
        check = sha256()
        self._write_assessment(data, check.update)
        return check.hexdigest()

    def _assessment(self, question, *, reviewer, cites, interpretation, challenge, experiment, revision=None):
        require(revision is None or revision == self.revision, "draft inventory differs")
        require(all(map(name, (reviewer, interpretation, challenge, experiment))), "incomplete assessment")
        citations = []
        for citation in cites:
            require(isinstance(citation, (tuple, list)) and len(citation) == 2 and all(map(name, citation)),
                    "expected an observation ID and a field for each citation")
            key, field = citation
            require(key in self._slots and self[key]["facts"].get(field) is not None, "unavailable citation")
            citations.append([key, field])
        require(citations, "cite a recorded field")
        return dict(schema="itl-assessment/v1", answer=self._answer(question), reviewer=reviewer,
                    cites=citations, interpretation=interpretation, challenge=challenge, experiment=experiment)

    def _write_assessment(self, data, write):
        # Produce the same sorted v1 bytes for an export and for a digest.
        # Each of these two arrays has fields on both sides in canonical order.
        @contextmanager
        def array_field(record, field):
            write(encode({k: v for k, v in record.items() if k < field})[:-1])
            write(b',' + encode(field) + b':[')
            yield
            write(b'],')
            write(encode({k: v for k, v in record.items() if k > field})[1:])

        # Overlapping paths often revisit the same observations. Share encoded
        # rows and parent slots within this one export, bounding the row bytes.
        cache = {}
        remaining = 8 << 20

        def node(slot):
            nonlocal remaining
            if slot in cache:
                return cache[slot]
            row = self[self._ids[slot]]
            raw = encode(row)
            entry = raw, self._parents(row)
            if len(raw) <= remaining:
                cache[slot] = entry
                remaining -= len(raw)
            return entry

        with array_field(data, "paths"):
            for i, key in enumerate(dict.fromkeys(k for k, _ in data["cites"])):
                if i:
                    write(b',')
                info, slots = self._trace(key, lambda slot: node(slot)[1])
                with array_field(info, "path"):
                    for j, slot in enumerate(slots):
                        if j:
                            write(b',')
                        write(node(slot)[0])

    def _prefix(self, through):
        """Share immutable rows. Exclude even forward references beyond the requested head."""
        require(type(through) is int and 0 <= through <= len(self), "invalid observation window")
        if through == len(self):
            return self
        result = Ledger()
        result._lines = self._lines.prefix(through) if isinstance(self._lines, _Spool) else self._lines[:through]
        for line in result._lines:
            result._hash.update(line)
        result._ids = self._ids[:through]
        if self._first_stop is not None and self._first_stop < through:
            result._first_stop = self._first_stop
        result._slots = {k: self._slots[k] for k in result._ids}
        result._kinds = {k: v[:bisect_left(v, through)] for k, v in self._kinds.items()
                         if v[0] < through}
        result._children = {k: v[:bisect_left(v, through)] for k, v in self._children.items()
                            if v[0] < through}
        return result

    def _verified(self, raw, expected, historical=False):
        require(pin(raw) == expected, "assessment pin mismatch")
        data = decode(raw)
        answer = data["answer"]
        ledger = self._prefix(answer["through"]) if historical else self
        require(ledger.revision == answer["revision"], "assessment inventory differs")
        rebuilt = ledger.review(answer["question"], **{k: data[k] for k in
                                ("reviewer", "cites", "interpretation", "challenge", "experiment")})
        require(rebuilt == raw, "assessment differs from replay")
        return ledger, data

    def verify(self, raw, *, expected):
        return self._verified(raw, expected)[1]

    def discuss(self, left, right, *, expected):
        """Replay both assessments. Separate new evidence from a different selection rule."""
        def checked(packet, digest):
            head, data = self._verified(packet, digest, historical=True)
            del data["paths"]
            return head, data

        return self._discuss(left, right, expected, checked)

    def discuss_drafts(self, left, right, *, expected, through=None):
        """Check complete assessment pins from drafts without retaining expanded paths."""
        if through is None:
            through = (len(self), len(self))
        require(isinstance(through, (list, tuple)) and len(through) == 2, "supply both observation windows")

        def checked(item, digest):
            draft, count = item
            require(isinstance(draft, dict), "expected an assessment draft")
            head = self._prefix(count)
            data = head._assessment(**draft)
            require(head._assessment_pin(data) == digest, "assessment pin mismatch")
            return head, data

        return self._discuss((left, through[0]), (right, through[1]), expected, checked)

    def _discuss(self, left, right, expected, checked):
        require(isinstance(expected, (list, tuple)) and len(expected) == 2, "supply both assessment pins")
        first = checked(left, expected[0])[1]
        head, second = checked(right, expected[1])
        a, b = first["answer"], second["answer"]
        require(a["schema"] == b["schema"] and a["question"]["kind"] == b["question"]["kind"],
                "compare the same query type and observation kind")
        start = a["through"]
        require(start <= len(head), "put the earlier assessment first")
        later = {}
        for row in head.rows(start):
            for target in dict.fromkeys(link[1] for link in row["links"]):
                if head._slots[target] < start:
                    later.setdefault(target, []).append(row["id"])
        for review, digest in zip((first, second), expected):
            del review["schema"]
            review["sha256"] = digest
            review["sources"] = {k: head[k]["source"] for k in dict.fromkeys(k for k, _ in review["cites"])}
        # If both dimensions moved, isolate the effect of changing the question
        # by also running the old one at the exact head of the second review.
        extended = start < len(head)
        changed = encode(a["question"]) != encode(b["question"])
        replay = head._answer(a["question"]) if extended and changed else None
        return dict(schema="itl-discussion/v1",
                    query_change=head._changes(replay or a, b) if changed or not extended else None,
                    evidence_change=head._changes(a, replay or b) if extended else None,
                    appended=head._ids[start:], later=later, reviews=[first, second], replay=replay)

    def _changes(self, before, after):
        """Track category membership by observation ID, including all ambiguous pairs."""
        if before["schema"] == "itl-requirements/v1":
            old, new = (set(r["question"]["groups"]) for r in (before, after))
            a, b = set(before["ready"]), set(after["ready"])
            return dict(new=sorted(new - old), removed=sorted(old - new),
                        became_ready=sorted((b - a) & old), became_blocked=sorted((a - b) & new),
                        still_ready=sorted(a & b), still_blocked=sorted((old - a) & (new - b)))
        # One byte per observation per answer. The full answers retain the gap
        # reasons, case keys, sides and values for readers to inspect.
        outside, excluded, unavailable, selected, different = range(5)

        def membership(answer):
            labels = bytearray(len(self))
            for key in answer["excluded"]:
                labels[self._slots[key]] = excluded
            for key in answer["unknown"]:
                labels[self._slots[key]] = unavailable
            if answer["schema"] == "itl-selection/v1":
                for key in answer["matches"]:
                    labels[self._slots[key]] = selected
            elif answer["schema"] == "itl-overlap/v1":
                # A change of side counts even if the totals still agree.
                for group in answer["groups"]:
                    for row in group["records"]:
                        code = unavailable if "gaps" in row else 5 + 2*row["left"] + row["right"]
                        labels[self._slots[row["id"]]] = code
            elif answer["schema"] == "itl-repeats/v1":
                for group in answer["groups"]:
                    label = {"same": selected, "changed": different}.get(group["status"], unavailable)
                    for record in group["records"]:
                        labels[self._slots[record["id"]]] = unavailable if "gap" in record else label
            else:
                for status, label in (("unresolved", unavailable), ("same", selected), ("changed", different)):
                    for pair in answer[status]:
                        slots = pair["slots"].values() if "slots" in pair else (pair["left"], pair["right"])
                        for records in slots:
                            for record in records:
                                labels[self._slots[record["id"]]] = label
            return labels

        old, new = membership(before), membership(after)
        groups = dict(same=[], added=[], left=[], changed=[], unavailable=[], new=[])
        for key, previous, current in zip(self._ids, old, new):
            if current == outside:
                continue
            if previous == outside:
                groups["new"].append(key)
            elif previous == unavailable or current == unavailable:
                groups["unavailable"].append(key)
            elif previous == current:
                groups["same"].append(key)
            elif previous == excluded:
                groups["added"].append(key)
            elif current == excluded:
                groups["left"].append(key)
            else:
                groups["changed"].append(key)
        return groups

    def advice(self, raw, *, expected):
        data = self.verify(raw, expected=expected)
        return self.add("advice/" + expected, "advice", data["reviewer"],
                        facts=dict(assessment=expected, text=data["interpretation"]),
                        links=[("cites", k, field) for k, field in data["cites"]])


class _Strata:
    """A second grouping after matching. Keep even cases with unknown or inconsistent fields."""
    def __init__(self, watch, field):
        self.field = field
        self.watch = watch
        self.states, self.cells = {}, {}
        # Match completion order on a fresh or already running watch. Each
        # bucket's first remaining key is a reproducible example.
        def records(group):
            slots = group.get("slots",group)
            for arm in watch._sides.values():
                yield from slots.get(arm,())

        def last(item):
            return max(watch._ledger._slots[r["id"]] for r in records(item[1]))

        for key, group in sorted(watch._groups.items(),key=last):
            for r in records(group):
                self.observe(key,watch._ledger[r["id"]]["facts"])
            self.adjust(key,group,1)

    def observe(self, key, facts):
        # Summarize every occurrence, including a third duplicate. Inspecting
        # the full list after each append would make one crowded slot quadratic.
        first, gap, conflict = self.states.get(key,(None,False,False))
        value = facts.get(self.field)
        if value is None:
            gap = True
        elif first is None:
            first = encode(value)
        elif first != encode(value):
            conflict = True
        self.states[key] = first,gap,conflict

    def adjust(self, key, group, delta):
        first, gap, conflict = self.states[key]
        state = "conflict" if conflict else "gap" if gap else "known"
        status = self.watch._status(group)
        values = () if status=="unresolved" else self.watch._cell(group)
        cell = state,first if state=="known" else b"",status,values
        if delta>0:
            self.cells.setdefault(cell,OrderedDict())[key] = None
        else:
            bucket = self.cells[cell]
            del bucket[key]
            if not bucket:
                del self.cells[cell]

    def rows(self):
        for (state,value,status,values),bucket in sorted(self.cells.items()):
            row = dict(state=state,status=status,example=decode(next(iter(bucket))),cases=len(bucket))
            if state=="known":
                row["value"] = decode(value)
            if values:
                row.update(self.watch._describe(values,len(bucket)))
            yield row


class _Groups:
    """Index the requested kind once, preserving uncertain keys separately from exclusions."""
    def _case_fields(self, by):
        require(isinstance(by, (tuple, list)) and by and all(map(name, by)) and len(set(by)) == len(by),
                "expected case keys and conditions")
        return tuple(by)

    def __init__(self, ledger, conditions, *, kind, by, where=None):
        arm = conditions.get("arm")
        where = {} if where is None else where
        self._by = self._case_fields(by)
        require(name(kind) and arm not in self._by and isinstance(where, dict)
                and all(map(name, where)) and all(v is not None for v in where.values()),
                "expected case keys and conditions")
        self._question = encode(dict(kind=kind, by=by, where=where, **conditions))
        self._ledger = ledger
        self._kind, self._arm = kind, arm
        self._filters = {k: encode(v) for k,v in where.items()}
        self._required = (*self._filters, *self._by) if arm is None else (*self._filters, arm, *self._by)
        self._seen = 0
        self._groups, self._unknown, self._excluded = {}, {}, []

    def _input_rows(self, start):
        return self._ledger._of_kind(self._kind, start)

    def update(self):
        """Return the number of new inventory rows covered since the previous update."""
        start = self._seen
        for row in self._input_rows(start):
            key, facts = row["id"], row["facts"]
            side = None
            if self._arm is not None and facts.get(self._arm) is not None:
                side = self._sides.get(encode(facts[self._arm]))
                if side is None:
                    self._excluded.append(key)
                    continue
            if self._filters and _excluded(facts, self._filters):
                self._excluded.append(key)
                continue
            missing = {k: row["gaps"].get(k, "unavailable") for k in self._required if facts.get(k) is None}
            if missing:
                self._unknown[key] = missing
                continue
            self._accept(row, side)
        self._seen = len(self._ledger)
        return self._seen - start

    def _accept(self, row, side):
        case = {k: row["facts"][k] for k in self._by}
        self._append(encode(case), case, row, side)

    def summary(self):
        """Case counts and out-of-scope observation counts. No copy of the answer lists."""
        self.update()
        return dict(revision=self._ledger.revision, through=self._seen, question=decode(self._question),
                    cases=self._counts.copy(), excluded=len(self._excluded), unknown=len(self._unknown))

    def case(self, key):
        """Inspect one exact key. Absent from the watch is distinct from an incomplete case."""
        require(isinstance(key, dict) and set(key) == set(self._by), "expected all case fields")
        self.update()
        raw = encode(key)
        group = self._groups.get(raw)
        if group is None:
            return None
        return dict(revision=self._ledger.revision, **self._detail(raw, group))


class _Cases(_Groups):
    def __init__(self, ledger, conditions, *, measure, **question):
        require(name(measure), "expected a measure")
        super().__init__(ledger, dict(conditions, measure=measure), **question)
        self._measure = measure

    def _record(self, row):
        return _measurement(row, self._measure)


def _measurement(row, field):
    record = dict(id=row["id"], value=row["facts"].get(field))
    if record["value"] is None:
        record["gap"] = row["gaps"].get(field, "unavailable")
    return record


def _context(row, fields):
    facts = row["facts"]
    return dict(context={k: facts[k] for k in fields if facts.get(k) is not None},
                context_gaps={k: row["gaps"].get(k, "unavailable") for k in fields if facts.get(k) is None})


class _Slots(_Cases):
    """Each row is a fresh copy. Transfer the requested fields directly to the caller."""
    def __init__(self, ledger, conditions, **question):
        if "arms" in conditions:
            self._sides = _pattern_sides(conditions["arms"])
        super().__init__(ledger, conditions, **question)

    def collect(self, prepare, also=None, arm_context=None):
        self._prepare = prepare
        self._also = also
        self._arm_context = arm_context
        if also is not None:
            self._other = {}
        self.update()
        result = dict(revision=self._ledger.revision, groups=self._groups,
                      excluded=self._excluded, unknown=self._unknown)
        if also is not None:
            result["also"] = self._other
        return result

    def _input_rows(self, start):
        rows = super()._input_rows(start)
        return map(self._prepare, rows) if self._prepare else rows

    def _accept(self, row, side):
        if len(self._by) > 1:
            label = case_id(*(row["facts"][field] for field in self._by))
        else:
            label = case_id(row["facts"][self._by[0]] if self._by else row["id"])
        record = self._record(row)
        if side is None:
            records = self._groups.setdefault(label, [])
        else:
            records = self._groups.setdefault(label, {}).setdefault(side, [])
            context = self._arm_context and self._arm_context.get(side)
            if context:
                record.update(_context(row, context))
            if self._also is not None:
                other = self._other.setdefault(label, {}).setdefault(side, [])
                second = _measurement(row, self._also)
                if context:
                    second.update(_context(row, context))
                other.append(second)
        records.append(record)


class _Readings(_Slots):
    def _case_fields(self, by):
        return () if by == "observation" else super()._case_fields(by)

    def collect(self, context, matches, same_as, prepare):
        require(isinstance(context, (list, tuple)) and all(map(name, context))
                and len(context) == len(set(context)), "expected distinct context fields")
        self._context = context
        self._matches = matches
        self._same_as = same_as
        if same_as is not None:
            require(name(same_as) and same_as != self._measure and matches is None,
                    "same_as needs a distinct field on this record, without matches")
        if matches is not None:
            validate_match(matches)
            self._linked, self._encoded = {}, {}
        result = super().collect(prepare)
        if matches is not None:
            result["linked"] = self._linked
        return result

    def _compare(self, row, record):
        rule = self._matches
        links = [dict(position=i, id=link[1]) for i, link in enumerate(row["links"])
                 if link[0] == rule["relation"] and link[2] == rule["label"]]
        observed = record["value"]
        record.update(observed=observed, links=links, value=None)
        if row["mode"] in ("opaque", "gap"):
            record.setdefault("gap", row["mode"] + " record")
            return
        if len(links) != 1:
            record.setdefault("gap", "multiple matching links" if links else "no matching link")
            return
        key = record["compared_to"] = links[0]["id"]
        if key not in self._linked:
            self._read_linked(key, rule["field"])
        if key not in self._encoded:
            record.setdefault("gap", "linked field · " + self._linked[key]["gap"])
        elif observed is not None:
            record["value"] = encode(observed) == self._encoded[key]

    def _read_linked(self, key, field):
        # Shared parents pay for decoding, encoding and export only once.
        parent = self._ledger[key]
        if self._prepare:
            parent = self._prepare(parent)
        item = self._linked[key] = dict(source=parent["source"], field=field)
        value = parent["facts"].get(field)
        if parent["mode"] in ("opaque", "gap"):
            item["gap"] = parent["gaps"].get(field, parent["mode"] + " record")
        elif value is None:
            item["gap"] = parent["gaps"].get(field, "unavailable")
        else:
            item["value"] = value
            self._encoded[key] = encode(value)

    def _compare_fields(self, row):
        """Read the two facts together, retaining each side of an abstention."""
        values, gaps = {}, {}
        record = dict(id=row["id"], value=None, values=values)
        blocked = row["mode"] in ("opaque", "gap")
        for field in (self._measure, self._same_as):
            value = row["facts"].get(field)
            if blocked or value is None:
                fallback = row["mode"] + " record" if blocked else "unavailable"
                gaps[field] = row["gaps"].get(field, fallback)
            else:
                values[field] = value
        if gaps:
            record.update(gaps=gaps, gap=" · ".join(f"{k} ({v})" for k, v in gaps.items()))
        else:
            record["value"] = same_value(values[self._measure], values[self._same_as])
        return record

    def _record(self, row):
        record = self._compare_fields(row) if self._same_as is not None else super()._record(row)
        record["source"] = row["source"]
        if self._matches is not None:
            self._compare(row, record)
        if self._context:
            record.update(_context(row, self._context))
        return record


def validate_match(rule):
    require(isinstance(rule, dict) and set(rule) == {"relation", "label", "field"}
            and all(map(name, rule.values())) and rule["relation"] in RELATIONS,
            "expected matches with a known relation, exact label and field")


class _Repeat:
    __slots__ = ("slots", "counts", "measured", "first", "conflict")

    def __init__(self, slots=None):
        self.slots = slots
        self.counts = {}
        self.measured = 0
        self.first = self.conflict = None

    def status(self):
        if self.measured < 2:
            return "single" if self.measured else "empty"
        return "changed" if self.conflict else "same"

    def add(self, key, value, previous, pairs):
        """Pair this observation with each previous one exactly once."""
        if value is None:
            pairs["unresolved"] += previous
            return
        # String keys cannot collide with canonical JSON bytes for other types.
        raw = value if isinstance(value, str) else encode(value)
        same = self.counts.get(raw, 0)
        pairs["same"] += same
        pairs["changed"] += self.measured - same
        pairs["unresolved"] += previous - self.measured
        if not self.measured:
            self.first = key
        elif not same and self.conflict is None:
            self.conflict = [self.first, key]
        self.counts[raw] = same + 1
        self.measured += 1


def repeat_summary(records):
    """Count unordered pairs and keep a first disagreement among one case's readings."""
    pairs = dict(same=0, changed=0, unresolved=0)
    if len(records) < 2:
        measured = int(bool(records) and records[0]["value"] is not None)
        return dict(measured=measured, gaps=len(records) - measured, pairs=pairs, first_change=None)
    group = _Repeat()
    for previous, row in enumerate(records):
        group.add(row["id"], row["value"], previous, pairs)
    return dict(measured=group.measured, gaps=len(records) - group.measured,
                pairs=pairs, first_change=group.conflict)


class Repeats(_Cases):
    """Count every unordered pair within a case without enumerating the pairs."""
    def __init__(self, ledger, **question):
        super().__init__(ledger, {}, **question)
        self._counts = dict(empty=0, single=0, same=0, changed=0)
        self._pairs = dict(same=0, changed=0, unresolved=0)
        self._measured = self._gaps = 0
        self._first_change = None

    def _append(self, key, case, row, side):
        group = self._groups.get(key)
        if group is None:
            group = self._groups[key] = _Repeat(array("Q"))
        else:
            self._counts[group.status()] -= 1
        value = row["facts"].get(self._measure)
        group.add(row["id"], value, len(group.slots), self._pairs)
        if value is None:
            self._gaps += 1
        else:
            self._measured += 1
            if self._first_change is None:
                self._first_change = group.conflict
        group.slots.append(self._ledger._slots[row["id"]])
        self._counts[group.status()] += 1

    def summary(self):
        return dict(super().summary(), pairs=self._pairs.copy(), measured=self._measured, gaps=self._gaps,
                    first_change=self._first_change and self._first_change.copy())

    def _detail(self, key, group):
        return dict(case=decode(key), status=group.status(), first_change=group.conflict and group.conflict.copy(),
                    records=[self._record(self._ledger[self._ledger._ids[i]]) for i in group.slots])

    def answer(self):
        result = self.summary()
        return dict(result, schema="itl-repeats/v1", excluded=self._excluded.copy(),
                    unknown={k: v.copy() for k,v in self._unknown.items()},
                    groups=[self._detail(k,g) for k,g in self._groups.items()])


class _Comparison(_Cases):
    """One pass over a kind. Retain every occurrence, even after a duplicate."""
    def __init__(self, ledger, conditions, *, arm, **question):
        require(name(arm), "expected a condition field")
        super().__init__(ledger, dict(conditions, arm=arm), **question)
        self._counts = dict(changed=0, same=0, unresolved=0)
        self._directions = self._strata = None

    @staticmethod
    def _state(rows):
        if not rows:
            return "absent"
        if len(rows) > 1:
            return "duplicate"
        return "gap" if "gap" in rows[0] else "measured"

    def _endpoint(self, rows):
        # Encoded JSON is bytes. Strings identify unavailable endpoints
        # even when the outcome itself is a word like "gap".
        state = self._state(rows)
        return encode(rows[0]["value"]) if state == "measured" else state

    def strata(self, field):
        """Count matched outcomes by a field on all observations of the case."""
        require(name(field), "expected a field for stratification")
        if self._strata is None or self._strata.field != field:
            self._strata = _Strata(self,field)
        return dict(self.summary(), field=field, strata=list(self._strata.rows()))

    def _adjust(self, key, pair, delta):
        if self._strata is not None:
            self._strata.adjust(key,pair,delta)
        status = self._status(pair)
        self._counts[status] += delta
        if status != "unresolved":
            self._resolved(pair, delta)

    def _resolved(self, pair, delta):
        if self._directions is not None:
            self._move(pair, delta)

    def _move(self, pair, delta):
        cell = self._cell(pair)
        count = self._directions.get(cell, 0) + delta
        if count:
            self._directions[cell] = count
        else:
            del self._directions[cell]

    def directions(self):
        """Count each resolved transition. Maintain only occupied cells after the first call."""
        result = self.summary()
        if self._directions is None:
            self._directions = {}
            for pair in self._groups.values():
                if self._status(pair) != "unresolved":
                    self._move(pair, 1)
        result["directions"] = [self._describe(cell, n) for cell,n in sorted(self._directions.items())]
        return result

    def _append(self, group, case, row, side):
        pair = self._groups.get(group)
        if pair is None:
            pair = self._groups[group] = self._new(case)
        else:
            self._adjust(group, pair, -1)
        if self._strata is not None:
            self._strata.observe(group, row["facts"])
        self._store(pair, side, self._record(row))
        self._adjust(group, pair, 1)

    def _detail(self, key, pair):
        return dict(status=self._status(pair), **decode(encode(pair)))

    def _materialize(self):
        self.update()
        answer = dict(schema=self.schema, revision=self._ledger.revision, through=self._seen,
                      question=decode(self._question), changed=[], same=[], unresolved=[],
                      excluded=self._excluded, unknown=self._unknown)
        for pair in self._groups.values():
            answer[self._status(pair)].append(pair)
        return answer

    def answer(self):
        """An independent snapshot. A later occurrence may reclassify an earlier pair."""
        return decode(encode(self._materialize()))


def _match(endpoint, target):
    if isinstance(endpoint, str):
        return endpoint
    return "match" if endpoint == target else "other"


def _delta(a, b):
    # To minimize, count an uncertain left slot and no uncertain
    # right slot. Reverse the assignments for the maximum.
    return (b == "match") - (a != "other"), (b != "other") - (a == "match")


def _threshold_gain(before, after, shared, minimum):
    # Minimize hits unique to the first list and maximize those unique to
    # the second. Can the same shared count put only the second over the line?
    first = minimum - before[0]
    second = minimum - after[1]
    if max(shared[0], second) < min(shared[1] + 1, first):
        return 1
    if first <= shared[0] and second > shared[1]:
        return -1
    return 0


def _threshold_cell(matches, cases, a, shared, b, minimum):
    """Accumulate both marginal counts and return the joint range for one case."""
    for side, part in (("left", a), ("right", b)):
        matches[side]["low"] += cases * (part[0] + shared[0] >= minimum)
        matches[side]["high"] += cases * (part[1] + shared[1] >= minimum)
    return -_threshold_gain(b, a, shared, minimum), _threshold_gain(a, b, shared, minimum)


def _bounds(target, cells, unit):
    complete = left = right = low = high = 0
    for cell in cells:
        a, b, n = cell["left"], cell["right"], cell[unit]
        lower, upper = _delta(a, b)
        low += n * lower
        high += n * upper
        if lower == upper:
            complete += n
            left += n * (a == "match")
            right += n * (b == "match")
    return dict(value=decode(target), cells=cells, low=low, high=high,
                complete={unit: complete, "left": left, "right": right, "net": right-left})


class Matched(_Comparison):
    schema = "itl-pairs/v1"

    def __init__(self, ledger, *, left, right, **question):
        super().__init__(ledger, dict(left=left, right=right), **question)
        require(left is not None and right is not None and encode(left) != encode(right),
                "expected distinct conditions")
        self._sides = {encode(left): "left", encode(right): "right"}
        self._target = self._bounds = None

    def _index_bound(self, key, pair, delta):
        cell = (_match(self._endpoint(pair["left"]), self._target),
                _match(self._endpoint(pair["right"]), self._target))
        if delta > 0:
            self._bounds.setdefault(cell, OrderedDict())[key] = None
        else:
            del self._bounds[cell][key]
            if not self._bounds[cell]:
                del self._bounds[cell]

    def _adjust(self, key, pair, delta):
        super()._adjust(key, pair, delta)
        if self._bounds is not None:
            self._index_bound(key, pair, delta)

    def bounds(self, value):
        """Right minus left matches, allowing each unresolved side either outcome."""
        require(value is not None, "expected a non-null comparison value")
        target = encode(value)
        if target != self._target:
            self._target, self._bounds = target, {}
            # Reconstruct the order in which each pair was last updated.
            # A late duplicate can disqualify a previously cited example.
            def last(item):
                pair = item[1]
                return max(self._ledger._slots[pair[s][-1]["id"]] for s in ("left", "right") if pair[s])

            for key, pair in sorted(self._groups.items(), key=last):
                self._index_bound(key, pair, 1)
        result = self.summary()
        cells = [dict(left=a, right=b, cases=len(bucket), example=decode(next(iter(bucket))))
                 for (a, b), bucket in sorted(self._bounds.items())]
        return dict(result, **_bounds(target, cells, "cases"))

    @staticmethod
    def _new(case):
        return dict(case=case, left=[], right=[])

    @staticmethod
    def _store(pair, side, record):
        pair[side].append(record)

    @staticmethod
    def _cell(pair):
        return (encode(pair["left"][0]["value"]), encode(pair["right"][0]["value"]))

    @staticmethod
    def _describe(cell, n):
        return dict(left=decode(cell[0]), right=decode(cell[1]), cases=n)

    @staticmethod
    def _status(pair):
        a, b = pair["left"], pair["right"]
        if len(a) != 1 or len(b) != 1 or "gap" in a[0] or "gap" in b[0]:
            return "unresolved"
        return "same" if encode(a[0]["value"]) == encode(b[0]["value"]) else "changed"


_NO_BOUNDS = object()


class _Transitions:
    """Count transitions and keep the earliest remaining example across patterns."""
    def __init__(self):
        self.counts, self.examples = {}, {}

    def add(self, pattern, positions, first, bucket):
        self.counts[pattern] = self.counts.get(pattern, 0) + len(bucket)
        if pattern not in self.examples or first < self.examples[pattern][0]:
            self.examples[pattern] = (first, positions, bucket[first])

    def rows(self, arms, unit):
        for pattern, n in sorted(self.counts.items()):
            _, positions, case = self.examples[pattern]
            key = encode(case)
            yield pattern, key, {unit: n, "slots": [arms[i] for i in positions], "example": decode(key)}


def _pattern_sides(arms):
    require(isinstance(arms, (tuple, list)) and len(arms) >= 2 and all(map(name, arms))
            and len(set(arms)) == len(arms), "expected distinct condition names")
    return {encode(value): value for value in arms}


class Patterns(_Comparison):
    """Keep sparse named slots. Only complete, unambiguous cases enter the joint counts."""
    schema = "itl-patterns/v1"

    def __init__(self, ledger, *, arms, **question):
        self._sides = _pattern_sides(arms)
        super().__init__(ledger, dict(arms=arms), **question)
        self._pairs, self._partners = {}, {}
        self._agreements = self._coverage = self._crossings = None
        self._other = self._joint = None
        self._measures = self._cells = None
        self._selection = self._hits = self._possibilities = None
        self._partition = self._ranges = None

    def _last_change(self, group):
        # Only the first and second observations can change a slot's state.
        # On a resolved case this is the position that completed the group.
        return max(self._ledger._slots[rows[1 if len(rows) > 1 else 0]["id"]]
                   for rows in group["slots"].values())

    def _index(self, buckets, shape, group, delta):
        last = self._last_change(group)
        if delta > 0:
            buckets.setdefault(shape, OrderedDict())[last] = group["case"]
        else:
            bucket = buckets[shape]
            del bucket[last]
            if not bucket:
                del buckets[shape]

    def _examples(self, key, buckets):
        result = self.summary()
        result[key] = [
            dict(pattern=list(shape), cases=len(bucket), example=decode(encode(next(iter(bucket.values())))))
            for shape, bucket in sorted(buckets.items())]
        return result

    def _agreement(self, group, delta):
        labels = {}
        shape = tuple(labels.setdefault(value, len(labels)+1) for value in self._cell(group))
        self._index(self._agreements, shape, group, delta)

    def _resolved(self, group, delta):
        super()._resolved(group, delta)
        if self._agreements is not None:
            self._agreement(group, delta)

    def agreements(self):
        """Count equal-value positions across cases and retain a key for each pattern."""
        if self._agreements is None:
            # On an existing watch, recreate completion order. A complete
            # case can only be retracted, never completed a second time.
            self._agreements = {}
            ready = (g for g in self._groups.values() if self._status(g) != "unresolved")
            for group in sorted(ready, key=self._last_change):
                self._agreement(group, 1)
        return self._examples("agreements", self._agreements)

    def _availability(self, group, delta):
        shape = tuple(self._state(group["slots"].get(arm)) for arm in self._sides.values())
        self._index(self._coverage, shape, group, delta)

    def coverage(self):
        """Count all observed cases by slot availability, in requested arm order."""
        if self._coverage is None:
            self._coverage = {}
            for group in sorted(self._groups.values(), key=self._last_change):
                self._availability(group, 1)
        return self._examples("coverage", self._coverage)

    def _crossing(self, group, delta):
        shape = tuple(self._endpoint(group["slots"].get(a)) for a in self._sides.values())
        self._index(self._crossings, shape, group, delta)

    def _design(self, factors):
        arms = tuple(self._sides.values())
        legacy = isinstance(factors, dict)
        require(isinstance(factors, (list, tuple, dict)) and len(factors) < len(arms).bit_length()
                and len(arms) == 1 << len(factors), "expected one arm per factor combination")
        if legacy:
            factors = [dict(field=k, levels=v) for k, v in factors.items()]
        ordered = []
        strides = {}
        # In product order, flipping one bit changes just that factor.
        for bit, factor in enumerate(factors):
            require(isinstance(factor, dict) and factor.keys() == {"field", "levels"},
                    "expected ordered factors with field and levels")
            field, levels = factor["field"], factor["levels"]
            require(name(field) and field not in strides, "expected distinct factor names")
            require(isinstance(levels, (tuple, list)) and len(levels) == 2 and all(map(name, levels))
                    and levels[0] != levels[1], "expected two distinct named levels per factor")
            ordered.append(dict(field=field, levels=list(levels)))
            strides[field] = len(arms) >> (bit + 1)
        if legacy and len(ordered) > 1:
            warnings.warn("Legacy factor map has ambiguous order after serialization. Using iteration order. "
                          "Supply an ordered list of {field, levels} records.", stacklevel=3)
        return self._patterns(), arms, ordered, strides

    def _patterns(self):
        result = self.summary()
        if self._crossings is None:
            self._crossings = {}
            for group in sorted(self._groups.values(), key=self._last_change):
                self._crossing(group, 1)
        return result

    def selected_match(self, left, right, *, bounds):
        """Compare two per-case selections given by boolean fields on each slot."""
        require(name(left) and name(right) and len({left, right, self._measure}) == 3,
                "expected two distinct selection fields different from the measure")
        require(bounds is not None, "expected a non-null comparison value")
        fields = (left, right, encode(bounds))
        if self._selection != fields:
            self._selection = None
            self.update()
            self._selection, self._hits, self._possibilities = fields, {}, {}
            for group in sorted(self._groups.values(), key=self._last_change):
                for rows in group["slots"].values():
                    if len(rows) == 1:
                        self._remember_hit(self._ledger[rows[0]["id"]])
                self._selected_case(group, 1)
        result = self.summary()
        matches = {k: dict(low=0, high=0) for k in ("left", "right")}
        cells = []
        low = high = 0
        for states, bucket in sorted(self._possibilities.items()):
            outcomes = [(bool(s & 1), bool(s & 2)) for s in states]
            for i, side in enumerate(matches):
                matches[side]["low"] += len(bucket) * all(v[i] for v in outcomes)
                matches[side]["high"] += len(bucket) * any(v[i] for v in outcomes)
            changes = [b - a for a, b in outcomes]
            low += len(bucket) * min(changes)
            high += len(bucket) * max(changes)
            cells.append(dict(possible=[list(v) for v in outcomes], cases=len(bucket),
                              low=min(changes), high=max(changes),
                              example=decode(encode(next(iter(bucket.values()))))))
        return dict(result, left=left, right=right, value=decode(fields[2]), matches=matches,
                    low=low, high=high, cells=cells)

    def _remember_hit(self, row):
        # One bit per list. A missing outcome on a shared slot can
        # contribute neither or both, never just one of the two.
        left, right, target = self._selection
        facts = row["facts"]
        value = facts.get(self._measure)
        if value is not None and encode(value) != target:
            self._hits[row["id"]] = (0,)
            return

        def flag(field, bit):
            v = facts.get(field)
            return (bit * v,) if type(v) is bool else (0, bit)

        hits = {x | y for x in flag(left, 1) for y in flag(right, 2)}
        if value is None:
            hits.add(0)
        self._hits[row["id"]] = tuple(hits)

    def _selected_case(self, group, delta):
        states = {0}
        for arm in self._sides.values():
            rows = group["slots"].get(arm, ())
            hits = self._hits[rows[0]["id"]] if len(rows) == 1 else range(4)
            states = {s | hit for s in states for hit in hits}
        self._index(self._possibilities, tuple(sorted(states)), group, delta)

    def _append(self, group, case, row, side):
        if self._selection is not None and side not in self._groups.get(group, {}).get("slots", {}):
            self._remember_hit(row)
        super()._append(group, case, row, side)

    def _hit_ranges(self, group, delta):
        parts, target = self._partition

        def hits(arms):
            low = high = 0
            for arm in arms:
                outcome = self._endpoint(group["slots"].get(arm))
                if outcome == target:
                    low += 1
                    high += 1
                elif isinstance(outcome, str):
                    high += 1
            return low, high

        self._index(self._ranges, tuple(map(hits, parts)), group, delta)

    def _shortlists(self, left, right, bounds):
        require(bounds is not None, "expected a non-null comparison value")
        target = encode(bounds)
        known = set(self._sides.values())
        for group in (left, right):
            require(isinstance(group, (tuple, list)) and all(name(k) and k in known for k in group)
                    and len(group) == len(set(group)), "expected a list of distinct pattern conditions")
        a, b = frozenset(left), frozenset(right)
        return (a - b, a & b, b - a), target

    def threshold_match(self, left, right, *, minimum, bounds):
        """Compare counts of cases with at least minimum hits, resolving shared slots once."""
        require(type(minimum) is int and minimum > 0, "expected a positive integer minimum")
        parts, target = self._shortlists(left, right, bounds)
        if self._partition != (parts, target):
            # The hit ranges are sufficient for every threshold on these slots.
            self._partition = None
            self.update()
            self._partition, self._ranges = (parts, target), {}
            for group in sorted(self._groups.values(), key=self._last_change):
                self._hit_ranges(group, 1)
        result = self.summary()
        matches = {k: dict(low=0, high=0) for k in ("left", "right")}
        cells = []
        low = high = 0
        for (a, shared, b), bucket in sorted(self._ranges.items()):
            n = len(bucket)
            lower, upper = _threshold_cell(matches, n, a, shared, b, minimum)
            low += n * lower
            high += n * upper
            cells.append(dict(left_only=dict(low=a[0], high=a[1]), right_only=dict(low=b[0], high=b[1]),
                              shared=dict(low=shared[0], high=shared[1]), low=lower, high=upper,
                              cases=n, example=decode(encode(next(iter(bucket.values()))))))
        return dict(result, minimum=minimum, left=list(left), right=list(right), value=decode(target),
                    matches=matches, low=low, high=high, cells=cells)

    def any_match(self, left, right, *, bounds):
        """Count cases with at least one match on each list. A shared unknown has one value."""
        parts, target = self._shortlists(left, right, bounds)
        arms = tuple(self._sides.values())
        indices = [[i for i, arm in enumerate(arms) if arm in part] for part in parts]

        def state(shape, positions):
            outcome = "other"
            for i in positions:
                if shape[i] == target:
                    return "match"
                if isinstance(shape[i], str):
                    outcome = "unknown"
            return outcome

        # Reuse the same outcome patterns across different shortlists. At
        # minimum one, each part's hit range can be capped at one before
        # combining cases, keeping the categorical cells and their examples.
        hits = {"other": (0, 0), "unknown": (0, 1), "match": (1, 1)}
        result = self._patterns()
        counts = _Transitions()
        for shape, bucket in self._crossings.items():
            pattern = tuple(state(shape, part) for part in indices)
            counts.add(pattern, (), next(iter(bucket)), bucket)

        cells = []
        low = high = 0
        matches = {k: dict(low=0, high=0) for k in ("left", "right")}
        for (a, shared, b), _, row in counts.rows(arms, "cases"):
            n = row["cases"]
            lower, upper = _threshold_cell(matches, n, hits[a], hits[shared], hits[b], minimum=1)
            low += n * lower
            high += n * upper
            cells.append(dict(left_only=a, shared=shared, right_only=b, low=lower, high=upper,
                              cases=n, example=row["example"]))
        return dict(result, left=list(left), right=list(right), value=decode(target), matches=matches,
                    low=low, high=high, cells=cells)

    def crossed(self, factors, *, bounds=_NO_BOUNDS):
        """Vary one binary factor at a time in product order. Pass ordered {field, levels} records."""
        require(bounds is not None, "expected a non-null comparison value")
        target = None if bounds is _NO_BOUNDS else encode(bounds)
        result, arms, ordered, strides = self._design(factors)
        result["factors"] = [
            dict(factor, **self._factor(arms, strides[factor["field"]], target)) for factor in ordered]
        return result

    def _factor(self, arms, stride, target):
        pairs = [(i, i + stride) for i in range(len(arms)) if not i & stride]
        cases = dict(same=0, changed=0, unresolved=self._counts["unresolved"])
        edges = dict(same=0, changed=0, unresolved=0)
        transitions = _Transitions()
        if target is not None:
            bounded = _Transitions()
        # Count each distinct outcome pattern once, weighted by case count.
        for shape, bucket in self._crossings.items():
            first = next(iter(bucket))
            changed = incomplete = False
            for pair in pairs:
                i, j = pair
                a, b = shape[i], shape[j]
                if target is not None:
                    bounded.add((_match(a, target), _match(b, target)), pair, first, bucket)
                if isinstance(a, str) or isinstance(b, str):
                    incomplete = True
                    edges["unresolved"] += len(bucket)
                    continue
                changed = changed or a != b
                edges["changed" if a != b else "same"] += len(bucket)
                transitions.add((a, b), pair, first, bucket)
            if not incomplete:
                cases["changed" if changed else "same"] += len(bucket)
        directions = []
        for (a, b), key, row in transitions.rows(arms, "edges"):
            slots = self._groups[key]["slots"]
            directions.append(dict(left=decode(a), right=decode(b), **row,
                                   ids=[slots[s][0]["id"] for s in row["slots"]]))
        result = dict(edges=edges, cases=cases, directions=directions)
        if target is not None:
            cells = [dict(left=a, right=b, **row) for (a, b), _, row in bounded.rows(arms, "edges")]
            result["bounds"] = _bounds(target, cells, "edges")
        return result

    def interaction(self, factors, change, across, *, bounds):
        """Compare a factor's gain at the second level of another factor with its gain at the first."""
        require(bounds is not None, "expected a non-null comparison value")
        target = encode(bounds)
        result, arms, ordered, strides = self._design(factors)
        require(name(change) and name(across) and change != across and change in strides and across in strides,
                "expected two different factors from the design")
        x, y = strides[change], strides[across]
        # Each slot belongs to one group. No unresolved slot contributes twice.
        groups = [(i, i + x, i + y, i + x + y) for i in range(len(arms)) if not i & (x | y)]
        counts = _Transitions()
        for shape, bucket in self._crossings.items():
            first = next(iter(bucket))
            for group in groups:
                counts.add(tuple(_match(shape[i], target) for i in group), group, first, bucket)

        cells = []
        low = high = complete = first_gain = second_gain = 0
        for pattern, _, row in counts.rows(arms, "groups"):
            a, b, c, d = pattern
            first_min, first_max = _delta(a, b)
            second_min, second_max = _delta(c, d)
            n = row["groups"]
            low += n * (second_min - first_max)
            high += n * (second_max - first_min)
            if first_min == first_max and second_min == second_max:
                complete += n
                first_gain += n * first_min
                second_gain += n * second_min
            cells.append(dict(pattern=list(pattern), **row))
        return dict(result, change=change, across=across, value=decode(target), factors=ordered,
                    groups=len(groups) * len(self._groups), cells=cells, low=low, high=high,
                    complete=dict(groups=complete, first=first_gain, second=second_gain, net=second_gain - first_gain))

    def _joint_pattern(self, group, delta):
        # Number the two fields independently, including measurements on
        # rows where only one field is available. Never pair duplicates.
        labels, other = {}, {}
        left, right = [], []
        for arm in self._sides.values():
            rows = group["slots"].get(arm, ())
            if len(rows) != 1:
                state = self._state(rows)
                left.append(state)
                right.append(state)
                continue
            row = rows[0]
            value = self._ledger[row["id"]]["facts"].get(self._other)
            left.append("gap" if "gap" in row else labels.setdefault(encode(row["value"]), len(labels)+1))
            right.append("gap" if value is None else other.setdefault(encode(value), len(other)+1))
        self._index(self._joint, (tuple(left), tuple(right)), group, delta)

    def joint_agreements(self, field):
        """Cross two agreement patterns on the same slots, retaining incomplete cases."""
        require(name(field) and field != self._measure, "expected a second field")
        if self._other != field:
            # Read the backlog once before indexing, without building
            # intermediate patterns or maintaining the discarded index.
            self._joint = None
            self.update()
            self._other, self._joint = field, {}
            for group in sorted(self._groups.values(), key=self._last_change):
                self._joint_pattern(group, 1)
        result = self.summary()
        result["field"] = field
        result["joint"] = [
            dict(pattern=list(shape[0]), other=list(shape[1]), cases=len(bucket),
                 example=decode(encode(next(iter(bucket.values())))))
            for shape, bucket in sorted(self._joint.items(), key=lambda item: encode(item[0]))]
        return result

    def _outcomes(self, group, delta):
        slots = []
        values = [[] for _ in self._measures]
        for arm in self._sides.values():
            rows = group["slots"].get(arm, ())
            if len(rows) == 1:
                slots.append("single")
                facts = self._ledger[rows[0]["id"]]["facts"]
            else:
                slots.append(self._state(rows))
                facts = {}
            for column, field in zip(values, self._measures):
                column.append(facts.get(field))
        # Keep typed values, even when Python would merge False and 0.
        self._index(self._cells, encode([slots, values]), group, delta)

    def sensitivity(self, measures):
        """Cross the watched measure with other fields on exactly the same case roster."""
        require(isinstance(measures, (list, tuple)) and measures and all(map(name, measures))
                and self._measure not in measures and len(set(measures)) == len(measures),
                "expected distinct additional measures")
        fields = (self._measure, *measures)
        if fields != self._measures:
            self._cells = None
            self.update()
            self._measures, self._cells = fields, {}
            for group in sorted(self._groups.values(), key=self._last_change):
                self._outcomes(group, 1)
        result = self.summary()
        result["measures"] = list(fields)
        result["cells"] = []
        for shape, bucket in sorted(self._cells.items()):
            slots, values = decode(shape)
            result["cells"].append(dict(slots=slots, values=values, cases=len(bucket),
                                        example=decode(encode(next(iter(bucket.values()))))))
        return result

    @staticmethod
    def _new(case):
        return dict(case=case, slots={})

    @staticmethod
    def _count(counter, first, second, delta):
        if len(first) == len(second) == 1 and "gap" not in first[0] and "gap" not in second[0]:
            same = encode(first[0]["value"]) == encode(second[0]["value"])
            counter["same" if same else "changed"] += delta

    def _reclassify(self, group, delta):
        if self._partition is not None:
            self._hit_ranges(group, delta)
        if self._selection is not None:
            self._selected_case(group, delta)
        if self._crossings is not None:
            self._crossing(group, delta)
        if self._coverage is not None:
            self._availability(group, delta)
        if self._joint is not None:
            self._joint_pattern(group, delta)
        if self._cells is not None:
            self._outcomes(group, delta)

    def _store(self, group, side, record):
        slots = group["slots"]
        rows = slots.get(side, ())
        # Only the first occurrence can complete a pair. The second retracts
        # that contribution. Later occurrences leave this slot ambiguous.
        if len(rows) >= 2:
            rows.append(record)
            return
        if slots:
            self._reclassify(group, -1)
        for other, counter in self._partners.get(side, ()):
            self._count(counter, rows or [record], slots.get(other, ()), -1 if rows else 1)
        slots.setdefault(side, []).append(record)
        self._reclassify(group, 1)

    def pairwise(self, pairs):
        """Compare selected slots on the same case roster, even in incomplete patterns."""
        require(not isinstance(pairs, (dict, set, frozenset)), "expected ordered pairs")
        pairs = list(pairs)
        require(pairs and all(isinstance(p, (list, tuple)) and len(p) == 2 and p[0] != p[1]
                              and all(name(s) and encode(s) in self._sides for s in p) for p in pairs),
                "expected pairs of distinct pattern conditions")
        keys = tuple(map(tuple, pairs))
        require(len(set(map(frozenset, keys))) == len(keys), "duplicate comparison")
        if keys != tuple(self._pairs):
            # Retain only the latest selection. Index existing groups once.
            self._partners = {}
            self._pairs = {}
            for a, b in keys:
                counter = self._pairs[a, b] = dict(same=0, changed=0)
                self._partners.setdefault(a, []).append((b, counter))
                self._partners.setdefault(b, []).append((a, counter))
            for group in self._groups.values():
                slots = group["slots"]
                for (a, b), counter in self._pairs.items():
                    self._count(counter, slots.get(a, ()), slots.get(b, ()), 1)
        result = self.summary()
        result["pairs"] = [dict(left=a, right=b, **counter, unresolved=len(self._groups) - sum(counter.values()))
                           for (a, b), counter in self._pairs.items()]
        return result

    def _status(self, group):
        slots = group["slots"]
        if len(slots) != len(self._sides) or any(len(r) != 1 or "gap" in r[0] for r in slots.values()):
            return "unresolved"
        return "same" if len(set(self._cell(group))) == 1 else "changed"

    def _cell(self, group):
        return tuple(encode(group["slots"][arm][0]["value"]) for arm in self._sides.values())

    @staticmethod
    def _describe(cell, n):
        return dict(values=[decode(value) for value in cell], cases=n)


class Requirements:
    """All named inputs, once per group. Preserve unobserved slots from the outset."""
    def __init__(self, ledger, *, kind, groups, modes, field=None, value=None):
        require(name(kind) and isinstance(groups, dict) and groups and all(map(name, groups)),
                "supply a kind and named groups")
        require(isinstance(modes, (list, tuple)) and modes and all(map(name, modes))
                and len(set(modes)) == len(modes) and set(modes) <= MODES, "expected distinct allowed modes")
        require(name(field) or (field is None and value is None), "specify the field to test")
        self._ledger, self._seen = ledger, 0
        self._kind, self._modes, self._field = kind, set(modes), field
        self._value = None if value is None else encode(value)
        self._groups, self._waiting, self._users = {}, {}, {}
        for group, ids in groups.items():
            require(isinstance(ids, (list, tuple)) and ids and all(map(name, ids))
                    and len(set(ids)) == len(ids), "expected distinct input IDs per group")
            self._groups[group] = tuple(ids)
            self._waiting[group] = len(ids)
            for key in ids:
                self._users.setdefault(key, []).append(group)
        self._question = encode(dict(kind=kind, groups=groups, modes=sorted(modes), field=field, value=value))
        self._pin = pin(self._question)
        self._met, self._unknown, self._excluded = set(), {}, {}
        self._ready = 0

    def memberships(self):
        """Iterate required IDs and their users in declaration order, including absent IDs."""
        for key, groups in self._users.items():
            yield key, tuple(groups)

    def _observe(self, key):
        row = self._ledger[key]
        mode, field = row["mode"], self._field
        if row["kind"] != self._kind:
            self._excluded[key] = "different kind"
        elif mode not in self._modes:
            if mode in ("gap", "opaque"):
                self._unknown[key] = row["gaps"].get(field, mode)
            else:
                self._excluded[key] = mode
        elif field and row["facts"].get(field) is None:
            self._unknown[key] = row["gaps"].get(field, "unavailable")
        elif self._value is not None and encode(row["facts"][field]) != self._value:
            self._excluded[key] = "different value"
        else:
            self._met.add(key)
            for group in self._users[key]:
                self._waiting[group] -= 1
                if not self._waiting[group]:
                    self._ready += 1

    def update(self):
        """Probe required IDs or scan the new suffix, whichever is smaller."""
        start, end = self._seen, len(self._ledger)
        if end - start > len(self._users):
            for key in self._users:
                if self._ledger._slots.get(key, -1) >= start:
                    self._observe(key)
        else:
            for i in range(start, end):
                key = self._ledger._ids[i]
                if key in self._users:
                    self._observe(key)
        self._seen = end
        return end - start

    def summary(self):
        self.update()
        absent = len(self._users) - len(self._met) - len(self._excluded) - len(self._unknown)
        return dict(revision=self._ledger.revision, through=self._seen, query=self._pin,
                    groups=len(self._groups), ready=self._ready, met=len(self._met), absent=absent,
                    unknown=len(self._unknown), excluded=len(self._excluded))

    def case(self, group):
        if group not in self._groups:
            return None
        self.update()
        ids = self._groups[group]
        return dict(revision=self._ledger.revision, query=self._pin, group=group, ready=not self._waiting[group],
                    met=[k for k in ids if k in self._met], absent=[k for k in ids if k not in self._ledger._slots],
                    unknown={k: self._unknown[k] for k in ids if k in self._unknown},
                    excluded={k: self._excluded[k] for k in ids if k in self._excluded})

    def answer(self):
        """Keep one status per distinct input. The question maps each group to its inputs."""
        self.update()
        return dict(schema="itl-requirements/v1", revision=self._ledger.revision, through=self._seen,
                    question=decode(self._question), ready=sorted(g for g, n in self._waiting.items() if not n),
                    met=sorted(self._met), absent=sorted(k for k in self._users if k not in self._ledger._slots),
                    unknown=self._unknown.copy(), excluded=self._excluded.copy())


def _predicate(field, op, value):
    """Return a boolean on known evidence and a gap reason otherwise."""
    require(name(field) and op in ("eq", "ge", "contains") and value is not None, "invalid search")
    require(op != "ge" or type(value) in (int, float), "expected numeric threshold")
    require(op != "contains" or name(value), "expected nonempty text")
    target = decode(encode(value))
    raw = encode(target)

    def test(row):
        actual = row["facts"].get(field)
        if actual is None:
            return row["gaps"].get(field, "unavailable")
        if op == "ge":
            return actual >= target if type(actual) in (int, float) else "expected a number"
        if op == "contains":
            return target in actual if isinstance(actual, str) else "expected text"
        return type(actual) == type(target) and (actual == target if type(actual) in (str, int, bool)
                                                 else encode(actual) == raw)
    return test


class Search:
    """One field over one named population. Append visits the suffix only."""
    def __init__(self, ledger, kind, field, op, value):
        require(name(kind), "invalid search")
        self._test = _predicate(field, op, value)
        self._kind = kind
        self._question = encode(dict(kind=kind, field=field, op=op, value=value))
        self._ledger = ledger
        self._seen = 0
        self._matches, self._others, self._unknown = [], [], {}

    def update(self):
        start = self._seen
        for row in self._ledger._of_kind(self._kind, start):
            key = row["id"]
            hit = self._test(row)
            if isinstance(hit, str):
                self._unknown[key] = hit
            else:
                (self._matches if hit else self._others).append(key)
        self._seen = len(self._ledger)
        return self._seen - start

    def answer(self):
        self.update()
        return dict(schema="itl-selection/v1", revision=self._ledger.revision, through=self._seen,
                    question=decode(self._question), matches=self._matches.copy(),
                    excluded=self._others.copy(), unknown=self._unknown.copy())


class _Membership:
    __slots__ = ("slots", "counts", "examples")

    def __init__(self):
        self.slots = array("Q")
        self.counts = dict(both=0, left_only=0, right_only=0, neither=0, unresolved=0)
        self.examples = {}

    def status(self):
        if self.counts["unresolved"]:
            return "unresolved"
        if self.counts["left_only"] != self.counts["right_only"]:
            return "different_count"
        return "equal_count" if self.counts["left_only"] else "same"


class Overlap(_Groups):
    """Classify the same observation under two searches, retaining one slot per occurrence."""
    def __init__(self, ledger, *, left, right, **question):
        for rule in (left, right):
            require(isinstance(rule, dict) and set(rule) == {"field", "op", "value"}, "expected a field search")
        super().__init__(ledger, dict(left=left, right=right), **question)
        self._left, self._right = _predicate(**left), _predicate(**right)
        self._counts = dict(same=0, equal_count=0, different_count=0, unresolved=0)
        self._rows = _Membership()

    def _append(self, key, case, row, side):
        group = self._groups.get(key)
        if group is None:
            group = self._groups[key] = _Membership()
        else:
            self._counts[group.status()] -= 1
        left, right = self._left(row), self._right(row)
        if isinstance(left, str) or isinstance(right, str):
            bucket = "unresolved"
        elif left:
            bucket = "both" if right else "left_only"
        else:
            bucket = "right_only" if right else "neither"
        slot = self._ledger._slots[row["id"]]
        group.slots.append(slot)
        for target in (group, self._rows):
            target.counts[bucket] += 1
            target.examples.setdefault(bucket, self._ledger._ids[slot])
        self._counts[group.status()] += 1

    def summary(self):
        return dict(super().summary(), counts=self._rows.counts.copy(), examples=self._rows.examples.copy())

    def _detail(self, key, group):
        records = []
        for slot in group.slots:
            row = self._ledger[self._ledger._ids[slot]]
            record = dict(id=row["id"])
            for side, rule in (("left", self._left), ("right", self._right)):
                hit = rule(row)
                record[side] = hit if isinstance(hit, bool) else None
                if isinstance(hit, str):
                    record.setdefault("gaps", {})[side] = hit
            records.append(record)
        return dict(case=decode(key), status=group.status(), counts=group.counts.copy(),
                    examples=group.examples.copy(), records=records)

    def answer(self):
        return dict(self.summary(), schema="itl-overlap/v1", excluded=self._excluded.copy(),
                    unknown={k: v.copy() for k, v in self._unknown.items()},
                    groups=[self._detail(k, g) for k, g in self._groups.items()])


def _target_changes(before, after):
    """Compare distinct starts independently of all records the two walks reach."""
    a, b = set(before), set(after)
    common = [k for k in before if k in b]
    return dict(added=[k for k in after if k not in a], removed=[k for k in before if k not in b],
                shared=len(common), reordered=common != [k for k in after if k in a]), common


def _same_content(x, y):
    # Canonical rows end with the string field "source". Its unescaped
    # key cannot recur inside that string. A journal changes this citation
    # on every row at every new head.
    return x.rpartition(b',"source":')[0] == y.rpartition(b',"source":')[0]


def _observation_changes(before, after, first, second):
    """Report field names and ordered link edits without copying observation payloads."""
    edits = {k: [before[k], after[k]] for k in ("kind", "mode") if before[k] != after[k]}
    for field in ("facts", "gaps"):
        a, b = before[field], after[field]
        if a != b or (field == "facts" and a and encode(a) != encode(b)):
            edits[field] = sorted(k for k in a.keys() | b.keys()
                                  if k not in a or k not in b or encode(a[k]) != encode(b[k]))

    def visible(row, hidden):
        if row["mode"] in ("gap", "opaque"):
            return []
        return [dict(position=i, link=x) for i, x in enumerate(row["links"]) if x[1] not in hidden]

    a, b = visible(before, first), visible(after, second)
    if a != b:
        # Trim equal ends by occurrence, preserving full original positions
        # on both sides. A middle interval can contain unchanged links.
        start = 0
        while start < min(len(a), len(b)) and a[start]["link"] == b[start]["link"]:
            start += 1
        end = 0
        while end < min(len(a), len(b)) - start and a[-end-1]["link"] == b[-end-1]["link"]:
            end += 1
        if len(a) != start + end or len(b) != start + end:
            edits["links"] = [a[start:len(a)-end], b[start:len(b)-end]]
    return edits


def upstream_path(side, source):
    """Expand one source-to-target path, with positions in each child's full link list."""
    result = []
    while (hop := side["nodes"][source]["toward"]) is not None:
        result.append(hop)
        require(len(result) < len(side["nodes"]), "invalid upstream path")
        source = hop["id"]
    return result


def route_path(routes, target, *, through=False):
    """Expand one requested path in source-to-target order, omitting the source itself."""
    require(type(through) is bool and target in routes["targets"], "expected a target and a boolean side")
    column = "through" if through else "bypass"
    result = []
    while target != routes["source"]:
        node = routes["nodes"][target]
        if column not in node:
            require(not result, "incomplete route")
            return []
        hop = node[column]
        result.append(dict(id=target, **hop))
        if target == routes["via"]:
            column = "bypass"
        target = hop["link"][1]
        require(len(result) < len(routes["nodes"]), "invalid route")
    result.reverse()
    return result


class Native:
    """Keep one dense native index across questions and successive appends."""
    def __init__(self, ledger, binary):
        self.ledger, self.binary = ledger, binary
        self._labels = {}
        self._evidence = []

    def __enter__(self):
        import subprocess
        self.worker = subprocess.Popen([self.binary, "inference", "--stdio"],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.through = 0
        self._labels.clear()
        self._evidence.clear()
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

    def _sync(self):
        ledger = self.ledger
        while self.through < len(ledger):
            batch, edges = [], 0
            for row in ledger.rows(self.through):
                # Bound the frame by both records and links. Each dependency
                # contributes two u32 handles. Evidence strings remain local.
                if batch and edges + len(row["links"]) > 700000:
                    break
                parents, labels = [], []
                for link in row["links"]:
                    if link[0] in DEPENDENCIES:
                        parents.append(ledger._slots[link[1]])
                        label = self._labels.get(link[2])
                        if label is None:
                            self._evidence.append(link[2])
                            label = self._labels[link[2]] = len(self._evidence)
                        labels.append(label)
                edges += len(parents)
                batch.append([row["mode"], parents, labels])
                if len(batch) == 4096:
                    break
            require(self._send(dict(labeled=batch)) == dict(head=self.through + len(batch)), "wrong native head")
            self.through += len(batch)

    def _query(self, edits, hold, *, starts="edits"):
        ledger = self.ledger
        require(edits and len(set(edits + hold)) == len(edits + hold), "expected disjoint unique inputs")
        require(all(ledger[k]["mode"] != "gap" for k in hold), "cannot hold a missing observation")
        self._sync()
        return {"head":self.through, starts:[ledger._slots[k] for k in edits],
                "hold":[ledger._slots[k] for k in hold]}

    def _stops(self, response):
        ids = self.ledger._ids
        stops = {ids[i]: mode for i, mode in response["stops"]}
        stops.update((ids[i], "held") for i in response["held"])
        return stops

    # Two such lists of decimal u32 handles fit in the 16 MiB request frame.
    _scope_size = 524288

    def _handles(self, keys):
        message = "expected a nonempty collection of known observation IDs"
        require(not isinstance(keys, str), message)
        unique = {}
        for key in keys:
            require(name(key) and key in self.ledger._slots, message)
            unique[key] = self.ledger._slots[key]
        require(unique, message)
        return list(unique), list(unique.values())

    def source_paths(self, source, targets, *, via=None, exclude_labels=()):
        """Same compact witnesses as Ledger.source_paths, reusing the native index."""
        h = self.ledger
        targets, labels = h._route_scope(source, targets, via, exclude_labels)
        request, _ = self._scope([], labels)
        del request["hold"]
        request.update(source=h._slots[source], via=h._slots.get(via))
        size = min(self._scope_size, (16 * 1024 * 1024 - len(encode(request)) - 128) // 11)
        require(size > 0, "too many exclusions for the native frame")
        edges = {}
        for start in range(0, len(targets), size):
            handles = [h._slots[k] for k in targets[start:start+size]]
            for i, bypass, through in self._send(dict(paths=dict(request, targets=handles))):
                key = h._ids[i]
                pair = edges.setdefault(key, [None, None])
                for side, hop in enumerate((bypass, through)):
                    if hop is not None:
                        pair[side] = hop
        require(len(h) == request["head"], "inventory changed while reading paths")
        return h._route_report(source, targets, via, labels, edges, native=True)

    def occurrences(self, sources, targets, *, counts=False):
        """Find each direct use of these sources. Count only visible dependency lists."""
        ledger = self.ledger
        head = len(ledger)
        require(type(counts) is bool, "expected a boolean counts option")

        sources, a = self._handles(sources)
        targets, b = self._handles(targets)
        require(len(ledger) == head, "inventory changed while reading scope")
        self._sync()
        totals = dict.fromkeys(sources, 0)
        unknown = {}
        result = dict(revision=ledger.revision, sources=sources, targets=targets,
                      counts=totals, unknown=unknown)
        if not counts:
            result["occurrences"] = rows = {key: [] for key in targets}
        size = self._scope_size
        # In detail mode, release each group of native hits after translation.
        step = size if counts else min(8192, size)
        for i in range(0, len(a), size):
            for j in range(0, len(b), step):
                query = dict(head=head, sources=a[i:i+size], targets=b[j:j+step], counts=counts)
                block = self._send(dict(occurrences=query))
                for source, amount in block["counts"]:
                    totals[ledger._ids[source]] += amount
                for target, mode in block["unknown"]:
                    unknown[ledger._ids[target]] = mode
                if not counts:
                    for target, hits in block["matches"]:
                        rows[ledger._ids[target]].extend(
                            dict(id=ledger._ids[k], position=pos, label=self._evidence[label-1])
                            for k, pos, label in hits)
        if not counts:
            # Source blocks can interleave within a target.
            if len(a) > size:
                for hits in rows.values():
                    hits.sort(key=lambda hit: hit["position"])
            for key in unknown:
                rows[key] = None
        return result

    def input_changes(self, left, right):
        """Classify every left × right direct input comparison, retaining one witness per class."""
        left, right = list(left), list(right)
        require(left and right and all(map(name,left)) and all(map(name,right)),
                "expected two nonempty lists of observation IDs")
        self._sync()
        slots = self.ledger._slots
        a,b = [slots[k] for k in left],[slots[k] for k in right]
        counts = {}
        # Bound both the request and the work in a single native frame.
        for i in range(0,len(a),2048):
            for j in range(0,len(b),2048):
                block = self._send(dict(changes=dict(head=self.through,left=a[i:i+2048],right=b[j:j+2048])))
                for change,row in block.items():
                    x,y = row["example"]
                    cell = counts.setdefault(change,dict(pairs=0,example=(i+x,j+y)))
                    cell["pairs"] += row["pairs"]
                    cell["example"] = min(cell["example"],(i+x,j+y))
        for cell in counts.values():
            x,y = cell["example"]
            cell["example"] = [left[x],right[y]]
        return dict(revision=self.ledger.revision,pairs=len(a)*len(b),changes=counts)

    def input_diffs(self, pairs, *, counts=False):
        """Find each changed interval, or stream just counts and first examples per category."""
        require(type(counts) is bool, "expected a boolean counts option")
        changes = {}
        if counts:
            total = 0
            for block, rows in self._pair_frames(pairs, "diffcounts"):
                total += len(block)
                for change,row in rows.items():
                    if change not in changes:
                        example = [self.ledger._ids[i] for i in block[row["example"]]]
                        changes[change] = dict(pairs=0, example=example)
                    changes[change]["pairs"] += row["pairs"]
            return dict(revision=self.ledger.revision, pairs=total, changes=changes)
        answer = self._direct(pairs, "diffs", "diff")
        answer["changes"] = changes
        for row in answer["comparisons"]:
            diff = row["diff"]
            change = "unknown" if diff is None else diff["change"]
            if change not in changes:
                changes[change] = dict(pairs=0, example=row["targets"].copy())
            changes[change]["pairs"] += 1
            if diff is not None:
                for side in ("left", "right"):
                    window = diff[side]
                    if window["first"] is not None:
                        i,label = window["first"]
                        window["first"] = dict(id=self.ledger._ids[i], label=self._evidence[label-1])
        answer["pairs"] = len(answer["comparisons"])
        return answer

    def prefixes(self, pairs):
        """Count common initial parent IDs and labels without fetching both link lists."""
        return self._direct(pairs, "prefixes", "prefix")

    def align(self, pairs):
        """Match repeated direct dependencies in occurrence order, without expanding ancestry."""
        return self._direct(pairs, "align", "alignment")

    def _pair_frames(self, pairs, operation):
        ledger = self.ledger
        head = len(ledger)
        error = "expected pairs of observation IDs"

        def targets():
            for pair in pairs:
                require(isinstance(pair, (list, tuple)) and len(pair) == 2 and all(map(name,pair)), error)
                yield [ledger._slots[pair[0]], ledger._slots[pair[1]]]

        stream = targets()
        first = True
        while True:
            block = list(islice(stream, 4096))
            require(len(ledger) == head, "inventory changed while reading pairs")
            if first:
                require(block, error)
                self._sync()
                first = False
            if not block:
                return
            yield block, self._send({operation:dict(head=head, pairs=block)})

    def _direct(self, pairs, operation, field):
        ledger = self.ledger
        result = []
        for block,rows in self._pair_frames(pairs, operation):
            for (a,b), row in zip(block, rows, strict=True):
                if operation == "align" and row is not None:
                    for side in ("left", "right"):
                        row[side] = [ledger._ids[i] for i in row[side]]
                result.append({"targets":[ledger._ids[a],ledger._ids[b]], field:row})
        return dict(revision=ledger.revision, comparisons=result)

    def frontier(self, targets, *, hold=()):
        """First boundaries behind each target, following derived dependencies only."""
        return self._boundaries(targets, hold, "frontier", "targets", "inputs")

    def consumers(self, sources, *, hold=()):
        """First stops and holds for each source replaced independently."""
        return self._boundaries(sources, hold, "consumers", "sources", "consumers")

    def _boundaries(self, starts, hold, operation, keys, rows):
        starts, hold = list(dict.fromkeys(starts)), list(hold)
        query = self._query(starts, hold, starts=keys)
        response = self._send({operation: query})
        ids = self.ledger._ids
        found = {key: [ids[i] for i in row] for key, row in zip(starts, response[rows], strict=True)}
        return {"revision": self.ledger.revision, keys: starts, "hold": hold,
                rows: found, "stops": self._stops(response)}

    def origins(self, left, right, *, hold=(), exclude_labels=()):
        """Compare recorded dependencies. A next hop names the observation containing the link."""
        return self._ancestry(left, right, list(hold), False, exclude_labels)

    def via(self, target, handoff, *, hold=(), exclude_labels=()):
        """Find upstream inputs that also have a route around a particular handoff."""
        require(target != handoff, "expected a different handoff")
        return self._ancestry(target, handoff, list(hold), True, exclude_labels)

    def handoffs(self, sources, pairs, *, hold=(), exclude_labels=()):
        """Count distinct source routes for each (handoff, target). Keep one example per class."""
        ledger = self.ledger
        head = len(ledger)
        sources, handles = self._handles(sources)
        hold = list(hold)
        forbidden = self._holds(hold).union(sources)

        def targets():
            for pair in pairs:
                require(isinstance(pair, (list, tuple)) and len(pair) == 2 and pair[0] != pair[1]
                        and all(name(k) and k in ledger._slots and k not in forbidden for k in pair),
                        "expected distinct handoff and target IDs separate from sources and holds")
                yield [ledger._slots[k] for k in pair]

        # Limit both request handles and the number of comparisons per
        # frame. A large source roster gets split independently of pairs.
        size = self._scope_size
        step = min(4096, 4_194_304 // min(size, len(handles)))
        pending = targets()
        block = list(islice(pending, step))
        require(block, "expected one or more handoff and target pairs")
        query, scope = self._scope(hold, exclude_labels)
        # Every frame needs the complete hold and exclusion set. Allow
        # 24 bytes per pair, 11 per source and 128 for the JSON envelope.
        available = 16 * 1024 * 1024 - len(encode(query)) - 128 - 24 * step
        size = min(size, available // 11)
        require(size > 0, "too many holds or exclusions for the native frame")
        comparisons = []
        while block:
            require(len(ledger) == head, "inventory changed while reading handoffs")
            rows = [dict(handoff=ledger._ids[h], target=ledger._ids[t], counts={}, examples={}) for h, t in block]
            for i in range(0, len(handles), size):
                request = dict(query, pairs=block, sources=handles[i:i+size])
                answers = self._send(dict(handoffs=request))
                for row, answer in zip(rows, answers, strict=True):
                    counts = row["counts"]
                    for kind, cell in answer.items():
                        counts[kind] = counts.get(kind, 0) + cell["count"]
                        if cell["example"] is not None:
                            row["examples"].setdefault(kind, ledger._ids[cell["example"]])
            comparisons.extend(rows)
            block = list(islice(pending, step))
        require(len(ledger) == head, "inventory changed while reading handoffs")
        return dict(revision=ledger.revision, sources=sources, hold=hold, comparisons=comparisons, **scope)

    def bypass(self, triples, *, hold=(), exclude_labels=(), witnesses=False):
        """Check (source, handoff, target) routes. Optionally return shortest paths and labels."""
        require(type(witnesses) is bool, "expected a boolean witnesses option")
        ledger = self.ledger
        triples, hold = list(triples), list(hold)
        fixed = self._holds(hold)
        require(triples and all(isinstance(p, (list, tuple)) and len(p) == 3 and all(map(name, p))
                                and len(set(p)) == 3 and p[1] not in fixed and p[2] not in fixed
                                for p in triples), "expected triples of distinct IDs and valid holds")
        query, scope = self._scope(hold, exclude_labels)
        if witnesses:
            query["witnesses"] = True
        comparisons = []
        for start in range(0, len(triples), 4096):
            block = triples[start:start+4096]
            query["triples"] = [[ledger._slots[k] for k in triple] for triple in block]
            rows = self._send(dict(bypass=query))
            for (s, h, t), (through, bypass) in zip(block, rows, strict=True):
                item = dict(source=s, handoff=h, target=t)
                if witnesses:
                    for side, route in (("through", through), ("bypass", bypass)):
                        item[side] = bool(route["ids"])
                        item[side+"_path"] = [ledger._ids[i] for i in route["ids"]]
                        item[side+"_labels"] = [self._evidence[i-1] for i in route["labels"]]
                else:
                    item.update(through=through, bypass=bypass)
                comparisons.append(item)
        return dict(revision=ledger.revision, hold=hold, comparisons=comparisons, **scope)

    def _holds(self, hold):
        fixed = set(hold)
        require(len(fixed) == len(hold) and all(self.ledger[k]["mode"] != "gap" for k in hold),
                "invalid held inputs")
        return fixed

    def _scope(self, hold, exclude_labels):
        require(not isinstance(exclude_labels, str), "expected a sequence of labels")
        labels = list(exclude_labels)
        require(all(map(name, labels)), "expected nonempty link labels")
        self._sync()
        query = dict(head=self.through, hold=[self.ledger._slots[k] for k in hold])
        if not labels:
            return query, {}
        labels = list(dict.fromkeys(labels))
        query["exclude_labels"] = [self._labels[x] for x in labels if x in self._labels]
        return query, dict(exclude_labels=labels, unmatched_labels=[x for x in labels if x not in self._labels])

    def _ancestry(self, left, right, hold, split, exclude_labels):
        ledger = self.ledger
        require(self._holds(hold).isdisjoint((left, right)), "invalid held inputs")
        query, scope = self._scope(hold, exclude_labels)
        a, b = ledger._slots[left], ledger._slots[right]
        if split:
            response = self._send(dict(via=dict(query, target=a, handoff=b)))
        else:
            response = self._send(dict(origins=dict(query, left=a, right=b)))
        ids = ledger._ids
        left_only, right_only, shared = [], [], []
        toward_left, toward_right = {}, {}
        for i, a, b in response["inputs"]:
            key = ids[i]
            if a is not None:
                toward_left[key] = ids[a]
            if b is not None:
                toward_right[key] = ids[b]
            if split and key == right:
                continue
            group = right_only if a is None else left_only if b is None else shared
            group.append(key)
        stops = self._stops(response)
        if split:
            return dict(revision=ledger.revision, target=left, handoff=right, hold=hold,
                        reached=right in toward_left, bypass_only=left_only, through_only=right_only,
                        both=shared, toward_target=toward_left, toward_handoff=toward_right, stops=stops, **scope)
        return dict(revision=ledger.revision, left=left, right=right, hold=hold,
                    left_only=left_only, right_only=right_only, shared=shared,
                    toward_left=toward_left, toward_right=toward_right, stops=stops, **scope)

    def explain(self, edits, target, *, hold=()):
        """One shortest dependency path within a refresh plan, including field evidence."""
        ledger = self.ledger
        edits, hold = list(edits), list(hold)
        query = self._query(edits, hold)
        query["target"] = ledger._slots[target]
        path = self._send(dict(explain=query))["path"]
        steps = []
        for pos in path:
            key = ledger._ids[pos]
            row = ledger[key]
            via = [link for link in row["links"] if steps and link[1] == steps[-1]["id"]
                   and link[0] in DEPENDENCIES]
            steps.append(dict(id=key, mode=row["mode"], source=row["source"], via=via))
        return dict(revision=ledger.revision, edits=edits, hold=hold, target=target, path=steps)

    def routes(self, edits, targets, *, hold=()):
        """One shortest path per reached target. Retain common prefixes only once."""
        ledger = self.ledger
        edits, hold, targets = list(edits), list(hold), list(dict.fromkeys(targets))
        query = self._query(edits, hold)
        query["targets"] = [ledger._slots[key] for key in targets]
        response = self._send(dict(routes=query))
        parents = {ledger._ids[node]: None if parent is None else ledger._ids[parent]
                   for node, parent in response["parents"]}
        return dict(revision=ledger.revision, edits=edits, hold=hold, targets=targets,
                    parents=parents, unreached=[key for key in targets if key not in parents])

    def plan(self, edits, *, hold=()):
        ledger = self.ledger
        edits, hold = list(edits), list(hold)
        response = self._send(dict(plan=self._query(edits, hold)))
        return dict(revision=ledger.revision, edits=edits, hold=hold,
                    refresh=[ledger._ids[i] for i in response["refresh"]],
                    stops={ledger._ids[i]: mode for i, mode in response["stops"]},
                    held=[ledger._ids[i] for i in response["held"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, help="canonical inventory or a new path with --local")
    parser.add_argument("--pin", help="expected inventory SHA-256")
    parser.add_argument("--spool", type=Path, metavar="DIR",
                        help="keep verified inventory rows in a private temporary file here")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--local", action="store_true", help="read the verified local journal")
    group.add_argument("--trace", metavar="ID")
    group.add_argument("--compare", nargs=2, metavar=("FROM", "TO"))
    group.add_argument("--excerpt", nargs=2, metavar=("IDS_FILE", "OUTPUT"),
                       help="copy the rows named in a JSON list and mark omitted parents as gaps")
    group.add_argument("--origins", nargs=2, metavar=("LEFT", "RIGHT"),
                       help="compare recorded dependencies and trace them to either decision")
    group.add_argument("--via", nargs=2, metavar=("TARGET", "HANDOFF"),
                       help="which sources reach a decision through this handoff or by another path?")
    group.add_argument("--bypass", nargs=3, action="append", metavar=("SOURCE", "HANDOFF", "TARGET"),
                       help="check paths through and around each handoff, repeat for multiple cases")
    group.add_argument("--frontier", nargs="+", metavar="TARGET",
                       help="which earlier results feed each target through calculations alone?")
    group.add_argument("--consumers", nargs="+", metavar="SOURCE",
                       help="which decisions would need new evidence for each independent change?")
    group.add_argument("--occurrences", nargs=2, metavar=("SOURCES_JSON", "TARGETS_JSON"),
                       help="find where each selected source occurs directly in the selected inputs")
    group.add_argument("--input-changes", nargs=2, metavar=("LEFT_JSON", "RIGHT_JSON"),
                       help="count direct input changes across two lists of observation IDs")
    group.add_argument("--input-diff", nargs=2, action="append", metavar=("LEFT", "RIGHT"),
                       help="locate changed direct inputs and labels in each pair, repeat for multiple pairs")
    group.add_argument("--prefixes", nargs=2, action="append", metavar=("LEFT", "RIGHT"),
                       help="measure common initial dependencies with and without evidence labels")
    group.add_argument("--align", nargs=2, action="append", metavar=("LEFT", "RIGHT"),
                       help="align direct inputs in order, including repeated occurrences")
    group.add_argument("--overlap", metavar="JSON", help="compare the records selected by two searches per case")
    group.add_argument("--repeats", metavar="JSON", help="compare measurements within each case")
    group.add_argument("--requirements", type=Path, metavar="FILE",
                       help="which groups have all of the inputs in this JSON question?")
    group.add_argument("--patterns", metavar="JSON", help="compare multiple named conditions per case")
    group.add_argument("--pairs", metavar="JSON", help="match two conditions on explicit case fields")
    group.add_argument("--search", nargs=4, metavar=("KIND", "FIELD", "OP", "JSON"))
    group.add_argument("--edit", nargs="+", metavar="ID")
    group.add_argument("--review", nargs=2, metavar=("DRAFT", "OUTPUT"),
                       help="answer a JSON review draft and write a new pinned assessment")
    group.add_argument("--review-pin", metavar="DRAFT", help="hash the full assessment without exporting it")
    group.add_argument("--discuss-drafts", nargs=4, metavar=("FIRST", "SHA256", "SECOND", "SHA256"),
                       help="recheck two drafts at this inventory using their full assessment pins")
    group.add_argument("--verify", nargs=2, metavar=("ASSESSMENT", "SHA256"))
    group.add_argument("--discuss", nargs=4, metavar=("FIRST", "SHA256", "SECOND", "SHA256"),
                       help="compare two assessments, earlier inventory first")
    group.add_argument("--show", metavar="ID")
    summary = parser.add_mutually_exclusive_group()
    summary.add_argument("--counts", action="store_true",
                         help="summarize --requirements, --repeats, --overlap, --input-diff or --occurrences without details")
    summary.add_argument("--agreements", action="store_true",
                         help="group complete --patterns by which measurements agree")
    summary.add_argument("--joint-agreements", metavar="FIELD",
                         help="compare agreement on the --patterns measure and another field")
    summary.add_argument("--sensitivity", nargs="+", metavar="FIELD",
                         help="count ordered outcomes for the --patterns measure and additional fields")
    summary.add_argument("--factor", action="append", nargs=3, metavar=("FIELD", "FIRST", "SECOND"),
                         help="compare binary factors in --patterns arm order, last factor varies fastest")
    summary.add_argument("--selected-match", nargs=2, metavar=("LEFT_FIELD", "RIGHT_FIELD"),
                         help="compare cases with any match in two selections given by boolean fields")
    summary.add_argument("--any-match", nargs=2, metavar=("LEFT", "RIGHT"),
                         help="bound the change in cases with any match across two JSON lists of pattern arms")
    summary.add_argument("--threshold-match", nargs=3, metavar=("MINIMUM", "LEFT", "RIGHT"),
                         help="compare cases with at least MINIMUM matches in two JSON lists of pattern arms")
    summary.add_argument("--coverage", action="store_true",
                         help="group --patterns cases by missing, measured, unmeasured or duplicate slots")
    summary.add_argument("--strata", metavar="FIELD",
                         help="split --pairs or --patterns by a shared field after matching")
    parser.add_argument("--bounds", metavar="JSON",
                        help="bound right minus left matches for a value with --pairs, --factor, "
                             "--any-match, --threshold-match or --selected-match")
    parser.add_argument("--interaction", nargs=2, metavar=("CHANGE", "ACROSS"),
                        help="compare the gains for CHANGE at the two levels of ACROSS with --factor and --bounds")
    summary.add_argument("--directions", action="store_true", help="count matched values with --pairs or --patterns")
    paths = parser.add_mutually_exclusive_group()
    paths.add_argument("--explain", metavar="TARGET", help="one shortest refresh path from --edit")
    paths.add_argument("--routes", nargs="+", metavar="TARGET", help="shared refresh paths from --edit")
    parser.add_argument("--witnesses", action="store_true",
                        help="show a shortest path and evidence labels for each route found by --bypass")
    parser.add_argument("--hold", nargs="+", default=[])
    parser.add_argument("--exclude-label", action="append", default=[],
                        help="ignore dependencies with this exact evidence label, repeat for multiple labels")
    parser.add_argument("--offline", type=Path, help="journal snapshot for --local")
    parser.add_argument("--at", help="journal revision for --local")
    parser.add_argument("--binary", default="itl")
    args = parser.parse_args()
    if (args.counts and args.requirements is None and args.repeats is None and args.overlap is None
            and not args.input_diff and not args.occurrences):
        parser.error("--counts needs --requirements, --repeats, --overlap, --input-diff or --occurrences")
    if args.agreements and args.patterns is None:
        parser.error("--agreements needs --patterns")
    if args.joint_agreements is not None and args.patterns is None:
        parser.error("--joint-agreements needs --patterns")
    if args.sensitivity and args.patterns is None:
        parser.error("--sensitivity needs --patterns")
    factor_names = {k for k, _, _ in args.factor or ()}
    if args.factor:
        if args.patterns is None:
            parser.error("--factor needs --patterns")
        if len(factor_names) != len(args.factor):
            parser.error("duplicate factor name")
        args.factor = [dict(field=k, levels=[a, b]) for k, a, b in args.factor]
    if args.interaction:
        fields = set(args.interaction)
        if args.bounds is None or len(fields) != 2 or not fields <= factor_names:
            parser.error("--interaction needs --bounds and two distinct --factor names")
    if args.selected_match and (args.bounds is None or args.patterns is None):
        parser.error("--selected-match needs --patterns and --bounds")
    if args.any_match and (args.bounds is None or args.patterns is None):
        parser.error("--any-match needs --patterns and --bounds")
    if args.threshold_match and (args.bounds is None or args.patterns is None):
        parser.error("--threshold-match needs --patterns and --bounds")
    if args.coverage and args.patterns is None:
        parser.error("--coverage needs --patterns")
    if args.strata is not None and (not args.strata or (args.pairs is None and args.patterns is None)):
        parser.error("--strata FIELD needs --pairs or --patterns")
    if args.bounds is not None and not (args.factor or args.any_match or args.threshold_match or args.selected_match) and (
            args.pairs is None or args.strata is not None or args.directions):
        parser.error("--bounds needs --pairs alone or --patterns with --factor, --any-match, "
                     "--threshold-match or --selected-match")
    if args.directions and args.pairs is None and args.patterns is None:
        parser.error("--directions needs --pairs or --patterns")
    if args.hold and not (args.edit or args.origins or args.via or args.bypass or args.frontier or args.consumers):
        parser.error("--hold needs --edit, --origins, --via, --bypass, --frontier or --consumers")
    if args.exclude_label and not (args.origins or args.via or args.bypass):
        parser.error("--exclude-label needs --origins, --via or --bypass")
    if args.witnesses and not args.bypass:
        parser.error("--witnesses needs --bypass")
    if (args.explain is not None or args.routes) and not args.edit or (args.offline or args.at) and not args.local:
        parser.error("--routes and --explain need --edit, --at and --offline need --local")
    if args.local:
        if args.spool is not None:
            parser.error("--spool applies to an existing inventory")
        ledger = Ledger.local(args.offline, at=args.at, binary=args.binary)
        with open(args.history, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            ledger.write(stream)
        print(ledger.revision)
        return
    if not args.pin:
        parser.error("supply --pin from the inventory producer")
    with args.history.open("rb") as stream:
        if args.spool is not None:
            with Ledger.spool(stream, expected=args.pin, directory=args.spool) as ledger:
                return _inspect(args, ledger)
        ledger = Ledger.read(stream, expected=args.pin)
    return _inspect(args, ledger)


def _inspect(args, ledger):
    if args.excerpt:
        ids, output = args.excerpt
        selected = ledger.excerpt(decode(Path(ids).read_bytes()))
        with open(output, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            selected.write(stream)
        print(selected.revision)
        return
    if args.trace:
        result = ledger.trace(args.trace)
    elif args.compare:
        result = ledger.compare(*args.compare)
    elif args.origins:
        with ledger.native(args.binary) as index:
            result = index.origins(*args.origins, hold=args.hold, exclude_labels=args.exclude_label)
    elif args.via:
        with ledger.native(args.binary) as index:
            result = index.via(*args.via, hold=args.hold, exclude_labels=args.exclude_label)
    elif args.bypass:
        with ledger.native(args.binary) as index:
            result = index.bypass(args.bypass, hold=args.hold, exclude_labels=args.exclude_label,
                                  witnesses=args.witnesses)
    elif args.frontier:
        with ledger.native(args.binary) as index:
            result = index.frontier(args.frontier, hold=args.hold)
    elif args.consumers:
        with ledger.native(args.binary) as index:
            result = index.consumers(args.consumers, hold=args.hold)
    elif args.occurrences or args.input_changes:
        left,right = map(decode, args.occurrences or args.input_changes)
        require(isinstance(left,list) and isinstance(right,list),"expected two lists of observation IDs")
        with ledger.native(args.binary) as index:
            if args.occurrences:
                result = index.occurrences(left, right, counts=args.counts)
            else:
                result = index.input_changes(left, right)
    elif args.input_diff:
        with ledger.native(args.binary) as index:
            result = index.input_diffs(args.input_diff, counts=args.counts)
    elif args.prefixes:
        with ledger.native(args.binary) as index:
            result = index.prefixes(args.prefixes)
    elif args.align:
        with ledger.native(args.binary) as index:
            result = index.align(args.align)
    elif args.requirements is not None:
        question = decode(args.requirements.read_bytes())
        require(isinstance(question, dict), "expected a requirements question")
        watch = ledger.watch_requirements(**question)
        result = watch.summary() if args.counts else watch.answer()
    elif args.overlap is not None:
        watch = ledger.watch_overlap(**decode(args.overlap))
        result = watch.summary() if args.counts else watch.answer()
    elif args.repeats is not None:
        watch = ledger.watch_repeats(**decode(args.repeats))
        result = watch.summary() if args.counts else watch.answer()
    elif args.bounds is not None and args.pairs is not None:
        result = ledger.watch_pairs(**decode(args.pairs)).bounds(decode(args.bounds))
    elif args.strata is not None:
        if args.patterns is not None:
            watch = ledger.watch_patterns(**decode(args.patterns))
        else:
            watch = ledger.watch_pairs(**decode(args.pairs))
        result = watch.strata(args.strata)
    elif args.patterns is not None:
        question = decode(args.patterns)
        if args.agreements:
            result = ledger.watch_patterns(**question).agreements()
        elif args.joint_agreements is not None:
            result = ledger.watch_patterns(**question).joint_agreements(args.joint_agreements)
        elif args.sensitivity:
            result = ledger.watch_patterns(**question).sensitivity(args.sensitivity)
        elif args.selected_match:
            result = ledger.watch_patterns(**question).selected_match(
                *args.selected_match, bounds=decode(args.bounds))
        elif args.threshold_match:
            minimum, left, right = map(decode, args.threshold_match)
            result = ledger.watch_patterns(**question).threshold_match(
                left, right, minimum=minimum, bounds=decode(args.bounds))
        elif args.any_match:
            result = ledger.watch_patterns(**question).any_match(
                *map(decode, args.any_match), bounds=decode(args.bounds))
        elif args.interaction:
            result = ledger.watch_patterns(**question).interaction(
                args.factor, *args.interaction, bounds=decode(args.bounds))
        elif args.factor:
            target = _NO_BOUNDS if args.bounds is None else decode(args.bounds)
            result = ledger.watch_patterns(**question).crossed(args.factor, bounds=target)
        elif args.coverage:
            result = ledger.watch_patterns(**question).coverage()
        else:
            result = ledger.watch_patterns(**question).directions() if args.directions else ledger.patterns(**question)
    elif args.pairs is not None:
        question = decode(args.pairs)
        result = ledger.watch_pairs(**question).directions() if args.directions else ledger.pairs(**question)
    elif args.search:
        kind, field, op, raw = args.search
        result = ledger.search(kind, field, op, decode(raw)).answer()
    elif args.edit:
        with ledger.native(args.binary) as index:
            if args.explain is not None:
                result = index.explain(args.edit, args.explain, hold=args.hold)
            elif args.routes:
                result = index.routes(args.edit, args.routes, hold=args.hold)
            else:
                result = index.plan(args.edit, hold=args.hold)
    elif args.review:
        draft, output = args.review
        raw = ledger.review(**decode(Path(draft).read_bytes()))
        with open(output, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            stream.write(raw)
        print(pin(raw))
        return
    elif args.review_pin is not None:
        print(ledger.review_pin(**decode(Path(args.review_pin).read_bytes())))
        return
    elif args.discuss_drafts:
        left, left_pin, right, right_pin = args.discuss_drafts
        result = ledger.discuss_drafts(decode(Path(left).read_bytes()), decode(Path(right).read_bytes()),
                                       expected=[left_pin, right_pin])
    elif args.verify:
        path, expected = args.verify
        result = ledger.verify(Path(path).read_bytes(), expected=expected)
    elif args.discuss:
        left, left_pin, right, right_pin = args.discuss
        result = ledger.discuss(Path(left).read_bytes(), Path(right).read_bytes(), expected=[left_pin, right_pin])
    else:
        result = ledger[args.show]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    import subprocess
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError, RecursionError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"inference review failed: {exc}") from None
