"""Sticky, repository-scoped release policy. The ordinary writer remains the private authority."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone, date
from functools import lru_cache
import fcntl
import json
from pathlib import Path
import re

from factory.landing.commit_writer import Authority, Ledger
from factory.base import person
from factory.base.refs import LINE, PREFIX, WriterError, encoded, full_sha, key, path_scope
from git_objects import jj_git_directory
from .vault import Renderer, manifest, verify

PUBLIC = PREFIX + "public"
POLICY = "itl-disclosure/1"
_STATE = "disclosure-v1"
_CUSTODY = ContextVar("private_disclosure_renderer", default=None)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@lru_cache(maxsize=16)
def _packed(path, identity):
    with path.open("rb") as f:
        return any(line.endswith(b" " + PUBLIC.encode() + b"\n") for line in f)


def _repository(root):
    root = Path(root).absolute()
    return next((p for p in (root, *root.parents) if (p / ".git").exists() or (p / ".jj").exists()), root)


def protected(root):
    if root is None:
        return False
    root = _repository(root)
    folder = root / ".git"
    if folder.is_file():
        folder = root / folder.read_text().strip().removeprefix("gitdir: ")
        if (folder / "commondir").is_file():
            folder = folder / (folder / "commondir").read_text().strip()
    elif not folder.is_dir():
        folder = jj_git_directory(root)
        if not folder:
            return False
    # The private directory survives a pause. The ref survives bundle restore and ledger loss.
    if (folder / "itl-writer-v1/disclosure").exists() or (folder / PUBLIC).exists():
        return True
    packed = folder / "packed-refs"
    if not packed.is_file():
        return False
    st = packed.stat()
    return _packed(packed, (st.st_ino, st.st_ctime_ns, st.st_size))


def installed(ledger):
    return ledger.db.execute("SELECT 1 FROM progress WHERE name=?", (_STATE,)).fetchone() is not None


def current(root):
    return Guard(Authority(_repository(root))) if protected(root) else None


def isolated_destination(authority, remote):
    urls = authority.call("remote", "get-url", "--all", remote).decode().splitlines()
    writes = authority.call("remote", "get-url", "--push", "--all", remote).decode().splitlines()
    if (len(urls) != 1 or urls != writes or not Path(urls[0]).is_absolute()
            or not Path(urls[0]).is_dir()):
        raise WriterError("disclosure rehearsal requires matching isolated local destinations")
    return Path(urls[0]).resolve()


@contextmanager
def rehearsal(authority, boundary, *, renderer=None):
    """No production activation switch. The rehearsal must have only local destinations."""
    for remote in authority.call("remote").decode().splitlines():
        isolated_destination(authority, remote)
        if remote == "origin":
            advertised = authority.call("ls-remote", remote, "refs/heads/develop").split()
            if not advertised or advertised[0].decode() != boundary:
                raise WriterError("start at the verified public boundary")
    if not authority.ancestor(full_sha(boundary), authority.ref(LINE)):
        raise WriterError("public baseline outside the admitted line")
    renderer = renderer or Renderer()
    guard = Guard(authority)
    if protected(authority.root):
        raise WriterError("this repository is already protected")
    guard.directory.mkdir(mode=0o700)
    with authority.ledger() as ledger:
        ledger.db.executescript("""
            CREATE INDEX disclosure_by_case ON events(json_extract(payload,'$.aggregate')) WHERE kind='DisclosureAnswered';
            CREATE TABLE disclosure_units(id TEXT PRIMARY KEY, scope TEXT UNIQUE, body TEXT NOT NULL);
            CREATE TABLE disclosure_concerns(id TEXT PRIMARY KEY);
            CREATE TABLE disclosure_history(seq INTEGER PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE disclosure_receipts(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        """)
        with ledger.transaction():
            guard.save(ledger, dict(policy=POLICY, verifier=renderer.verifier, generation=1, projected=1,
                                    enabled=True, boundary=boundary, commit=boundary, source=boundary,
                                    baseline=boundary, paths={}, selected=[], publishedAt=now()))
    with authority.lock():
        authority.transaction([f"create {PUBLIC} {boundary}"])
    with guard.custody(renderer):
        yield guard


def dispositions(units):
    """Resolve dependencies and jointly owned files as a closed set. Missing inputs cannot clear."""
    ready = set()
    remaining = {u for u, item in units.items() if item["state"] == "clear"}
    while eligible := {u for u in remaining if set(units[u]["dependencies"]) <= ready}:
        ready |= eligible
        remaining -= eligible
    by_path = {}
    for u, item in units.items():
        for path in item["outputs"]:
            by_path.setdefault(path, set()).add(u)
    while True:
        # A unit is indivisible. A separate clean package can release beside a held transcript.
        mixed = {u for members in by_path.values()
                 if members - ready for u in members}
        blocked = mixed | {u for u in ready if set(units[u]["dependencies"]) - ready}
        if not ready.intersection(blocked):
            return ready
        ready -= blocked


class Guard:
    def __init__(self, authority):
        self.authority = authority
        self.directory = authority.directory / "disclosure"
        self.packages = self.directory / "sealed"

    @contextmanager
    def custody(self, renderer):
        with self.authority.ledger() as ledger:
            if self.state(ledger)["verifier"] != renderer.verifier:
                raise WriterError("unrecognized release component")
        token = _CUSTODY.set((self.directory.resolve(), renderer))
        try:
            yield self
        finally:
            _CUSTODY.reset(token)

    def renderer(self):
        custody = _CUSTODY.get()
        if not custody or custody[0] != self.directory.resolve():
            raise WriterError("private release component unavailable")
        return custody[1]

    @contextmanager
    def fence(self):
        # Independent of admission, checkout and queue locks. Serialize decisions against final visibility.
        with (self.directory / "release.lock").open("ab") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            yield

    @staticmethod
    def state(ledger):
        row = ledger.db.execute("SELECT value FROM progress WHERE name=?", (_STATE,)).fetchone()
        if not row or (doc := json.loads(row[0])).get("policy") != POLICY:
            raise WriterError("missing or incompatible disclosure state. Detail output is paused")
        return doc

    @staticmethod
    def save(ledger, state):
        ledger.db.execute("INSERT OR REPLACE INTO progress VALUES (?,?)", (_STATE, encoded(state)))

    @staticmethod
    def units(ledger):
        return {u: json.loads(b) for u, b in ledger.db.execute("SELECT id,body FROM disclosure_units")}

    def changed(self, ledger, state, action, *, unit=None, reason="", follow_up=None):
        state["generation"] += 1
        self.save(ledger, state)
        fact = dict(generation=state["generation"], action=action, unit=unit, at=now(),
                    reason=reason, followUp=follow_up)
        if unit:
            original = ledger.db.execute("SELECT body FROM disclosure_units WHERE id=?", (unit,)).fetchone()
            fact["decision"] = json.loads(original[0]) if original else None
        ledger.db.execute("INSERT INTO disclosure_history(body) VALUES (?)", (encoded(fact),))
        ledger.fact(self.authority.baseline()["repository"], "DisclosureChanged", "public",
                    key(fact), {"generation": state["generation"]}, ["public-projection"])

    def view(self, *, readonly=False):
        with (Ledger(self.authority.directory / "events.sqlite", readonly=True) if readonly else self.authority.ledger()) as ledger:
            state = self.state(ledger)
        fresh = state["projected"] == state["generation"] and state["source"] == self.authority.ref(LINE)
        return {**{k: state[k] for k in ("commit", "boundary", "generation", "publishedAt", "paths")},
                "active": bool(fresh and state["enabled"] and self.authority.mode()["mode"] == "active"
                               and self.authority.ref(PUBLIC) == state["commit"])}

    def concern(self, scope, reason, *, withdrawn=False, cause=None):
        """Fence an existing representation immediately, even before the assessment consumer wakes."""
        with self.fence(), self.authority.ledger() as ledger, ledger.transaction():
            state = self.state(ledger)
            identity = key([scope, reason, withdrawn, cause])
            if ledger.db.execute("SELECT 1 FROM disclosure_concerns WHERE id=?", (identity,)).fetchone():
                return
            ledger.db.execute("INSERT INTO disclosure_concerns VALUES (?)", (identity,))
            concerns = state.setdefault("concerns", {})
            if not concerns.get(scope, {}).get("withdrawn"):
                concerns[scope] = dict(reason=reason, withdrawn=withdrawn)
            row = ledger.db.execute("SELECT body FROM disclosure_units WHERE scope=?", (scope,)).fetchone()
            item = json.loads(row[0]) if row else {}
            if item and item["state"] != "withdrawn":
                item.update(latched=True, state="withdrawn" if withdrawn else "held", reason=reason, closed=False)
                self.store(ledger, item)
            self.changed(ledger, state, "withdraw" if withdrawn else "hold", unit=item.get("unit"), reason=reason)

    def independent_source(self, submission, *, producer, pin, approved, answer, reason):
        """Bind an independent producer's exact source selection to its actual writer receipt."""
        receipt = self.authority.receipt(submission)
        if not receipt or not producer or receipt["producer"] != producer or receipt["after"] != full_sha(pin):
            raise WriterError("source selection needs the admitted producer and pin")
        evidence = receipt["evidence"]
        if (receipt["phase"] or evidence.get("integrity", {}).get("status") != "passed"
                or not approved or not reason.strip() or answer not in ("clear", "doubt", "pending")):
            raise WriterError("independent source requires a checked, separately assessed submission")
        names = path_scope(approved)
        if not set(names) <= set(evidence["changedPaths"]) or any(
                name.startswith(("verification/", "llm-dlc/traces/", "llm-dlc/loops/", "llm-dlc/loop-summaries/"))
                or Path(name).suffix not in (".md", ".txt", ".py", ".sh", ".rs", ".java", ".ts") for name in names):
            raise WriterError("selection includes non-source or unowned outputs")
        contents = {p: self.authority.call("cat-file", "blob", pin + ":" + p) for p in names}
        if manifest(contents) != approved:
            raise WriterError("the reviewed source differs from the admitted blobs")
        return self.register("source/" + key(names), producer="source", pin=pin, kind="source",
                             inputs={"receipt": key(receipt)}, outputs=contents,
                             contributors=[producer], answers={producer: answer}, reason=reason)

    def register(self, scope, *, producer, pin, inputs, outputs, contributors, answers,
                 dependencies=(), reason="", occurred_at=None, kind="evidence"):
        full_sha(pin)
        path_scope(outputs)
        if not scope or not outputs or not all(isinstance(v, bytes) for v in outputs.values()):
            raise WriterError("a disclosure unit needs a scope and exact output bytes")
        expected = sorted(set(contributors))
        known = {"writer_reviews": "evidence", "source": "source", "trace": "trace",
                 "writer_commit": "commit", "aggregate": "facts"}
        closed = bool(known.get(producer) == kind and expected and all(expected) and inputs
                      and all(isinstance(v, str) and re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", v)
                              for v in inputs.values())
                      and set(answers) == set(expected)
                      and all(a in ("clear", "doubt", "conflict") for a in answers.values()))
        doubtful = any(a in ("doubt", "conflict") for a in answers.values())
        descriptor = dict(scope=scope, producer=producer, kind=kind, inputs=inputs, outputs=manifest(outputs),
                          contributors=expected, dependencies=sorted(set(dependencies)), policy=POLICY)
        # An unrelated advance of the private line does not change the identity of exact inputs.
        unit = key(descriptor)
        sealed = False
        try:
            self.renderer().seal(self.packages, unit, outputs)
            sealed = True
        except (WriterError, OSError):
            reason = "Evidence needs private sealing or repair"
        with self.fence(), self.authority.ledger() as ledger, ledger.transaction():
            state = self.state(ledger)
            row = ledger.db.execute("SELECT body FROM disclosure_units WHERE scope=?", (scope,)).fetchone()
            old = json.loads(row[0]) if row else {}
            same = old.get("unit") == unit
            if same and old["answers"] == answers and old["sealed"] == sealed and old["closed"] == closed:
                return unit
            concern = state.get("concerns", {}).get(scope)
            if concern:
                reason = concern["reason"]
            latched = bool(concern or old.get("latched") or doubtful)
            prohibited = (concern and concern["withdrawn"]) or old.get("state") == "withdrawn"
            if prohibited or "withdrawn" in answers.values():
                status = "withdrawn"
            elif latched:
                status = "held"
            else:
                status = "clear" if closed and sealed else "pending"
            entry = dict(**descriptor, unit=unit, pin=pin, state=status, answers=answers, closed=closed,
                         sealed=sealed, latched=latched, reason=old["reason"] if old.get("latched") else reason,
                         occurredAt=old["occurredAt"] if same else occurred_at or now(),
                         priorExposure=old.get("priorExposure", False))
            self.store(ledger, entry)
            self.changed(ledger, state, "assess", unit=unit, reason=reason)
        return unit

    @staticmethod
    def store(ledger, item):
        ledger.db.execute("INSERT OR REPLACE INTO disclosure_units VALUES (?,?,?)",
                          (item["unit"], item["scope"], encoded(item)))

    def worklist(self):
        with self.authority.ledger() as ledger:
            state = self.state(ledger)
            units = self.units(ledger)
        missing = state.get("missing", {})
        ready = dispositions({u: {**i, "state": "pending"} if u in missing else i for u, i in units.items()})
        rows = []
        for u, item in units.items():
            status = "pending" if item["state"] == "clear" and u not in ready else item["state"]
            action = {"pending": "await inputs, custody or dependent decisions", "held": "person preview",
                      "withdrawn": "verify withdrawal", "clear": "deliver"}[status]
            rows.append({**item, "reason": missing.get(u, item["reason"]), "paths": sorted(item["outputs"]), "state": status, "nextAction": action,
                         "generation": state["generation"], "followUp": item.get("followUp"),
                         "reviewDue": bool(item.get("followUp") and item["followUp"] <= now()[:10]),
                         "dependents": [k for k, v in units.items() if u in v["dependencies"]]})
        return rows

    def outstanding(self):
        """Files outside any independently reviewed package are accounted for privately by revision."""
        with self.authority.ledger() as ledger:
            state = self.state(ledger)
            scopes = {item["scope"] for item in self.units(ledger).values()}
        return {"source": state["source"], "unassigned": state.get("unassigned", []),
                "concernsBeforeQualification": [s for s in state.get("concerns", {}) if s not in scopes]}

    def history(self):
        with self.authority.ledger() as ledger:
            return [json.loads(row[0]) for row in ledger.db.execute("SELECT body FROM disclosure_history ORDER BY seq")]

    def inspect(self, unit):
        if not person.at_terminal():
            raise WriterError("preview requires a person at the terminal")
        with self.authority.ledger() as ledger:
            item = self.units(ledger)[unit]
        return self.open(item)

    def open(self, item):
        contents = self.renderer().open(self.packages, item["unit"])
        if manifest(contents) != item["outputs"]:
            raise WriterError("sealed package differs from the approved output manifest")
        return contents

    def decide(self, unit, action, *, generation, reason, follow_up=None):
        if not person.at_terminal():
            raise WriterError("disclosure actions require a person at the terminal")
        if not reason.strip() or action not in ("release", "keep", "coordinate", "withdraw", "hold"):
            raise WriterError("select an exact action and provide a private reason")
        if follow_up:
            date.fromisoformat(follow_up)
        with self.fence(), self.authority.ledger() as ledger, ledger.transaction():
            state = self.state(ledger)
            units = self.units(ledger)
            if generation != state["generation"] or unit not in units:
                raise WriterError("stale disclosure preview")
            item = units[unit]
            if item["state"] == "withdrawn":
                raise WriterError("a withdrawal cannot be reversed by disclosure clearance")
            if action == "release":
                if not item["sealed"] or not item["closed"]:
                    raise WriterError("a person cannot replace missing qualification or custody")
                state.get("concerns", {}).pop(item["scope"], None)
                item.update(state="clear", latched=False)
            else:
                item.update(state="withdrawn" if action == "withdraw" else "held", latched=True)
            item.update(reason=reason, followUp=follow_up)
            self.store(ledger, item)
            self.changed(ledger, state, action, unit=unit, reason=reason, follow_up=follow_up)

    def pause(self):
        with self.fence(), self.authority.ledger() as ledger, ledger.transaction():
            state = self.state(ledger)
            state["enabled"] = False
            self.changed(ledger, state, "pause")

    def project(self):
        from .projection import project
        return project(self)

    def authorize(self, destination, outputs, *, generation, commit):
        with self.authority.ledger() as ledger:
            state = self.state(ledger)
        if not destination.startswith(("viewer/", "snapshot/", "git/", "trace/")) or not outputs:
            raise WriterError("unsupported public destination")
        if (state["commit"], state["generation"], state["projected"]) != (commit, generation, generation):
            raise WriterError("stale disclosure selection")
        if not self.view()["active"]:
            raise WriterError("disclosure paused")
        body = dict(schema="itl-release/1", policy=POLICY, destination=destination, commit=commit,
                    generation=generation, dependencies=key(state["selected"]), outputs=manifest(outputs),
                    writer=self.authority.mode()["generation"])
        return {"body": body, "signature": self.renderer().sign(body)}

    def egress(self, authorization, destination, outputs, deliver, *, on_success=None):
        body = authorization["body"]
        with self.fence(), self.authority.ledger() as ledger:
            state = self.state(ledger)
            verify(state["verifier"], body, authorization["signature"])
            if (body.get("schema") != "itl-release/1" or body["policy"] != POLICY
                    or body["destination"] != destination or body["outputs"] != manifest(outputs)
                    or body["generation"] != state["generation"] or body["commit"] != state["commit"]
                    or body["dependencies"] != key(state["selected"]) or not self.view()["active"]
                    or body["writer"] != self.authority.mode()["generation"]):
                raise WriterError("stale or mismatched disclosure authorization")
            delivery = key(body)
            if ledger.db.execute("SELECT 1 FROM disclosure_receipts WHERE id=?", (delivery,)).fetchone():
                return None
            result = deliver()
            receipt = {**authorization, "deliveredAt": now()}
            with ledger.transaction():
                ledger.db.execute("INSERT INTO disclosure_receipts VALUES (?,?)", (delivery, encoded(receipt)))
                # A projection is private until a real delivery. Count exposure conservatively by destination.
                for u, item in self.units(ledger).items():
                    if u in state["selected"] and not item["priorExposure"] and (
                            (item["kind"] == "trace") == destination.startswith("trace/")):
                        self.store(ledger, {**item, "priorExposure": True})
                ledger.fact(self.authority.baseline()["repository"], "DisclosureDelivered", "public",
                            delivery, {"generation": state["generation"], "receipt": delivery})
                if on_success:
                    on_success(ledger, state)
            return result
