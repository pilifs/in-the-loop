"""Two disconnected release origins. All names, bytes, principals and responses are invented."""
from base64 import b64decode, b64encode
from collections import Counter
from dataclasses import dataclass
import gzip
import json
from io import BytesIO
import re
import shutil
import subprocess

from factory import ROOT
from factory.base import layout
from factory.landing.session_stores import check_store
from factory.services.session_history import digest, encode

# A small copy of this checkout may lack it. Only a call needs it.
WORKER = next((path for place in layout.places("factory/session_release_worker.mjs") if (path := ROOT / place).is_file()), ROOT / "factory/session_release_worker.mjs")
ORIGINS = ("legacy", "replacement")
KEY = re.compile(r"raw-traces/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/[0-9a-f]{64}\.jsonl\.gz")


class Blocked(ValueError):
    """The caller must resolve the evidence before proceeding."""


class Interrupted(Exception):
    """The stand-in applied an effect and lost the answer."""


def check(ok, why):
    if not ok:
        raise Blocked(why)


def pieces(data):
    """One deterministic gzip member per completed record. Joining members needs no recompression."""
    check(type(data) is bytes and data.endswith(b"\n") and len(data) <= 16 << 20, "incomplete prefix")
    return tuple(gzip.compress(line, mtime=0) for line in data.splitlines(keepends=True))


def pack(data):
    return b"".join(pieces(data))


@dataclass(frozen=True)
class Object:
    key: str
    sha256: str
    size: int
    encoded: str
    compressed: int

    def approval(self):
        return dict(sha256=self.sha256, bytes=self.size, encodedSha256=self.encoded, encodedBytes=self.compressed)

    def verify(self, body):
        check(type(body) is bytes and len(body) == self.compressed and digest(body) == self.encoded,
              "wrong encoded representation")
        data = gzip.decompress(body)
        check(len(data) == self.size and digest(data) == self.sha256, "wrong decoded prefix")


def approved(sid, data):
    sha, body = digest(data), pack(data)
    key = f"raw-traces/{sid}/{sha}.jsonl.gz"
    check(KEY.fullmatch(key), "invalid historical address")
    return Object(key, sha, len(data), digest(body), len(body))


def worker(request=None):
    """No endpoint or inherited credentials. The bridge only understands its in-memory bindings."""
    node = shutil.which("node")
    check(node, "node unavailable")
    args = [node, str(WORKER)]
    if request is None:
        args.append("--exercise")
    reply = subprocess.run(args, input=b"" if request is None else encode(request), capture_output=True,
                           cwd=WORKER.parent, env={"LANG": "C"}, timeout=8)
    check(not reply.returncode, "worker refused rehearsal")
    return json.loads(reply.stdout)


class _Origin:
    def __init__(self, name):
        self.name = name
        self.reader, self.writer = object(), object()
        self.objects, self.parts, self.receipts = {}, {}, {}
        self.work = Counter()

    def get(self, reader, key):
        check(reader is self.reader, "wrong read destination")
        self.work["directReads"] += 1
        if key not in self.objects:
            return None
        blocks = self.objects[key]
        check(all(p in self.parts and (self.name == "legacy" or digest(self.parts[p]) == p)
                  for p in blocks), "corrupt release part")
        data = b"".join(self.parts[p] for p in blocks)
        self.work["assembledBytes"] += len(data)
        return data

    def put(self, writer, item, data, generation, final):
        check(writer is self.writer, "wrong write destination")
        parts = pieces(data)
        body = b"".join(parts)
        item.verify(body)
        if self.name == "legacy":
            parts = (body,)
        final()
        check(item.key not in self.objects, "conflicting object")
        for part in parts:
            key = item.key if self.name == "legacy" else digest(part)
            if key in self.parts:
                check(self.parts[key] == part, "conflicting part")
            else:
                self.parts[key] = part
                self.work["putBytes"] += len(part)
                self.work["putParts"] += 1
        self.objects[item.key] = (item.key,) if self.name == "legacy" else tuple(map(digest, parts))
        self.receipts[item.key] = dict(key=item.key, bytes=len(body), sha256=digest(body),
                                       store=self.name, source="origin", generation=generation,
                                       access="public", encoding="gzip")

    def delete(self, writer, key):
        check(writer is self.writer, "wrong removal destination")
        removed = self.objects.pop(key, ())
        self.receipts.pop(key, None)
        retained = {part for parts in self.objects.values() for part in parts}
        for part in set(removed) - retained:
            self.parts.pop(part, None)


class Delivery:
    """Single-owner disposable service. A generation change always needs a new served check."""

    def __init__(self, selected, generation):
        self.origins = {name: _Origin(name) for name in ORIGINS}
        self.route(selected, generation)
        self.attempts, self.direct, self.served = set(), set(), set()
        self.denied, self.pending, self.effects = {}, set(), []
        self.fail = set()

    def route(self, selected, generation):
        self.selected = None
        check(selected in ORIGINS and type(generation) is int and generation > getattr(self, "generation", 0),
              "unknown or stale serving generation")
        self.selected, self.generation = selected, generation

    def _live(self, route, item, permit):
        check(route == (self.selected, self.generation) and item.key not in self.denied, "route or denial changed")
        permit()
        check(route == (self.selected, self.generation) and item.key not in self.denied, "late fence")

    def transfer(self, origin, item, data, permit):
        check(origin in self.origins, "unknown release store")
        route = self.selected, self.generation
        target = origin, route[1], item
        store = self.origins[origin]
        final = lambda: self._live(route, item, permit)
        final()
        found = store.get(store.reader, item.key)
        if found is None:
            # Even after a lost reply, consult the exact origin before deciding to repeat a PUT.
            self.attempts.add(target)
            self.effects.append(("attempt", origin, item.key))
            store.put(store.writer, item, data, route[1], final)
            if "put" in self.fail:
                self.fail.remove("put")
                raise Interrupted("put")
            found = store.get(store.reader, item.key)
        item.verify(found)
        final()
        self.direct.add(target)

    def reconcile(self, name, members, data):
        """Q99 sees complete served addresses. Check the underlying shared parts separately."""
        origin = self.origins[name]
        allowed, items, blocks = {}, [], {}
        pin = dict(store=name, cutoff=self.generation)
        for member in members:
            obj = member.item
            parts = pieces(data[member.name])
            blocks[obj.key] = (obj.key,) if name == "legacy" else tuple(map(digest, parts))
            row = dict(occurrence=member.name, stream=member.session, generation=self.generation,
                       cutId=member.cut, sha256=obj.sha256, bytes=obj.size, access="public")
            allowed[member.name] = row
            expected = dict(key=obj.key, bytes=obj.compressed, sha256=obj.encoded)
            items.append(dict(row, encoding="gzip", parts=[expected]))
        check(origin.objects == blocks and origin.parts.keys() == {p for refs in blocks.values() for p in refs}
              and origin.receipts.keys() == blocks.keys(), "origin inventory mismatch")
        files = {str(n): key for n, key in enumerate(origin.objects)}
        listed = []
        for file, key in files.items():
            body = origin.get(origin.reader, key)
            listed.append(dict(key=key, bytes=len(body), sha256=digest(body), file=file, receipt=origin.receipts[key]))
        page = dict(page=1, last=True, snapshot="fixed", objects=listed)
        final = dict(snapshot="fixed", through=self.generation, objects=len(listed))
        listing = dict(pin, source="origin", snapshot="fixed", pages=[page], reconciled=final)
        issues = []
        result = check_store(name, self.generation, allowed, dict(pin, items=items), listing,
                             lambda file: BytesIO(origin.get(origin.reader, files[file])), issues.append)
        check(not issues and result["verified"] == len(allowed), "release parity gap")
        return result

    def _fetch(self, selected, generation, keys, approvals, queries):
        payload = {}
        for key in keys:
            origin = self.origins[selected]
            if key in approvals and key not in self.denied:
                body = origin.get(origin.reader, key)
                if body is not None:
                    payload[key] = b64encode(body).decode()
        document = dict(selected=selected, generation=generation,
                        origins={name: payload if selected == name else {} for name in ORIGINS},
                        approved=approvals, denied=sorted(self.denied),
                        requests=[dict(key=key, method=method, query=query)
                                  for key in keys for method, query in queries])
        result = worker(document)
        origin = self.origins[selected]
        origin.work.update(workerReads=result["reads"], hits=result["hits"])
        return result["responses"]

    def verify(self, items, permit):
        route = self.selected, self.generation
        approved = {item.key: item.approval() for item in items}
        for item in items:
            self._live(route, item, permit)
            check((*route, item) in self.direct, "missing direct check")
        methods = (("HEAD", ""), ("GET", ""), ("GET", "?alias=1"))
        answers = self._fetch(*route, list(approved), approved, methods)
        by_key = {item.key: item for item in items}
        for (key, method), answer in zip(((k, m) for k in approved for m, _ in methods), answers, strict=True):
            item = by_key[key]
            check(answer["status"] == 200 and answer["digest"] == item.sha256, "served read failed")
            if method == "HEAD":
                check(answer["body"] == "", "unexpected HEAD body")
            else:
                item.verify(b64decode(answer["body"], validate=True))
        for item in items:
            self._live(route, item, permit)
        self.served.update((*route, item) for item in items)

    def fence(self, keys, reason):
        check(reason in ("withdrawn", "unpublished"), "unknown denial")
        for key in sorted(keys):
            check(KEY.fullmatch(key), "invalid denial key")
            if self.denied.get(key) != "withdrawn":
                self.denied[key] = reason
            self.pending.add(key)
            self.effects.append(("deny", reason, key))

    def cleanup(self):
        """A failed deletion, purge or readback leaves all affected names fenced for retry."""
        keys = sorted(self.pending)
        if not keys:
            return
        for name, origin in self.origins.items():
            for key in keys:
                if "delete" in self.fail:
                    raise Interrupted("delete")
                origin.delete(origin.writer, key)
                self.effects.append(("delete", name, key))
                check(origin.get(origin.reader, key) is None, "object still present")
            if "purge" in self.fail:
                raise Interrupted("purge")
            # The bridge's cache is disposable per invocation. Its exercise also crosses an in-flight fill.
            self.effects.extend(("purge", name, key) for key in keys)
            answers = self._fetch(name, self.generation, keys, {}, (("HEAD", ""), ("GET", ""), ("GET", "?alias=1")))
            check(len(answers) == 3 * len(keys) and all(a["status"] == 404 for a in answers), "absence unverified")
            self.effects.extend(("absent", name, key) for key in keys)
        self.pending.difference_update(keys)
