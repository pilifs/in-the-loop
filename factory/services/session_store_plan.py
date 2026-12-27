"""Independent expectations for a Q101 session store. No reader, writer or bucket access."""
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import re

from factory.services import session_events, session_journal
from factory.services.session_archive_store import Location, digest, encode


BLOCK = 1 << 20
MAX_BYTES = 64 << 20
MAX_OBJECTS = 8192


def require(ok):
    if not ok:
        raise ValueError("incomplete independent history")


@dataclass(frozen=True)
class Version:
    """An independent activity and its *new* rendered bytes. No resolver or pointer input."""
    cut: str
    request: str
    receipt: str
    delta: bytes = field(repr=False)
    parent: str | None = None  # request with the inherited prefix, when applicable


@dataclass(frozen=True)
class Pointer:
    request: str
    generation: int           # number of successful moves of this stream, not its source generation
    owner: int                # expected writer lease epoch


@dataclass(frozen=True)
class Protection:
    request: str
    classification: str
    old_closed: bool
    sessions_closed: bool


@dataclass(frozen=True)
class History:
    repo: str
    base: str
    revision: str
    commits: tuple[str, ...]
    cutoff: int
    event_head: str
    prefix: bytes = field(repr=False)
    location: Location
    versions: tuple[Version, ...]
    pointers: tuple[Pointer, ...]
    protection: tuple[Protection, ...]

    def pin(self):
        """Record outside the candidate and give to the verifier separately."""
        return digest(encode([self.repo, self.base, self.revision, self.commits, self.cutoff,
                              self.event_head, digest(self.prefix), asdict(self.location),
                              [(v.cut, v.request, v.receipt, v.parent, len(v.delta), digest(v.delta))
                               for v in self.versions], [asdict(p) for p in self.pointers], [asdict(p) for p in self.protection]]))


def subject(view, version, location, scope):
    request = view.events[version.request]
    require(request["kind"] == "CutEffectRequested")
    decision = request["data"]["decision"]
    grant = view.events[decision]["data"]
    target = grant["target"]
    require(grant["allow"] is True and target["cut"] == version.cut and location.matches(target)
            and target["purpose"] == "archive" and target["access"] == "ordinary"
            and target["encoding"] == "rendered" and target["receiptFormat"] == "v1"
            and request["data"]["descriptor"] == target["descriptor"])
    return dict(repo=view.repo, scope=scope, request=version.request, decision=decision, binding=grant["binding"],
                target=target, occurrence=view.cut(version.cut))


class Plan:
    """Compute every key and byte requirement before opening the observed inventory."""

    def __init__(self, history, pin):
        h = self.history = history
        require(h.versions and len(h.versions) <= session_events.LIMIT and type(h.cutoff) is int and h.cutoff > 0)
        require(type(h.location) is Location and h.event_head and h.revision in h.commits and h.base not in h.commits
                and len(set(h.commits)) == len(h.commits) and len(h.commits) <= MAX_OBJECTS
                and all(re.fullmatch("[0-9a-f]{40}", r) for r in (h.base, *h.commits)))
        require(sum(len(v.delta) for v in h.versions) <= MAX_BYTES and len(h.prefix) <= MAX_BYTES and h.pin() == pin)
        rows = json.loads(h.prefix)["events"]
        view = self.view = session_events.replay(h.repo, rows)
        require(session_journal.Prefix(h.event_head, len(view.events), view).export() == h.prefix)
        require(not view.gaps and not list(view.joins()) and
                view.observed == {stream: view.cut(cut)["observation"] for stream, cut in view.heads.items()})
        commits = set(h.commits)
        # joins() can only see paired attempts. Check both halves before reducing the
        # binding range to obligations, even if another attempt already bound a revision.
        for attempt, outcome in view.git.items():
            if view.events[outcome]["data"]["outcome"] != "refused":
                require(attempt in view.prepared)
        for attempt, preparation in view.prepared.items():
            if view.events[preparation]["data"]["revision"] in commits:
                require(attempt in view.git)
        require(commits <= view.bindings.keys())
        bound = {view.bindings[rev] for rev in commits}
        obligations = {p["cut"] for rev in commits for p in view.required(rev)["pins"]}
        require(obligations and obligations == {v.cut for v in h.versions})
        self.protection = {p.request: p for p in h.protection}
        require(len(self.protection) == len(h.protection) and self.protection.keys() == {v.request for v in h.versions})
        location = h.location
        self.scope = digest(encode([h.repo, location.destination, location.environment, location.generation,
                                    location.bucket, "ordinary"]))
        self.objects, self.subjects, self.links, self.parts = {}, {}, {}, {}
        self.inventory, self.hashes = {}, {}
        streams = set()
        for v in h.versions:
            s = subject(view, v, location, self.scope)
            require(s["binding"] in bound and v.request not in self.subjects and type(v.delta) is bytes)
            self.subjects[v.request] = s
            self._cut(v, s)
            if "revises" not in s["occurrence"]:
                streams.add(s["occurrence"]["stream"])

        # The independent schedule can include coalesced moves and omit historical backfills.
        for pointer in h.pointers:
            require(type(pointer.owner) is int and pointer.owner > 0
                    and type(pointer.generation) is int and pointer.generation > 0)
            cut = self.subjects[pointer.request]["occurrence"]
            require("revises" not in cut and cut["stream"] in streams)
            streams.remove(cut["stream"])
            key = self.key("current", [cut["stream"], "rendered"])
            self.objects[key] = dict(schema="session-current/v1", inventory=self.inventory[pointer.request],
                                     **asdict(pointer))
        require(not streams and len(self.objects) <= MAX_OBJECTS)
        self.hashes.clear()

    def key(self, kind, name):
        return kind + "-" + digest(encode([self.scope, name]))

    def _cut(self, version, s):
        """Hash the ordered source independently of physical deduplication, including each inherited byte."""
        parent, req = version.parent, version.request
        occurrence = s["occurrence"]
        running, start, prior = sha256(), 0, None
        if parent is not None:
            old = self.subjects[parent]["occurrence"]
            require(occurrence.get("previous") == old["cut"] and "revises" not in occurrence and
                    all(old[k] == occurrence[k] for k in
                        ("session", "stream", "generation", "normalizer", "redaction", "decisions")))
            running, start = self.hashes[parent].copy(), old["length"]
            prior = dict(request=parent, inventory=self.inventory[parent])
        delta, parts = version.delta, []
        for pos in range(0, len(delta), BLOCK):
            block = delta[pos:pos + BLOCK]
            running.update(block)
            sha = digest(block)
            parts.append(dict(offset=start + pos, bytes=len(block), sha256=sha))
            # A key in this physical scope has exactly one value, regardless of who uses it.
            name = self.key("parts", sha)
            require(self.objects.setdefault(name, block) == block)
        require((running.hexdigest(), start + len(delta)) == (occurrence["digest"], occurrence["length"]))
        raw = encode(dict(schema="session-archive-cut/v1", **s, parent=prior, start=start, parts=parts))
        require(len(raw) <= 256 << 10)
        self.hashes[req], self.inventory[req] = running, digest(raw)
        descriptor = self.key("cuts", s["target"]["descriptor"])
        receipt = self.key("receipts", req)
        self.objects[descriptor] = raw
        self.objects[receipt] = encode(dict(schema="session-archive-receipt/v1", **s, inventory=digest(raw), bytes=len(raw)))
        self.parts[req] = tuple(self.key("parts", p["sha256"]) for p in parts)
        self.links[req] = descriptor, receipt
