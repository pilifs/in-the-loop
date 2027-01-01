"""Non-acting, bounded script inventory comparison. No default repository, subscriptions or deliveries."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import marshal
from pathlib import Path
import re
from types import CodeType

from factory import ROOT
from factory.base import layout
from factory.base.refs import encoded, full_sha, key
from factory.landing.writer_ledger import fact_document
from factory.services import dark_box

HANDLER = "script-inventory"
ITEM = "projection/" + HANDLER
PATHS = ("verification/scripts.json", "verification/scripts.md")
FORM = 1
PAGE, LIMIT = 5, 512
BUDGET = 8 << 20


class Gap(ValueError):
    """A missing boundary cannot be converted into a negative decision."""


def require(ok, reason):
    if not ok:
        raise Gap(reason)


def digest(data):
    return sha256(data).hexdigest()


def _runtime(code):
    """Remove checkout paths and reference sharing before fingerprinting executable code."""
    def portable(value):
        if isinstance(value,CodeType):
            return value.replace(co_filename="", co_consts=tuple(map(portable,value.co_consts)))
        if isinstance(value,slice):  # Python 3.14 can emit slices as constants.
            return ("slice", portable(value.start), portable(value.stop), portable(value.step))
        if isinstance(value,tuple):
            return ("tuple", tuple(map(portable,value)))
        if isinstance(value,frozenset):
            return ("frozenset", tuple(sorted(marshal.dumps(portable(v),2) for v in value)))
        return value

    # Marshal format 3+ can encode a constant differently while a caller holds a reference.
    # Format 2 stores values without that process-local reference table. We never load them.
    return digest(marshal.dumps(portable(code), 2))


def edition():
    """Pin the executing implementation, separately from the tree being read."""
    import script_inventory
    import writer_projections
    from factory.rules import landings
    from factory.landing import writer_outputs

    def functions(module, path):
        file = Path(module.__file__).resolve()
        require(file in (ROOT/place for place in layout.places(path)), "unexpected-code-source")    # before its move or after it
        codes = {}
        for name, value in vars(module).items():
            if getattr(value, "__module__", None) != module.__name__:
                continue
            members = vars(value) if isinstance(value,type) else {"":value}
            for member, fn in members.items():
                fn = getattr(fn,"__func__",fn)
                if hasattr(fn,"__code__"):
                    codes[name+"."+member] = _runtime(fn.__code__)
        return key([digest(file.read_bytes()), codes])

    constants = [getattr(script_inventory,n) for n in ("SCHEMA","SHARED","ENTRY","RECORDS","CLASSES","RUN_RECORDS")]
    # The compiled selector can change in memory independently of the file on disk.
    selector = script_inventory._RESULT_INDEX
    require(isinstance(selector, re.Pattern), "unknown-index-selector")
    constants.append([selector.pattern, selector.flags])
    classifier = digest(Path(script_inventory.__file__).read_bytes())
    require(getattr(script_inventory,"SOURCE_SHA256",classifier) == classifier, "module-source-moved")
    return dict(classifier=classifier,
                loaded=key([functions(script_inventory,"jobs/script_inventory.py"),constants]),
                writer=key([functions(writer_projections,"llm-dlc/tools/writer_projections.py"),
                            functions(writer_outputs,"factory/landing/writer_outputs.py")]),
                rule=key([functions(landings,"factory/rules/landings.py"),
                          functions(dark_box,"factory/services/dark_box.py")]))


def attestation(request, fact, receipt, tree, producer):
    """A companion receipt, captured at the writer. The caller must pin it independently."""
    return dict(producer=producer, tree=tree, proof=key([FORM, request, fact, receipt, tree, producer]))


def interval_key(interval):
    """Bind a successor to the actual earlier observations as well as its cursors."""
    return key(dict(interval, end={k:v for k,v in interval["end"].items() if k != "chain"}))


def page(work, repository, earlier=None):
    """One selected ITL end across all asks. 'after' is present even on an exactly full final page."""
    seq = earlier["seq"] if earlier else 0
    rows, end = [], None
    while True:
        result = work.ask({"value":dark_box.FEED}, {"list":dict(after=seq, limit=PAGE)})
        marker, block = result["answers"]
        current = dict(repository=repository, head=result["head"], seq=result["seq"], through=marker["value"])
        if end is None:
            end = current
            require(not earlier or (repository == earlier["repository"] and
                    (current == earlier or current["seq"] > seq)), "prefix-replaced")
            require(type(end["seq"]) is int and seq <= end["seq"] <= seq + LIMIT, "prefix-bounds")
        require(current == end, "prefix-moved")
        part = block["events"]
        require(len(part) == min(PAGE, end["seq"]-seq), "prefix-truncated")
        for row in part:
            seq += 1
            require(type(row["seq"]) is int and row["seq"] == seq, "prefix-discontinuous")
            rows.append(row["event"])
        require(block["after"] == (seq if len(part) == PAGE else None), "prefix-cursor")
        if seq == end["seq"]:
            return end, rows


def _indexed(rows):
    index = {row["id"]:row for row in rows}
    require(len(index) == len(rows), "repeated-event-identity")
    return index


def _segment(before, after, rows):
    return (type(after) is int and before <= after <= before + LIMIT and len(rows) == after-before)


STREAMS = ("ledger","records","mirror","shadow","attempts","controls")


def verify_pin(interval, pin):
    require(len(encoded(interval)) <= BUDGET and key(interval) == pin
            and interval["end"]["chain"] == interval_key(interval), "wrong-interval-pin")


def successor(interval, previous_end):
    """Check one bounded successor independently of how much prior evidence the reader keeps."""
    base, end = interval["previous"], interval["end"]
    require(base == previous_end and type(end["form"]) is int and end["form"] == FORM, "interval-discontinuous")
    require(not base or all(base[k] == end[k] for k in ("repository","origin","base","edition","source")),
            "interval-incompatible")
    require(end["source"] == "fixture", "unsupported-source")
    for name in STREAMS:
        rows = interval[name]
        if name in ("mirror","shadow"):
            prior = base and base[name]
            if prior:
                require(prior["repository"] == end[name]["repository"] and
                        (prior == end[name] or end[name]["seq"] > prior["seq"]), "prefix-replaced")
            first = prior["seq"] if prior else 0
            last = end[name]["seq"]
        else:
            first = base[name] if base else 0
            last = end[name]
        require(type(rows) is list and _segment(first, last, rows), "interval-size")
    require(end["mirror"]["repository"] != end["shadow"]["repository"], "journal-identities")
    records = interval["records"]
    require(interval["first"] == (records[0]["oid"] if records else None), "first-record")
    previous = base["last"] if base else None
    for record in records:
        require(record["previous"] == previous, "record-gap")
        previous = record["oid"]
    require(previous == end["last"], "record-truncated")


class Series:
    """Apply contiguous frozen intervals. Full input pins stay outside the bytes being checked."""

    def __init__(self):
        self.end = None
        self.seals = set()
        self.events = {k:[] for k in STREAMS}
        self.deliveries = {}
        self._verified = self._digest()

    def _digest(self):
        return key([self.end, self.events, self.deliveries])

    def extend(self, interval, pin):
        require(self._digest() == self._verified, "prefix-changed")
        verify_pin(interval, pin)
        if pin in self.seals:
            return False
        successor(interval, self.end)
        end = interval["end"]
        merged = {k:old + deepcopy(interval[k]) for k,old in self.events.items()}
        for name in ("ledger","mirror","shadow"):
            _indexed(merged[name])
        for name, row in self.deliveries.items():
            found = interval["deliveries"].get(name)
            require(found and found["tries"] >= row["tries"] and (row["state"] != "done" or found == row),
                    "delivery-regressed")
        self.events, self.end = merged, deepcopy(end)
        self.deliveries = deepcopy(interval["deliveries"])
        self.seals.add(pin)
        self._verified = self._digest()
        return True


def _wire(events, ident, kind, item, cause, data):
    """An event reference is meaningful only in its own journal."""
    row = events.get(ident)
    return bool(row and row["kind"] == kind and row["version"] == 1 and row["item"] == item
                and row["inputs"] == [cause] and row["data"] == data)


def _commit(git, rev):
    header, _, body = git.call("cat-file", "commit", full_sha(rev)).partition(b"\n\n")
    parents = [p.split()[1].decode() for p in header.splitlines() if p.startswith(b"parent ")]
    return header.splitlines()[0].split()[1].decode(), parents, body


def _history(git, end, records, *, prior=None, closed=False):
    """Check the Git record chain against the separate admission journal, including satisfaction."""
    if prior is None:
        initial, _ = git.read(end["origin"])
        require(initial["repository"] == end["repository"] and initial["after"] == end["base"], "wrong-origin")
        line, journal, previous, offset = end["base"], end["origin"], None, 0
    else:
        line, journal = prior["line"], prior["journal"]
        previous, offset = prior["last"], prior["records"]
    from factory.landing import landing_record

    asks, admissions = {}, []
    pending, immediate = {}, {}
    for index, item in enumerate(records, offset):
        oid = item["oid"]
        _, parents, raw = _commit(git, oid)
        require((parents[0] if parents else None) == previous == item["previous"], "record-parent")
        previous = oid
        event = json.loads(raw)
        k, d = event["kind"], event["data"]
        require(event["schema"] == dark_box.NEWER and event["version"] == 1, "record-format")
        if closed:
            # A refusal can answer just one of several callers of the same attempt.
            landing_record.fold(pending, [dict(event, id=oid)])
            if not d.get("attempt"):
                if k == landing_record.ASKED:
                    immediate[oid] = d["submission"]
                elif k == landing_record.REFUSED:
                    for link in event["inputs"]:
                        if immediate.get(link) == d["submission"]:
                            immediate.pop(link)
        if index == 0:
            require(k == "LandingRecordStarted" and d == dict(landing=journal,line=line), "record-origin")
        elif k == "LandingRequested":
            asks[oid] = d
        elif k in ("CommitLanded","SubmissionSatisfied"):
            require(len(event["inputs"]) == 1 and event["inputs"][0] in asks, "missing-intent")
            intent = asks[event["inputs"][0]]
            descriptor = d["landing"]
            receipt, links = git.read(descriptor)
            require(receipt["kind"] == k and receipt["previous"] == journal and links == [journal]
                    and receipt["before"] == line and receipt["after"] == d["line"]
                    and receipt["repository"] == end["repository"]
                    and all(receipt[f] == d[f] == intent[f] for f in ("submission","attempt")), "journal-gap")
            submission, _ = git.read(intent["request"])
            require(all(receipt[f] == submission[f] for f in ("repository","before","candidate","submission",
                                                               "tree","parents","attempt","paths")), "intent-changed")
            tree, parents, _ = _commit(git, receipt["candidate"])
            require(tree == receipt["tree"] and parents == receipt["parents"], "candidate-parents")
            if k == "CommitLanded":
                require(receipt["after"] == receipt["candidate"] and git.ancestor(line, receipt["after"]),
                        "landing-line")
            else:
                require(line == receipt["after"] and git.ancestor(receipt["candidate"], line), "satisfaction-line")
            journal, line = descriptor, receipt["after"]
            identity = key([receipt["repository"], receipt["line"], descriptor])
            admissions.append((index+1, oid, dict(receipt, descriptor=descriptor, id=identity), intent["request"]))
        else:
            require(k in ("CommitPrepared","LandingRefused","LandingGivenUp","LandingRestarted"), "unknown-record")
    require(previous == end["last"] and line == end["line"] and journal == end["journal"], "journal-truncated")
    require(not immediate and not any(r["kind"] == landing_record.ASKED
                                      for rows in pending.values() for r in rows), "open-landing-request")
    return admissions


def _legacy(git, receipt):
    """Read the actual delta. No request, follow-up or copied answer enters this replay."""
    from factory.rules.files import Recorded
    from replays.landings import component

    before, after = receipt["before"], receipt["after"]
    paths = git.changes(before, after)
    facts = dict(id=receipt["id"], before=before, after=after, submission=receipt["submission"], changedPaths=paths)
    read = dict(trees={},blobs={})
    answer = component.decide(Recorded(read, git.root), facts)
    require("projections" in answer, "decision-unavailable")
    return HANDLER in answer["projections"], paths


def _blobs(git, rev):
    import git_objects
    files = {}
    for record in git.call("--literal-pathspecs","ls-tree","-lz",rev,"--",*PATHS).split(b"\0"):
        if not record:
            continue
        head, path = record.decode().split("\t",1)
        mode, kind, oid, size = head.split()
        require((mode,kind) == ("100644","blob") and path in PATHS and path not in files
                and int(size) <= BUDGET, "output-mode")
        data = git.call("cat-file","blob",oid)
        require(len(data) == int(size) and git_objects.git_blob_id(data,len(oid)) == oid, "output-blob")
        files[path] = data
    require(set(files) == set(PATHS), "missing-blob")
    return files


class _Pass:
    def __init__(self, git, series):
        self.git, self.end, self.events = git, series.end, series.events
        self.deliveries = series.deliveries
        self.ledger, self.mirror, self.shadow = (_indexed(self.events[k]) for k in ("ledger","mirror","shadow"))
        self.gaps, self.accepted = [], {}
        self.expected, self.requested, self.published, self.dark = set(), set(), set(), set()
        self.counts = dict(positive=0, negative=0, distinctRequests=0, attempts=0, pending=0, unacknowledged=0,
                           inapplicable=0, duplicate=0, incomparable=0, differing=0, matched=0,
                           changed=0, unchanged=0, repeatedInputs=0, sameCode=0, callerOnly=0)
        self.unknown_attempts = False

    def gap(self, at, reason):
        self.gaps.append((at,reason))

    def _landing(self, at, oid, event, request):
        """Map ledger event IDs and dark record IDs through the same immutable descriptor."""
        name, rev, submission = event["id"], event["after"], event["submission"]
        data = dict(submission=submission, line=rev, landing=event["descriptor"], attempt=event["attempt"])
        item = "landing/"+submission
        recorded = key([event["repository"], "refs/itl/writer/v1/attempts/"+key(event["attempt"]), request])
        raw, _ = self.git.read(request)
        intent = self.mirror.get(recorded)
        fields = dict(submission=submission, attempt=event["attempt"], request=request,
                      candidate=event["candidate"], before=event["before"])
        if "predecessor" in raw:
            fields["replaces"] = raw["predecessor"]
        if (self.ledger.get(recorded) != dict(raw,id=recorded,pin=request) or not intent
                or intent["kind"] != "LandingRequested" or intent["item"] != item or intent["data"] != fields):
            self.gap(at,"writer-intent")
        if (self.ledger.get(name) != event or
                not _wire(self.mirror,name,event["kind"],item,recorded,data)):
            self.gap(at,"writer-event")
        relayed = at <= self.through
        source = self.shadow.get(oid)
        if relayed and (not source or source["data"] != data or source["kind"] != event["kind"] or source["item"] != item):
            self.gap(at,"dark-landing")
        if event["kind"] != "CommitLanded":
            return
        wanted, paths = _legacy(self.git, event)
        self.counts["positive" if wanted else "negative"] += 1
        if paths != event["evidence"].get("changedPaths"):
            self.gap(at,"delta")
        decision = self.deliveries.get("projections:"+name)
        if not decision or decision["state"] != "done" or "projections" not in (decision["detail"] or {}):
            self.gap(at,"decision-missing")
        elif decision["detail"]["projections"].count(HANDLER) != int(wanted):
            self.gap(at,"decision-differs")
        marks = [r for r in self.shadow.values() if r["kind"] == "FollowUpDecided" and r["inputs"] == [oid]]
        # dark_box.tell hashes the original field order. ITL returns the keys in sorted order.
        if relayed and (len(marks) != 1 or marks[0]["data"]["line"] != rev or marks[0]["item"] != item
                or marks[0]["id"] != dark_box.identity("FollowUpDecided",oid,item,
                                                      dict(line=rev,follows=marks[0]["data"]["follows"]))):
            self.gap(at,"follow-up-missing")
        if not wanted:
            return
        line = dict(line=rev)
        dark = dark_box.identity("ProjectionRequested", oid, ITEM, line)
        self.dark.add(dark)
        if relayed and not _wire(self.shadow,dark,"ProjectionRequested",ITEM,oid,line):
            self.gap(at,"dark-request")
        request = fact_document(event["repository"], "ProjectionRequested", HANDLER, name,
                                dict(revision=rev,handler=HANDLER))
        ident = request["id"]
        self.expected.add(ident)
        if self.ledger.get(ident) != request or not _wire(self.mirror,ident,"ProjectionRequested",ITEM,name,line):
            self.gap(at,"writer-request")
        self._outcomes(at,request)

    def _outcomes(self, at, request):
        ident, rev = request["id"], request["revision"]
        self.requested.add(rev)
        delivery = self.deliveries.get(HANDLER+":"+ident)
        attempts = [x for x in self.events["attempts"] if x["request"] == ident]
        if (not delivery or type(delivery["tries"]) is not int or delivery["tries"] != len(attempts)
                or any(type(x["ordinal"]) is not int or x["ordinal"] != n
                       or x["state"] not in ("waiting","inapplicable","duplicate","lost","done")
                       for n,x in enumerate(attempts,1))):
            self.unknown_attempts = True
            self.gap(at,"attempts-unknown")
        self.counts["attempts"] += len(attempts)
        self.counts["duplicate"] += sum(x["state"] == "duplicate" for x in attempts)
        pages = [r for r in self.mirror.values() if r["kind"] == "PagePublished"
                 and r["item"] == ITEM and r["inputs"] == [ident]]
        pending = delivery and delivery["state"] in ("pending","leased","retry","waiting")
        if not pages:
            if pending and not any(x["state"] in ("done","lost","duplicate") for x in attempts):
                self.counts["pending"] += 1
                return
            elif delivery and (delivery["detail"] or {}).get("state") == "not-applicable":
                made = delivery["detail"].get("revision")
                if (delivery["state"] == "done" and made in self.lines and self.lines[rev] <= self.lines[made]
                        and attempts and attempts[-1] == dict(request=ident,ordinal=len(attempts),
                                                             state="inapplicable",input=made)
                        and not self.git.call("ls-tree",made,"--","jobs/script_inventory.py").startswith(
                            (b"100644 blob ", b"100755 blob "))):
                    self.counts["inapplicable"] += 1
                else:
                    self.gap(at,"inapplicable-unproven")
                    self.counts["incomparable"] += 1
            else:
                self.gap(at,"outcome-missing")
                self.counts["incomparable"] += 1
            return
        if len(pages) > 1:
            self.gap(at,"extra-output")
            self.counts["incomparable"] += 1
            return
        # The writer already committed the page. Only its delivery acknowledgment is pending.
        if pending:
            self.counts["unacknowledged"] += 1
        page, = pages
        self.published.add(page["id"])
        try:
            self._output(at, request, page, attempts)
        except Gap as problem:
            self.gap(at,str(problem))
            self.counts["incomparable"] += 1

    def _output(self, at, request, page, attempts):
        # A is the trigger. Only the imported publication names the actual input B and result C.
        data = page["data"]
        require(set(data) == {"line","madeFrom","submission","files"}, "page-shape")
        a, b, c = request["revision"], data["madeFrom"], data["line"]
        files = data["files"]
        require(type(files) is dict and set(files) == set(PATHS), "file-set")
        require(all(isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) for v in files.values()), "file-digest")
        submission = "projection/" + key([HANDLER,a,b,files])
        require(data["submission"] == submission, "submission")
        payload = dict(revision=c,input=b,requested=a,handler=HANDLER,files=files)
        fact = fact_document(request["repository"],"ViewPublished",ITEM,submission,payload)
        require(fact["id"] == page["id"] and self.ledger.get(page["id"]) == fact, "publication-link")
        require(b in self.lines and self.lines[a] <= self.lines[b] and self.git.ancestor(a,b), "input-history")
        require(submission in self.accepted, "receipt-missing")
        admitted = self.accepted[submission]
        receipt = {k:v for k,v in admitted.items() if k != "id"}
        require(receipt["before"] == b and receipt["after"] == receipt["candidate"] == c
                and receipt["paths"] == sorted(PATHS), "receipt-range")
        if c == b:
            require(receipt["kind"] == "SubmissionSatisfied" and receipt["state"] == "satisfied","false-unchanged")
        else:
            changes = self.git.changes(b,c)
            require(receipt["kind"] == "CommitLanded" and receipt["state"] == "accepted"
                    and receipt["parents"] == [b] and changes and set(changes) <= set(PATHS), "output-parent")
        tree, _, _ = _commit(self.git,b)
        seals = [x.get("seal") for x in attempts if x.get("event") == page["id"] and x["state"] in ("lost","done")]
        require(seals == [attestation(request,fact,receipt,tree,self.end["edition"])], "producer-unverified")
        require(all(x["state"] != "duplicate" or x["repeats"] == key(payload) for x in attempts), "duplicate-payload")
        delivery = self.deliveries.get(HANDLER+":"+request["id"])
        states = [x["state"] for x in attempts if x["state"] != "waiting"]
        require(delivery and attempts and attempts[-1]["state"] != "waiting" and (
                delivery["state"] == "done" and delivery["detail"] == payload
                and states in (["done"], ["lost","duplicate"])
                or delivery["state"] in ("retry","leased","waiting","pending") and states == ["lost"]),
                "delivery-link")
        require(not self.end["replacements"], "replacement-ambiguous")
        if at > self.through:
            self.counts["incomparable"] += 1
            return
        require(not any(n == at for n,_ in self.gaps), "decision-gap")
        self.counts["unchanged" if b == c else "changed"] += 1
        self.outputs.append((at,b,c,tree,files))

    def _extras(self):
        """Reverse the join, so an unexpected projection or output cannot disappear."""
        def check(actual, expected, why):
            if actual - expected:
                self.gap(self.end["records"],why)

        requests = lambda index: {k for k,v in index.items() if v["kind"] == "ProjectionRequested" and v["item"] == ITEM}
        check(requests(self.shadow),self.dark,"extra-dark-request")
        check(requests(self.mirror),self.expected,"extra-writer-request")
        check({k for k,v in self.ledger.items() if v["kind"] == "ProjectionRequested"
               and v.get("handler") == HANDLER},self.expected,"extra-ledger-request")
        check({k for k,v in self.mirror.items() if v["kind"] == "PagePublished" and v["item"] == ITEM},
              self.published,"extra-output")
        check({k for k,v in self.ledger.items() if v["kind"] == "ViewPublished"
               and v.get("aggregate") == ITEM},self.published,"unlinked-publication")
        check({r["request"] for r in self.events["attempts"]},self.expected,"extra-attempt")
        check({name for name,doc in self.accepted.items() if name.startswith("projection/")
               and set(doc["paths"]).intersection(PATHS)},
              {self.ledger[o]["cause"] for o in self.published if o in self.ledger},"unlinked-receipt")

    def _admissions(self, records, *, prior=None, closed=False):
        admissions = _history(self.git,self.end,records,prior=prior,closed=closed)
        for at,_,event,_ in admissions:
            require(event["submission"] not in self.accepted,"submission-ambiguous")
            self.accepted[event["submission"]] = event
            if event["kind"] == "CommitLanded":
                self.lines[event["after"]] = at
        for at, oid, event, pin in admissions:
            self._landing(at,oid,event,pin)

    def decide(self):
        records = self.events["records"]
        where = {row["oid"]:n for n,row in enumerate(records,1)}
        through = self.end["shadow"]["through"]
        require(through is None or through in where, "foreign-relay-cursor")
        self.through = where.get(through,0)
        if self.through < len(records):
            self.gap(self.through+1,"relay-lag")
        if self.end["replacements"]:
            self.gap(1,"replacement-ambiguous")
        self.lines, self.outputs = {self.end["base"]:0}, []
        self._admissions(records)
        self._extras()
        self.counts["distinctRequests"] = sum(r["kind"] == "ProjectionRequested" and r.get("handler") == HANDLER
                                               for r in self.ledger.values())
        if self.unknown_attempts:
            self.counts["attempts"] = None
        return self

    def report(self):
        gaps = sorted(set(self.gaps))
        return dict(source=self.end["source"], observations=self.counts,
                    earliest=gaps[0] if gaps else None,
                    gaps=[dict(record=n,reason=why) for n,why in gaps],
                    complete=not gaps and not self.counts["pending"] and not self.counts["unacknowledged"] and not self.counts["differing"]
                    and len(self.outputs) == self.counts["sameCode"],
                    historicalOutputs=0, realInputs=0, prospectiveInputs=0, authorized=False)


def inspect(fixture, series):
    """The rehearsal is the only source. No lookup in the host writer, journal or checkout."""
    require(fixture.lab.isolated() and series.end and series.end["repository"] == fixture.lab.repository,
            "wrong-repository")
    require(series._digest() == series._verified, "prefix-changed")
    require(series.end["edition"] == edition(),"code-changed")
    return _Pass(fixture.git,series).decide()
