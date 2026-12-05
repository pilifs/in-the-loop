"""Reopen the frozen inputs and consumer reports, and exercise independent refusals in memory."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_consumer as consumer
import project_assessment
import project_evidence as evidence
import project_review
import case_helpers

account = case_helpers.load(HERE / "account.py")
CASES = [("apache/incubator-xtable/906", None), ("apache/incubator-xtable/906", "consumer-evidence"),
         ("apache/maven/12744", "flatten-1"), ("apache/maven/12744", None),
         ("apache/commons-numbers/225", None), ("apache/commons-imaging/558", "consumer-evidence")]


def directory(case, assessment):
    base, = (ROOT / "verification/projects" / case).glob("*/comparison.json")
    return base.parent / "assessments" / assessment if assessment else base.parent


def historical():
    ids = ["20261204-000632-resolve-49ab5418b7bd-jackson-dataformats",
           "20261203-224500-proof-campaign-repla-jackson-dataformats-2e36f326",
           "20261204-033040-jackson-dataformats-binary-905-landed-te",
           "20261203-234019-proof-campaign-replay-a-run-of-the-sessi-70054e4c6eb0",
           "20261203-235342-proof-campaign-replay-a-run-of-the-sessi-70054e4c6eb0",
           "20261204-033057-proof-campaign-replay-a-test-run-leaves-70054e4c6eb0"]
    reader = case_helpers.load(ROOT / "jobs/evidence.py")
    rows = []
    for job in ids:
        collected = evidence.JobOutput(ROOT, job)
        r = collected.receipt
        row = {"job": job, "collector": str(collected.directory / "result.json"), "sha256": evidence.digest(collected.raw),
               "source": r["sourceCommit"], "runner": r["runner"]["code"], "status": r["status"], "steps": len(r["steps"])}
        if "70054e4c6eb0" in job:
            step = r["steps"][0]
            log = ROOT / collected.directory / step["log"]["path"]
            assert evidence.digest(log.read_bytes()) == step["log"]["sha256"]
            counts = reader.from_log(log, repository_only=True)
            assert (counts["files"], counts["executed"], counts["skipped"]) == (47, 878, 2)
            row.update(files=47, reportedCases=880, executed=878, skipped=2, exitCode=step["exitCode"],
                       originallyJudged=[e["executed"] for e in step.get("evidence", [])])
        rows.append(row)
    assert rows[1]["status"] == "error" and rows[1]["steps"] == 0 and rows[2]["status"] == "passed"
    return rows


def refusals(view):
    service_dir = directory(*CASES[0])
    maven = directory(*CASES[3])
    numbers = directory(*CASES[4])
    refused = {}
    original_output = evidence.JobOutput.output
    def altered(directory, title, edit, reason):
        def replace(job, path):
            raw = original_output(job, path)
            if path.startswith(directory.relative_to(ROOT).as_posix() + "/measurements/") and path.endswith("/result.json"):
                doc = json.loads(raw)
                edit(doc)
                return json.dumps(doc).encode()
            return raw
        with (patch.object(evidence.JobOutput, "output", replace),
              patch.object(project_review, "write") as json_sink,
              patch.object(project_review, "atomic_text") as page_sink):
            report = project_review.publish_current(ROOT, evidence.load(directory / "comparison.json"), view)
            row = report["consumerEvidence"][0]
            assert report["changeOutcome"] == "open" and report["primaryOutcome"] == "open"
            assert json_sink.call_args.args[1] == report and reason in page_sink.call_args.args[1]
        assert row["status"] == "open" and reason in row["firstOperation"], row
        refused[title] = row["firstOperation"]
    def swap(doc):
        doc["sides"]["parent"], doc["sides"]["fix"] = doc["sides"]["fix"], doc["sides"]["parent"]
    def loose(doc):
        rows = doc["sides"]["fix"]["readback"]["rows"]
        next(r for r in rows if r[0] == "selected" and len(r) == 4 and r[2] == "delta")[3] = "loose-provider.jar"
    def no_csv(doc):
        rows = doc["sides"]["parent"]["readback"]["rows"]
        rows[:] = [r for r in rows if not (r[0] == "selected" and len(r) == 4 and r[2] == "csv")]
    altered(service_dir, "revision sides swapped", swap, "wrong revision")
    altered(service_dir, "loose defining archive", loose, "wrong class origin")
    altered(service_dir, "unchanged service control removed", no_csv, "CSVDataSourceV2")
    altered(maven, "independent consumer control removed", lambda d: d["sides"]["fix"]["readback"].pop("control"), "independent consumer control")
    altered(maven, "emitted POM replaced", lambda d: d["sides"]["fix"]["readback"].update(emittedPom="eA=="), "POM digest")
    real_load = consumer.load
    config_path = service_dir / "consumer-evidence.json"
    foreign = {**real_load(config_path), "job": real_load(maven / "consumer-evidence.json")["job"]}
    with (patch.object(consumer, "load", lambda path: foreign if path == config_path else real_load(path)),
          patch.object(project_review, "write"), patch.object(project_review, "atomic_text")):
        report = project_review.publish_current(ROOT, evidence.load(service_dir / "comparison.json"), view)
        row = report["consumerEvidence"][0]
        assert report["changeOutcome"] == "open" and report["attempts"]
    assert row["status"] == "open" and "different assessment" in row["firstOperation"], row
    refused["collector from another comparison"] = row["firstOperation"]
    ordinary_summary = project_assessment.live_summary
    def missing_numeric_control(review, routing):
        summary = ordinary_summary(review, routing)
        control = next(q for q in summary["qualifiedQuestions"] if q["id"] == "mirror")
        control["sides"]["parent"]["outcome"] = "open"
        return summary
    with (patch.object(project_assessment, "live_summary", missing_numeric_control),
          patch.object(project_review, "write"), patch.object(project_review, "atomic_text")):
        report = project_review.publish_current(ROOT, evidence.load(numbers / "comparison.json"), view)
        row = report["consumerEvidence"][0]
        assert report["changeOutcome"] == "open"
    assert row["status"] == "open" and "independent JVM control" in row["firstOperation"], row
    refused["bounded JVM control removed"] = row["firstOperation"]
    return refused


def audit(publish):
    first = account.account()
    assert first == evidence.load(HERE / "first-attempts.json") and account.render(first) == (HERE / "first-attempts.md").read_text()
    view = evidence.job_setup.queue_view()
    states = {j["id"]: j.get("result") for j in view["jobs"]}
    rows = []
    for case, assessment in CASES:
        d = directory(case, assessment)
        pair = evidence.load(d / "comparison.json")
        args = [pair["url"], "--revision", pair["after"], *(["--assessment", assessment] if assessment else [])]
        cli = [sys.executable, str(ROOT / "llm-dlc/tools/brief_queue.py")]
        if publish:
            subprocess.run([*cli, "project-publish", *args], cwd=ROOT, check=True, capture_output=True)
        review = evidence.load(d / "review.json")
        current = consumer.qualify(ROOT, d, d, states, review)
        assert current == review["consumerEvidence"][0] and current["status"] in ("covered", "measured"), current
        assert project_review.render(review) == (d / "review.md").read_text(), d
        report = subprocess.run([*cli, "report", *args], cwd=ROOT, check=True, capture_output=True, text=True)
        assert "Consumer observations" in report.stdout or "consumerEvidence" in report.stdout, report.stdout[:300]
        rows.append({"url": pair["url"], "assessment": assessment, "revisions": current["revisions"],
                     "published": str(d.relative_to(ROOT) / "review.md"), "job": current["job"],
                     "consumerOutcome": current["status"], "originalPlanSha256": evidence.digest((d / "plan.json").read_bytes()),
                     "markdownSha256": evidence.digest((d / "review.md").read_bytes()),
                     "reviewSha256": evidence.digest((d / "review.json").read_bytes())})
    pages = [ROOT / r["published"] for r in rows] + [HERE / "first-attempts.md", ROOT / "llm-dlc/loops/pr-consumer-evidence-brief-results.md"]
    links = 0
    for page in pages:
        for target in re.findall(r"\[[^\]\n]*\]\(([^ )]+)\)", page.read_text()):
            url = urlsplit(target)
            if not url.scheme and url.path:
                assert (page.parent / unquote(url.path)).is_file(), f"{page}: {target}"
                links += 1
    return {"first": first["counts"], "reviews": rows, "refusals": refusals(view), "historicalRunner": historical(),
            "checkedPages": len(pages), "localLinks": links}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="regenerate each ordinary review from its collected receipts")
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    data = json.dumps(audit(args.publish), indent=2) + "\n"
    if args.record:
        args.record.write_text(data)
    else:
        print(data)
