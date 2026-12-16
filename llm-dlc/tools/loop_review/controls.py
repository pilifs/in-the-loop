"""Review stricter control requirements against the finite decisions in published project reviews."""
from collections import Counter, defaultdict, deque
from itertools import combinations
import json
from pathlib import Path
import re
import sys

from . import PORTABLE, bundle, digest, encode, files, impact
from . import finite_v1 as finite_review

INPUTS = "factory-control-inputs/v1"
SCHEMA = "factory-control-review/v1"
GUARDS = [
    dict(id="stable", label="Same prediction",
         description="The control predicts exactly the same outcome on parent and fix, including recorded effects."),
    dict(id="subject", label="Same subject",
         description="Question and control share the registered subject ID in this assessment."),
    dict(id="deployment", label="Same deployment",
         description="Both calls use the same deployment in their common observation file."),
    dict(id="anchor", label="Self-contained control",
         description="The named control points to itself for its own check."),
    dict(id="cascade", label="Follow dependencies",
         description="Reopen decisions whose control reopened, until no further decisions change."),
]
NAMES = [g["id"] for g in GUARDS]
SIDES = ("parent", "fix")
RECEIPT = re.compile(r"runs/([A-Za-z0-9][A-Za-z0-9_.+-]{0,159})/observations\.json")


def arguments(p):
    if not PORTABLE:
        p.add_argument("--rev", help="local Git commit (default December reference)")
        p.add_argument("--against-git", action="store_true", help="also compare supplied evidence to the original Git tree")
        p.add_argument("--save-evidence", type=Path, help="save the private review inventory and original reviews")
        p.add_argument("--source", type=Path, help="run a trusted local finite_review.py in a separate process")
        p.add_argument("--record", type=Path, help="new private file for the signed --source exchange")
    p.add_argument("--witness", nargs=2, metavar=("FILE", "FINGERPRINT"),
                   help="check a signed exchange without executing the enclosed candidate")
    p.add_argument("--draft-rule", type=Path, help="write the selected direct checks as a proposed finite_review.py")
    p.add_argument("--evidence", nargs=2, required=PORTABLE, metavar=("FILE", "SHA256"),
                   help="check the original review inventory against an independent pin")
    p.add_argument("--require", action="append", choices=[*NAMES, "none"],
                   help="control requirements to combine (default stable)")
    p.add_argument("--allow", action="append", default=[], metavar="ROLE",
                   help="declare that decisions in this role may reopen (repeatable)")
    p.add_argument("--check", action="store_true", help="fail if a decision reopens outside the declared roles")
    p.add_argument("--expect", help="require this digest of the full comparison including the initial selection")
    p.add_argument("--html", type=Path, help="write the interactive private comparison to a new file")
    p.add_argument("--json", action="store_true", help="print all decisions and all alternatives")


def _capture(revision):
    from . import ROOT, capture
    bundle._hex(revision, 40)
    tree = capture.LocalTree(ROOT, revision)
    available = set(tree.list_paths("verification/projects"))
    paths = sorted(p for p in available if p.endswith("/review.json"))
    data = tree.read_many(paths)
    if tree.sha != revision or set(data) != set(paths):
        raise ValueError("incomplete project review inventory")
    reviews = {p: data[p].decode() for p in paths}
    wanted = set()
    for path, text in reviews.items():
        doc = json.loads(text)
        claims = {c["id"]: c for c in doc.get("claims", [])} if doc.get("qualifiedQuestions") else {}
        for q in doc.get("qualifiedQuestions", []):
            c = claims.get(q["id"])
            if not _outside(q, c):
                wanted.update(path[:-len("review.json")] + row["receipt"] for row in c["sides"].values()
                              if RECEIPT.fullmatch(row.get("receipt") or ""))
    if not wanted <= available:
        raise ValueError("missing an observation file cited by a finite grade")
    originals = tree.read_many(sorted(wanted))
    if originals.keys() != wanted:
        raise ValueError("incomplete observation inventory")
    return dict(schema=INPUTS, revision=revision, reviews=reviews,
                observations={p: originals[p].decode() for p in sorted(wanted)})


def _agrees(expected, observed):
    # Replay public_comparison.agrees for the exact effects or a list of return fragments.
    if "contains" not in expected:
        return encode(expected) == encode(observed)
    if (not isinstance(expected["contains"], list) or not expected["contains"]
            or not all(isinstance(s, str) and s for s in expected["contains"])):
        raise ValueError("invalid return fragments")
    return (isinstance(observed.get("return"), str)
            and all(part in observed["return"] for part in expected["contains"])
            and all(encode(observed.get(k)) == encode(v) for k, v in expected.items() if k != "contains"))


def _trials(raw):
    doc = json.loads(raw)
    if doc["schema"] != "public-observations/v1":
        raise ValueError("expected public observations")
    trials = {}
    for name, d in doc["deployments"].items():
        for row in d["observations"]:
            k = (name, row["id"], row["side"])
            if k in trials:
                raise ValueError("ambiguous observation within one deployment")
            trials[k] = row
    default = next(iter(doc["deployments"])) if len(doc["deployments"]) == 1 else None
    return digest(raw.encode()), default, trials


def _graded(c, q, subjects, records):
    if (any(encode(q.get(k)) != encode(c.get(k)) for k in
            ("role", "statement", "domain", "basis", "falsifier", "control", "expected"))
            or subjects[c["subjectId"]] != q["subject"] or set(q["sides"]) != set(SIDES)):
        raise ValueError("published question differs from its registration")
    _, default, trials = records
    deployment = c.get("deployment", default)
    for side in SIDES:
        row, result = c["sides"][side], q["sides"][side]
        expected, observed = c["expected"][side], row["observation"]
        grade = "matched" if _agrees(expected, observed) else "unexpected difference"
        trial = trials.get((deployment, q["id"], side))
        if (not trial or trial.get("bindingBlocker") or encode(trial["outcome"]) != encode(observed)
                or trial["prediction"] != ("matched" if grade == "matched" else "refuted")
                or row.get("deployment", deployment) != deployment
                or row["claim"] != q["id"] or row["side"] != side or grade != row["conclusion"]
                or grade != result["outcome"] or encode(observed) != encode(result["observed"])
                or not row["receipt"] or row["receipt"] != result["receipt"]):
            raise ValueError(f"{q['id']} on {side} differs from its reported observation or grade")
    return deployment


def _outside(q, c):
    if q["verdict"] == "open":
        return "Already open"
    if not c:
        return "No finite registration"
    if q.get("formal") or q.get("pairedFormal") or q.get("pairedReceipt") or c.get("paired"):
        return "Formal or paired evidence"
    if (set(c.get("sides") or {}) != set(SIDES) or set(c.get("expected") or {}) != set(SIDES)
            or any(r.get("kind") != "finite original JVM" or "observation" not in r for r in c["sides"].values())):
        return "Outside the two finite grades"
    return None


def _rows(case, raw, observations, calls):
    doc = json.loads(raw)
    pin = digest(raw.encode())
    questions = doc.get("qualifiedQuestions", [])
    if not questions:
        return
    qs = {q["id"]: q for q in questions}
    claims = {c["id"]: c for c in doc["claims"]}
    routing = doc.get("routing", {}).get("rows", [])
    subjects = {r["id"]: r["subject"] for r in routing}
    if (len(subjects) != len(routing) or len(questions) != len(qs) or len(doc["claims"]) != len(claims)
            or doc["schema"] != "project-pr-review/v1"):
        raise ValueError("ambiguous or unsupported project review")
    opened = {}
    for key, q in qs.items():
        claim = claims.get(key)
        record = dict(case=case, reviewSha256=pin, id=key, role=q["role"], statement=q["statement"],
                      subject=q.get("subject"), verdict=q["verdict"], control=q.get("control"),
                      evidenceClass=q.get("evidenceClass"), gap=_outside(q, claim))
        if record["gap"]:
            yield record
            continue
        name = claim.get("control")
        control, cq = claims.get(name), qs.get(name)
        if not cq or _outside(cq, control):
            yield dict(record, gap="No comparable finite control")
            continue
        if len({s["receipt"] for c in (claim, control) for s in c["sides"].values()}) != 1:
            yield dict(record, gap="Multiple observation receipts")
            continue
        receipt = claim["sides"]["parent"]["receipt"]
        match = RECEIPT.fullmatch(receipt)
        if not match:
            yield dict(record, gap="Outside public observation receipts")
            continue
        attempt, = [a for a in doc["attempts"] if a["job"] == match[1]]
        if (doc["state"] != "reported" or attempt["state"] not in ("collected", "recorded-elsewhere")
                or attempt["status"] != "passed" or attempt["fulfillment"]["state"] != "fulfilled"):
            raise ValueError("a finite grade needs a fulfilled attempt in the reported assessment")
        bundle._hex(attempt["receiptSha256"])
        path = case + "/" + receipt
        if path not in opened:
            opened[path] = _trials(observations[path])
        source = opened[path]
        deployment = _graded(claim, q, subjects, source)
        control_deployment = _graded(control, cq, subjects, source)
        baseline = finite_review.qualify(claim, control, _agrees)
        verdicts = {s: r["finiteVerdict"] for s, r in q["sides"].items() if "finiteVerdict" in r}
        if baseline.verdict != q["verdict"] or baseline.sides != verdicts:
            raise ValueError(f"{case} · {key} · recorded finite decision differs from replay")
        expected = control["expected"]
        checks = dict(stable=encode(expected["parent"]) == encode(expected["fix"]),
                      subject=claim["subjectId"] == control["subjectId"], deployment=deployment == control_deployment,
                      anchor=control.get("control") == name)
        failed = [k for k, ok in checks.items() if not ok]
        # Every conjunction has just two possible effects at this boundary.
        # A missing control must actually reopen the question under the publisher's rule.
        if finite_review.qualify(claim, None, _agrees).verdict != "open":
            raise ValueError("withholding the named control did not reopen the claim")
        if calls is not None:
            calls[case, key] = (claim, control)
        yield dict(record, domain=q["domain"], controlSubject=cq["subject"], controlNames=cq["control"],
                   job=attempt["job"], receiptSha256=attempt["receiptSha256"],
                   retained=bool(attempt.get("retainedFrom")), reused=bool(attempt.get("reusedObservations")),
                   subjectId=claim["subjectId"], controlSubjectId=control["subjectId"], observationsSha256=source[0],
                   deployment=deployment, controlDeployment=control_deployment,
                   controlStatement=cq["statement"], expected=q["expected"], controlExpected=expected,
                   sides=q["sides"], controlSides=cq["sides"], failures=failed)


def _dependents(rows):
    """A control can be shared or mutually checked. Scope every edge to one assessment."""
    index = {(r["case"], r["id"]): i for i, r in enumerate(rows) if not r["gap"]}
    users = defaultdict(list)
    for (case, _), i in index.items():
        key = case, rows[i]["control"]
        if key not in index:
            raise ValueError("a graded control lacks an independently replayable decision")
        users[index[key]].append(i)
    return users


def _choice(rows, users, require, allowed):
    paths = {i: [i] for i, r in enumerate(rows) if not r["gap"] and not require.isdisjoint(r["failures"])}
    direct = len(paths)
    if "cascade" in require:
        queue = deque(paths)
        while queue:
            control = queue.popleft()
            for i in users[control]:
                if i not in paths:
                    paths[i] = [i, *paths[control]]
                    queue.append(i)
    unknown = sum(bool(r["gap"]) for r in rows)
    surprises = [i for i in sorted(paths) if rows[i]["role"] not in allowed]
    return dict(require=[k for k in NAMES if k in require], preserved=len(rows)-unknown-len(paths),
                intended=len(paths)-len(surprises), unexpected=len(surprises), unknown=unknown, changed=len(paths),
                refutations=sum(rows[i]["verdict"] == "refuted" for i in paths), indirect=len(paths)-direct,
                assessments=len({rows[i]["case"] for i in paths}), first=min(paths, default=None),
                firstUnexpected=next(iter(surprises), None), reopened={str(k): path for k, path in paths.items()})


def compare(data, sha, require, allowed, *, calls=None):
    bundle._hex(data["revision"], 40)
    if (set(data) != {"schema", "revision", "reviews", "observations"} or data["schema"] != INPUTS
            or not data["reviews"] or digest(encode(data)) != sha):
        raise ValueError("invalid project review inventory")
    rows = []
    for path, raw in sorted(data["reviews"].items()):
        if not path.startswith("verification/projects/") or not path.endswith("/review.json"):
            raise ValueError("invalid project review path")
        rows.extend(_rows(path.removesuffix("/review.json"), raw, data["observations"], calls))
    if not rows or not any(r["gap"] is None for r in rows):
        raise ValueError("no eligible finite questions")
    roles = {r["role"] for r in rows if not r["gap"]}
    if not allowed <= roles or any(not re.fullmatch("[A-Za-z][A-Za-z -]*", r) for r in allowed):
        raise ValueError("choose an assessed role from " + ", ".join(sorted(roles)))
    users = _dependents(rows)
    choices = [_choice(rows, users, set(group), allowed)
               for n in range(len(NAMES) + 1) for group in combinations(NAMES, n)]
    selected, = [i for i, c in enumerate(choices) if set(c["require"]) == require]
    scored = [r for r in rows if not r["gap"]]
    report = dict(schema=SCHEMA, revision=data["revision"], evidenceSha256=sha,
                  ruleSha256=files.source_digest(finite_review), readerSha256=files.source_digest(sys.modules[__name__]),
                  reviews=len(data["reviews"]), withQuestions=len({r["case"] for r in rows}),
                  jobs=len({r["job"] for r in scored}), assessments=len({r["case"] for r in scored}),
                  retained=sum(r["retained"] for r in scored), reused=sum(r["reused"] for r in scored),
                  gaps=dict(Counter(r["gap"] for r in rows if r["gap"])),
                  allow=sorted(allowed), selected=selected, guards=GUARDS, choices=choices, rows=rows)
    return seal(report)


def seal(report):
    # One content digest covers all alternatives. Bind each possible starting view separately.
    body = digest(encode({k: v for k, v in report.items() if k != "selected"}))
    report["comparisonSha256"] = body
    report["choices"] = [dict(c, sha256=digest(encode([report["schema"], body, i])))
                         for i, c in enumerate(report["choices"])]
    return report


def describe(report, choice):
    counts = choice["preserved"] + choice["changed"]
    print(f"{counts:,}/{len(report['rows']):,} published questions assessed on {report['jobs']} observation jobs "
          f"across {report['assessments']} assessments · {choice['unknown']} outside scope")
    for gap, n in report["gaps"].items():
        print(f"  {n} · {gap}")
    print("Require", ", ".join(choice["require"]) or "none", "· Reopening allowed for",
          ", ".join(report["allow"]) or "no roles")
    print(f"{choice['preserved']} preserved · {choice['intended']} intended · {choice['unexpected']} unexpected · "
          f"{choice['indirect']} indirect · {choice['refutations']} refutations would reopen")
    if choice["first"] is not None:
        rows = report["rows"]
        for label, i in (("First change", choice["first"]), ("First unexpected", choice["firstUnexpected"])):
            if i is None or label == "First unexpected" and i == choice["first"]:
                continue
            path = choice["reopened"][str(i)]
            failed = [g for g in rows[path[-1]]["failures"] if g in choice["require"]]
            print(label, "·", rows[i]["case"], "·", " → ".join(rows[j]["id"] for j in path),
                  "· named control", rows[path[-1]]["control"], "·", ", ".join(failed))
    if "implementation" in report:
        from . import control_source
        control_source.describe(report, choice)
    print("Evidence SHA-256", report["evidenceSha256"])
    print("Comparison with this selection · SHA-256", choice["sha256"])
    print("No project verdicts changed.")


def run(args, offline):
    require = set(args.require or ["stable"])
    if "none" in require:
        if len(require) != 1:
            raise ValueError("use --require none by itself")
        require.clear()
    revision = getattr(args, "rev", None)
    against = getattr(args, "against_git", False)
    importing = against or not args.evidence
    source, record = getattr(args, "source", None), getattr(args, "record", None)
    if bool(source) != bool(record) or source and args.witness:
        raise ValueError("run --source with --record or replay a --witness separately")
    if source and args.expect:
        raise ValueError("each recording has a fresh witness key, use --expect when replaying with --witness")
    if not importing and not source:
        sys.addaudithook(offline)
    if args.evidence:
        bundle._hex(args.evidence[1])
        data, sha = files.read(*args.evidence)
        if revision and revision != data["revision"]:
            raise ValueError("project inventory belongs to another commit")
        if against and digest(encode(_capture(data["revision"]))) != sha:
            raise ValueError("project inventory differs from the pinned Git commit")
    else:
        data = _capture(revision or impact.REVISION)
        sha = digest(encode(data))
    if importing and not source:
        sys.addaudithook(offline)
    calls = {} if source or args.witness else None
    report = compare(data, sha, require, set(args.allow), calls=calls)
    failed = False
    if calls is not None:
        from . import control_source
        failed = control_source.review(report, data, calls, source, record, args.witness, offline)
    choice = report["choices"][report["selected"]]
    if args.expect is not None and choice["sha256"] != args.expect:
        raise ValueError("control comparison differs from the supplied digest")
    if args.draft_rule:
        from . import control_source
        files.put(args.draft_rule, control_source.draft(choice["require"]))
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, data)
    if args.html:
        from . import controls_page
        files.put(args.html, controls_page.render(report, choice["sha256"]).encode())
    if args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        describe(report, choice)
    return int(failed or args.check and bool(choice["unexpected"]))
