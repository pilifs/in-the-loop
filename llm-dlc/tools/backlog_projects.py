"""Read published project assessments without running the publisher or changing historical grades."""
from __future__ import annotations

from collections import Counter, defaultdict
import datetime
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import re

def _load_layout():
    spec = importlib.util.spec_from_file_location(
        "verification_layout", Path(__file__).resolve().parents[2] / "verification/layout.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


layout = _load_layout()

ERRORS = (ValueError, KeyError, TypeError, OSError, AttributeError)
BOTH = {"parent", "fix"}
JOB_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _read(path):
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError(f"expected an object in {path.name}")
    return value


def _digest(path, cache=None):
    key = str(path)
    if cache is not None and key in cache:
        return cache[key]
    value = sha256(path.read_bytes()).hexdigest()
    if cache is not None:
        cache[key] = value
    return value


def _local(root, path):
    base = os.path.realpath(root)
    resolved = os.path.realpath(os.path.join(base, path))
    prefix = base if base.endswith(os.sep) else base + os.sep
    if resolved != base and not resolved.startswith(prefix):
        raise ValueError("reference outside checkout")
    return Path(resolved)


def _timestamp(value: str):
    dt = datetime.datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc)


def _walk_reviews(projects: Path):
    if not projects.is_dir():
        return []
    found = []
    for current, dirs, files in os.walk(projects):
        dirs[:] = sorted(d for d in dirs if d != "runs")
        if "review.json" in files:
            found.append(Path(current) / "review.json")
    return sorted(found)


def _pair(review):
    pins = review["revisions"]
    return review["url"].lower(), review["kind"], pins["parent"], pins["fix"]


def _reviews(root, issues, pending, digests=None):
    projects = root / "verification/projects"
    for path in _walk_reviews(projects):
        source = path.relative_to(root).as_posix()
        try:
            review = _read(_local(root, path))
            if review["state"] != "reported":
                pending.append(source)
                continue
            pair = _read(_local(root, path.with_name("comparison.json")))
            if (_pair(review) != (pair["url"].lower(), pair["kind"], pair["before"], pair["after"])
                    or pair.get("assessment") != review.get("assessment")):
                raise ValueError("comparison and review identities disagree")
            if not isinstance(review["claims"], list) or not all(isinstance(v, str) and v for v in _pair(review)):
                raise ValueError("expected a pinned comparison and a claim list")
            plan = _local(root, path.with_name("plan.json"))
            if review.get("planSha256") and _digest(plan, digests) != review["planSha256"]:
                raise ValueError("plan digest differs from review")
            yield source, review, pair.get("submittedAt"), _read(plan) if plan.is_file() else {}
        except ERRORS as exc:
            issues.append(f"{source}: {exc}")


def matched(claim):
    sides = claim["sides"]
    return set(sides) == BOTH and all(s.get("kind") == "finite original JVM" and
                                      s.get("conclusion") == "matched" for s in sides.values())


def _check_setup(root, directory, review, digests=None):
    """Verify the single-review generalization shortlist using retained metadata alone."""
    hand = _read(_local(root, directory / "handoff.json"))
    dep = _read(_local(root, directory / "original-deployment.json"))
    if not all(hand[k] == dep[k] == review[k] for k in ("revisions", "url")):
        raise ValueError("setup comparison differs")
    lock = _local(root, hand["lock"])
    if not (hand["lock"] == review["setup"]["lock"]
            and hand["lockSha256"] == dep["inputLockSha256"] == _digest(lock, digests)
            and hand["jdk"] == dep["jdk"] == review["setup"]["jdk"]):
        raise ValueError("setup lock or JDK differs")
    key = dep["readiness"]
    tasks = [t for t in hand["tasks"] if t["receiptKey"] == key and t["job"] == dep["setupJob"]]
    if len(tasks) != 1 or not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("no unique setup task with matching readiness key")
    task = tasks[0]
    ready = _local(root, task["receipt"])
    receipt = _read(ready)
    level = task["level"]
    if not (receipt["key"] == key and receipt["state"] == "ready" and receipt["level"] == level
            and (level == "builds" or (level == "tests-run" and type(task["testsExecuted"]) is int and task["testsExecuted"] > 0))):
        raise ValueError("readiness or test evidence differs")
    job = task["job"]
    folder = layout.find_result(root, job) if isinstance(job, str) and JOB_ID.fullmatch(job) else None
    if not folder:
        raise ValueError("missing setup job result")
    path = _local(root, folder / "result.json")
    result = _read(path)
    if not (result["status"] == task["jobStatus"] == "passed" and result["id"] == job
            and _digest(path, digests) == task["jobReceiptSha256"]):
        raise ValueError("setup job result differs")
    if not (any(p.is_file() for p in (directory / "public/caller").rglob("*.java"))
            and (directory / "plan.json").is_file() and (directory / "public/runtime.json").is_file()):
        raise ValueError("missing public caller, registered plan or runtime")
    return level, [p.relative_to(root).as_posix() for p in (lock, ready, path)]


def _flags(claim, question):
    fields = [f"{side}.{key}" for side, value in claim["sides"].items()
              for key in ("kind", "conclusion", "outcome", "status", "formalConclusion")
              if value.get(key) == "open"]
    paired = claim.get("paired") or {}
    for key, value in (("verdict", claim.get("verdict")), ("paired.status", paired.get("status")),
                       ("qualified.verdict", question.get("verdict"))):
        if value == "open":
            fields.append(key)
    return fields


def _disposition(row):
    kinds = {v.get("kind") for v in row["sides"].values()}
    if row["general"]:
        if row["matchedIntentControl"] and not row["namedControlMatched"]:
            return "clarify", "Check the registered control before generalizing. A different control matched."
        if row.get("setupError"):
            return "setup", row["setupError"]
        if row["matchedIntentControl"]:
            return "strengthen", "Register a quantified property and retain the matching intent and control histories."
        return "reconcile", "Check the missing or contradicted intent and control observations before generalizing."
    if row["open"]:
        if row["evidenceClass"] == "lean-kernel/v1" and row["claim"] in (
                "broken-import-control", "substituted-wrapper", "xxh32-wrong-consumer",
                "divisor-86399", "stale-member", "changed-divisor"):
            return "control", "Keep the rejected application as a negative control and retain its first blocker."
        why = row["blocker"] or "Inspect the missing qualification or side evidence."
        if any(word in why.lower() for word in ("not applicable", "outside the registered", "missing import")):
            return "reconcile", why
        if any(word in why.lower() for word in ("setup", "readiness", "build the pinned", "resolve the original")):
            return "setup", why
        if any(field.endswith(".formalConclusion") for field in row["openFields"]):
            return "capability", why
        return ("capability" if row["role"] == "Formal obligation" else "reconcile"), why
    if any(s.get("qualified") == "bounded caller established by released bytecode transitions"
           for s in row["sides"].values()):
        return "conditional", "Keep the bounded transition proof with the stated bootstrap and allocation conditions."
    if kinds.intersection({"conditional compiled-step proof", "cyclic original-instruction refinement"}):
        return "conditional", "Keep the registered entry conditions and compiled scope."
    if row["role"].lower() == "control":
        return "control", "Keep the registered control and its observed outcomes."
    if any(v.get("conclusion") in ("unexpected difference", "refuted by original JVM")
           for v in row["sides"].values()) and not all(v.get("formalConclusion") for v in row["sides"].values()):
        return "clarify", "Review the contradicted prediction before strengthening it."
    if any(v.get("status") == "inapplicable" for v in row["sides"].values()):
        return "reconcile", "Keep the inapplicable side apart from qualified evidence."
    finite = {"finite original JVM", "original consumer observation", "original observation control"}
    if row["evidenceClass"] == "finite original JVM" or any(
            s.get("qualified") == "covered on the finite original JVM domain" for s in row["sides"].values()):
        return "strengthen", "Retain the finite conclusion separately from the outstanding general property."
    if kinds.intersection(finite) and not all(v.get("formalConclusion") for v in row["sides"].values()):
        return "strengthen", "The finite histories are evidence for a separately registered broader claim."
    return "decided", "Retain the reported answer at its recorded scope and evidence class."


def _row(root, source, review, plan, claim, q, single, matched_pair, digests=None):
    directory = (root / source).parent
    sides = claim["sides"]
    if not sides or not sides.keys() <= BOTH or not isinstance(claim["id"], str):
        raise ValueError("missing claim identity or unknown side")
    if any(key in q and q[key] != claim.get(key) for key in ("domain", "statement")):
        raise ValueError("qualified question differs from claim")
    flags = _flags(claim, q)
    paired = claim.get("paired") or {}
    stops = [q.get("firstOperation"), paired.get("firstOperation"), claim.get("blocker")]
    evidence = {source, str(directory.relative_to(root) / "comparison.json")}
    for name in ("plan.json", "handoff.json", "original-deployment.json", "public/runtime.json"):
        if (directory / name).is_file():
            evidence.add(str(directory.relative_to(root) / name))
    links = [paired.get("receipt"), q.get("pairedReceipt")]
    formal_q = q.get("formal") or {}
    for side, s in sides.items():
        target = s.get("targetQualification") or {}
        stops.extend([target.get("firstOperation"), s.get("checkerBlocker"), s.get("blocker"), s.get("firstBlocker"), s.get("firstOpen")])
        links.extend([s.get("receipt"), s.get("path"), s.get("admissionReceipt"), target.get("receipt"),
                      (formal_q.get(side) or {}).get("receipt")])
    for link in filter(None, links):
        if not isinstance(link, str) or Path(link).is_absolute():
            raise ValueError(f"reference outside checkout: {link}")
        path = _local(root, directory / link)
        if not path.is_file():
            raise ValueError(f"missing evidence {link}")
        evidence.add(path.relative_to(root).as_posix())
    general = claim["id"] == "general" and any("finite histories do not exhaust" in (v.get("blocker") or "")
                                              for v in sides.values())
    formal = (plan.get("route") or {}).get("formalAttempt") or {}
    formal = formal if formal.get("claim") == claim["id"] else {}
    setup = review.get("setup") or {}
    row = dict(id=f"project:{source}#{claim['id']}", source=source, url=review["url"], kind=review["kind"],
               revisions=review["revisions"], assessment=review.get("assessment"), claim=claim["id"],
               statement=claim["statement"], domain=claim.get("domain"), role=claim["role"],
               control=claim.get("control"), entry=formal.get("entry", plan.get("entry")), formal=formal,
               sides=sides, paired=paired, qualified=q, verdict=claim.get("verdict"),
               evidenceClass=claim.get("evidenceClass") or q.get("evidenceClass") or review.get("evidenceKind"),
               open=bool(flags), openFields=flags, blocker=next(filter(None, stops), None),
               general=general, matchedIntentControl=general and matched_pair, singleReview=single,
               candidate=None, setup={k: setup[k] for k in ("jdk", "lock") if k in setup}, successors=[])
    if general:
        controls = {c["id"] for c in review["claims"] if c["role"] == "Control" and matched(c)}
        row["namedControlMatched"] = row["control"] in controls and any(
            c["role"] == "Intent" and c.get("control") == row["control"] and matched(c)
            for c in review["claims"])
    if general and matched_pair and single:
        try:
            level, refs = _check_setup(root, directory, review, digests)
            row["setupLevel"] = level
            if row["namedControlMatched"]:
                row["candidate"] = level
            evidence.update(refs)
            row["setup"].update(readiness=refs[1], job=refs[2])
        except ERRORS as exc:
            row["setupError"] = str(exc)
    row["evidence"] = sorted(evidence)
    row["disposition"], row["reason"] = _disposition(row)
    return row


def collect(root: Path, issues: list[str], pending=None, reported=None) -> list[dict]:
    """One row per published claim. Later matching text suggests a review, never an automatic upgrade."""
    root = root.resolve()
    digests = {}
    reviews = list(_reviews(root, issues, pending if pending is not None else [], digests))
    counts = Counter(_pair(r) for _, r, _, _ in reviews)
    matches = defaultdict(list)
    rows = []
    for source, review, at, plan in reviews:
        if reported is not None:
            reported.append(source)
        try:
            claims = review["claims"]
            questions = {q["id"]: q for q in review.get("qualifiedQuestions", [])}
            claim_ids = {c["id"] for c in claims}
            if len(questions) != len(review.get("qualifiedQuestions", [])) or len(claim_ids) != len(claims):
                raise ValueError("duplicate claim or qualification ID")
            for ident in questions:
                if ident not in claim_ids:
                    issues.append(f"{source}: qualification {ident} has no registered claim")
            matched_pair = {"Intent", "Control"} <= {c["role"] for c in claims if matched(c)}
            key = _pair(review)
        except ERRORS as exc:
            issues.append(f"{source}: {exc}")
            continue
        try:
            parsed_at = _timestamp(at) if at is not None else None
        except (TypeError, ValueError, OverflowError):
            issues.append(f"{source}: invalid submittedAt, omitted from successor matching")
            parsed_at = None
        for claim in claims:
            try:
                row = _row(root, source, review, plan, claim, questions.get(claim["id"], {}),
                           counts[key] == 1, matched_pair, digests)
                if row.get("setupError"):
                    issues.append(f"{row['id']}: {row['setupError']}")
                if parsed_at is not None and row["domain"] and row["statement"]:
                    matches[(key, row["claim"], row["role"], row["statement"], row["domain"])].append((parsed_at, row))
                rows.append(row)
            except ERRORS as exc:
                issues.append(f"{source}#{claim['id']}: {exc}")
    for group in matches.values():
        for at, row in group:
            row["successors"] = sorted(other["id"] for later, other in group if later > at)
            if row["open"] and row["successors"]:
                row["disposition"] = "reconcile"
                row["reason"] = "Compare later assessment bindings and scope before retrying this claim."
    return rows
