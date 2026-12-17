"""Fork proof launches and follow shared setup receipts to jobs and published JVM questions."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import PORTABLE, bundle, digest, encode, files, phase_replay, projection
from .dependencies import Index

REFERENCE = "b5689bec87d1f5b3fe8c00278c917a775873a466012b279edd5532602ab73b1d"
ROUND_SCHEMA = "factory-round-inputs/v1"
ROUND_REFERENCE = "d01679af1bfe9292ae9baa38da6c997e49d18db793b4e708a5f55a3a29e90266"
BLOCKED = ("fresh", "dependent")
STUDY = dict(rosterSha256="e7da8947806eaa8a7202e314b1a6b27b18690747b981b7d214eae0c6669f5004",
             costsSha256="10e5b6a79f4aa83aecbc6d877e207f4106d1af939df30865852d4e8e52518360")


def study_gap(evidence):
    """Only the exact pair supplies reconstructed settings and historical charges."""
    for field in STUDY:
        if field not in evidence:
            raise ValueError("missing transfer study inventory")
        if evidence[field] is not None:
            bundle.unhex(evidence[field])
    if any(evidence[field] is None for field in STUDY):
        return "incomplete transfer study at this revision"
    if any(evidence[field] != pin for field, pin in STUDY.items()):
        return "different transfer study at this revision"
    return None


def arguments(p):
    if not PORTABLE:
        p.add_argument("--rev", help="reimport from this exact local commit instead of the reference cache")
        p.add_argument("--save-evidence", type=Path, help="write the private projection for offline comparison")
    p.add_argument("--evidence", nargs=2, metavar=("FILE", "SHA256"), required=PORTABLE,
                   help="use this independently pinned projection")
    p.add_argument("--rounds", action="store_true", help="include reconstructed requests in the December reference cohort")
    p.add_argument("--survey", action="store_true", help="compare every supported launch edit independently")
    p.add_argument("--stage", choices=phase_replay.STAGES, help="stage for the effort change")
    p.add_argument("--effort", help="proposed effort setting")
    p.add_argument("--generation", help="restrict the edit to this full generation digest")
    p.add_argument("--brief", type=Path, help="replace a frozen brief at setup, or check the exact bytes of a saved edit")
    p.add_argument("--branch", type=Path, help="reproduce this saved fork and require identical results")
    p.add_argument("--save", type=Path, help="save this fork without any prompt text")
    p.add_argument("--html", type=Path, help="write a private offline comparison")
    p.add_argument("--expect", help="require this digest of the whole review")
    p.add_argument("--check", action="store_true", help="fail if any published question loses a cited request")
    p.add_argument("--json", action="store_true", help="show the complete review")


def _inputs(args):
    if args.evidence:
        path, pin = args.evidence
        bundle.unhex(pin)
        data, _ = files.read(path, pin)
        if digest(encode(data)) != pin:
            raise ValueError("noncanonical proof inputs")
        if not getattr(args, "rev", None):
            return data
    from . import fork_capture, impact
    if args.rev:
        bundle.unhex(args.rev, 40)
        imported = fork_capture.at(args.rev, rounds=args.rounds)
        if args.evidence and encode(imported) != encode(data):
            raise ValueError("proof inputs differ from Git")
        return imported
    import immutable
    reference = ROUND_REFERENCE if args.rounds else REFERENCE
    path = Path.home() / ".cache/in-the-loop/loop-review" / (reference + ".loop")
    if not path.exists():
        print(f"Importing proof inputs at {impact.REVISION} from local Git…", file=sys.stderr)
        raw = encode(fork_capture.at(impact.REVISION, rounds=args.rounds))
        if digest(raw) != reference:
            raise ValueError("proof inputs differ from the reference cohort")
        immutable.publish(path, reference.encode() + b"\n" + raw + b"\n")
    return files.read(path, reference)[0]


def _check_charge(row):
    """A missing handoff can coexist with a real charge. Always bind it to the invocation."""
    cost, stage = row["cost"], row["stage"]
    if not isinstance(cost, dict) or not isinstance(row.get("invocation"), dict):
        raise ValueError("unbound phase charge")
    bundle.unhex(cost.get("promptSha256"))
    bundle.unhex(cost.get("baseCommit"), 40)
    if (cost.get("run") != row["run"] or cost.get("stage") != stage or not row["finish"]
            or "launchChoice" in row or row.get("effortReceipt")
            or any(not isinstance(cost.get(k), str) or cost[k] != row["invocation"].get(k)
                   for k in ("model", "client", "effort"))
            or any(type(cost.get(k)) is not int or cost[k] < 0 for k in ("legs", "reservedCents", "reportedCents"))
            or not cost["legs"]):
        raise ValueError("unbound phase charge")
    if stage != "generate":
        bundle.unhex(cost.get("planSha256"))
        if cost["planSha256"] != row.get("planSha256") or cost["baseCommit"] != row.get("planRevision"):
            raise ValueError("unbound phase charge")


def _check_launches(launches):
    """Bind each stage to one start and one finite set of client planner answers."""
    ordered = []
    menus, generations, briefs, seen = {}, {}, {}, set()
    for r in launches:
        if {"after", "before", "briefChanged", "outcome", "blockedBy", "historicalFinish",
                "jobs", "proposed", "sessionBlock"}.intersection(r):
            raise ValueError("derived review fields on a launch input")
        case, gen, stage, run = r["case"], r["generation"], r["stage"], r["run"]
        bundle.unhex(gen)
        if generations.setdefault(gen, case) != case or run in seen:
            raise ValueError("ambiguous generation or phase producer")
        seen.add(run)
        index = phase_replay.STAGES.index(stage)
        predecessor = index - 1
        if r.get("reusedSetup") is True:
            if stage != "domain":
                raise ValueError("only domain can reuse a setup")
            predecessor = 0
        if index and (not ordered or ordered[-1] != (case, gen, predecessor)):
            raise ValueError("missing preceding phase")
        ordered.append((case, gen, index))
        for action in ("start", "finish"):
            key = digest(encode([run, stage, action, None]))
            if r[action] != f"{case}/assembly/{gen}/{key}.json" and (action == "start" or r[action] is not None):
                raise ValueError(f"unexpected {action} locator for {run}")
        if "briefSha256" in r:
            sha = r["briefSha256"]
            bundle.unhex(sha)
            if (stage == "generate" or r["brief"] != f"{case}/assembly/{gen}/brief.md"
                    or briefs.setdefault(gen, sha) != sha):
                raise ValueError(f"inconsistent frozen brief for {run}")
        if "cost" in r:
            _check_charge(r)
        if r.get("gap"):
            continue
        bundle.unhex(r["contextSha256"])
        if stage != "generate":
            bundle.unhex(r["briefSha256"])
            bundle.unhex(r["planSha256"])
        if stage == "domain" and not r.get("tasks"):
            raise ValueError("missing setup handoff")
        if "launchChoice" in r:
            choice = dict(schema="proof-launch-choice/v1", requested=r["requested"], selectedInvocation=r["invocation"],
                          planSha256=r.get("planSha256"))
            if digest(encode(choice)) != r["launchChoice"]:
                raise ValueError("phase differs from the queue's launch choice")
        elif "cost" not in r and not r.get("effortReceipt") and "round" not in r:
            raise ValueError("missing invocation source")
        choices = r["choices"]
        key = stage, encode(r["requested"])
        prior = menus.setdefault(key, choices)
        if (prior is not choices and encode(prior) != encode(choices)
                or encode(choices.get(r["requested"]["effort"])) != encode(r["invocation"])
                or any(v["client"] != r["invocation"]["client"] or v["model"] != r["invocation"]["model"]
                       or v["client"] != "agy" and v["effort"] != level for level, v in choices.items())):
            raise ValueError("inconsistent invocation choices")
    if not ordered or ordered != sorted(set(ordered)):
        raise ValueError("empty, unordered or repeated launches")

    def invoke(request, stage, level):
        choices = menus[stage, encode(request)]
        if level not in choices:
            raise ValueError(f"unsupported {stage} effort {level}")
        return choices[level]

    return invoke


def _match(jobs, rows):
    by_phase = {(r["case"], r["generation"], r["run"]): r for r in rows}
    owners = {}
    for r in rows:
        r["jobs"] = []
    for j in jobs.values():
        scope = j["scope"]
        # Cited setup receipts can have no phase owner. Check them too.
        if scope or j.get("receiptSha256") is not None:
            projection.check_result(j)
        if j["gap"] and j.get("receiptSha256") is not None:
            raise ValueError("unsupported job has a result")
        if not scope:
            continue
        owner = by_phase.get((scope["case"], scope["generation"], scope["producer"]))
        if owner is None:
            continue
        bundle.unhex(j["specSha256"])
        if not j["gap"]:
            for field in ("manifestSha256", "receiptSha256"):
                bundle.unhex(j[field])
            bundle.unhex(j["sourceCommit"], 40)
        owners[j["id"]] = owner
        owner["jobs"].append(j)
    return owners


def _pass(jobs, key, receipt):
    bundle.unhex(receipt)
    if key not in jobs or jobs[key]["status"] != "passed" or jobs[key]["receiptSha256"] != receipt:
        raise ValueError(f"unmatched collected pass for {key}")


def _shared(jobs, owners, rows):
    """Bind handoffs by receipt, even when the consumer sorts before its provider."""
    shared = []
    for r in rows:
        if not r.get("tasks"):
            continue
        if r["stage"] != "domain":
            raise ValueError("setup tasks on a non-domain launch")
        prior = []
        for task in r["tasks"]:
            key = task["job"]
            _pass(jobs, key, task["sha256"])
            if owner := owners.get(key):
                if owner["stage"] != "setup":
                    raise ValueError("domain handoff cites a non-setup phase")
                if owner["generation"] != r["generation"]:
                    prior.append("job/" + key)
        if prior:
            shared.append(prior)
    return shared


def _project(nodes, rows, markers):
    """Render one primary blocker for each launch. Retain earlier legs as separate observations."""
    edits = ["phase/" + r["run"] for r in rows if r["outcome"] == "fresh"]
    affected = Index(nodes).explain(edits, markers)
    by_run = {r["run"]: r for r in rows}
    for key, cause in affected.items():
        node = nodes[key]
        if node["kind"] != "phase" or not cause.via.startswith("job/"):
            continue
        # Name the setup that supplied the task, even if its own input changed first.
        row = by_run[node["run"]]
        setup = affected[cause.via].via
        row.update(outcome="dependent", blockedBy=nodes[setup]["run"], historicalFinish=None)
    for key in markers:
        if key not in affected:
            continue
        node = nodes[key]
        row = by_run[node["run"]]
        first = nodes[affected[key].first]
        if node["run"] != first["run"] and "sessionBlock" not in row:
            row.update(outcome="dependent", historicalFinish=None, blockedBy=first["run"],
                       sessionBlock=dict(leg=node["leg"], commit=node["commit"]))
    for row in rows:
        if row["outcome"] == "dependent":
            row.pop("after", None)
            row.pop("proposed", None)
    return affected


def _round_summary(rows, questions, summary):
    inferred = [r["round"] for r in rows if "round" in r]
    blocked = [r["round"] for r in rows if "round" in r and r["outcome"] in BLOCKED]
    prior = [[w["job"] for w in q["workers"] if "prior" in w] for q in questions]
    return dict(reconstructed=len(inferred), recorded=summary["invocations"]-len(inferred),
                shared=sum(r["shared"] for r in inferred), sessionBlocked=sum("sessionBlock" in r for r in rows),
                reportedMicros=sum(r["reportedMicros"] for r in inferred), legs=sum(r["legs"] for r in inferred),
                turns=sum(r["turns"] for r in inferred), blockedMicros=sum(r["reportedMicros"] for r in blocked),
                blockedPhases=len(blocked), priorJobs=len({key for group in prior for key in group}),
                priorQuestions=sum(bool(group) for group in prior),
                retainedJobs=sum(bool(j.get("retained")) for r in rows for j in r["jobs"]),
                publicationOnly=sum(bool(q.get("publicationOnly")) for q in questions))


def _work(evidence, rows, summary):
    ids = [j["id"] for j in evidence["jobs"]]
    if type(evidence["questionsTotal"]) is not int or len(evidence["questions"]) > evidence["questionsTotal"]:
        raise ValueError("inconsistent question inventory")
    if type(evidence["jobsTotal"]) is not int or not ids or ids != sorted(set(ids)) or len(ids) > evidence["jobsTotal"]:
        raise ValueError("empty, repeated or unordered jobs")
    jobs = {j["id"]: dict(j, questions=[], state="unknown") for j in evidence["jobs"]}
    owners = _match(jobs, rows)
    shared = _shared(jobs, owners, rows)
    nodes = {"job/" + key: dict(kind="job", needs=[]) for key in jobs}
    markers = phase_replay.link(nodes, rows, evidence.get("session", ()))
    affected = _project(nodes, rows, markers)
    summary.update(sharedHandoffs=len(shared), blockedHandoffs=sum(any(k in affected for k in keys) for keys in shared),
                   first=next((r["run"] for r in rows if r["outcome"] == "fresh"), None),
                   counts=dict(Counter(r["outcome"] for r in rows)),
                   finishes=sum(bool(r["historicalFinish"]) for r in rows))
    linked = [jobs[key] for key in owners]
    for j in linked:
        owner = owners[j["id"]]
        if "job/" + j["id"] in affected:
            j["state"] = "blocked"
        elif "sessionBlock" in owner and not j["gap"]:
            j.update(state="available", retained=True)
        elif owner["outcome"] == "preserved" and not j["gap"]:
            j["state"] = "available"
    blocked = [j for j in linked if j["state"] == "blocked"]
    summary["jobs"] = dict(total=evidence["jobsTotal"], labelled=sum(bool(j["scope"]) for j in jobs.values()),
                           missing=sum(bool(j["gap"]) for j in linked), blockedPasses=sum(j["status"] == "passed" for j in blocked),
                           blockedSeconds=round(sum(j["wall"] or 0 for j in blocked), 3), **_counts(linked))
    costs = [r["cost"] for r in rows if "cost" in r]
    lost = [r["cost"] for r in rows if "cost" in r and r["outcome"] in BLOCKED]
    summary["costs"] = dict(phases=len(costs), legs=sum(c["legs"] for c in costs), blockedPhases=len(lost),
                            reportedCents=sum(c["reportedCents"] for c in costs),
                            blockedCents=sum(c["reportedCents"] for c in lost))
    questions, seen = [], set()
    # Distinguish a lost comparable path from a definite blocker on an already incomplete path.
    missing = {key for key, j in jobs.items() if key not in owners or owners[key].get("gap") or j["gap"]}
    incomplete = 0
    for q in evidence["questions"]:
        identity = q["case"], q["id"]
        if identity in seen:
            raise ValueError("repeated question in one review")
        seen.add(identity)
        bundle.unhex(q["reviewSha256"])
        roles = [w["role"] for w in q["workers"]]
        if roles.count("measurement") != 1 or not any(role.startswith("setup · ") for role in roles):
            raise ValueError("incomplete JVM path")
        workers = []
        for w in q["workers"]:
            job = w["job"]
            _pass(jobs, job, w["receiptSha256"])
            owner = owners.get(job, {})
            # A setup pass can be fixed at this particular admission without assigning the job to a phase.
            state = "available" if "prior" in w else jobs[job]["state"]
            workers.append(dict(w, run=owner.get("run"), stage=owner.get("stage"), generation=owner.get("generation"),
                                state=state))
        if not any(w["run"] for w in workers):
            continue
        states = {w["state"] for w in workers}
        state = "blocked" if "blocked" in states else "unknown" if "unknown" in states else "available"
        if publication := q.get("publication"):
            if nodes["phase/" + publication["run"]]["last"] in affected:
                q = dict(q, publicationOnly=state == "available")
                state = "blocked"
        if state == "blocked" and any(w["job"] in missing and "prior" not in w for w in workers):
            incomplete += 1
        for w in workers:
            jobs[w["job"]]["questions"].append(len(questions))
        questions.append(dict(q, state=state, workers=workers))
    summary["questions"] = dict(total=evidence["questionsTotal"], checked=len(seen), alreadyUnknown=incomplete, **_counts(questions),
                                blockedRefutations=sum(q["verdict"] == "refuted" and q["state"] == "blocked" for q in questions))
    if "session" in evidence:
        summary["rounds"] = _round_summary(rows, questions, summary)
    return questions, nodes


def _counts(rows):
    counts = Counter(r["state"] for r in rows)
    return dict(linked=len(rows), **{k: counts[k] for k in ("available", "blocked", "unknown")})


def review(evidence, **proposal):
    return replay(evidence, **proposal)[0]


def replay(evidence, *, stage=None, effort=None, generation=None, replacementBriefSha256=None):
    """Return the portable report and the exact dependency projection used to check it."""
    pin = digest(encode(evidence))
    if evidence["schema"] == ROUND_SCHEMA:
        # One reviewed, closed cohort. An edited projection cannot grant itself inferred settings or fixed inputs.
        if pin != ROUND_REFERENCE:
            raise ValueError("round inputs differ from the reviewed cohort")
    elif (evidence["schema"] != "factory-proof-inputs/v1" or "session" in evidence
          or any("round" in r or "sessionBlock" in r for r in evidence["launches"])
          or any("boundary" in j or "retained" in j for j in evidence["jobs"])
          or any("publication" in q or "publicationOnly" in q for q in evidence["questions"])
          or any("prior" in w for q in evidence["questions"] for w in q["workers"])):
        raise ValueError("unknown proof inputs")
    bundle.unhex(evidence["revision"], 40)
    for field in ("historySha256", "questionEvidenceSha256"):
        bundle.unhex(evidence[field])
    if generation is not None:
        bundle.unhex(generation)
    if replacementBriefSha256 is not None:
        bundle.unhex(replacementBriefSha256)
        if generation is None or effort is not None or stage != "setup":
            raise ValueError("edit the brief at setup in one generation")
    elif (effort is None) != (stage is None) or stage is not None and (stage not in phase_replay.STAGES or not effort):
        raise ValueError("choose both --stage and --effort")
    launches = evidence["launches"]
    gap = study_gap(evidence)
    if gap and any("cost" in row for row in launches):
        raise ValueError("phase charge without the matching transfer study")
    invoke = _check_launches(launches)
    rows, summary = phase_replay.compare(launches, stage, effort, generation, replacementBriefSha256, invoke, proof=True)
    if not any(phase_replay.eligible(r, stage) for r in rows if not generation or r["generation"] == generation):
        raise ValueError("choose a generation with a comparable launch at this stage")
    for r in rows:
        r.pop("choices", None)
    questions, nodes = _work(evidence, rows, summary)
    if gap:
        summary["costs"] = dict(gap=gap, phases=0)
    proposal = dict(generation=generation, stage=stage, effort=effort, replacementBriefSha256=replacementBriefSha256)
    report = dict(schema="factory-proof-fork/v1", revision=evidence["revision"], evidenceSha256=pin,
                  rows=rows, questions=questions, summary=summary, **proposal)
    if evidence["schema"] == ROUND_SCHEMA:
        report.update(schema="factory-round-fork/v1", session=evidence["session"], controls=evidence["controls"])
    report["branch"] = dict(schema="factory-proof-branch/v1", evidenceSha256=pin, proposal=proposal,
                            reviewSha256=digest(encode(report)))
    return report, nodes


def alternatives(evidence, report):
    """Pick one launch to change. Always recompute from the same unmodified cohort."""
    gen = report["generation"]
    if not gen:
        return
    original = review(evidence, generation=gen)
    if report["branch"] != original["branch"]:
        yield original
    eligible = {r["stage"] for r in original["rows"] if r["generation"] == gen and r["outcome"] == "preserved"}
    for row in evidence["launches"]:
        stage = row["stage"]
        if row["generation"] != gen or stage not in eligible:
            continue
        for level, resolved in sorted(row["choices"].items()):
            if encode(resolved) == encode(row["invocation"]) or (stage, level) == (report["stage"], report["effort"]):
                continue
            yield review(evidence, generation=gen, stage=stage, effort=level)


def _options(row, launch):
    """All edits here change the same single request, regardless of the replacement value."""
    levels = []
    if row["outcome"] == "preserved":
        recorded = encode(launch["invocation"])
        levels = sorted(k for k, choice in launch["choices"].items() if k and encode(choice) != recorded)
    brief = row["stage"] == "setup" and bool(row.get("briefSha256"))
    return levels, brief


def _audit(evidence, row, jobs, questions, counts):
    """Exercise one concrete edit against a fresh full review, including all bindings."""
    proposal = dict(generation=row["generation"], stage=row["stage"])
    if row["efforts"]:
        proposal["effort"] = row["efforts"][0]
    else:
        # A deterministic unequal commitment. No brief content is needed or inferred.
        old = row["briefSha256"]
        proposal["replacementBriefSha256"] = ("0" if old[0] != "0" else "1") + old[1:]
    checked = review(evidence, **proposal)
    summary = checked["summary"]
    actual = sorted(j["id"] for r in checked["rows"] for j in r["jobs"] if j["state"] == "blocked")
    affected = [i for i, q in enumerate(checked["questions"]) if q["state"] == "blocked"]
    if (summary["first"] != row["run"] or actual != jobs or affected != questions
            or counts["passes"] != summary["jobs"]["blockedPasses"]
            or counts["alreadyUnknown"] != summary["questions"]["alreadyUnknown"]
            or counts["refutations"] != summary["questions"]["blockedRefutations"]
            or counts["publicationOnly"] != summary.get("rounds", {}).get("publicationOnly", 0)):
        raise ValueError("launch survey differs from full fork replay")


def survey(evidence, *, audit=False):
    """Review each eligible launch independently on a single checked projection."""
    base, nodes = replay(evidence)
    rows, edits = [], []
    for launch, row in zip(evidence["launches"], base["rows"], strict=True):
        levels, brief = _options(row, launch)
        item = dict(run=row["run"], generation=row["generation"], stage=row["stage"],
                    case=row["case"], gap=row.get("gap"), efforts=levels,
                    briefSha256=row["briefSha256"] if brief else None)
        rows.append(item)
        if levels or brief:
            edits.append(item)
        else:
            item["unavailable"] = item["gap"] or "no distinct supported edit"

    jobs = sorted((j for r in base["rows"] for j in r["jobs"]), key=lambda j: j["id"])
    questions = base["questions"]
    outputs = [dict(needs=["job/" + j["id"]]) for j in jobs]
    for q in questions:
        needs = ["job/" + w["job"] for w in q["workers"] if "prior" not in w]
        if stamp := q.get("publication"):
            needs.append(nodes["phase/" + stamp["run"]]["last"])
        outputs.append(dict(needs=needs))

    # Forward batches use one bit per proposal. Reverse batches use one bit per output.
    index = Index(nodes)
    selected = ["phase/" + row["run"] for row in edits]
    reached = index.sweep([[key] for key in selected], outputs)
    reverse = index.consumers(selected, outputs)
    for i, (key, row, hits) in enumerate(zip(selected, edits, reached, strict=True)):
        if hits != reverse[key]:
            raise ValueError("launch survey differs from reverse dependencies")
        blocked = [jobs[n] for n in hits if n < len(jobs)]
        names = [j["id"] for j in blocked]
        ids = [n - len(jobs) for n in hits if n >= len(jobs)]
        affected = [questions[n] for n in ids]
        missing = sum(q["state"] == "unknown" for q in affected)
        lost = set(names)
        publication = sum(
            q["state"] == "available" and not any(w["job"] in lost and "prior" not in w for w in q["workers"])
            for q in affected
        )
        counts = dict(passes=sum(j["status"] == "passed" for j in blocked), previouslyAvailable=len(ids) - missing,
                      alreadyUnknown=missing, publicationOnly=publication,
                      refutations=sum(q["verdict"] == "refuted" for q in affected))
        if audit or i % 32 == 0:
            _audit(evidence, row, names, ids, counts)
        row.update(jobs=names, questions=ids, counts=counts)
    return dict(schema="factory-launch-survey/v1", revision=base["revision"], evidenceSha256=base["evidenceSha256"],
                baselineSha256=digest(encode(base)), baseline=base["summary"], eligible=len(edits), rows=rows,
                questions=[{k: q[k] for k in ("case", "id", "state", "verdict")} for q in questions])


def _survey(args, evidence):
    import shlex

    selectors = (args.stage, args.generation, args.effort, args.branch, args.brief, args.save, args.html)
    if any(value is not None for value in selectors):
        raise ValueError("use --survey alone, then select one fork to save or inspect")
    report = survey(evidence)
    raw = encode(report)
    pin = digest(raw)
    if args.expect is not None and pin != args.expect:
        raise ValueError("launch survey differs from the supplied pin")
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, evidence)
    touched = [r for r in report["rows"] if r.get("questions")]
    if args.json:
        print(raw.decode())
    else:
        jobs, questions = report["baseline"]["jobs"], report["baseline"]["questions"]
        print(f"{report['eligible']}/{len(report['rows'])} launches have a distinct edit · "
              f"{len(touched)} reach a linked question")
        print(f"Linked jobs {jobs['linked']}/{jobs['total']} · questions {questions['linked']}/{questions['total']} · "
              f"{questions['available']} available · {questions['unknown']} already incomplete")
        print("Up to eight launches by previously available questions affected · use --json for all launches")
        flags = ["--rounds"] if args.rounds else []
        if args.evidence:
            flags.extend(["--evidence", *args.evidence])
        if getattr(args, "rev", None):
            flags.extend(["--rev", args.rev])
        for item in sorted(touched, key=lambda r: -r["counts"]["previouslyAvailable"])[:8]:
            counts = item["counts"]
            print(f"{item['run']} · {len(item['jobs'])} jobs · {counts['previouslyAvailable']} available paths lost · "
                  f"{counts['alreadyUnknown']} already incomplete · {counts['publicationOnly']} at publication alone")
            edit = ["--stage", item["stage"], "--effort", item["efforts"][0]] if item["efforts"] else ["--brief", "FILE"]
            print(" ", shlex.join([*flags, "--generation", item["generation"], *edit]))
        print("Each change starts from the same baseline. No work dispatched.")
        print("Evidence SHA-256", report["evidenceSha256"])
        print("Survey SHA-256", pin)
    return int(bool(args.check and touched))


def describe(report, pin):
    s = report["summary"]
    j, q, c = s["jobs"], s["questions"], s["costs"]
    if rounds := s.get("rounds"):
        print(f"{rounds['recorded']} recorded choices + {rounds['reconstructed']} reconstructed requests · "
              f"{report['controls']} intake controls matched · {rounds['priorJobs']} prior setup passes held fixed "
              f"for {rounds['priorQuestions']} questions")
        print(f"{rounds['shared']} phases shared one session · {rounds['sessionBlocked']} dependent on its changed context")
    print(f"{len(report['rows'])} launches · {s['invocations']} comparable requests · "
          f"{s['tasks']} setup task links · {s['blockedHandoffs']}/{s['sharedHandoffs']} shared handoffs blocked")
    print(" · ".join(f"{s['counts'].get(k, 0)} {k}" for k in ("preserved", "fresh", "dependent", "unknown")))
    if s["first"]:
        print("First changed launch", s["first"])
    if any("briefChanged" in r for r in report["rows"]):
        print("Only the frozen brief is comparable here. The launch settings and response remain unknown.")
    shared = next((r for r in report["rows"] if r.get("blockedBy") and "sessionBlock" not in r
                   and any(p["run"] == r["blockedBy"] and p["generation"] != r["generation"]
                           for p in report["rows"])), None)
    if shared:
        print(f"Shared setup · {shared['run']} needs {shared['blockedBy']}")
    print(f"Jobs · {j['linked']}/{j['total']:,} linked ({j['labelled']} labelled, {j['missing']} missing receipts) · "
          f"{j['available']} available · {j['blocked']} blocked ({j['blockedPasses']} original passes, "
          f"{j['blockedSeconds']:g} s recorded) · {j['unknown']} unknown")
    print(f"Published questions · {q['linked']}/{q['total']:,} linked · {q['available']} available · "
          f"{q['blocked']} blocked ({q['blockedRefutations']} refutations) · {q['unknown']} unknown")
    if c.get("gap"):
        print("Watcher charges unavailable ·", c["gap"])
    else:
        print(f"Original watcher charges · US${c['reportedCents']/100:.2f} across {c['phases']} launches and {c['legs']} legs · "
              f"US${c['blockedCents']/100:.2f} on {c['blockedPhases']} affected launches with charges")
    if rounds:
        print(f"Original round reports · US${rounds['reportedMicros']/1e6:.6f} across {rounds['legs']} legs "
              f"and {rounds['turns']} turns · US${rounds['blockedMicros']/1e6:.6f} on {rounds['blockedPhases']} "
              "affected phases, counted whole")
        print(f"Requests already committed before the change · {rounds['retainedJobs']} retained on affected runs · "
              f"{rounds['publicationOnly']} questions blocked at publication alone")
        for r in report["rows"]:
            if (cut := r.get("sessionBlock")) and cut["leg"] > 1:
                print(f"  {r['run']} resumes at leg {cut['leg']} after {r['blockedBy']}")
    missing = sum(r["outcome"] in BLOCKED and "cost" not in r and "round" not in r for r in report["rows"])
    if missing:
        print(f"No original charge linked for {missing} affected launches.")
    if q["alreadyUnknown"]:
        print(f"Of the blocked questions, {q['alreadyUnknown']} already lacked launch evidence.")
    print("No new work dispatched. Future costs, model replies and outcomes remain open.")
    print("Evidence SHA-256", report["evidenceSha256"])
    print("Report SHA-256", pin)


def run(args, offline):
    evidence = _inputs(args)
    if args.rounds != (evidence["schema"] == ROUND_SCHEMA):
        raise ValueError("--rounds requires the matching round projection and vice versa")
    sys.addaudithook(offline)
    if args.survey:
        return _survey(args, evidence)
    saved = replacement = None
    if args.brief:
        raw = args.brief.read_bytes()
        if not raw.strip():
            raise ValueError("empty replacement brief")
        replacement = digest(raw)
    if args.branch:
        if any(v is not None for v in (args.generation, args.stage, args.effort)):
            raise ValueError("choose a saved fork or a new proposal")
        saved = json.loads(args.branch.read_bytes())
        proposal = saved["proposal"]
        if replacement and replacement != proposal["replacementBriefSha256"]:
            raise ValueError("supplied brief differs from the saved edit")
    else:
        if replacement and (args.stage is not None or args.effort is not None or not args.generation):
            raise ValueError("a replacement brief needs just --generation and --brief")
        proposal = dict(stage="setup" if replacement else args.stage, effort=args.effort, generation=args.generation,
                        replacementBriefSha256=replacement)
    report = review(evidence, **proposal)
    if saved is not None and encode(report["branch"]) != encode(saved):
        raise ValueError("fork differs from replay against these inputs")
    pin = digest(encode(report))
    if args.expect is not None and pin != args.expect:
        raise ValueError("fork differs from the supplied pin")
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, evidence)
    if args.save:
        files.put(args.save, encode(report["branch"]) + b"\n")
    if args.html:
        from . import fork_page
        files.put(args.html, fork_page.render(report, pin, alternatives(evidence, report), evidence=evidence).encode())
    if args.json:
        print(encode(report).decode())
    else:
        describe(report, pin)
    return int(bool(args.check and report["summary"]["questions"]["blocked"]))
