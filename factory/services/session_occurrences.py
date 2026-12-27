"""Protected occurrence evidence for the disposable session producer. No registration or grants.

An occurrence belongs to a repository. A parent belongs to a membership edge.
Keep the original writer attempt and the accepted journal attempt distinct.
"""
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import sqlite3

from factory.base.refs import JOURNAL, LINE, WriterError, key
from factory.landing import session_inventory
from factory.services import session_events as events, session_history as history, session_commits
from factory.services.session_history import Incomplete, digest, encode, require

FORM = 1


@contextmanager
def _checked():
    try:
        yield
    except (events.Invalid, WriterError, OSError, sqlite3.Error, *history.INVALID):
        raise Incomplete("incomplete protected evidence") from None


@dataclass(repr=False)
class Population:
    """Independent observations taken at capture and preparation, before writer settlement.

    Retain this privately with the audit owner. Do not reconstruct it from a candidate's
    trailers, its retained list or the current session heads.
    """
    sources: dict = field(default_factory=dict)
    selected: dict = field(default_factory=dict)
    originals: dict = field(default_factory=dict)
    custody: dict = field(default_factory=dict)
    revisions: dict = field(default_factory=dict)
    attempts: dict = field(default_factory=dict)
    excluded: tuple = ()

    def original(self, name, session, role, body):
        original = dict(session=session, role=role, digest=digest(body), size=len(body))
        self.originals[name] = original
        self.custody[key([name, original["digest"]])] = dict(name=name, **original)

    def observe(self, frozen, client, body, descriptor):
        seal = frozen.seal
        require(0 < seal.boundary <= len(body) and frozen.role in ("main", "child"), "incomplete input")
        self.original(frozen.name, frozen.session, frozen.role, body)
        # An incomplete append can change the original without advancing the seal.
        # Keep the producing version and pin the complete part independently.
        item = dict(name=frozen.name, session=frozen.session, role=frozen.role, client=client,
                    seal=key(vars(seal)), descriptor=descriptor, boundary=seal.boundary,
                    prefix=digest(body[:seal.boundary]))
        source = self.sources.setdefault(seal.cut, dict(self.originals[frozen.name], **item))
        require(all(source[k] == v for k, v in item.items()), "changed complete input")
        self.selected[frozen.name] = seal.cut

    def prepare(self, book, request, members):
        """MEMBERS is the expected list of (cut, parent or None) pairs, including carried ones."""
        revision, attempt = request["candidate"], request["attempt"]
        detail = book.details(revision)
        expected = sorted([cut, parent] for cut, parent in members)
        require(len({tuple(pair) for pair in expected}) == len(expected) > 0)
        require(all(cut in self.sources and (not parent or parent in self.sources) for cut, parent in expected))
        row = dict(identity=key(detail), members=expected)
        require(self.revisions.setdefault(revision, row) == row)
        # A superseded local preparation never reached the writer. Record the
        # two identifiers alone and require proof of that absence at freeze.
        unregistered = request.keys() == {"candidate", "attempt"}
        claim = dict(revision=revision, request=None if unregistered else key(request))
        require(self.attempts.setdefault(attempt, claim) == claim)


@dataclass(frozen=True, repr=False)
class Pin:
    """Outside the copy. A decision or source change must invalidate this selection."""
    repo: str
    revision: str
    head: str
    seq: int
    prefix: str
    writer: str
    policy: str
    population: str
    decisions: str
    supplement: str
    custody: str
    form: int = FORM

    def check(self, current):
        try:
            selected = current()
        except Incomplete:
            raise
        except Exception:
            raise Incomplete("unavailable") from None
        require(type(selected) is Pin and selected == self, "stale")


def _membership(detail):
    result = []
    for role, pins in (("primary", detail["pins"]), ("retained", detail["retained"])):
        for pin in pins:
            result.append(dict(cut=pin["cut"], parent=pin.get("childOf"), role=role))
    return result


def _sources(owner, expected, view):
    """Reconcile private originals independently from the rendered cuts and release flags."""
    db = owner.db
    require(set(expected.excluded) == owner.providers.excluded, "unmatched exclusions")
    inputs = {r["name"]: r for r in db.execute("SELECT * FROM inputs")}
    require(inputs.keys() == expected.originals.keys(), "missing provider evidence")
    require(not db.execute("SELECT 1 FROM owed LIMIT 1").fetchone(), "missing original")
    originals = {tuple(r) for r in db.execute("SELECT name,digest,size FROM originals")}
    require(len(originals) == len(expected.custody), "missing original evidence")
    for name, sha, size in originals:
        item = expected.custody[key([name, sha])]
        require((item["name"], item["digest"], item["size"]) == (name, sha, size)
                and owner._covered(name, sha), "missing original")
    for name, original in expected.originals.items():
        require(all(inputs[name][k] == v for k, v in original.items()), "changed provider input")
        require((name, original["digest"], original["size"]) in originals, "missing original")
        if original["role"] in ("helper", "tool-output") or name not in expected.selected:
            require(inputs[name]["cut"] is None and name not in expected.selected)
        else:
            require(inputs[name]["cut"] == expected.selected[name] and
                    expected.sources[inputs[name]["cut"]]["name"] == name, "incomplete observation")

    sealed = {r["cut"]: r for r in db.execute("SELECT * FROM sealed")}
    cuts = {k for k, row in view.events.items() if row["kind"] in ("CutSealed", "CutRevised")}
    require(expected.sources.keys() == sealed.keys() == cuts, "missing occurrence")
    result = {}
    for cut, observation in expected.sources.items():
        row = sealed[cut]
        name = observation["name"]
        seal = owner.lookup(cut)
        require(row["name"] == name and row["session"] == observation["session"]
                and row["descriptor"] == observation["descriptor"]
                and inputs[name]["role"] == observation["role"] and key(vars(seal)) == observation["seal"])
        require((name, observation["digest"], observation["size"]) in originals, "missing original")
        occurrence = view.cut(cut)
        require(all(occurrence.get(k) == v for k, v in vars(seal).items()), "wrong sealed occurrence")
        owner.verify(cut)
        result[cut] = key(observation)
    return result


def _writer(book, expected, view):
    """Verify both sides of every attempt. A saved private candidate alone never proves acceptance."""
    db, git = book.db, book.git
    require({r[0] for r in db.execute("SELECT revision FROM preparations")} == expected.revisions.keys(),
            "missing preparation")
    attempts = {r["id"]: r for r in db.execute("SELECT * FROM attempts")}
    require(attempts.keys() == expected.attempts.keys(), "missing attempt")
    proofs, outcomes, memberships = {}, {}, {}
    for attempt, claim in expected.attempts.items():
        row = attempts[attempt]
        rev = row["revision"]
        detail = book.details(rev)
        require(rev == claim["revision"] and key(detail) == expected.revisions[rev]["identity"])
        book.check(detail, row, view, historical=True)
        members = _membership(detail)
        memberships[rev] = dict(identity=key(detail), members=members)
        if claim["request"] is None:
            require(row["outcome"] == "superseded" and row["recorded"] is None
                    and not book._in_git(row) and attempt not in view.git, "unverified supersession")
            outcomes[attempt] = dict(revision=rev, request=None, preparation=row["event"], status="superseded")
            continue
        request = git.saved_attempt(attempt)
        require(row["recorded"] == claim["request"] == key(request)
                and request["candidate"] == rev and request["attempt"] == attempt
                and request["producer"] == detail["maker"] and request["policy"] == detail["policy"]
                and request["parents"] == detail["parents"], "changed writer evidence")
        intent = json.loads(row["intent"])
        require(intent["submission"] == request["submission"] and intent["expected"] == request["before"])
        outcomes[attempt] = dict(revision=rev, request=row["recorded"], preparation=row["event"],
                                 status="private" if intent["private"] else "open")
        observed = None
        if attempt in view.git:
            observed = view.events[view.git[attempt]]["data"]
            require(observed["revision"] == rev)
            outcomes[attempt]["status"] = observed["outcome"]
            if observed["outcome"] == "refused":
                require(git.record.answer_to(attempt), "missing refusal")
        require(row["outcome"] == (observed and observed["outcome"]), "different local outcome")
        receipt = git.receipt(request["submission"])
        if not receipt or receipt["attempt"] != attempt or receipt["state"] not in ("accepted", "satisfied"):
            continue
        require(receipt["candidate"] == rev and receipt["parents"] == request["parents"]
                and receipt["tree"] == request["tree"] and receipt["before"] == request["before"]
                and git.ancestor(receipt["descriptor"], git.ref(JOURNAL))
                and git.ancestor(receipt["after"], git.ref(LINE))
                and git.ancestor(rev, receipt["after"]), "wrong Git outcome")
        require(observed and observed["outcome"] == receipt["state"]
                and observed["landing"] == receipt["descriptor"] and observed["line"] == receipt["after"],
                "missing journal outcome")
        proofs[receipt["descriptor"]] = receipt

    require(memberships.keys() == expected.revisions.keys(), "missing preparation")
    for revision, binding in view.bindings.items():
        accepted = view.required(revision)
        decision = view.events[binding]["data"]
        attempt = accepted["attempt"]
        receipt = proofs[accepted["landing"]]
        require(accepted["line"] == receipt["after"] and git.ancestor(revision, receipt["after"]))
        if receipt["candidate"] == revision:
            original = receipt["attempt"]
            require(attempt == original)
        else:
            original = receipt["evidence"]["sessionMembers"][revision]
            private = json.loads(attempts[original]["intent"])["private"]
            alias = original if private else key([receipt["descriptor"], original])[:32]
            require(attempt == alias and accepted["outcome"] == "satisfied")
        detail = book.details(revision)
        require(attempts[original]["revision"] == revision and accepted["change"] == detail["change"]
                and accepted["pins"] == detail["pins"] and view.prepared[attempt] == decision["preparation"]
                and view.git[attempt] == decision["outcome"], "wrong preparation")
        memberships[revision]["accepted"] = dict(binding=binding, preparation=decision["preparation"],
            attempt=attempt, writerAttempt=original, writerEvent=attempts[original]["event"],
            outcome=decision["outcome"], landing=accepted["landing"])
    # The journal can also contain multiple attempts for one revision. Account
    # for every positive result, including one which did not supply the binding.
    for attempt, event in view.git.items():
        answer = view.events[event]["data"]
        if answer["outcome"] == "refused":
            require(attempt in attempts)
            continue
        receipt = proofs[answer["landing"]]
        if attempt != receipt["attempt"]:
            link = memberships[answer["revision"]]["accepted"]
            require(link["attempt"] == attempt and link["outcome"] == event)
    return memberships, outcomes


def _basis(book, expected, prefix):
    owner = book.owner
    session_commits._isolated(owner, book.git)
    require(owner.repo == prefix.view.repo)
    sources = _sources(owner, expected, prefix.view)
    revisions, attempts = _writer(book, expected, prefix.view)
    return dict(form=FORM, repo=owner.repo, line=book.git.ref(LINE), journal=book.git.ref(JOURNAL),
                head=prefix.head, seq=prefix.seq, prefix=prefix.digest(), sources=sources,
                revisions=revisions, attempts=attempts, providers=dict(owner.coverage()), blocked={})


def _policy(owner):
    state = owner._state()
    return key([session_commits.Scanner(state.policy).fingerprint(), sorted(state.withdrawn), sorted(state.published)])


def _custody(book, sources):
    """Compare the mutable local rows as well as the independent journal and Git positions."""
    require(book.db is book.owner.db)
    return key([sources, [tuple(r) for r in book.db.execute("SELECT * FROM preparations ORDER BY revision")],
                [tuple(r) for r in book.db.execute("SELECT * FROM attempts ORDER BY id")]])


def witness(book, pin, expected, decisions):
    """Compare against current custody, writer and journal facts. Never advance any of them."""
    with _checked(), book.owner.lock:
        session_commits._isolated(book.owner, book.git)
        current = book.owner.journal.read()
        require((current.head, current.seq, current.digest()) == (pin.head, pin.seq, pin.prefix), "stale")
        require(book.git.ref(LINE) == pin.revision and book.git.ref(JOURNAL) == pin.writer
                and pin.policy == _policy(book.owner), "stale")
        require(key(vars(expected)) == pin.population and key(decisions) == pin.decisions, "stale")
        require(_custody(book, _sources(book.owner, expected, current.view)) == pin.custody, "stale")
        return pin


def freeze(book, expected, decisions):
    """Keep supplement, prefix and independent Pin in separate protected custody."""
    with _checked(), book.owner.lock:
        prefix = book.owner.journal.read()
        policy = _policy(book.owner)
        document = _basis(book, expected, prefix)
        _join(document, prefix.view, expected)
        for cut, decision in decisions.items():
            if decision["disposition"] == "eligible" and prefix.view.status(cut, "public", "read") == "verified":
                try:
                    book.owner.authorize(cut, session_commits.Scanner(book.owner._state().policy))
                except events.Gap as error:
                    # Narrow only this read. Never treat missing evidence as a policy change.
                    reasons = {"policy changed since capture": "policy changed",
                               "withdrawn capture": "withdrawn", "withdrawn rendition": "withdrawn",
                               "published correction requires independent qualification": "correction pending"}
                    if str(error) not in reasons:
                        raise
                    document["blocked"][cut] = reasons[str(error)]
        body = encode(document)
        pin = Pin(book.owner.repo, document["line"], prefix.head, prefix.seq, prefix.digest(), document["journal"], policy,
                  key(vars(expected)), key(decisions), digest(body), _custody(book, document["sources"]))
        witness(book, pin, expected, decisions)
        return pin, prefix.export(), body


def _join(doc, view, population):
    require(doc["revisions"].keys() == population.revisions.keys() and
            doc["attempts"].keys() == population.attempts.keys(), "missing preparation")
    require({r for r, item in doc["revisions"].items() if "accepted" in item} == view.bindings.keys())
    prepared = set()
    attempts = defaultdict(list)
    for attempt, row in doc["attempts"].items():
        prepared.add(attempt)
        event = view.prepared[attempt]
        require(row["preparation"] == event and row["request"] == population.attempts[attempt]["request"] and
                row["revision"] == population.attempts[attempt]["revision"] == view.events[event]["data"]["revision"])
        attempts[row["revision"]].append(event)
        if row["request"] is None:
            require(attempt not in view.git and row["status"] == "superseded")
        elif attempt in view.git:
            require(row["status"] == view.events[view.git[attempt]]["data"]["outcome"])
        else:
            require(row["status"] in ("open", "private"))
    primary, membership = defaultdict(list), defaultdict(list)
    require(attempts.keys() == doc["revisions"].keys(), "missing attempt")
    for revision, detail in doc["revisions"].items():
        rows = detail["members"]
        claim = population.revisions[revision]
        require(claim["identity"] == detail["identity"] and
                sorted([m["cut"], m["parent"]] for m in rows) == claim["members"], "missing membership")
        roots = {m["cut"] for m in rows if m["parent"] is None}
        for member in rows:
            cut, parent = member["cut"], member["parent"]
            require(member["role"] in ("retained", "primary") and
                    (population.sources[cut]["role"] == "child") == (parent is not None), "missing parent")
            if parent is not None:
                require(parent in roots and view.cut(parent)["session"] == view.cut(cut)["session"],
                        "foreign parent")
        pins = [(m["cut"], m["parent"]) for m in rows if m["role"] == "primary"]
        for event in attempts[revision]:
            facts = view.events[event]["data"]
            require([(p["cut"], p.get("childOf")) for p in facts["pins"]] == pins)
        if revision not in view.bindings:
            continue
        accepted = view.required(revision)
        link = detail["accepted"]
        require(link["binding"] == accepted["binding"] and link["attempt"] == accepted["attempt"]
                and link["landing"] == accepted["landing"] and link["preparation"] == view.prepared[link["attempt"]]
                and link["outcome"] == view.git[link["attempt"]])
        writer = doc["attempts"][link["writerAttempt"]]
        require(writer["preparation"] == link["writerEvent"] and writer["revision"] == revision)
        if link["attempt"] != link["writerAttempt"]:
            require(accepted["outcome"] == "satisfied"
                    and link["attempt"] == key([link["landing"], link["writerAttempt"]])[:32])
            prepared.add(link["attempt"])
        require([(p["cut"], p.get("childOf")) for p in accepted["pins"]] == pins)
        for member in rows:
            membership[member["cut"]].append((revision, member))
            if member["role"] == "primary":
                primary[member["cut"]].append(revision)
    require(prepared == view.prepared.keys() and view.git.keys() <= prepared, "unknown attempt")
    return primary, membership


def _review(view, cut, source, decision):
    """Independent decisions may withhold. A positive still requires the exact v1 public read."""
    state = view.status(cut, "public", "read")
    if state in ("withdrawn", "held"):
        return state, None, None
    if decision is None:
        return ("private" if source["role"] == "child" else "pending"), None, None
    require(events._opaque(decision["authority"]))
    disposition = decision["disposition"]
    if disposition != "eligible":
        require(decision.keys() == {"authority", "disposition"} and disposition in ("private", "pending", "held"))
        return disposition, None, None
    require(decision.keys() == {"authority", "disposition", "grant", "page"})
    require(state == "verified", "missing public read")
    permission = view.events[view.permissions[cut, "public"]]["data"]
    require(decision["authority"] == permission["authority"], "wrong release authority")
    return "public", decision["grant"], decision["page"]


def _withhold_conflicts(view, records, grants, pages, statuses):
    """Preserve Q104's veto on a shared address without losing unrelated history."""
    targets, approved, children = defaultdict(set), defaultdict(list), defaultdict(list)
    for event in view.events.values():
        if event["kind"] == "CutPermission":
            target = event["data"]["target"]
            if target["access"] == "public":
                targets[target["cut"]].add(target["digest"])
    waiting = []
    for row in records:
        cut, session = row["cut"], row["session"]
        if cut not in grants:
            waiting.append(row)
            continue
        history._authorize(view, row, grants[cut])
        for sha in {row["sha256"], grants[cut]["sha256"]}:
            approved[session, sha].append(row)
        if row["kind"] == "helper":
            children[session].append(row)

    def withhold(row, reason):
        cut = row["cut"]
        if cut in grants:
            del grants[cut], pages[cut]
            row["visibility"] = "held"
            statuses[cut].update(visibility="held", releaseReason=reason)
            waiting.append(row)

    # Withholding also blocks earlier public representations of the same cut.
    # Each occurrence enters the queue at most once. A digest never grants access.
    while waiting:
        row = waiting.pop()
        session = row["session"]
        for sha in targets[row["cut"]] | {row["sha256"]}:
            for other in approved.pop((session, sha), ()):
                withhold(other, "shared address held")
        if row["current"]:
            for child in children[session]:
                withhold(child, "parent withheld")


def _materials(doc, view, expected, decisions, primary, memberships):
    """Keep v1's accepted pins as they are. The private edge table supplies the additional memberships."""
    records, grants, pages, statuses = [], {}, {}, {}
    require(doc["sources"].keys() == expected.sources.keys() and decisions.keys() <= expected.sources.keys())
    blocked = doc["blocked"]
    require(blocked.keys() <= decisions.keys() and
            all(reason in ("policy changed", "withdrawn", "correction pending") for reason in blocked.values()))
    for cut in view.events:
        if cut not in expected.sources:
            continue
        source = expected.sources[cut]
        fact = view.cut(cut)
        seal = dict(previous=None, revises=None)
        seal.update(fact)
        require(doc["sources"][cut] == key(source) and source["seal"] == key(seal)
                and source["size"] >= source["boundary"] == fact["boundary"], "changed source")
        decision = decisions.get(cut)
        visibility, grant, page = _review(view, cut, source, decision)
        reason = blocked.get(cut)
        if reason:
            require(visibility == "public")
            visibility = "held"
        if visibility == "public":
            grants[cut], pages[cut] = grant, page
        if source["role"] == "child":
            kind = "helper"
        elif "revises" in fact:
            kind = "successor"
        elif memberships[cut]:
            kind = "main"
        elif fact.get("previous"):
            kind = "tail"
        else:
            kind = "uncommitted"
        row = dict(occurrence=cut, session=fact["session"], client=source["client"], kind=kind, access="ordinary",
                   stream=fact["stream"], generation=fact["generation"], cutId=source["descriptor"], cut=cut,
                   sha256=fact["digest"], bytes=fact["length"], state="verified", visibility=visibility,
                   origin="itl", current=expected.selected[source["name"]] == cut and source["role"] == "main",
                   commits=primary[cut])
        records.append(row)
        archive = view.status(cut, "ordinary")
        permission = view.permissions.get((cut, "ordinary"))
        receipt = view.verification(view.events[permission]["data"]["target"]) if archive == "verified" else None
        pending = (expected.originals[source["name"]]["size"] - fact["boundary"]
                   if expected.selected[source["name"]] == cut else 0)
        require(pending >= 0, "truncated input")
        statuses[cut] = dict(kind=kind, custody="verified", archive=archive, visibility=visibility,
                             releaseDecision=decision and decision["disposition"], releaseReason=reason,
                             pendingBytes=pending,
                             archivePermission=permission, archiveReceipt=receipt,
                             revisionLinks=sorted({rev for rev, _ in memberships[cut]}),
                             previous=fact.get("previous"), revises=fact.get("revises"))
    _withhold_conflicts(view, records, grants, pages, statuses)
    return records, grants, pages, statuses


class Reader:
    """Protected local queries. Every use requires the same independently held selection."""

    def __init__(self, pin, current, prefix, supplement, expected, decisions, read):
        self.pin, self._current = pin, current
        pin.check(current)
        with _checked():
            require(pin.form == FORM and pin.population == key(vars(expected))
                    and pin.decisions == key(decisions), "stale")
            require(supplement is not None, "missing supplement")
            doc = history._document(supplement, pin.supplement)
            require(doc["form"] == FORM and (doc["repo"], doc["line"], doc["head"], doc["seq"], doc["prefix"])
                    == (pin.repo, pin.revision, pin.head, pin.seq, pin.prefix), "mixed selection")
            require(doc["journal"] == pin.writer and type(pin.form) is int)
            require(type(doc["providers"]) is dict and
                    all(type(n) is int and n >= 0 for n in doc["providers"].values()), "missing coverage")
            boundary = history.Pin(pin.repo, pin.revision, pin.head, pin.seq, pin.prefix, "", "")
            view = history._replay(boundary, prefix)
            primary, members = _join(doc, view, expected)
            rows, grants, pages, statuses = _materials(doc, view, expected, decisions, primary, members)
            # The supplied Q104 inputs are a deterministic projection of the three
            # independently pinned documents. The history reader checks all receipts.
            census = encode(dict(boundary=boundary.boundary(), occurrences=rows, grants=grants,
                                 revisions=sorted({pin.revision, *view.bindings})))
            edition = encode(dict(boundary=boundary.boundary(), census=digest(census),
                                  pages=pages, pricing={"models": {}}))
            selected = history.Pin(pin.repo, pin.revision, pin.head, pin.seq, pin.prefix,
                                   digest(census), digest(edition))

            def approved():
                pin.check(current)
                return selected

            self._history = history.History(selected, approved, prefix, census, edition, read)
            self._prefix, self._rows = prefix, rows
            self._aliases = {cut: grant["id"] for cut, grant in grants.items()}
            self._doc, self._statuses, self._view = doc, statuses, view
            self._originals = Counter(entry["role"] for entry in expected.originals.values())
            self._custody = Counter(entry["role"] for entry in expected.custody.values())
            self._excluded = len(expected.excluded)
            incomplete = sum(v["size"] for name, v in expected.originals.items()
                             if name not in expected.selected and v["role"] in ("main", "child"))
            self._pending = incomplete + sum(s["pendingBytes"] for s in statuses.values())
        self.check()

    def check(self):
        self.pin.check(self._current)

    def coverage(self):
        self.check()
        result = dict(history=self._history.coverage(), inputs=dict(self._originals), originals=dict(self._custody),
                      excluded=self._excluded, pendingBytes=self._pending, providers=dict(self._doc["providers"]),
                      custody=dict(Counter(v["archive"] for v in self._statuses.values())),
                      release=dict(Counter(v["visibility"] for v in self._statuses.values())),
                      attempts=dict(Counter(a["status"] for a in self._doc["attempts"].values())))
        self.check()
        return result

    def occurrence(self, cut):
        self.check()
        require(cut in self._statuses, "unknown")
        result = json.loads(encode(self._statuses[cut]))
        self.check()
        return result

    def revision(self, revision):
        self.check()
        detail = self._doc["revisions"].get(revision)
        require(detail is not None, "unknown")
        result = dict(revision=revision, identity=detail["identity"],
                      accepted=detail.get("accepted"), members=detail["members"],
                      attempts={a: d["status"] for a, d in self._doc["attempts"].items() if d["revision"] == revision},
                      trace=self._history.trace(revision))
        result = json.loads(encode(result))
        self.check()
        return result

    def mapping(self):
        """Exact private Q99/Q106 input. Preserve parent edges separately from the link set."""
        self.check()
        result = {cut: [] for cut in self._statuses}
        for revision, detail in self._doc["revisions"].items():
            if "accepted" in detail:
                for member in detail["members"]:
                    result[member["cut"]].append(dict(revision=revision, parent=member["parent"], role=member["role"]))
        self.check()
        return result

    def inventory(self):
        """Q99 input for comparison only. Files are private handles for a verifiable occurrence read."""
        self.check()
        links = self.mapping()
        providers, commits = [], []
        for row in self._rows:
            identity = session_inventory.capture(row)
            providers.append(dict(identity, file=row["cut"]))
            commits.extend(dict(identity, binding=rev) for rev in sorted({e["revision"] for e in links[row["cut"]]}))
        self.check()
        return dict(providers=providers, commits=commits)

    def approved_history(self):
        """Mark the extent of the Q104 projection even when it travels separately."""
        self.check()
        retained = {r: sum(m["role"] == "retained" for m in row["members"])
                    for r, row in self._doc["revisions"].items() if "accepted" in row}
        copy = encode(dict(form=FORM, supplement=self.pin.supplement, retained=retained,
                           history=json.loads(self._history.export())))
        self.check()
        return copy

    def release_inputs(self):
        """Decision coverage for the release owner. Never imply route, staging or publication authority."""
        self.check()
        groups = defaultdict(list)
        for cut, state in self._statuses.items():
            disposition = {"public": "eligible", "withdrawn": "denied", "held": "denied"}.get(
                state["visibility"], state["visibility"])
            groups[disposition].append(cut)
        result = dict(form=FORM, repo=self.pin.repo, revision=self.pin.revision, eventHead=self.pin.head,
                      seq=self.pin.seq, prefix=self.pin.prefix, supplement=self.pin.supplement,
                      coverage={r: [p["cut"] for p in self._view.required(r)["pins"]]
                                for r in self._view.bindings},
                      members=self.mapping(), decisions=dict(groups))
        self.check()
        return result

    def release_census(self, *, base, revisions, aliases, approvals, origin, generation, staging, jobs, workspaces):
        """Build Q105 input for an independent selection. The caller separately pins its exact bytes."""
        info = self.release_inputs()
        required = info["decisions"].get("eligible", [])
        require(set(required) == approvals.keys(), "incomplete release selection")
        for row in self._rows:
            if row["visibility"] == "public":
                require(aliases.get(row["session"]) == self._aliases[row["cut"]], "alias changed")
        info["coverage"] = {rev: info["coverage"][rev] for rev in revisions}
        result = encode(dict(info, base=base, revisions=revisions, aliases=aliases, occurrences=self._rows,
                             required=required, approvals=approvals, origin=origin, generation=generation,
                             staging=staging, jobs=jobs, workspaces=workspaces))
        self.check()
        return result

    def freeze_release(self, git, census, pin):
        """Only ask Q105 for a plan. Never stage, promote, serve, or treat a retained-only link as legacy."""
        from factory.services import session_release

        self.check()
        doc = history._document(census, pin)
        require(self.release_census(**{k: doc[k] for k in ("base", "revisions", "aliases", "approvals",
                "origin", "generation", "staging", "jobs", "workspaces")}) == census, "mixed release selection")
        plan = session_release.freeze(git, self._prefix, census, pin)
        # The v1 selector cannot yet express a supplementary edge. Even if
        # digest-equal primary trailers covered it, never drop that obligation.
        require(not any(m["role"] == "retained" for r in plan.revisions
                        for m in self._doc["revisions"][r]["members"]), "unsupported retained release")
        self.check()
        return plan

    def archive_source(self, book, request, authority, location):
        """Keep Q101's actual request, authority and source checks, including the exact accepted binding."""
        from factory.services import session_archive

        self.check()
        subject = session_archive._subject(self._view, request, location)
        cut = subject["target"]["cut"]
        require(any(self._view.bindings[revision] == subject["binding"] and
                    any(p["cut"] == cut for p in self._view.required(revision)["pins"])
                    for revision in self._statuses[cut]["revisionLinks"]), "missing original archive binding")
        source = book.archive_source(request, authority, location)
        self.check()
        return source
