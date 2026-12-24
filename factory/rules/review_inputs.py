"""What a review is made from: the inputs as one landed revision has them, and the request that names them."""

from __future__ import annotations

import fcntl
import hashlib
import json
from pathlib import Path
import re
import tempfile

import artifacts
from factory.base.refs import WriterError, key
from factory.landing import writer_outputs
from factory.landing.commit_writer import review_aliases
import project_pr
import review_preparation as preparation


HANDLER = key(
    [
        hashlib.sha256((Path(__file__).resolve().parents[2] / name).read_bytes()).hexdigest()
        for name in ("llm-dlc/tools/project_review.py", "llm-dlc/tools/review_preparation.py", "llm-dlc/tools/project_observations.py",
                     "llm-dlc/tools/writer_reviews.py", "factory/rules/review_inputs.py", "factory/landing/review_history.py", "factory/landing/change_log.py")
    ]
)
JOB = re.compile(r'"(\d{8}-\d{6}-[A-Za-z0-9._-]+)"')
REFUSALS = {"results-missing": "a previously collected receipt is missing from the proposed review: {}",
            "not-collected": "awaiting canonical collection of {}",
            "copies-differ": "conflicting copies of collector receipt {}",
            "another-job": "collector receipt identifies another job",
            "result-differs": "collector receipt differs from the canonical result",
            "job-invalid": "invalid registered proof job",
            "inputs-invalid": "the registered inputs do not fit together"}


class Refused(WriterError):
    """These inputs allow no request. That is an answer, unlike a read that failed or a rule's mistake."""

    def __init__(self, reason, *jobs):
        super().__init__(REFUSALS[reason].format(", ".join(jobs)))
        self.reason, self.jobs = reason, jobs


def refusal(text):
    """The word for what the older side's ledger says in a sentence, if it was such a refusal."""
    return next((word for word, sentence in REFUSALS.items() if text.startswith(sentence.partition("{")[0].rstrip(": "))), None)


def read(path):
    return json.loads(path.read_bytes())


def collect_inputs(authority, revision, pair, view, root, *, collected_at=None):
    from promotion_records import layout

    receipts_at = collected_at or revision
    case = project_pr.folder(pair)
    writer_outputs.materialize(authority, revision, [case], root)
    plan_path = root / case / "plan.json"
    if not plan_path.is_file():
        raise WriterError(f"awaiting canonical case {case} at {revision}")
    registered = read(root / case / "comparison.json")
    for field in ("entry", "url", "before", "after", "assessment", "routingSha256"):
        if pair.get(field) != registered.get(field):
            raise WriterError("review registration changed at " + field)
    plan = read(plan_path)
    launches = [r["launch"]["path"] for r in plan.get("firstEvidence", {}).get("rules", []) if r.get("launch")]
    writer_outputs.materialize(authority, revision, launches, root)
    inputs = [plan, registered, *preparation.qualification_inputs(root, plan)]
    if prior := preparation.runtime_paths(pair, plan):
        writer_outputs.materialize(authority, revision, prior, root)
        inputs.append(preparation.runtime_descriptor(root, pair, plan))
    if (root / case / "handoff.json").is_file():
        inputs.append(read(root / case / "handoff.json"))
    selected = plan.get("verificationBatch") or {"name": pair["entry"] + "-proof", "row": "review"}
    batch = Path("verification/batches") / (selected["name"] + ".json")
    references = set(preparation.input_paths(inputs))
    results = {p for p in references if p.is_relative_to("verification/results")}
    writer_outputs.materialize(authority, revision, [batch, *(references - results)], root)
    writer_outputs.materialize(authority, receipts_at, results, root)
    referenced = preparation.referenced_jobs(json.dumps(inputs))
    jobs = {row["id"] for row in view.get("jobs", []) if row["id"] in referenced}
    # Private staging and automatic intake have no complete queue view. Include each named collector
    # already present at the selected revision, independently of which delivery woke this review.
    for job in referenced - jobs:
        names = [layout.result_rel(job, shape) + "/result.json" for shape in ("flat", "shards")]
        if authority.call("--literal-pathspecs", "ls-tree", "-z", receipts_at, "--", *names):
            jobs.add(job)
    for rule in plan.get("firstEvidence",{}).get("rules",[]):
        jobs.add(rule["collector"]["job"])
        jobs.update(r["job"] for r in rule.get("nativeRechecks",{}).values())
        jobs.update(w["collector"]["job"] for w in rule.get("certificateDetails", {}).get("witnesses", []))
    if retained := plan.get("retainedAttempt"):
        jobs.add(retained["job"])
    if (root / batch).is_file():
        jobs.update(row["job"] for row in read(root / batch)["rows"].get(selected["row"], {}).get("history", []))
    jobs.update(row["id"] for row in view.get("jobs", []) if row.get("case") == pair["entry"])
    rows = {row["id"]: row for row in view.get("jobs", []) if row["id"] in jobs}
    for job in sorted(jobs):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", job):
            raise Refused("job-invalid", job)
        names = [layout.result_rel(job, shape) for shape in ("flat", "shards")]
        writer_outputs.materialize(authority, receipts_at, names, root)
        found = [root / rel / "result.json" for rel in names if (root / rel / "result.json").is_file()]
        if len(found) > 1 and preparation.sha(found[0]) != preparation.sha(found[1]):
            raise Refused("copies-differ", job)
        receipt = found[0] if found else None
        prior = rows.get(job, {"id": job, "state": "queued"})
        if receipt:
            result = read(receipt)
            if result.get("id") != job:
                raise Refused("another-job", job)
            claimed = (prior.get("result") or {}).get("receiptSha256")
            if claimed and claimed != preparation.sha(receipt):
                raise Refused("result-differs", job)
            rows[job] = {**prior, "state": "collected", "result": {"where": "collected", "status": result["status"]}}
            extra = [item["path"] for item in result.get("outputs", [])
                     if (Path(item["path"]) in references
                         or preparation.delivered_run_member(pair, plan, job, Path(item["path"])))
                     and not (root / item["path"]).exists()]
            writer_outputs.materialize(authority, receipts_at, extra, root)
        elif collected_at or prior.get("result"):
            raise Refused("not-collected", job)
    return {"jobs": list(rows.values())}


def brief_path(plan):
    """Only a repository brief explicitly identified by the pinned plan can join other cases."""
    path = plan.get("brief")
    if (isinstance(path, str) and re.fullmatch(r"llm-dlc/loops/[A-Za-z0-9_./-]+\.md", path)
            and ".." not in Path(path).parts and str(Path(path)) == path):
        return path
    return None


def selector_version(plan):
    """Do not reuse a writer command issued before the Boolean qualifier was available."""
    spec = (plan.get("route") or {}).get("formalAttempt")
    if not spec:
        return None
    import project_formal_predicate as predicate
    if not predicate.is_qualified_predicate(spec):
        return None
    return key(["qualified-formal/v1", HANDLER, predicate.project_first_evidence.IMPLEMENTATION,
                *(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                  for module in (predicate, predicate.native_selectors, predicate.jvmcontract_io))])


def lost(prior, now):
    """The job results that the request in force had and that this one lacks, although the plan is the same. Then it may not replace it."""
    return sorted(set(prior["receipts"]) - set(now["receipts"])) if prior["plan"] == now["plan"] else []


def outdated(authority, revision, case, asked):
    """Which file of the case is no longer the one that the review was requested for, if any."""
    for name, expected in (("plan.json", asked["plan"]), ("comparison.json", asked["registration"])):
        raw = authority.call("cat-file", "blob", f"{revision}:{case}/{name}")
        if expected and hashlib.sha256(raw).hexdigest() != expected:
            return name
    return None


def answered(event):
    """The requests that a landing answers, by name. A review lands under the name of its request, and several can land at once."""
    alone = [event["submission"]] if event["submission"].startswith("review/") else []
    return sorted(name.removeprefix("review/") for name in alone or review_aliases(event["submission"], event["evidence"]))


def request(authority, revision, pair, view, home):
    """The request for a review with the inputs of this revision: its name, the review that it's about, and its facts. The same
    inputs always have the same name. HOME keeps them as they were."""
    try:
        logical, aggregate, _, payload = prepare_request(authority, revision, pair, view, home)
        return logical, aggregate, payload()
    except preparation.Problem as no:
        raise Refused("inputs-invalid") from no


def prepare_request(authority, revision, pair, view, home):
    """Select the command. Only a new command needs the full payload from the frozen input."""
    case = project_pr.folder(pair)
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    aggregate = "review/" + str(case)
    registration = authority.command("cat-file", "blob", f"{revision}:{case}/plan.json")
    plan = json.loads(registration.stdout) if not registration.returncode else {}
    retained_job = (plan.get("retainedAttempt") or {}).get("job")
    registered_jobs = set(JOB.findall(json.dumps(plan.get("firstEvidence",{}))))
    selected = [
        {k: row.get(k) for k in ("id", "state", "why", "result", "case")}
        for row in view.get("jobs", [])
        if row.get("case") == pair.get("entry") or row.get("id") == retained_job or row.get("id") in registered_jobs or row.get("id") in json.dumps(pair)
    ]
    address = key([revision, aggregate, selected])
    directory = home / address
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / "intake.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        frozen, source = directory / "input", directory / "source"
        if not (frozen / "input.json").is_file():
            source.mkdir(mode=0o700, exist_ok=True)
            selected_view = collect_inputs(authority, revision, pair, view, source)
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                staged = Path(tmp) / "input"
                preparation.freeze(source, pair, selected_view, staged)
                staged.rename(frozen)
                artifacts.fsync_dir(directory)
        snap = read(frozen / "input.json")
    basis = {
        k: snap.get(k)
        for k in (
            "assessment",
            "registration",
            "plan",
            "planRevision",
            "receipts",
            "externalInputs",
            "batchSha256",
            "selectedJobs",
        )
    }
    basis["jobs"] = [{k: r.get(k) for k in ("id", "state", "why")} for r in snap["view"]["jobs"]]
    basis["derivations"] = {
        p: sha
        for p, sha in snap["files"].items()
        if p.startswith(("derivations/", "public/adapter/")) or p.endswith("derivation.json")
    }
    if plan.get("firstEvidence") or plan.get("finiteDomains"):
        from project_first_evidence import IMPLEMENTATION
        basis["qualifierSha256"] = (plan.get("firstEvidence") or {}).get("implementationSha256", IMPLEMENTATION)
    if any("certificateDetails" in r for r in plan.get("firstEvidence", {}).get("rules", [])):
        import certificate_details
        basis["certificateDetailsSha256"] = certificate_details.IMPLEMENTATION
    if plan.get("route", {}).get("kind") == "lean-kernel":
        import project_lean
        basis["leanQualifierSha256"] = hashlib.sha256(Path(project_lean.__file__).read_bytes()).hexdigest()
    selector = selector_version(plan)
    if selector:
        basis["selectorQualifierSha256"] = selector
    logical = key([aggregate, basis])

    def payload():
        return {
            "source": revision,
            "input": address,
            "digest": snap["inputSha256"],
            "plan": snap["plan"],
            "registration": snap["registration"],
            "receipts": sorted(snap["receipts"]),
            "handler": HANDLER,
            **({"selectorQualifierSha256": selector} if selector else {}),
            "brief": brief_path(plan),
        }

    return logical, aggregate, snap, payload
