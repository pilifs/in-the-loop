"""Keep the judge's answer separate from what the retained sources can establish."""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from pathlib import Path
import re
import subprocess

from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import decode

KEPT = {
    "side-by-side": "2aaa585e01f845e807f72668027eff22b8f659a306fa293aa5e8072d4d3abbf1",
    "the-return": "887ee8d775211158db7ecd1159cb65d78629dff1acc7be776a91adc200299f25",
    "two-pauses": "f0899c9bf20bce9316cbd351ca1bd0bf9b3c537ad5cb3317158ad19db43b8520",
}
# LAB's reader at 0c015c56515e produced these claims. They never supply the independent answer.
EXTRACTED = {
    "side-by-side": "c94bacd39589c82efc51ecace183ddefa3579d1e77309ff42b5c2a0c992d26c6",
    "the-return": "4d95ddb2ede5eb2d0d69af93eb00b83ffc6aea5957ab49fcfe3aa93fcddd74dd",
    "two-pauses": "c65349b3a160d127623b189c93f868be8cf0b46e6766d8f9c39f1c4cfadc3794",
}
GOOD, ABSENT, BAD = "supported", "missing", "contradictory"
ERRORS = (KeyError, ValueError, TypeError, AttributeError, IndexError, StopIteration, Problem, ArithmeticError, RecursionError)


def require(condition):
    if not condition:
        raise ValueError("inconsistent evidence")


def earlier(name):
    """Load the historical recording and its separate claims. run() checks the original source pin."""
    require(name in KEPT)
    folder = Path(__file__).parent / "records"
    source = decode((folder / (name + ".json")).read_bytes())
    items = decode((folder / (name + ".facts.json")).read_bytes())
    require(key(items) == EXTRACTED[name])
    return source, items


def exact(left, right):
    return key(left) == key(right)  # Canonical JSON also distinguishes a boolean from an integer.


def matches(claimed, reference, kind, fields, index, last):
    """A source must support the entire fact at the point where it is claimed."""
    wanted = {k: v for k, v in fields.items() if v is not None}
    return index > last and exact(claimed, dict(wanted, kind=kind, ref=reference))


class Audit:
    def __init__(self, facts):
        self.facts = facts
        self.errors, self.gaps = set(), set()
        self.rows = [ABSENT] * len(facts)
        self.refs, self.last = defaultdict(deque), -1
        for pos, item in enumerate(facts):
            if isinstance(item.get("ref"), str):
                self.refs[item["ref"]].append(pos)
            else:
                self.missing("unreferenced-fact")
        self.current = None
        self.complete = False

    def missing(self, reason):
        self.gaps.add(reason)

    def conflict(self, reason):
        self.errors.add(reason)

    def expect(self, kind, *, missing=None, **fields):
        """Compare one obligation in order. No search for a more convenient reference later."""
        indices = self.refs[self.current["id"]]
        if not indices:
            self.conflict("omitted-fact")
            return
        index = indices.popleft()
        claimed = self.facts[index]
        if not matches(claimed, self.current["id"], kind, fields, index, self.last):
            self.rows[index] = BAD
            self.conflict("fact-source-mismatch")
        elif missing:
            self.missing(missing)
        else:
            self.rows[index] = GOOD
        self.last = max(self.last, index)

    def finish(self, judge, *, full):
        if self.complete:
            for index, fact in enumerate(self.facts):
                if not isinstance(fact.get("ref"), str):
                    self.conflict("extra-fact")
                    self.rows[index] = BAD
            for remaining in self.refs.values():
                for index in remaining:
                    self.conflict("extra-fact")
                    self.rows[index] = BAD
        if not self.facts:
            self.missing("no-facts")
        counts = Counter(self.rows)
        result = BAD if self.errors else ABSENT if self.gaps or counts[ABSENT] or not self.complete else GOOD
        out = dict(schema="factory.campaign-evidence/v1", judge=judge, independent=result,
                   facts={k: counts[k] for k in (GOOD, ABSENT, BAD)}, gaps=sorted(self.gaps),
                   contradictions=sorted(self.errors))
        if full:
            out["byFact"] = self.rows
        return out


def claims(document):
    """LAB's extractor supplies claims only. Never ask it what the independent answer should be."""
    from factory.campaign_rehearsal import reader
    if "facts" in document:
        items = document["facts"]
    elif not document.get("sources"):
        items = []
    else:
        items = reader.read(document["sources"])
    require(type(items) is list and all(type(x) is dict for x in items))
    return items


def judgment(document, items, audit):
    from factory.campaign_rehearsal import facts as language, scenarios
    name = document.get("scenario")
    declared = document.get("verdict")
    allowed = (scenarios.SHOWN, scenarios.MISSING, scenarios.BROKEN)
    out = dict(scenario=None, verdict="no scenario")
    if declared is not None:
        out["reported"] = declared if declared in allowed else "invalid"
    if "demonstrates" in document:
        out["reportedDemonstration"] = document["demonstrates"] is True
    if name is None:
        audit.missing("sequence-only")
    elif not isinstance(name, str) or name not in scenarios.SCENARIOS:
        audit.conflict("unknown-scenario")
    elif isinstance(document.get("run"), dict) and not {"approved", "answered"} <= language.FACTS.keys():
        # A later dated report needs its own judge. The installed vocabulary
        # cannot refute a result by failing to recognize a new kind of fact.
        out.update(scenario=name, verdict="unavailable")
        audit.missing("matching-judge")
    elif not items:
        out.update(scenario=name, verdict="unavailable")
        audit.missing("no-facts")
    else:
        out["scenario"] = name
        try:
            verdict = scenarios.judge(name, items)
            out["verdict"] = verdict["verdict"]
            for field in ("verdict", "broken", "sees"):
                if field in document and not exact(document[field], verdict[field]):
                    audit.conflict("different-judgment")
            if "counts" in document and not exact(document["counts"], language.counts(items)):
                audit.conflict("different-counts")
            if out["verdict"] != scenarios.SHOWN or verdict["gaps"]:
                audit.missing("scenario-not-shown")
        except ERRORS:
            audit.conflict("invalid-judgment")
    return out


def metadata(doc):
    versions = dict(doc["versions"])
    tree = versions.pop("tree", doc.get("tree"))
    require("tree" not in doc or doc["tree"] == tree)
    stand = doc.get("standIns", doc.get("stand_ins"))
    require(isinstance(stand, list) and all(isinstance(s, str) and s for s in stand))
    require("stand_ins" not in doc or stand == doc["stand_ins"])
    return dict(scenario=doc["scenario"], steps=doc.get("steps"), tree=tree, versions=versions,
                standIns=stand, at=doc.get("at"))


def joint_order(audit, source):
    """Check the two recorded orders. No inference of an effect from a later, unsupported format."""
    audit.missing("joint-comparison")
    run = source["run"]
    if run["played"] or metadata(source)["standIns"]:
        audit.missing("substitutions")
    if run["changed"]:
        audit.missing("reviewed-code")
    if run["stopped"] is not None:
        audit.missing("stopped-run")
    seen = set()
    work = writer = 0
    for position, row in enumerate(source["sources"]):
        ident = row["id"]
        require(isinstance(ident, str) and ident and ident not in seen)
        seen.add(ident)
        if "nth" in row:
            writer += 1
            require("seq" not in row and type(row["nth"]) is int and row["nth"] == writer
                    and type(row["inputs"]) is list)
        else:
            if ident.startswith("seen-"):
                require(ident == f"seen-{position}" and row["actor"] == {"id": "the rehearsal"})
            else:
                work += 1
            require(type(row["seq"]) is int and row["seq"] == work)
        if row["kind"] == "Cannot":
            audit.missing("unfinished-step")
    for index, fact in enumerate(audit.facts):
        if fact.get("kind") != "trouble" and fact.get("ref") not in seen:
            audit.rows[index] = BAD
            audit.conflict("unresolved-reference")


def run(claim, archive, pin, *, full=False, code=None, repository=None):
    """PIN is supplied separately by the reviewer. No path, verdict or selection in CLAIM can select evidence."""
    from .records import Records
    from .boundaries import Boundaries
    try:
        items = claims(claim)
    except ERRORS:
        audit = Audit([])
        audit.conflict("unreadable-claim")
        judge = judgment(claim, [], audit) if isinstance(claim, dict) else dict(scenario=None, verdict="unavailable")
        return audit.finish(judge, full=full)
    audit = Audit(items)
    judge = judgment(claim, items, audit)
    if not archive or not pin:
        audit.missing("no-independent-records")
        return audit.finish(judge, full=full)
    try:
        if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin) or key(archive) != pin:
            audit.conflict("archive-pin")
            return audit.finish(judge, full=full)
        require(archive.get("format") in (None, "campaign-evidence/1"))
        bundle = archive.get("format") == "campaign-evidence/1"
        source = archive["record"] if bundle else archive
        if not exact(metadata(source), metadata(claim)):
            audit.conflict("different-run")
        joint = isinstance(source.get("run"), dict)
        # A dated report's run description is distinct from the sidecar's run digest.
        if joint and not exact(claim.get("run"), source["run"]):
            audit.conflict("different-run")
        identifiers = ("repository",) if joint else ("run", "repository")
        if any(claim[k] != archive.get(k) for k in identifiers if k in claim):
            audit.conflict("different-run")
        if not exact(source["sources"], claim.get("sources")):
            audit.conflict("different-source-list")
        if not source["sources"]:
            audit.missing("no-independent-records")
        elif joint:
            reported = ("verdict", "demonstrates", "sees", "broken", "gaps", "counts")
            if ("facts" in source and not exact(items, source["facts"])) or any(
                    k in source and not exact(claim.get(k), source[k]) for k in reported):
                audit.conflict("different-report")
            joint_order(audit, source)
        else:
            bounds = Boundaries(audit, archive if bundle else {}, source, claim, code, repository)
            Records(audit, bounds).check(source["sources"])
            audit.complete = True
    except (OSError, subprocess.SubprocessError):
        audit.missing("unavailable-source")
    except ERRORS:
        audit.conflict("invalid-record")
    return audit.finish(judge, full=full)
