"""Follow a pinned Java question to checkout evidence without running the factory."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
JAVA = ROOT / ".itl/projects/java"
sys.path[:0] = [str(p) for p in (HERE, JAVA / "python", ROOT / "verification", ROOT / "jobs")]
import batch
import job_packet
import layout
import project_receipts
from itl_inference import decode, require
from itl_support import Study


def lineage(root, evidence):
    """Extend one verified receipt only as far as the checked-out records support."""
    job = evidence["id"]
    path = evidence["source"]
    digest = evidence["facts"]["sha256"]
    result = project_receipts.checked(root / path, digest)
    require(layout.result_id_of(path) == (job, "result.json") and result["id"] == job, "wrong receipt identity")
    alternate = root / layout.result_rel(job) / "result.json"
    if alternate.is_file():
        require(sha256(alternate.read_bytes()).hexdigest() == digest, "conflicting receipt layouts")
    link = dict(receipt=path, receipt_sha256=digest, submitting_turn="unknown")
    record = result["job"]
    require(layout.job_id_of(record["path"]) == job, "wrong specification path")
    spec = layout.find_job(root, job)
    if spec is None:
        return dict(link, gap="missing job file")
    raw = spec.read_bytes()
    other = root / layout.job_rel(job, "shards")
    require(other == spec or not other.is_file() or other.read_bytes() == raw, "conflicting job layouts")
    claim = job_packet.submission(result, raw)
    link.update(spec=spec.relative_to(root).as_posix(), file_sha256=sha256(raw).hexdigest(),
                canonical_sha256=record["sha256"], turn_claim_present=claim["turn"] != "unknown")
    binding = record["spec"]["batch"]
    name, row, work = binding["id"], binding["row"], binding["work"]
    require(batch.NAME.fullmatch(name) and batch.work_identity(record["spec"]) == work, "wrong work identity")
    link.update(batch=name, row=row, work=work)
    document = batch.read_map(root, name)
    if document is None:
        return dict(link, gap="no readable batch map")
    require(document["batch"] == name and document["schema"] == batch.MAP_SCHEMA, "wrong batch map")
    link["map_sha256"] = batch.map_pin(document)
    history = document["rows"].get(row, {}).get("history", [])
    matches = [i for i, item in enumerate(history) if item["job"] == job]
    if not matches:
        return dict(link, gap="missing batch history entry")
    require(len(matches) == 1 and history[matches[0]]["work"] == work, "ambiguous or contradictory batch history")
    return dict(link, history_index=matches[0], current=document["rows"][row]["current"] == job,
                gap="no observed submission attempt in this inventory")


def report(case=None, without=()):
    without = list(without)
    inventory = project_receipts.project()
    cases = {r["id"]: r for r in inventory.rows() if r["kind"] == "case"}
    if case is not None:
        require(case in cases, "unknown case, use the full question ID from the unfiltered report")
        cases = {case: cases[case]}
    questions = {k: dict(review=r["source"], review_sha256=r["facts"]["sha256"],
                         historical_verdict=r["facts"]["historical_verdict"]) for k, r in cases.items()}
    policies, jobs = {}, {}
    for view in ("budget", "attempt"):
        spec = decode((JAVA / f"questions/{view}.json").read_bytes())
        answer = Study(inventory, spec).answer(without=without)
        policies[view] = answer["policy_sha256"]
        for key, entry in questions.items():
            reading = answer["cases"][key]
            entry[view] = {k: reading[k] for k in ("state", "reason", "inputs", "visible")}
            for job in reading["visible"]:
                if job not in jobs:
                    jobs[job] = lineage(ROOT, inventory[job])
    return dict(inventory_sha256=inventory.revision, policies=policies, without=without,
                questions=questions, jobs=jobs)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--case", help="exact question ID, including the revision pair and any assessment")
    parser.add_argument("--without", action="append", default=[], metavar="JOB", help="simulate a missing receipt")
    args = parser.parse_args()
    try:
        print(json.dumps(report(args.case, args.without), indent=2))
    except (OSError, KeyError, TypeError, ValueError, batch.Problem) as exc:
        parser.exit(1, f"Cannot verify Java evidence: {exc}\n")
