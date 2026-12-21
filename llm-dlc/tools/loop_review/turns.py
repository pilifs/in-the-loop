"""Verify local Codex receipts and review prompt edits together without reusing unsupported replies."""
from collections import Counter
from copy import deepcopy
from functools import cached_property
import hashlib
import json
from pathlib import Path
import sys

from . import bundle, digest, encode, files, native, turn_protocol as protocol, witness


FORK = "factory-turn-fork/v1"
COORDINATED = "factory-turn-fork/v2"
EXAMPLE = "a15164db4fa5899fb8327197858a8afe6607e4f4a05d5e855cafe3b81253af85"


def arguments(p):
    source = p.add_mutually_exclusive_group()
    source.add_argument("--fork", nargs=2, metavar=("FILE", "SHA256"),
                        help="open a private fork with its independent digest")
    source.add_argument("--example", action="store_true", help="open eight linked stand-in observations")
    source.add_argument("--stream-interruptions", action="store_true",
                        help="read private receipt batches on stdin and emit one interruption update per line")
    source.add_argument("--follow", nargs=2, action="append", metavar=("FILE", "SHA256"),
                        help="check an interruption selection or update against its independent root pin (repeatable)")
    p.add_argument("--interruptions", type=Path, help="export only original receipts without a supported close")
    p.add_argument("--since", type=int, help="with --interruptions, send only matches after this many original turns")
    p.add_argument("--combine", nargs=2, action="append", metavar=("FILE", "SHA256"),
                   help="combine another pinned fork of these same receipts (repeatable)")
    p.add_argument("--edit", nargs=3, action="append", metavar=("TURN", "TEXT", "OPENING"),
                   help="change a prompt in this proposal (repeatable, one-based turn)")
    p.add_argument("--share", type=Path, help="export the selected receipts and proposal without openings")
    p.add_argument("receipts", type=Path, nargs="*", help="one or more signed .turn.loop files in review order")
    p.add_argument("--jobs", nargs=2, metavar=("HISTORY", "SHA256"),
                   help="link a private job capture to the work cycles in this selection")
    p.add_argument("--pin", help="require this digest of the ordered original receipts")
    p.add_argument("--survey", action="store_true",
                   help="show replies lost by changing each supported original prompt independently")
    p.add_argument("--sweep", type=Path, help="compare a JSON array of subsets of the proposed turn numbers")
    p.add_argument("--stream-sweep", action="store_true",
                   help="follow new signed receipt batches on stdin for a fixed --sweep")
    p.add_argument("--select", type=int, help="open one alternative by its one-based position in --sweep")
    p.add_argument("--expect-sweep", help="require this digest of all prompt alternatives and their effects")
    journal = p.add_mutually_exclusive_group()
    journal.add_argument("--trace", action="store_true", help="compare receipts after recovering the original journal")
    journal.add_argument("--save-journal", type=Path, help="trace and write the original binary journal to a new file")
    journal.add_argument("--check-journal", type=Path, help="trace and require these exact original journal bytes")
    p.add_argument("--at", type=int, help="one-based turn to change")
    p.add_argument("--prompt", nargs=2, type=Path, metavar=("TEXT", "OPENING"),
                   help="compare exact candidate bytes with this turn's prompt using its .prompt.open file")
    p.add_argument("--open", action="append", nargs=4, metavar=("TURN", "ROLE", "TEXT", "OPENING"),
                   help="check prompt, reply or proposal bytes against the commitment (repeatable)")
    p.add_argument("--expect", help="require this digest of the complete comparison")
    p.add_argument("--check", action="store_true", help="require all replies and, with --jobs, complete coverage of submissions and results")
    p.add_argument("--json", action="store_true", help="show all signatures' fingerprints, coverage and decisions")
    p.add_argument("--html", type=Path, help="write a private interactive report without prompt or reply text")


def inspect(raw):
    """A valid start on its own says nothing about dispatch or completion."""
    raw = witness.snapshot(raw)
    project = protocol.project if native.library() else None
    _, signer, frames = witness.open_frames(raw, schema=protocol.FRAME, project=project)
    started, start = next(frames)
    if type(start) is not dict or set(start) != {"request", "before"}:
        raise ValueError("invalid turn registration")
    q = start["request"]
    protocol.validate(q)
    before = protocol.request_id(signer, q)
    if start["before"] != before:
        raise ValueError("inconsistent turn request commitment")
    finished, close = next(frames, (None, None))
    if finished is None:
        assessment = dict(status="unconfirmed", reason="No signed completion", thread=None,
                          reply=None, events=0, tools=0, elapsedNs=None)
    else:
        if project:
            close, reduction = close
        if (type(close) is not dict or set(close) != {"result", "assessment"}
                or type(close["result"]) is not dict):
            raise ValueError("invalid signed turn completion")
        assessment = (protocol.projected(close["result"], reduction) if project
                      else protocol.assess(q, close["result"]))
        if encode(close["assessment"]) != encode(assessment) or next(frames, None) is not None:
            raise ValueError("turn assessment differs from its signed stream or has trailing records")
    return dict(receiptSha256=digest(raw), signer=signer, started=started, finished=finished,
                request=q, before=before, **assessment)


def read(paths):
    return history(path.read_bytes() for path in paths)


def _links(rows, *, dense=True):
    ids = {}

    def key(value):
        return ids.setdefault(value, len(ids)) if dense and value is not None else value

    for row in rows:
        q = row["request"]
        yield dict(receipt=key(row["receiptSha256"]), issuer=key(row["signer"]), stream=key(q["session"]),
                   position=q["attempt"], origin=key(q["forkOf"]), parent=key(q["parent"]), resume=key(q["resume"]),
                   observed=key(row["thread"]), complete=row["status"] == "complete")


def _continuity(links, offsets=None):
    if native.library() and all(link["position"] < 2**64 for link in links):
        result = native.query({"TurnContinuity": [links, offsets]})
        if "Err" in result:
            problem = result["Err"]
            _reject(problem["reason"], problem["offset"])
        return result["Ok"]
    return _portable_gaps(links, offsets)


def _reject(reason, offset):
    detail = dict(Offset="unexpected receipt offset", Issuer="repeated turn key", Owner="one thread appears under multiple sessions",
                  Origin="inconsistent fork origin", Position="out-of-order or repeated session attempt",
                  Parent="different parent receipt",
                  Resume="resumed thread differs")
    raise ValueError(f"{detail[reason]} at turn {offset + 1}")


def _portable_gaps(links, offsets=None):
    """Track included and omitted predecessors separately in the offline reader."""
    missing, signers, owners, last, seen = set(), set(), {}, {}, set()
    gaps = []

    # Allocate distinct omitted positions in order of the successor.
    # Hidden ranks avoid materialising the publisher's entire range.
    used = {}

    def room(previous, current):
        if offsets is None:
            return False
        start = free = offsets[previous] - previous
        while free in used:
            free = used[free]
        if free >= offsets[current] - current:
            return False
        while start < free:
            used[start], start = free + 1, used[start]
        used[free] = free + 1
        return True

    def initial(link):
        return link["position"] == 1 and link["parent"] is None and link["resume"] is None

    # A context can be referenced before any of its receipts arrive.
    # Compress paths iteratively so long chains need no recursion.
    families = {}

    def root(stream):
        key = stream
        while key in families:
            key = families[key]
        while stream in families:
            families[stream], stream = key, families[stream]
        return key

    for i, link in enumerate(links):
        stream, n, parent = link["stream"], link["position"], link["parent"]
        prev = links[last[stream]] if stream in last else None
        if n < 1 or (n > 1 and link["resume"] is None):
            _reject("Position", i)
        if link["issuer"] in signers:
            _reject("Issuer", i)
        signers.add(link["issuer"])
        if link["receipt"] in seen or link["receipt"] in missing:
            _reject("Parent", i)
        seen.add(link["receipt"])
        for token in (link["resume"], link["observed"]):
            if token is not None and owners.setdefault(token, stream) != stream:
                _reject("Owner", i)
        if link["complete"] and (link["observed"] is None
                                 or link["resume"] is not None and link["resume"] != link["observed"]):
            _reject("Resume", i)
        origin = link["origin"]
        if prev:
            if origin != prev["origin"]:
                _reject("Origin", i)
        elif origin is not None:
            ancestor = root(origin)
            if link["resume"] is None or ancestor == stream:
                _reject("Origin", i)
            families[stream] = ancestor
        unbound = prev and initial(prev) and not prev["complete"] and prev["observed"] is None
        retry = bool(unbound and initial(link))
        if prev and n <= prev["position"] and not retry:
            _reject("Position", i)
        if prev:
            bound = prev["resume"] if prev["resume"] is not None else prev["observed"]
            if bound is not None and link["resume"] != bound:
                _reject("Resume", i)
        adjacent = prev is not None and n == prev["position"] + 1
        if (unbound and adjacent and parent is not None and parent != prev["receipt"]
                and room(last[stream], i)):
            # A filtered selection may have hidden the retry that bound the stream.
            adjacent = False
        if adjacent:
            if parent != prev["receipt"]:
                _reject("Parent", i)
        elif parent is not None:
            if n == 1 or parent in seen or parent in missing:
                _reject("Parent", i)
            missing.add(parent)
        last[stream] = i
        gaps.append(retry or (link["resume"] is not None and not adjacent))
    return gaps


def history(receipts):
    """Verify the original signed frames and order before preparing forks."""
    rows = [dict(inspect(raw), number=n) for n, raw in enumerate(receipts, 1)]
    if not rows:
        raise ValueError("supply an ordered selection of turn receipts")
    gaps = _continuity(list(_links(rows)))
    for row, gap in zip(rows, gaps, strict=True):
        row["gap"] = gap
    sha = digest(encode([protocol.FRAME, [r["receiptSha256"] for r in rows]]))
    return rows, sha


# Historical scripts imported this name before the public reader.
_history = history


def targets(proposal, count):
    """V1 uses a single object or null. V2 binds two or more ordered positions."""
    if proposal is None:
        return {}
    if type(proposal) is list:
        if not 2 <= len(proposal) <= count:
            raise ValueError("invalid fork selection")
        entries = proposal
    else:
        entries = [proposal]
    previous, edits = 0, {}
    for item in entries:
        if (type(item) is not dict or set(item) != {"at", "prompt"} or type(item["at"]) is not int
                or not previous < item["at"] <= count):
            raise ValueError("invalid fork selection")
        previous = item["at"]
        bundle.unhex(item["prompt"])
        edits[previous] = item["prompt"]
    return edits


def _schema(proposal):
    return COORDINATED if type(proposal) is list else FORK


def pack(receipts, proposal):
    """Check the selection before embedding its exact bytes, as the CLI does."""
    return SignedTurns(receipts).share(proposal)


def unpack(raw, pin):
    if digest(raw) != pin:
        raise ValueError("turn fork differs from the supplied digest")
    doc = json.loads(raw)
    if (type(doc) is not dict or set(doc) != {"schema", "receipts", "proposal"}
            or doc["schema"] != _schema(doc["proposal"])
            or not isinstance(doc["receipts"], list) or encode(doc) + b"\n" != raw):
        raise ValueError("invalid turn fork")
    proposal = doc["proposal"]
    targets(proposal, len(doc["receipts"]))
    if not all(isinstance(frames, list) and 1 <= len(frames) <= 2 for frames in doc["receipts"]):
        raise ValueError("invalid turn frame count")
    receipts = [b"".join(encode(frame) + b"\n" for frame in frames) for frames in doc["receipts"]]
    return receipts, proposal


def _packet(receipts, proposal):
    """Embed the original canonical lines. Never evaluate incoming text here."""
    targets(proposal, len(receipts))
    parts = [b'{"proposal":', encode(proposal), b',"receipts":[']
    for i, raw in enumerate(receipts):
        end = raw.index(b"\n")
        if i:
            parts.append(b",")
        view = memoryview(raw)
        parts.extend((b"[", view[:end]))
        if end + 1 < len(raw):
            parts.extend((b",", view[end + 1:-1]))
        parts.append(b"]")
    parts.extend((b'],"schema":', encode(_schema(proposal)), b"}\n"))
    return b"".join(parts)


def _incoming(raw, pin):
    """Open the transport only. The caller must verify all original frames.

    Combining identical packets needs one signature pass. Preserve even
    noncanonical bytes inside a frame so inspect() can reject them.
    """
    if isinstance(raw, bytearray):
        raw = bytes(raw)
    if not native.library():
        return unpack(raw, pin)
    if digest(raw) != pin:
        raise ValueError("turn fork differs from the supplied digest")
    (start, end), groups = native.read(raw, "Groups")
    proposal = json.loads(raw[start:end])
    frames = []
    view = memoryview(raw)
    for first, last in groups:
        lines = [view[slice(*first)], b"\n"]
        if last is not None:
            lines.extend((view[slice(*last)], b"\n"))
        frames.append(b"".join(lines))
    if raw.count(b"\n") != 1 or _packet(frames, proposal) != raw:
        raise ValueError("invalid turn fork")
    return frames, proposal


class SignedTurns:
    """Check a selection once. A shared fork always embeds the original bytes."""

    def __init__(self, receipts, *, interruptions=False):
        self._receipts = tuple(bytes(r) if isinstance(r, bytearray) else r for r in receipts)
        if not all(type(r) is bytes for r in self._receipts):
            raise ValueError("expected turn receipt bytes")
        if interruptions:
            self._log = Publisher()
            self._rows = self._log._append(0, self._receipts, whole=True)
            self._sha256 = self._log.history_sha256
        else:
            self._log = None
            self._rows, self._sha256 = history(self._receipts)

    @property
    def sha256(self):
        return self._sha256

    def __len__(self):
        return len(self._rows)

    def turn(self, number):
        """Return a detached, one-based observation for inspection or opening."""
        if type(number) is not int or not 1 <= number <= len(self):
            raise ValueError("turn outside the supplied range")
        return deepcopy(self._rows[number - 1])

    @classmethod
    def open(cls, raw, pin, others=(), *, interruptions=False):
        """Return the verified selection and proposed edits, checking common frames once."""
        receipts, proposal = _incoming(raw, pin)
        proposal = combine(receipts, proposal, (_incoming(data, key) for data, key in others))
        return cls(receipts, interruptions=interruptions), proposal

    @cached_property
    def _forks(self):
        return Forks(self._rows)

    @cached_property
    def _coverage(self):
        return _summary(self._rows, (d for d, _ in self._forks._baseline))

    def changes(self, proposal, *, audit=False):
        """Return just the changed decisions on this verified selection."""
        return self._forks.changes(proposal, audit=audit)

    def survey(self):
        """List the lost replies for each supported turn edited in isolation."""
        return self._forks.survey()

    def compare(self, proposal=None, openings=(), *, survey=False, jobs=None):
        """Supply local (number, role, text path, opening path) tuples for verification."""
        return _report(self._forks, self._rows, self.sha256, proposal, openings, survey, jobs)

    def sweep(self, proposals, *, jobs=None):
        """Compare complete alternatives, each against the same original receipts."""
        return self._sweep(*self._menu(proposals), jobs)

    def watch(self, proposals, *, jobs=None):
        """Follow alternatives and optionally a fixed job capture as receipts arrive."""
        return Watch(self, proposals, jobs=jobs)

    def _menu(self, proposals):
        if type(proposals) is not list or not 1 <= len(proposals) <= 4096:
            raise ValueError("supply a list of 1 to 4096 prompt alternatives")
        # Bind each distinct proposed request once across all alternatives.
        cache = {}
        groups = [targets(p, len(self)) for p in proposals]
        return groups, [self._forks._requests_for(group, cache) for group in groups]

    def _sweep(self, groups, trials, jobs):
        forks = self._forks
        report = dict(schema="factory-turn-sweep/v1", historySha256=self.sha256, baseline=self._coverage.copy())
        links = []
        if jobs is not None:
            from . import lineage
            original = lineage.submissions(jobs, self._rows, forks._baseline, forks._index)
            links = [(row["turn"] - 1, row["status"] == "passed") for row in original.pop("rows")]
            report["jobs"] = original
        totals = forks._sweep(trials, links)
        return dict(report, choices=_choices(groups, totals, jobs is not None))

    def select(self, proposals, number, *, expect_sweep=None, jobs=None, openings=(), survey=False):
        """Recompute the alternatives, then check the selected outcome by ordinary replay."""
        if type(number) is not int or type(proposals) is not list or not 1 <= number <= len(proposals):
            raise ValueError("select a prompt alternative within the sweep")
        result = self.sweep(proposals, jobs=jobs)
        _sweep_pin(result, expect_sweep)
        choice = result["choices"][number - 1]
        report = self.compare(choice["proposal"], openings, survey=survey, jobs=jobs)
        check_choice(result, number, report)
        return report

    def interruptions(self, since=0):
        if self._log is None:
            raise ValueError("open with interruptions=True to index incomplete replies")
        return self._log.interruptions(since)

    def share(self, proposal):
        return _packet(self._receipts, proposal)


def _choices(groups, totals, linked):
    choices = []
    for n, (group, counts) in enumerate(zip(groups, totals, strict=True), 1):
        lost, passed = counts.pop("lost"), counts.pop("tagged")
        if counts["first"] is not None:
            counts["first"] += 1
        if linked:
            counts.update(lostJobs=lost, lostPasses=passed)
        choices.append(dict(number=n, proposal=_proposal(group), **counts))
    return choices


def combine(receipts, proposal, others):
    """Union compatible proposals. The caller authenticates the common frames once."""
    def proposals():
        for frames, suggested in others:
            if frames != receipts:
                raise ValueError("turn forks require the same ordered receipts")
            yield suggested

    return _merge(len(receipts), proposal, proposals())


def _merge(count, proposal, others):
    edits = targets(proposal, count)
    for suggested in others:
        for at, prompt in targets(suggested, count).items():
            if edits.setdefault(at, prompt) != prompt:
                raise ValueError(f"conflicting proposals at turn {at}")
    return _proposal(edits)


def _proposal(edits):
    ordered = [dict(at=n, prompt=edits[n]) for n in sorted(edits)]
    return ordered if len(ordered) >= 2 else next(iter(ordered), None)


def example():
    return unpack(_example_bytes(), EXAMPLE)


def _example_bytes():
    path = Path(__file__).parent / "examples" / "turns.loop"
    return __loader__.get_data(str(path))


def block(row, role, text, opening):
    if role not in ("prompt", "reply"):
        raise ValueError("choose prompt or reply")
    proof = bundle.read(Path(opening))
    if type(proof) is not dict or "nonce" not in proof:
        raise ValueError("invalid turn opening")
    expected = dict(schema=protocol.OPENING, signer=row["signer"], role=role, nonce=proof["nonce"])
    if proof != expected:
        raise ValueError("opening belongs to another turn or role")
    raw = Path(text).read_bytes()
    nonce = bundle.unhex(proof["nonce"])
    if role == "prompt":
        if digest(nonce) != row["request"]["promptKey"]:
            raise ValueError("wrong prompt opening")
        if not raw.decode().strip() or b"\0" in raw:
            raise ValueError("expected nonempty UTF-8 prompt text")
    return protocol.commit(row["signer"], role, proof["nonce"], raw)


def _check_openings(rows, edits, openings):
    """Only local files can establish a disclosure. Reports contain no paths or nonces."""
    checked = []
    seen = set()
    for item in openings:
        if type(item) not in (tuple, list) or len(item) != 4:
            raise ValueError("expected a turn, role, text path and opening path")
        n, role, text, proof = item
        if type(n) is not int or not 1 <= n <= len(rows) or role not in ("prompt", "proposal", "reply"):
            raise ValueError("invalid turn or opening role")
        if (n, role) in seen:
            raise ValueError("repeated turn opening")
        seen.add((n, role))
        row = rows[n - 1]
        if role == "proposal":
            if n not in edits:
                raise ValueError("no proposal for this turn")
            actual = edits[n]
        else:
            actual = row["request"]["prompt"] if role == "prompt" else row["reply"]
        if not actual or block(row, "reply" if role == "reply" else "prompt", text, proof) != actual:
            raise ValueError(f"no matching {role} at turn {n}")
        checked.append(dict(number=n, role=role))
    return checked


def portable_decisions(tape, blocked=None):
    if blocked is None:
        blocked = {}
    for n, (session, launch, gap, before, requested, reply) in enumerate(tape, 1):
        keys = (session,) if launch is None else (session, launch)
        prior = min((blocked[k] for k in keys if k in blocked), default=None)
        if prior:
            outcome = "dependent"
        elif gap:
            outcome = "unknown"
        elif before != requested:
            outcome = "fresh"
        elif reply:
            outcome = "recorded"
        else:
            outcome = "unknown"
        if outcome != "recorded":
            for key in keys:
                blocked[key] = prior or n
        yield outcome, prior


def project(rows, proposal):
    """Intern identities once. Only commitments and dense keys enter replay."""
    edits = targets(proposal, len(rows))
    ids = {}

    def intern(key):
        return ids.setdefault(key, len(ids))

    for n, row in enumerate(rows, 1):
        if row["number"] != n:
            raise ValueError("noncontiguous turn numbers")
        q = row["request"]
        session = intern(q["session"])
        launch = intern(q["launch"]["run"]) if q["launch"] else None
        proposed = dict(q, prompt=edits[n]) if n in edits else q
        requested = protocol.request_id(row["signer"], proposed)
        yield session, launch, row["gap"], row["before"], requested, row["reply"]


def prompt_survey(tape):
    """Ask about the original supported replies, independently of the displayed fork."""
    if len(tape) > 2048:
        raise ValueError("a prompt survey supports at most 2048 turns")
    original = [(s, launch, gap, before, before, reply) for s, launch, gap, before, _, reply in tape]
    if native.library():
        losses = native.query({"TurnSurvey": original})
    else:
        # Independent full replay for every supported change. None stands
        # for an unequal request and can never become a usable commitment.
        baseline = [d == "recorded" for d, _ in portable_decisions(original)]
        losses = [[] for _ in tape]
        for i, supported in enumerate(baseline):
            if supported:
                s, launch, gap, before, _, reply = original[i]
                edit = original.copy()
                edit[i] = (s, launch, gap, before, None, reply)
                losses[i] = [j for j, (d, _) in enumerate(portable_decisions(edit)) if baseline[j] and d != "recorded"]
    return _losses(losses)


def _losses(losses):
    lost = [[i + 1 for i in group] for group in losses]
    return dict(supported=sum(map(bool, lost)), lostReplies=lost)


def _reference_replay(original, edits):
    tape = original.copy()
    for i, key in edits:
        session, launch, gap, before, _, reply = tape[i]
        tape[i] = (session, launch, gap, before, key, reply)
    return portable_decisions(tape)


def _reference_sweep(original, baseline, trials, links):
    results = []
    for edits in trials:
        outcomes = [d for d, _ in _reference_replay(original, edits)]
        counts = Counter(outcomes)
        first = outcomes.index("fresh") if counts["fresh"] else None
        lost = [tag for i, tag in links if baseline[i][0] == "recorded" and outcomes[i] != "recorded"]
        results.append(dict({k: counts[k] for k in OUTCOMES}, first=first, lost=len(lost), tagged=sum(lost)))
    return results


class Forks:
    """Keep the original selection verified by read() for repeated offline edits."""

    def __init__(self, rows):
        self._original = list(project(rows, None))
        if any(before != requested for _, _, _, before, requested, _ in self._original):
            raise ValueError("original request differs from its verified commitment")
        self._requests = [(row["signer"], deepcopy(row["request"])) for row in rows]
        self._index = native.Prepared({"Prompts": self._original}) if native.library() else None
        self._baseline = (self._index.query("PromptBaseline") if self._index
                          else list(portable_decisions(self._original)))
        self._trials = 0

    def _requests_for(self, prompts, cache):
        edits = []
        for n, prompt in prompts.items():
            i = n - 1
            if self._original[i][2] or self._baseline[i][0] == "dependent":
                raise ValueError(f"cannot edit a prompt behind an earlier gap or interruption at turn {n}")
            if (i, prompt) not in cache:
                signer, request = self._requests[i]
                cache[i, prompt] = protocol.request_id(signer, dict(request, prompt=prompt))
            edits.append((i, cache[i, prompt]))
        return edits

    def _sweep(self, trials, links):
        if self._index:
            return self._index.query({"PromptSweep": (trials, links)})
        return _reference_sweep(self._original, self._baseline, trials, links)

    def _trial(self, prompts, audit):
        edits = self._requests_for(prompts, {})
        if not edits:
            return {}, {}
        if self._index:
            check = audit or self._trials == 0 or (self._trials + 1) % 32 == 0
            changes = dict(self._index.query({"PromptChanges": (edits, check)}))
        else:
            changes = {i: row for i, row in enumerate(_reference_replay(self._original, edits)) if row != self._baseline[i]}
        self._trials += 1
        return dict(edits), changes

    def changes(self, proposal, *, audit=False):
        """Return changed outcomes only, in turn order. The first and every 32nd query check full replay."""
        edits, changed = self._trial(targets(proposal, len(self._original)), audit)
        return [dict(number=i + 1, outcome=outcome, blockedBy=prior,
                     after=edits[i] if outcome == "fresh" else None)
                for i, (outcome, prior) in changed.items()]

    def survey(self):
        if self._index:
            if len(self._original) > 2048:
                raise ValueError("a prompt survey supports at most 2048 turns")
            return _losses(self._index.query("PromptSurvey"))
        return prompt_survey(self._original)


OUTCOMES = ("recorded", "fresh", "dependent", "unknown")


def _summary(rows, outcomes):
    counts = Counter(outcomes)
    status = Counter(r["status"] for r in rows)
    return dict({k: counts[k] for k in OUTCOMES}, total=len(rows), complete=status["complete"],
                unconfirmed=status["unconfirmed"], interrupted=status["interrupted"])


def compare(rows, sha, proposal=None, openings=(), *, survey=False, jobs=None):
    """Replay independent chains. No observation can satisfy a different request, even on one thread."""
    return _report(Forks(rows), rows, sha, proposal, openings, survey, jobs)


def _report(forks, rows, sha, proposal, openings, survey, jobs):
    prompts = targets(proposal, len(rows))
    proposal = _proposal(prompts)
    edits, changes = forks._trial(prompts, True)
    checked = _check_openings(rows, prompts, openings)
    decisions = []
    for i, source in enumerate(rows):
        outcome, prior = changes.get(i, forks._baseline[i])
        row = dict(source, request=deepcopy(source["request"]), outcome=outcome, blockedBy=prior,
                   historicalReply=source["reply"] if outcome == "recorded" else None,
                   after=None if prior or source["gap"] else edits.get(i, source["before"]))
        if source["gap"] and not prior:
            row["reason"] = "Earlier session context outside the supplied chain"
        decisions.append(row)
    summary = _summary(rows, (r["outcome"] for r in decisions))
    schema = "factory-turn-review/v2" if type(proposal) is list else "factory-turn-review/v1"
    report = dict(schema=schema, historySha256=sha, proposal=proposal,
                  openings=checked, summary=summary, rows=decisions)
    if survey:
        report["survey"] = forks.survey()
        losses = report["survey"]["lostReplies"]
        # Independently check the selected edit against the displayed replay.
        actual = [n for n, row in enumerate(decisions, 1) if losses[n - 1] and row["outcome"] != "recorded"]
        expected = {n for i in edits if decisions[i]["outcome"] == "fresh" for n in losses[i]}
        if report["survey"]["supported"] != summary["recorded"] + len(actual) or actual != sorted(expected):
            raise ValueError("prompt survey differs from the selected replay")
    if jobs is not None:
        from . import lineage
        report["jobs"] = lineage.submissions(jobs, rows, forks._baseline, forks._index, report=report)
    return report


def journal(report):
    """Regenerate the journal from the verified history under this report."""
    from . import turn_journal
    return turn_journal.rebuild(report, list(project(report["rows"], report["proposal"])), portable_decisions)


# A separate, independently pinned projection of original receipt bytes.
# The signer of a turn does not attest to this ordering or to the other turns.
INTERRUPTIONS = "factory-turn-interruptions/v1"


def _cut(root):
    return digest(encode([INTERRUPTIONS, root]))


def _record(row):
    return [int(row["status"] != "complete"), row["receiptSha256"]]


def _extend_history(history, first, rows):
    for i, row in enumerate(rows, first):
        if i:
            history.update(b",")
        history.update(encode(row["receiptSha256"]))


class Publisher:
    """One private writer. Retain only commitments and the signed interruptions."""

    def __init__(self):
        self._init(native.Prepared("TurnLog") if native.library() else None)

    def _init(self, table):
        self._count = 0
        self._selected = {}
        self._log = table
        self._links = []
        # Keep the original canonical history commitment appendable. Finalize
        # both closing brackets on a copy so asking for a pin is constant work.
        self._history = hashlib.sha256(encode([protocol.FRAME, []])[:-2])

    @property
    def count(self):
        return self._count

    @property
    def history_sha256(self):
        if not self.count:
            return None
        state = self._history.copy()
        state.update(b"]]")
        return state.hexdigest()

    def append(self, first, receipts):
        """Verify an entire suffix at the given offset. Return the new gap bits."""
        return [r["gap"] for r in self._append(first, receipts)]

    def _append(self, first, receipts, *, whole=False):
        if type(first) is not int or first != self.count:
            raise ValueError("expected the next turn offset")
        history, selected, rows = self._history.copy(), {}, []
        for i, raw in enumerate(receipts, first):
            if type(raw) is not bytes:
                raise ValueError("expected immutable turn receipt bytes")
            row = inspect(raw)
            if row["status"] != "complete":
                selected[i] = raw
            rows.append(dict(row, number=i + 1))
        if not rows:
            raise ValueError("supply an ordered selection of turn receipts")
        _extend_history(history, first, rows)
        links = list(_links(rows, dense=False))
        # V1 accepts arbitrarily large attempt numbers. Keep the complete
        # selection reader available for those unusual single imports.
        wide = any(link["position"] >= 2**64 for link in links)
        if wide and not whole:
            raise ValueError("attempt outside incremental range")
        if first != self.count:
            raise ValueError("turn log advanced while reading this batch")
        if self._log and not wide:
            result = self._advance(first, rows, links)
            if "Err" in result:
                error = result["Err"]
                _reject(error["reason"], error["offset"])
            gaps = result["Ok"]
        else:
            gaps = _portable_gaps(self._links + links)[first:]
            self._log = None
            self._links.extend(links)
        self._history = history
        self._selected.update(selected)
        self._count += len(rows)
        for row, gap in zip(rows, gaps, strict=True):
            row["gap"] = gap
        return rows

    def _advance(self, first, rows, links):
        entries = [(link, int(not link["complete"])) for link in links]
        return self._log.query({"AppendLog": [first, entries]})

    def interruptions(self, since=0):
        """Emit a fresh v1 packet. No receipt from the prefix is verified again."""
        if type(since) is not int or not self.count or not 0 <= since <= self.count:
            raise ValueError("choose an earlier turn count in this selection")
        if self._log:
            root, ids, hidden = self._log.query({"ReadLog": [self.count, since, 1]})
        else:
            from . import merkle
            table = merkle.Index([[int(not e["complete"]), e["receipt"]] for e in self._links])
            root, ids, hidden = table.since(since, 1) if since else table.select(1, [])
        selected = [[i, [json.loads(line) for line in self._selected[i].splitlines()]] for i in ids]
        return dict(schema=INTERRUPTIONS, root=root, since=since, selected=selected, hidden=hidden)


def _arrivals(rows, links):
    return [(link, launch["run"] if (launch := row["request"]["launch"]) else None, row["before"])
            for row, link in zip(rows, links, strict=True)]


class Watch(Publisher):
    """One writer, a fixed menu on a verified prefix and append-only original receipts."""

    def __init__(self, selection, proposals, *, jobs=None):
        groups, trials = selection._menu(proposals)
        rows = selection._rows
        links = list(_links(rows, dense=False))
        if any(link["position"] >= 2**64 for link in links):
            raise ValueError("attempt outside incremental range")
        self._jobs = None
        if jobs is not None:
            from . import lineage
            self._jobs = lineage.Submissions(jobs)
        table = None
        if native.library():
            keys = self._jobs.coordinates(rows) if self._jobs else []
            claims = self._jobs.claims if self._jobs else []
            uncertain = self._jobs.uncertain(rows) if self._jobs else []
            table = native.Prepared({"PromptWatch": [_arrivals(rows, links), trials, keys, claims, uncertain]})
        self._init(table)
        self._groups = groups
        self._status = Counter(r["status"] for r in rows)
        self._count = len(rows)
        self._selected = {i: data for i, data in enumerate(selection._receipts) if not links[i]["complete"]}
        _extend_history(self._history, 0, rows)
        if not table:
            self._trials = trials
            self._links = links
            self._tape = []
            self._sources = []
            self._uncertain = set()
            self._remember(rows)
        # This also checks the fixed comparison against full scalar replays.
        if encode(self.sweep()) != encode(selection._sweep(groups, trials, self._jobs)):
            raise ValueError("growing comparison differs from the original sweep")

    def _remember(self, rows):
        # The standalone reader replays the compact projection from scratch.
        if self._jobs:
            self._sources.extend(self._jobs.sources(rows))
            self._uncertain.update(self._jobs.uncertain(rows))
        for row in rows:
            q = row["request"]
            launch = q["launch"]
            self._tape.append((q["session"], launch and launch["run"], row["gap"],
                               row["before"], row["before"], row["reply"]))

    def _advance(self, first, rows, links):
        keys = self._jobs.coordinates(rows) if self._jobs else []
        uncertain = self._jobs.uncertain(rows) if self._jobs else []
        return self._log.query({"AppendPrompts": [first, _arrivals(rows, links), keys, uncertain]})

    def append(self, first, receipts):
        """Consume one whole authenticated suffix or retain the previous comparison."""
        rows = self._append(first, receipts)
        self._status.update(r["status"] for r in rows)
        if not self._log:
            self._remember(rows)
        return [row["gap"] for row in rows]

    def sweep(self):
        """Return a detached ordinary sweep, including the original history commitment."""
        report = dict(schema="factory-turn-sweep/v1", historySha256=self.history_sha256)
        if self._log:
            totals = self._log.query({"ReadPrompts": self.count})
            if self._jobs:
                totals, linked, retained, missing = totals
                report["jobs"] = self._jobs.coverage(linked, retained, missing)
        else:
            baseline, links = None, []
            if self._jobs:
                baseline = list(portable_decisions(self._tape))
                jobs = self._jobs.assess(self._sources, baseline, None, uncertain=self._uncertain)
                links = [(r["turn"] - 1, r["status"] == "passed") for r in jobs.pop("rows")]
                report["jobs"] = jobs
            totals = _reference_sweep(self._tape, baseline, [[], *self._trials], links)
        original = totals.pop(0)
        baseline = dict({k: original[k] for k in OUTCOMES}, total=self.count, complete=self._status["complete"],
                        unconfirmed=self._status["unconfirmed"], interrupted=self._status["interrupted"])
        return dict(report, baseline=baseline, choices=_choices(self._groups, totals, self._jobs is not None))


def interruptions(receipts, rows, since=0):
    """Compatibility for scripts supplying a separate projection. Check hidden labels too."""
    log = Publisher()
    try:
        actual = log._append(0, receipts, whole=True)
    except ValueError as exc:
        raise ValueError("receipts differ from the verified selection") from exc
    if len(actual) != len(rows) or any(
            (a["receiptSha256"], a["status"]) != (b["receiptSha256"], b["status"]) for a, b in zip(actual, rows)):
        raise ValueError("interruption differs from the verified selection")
    return log.interruptions(since)


def stream_interruptions(source, output):
    """One canonical JSON request per line. No file names or external actions."""
    return _stream(Publisher(), source, output)


def stream_sweep(watch, source, output, expected=None):
    """Issue the pinned initial comparison and then one response per private batch."""
    return _stream(watch, source, output, watch=True, expected=expected)


def _stream(log, source, output, *, watch=False, expected=None):
    def emit(response):
        output.write(encode(response) + b"\n")
        output.flush()

    def compare(pin=None):
        result = log.sweep()
        head = _sweep_pin(result, pin)
        emit(dict(result, sweepSha256=head))
        return head

    parent = compare(expected) if watch else None
    fields = {"first", "receipts", "parentSha256"} if watch else {"first", "receipts"}
    refused = False
    for raw in source:
        try:
            batch = json.loads(raw)
            if (type(batch) is not dict or set(batch) != fields or batch.get("parentSha256") != parent
                    or type(batch["receipts"]) is not list or encode(batch) + b"\n" != raw
                    or not all(type(item) is str for item in batch["receipts"])):
                raise ValueError("invalid batch")
            first = batch["first"]
            log.append(first, (item.encode("ascii") for item in batch["receipts"]))
        except (ValueError, TypeError, AttributeError, RecursionError, KeyError, IndexError, OverflowError):
            # Input errors must not echo private data, or end the stream.
            refused = True
            result = dict(count=log.count, historySha256=log.history_sha256, refused=True)
            if watch:
                result["sweepSha256"] = parent
            emit(result)
        else:
            if watch:
                parent = compare()
            else:
                packet = log.interruptions(first)
                emit(dict(count=log.count, historySha256=log.history_sha256,
                          packet=packet, rootSha256=_cut(packet["root"])))
    return int(refused)


def _path(packet, pin, cut):
    def pair(node):
        if type(node) is not list or len(node) != 2 or type(node[0]) is not int or node[0] not in (0, 1):
            raise ValueError("invalid interruption label")
        bundle.unhex(node[1])

    if (type(packet) is not dict or set(packet) != {"schema", "root", "since", "selected", "hidden"}
            or packet["schema"] != INTERRUPTIONS or type(packet["since"]) is not int or packet["since"] != cut
            or type(packet["root"]) is not list or len(packet["root"]) != 2 or _cut(packet["root"]) != pin):
        raise ValueError("interruption packet differs from the expected cut or pin")
    root, selected, hidden = packet["root"], packet["selected"], packet["hidden"]
    count, node = root
    if (type(count) is not int or not 0 < count < 2**64 or count < cut
            or type(selected) is not list or type(hidden) is not list
            or len(selected) > count - cut or len(hidden) + len(selected) > count):
        raise ValueError("invalid interruption range")
    pair(node)
    for sibling in hidden:
        pair(sibling)
    shown, rows = [], []
    for opening in selected:
        if type(opening) is not list or len(opening) != 2:
            raise ValueError("invalid interruption opening")
        i, frames = opening
        if (type(i) is not int or not cut <= i < count or shown and i <= shown[-1][0]
                or type(frames) is not list or not 1 <= len(frames) <= 2):
            raise ValueError("invalid interruption position or frame count")
        row = inspect(b"".join(encode(frame) + b"\n" for frame in frames))
        if row["status"] == "complete":
            raise ValueError("unexpected complete turn in interruption selection")
        shown.append([i, *_record(row)])
        rows.append(dict(row, number=i + 1))
    return root, shown, hidden, rows


def follow(packets):
    """Verify a first selection and any successive updates, keeping no undisclosed frame."""
    from . import merkle
    view = None
    rows, selected = [], []
    for packet, pin in packets:
        root, shown, hidden, additions = _path(packet, pin, view.root[0] if view else 0)
        if view is None:
            view = merkle.Disclosure(root, [(shown, hidden)])
            if view.bounds([1])[0][0]:
                raise ValueError("missing interruption in initial selection")
        else:
            view.advance(root, 1, shown, hidden)
        rows.extend(additions)
        selected.extend(packet["selected"])
    if view is None:
        raise ValueError("missing interruption selection")
    # Check contradictions among visible signers and predecessors. Even a
    # complete match for this label leaves the omitted context unverified.
    gaps = _continuity(list(_links(rows)), [r["number"] - 1 for r in rows]) if rows else []
    root, positions, hidden = view.select(1, [])
    if positions != [i for i, _ in selected]:
        raise ValueError("missing receipt for a selected interruption")
    items = [dict(number=r["number"], signer=r["signer"], receiptSha256=r["receiptSha256"],
                  status=r["status"], reason=r["reason"], gap=gap) for r, gap in zip(rows, gaps, strict=True)]
    report = dict(schema=INTERRUPTIONS, rootSha256=_cut(root), total=root[0], withheld=root[0] - len(items),
                  interrupted=sum(r["status"] == "interrupted" for r in rows),
                  unconfirmed=sum(r["status"] == "unconfirmed" for r in rows), rows=items)
    return report, dict(schema=INTERRUPTIONS, root=root, since=0, selected=selected, hidden=hidden)


def _follow(args):
    if (args.receipts or args.share or args.pin or args.open or args.at is not None or args.prompt or args.survey
            or args.edit or args.combine
            or args.check or args.trace or args.save_journal or args.check_journal or args.html or args.since is not None):
        raise ValueError("use --follow with independent pins, --json, --expect or --interruptions only")
    report, packet = follow((bundle.read(Path(path)), pin) for path, pin in args.follow)
    pin = digest(encode(report))
    if args.expect is not None and args.expect != pin:
        raise ValueError("interruption report differs from the supplied pin")
    if args.interruptions:
        files.put(args.interruptions, encode(packet) + b"\n")
    if args.json:
        print(encode(report).decode())
    else:
        print(f"{report['interrupted']} interrupted · {report['unconfirmed']} without a signed close · "
              f"{report['withheld']} withheld of {report['total']} turns")
        for row in report["rows"]:
            print(f"  {row['number']} · {row['reason']} · local signer {row['signer']}")
        print("Adapter signatures cover disclosed frames only. Hidden labels, context and provider remain unverified.")
        print("Interruption root SHA-256", report["rootSha256"])
        print("Report SHA-256", pin)
    return 0


def _subsets(menu, edits):
    """The menu can omit proposed changes, never inject a new commitment."""
    if type(menu) is not list or not 1 <= len(menu) <= 4096:
        raise ValueError("supply 1 to 4096 subsets of the proposed turn numbers")
    proposals = []
    for group in menu:
        if (type(group) is not list or any(type(n) is not int or n not in edits for n in group)
                or group != sorted(set(group))):
            raise ValueError("each subset must list distinct proposed turn numbers in increasing order")
        proposals.append(_proposal({n: edits[n] for n in group}))
    return proposals


def _sweep_pin(result, expected):
    pin = digest(encode(result))
    if expected is not None and expected != pin:
        raise ValueError("prompt alternatives differ from the supplied sweep digest")
    return pin


def _show_sweep(result, pin, as_json):
    if as_json:
        print(encode(dict(result, sweepSha256=pin)).decode())
        return
    base = result["baseline"]
    print(f"Original selection · {base['recorded']}/{base['total']} replies supported · "
          f"{base['dependent']} dependent · {base['unknown']} unknown")
    if jobs := result.get("jobs"):
        summary = jobs["summary"]
        print(f"Original submissions · {summary['retained']}/{summary['total']} supported · "
              f"{summary['unsupported']} already unsupported · {summary['total'] - summary['linked']} unlinked · "
              f"{summary['sourceGaps']} source gaps · {summary['missingResults']} missing results")
        print("Job history SHA-256", jobs["historySha256"])
    for c in result["choices"]:
        numbers = targets(c["proposal"], base["total"])
        label = "edit " + ", ".join(map(str, numbers)) if numbers else "original"
        detail = f" · first request at {c['first']}" if c["first"] else ""
        if jobs:
            detail += f" · {c['lostJobs']} submissions lose context ({c['lostPasses']} passes)"
        print(f"{c['number']}. {label} · {c['recorded']} retained · {c['fresh']} fresh · "
              f"{c['dependent']} dependent · {c['unknown']} unknown{detail}")
    print("Local adapter observations only. No new requests were sent.")
    print("History SHA-256", result["historySha256"])
    print("Sweep SHA-256", pin)


def check_choice(sweep, number, report):
    """Compare a locally recomputed sweep with an ordinary replay on the same inputs."""
    if (type(number) is not int or not 1 <= number <= len(sweep["choices"])
            or sweep["historySha256"] != report["historySha256"]
            or ("jobs" in sweep) != ("jobs" in report)
            or "jobs" in sweep and sweep["jobs"]["historySha256"] != report["jobs"]["historySha256"]):
        raise ValueError("choice or historical inputs differ from the prompt sweep")
    actual = dict(number=number, proposal=report["proposal"])
    actual.update({k: report["summary"][k] for k in OUTCOMES})
    actual["first"] = next((r["number"] for r in report["rows"] if r["outcome"] == "fresh"), None)
    if jobs := report.get("jobs"):
        actual.update(lostJobs=jobs["summary"]["lost"], lostPasses=jobs["summary"]["lostPasses"])
    if encode(actual) != encode(sweep["choices"][number - 1]):
        raise ValueError("selected alternative differs from full replay")


def run(args, offline):
    sys.addaudithook(offline)
    if args.stream_sweep and (not args.sweep or args.select is not None or args.since is not None):
        raise ValueError("--stream-sweep needs --sweep without a selected alternative or --since")
    if args.sweep:
        if args.follow or args.stream_interruptions:
            raise ValueError("a prompt sweep needs a full turn selection")
        if args.select is None and (args.check or args.expect is not None or args.html or args.open or args.share
                                    or args.survey or args.trace or args.save_journal or args.check_journal
                                    or args.interruptions):
            raise ValueError("use --select to open a particular comparison from the sweep")
    elif args.select is not None or args.expect_sweep is not None:
        raise ValueError("--select and --expect-sweep require --sweep")
    if args.jobs and (args.follow or args.stream_interruptions):
        raise ValueError("job links need a full turn selection")
    if args.stream_interruptions:
        if (args.receipts or args.share or args.pin is not None or args.open or args.at is not None or args.prompt
                or args.survey or args.edit or args.combine or args.check or args.trace or args.save_journal
                or args.check_journal or args.html or args.since is not None or args.expect is not None
                or args.interruptions or args.json):
            raise ValueError("use --stream-interruptions alone")
        return stream_interruptions(sys.stdin.buffer, sys.stdout.buffer)
    if args.follow:
        return _follow(args)
    if args.since is not None and not args.interruptions:
        raise ValueError("--since needs --interruptions")
    if args.fork or args.example:
        if (args.receipts or args.at is not None or args.prompt
                or (args.share and not (args.combine or args.edit or args.sweep))):
            raise ValueError("a saved fork already selects its own receipt range and proposal")
        data, pin = (_example_bytes(), EXAMPLE) if args.example else (Path(args.fork[0]).read_bytes(), args.fork[1])
        others = ((Path(f).read_bytes(), key) for f, key in args.combine or ())
        selection, proposal = SignedTurns.open(data, pin, others, interruptions=bool(args.interruptions))
        del data
    else:
        if args.combine:
            raise ValueError("--combine needs --fork or --example")
        selection = SignedTurns((path.read_bytes() for path in args.receipts), interruptions=bool(args.interruptions))
        proposal = None
    if args.pin is not None and args.pin != selection.sha256:
        raise ValueError("turn selection differs from the supplied pin")

    if (args.at is None) != (args.prompt is None):
        raise ValueError("a prompt comparison requires --at and --prompt")
    if args.prompt and args.edit:
        raise ValueError("use --edit for each change instead of --at and --prompt")
    inputs = [(args.at, *args.prompt)] if args.prompt else args.edit or ()
    if inputs:
        additions = []
        positions = set()
        for number, text, opening in inputs:
            n = int(number)
            if n in positions:
                raise ValueError(f"repeated prompt edit at turn {n}")
            positions.add(n)
            additions.append(dict(at=n, prompt=block(selection.turn(n), "prompt", text, opening)))
        proposal = _merge(len(selection), proposal, additions)
    edits = targets(proposal, len(selection))

    openings = [(int(n), role, text, proof) for n, role, text, proof in args.open or ()]
    if args.sweep:
        alternatives = _subsets(json.loads(args.sweep.read_bytes()), edits)
        if args.stream_sweep:
            watch = selection.watch(alternatives, jobs=args.jobs)
            del selection
            return stream_sweep(watch, sys.stdin.buffer, sys.stdout.buffer, args.expect_sweep)
        if args.select is None:
            result = selection.sweep(alternatives, jobs=args.jobs)
            _show_sweep(result, _sweep_pin(result, args.expect_sweep), args.json)
            return 0
        report = selection.select(alternatives, args.select, expect_sweep=args.expect_sweep,
                                  jobs=args.jobs, openings=openings, survey=args.survey)
        proposal = report["proposal"]
        edits = targets(proposal, len(selection))
    else:
        report = selection.compare(proposal, openings, survey=args.survey, jobs=args.jobs)
    if args.trace or args.save_journal or args.check_journal:
        from . import turn_journal
        report["journal"], raw_journal = journal(report)
        if args.check_journal:
            turn_journal.verify(args.check_journal, raw_journal)
    pin = digest(encode(report))
    if args.expect is not None and args.expect != pin:
        raise ValueError("turn report differs from the supplied pin")
    if args.interruptions:
        packet = selection.interruptions(args.since or 0)
        files.put(args.interruptions, encode(packet) + b"\n")
        print("Interruption root SHA-256", _cut(packet["root"]), file=sys.stderr)
    if args.save_journal:
        files.put(args.save_journal, raw_journal)
    if args.share:
        raw = selection.share(proposal)
        files.put(args.share, raw)
        print("Private turn fork SHA-256", digest(raw), file=sys.stderr)
    if args.html:
        from . import turn_page
        files.put(args.html, turn_page.render(report, pin).encode())
    s = report["summary"]
    if args.json:
        print(encode(report).decode())
    else:
        if args.example:
            print("Example · eight stand-in client observations · no model calls")
        if type(proposal) is list:
            print("Proposed prompt changes at turns", ", ".join(map(str, edits)))
            print("The reviewer supplied these commitments. Adapter signatures cover only original turns.")
        elif proposal:
            print("The reviewer supplied the proposed commitment. Adapter signatures cover only original turns.")
        print(f"Local adapter signatures · {s['complete']}/{s['total']} complete · "
              f"{s['interrupted']} interrupted · {s['unconfirmed']} without a signed close")
        replies = "reply" if s["recorded"] == 1 else "replies"
        requests = "request" if s["fresh"] == 1 else "requests"
        print(f"{s['recorded']} {replies} retained · {s['fresh']} new {requests} · {s['dependent']} dependent · "
              f"{s['unknown']} unknown · {len(openings)} blocks checked")
        for row in report["rows"]:
            q = row["request"]
            why = f"blocked by turn {row['blockedBy']}" if row["blockedBy"] else row["reason"]
            print(f"  {row['number']} · {q['model']} · {q['effort']} · {row['outcome']}"
                  + (f" · {why}" if why else ""))
        if args.survey:
            print(f"Independent prompt changes · {report['survey']['supported']} original replies supported")
            for number, lost in enumerate(report["survey"]["lostReplies"], 1):
                if lost:
                    jobs = report.get("jobs")
                    detail = f" · {jobs['survey'][number - 1]['lost']} linked jobs" if jobs else ""
                    print(f"  Change turn {number} · lose {len(lost)} · replies", ", ".join(map(str, lost)) + detail)
                else:
                    message = ("signed reply lacks supporting context" if report["rows"][number - 1]["reply"]
                               else "no supported reply in the original receipt")
                    print(f"  Turn {number} · {message}")
        if jobs := report.get("jobs"):
            linked = jobs["summary"]
            print(f"Submitting turns · {linked['linked']}/{linked['total']} jobs linked · "
                  f"{linked['retained']} retained · {linked['lost']} lost ({linked['lostPasses']} historical passes)"
                  f" · {linked['unsupported']} already unsupported")
            print(f"Job history · {linked['sourceGaps']} source gaps · {linked['missingResults']} missing results")
            for reason, positions in jobs["unlinked"].items():
                print(f"  {len(positions)} unlinked · {reason}")
            for job in jobs["rows"]:
                if job["context"] == "lost":
                    print(f"  Job {job['job']} · {job['status'] or 'no result'} · submitted at turn {job['turn']}"
                          f" · context lost at turn {job['cause']}")
            print("These are local attribution claims. A lost reply cannot predict a different job result.")
            print("Job history SHA-256", jobs["historySha256"])
        if trace := report.get("journal"):
            changed = [n for n, (a, b) in enumerate(trace["receipts"], 1) if a != b]
            print("Changed decisions or requests · turns", ", ".join(map(str, changed)) or "none")
            print(f"Baseline journal · {trace['bytes']:,} bytes · {len(trace['requests'])} proposed requests · no dispatch")
            print("Journal head", trace["head"]["sha256"])
            print("Journal SHA-256", trace["sha256"])
        print("Signers report local CLI activity only. Provider, full context and omitted attempts remain unverified.")
        print("History SHA-256", selection.sha256)
        print("Report SHA-256", pin)
    if args.check and (jobs := report.get("jobs")):
        linked = jobs["summary"]
        if linked["sourceGaps"] or linked["missingResults"] or linked["retained"] != linked["total"]:
            return 1
    return int(args.check and s["recorded"] != s["total"])
